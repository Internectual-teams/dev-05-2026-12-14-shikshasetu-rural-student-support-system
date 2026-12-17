'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const view = require('./students-view');

test('collectRefs reports a missing document', () => {
  assert.deepEqual(view.collectRefs(null), { ok: false, reason: 'no-document' });
});

test('collectRefs reports a missing student panel', () => {
  const fakeDocument = { querySelector: () => null };
  assert.deepEqual(view.collectRefs(fakeDocument), { ok: false, reason: 'missing-panel' });
});

test('render refuses missing refs or model', () => {
  assert.deepEqual(view.render(null, {}), { ok: false, reason: 'missing-refs' });
  assert.deepEqual(view.render({}, null), { ok: false, reason: 'missing-model' });
});

test('formats metrics, risk labels, and initials safely', () => {
  assert.equal(view.metricText(88, '%'), '88%');
  assert.equal(view.metricText(null, '%'), '\u2014');
  assert.equal(view.metricText(72.5, ''), '72.5');
  assert.equal(view.riskLabel('HIGH'), 'High');
  assert.equal(view.riskLabel(''), 'All risk levels');
  assert.equal(view.initials({ name: 'Meera Kothur' }), 'MK');
  assert.equal(view.initials({ name: '', student_id: 'S-9' }), 'S-');
});

test('setupHeaders handles invalid input', () => {
  assert.deepEqual(view.setupHeaders(null, () => {}), { ok: false, reason: 'missing-headers' });
});

test('syncControls handles invalid refs', () => {
  assert.deepEqual(view.syncControls(null, {}), { ok: false, reason: 'missing-refs' });
});
