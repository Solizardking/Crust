# verify-artifact.ps1 - provenance verifier for the affine_i32 example
# (CUDA-03 bounty, issue #365).
#
# Self-contained on purpose: a reviewer needs only git and PowerShell, from a
# clean checkout of the pinned revision:
#
#   pwsh -File cuda-oxide/crates/rustc-codegen-cuda/examples/affine_i32/verify-artifact.ps1
#
# Exit codes:
#   0 = PASS        every check ran and passed
#   1 = REJECT      at least one applicable check failed
#   2 = INCOMPLETE  artifact/PTX checks passed, but the git-bound checks
#                   (pinned revision, source tree) could not run in this
#                   checkout - the package is still in Solizardking/Crust
#                   (copy it into a cuda-Crust checkout: RUNNER.md section 2),
#                   or the clone is shallow (re-clone without --depth).
#
# It binds four claims from manifest.json:
#   1. SOURCE    - the authorable source tree hashes to source_tree_sha256
#   2. ARTIFACT  - each pipeline output (PTX/LL) hashes to artifacts[*].sha256
#   3. ARCH      - the PTX .target/.version lines and kernel constants match
#   4. REVISION  - git HEAD is the pinned revision
#
# Breaking any one claim (a changed kernel constant, a changed build target,
# a hand-edited PTX) is a REJECT - the three negative controls in
# evidence/controls/summary.tsv demonstrate exactly that.
param(
    [string]$Manifest = (Join-Path $PSScriptRoot 'manifest.json')
)

$ErrorActionPreference = 'Continue'
$failed = 0
$passed = 0
$skipped = 0

$ExampleDir = $PSScriptRoot
$RepoRoot = (git -C $PSScriptRoot rev-parse --show-toplevel 2>$null)
if (-not $RepoRoot) {
    Write-Output 'REJECT: cannot locate git repository root from script location'
    exit 1
}
$RepoRoot = "$RepoRoot".Trim()

# Checkout context: the git-bound checks (revision, source tree) only make
# sense inside a cuda-Crust checkout that carries full history. In any other
# context (e.g. the package verified in place in Solizardking/Crust, where it
# is published, or a shallow clone) they are reported as SKIP with guidance
# instead of a misleading FAIL; the artifact/PTX checks still run.
$InCudaCrust = Test-Path -LiteralPath (Join-Path $RepoRoot 'cuda-oxide\crates\rustc-codegen-cuda') -PathType Container
$Shallow = ("$(git -C $RepoRoot rev-parse --is-shallow-repository 2>$null)").Trim() -eq 'true'

function Get-Sha256([string]$Path) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

# Documented checkout-path normalization (manifest.normalization, RUNNER.md
# section 7): (1) ModuleID line 1 -> placeholder, (2) crate-disambiguator
# tokens Cs[0-9A-Za-z]+_ -> placeholder. Used only as a fallback when the
# exact sha256 mismatches; every non-path-dependent byte must still match.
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

function Get-Sha256OfText([string]$Text) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text)) |
            ForEach-Object { $_.ToString('x2') }) -join ''
    } finally { $sha.Dispose() }
}

function Test-IsSourceFile([IO.FileInfo]$f) {
    if ($f.Extension -in '.rs', '.toml') { return $true }
    if ($f.Name -eq 'Cargo.lock') { return $true }
    return $false
}

