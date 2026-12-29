'use strict';
const vscode = require('vscode');
const { execFile } = require('node:child_process');
const path = require('node:path');
const { parseError } = require('./diagnostics');

function activate(context) {
  const findings = vscode.languages.createDiagnosticCollection('crust');
  const pending = new Map();
  let serial = 0;
  function clear(doc) {
    pending.get(doc.uri.toString())?.child.kill();
    pending.delete(doc.uri.toString());
    findings.delete(doc.uri);
  }
  function check(doc) {
    clear(doc);
    if (doc.languageId !== 'crust' || doc.uri.scheme !== 'file' ||
        doc.isDirty || !vscode.workspace.isTrusted) return;
    const executable = vscode.workspace.getConfiguration('crust').get('executable');
    if (!executable || !path.isAbsolute(executable)) return;
    const key = doc.uri.toString(), id = ++serial, version = doc.version;
    const child = execFile(executable, ['check', doc.uri.fsPath], {
      cwd: context.extensionPath, shell: false, windowsHide: true,
      timeout: 5000, maxBuffer: 128 * 1024
    }, (error, _stdout, stderr) => {
      if (pending.get(key)?.id !== id) return;
      pending.delete(key);
      if (doc.version !== version || doc.isClosed || doc.isDirty) return;
      if (!error) return;
      const parsed = typeof error.code === 'number' ? parseError(stderr) : null;
      const ln = Math.min((parsed?.line ?? 1) - 1, doc.lineCount - 1);
      const line = doc.lineAt(ln).text;
      // Crust columns count Unicode code points; the editor uses UTF-16.
      const col = Array.from(line).slice(0, (parsed?.column ?? 1) - 1).join('').length;
      const range = new vscode.Range(ln, col, ln, Math.min(line.length, col + 1));
      const item = new vscode.Diagnostic(range, parsed?.message ?? 'Could not run the Crust checker. Check the installed binary path and version.',
        parsed ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning);
      item.source = 'Crust';
      findings.set(doc.uri, [item]);
    });
    pending.set(key, { id, child });
  }
  const checkOpen = () => vscode.workspace.textDocuments.forEach(check);
  context.subscriptions.push(findings,
    vscode.workspace.onDidOpenTextDocument(check),
    vscode.workspace.onDidSaveTextDocument(check),
    vscode.workspace.onDidCloseTextDocument(clear),
    vscode.workspace.onDidChangeTextDocument(e => { if (e.contentChanges.length) clear(e.document); }),
    vscode.workspace.onDidGrantWorkspaceTrust(checkOpen),
    vscode.workspace.onDidChangeConfiguration(e => { if (e.affectsConfiguration('crust.executable')) checkOpen(); }),
    { dispose() { for (const {child} of pending.values()) child.kill(); pending.clear(); } });
  checkOpen();
}

module.exports = { activate };
