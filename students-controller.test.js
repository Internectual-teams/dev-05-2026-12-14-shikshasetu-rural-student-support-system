'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const controller = require('./students-controller');

const student = {
  student_id: 'S-1',
  name: 'Aarav',
  center: 'Gadchiroli',
  state: 'Maharashtra',
  attendance_rate: 91,
  test_score: 65,
  dropout_risk: 'HIGH',
};

test('init reports no-document without a document', () => {
  const result = controller.init();
  assert.equal(result.ok, false);
  assert.equal(result.reason, 'no-document');
});

test('init reports a missing student panel', () => {
  const result = controller.init({ document: { querySelector: () => null } });
  assert.equal(result.ok, false);
  assert.equal(result.reason, 'missing-panel');
});

test('loadStudents updates state without requiring DOM', () => {
  const result = controller.loadStudents([student]);
  assert.equal(result.ok, true);
  assert.equal(result.total, 1);
  const state = controller.getState();
  assert.equal(state.total, 1);
  assert.equal(state.summary.riskCounts.HIGH, 1);
});

test('loadDemo uses the mock API', async () => {
  controller.loadStudents([]);
  const result = await controller.loadDemo({ delay: 0 });
  assert.equal(result.ok, true);
  assert.equal(result.total, 6);
  assert.equal(controller.getState().summary.riskCounts.HIGH, 3);
});

test('loadDemo reports a mock API failure without throwing', async () => {
  controller.loadStudents([]);
  const result = await controller.loadDemo({ delay: 0, fail: true });
  assert.equal(result.ok, false);
  assert.equal(result.reason, 'mock-api-failed');
  assert.match(controller.getState().error, /unavailable/i);
});

test('reset safely restores defaults without DOM', () => {
  controller.loadStudents([student]);
  const result = controller.reset();
  assert.equal(result.ok, true);
  assert.equal(controller.getState().query, '');
  assert.equal(controller.getState().page, 1);
});