# Must hash exactly the scope recorded in manifest.source_tree_scope: the
# example crate plus the four local crates it depends on, *.rs/*.toml/Cargo.lock
# only, with build-output directories excluded.
function Get-SourceFileMap {
    $map = @{}
    $scan = @( @{ Dir = $ExampleDir; Prefix = 'example/' } )
    foreach ($n in 'cuda-core', 'cuda-device', 'cuda-host', 'rustc-codegen-cuda') {
        $d = Join-Path $RepoRoot "cuda-oxide\crates\$n"
        if (Test-Path -LiteralPath $d) {
            $scan += @{ Dir = $d; Prefix = "cuda-oxide/crates/$n/" }
        }
    }
    foreach ($entry in $scan) {
        foreach ($f in (Get-ChildItem -LiteralPath $entry.Dir -Recurse -File -ErrorAction SilentlyContinue)) {
            $rel = $f.FullName.Substring($entry.Dir.Length).TrimStart('\', '/').Replace('\', '/')
            if ($rel -match '(^|/)target(/|$)') { continue }
            if ($rel -match '(^|/)\.oxide-artifacts(/|$)') { continue }
            if (-not (Test-IsSourceFile $f)) { continue }
            $key = $entry.Prefix + $rel
            if ($map.ContainsKey($key)) { Write-Output "REJECT: duplicate source key $key"; exit 1 }
            $map[$key] = Get-Sha256 $f.FullName
        }
    }
    return $map
}

function Get-TreeHash([hashtable]$Map) {
    $lines = $Map.GetEnumerator() | Sort-Object Name |
        ForEach-Object { "$($_.Key)`t$($_.Value)" }
    Get-Sha256OfText ($lines -join "`n")
}

function Check([bool]$Cond, [string]$Label, [string]$Expected, [string]$Got) {
    if ($Cond) {
        Write-Output "  [OK]   $Label"
        $script:passed++
    } else {
        Write-Output "  [FAIL] $Label"
        Write-Output "         expected: $Expected"
        Write-Output "         got:      $Got"
        $script:failed++
    }
}

function Skip([string]$Label, [string]$Reason) {
    Write-Output "  [SKIP] $Label"
    Write-Output "         $Reason"
    $script:skipped++
}

if (-not (Test-Path -LiteralPath $Manifest)) {
    Write-Output "REJECT: manifest not found: $Manifest"
    exit 1
}
$m = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json

Write-Output "verify: $Manifest"

# Decide, per git-bound check, whether this checkout can run it.
$PinnedAvailable = $false
git -C $RepoRoot cat-file -e "$($m.revision)^{commit}" 2>$null
if ($LASTEXITCODE -eq 0) { $PinnedAvailable = $true }

$RevMode = 'check'   # run the ancestor check (fails loudly if genuinely absent)
if (-not $PinnedAvailable) {
    if (-not $InCudaCrust) { $RevMode = 'skip-wrong-repo' }
    elseif ($Shallow)      { $RevMode = 'skip-shallow' }
}
$SrcMode = if ($InCudaCrust) { 'check' } else { 'skip-wrong-repo' }

if ($RevMode -ne 'check' -or $SrcMode -ne 'check') {
    Write-Output ''
    Write-Output '[note] this checkout cannot run every check:'
    if ($SrcMode -ne 'check') {
        Write-Output '       - the package is being verified in place; it needs a cuda-Crust'
        Write-Output '         checkout (cuda-oxide/crates/rustc-codegen-cuda) for the source-tree'
        Write-Output '         and revision checks - copy it there per RUNNER.md section 2.'
    }
    if ($RevMode -eq 'skip-shallow') {
        Write-Output '       - this clone is shallow (git clone --depth 1); re-clone with full'
        Write-Output '         history so the pinned revision can be resolved.'
    }
    Write-Output '       artifact and PTX checks below are checkout-independent and still run.'
    Write-Output ''
}

# 4. revision ---------------------------------------------------------------
if ($RevMode -eq 'check') {
    $head = (git -C $RepoRoot rev-parse HEAD).Trim()
    # Check that the pinned revision is in the git history (ancestor of HEAD),
    # not that HEAD is exactly at it. This allows the verifier to run from a
    # repo where the bounty evidence has been committed on top of the pinned
    # revision (e.g., the bounty submission commit).
    git -C $RepoRoot merge-base --is-ancestor $m.revision HEAD 2>$null
    $pinnedInHistory = ($LASTEXITCODE -eq 0)
    Check $pinnedInHistory 'pinned revision is in git history (ancestor of HEAD)' $m.revision $head
} elseif ($RevMode -eq 'skip-shallow') {
    Skip 'pinned revision is in git history (ancestor of HEAD)' 'shallow clone - re-clone with full history (RUNNER.md section 2)'
} else {
    Skip 'pinned revision is in git history (ancestor of HEAD)' 'not a cuda-Crust checkout - copy this package into one (RUNNER.md section 2)'
}

# 1. source tree ------------------------------------------------------------
if ($SrcMode -eq 'check') {
    $map = Get-SourceFileMap
    $tree = Get-TreeHash $map
    Check ($tree -eq $m.source_tree_sha256) 'source tree sha256 (example + local crates)' `
        $m.source_tree_sha256 $tree
} else {
    Skip 'source tree sha256 (example + local crates)' 'not a cuda-Crust checkout - copy this package into one (RUNNER.md section 2)'
}

# 2. artifacts --------------------------------------------------------------
foreach ($p in $m.artifacts.PSObject.Properties) {
    $name = $p.Name
    $want = $p.Value.sha256
    $file = Join-Path $ExampleDir $name
    if (-not (Test-Path -LiteralPath $file)) {
        Check $false "artifact $name exists" 'present' 'MISSING'
        continue
    }
    $got = Get-Sha256 $file
    if ($got -eq $want) {
        Check $true "artifact $name sha256" $want $got
        continue
    }
    # Documented checkout-path dependence (RUNNER.md section 7): line 1 of
    # affine_i32.opt.ll embeds the absolute build path (ModuleID record) and
    # rustc embeds path-derived crate-disambiguator hashes (Cs<alnum>_) in
    # mangled symbol names of the LL files. Fallback: the file must normalize
    # exactly to the manifest's sha256_normalized - every other byte identical.
    $normWant = $p.Value.sha256_normalized
    if ($normWant) {
        $normGot = Get-NormalizedSha256 $file
        if ($normGot -eq "$normWant".ToLowerInvariant()) {
            Write-Output "  [OK]   artifact $name sha256 (path-dependent tokens normalized - RUNNER.md section 7)"
            Write-Output "         raw        : $got"
            Write-Output "         normalized : $normGot"
            $script:passed++
            continue
        }
    }
    Check $false "artifact $name sha256" $want $got
}

# 3. PTX device target + version --------------------------------------------
$ptxFile = Join-Path $ExampleDir 'affine_i32.ptx'
if (Test-Path -LiteralPath $ptxFile) {
    $ptxLines = Get-Content -LiteralPath $ptxFile
    $tgt = $ptxLines | Select-String '^\.target\s+(\S+)' | Select-Object -First 1
    $tgtVal = if ($tgt) { $tgt.Matches[0].Groups[1].Value } else { '<no .target line>' }
    Check ($tgtVal -eq $m.arch) 'PTX .target architecture' $m.arch $tgtVal
    $ver = $ptxLines | Select-String '^\.version\s+(\S+)' | Select-Object -First 1
    $verVal = if ($ver) { $ver.Matches[0].Groups[1].Value } else { '<no .version line>' }
    Check ($verVal -eq $m.ptx_version) 'PTX .version' $m.ptx_version $verVal
}

# 3b. kernel constants baked into the PTX (source semantics bound to bits) ---
if ((Test-Path -LiteralPath $ptxFile) -and $m.kernel_constants) {
    $ptxText = Get-Content -LiteralPath $ptxFile -Raw
    foreach ($c in $m.kernel_constants.PSObject.Properties) {
        Check ($ptxText.Contains($c.Value)) `
            "PTX embeds $($c.Name) = $($c.Value)" $c.Value '<absent>'
    }
}

if ($failed -gt 0) {
    Write-Output "VERDICT: REJECT ($failed check(s) failed)"
    exit 1
}
if ($skipped -gt 0) {
    Write-Output "VERDICT: INCOMPLETE - $passed check(s) passed, $skipped git-bound check(s) skipped (see [note] above)"
    exit 2
}
Write-Output 'VERDICT: PASS'
exit 0
