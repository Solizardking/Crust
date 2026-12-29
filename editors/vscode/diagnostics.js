'use strict';

// Accept only the checker's single-line, human-readable error record.
function parseError(stderr) {
  for (const line of stderr.split(/\r?\n/)) {
    const located = /^(.*?):([1-9]\d*):([1-9]\d*): error: (.+)$/.exec(line);
    if (located) return { line: Number(located[2]), column: Number(located[3]), message: located[4] };
    const plain = /^.*?: error: (.+)$/.exec(line);
    if (plain) return { line: 1, column: 1, message: plain[1] };
  }
  return null;
}

module.exports = { parseError };
