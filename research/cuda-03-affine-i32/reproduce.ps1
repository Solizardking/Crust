# reproduce.ps1 - the CUDA-03 compatible runner (issue #365 / PR #897).
#
# Rebuilds affine_i32 twice from clean, isolated target dirs on THIS host and
# checks the raw bytes against manifest.json, then runs verify-artifact.ps1.
#
#   powershell -File reproduce.ps1 -DepsRoot C:\cuda-oxide-ci-deps
#   powershell -File reproduce.ps1 -DepsRoot C:\cuda-oxide-ci-deps -SkipBuild
#
# Exit codes: 0 = PASS, 1 = REJECT, 2 = INCOMPLETE (wrong checkout location
# or shallow clone - see RUNNER.md section 2). See RUNNER.md for provisioning.
param(
    [Parameter(Mandatory = $true)][string]$DepsRoot,
    [string]$RepoRoot,
    [string]$WorkRoot,
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Continue'
$ExampleDir = $PSScriptRoot
$Manifest   = Join-Path $ExampleDir 'manifest.json'
$Artifacts  = @('affine_i32.ptx', 'affine_i32.ll', 'affine_i32.opt.ll')

function Fail([string]$Msg) {
    Write-Output "REJECT: $Msg"
    exit 1
}
function Get-Sha256([string]$Path) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}
function Test-ByteEqual([string]$A, [string]$B) {
    $ba = [IO.File]::ReadAllBytes($A); $bb = [IO.File]::ReadAllBytes($B)
    if ($ba.Length -ne $bb.Length) { return $false }
    for ($i = 0; $i -lt $ba.Length; $i++) { if ($ba[$i] -ne $bb[$i]) { return $false } }
    return $true
}

# --- 1. location + pinned revision ------------------------------------------
if (-not (Test-Path -LiteralPath $Manifest -PathType Leaf)) { Fail "manifest.json not found at $Manifest" }
if (-not $RepoRoot) { $RepoRoot = (git -C $ExampleDir rev-parse --show-toplevel 2>$null) }
if (-not $RepoRoot) { Fail 'cannot locate git repository root (pass -RepoRoot)' }
$RepoRoot = "$RepoRoot".Trim()
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot 'cuda-oxide\crates\rustc-codegen-cuda') -PathType Container)) {
    Write-Output "INCOMPLETE: $RepoRoot is not a cuda-Crust checkout (cuda-oxide/crates/rustc-codegen-cuda missing)."
    Write-Output '  reproduce.ps1 must run from a cuda-Crust checkout with this package placed at'
    Write-Output '  cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32/ (RUNNER.md section 2).'
    Write-Output '  To check the published package in place, run verify-artifact.ps1 instead'
    Write-Output '  (exit 2 = INCOMPLETE with the same explanation).'
    exit 2
}

$mf = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
$pinned = "$($mf.revision)"
$head = (git -C $RepoRoot rev-parse HEAD 2>$null).Trim()
# Same rule as verify-artifact.ps1: the pinned revision must be in the history
# (a checkout of the revision itself, or a branch carrying it).
git -C $RepoRoot merge-base --is-ancestor $pinned HEAD 2>$null
if ($LASTEXITCODE -ne 0) {
    git -C $RepoRoot cat-file -e "$pinned^{commit}" 2>$null
    $havePinned = ($LASTEXITCODE -eq 0)
    $shallow = ("$(git -C $RepoRoot rev-parse --is-shallow-repository 2>$null)").Trim() -eq 'true'
    if (-not $havePinned -and $shallow) {
        Write-Output 'INCOMPLETE: the pinned revision is not resolvable in this shallow clone.'
        Write-Output '  re-clone with full history (git clone, without --depth) - RUNNER.md section 2.'
        exit 2
    }
    Fail "pinned revision $pinned is not an ancestor of HEAD ($head)"
}
Write-Output "revision : $head (pinned $pinned in history)"

