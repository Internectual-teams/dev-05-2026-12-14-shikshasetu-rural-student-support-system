'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { listStudents, MOCK_STUDENTS } = require('./students-mock-api');

test('listStudents resolves offline mock records', async () => {
  const response = await listStudents({ delay: 0 });
  assert.equal(response.meta.source, 'mock');
  assert.equal(response.meta.count, 6);
  assert.equal(response.records.length, 6);
  assert.equal(response.records.filter((student) => student.dropout_risk === 'HIGH').length, 3);
});

test('listStudents returns defensive copies', async () => {
  const first = await listStudents({ delay: 0 });
  first.records[0].name = 'Changed';
  const second = await listStudents({ delay: 0 });
  assert.notEqual(second.records[0].name, 'Changed');
});

test('listStudents simulates an API failure', async () => {
  await assert.rejects(listStudents({ delay: 0, fail: true }), /unavailable/i);
});

test('listStudents defaults invalid options safely', async () => {
  const response = await listStudents(null);
  assert.equal(response.records.length, 6);
});

test('exports the mock records', () => {
  assert.equal(MOCK_STUDENTS.length, 6);
  assert.equal(MOCK_STUDENTS[0].student_id, 'S-1001');
});
