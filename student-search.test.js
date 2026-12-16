'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { buildIndex, sortStudents, binarySearchById } = require('./student-search');

const records = [
  { student_id: ' S-2 ', name: 'Meera', center: 'Kothur', state: 'Telangana', attendance_rate: '88', test_score: '72', dropout_risk: 'high' },
  { student_id: 'S-1', name: 'Aarav', center: 'Gadchiroli', state: 'Maharashtra', attendance_rate: 91, test_score: 65, dropout_risk: 'low' },
  { student_id: 'S-2', name: 'Duplicate', center: 'X', state: 'Y', attendance_rate: 0, test_score: 0, dropout_risk: 'high' },
  { name: 'No ID' },
  null,
];

test('deduplicates by trimmed student ID and keeps the first record', () => {
  const index = buildIndex(records);
  assert.equal(index.records.length, 2);
  assert.equal(index.duplicateCount, 1);
  assert.equal(index.skipped, 2);
  assert.equal(index.findById('S-2').name, 'Meera');
  assert.equal(index.byId.get('S-2').attendance_rate, 88);
});

test('builds state, risk, and token indexes', () => {
  const index = buildIndex(records);
  assert.deepEqual([...index.byState.get('Telangana')], ['S-2']);
  assert.deepEqual([...index.byRisk.get('HIGH')], ['S-2']);
  assert.ok(index.tokenIndex.get('meera').has('S-2'));
  assert.ok(index.tokenIndex.get('kothur').has('S-2'));
});

test('does not mutate the caller array', () => {
  const input = records.slice();
  buildIndex(input);
  assert.deepEqual(input, records);
});

test('empty and whitespace queries return all filtered records', () => {
  const index = buildIndex(records);
  assert.equal(index.search('').total, 2);
  assert.equal(index.search('   ').total, 2);
  assert.equal(index.search('   ').emptyQuery, true);
});

test('search is case-insensitive and matches name, center, state, and ID', () => {
  const index = buildIndex(records);
  assert.deepEqual(index.search('MEERA').items.map((s) => s.student_id), ['S-2']);
  assert.deepEqual(index.search('gadchiroli').items.map((s) => s.student_id), ['S-1']);
  assert.deepEqual(index.search('s-1').items.map((s) => s.student_id), ['S-1']);
});

test('state and risk filters compose', () => {
  const index = buildIndex(records);
  assert.equal(index.search('', { state: 'Telangana' }).total, 1);
  assert.equal(index.search('', { risk: 'LOW' }).total, 1);
  assert.equal(index.search('', { state: 'Telangana', risk: 'LOW' }).total, 0);
});

test('sorting is stable, risk-aware, and puts missing values last', () => {
  const rows = [
    { student_id: 'A', name: 'Zoya', dropout_risk: 'MEDIUM', test_score: 80 },
    { student_id: 'B', name: 'Aarav', dropout_risk: 'HIGH', test_score: null },
    { student_id: 'C', name: 'Meera', dropout_risk: 'LOW', test_score: 80 },
  ];
  assert.deepEqual(sortStudents(rows, 'name', 'asc').map((s) => s.student_id), ['B', 'C', 'A']);
  assert.deepEqual(sortStudents(rows, 'risk', 'asc').map((s) => s.student_id), ['B', 'A', 'C']);
  assert.deepEqual(sortStudents(rows, 'score', 'desc').map((s) => s.student_id), ['A', 'C', 'B']);
});

test('binary search finds an exact ID', () => {
  assert.equal(binarySearchById(['S-1', 'S-2', 'S-3'], 'S-2'), 1);
  assert.equal(binarySearchById(['S-1', 'S-2', 'S-3'], 'S-9'), -1);
});

test('summaries report averages and counts without NaN', () => {
  const summary = buildIndex(records).summarize();
  assert.equal(summary.total, 2);
  assert.equal(summary.averageAttendance, 89.5);
  assert.equal(summary.riskCounts.HIGH, 1);
  assert.equal(summary.stateCounts.Telangana, 1);
});

test('pagination clamps pages and returns a page slice', () => {
  const index = buildIndex(records);
  const result = index.search('', { page: 99, pageSize: 1 });
  assert.equal(result.page, 2);
  assert.equal(result.pageCount, 2);
  assert.equal(result.items.length, 1);
});

test('exports the pure data layer surface', () => {
  const api = require('./student-search');
  assert.equal(typeof api.buildIndex, 'function');
  assert.equal(typeof api.normalizeStudent, 'function');
  assert.equal(typeof api.sortStudents, 'function');
  assert.equal(typeof api.binarySearchById, 'function');
  assert.equal(api.loadStudents, undefined);
  assert.equal(api.loadDemo, undefined);
});