# --- 2. required dependency files -------------------------------------------
$CudaDir = Join-Path $DepsRoot 'cuda'
$LLVMBin = Join-Path $DepsRoot 'llvm\bin'
$FFILib  = Join-Path $DepsRoot 'libffi\lib'
$FFIBin  = Join-Path $DepsRoot 'libffi\bin'
$required = @(
    "$CudaDir\include\cuda.h", "$CudaDir\include\curand.h",
    "$CudaDir\bin\nvcc.exe", "$CudaDir\bin\ptxas.exe",
    "$CudaDir\nvvm\libdevice\libdevice.10.bc",
    "$LLVMBin\llc.exe", "$LLVMBin\opt.exe", "$LLVMBin\lld-link.exe",
    "$LLVMBin\clang.exe", "$LLVMBin\libclang.dll",
    "$FFILib\ffi.lib", "$FFIBin\libffi-8.dll"
)
foreach ($f in $required) {
    if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { Fail "missing provisioned dependency: $f (see RUNNER.md §3)" }
}

# --- 3. activate the pinned environment (vcvars64 + windows.yml variables) ---
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path -LiteralPath $vswhere)) { Fail 'vswhere not found - VS Build Tools 2022 is required' }
$vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vsPath) { Fail 'no Visual Studio installation with VC.Tools.x86.x64 found' }
$vcvars = Join-Path $vsPath 'VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $vcvars)) { Fail "vcvars64.bat not found at $vcvars" }
foreach ($line in (cmd /c "`"$vcvars`" x64 >nul && set")) {
    if ($line -match '^([^=]+)=(.*)$') { Set-Item -Path "env:$($matches[1])" -Value $matches[2] }
}

$env:CUDA_PATH = $CudaDir; $env:CUDA_HOME = $CudaDir; $env:CUDA_TOOLKIT_PATH = $CudaDir
$env:LIBCLANG_PATH = $LLVMBin
$env:CUDA_OXIDE_LLC = Join-Path $LLVMBin 'llc.exe'
$env:CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_LINKER = Join-Path $LLVMBin 'lld-link.exe'
$env:LIBFFI_LIB_DIR = $FFILib; $env:LIBFFI_BIN_DIR = $FFIBin
$env:LIB = "$FFILib;$CudaDir\lib\x64;$env:LIB"
$env:INCLUDE = "$CudaDir\include;$env:INCLUDE"
foreach ($p in @("$CudaDir\bin\x64", "$CudaDir\bin", "$CudaDir\nvvm\bin\x64", "$CudaDir\nvvm\bin", $LLVMBin, $FFIBin)) {
    if (Test-Path -LiteralPath $p) { $env:PATH = "$p;$env:PATH" }
}
$sysroot = ("$(rustc --print sysroot)").Trim()
$env:PATH = "$sysroot\bin;$env:USERPROFILE\.cargo\bin;$env:PATH"
$env:CARGO_INCREMENTAL = '0'

# --- 4. toolchain version checks --------------------------------------------
# Note: the workspace aliases `cargo oxide` to `run --package cargo-oxide --`,
# so the version of the *installed* binary is queried directly.
$rustcV  = "$(rustc -V)".Trim()
$oxideOut = @(cargo-oxide --version 2>$null)
$oxideV  = if ($oxideOut.Count -gt 0) { "$($oxideOut[0])".Trim() } else { '' }
$llcOut  = @(& $LLVMBin\llc.exe --version 2>$null)
$llcLine = $llcOut | Where-Object { $_ -match 'LLVM version' } | Select-Object -First 1
$llcV    = if ($llcLine) { "$llcLine".Trim() } else { '' }
$nvccOut = @(& $CudaDir\bin\nvcc.exe --version 2>$null)
$nvccLine = $nvccOut | Where-Object { $_ -match 'release' } | Select-Object -First 1
$nvccV   = if ($nvccLine) { "$nvccLine".Trim() } else { '' }
Write-Output "rustc    : $rustcV"
Write-Output "cargo-ox : $oxideV"
Write-Output "llc      : $llcV"
Write-Output "nvcc     : $nvccV"
if ($rustcV -notlike '*1.99.1*')   { Fail "rustc is not 1.99.1: $rustcV" }
if ($oxideV -notlike '*0.5.0*')    { Fail "cargo-oxide is not 0.5.0: $oxideV" }
if ($llcV -notlike '*23.1.6*')     { Fail "llc is not LLVM 23.1.6: $llcV" }
if ($nvccV -notlike '*13.3*')      { Fail "nvcc is not CUDA 13.3: $nvccV" }

# --- 5. verifier against the committed artifacts ----------------------------
$verify = Join-Path $ExampleDir 'verify-artifact.ps1'
# The verifier prints its own report; keep that out of the pipeline so only the
# exit code is returned (otherwise the report strings become the "return value").
$script:VerifyExit = -1
function Invoke-Verifier {
    if (-not (Test-Path -LiteralPath $verify)) { Fail 'verify-artifact.ps1 missing' }
    $out = @(powershell -NoProfile -File $verify 2>&1)
    $script:VerifyExit = $LASTEXITCODE
    foreach ($line in $out) { Write-Host "  | $line" }
}

if ($SkipBuild) {
    Write-Output '--- verify committed artifacts only (-SkipBuild) ---'
    Invoke-Verifier
    if ($script:VerifyExit -ne 0) { Fail 'verify-artifact.ps1 REJECT' }
    Write-Output 'VERDICT: PASS (committed artifacts, no rebuild)'
    exit 0
}

if (-not $WorkRoot) { $WorkRoot = Join-Path ([IO.Path]::GetTempPath()) 'cuda03-repro' }
$oxDir = Join-Path $RepoRoot 'cuda-oxide'

# Documented checkout-path normalization (manifest.normalization, RUNNER.md
# section 7): ModuleID line 1 -> placeholder, crate-disambiguator tokens
# Cs[0-9A-Za-z]+_ -> placeholder. build1 vs build2 are always compared RAW;
# this is only for the comparison against the manifest hashes.
function Get-NormalizedSha256([string]$Path) {
    $t = [IO.File]::ReadAllText($Path)
    $idx = $t.IndexOf("`n")
    if ($idx -ge 0) {
        $head = $t.Substring(0, $idx)
        if ($head -match "^; ModuleID = '.*affine_i32\.ll'\r?$") {
            $eol = if ($head.EndsWith("`r")) { "`r" } else { '' }
            $t = "; ModuleID = '<BUILD PATH>'$eol" + $t.Substring($idx + 1)
        }
    }
    $t = [regex]::Replace($t, 'Cs[0-9A-Za-z]+_', 'Cs<DISAMBIG>_')
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($t)) |
            ForEach-Object { $_.ToString('x2') }) -join ''
    } finally { $sha.Dispose() }
}

