# Crust for VS Code

Syntax highlighting and starter snippets for `.crust` files work without a
runtime. In a trusted workspace, set **Crust: Executable** in User Settings
to the absolute path of your installed Crust binary (`crust.exe` on Windows).
Diagnostics come from `crust check` on file open and save. The extension
does not run Lean proofs, download executables, or send source to a service.

Snippet prefixes: `crust-spec`, `crust-fn`, and `crust-obligation`.
