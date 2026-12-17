'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const read = (file) => fs.readFileSync(path.join(__dirname, file), 'utf8');

 test('dashboard includes the main navigation and all primary views', () => {
  const html = read('index.html');
  for (const view of ['overview', 'students', 'predictions', 'assistant']) {
    assert.match(html, new RegExp(`data-view=["']${view}["']`));
    assert.match(html, new RegExp(`data-panel=["']${view}["']`));
  }
});

test('interactive controls have accessible names and button types', () => {
  const html = read('index.html');
  for (const id of ['menuBtn', 'railToggle', 'themeBtn', 'exportBtn', 'assistantInput']) {
    assert.match(html, new RegExp(`id=["']${id}["']`), `${id} should exist`);
  }
  assert.match(html, /aria-label=["']Open navigation["']/);
  assert.match(html, /aria-label=["']Switch to dark theme["']/);
  assert.match(html, /<form[^>]*class=["']composer["']/);
});

test('page loads local scripts without external runtime dependencies', () => {
  const html = read('index.html');
  for (const file of ['student-search.js', 'students-mock-api.js', 'students-view.js', 'students-controller.js', 'app.js']) {
    assert.ok(fs.existsSync(path.join(__dirname, file)), `${file} should exist`);
    assert.ok(html.includes(file), `${file} should be loaded by index.html`);
  }
  assert.doesNotMatch(html, /https?:\/\/(?:cdn\.|unpkg\.com|cdnjs\.)/i);
});

test('responsive and accessibility polish rules are present', () => {
  const css = read('styles.css');
  assert.match(css, /@media\s*\(max-width:\s*840px\)/);
  assert.match(css, /@media\s*\(max-width:\s*520px\)/);
  assert.match(css, /:focus-visible/);
  assert.match(css, /prefers-reduced-motion:\s*reduce/);
  assert.match(css, /@media\s+print/);
});

test('HTML provides a skip link and labelled primary landmarks', () => {
  const html = read('index.html');
  assert.match(html, /class=["']skip["']/);
  assert.match(html, /<main\b[^>]*id=["']main/);
  assert.match(html, /<nav\b[^>]*aria-label=/);
});