function Invoke-CleanBuild([string]$Label, [string]$TargetDir) {
    if (Test-Path -LiteralPath $TargetDir) { Remove-Item -LiteralPath $TargetDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
    if (@(Get-ChildItem -LiteralPath $TargetDir -Recurse -Force).Count -ne 0) { Fail "target dir not empty after wipe: $TargetDir" }

    foreach ($n in $Artifacts) {
        $p = Join-Path $ExampleDir $n
        if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force }
    }
    foreach ($d in @((Join-Path $ExampleDir '.oxide-artifacts'), (Join-Path $ExampleDir 'target'))) {
        if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force }
    }
    Get-ChildItem -LiteralPath $ExampleDir -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like '*.oxide-pipeline.lock' } | Remove-Item -Force

    $env:CARGO_TARGET_DIR = $TargetDir
    $env:CARGO_INCREMENTAL = '0'
    $log = Join-Path $WorkRoot "$Label.log"
    Push-Location $oxDir
    try {
        cmd /c "cargo oxide build affine_i32 --arch sm_86 > `"$log`" 2>&1"
        $code = $LASTEXITCODE
    } finally { Pop-Location }
    if ($code -ne 0) { Fail "$Label build failed (exit $code) - see $log" }

    $save = Join-Path $WorkRoot $Label
    New-Item -ItemType Directory -Force -Path $save | Out-Null
    foreach ($n in $Artifacts) {
        $p = Join-Path $ExampleDir $n
        if (-not (Test-Path -LiteralPath $p)) { Fail "$Label did not produce $n" }
        Copy-Item -LiteralPath $p -Destination (Join-Path $save $n) -Force
    }
    Write-Output "$Label : exit=$code  target=$TargetDir"
}

Write-Output '--- build 1 (fresh empty CARGO_TARGET_DIR) ---'
Invoke-CleanBuild 'build1' (Join-Path $WorkRoot 'target1')
Write-Output '--- build 2 (fresh empty CARGO_TARGET_DIR) ---'
Invoke-CleanBuild 'build2' (Join-Path $WorkRoot 'target2')

# --- 6. raw comparison, then hashes vs manifest -----------------------------
$ok = $true
$variance = @()
Write-Output '--- raw byte comparison (build1 vs build2 vs manifest) ---'
foreach ($n in $Artifacts) {
    $a = Join-Path (Join-Path $WorkRoot 'build1') $n
    $b = Join-Path (Join-Path $WorkRoot 'build2') $n
    $identical = Test-ByteEqual $a $b
    $sha = Get-Sha256 $b
    $bytes = (Get-Item -LiteralPath $b).Length
    $expected = "$($mf.artifacts.$n.sha256)".ToLowerInvariant()
    $expectedBytes = [int]$mf.artifacts.$n.bytes
    $hashOk = ($sha -eq $expected)
    $sizeOk = ($bytes -eq $expectedBytes)
    if ($identical -and $hashOk -and $sizeOk) {
        Write-Output ("OK   {0}  bytes={1} (manifest {2})  sha256={3}" -f $n, $bytes, $expectedBytes, $sha)
        continue
    }
    # build1 == build2 but the manifest pins differ: this is either a real
    # signal or the documented checkout-path dependence (RUNNER.md section 7).
    if ($identical) {
        $normWant = "$($mf.artifacts.$n.sha256_normalized)".ToLowerInvariant()
        $normGot = Get-NormalizedSha256 $b
        if ($normWant -and $normGot -eq $normWant) {
            $variance += $n
            Write-Output ("NOTE {0}  bytes={1} (manifest {2})  sha256={3}" -f $n, $bytes, $expectedBytes, $sha)
            Write-Output '     build1 vs build2: BYTE IDENTICAL; differs from the manifest only in the'
            Write-Output '     documented checkout-path-dependent tokens (RUNNER.md section 7):'
            if ($n -eq 'affine_i32.opt.ll') {
                $l1 = ([IO.File]::ReadAllLines($b))[0]
                Write-Output "       ModuleID line 1 (local): $l1"
            }
            Write-Output "     crate-disambiguator tokens: Cs[0-9A-Za-z]+_ (path-derived, rustc symbol names)"
            Write-Output "     normalized sha256=$normGot matches manifest sha256_normalized"
            continue
        }
    }
    $ok = $false
    Write-Output ("FAIL {0}  bytes={1} (manifest {2})  sha256={3}" -f $n, $bytes, $expectedBytes, $sha)
    if (-not $identical) { Write-Output "     build1 vs build2: BYTE DIFFERENCE" }
    if (-not $hashOk)    { Write-Output "     expected sha256 : $expected" }
}
if (-not $ok) { Fail 'raw artifact comparison or manifest hash mismatch' }
if ($variance.Count -eq 0) {
    Write-Output 'RAW COMPARISON: ALL_ARTIFACTS_BYTE_IDENTICAL (both builds match manifest)'
} else {
    Write-Output "RAW COMPARISON: ALL_ARTIFACTS_BYTE_IDENTICAL (both builds agree; documented path-dependent tokens in $($variance.Count) artifact(s) noted above)"
}

# --- 7. full verifier (source tree, arch, revision) --------------------------
Write-Output '--- verify-artifact.ps1 ---'
Invoke-Verifier
if ($script:VerifyExit -ne 0) { Fail 'verify-artifact.ps1 REJECT' }

Write-Output 'VERDICT: PASS'
exit 0
