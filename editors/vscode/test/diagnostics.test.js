'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { parseError } = require('../diagnostics');
test('parses Windows paths, drive letters, and UTF-8 error text', () => {
  assert.deepEqual(parseError('C:\\work\\foo.crust:3:8: error: expected ∀\r\n'),
    {line: 3, column: 8, message: 'expected ∀'});
});
test('supports unlocated errors and ignores tracebacks', () => {
  assert.deepEqual(parseError('sample.crust: error: missing source'),
    {line: 1, column: 1, message: 'missing source'});
  assert.equal(parseError('Traceback'), null);
});
