const index = ShikshaSetuStudents.buildIndex(records);

index.search('meera', {
  state: 'Telangana',
  risk: 'HIGH',
  sortKey: 'score',
  direction: 'desc',
  page: 1,
});

ShikshaSetuStudents.loadStudents(records);
ShikshaSetuStudents.loadDemo();
ShikshaSetuStudents.clearStudents();
ShikshaSetuStudents.getState();
<details>
<summary><strong>Full file: core_ui/js/student-search.js</strong></summary>
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ShikshaSetuStudents = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const RISK_RANK = { HIGH: 3, MEDIUM: 2, LOW: 1 };
  const SORT_KEYS = {
    student: 'name',
    name: 'name',
    center: 'center',
    state: 'state',
    attendance: 'attendance_rate',
    score: 'test_score',
    risk: 'dropout_risk',
  };

  function collapseText(value) {
    return String(value === null || value === undefined ? '' : value)
      .trim()
      .replace(/\s+/g, ' ');
  }

  function foldText(value) {
    return collapseText(value)
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
  }

  function parseNumber(value) {
    if (value === null || value === undefined || value === '') return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function normalizeRisk(value) {
    const risk = collapseText(value).toUpperCase();
    return Object.prototype.hasOwnProperty.call(RISK_RANK, risk) ? risk : null;
  }

  function normalizeStudent(record) {
    if (!record || typeof record !== 'object') return null;

    const studentId = collapseText(
      record.student_id !== undefined ? record.student_id : record.studentId !== undefined ? record.studentId : record.id
    );
    if (!studentId) return null;

    return {
      student_id: studentId,
      name: collapseText(record.name),
      center: collapseText(record.center),
      state: collapseText(record.state),
      attendance_rate: parseNumber(
        record.attendance_rate !== undefined ? record.attendance_rate : record.attendance
      ),
      test_score: parseNumber(record.test_score !== undefined ? record.test_score : record.score),
      dropout_risk: normalizeRisk(
        record.dropout_risk !== undefined ? record.dropout_risk : record.risk
      ),
    };
  }

  function addToMapSet(map, key, value) {
    if (!key) return;
    if (!map.has(key)) map.set(key, new Set());
    map.get(key).add(value);
  }

  function tokenizeStudent(student) {
    return new Set(
      foldText(`${student.student_id} ${student.name} ${student.center} ${student.state}`)
        .split(/[^a-z0-9]+/)
        .filter(Boolean)
    );
  }

  function intersectSets(sets) {
    if (!sets.length) return new Set();
    const ordered = sets.slice().sort((a, b) => a.size - b.size);
    const [smallest, ...rest] = ordered;
    const result = new Set();
    for (const value of smallest) {
      if (rest.every((set) => set.has(value))) result.add(value);
    }
    return result;
  }

  function sortableValue(student, key) {
    if (key === 'name') return collapseText(student.name || student.student_id);
    if (key === 'dropout_risk') return RISK_RANK[student.dropout_risk] || 0;
    return student[key];
  }

  function missingSortValue(value, key) {
    if (key === 'dropout_risk') return !value;
    if (value === null || value === undefined) return true;
    return typeof value === 'string' && value.trim() === '';
  }

  function compareStudents(a, b, key, direction) {
    const aValue = sortableValue(a, key);
    const bValue = sortableValue(b, key);
    const aMissing = missingSortValue(aValue, key);
    const bMissing = missingSortValue(bValue, key);

    if (aMissing && bMissing) return 0;
    if (aMissing) return 1;
    if (bMissing) return -1;

    let result;
    if (key === 'dropout_risk') {
      result = bValue - aValue;
    } else if (key === 'attendance_rate' || key === 'test_score') {
      result = aValue - bValue;
    } else {
      const aText = foldText(aValue);
      const bText = foldText(bValue);
      result = aText < bText ? -1 : aText > bText ? 1 : 0;
    }

    return direction === 'desc' ? -result : result;
  }

  function stableSort(records, compare) {
    if (records.length < 2) return records.slice();
    const middle = Math.floor(records.length / 2);
    const left = stableSort(records.slice(0, middle), compare);
    const right = stableSort(records.slice(middle), compare);
    const merged = [];
    let leftIndex = 0;
    let rightIndex = 0;

    while (leftIndex < left.length && rightIndex < right.length) {
      if (compare(left[leftIndex], right[rightIndex]) <= 0) {
        merged.push(left[leftIndex]);
        leftIndex += 1;
      } else {
        merged.push(right[rightIndex]);
        rightIndex += 1;
      }
    }

    return merged.concat(left.slice(leftIndex), right.slice(rightIndex));
  }

  function sortStudents(records, key, direction) {
    const list = Array.isArray(records) ? records.slice() : [];
    const sortKey = Object.prototype.hasOwnProperty.call(SORT_KEYS, key) ? SORT_KEYS[key] : SORT_KEYS.name;
    const order = direction === 'desc' ? 'desc' : 'asc';
    return stableSort(list, (a, b) => compareStudents(a, b, sortKey, order));
  }

  function binarySearchById(sortedIds, targetId) {
    if (!Array.isArray(sortedIds)) return -1;
    const target = collapseText(targetId);
    if (!target) return -1;

    let low = 0;
    let high = sortedIds.length - 1;
    while (low <= high) {
      const middle = (low + high) >> 1;
      const value = collapseText(sortedIds[middle]);
      if (value === target) return middle;
      if (value < target) low = middle + 1;
      else high = middle - 1;
    }
    return -1;
  }

  function positiveInteger(value, fallback) {
    const number = Number(value);
    return Number.isFinite(number) && number > 0 ? Math.floor(number) : fallback;
  }

  class StudentIndex {
    constructor(records, duplicateCount, skipped) {
      this.records = records;
      this.duplicateCount = duplicateCount;
      this.skipped = skipped;
      this.byId = new Map();
      this.byState = new Map();
      this.byRisk = new Map();
      this.tokenIndex = new Map();

      for (const student of records) {
        this.byId.set(student.student_id, student);
        addToMapSet(this.byState, student.state, student.student_id);
        addToMapSet(this.byRisk, student.dropout_risk, student.student_id);
        for (const token of tokenizeStudent(student)) {
          addToMapSet(this.tokenIndex, token, student.student_id);
        }
      }
    }

    findById(id) {
      const key = collapseText(id);
      return key ? this.byId.get(key) || null : null;
    }

    search(query, options) {
      const settings = options || {};
      const text = collapseText(query);
      const state = collapseText(settings.state);
      const risk = normalizeRisk(settings.risk);
      const hasState = state && !/^all\b/i.test(state);
      const hasRisk = Boolean(risk);
      let candidates = null;

      if (text) {
        const tokens = [...new Set(foldText(text).split(/[^a-z0-9]+/).filter(Boolean))];
        if (tokens.length) {
          const sets = tokens.map((token) => this.tokenIndex.get(token)).filter(Boolean);
          candidates = sets.length === tokens.length ? intersectSets(sets) : new Set();
        }
      }

      if (hasState) {
        const stateIds = this.byState.get(state) || new Set();
        candidates = candidates ? intersectSets([candidates, stateIds]) : new Set(stateIds);
      }

      if (hasRisk) {
        const riskIds = this.byRisk.get(risk) || new Set();
        candidates = candidates ? intersectSets([candidates, riskIds]) : new Set(riskIds);
      }

      const pool = candidates
        ? [...candidates].map((id) => this.byId.get(id)).filter(Boolean)
        : this.records.slice();
      const sorted = sortStudents(pool, settings.sortKey, settings.direction);
      const pageSize = positiveInteger(settings.pageSize, 8);
      const pageCount = Math.max(1, Math.ceil(sorted.length / pageSize));
      const page = Math.min(positiveInteger(settings.page, 1), pageCount);
      const start = (page - 1) * pageSize;

      return {
        items: sorted.slice(start, start + pageSize),
        total: sorted.length,
        page,
        pageCount,
        pageSize,
        emptyQuery: text === '',
        duplicateCount: this.duplicateCount,
        skipped: this.skipped,
      };
    }

    summarize() {
      const riskCounts = { HIGH: 0, MEDIUM: 0, LOW: 0, UNKNOWN: 0 };
      const stateCounts = {};
      let attendanceSum = 0;
      let attendanceCount = 0;
      let scoreSum = 0;
      let scoreCount = 0;

      for (const student of this.records) {
        if (Number.isFinite(student.attendance_rate)) {
          attendanceSum += student.attendance_rate;
          attendanceCount += 1;
        }
        if (Number.isFinite(student.test_score)) {
          scoreSum += student.test_score;
          scoreCount += 1;
        }
        const risk = student.dropout_risk || 'UNKNOWN';
        riskCounts[risk] = (riskCounts[risk] || 0) + 1;
        const state = student.state || 'Unknown';
        stateCounts[state] = (stateCounts[state] || 0) + 1;
      }

      return {
        total: this.records.length,
        averageAttendance: attendanceCount ? attendanceSum / attendanceCount : null,
        averageScore: scoreCount ? scoreSum / scoreCount : null,
        riskCounts,
        stateCounts,
      };
    }
  }

  function buildIndex(records) {
    const source = Array.isArray(records) ? records : [];
    const seen = new Set();
    const clean = [];
    let duplicateCount = 0;
    let skipped = 0;

    for (const record of source) {
      const student = normalizeStudent(record);
      if (!student) {
        skipped += 1;
        continue;
      }
      if (seen.has(student.student_id)) {
        duplicateCount += 1;
        continue;
      }
      seen.add(student.student_id);
      clean.push(student);
    }

    return new StudentIndex(clean, duplicateCount, skipped);
  }

  const PAGE_SIZE = 5;
  const DEMO_STUDENTS = [
    { student_id: 'S-1001', name: 'Aarav Patil', center: 'Gadchiroli', state: 'Maharashtra', attendance_rate: 91, test_score: 68, dropout_risk: 'LOW' },
    { student_id: 'S-1002', name: 'Meera Kothur', center: 'Kothur', state: 'Telangana', attendance_rate: 88, test_score: 72, dropout_risk: 'HIGH' },
    { student_id: 'S-1003', name: 'Rohan Das', center: 'Kalahandi', state: 'Odisha', attendance_rate: 74, test_score: 55, dropout_risk: 'HIGH' },
    { student_id: 'S-1004', name: 'Ananya Rao', center: 'Warangal', state: 'Telangana', attendance_rate: 96, test_score: 84, dropout_risk: 'LOW' },
    { student_id: 'S-1005', name: 'Imran Shaikh', center: 'Nanded', state: 'Maharashtra', attendance_rate: 82, test_score: 63, dropout_risk: 'MEDIUM' },
    { student_id: 'S-1006', name: 'Sunita Majhi', center: 'Koraput', state: 'Odisha', attendance_rate: 69, test_score: 48, dropout_risk: 'HIGH' },
  ];

  const viewState = {
    index: buildIndex([]),
    query: '',
    stateFilter: '',
    riskFilter: '',
    sortKey: 'student',
    direction: 'asc',
    page: 1,
    refs: null,
    mounted: false,
  };

  function getState() {
    return {
      query: viewState.query,
      state: viewState.stateFilter,
      risk: viewState.riskFilter,
      sortKey: viewState.sortKey,
      direction: viewState.direction,
      page: viewState.page,
      total: viewState.index.records.length,
      summary: viewState.index.summarize(),
    };
  }

  function loadStudents(records) {
    viewState.index = buildIndex(records);
    viewState.query = '';
    viewState.stateFilter = '';
    viewState.riskFilter = '';
    viewState.sortKey = 'student';
    viewState.direction = 'asc';
    viewState.page = 1;
    if (viewState.refs) syncControls();
    render();
    return getState();
  }

  function loadDemo() {
    return loadStudents(DEMO_STUDENTS);
  }

  function clearStudents() {
    return loadStudents([]);
  }

  function riskLabel(risk) {
    if (!risk) return 'All risk levels';
    return risk.charAt(0) + risk.slice(1).toLowerCase();
  }

  function populateStates(refs) {
    const states = [...viewState.index.byState.keys()].sort((a, b) => a.localeCompare(b));
    const signature = states.join('\u0001');
    if (refs.stateSignature !== signature) {
      const all = document.createElement('option');
      all.value = '';
      all.textContent = 'All states';
      const options = states.map((stateName) => {
        const option = document.createElement('option');
        option.value = stateName;
        option.textContent = stateName;
        return option;
      });
      refs.stateSelect.replaceChildren(all, ...options);
      refs.stateSignature = signature;
    }
    if (refs.stateSelect.value !== viewState.stateFilter) {
      refs.stateSelect.value = viewState.stateFilter;
    }
  }

  function syncControls() {
    if (!viewState.refs) return;
    const refs = viewState.refs;
    populateStates(refs);
    refs.searchInput.value = viewState.query;
    refs.stateSelect.value = viewState.stateFilter;
    refs.riskSelect.value = riskLabel(viewState.riskFilter);
  }

  function resetFilters() {
    viewState.query = '';
    viewState.stateFilter = '';
    viewState.riskFilter = '';
    viewState.sortKey = 'student';
    viewState.direction = 'asc';
    viewState.page = 1;
    syncControls();
    render();
  }

  function toggleSort(key) {
    if (viewState.sortKey === key) {
      viewState.direction = viewState.direction === 'asc' ? 'desc' : 'asc';
    } else {
      viewState.sortKey = key;
      viewState.direction = key === 'student' || key === 'center' || key === 'state' ? 'asc' : 'desc';
    }
    viewState.page = 1;
    render();
  }

  function setupHeaders(headers) {
    const keys = {
      student: 'student',
      center: 'center',
      state: 'state',
      attendance: 'attendance',
      score: 'score',
      risk: 'risk',
    };

    for (const header of headers) {
      const label = header.textContent.trim();
      const key = keys[label.toLowerCase()];
      if (!key) continue;

      header.dataset.sortKey = key;
      header.dataset.label = label;
      header.tabIndex = 0;
      header.setAttribute('role', 'button');
      header.setAttribute('aria-sort', 'none');
      header.title = `Sort by ${label}`;
      header.addEventListener('click', () => toggleSort(key));
      header.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          toggleSort(key);
        }
      });
    }
  }

  function updateSortHeaders(refs) {
    for (const header of refs.headers) {
      const key = header.dataset.sortKey;
      if (!key) continue;
      const active = key === viewState.sortKey;
      header.setAttribute(
        'aria-sort',
        active ? (viewState.direction === 'asc' ? 'ascending' : 'descending') : 'none'
      );
      let mark = header.querySelector('.sort-mark');
      if (!mark) {
        mark = document.createElement('span');
        mark.className = 'sort-mark';
        mark.setAttribute('aria-hidden', 'true');
        mark.style.marginLeft = '4px';
        header.append(mark);
      }
      mark.textContent = active ? (viewState.direction === 'asc' ? '\u2191' : '\u2193') : '';
    }
  }

  function initials(student) {
    const source = student.name || student.student_id;
    const parts = source.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0].charAt(0) + parts[1].charAt(0)).toUpperCase();
    return source.slice(0, 2).toUpperCase();
  }

  function avatarColor(student) {
    const palette = ['#dfedb8', '#e5d9fa', '#ffddc9', '#f7c8c4', '#d7e6f5'];
    let hash = 0;
    for (const character of student.student_id) hash = (hash + character.charCodeAt(0)) % palette.length;
    return palette[hash];
  }

  function metricText(value, suffix) {
    if (!Number.isFinite(value)) return '\u2014';
    return (Number.isInteger(value) ? String(value) : value.toFixed(1)) + suffix;
  }

  function textCell(text, className) {
    const cell = document.createElement('td');
    if (className) cell.className = className;
    cell.textContent = text;
    return cell;
  }

  function studentCell(student) {
    const cell = document.createElement('td');
    const wrap = document.createElement('div');
    wrap.className = 'student-cell';

    const avatar = document.createElement('span');
    avatar.className = 'mini-avatar';
    avatar.style.background = avatarColor(student);
    avatar.textContent = initials(student);

    const text = document.createElement('div');
    const name = document.createElement('b');
    name.textContent = student.name || student.student_id;
    const id = document.createElement('small');
    id.textContent = student.student_id;
    text.append(name, id);
    wrap.append(avatar, text);
    cell.append(wrap);
    return cell;
  }

  function riskCell(risk) {
    const cell = document.createElement('td');
    if (!risk) {
      cell.textContent = '\u2014';
      return cell;
    }
    const badge = document.createElement('span');
    badge.className = `risk ${risk.toLowerCase()}`;
    badge.textContent = riskLabel(risk);
    cell.append(badge);
    return cell;
  }

  function renderEmpty(tbody, title, message) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 6;
    const empty = document.createElement('div');
    empty.className = 'empty-state';
    const heading = document.createElement('b');
    heading.textContent = title;
    const detail = document.createElement('span');
    detail.textContent = message;
    empty.append(heading, detail);
    cell.append(empty);
    row.append(cell);
    tbody.append(row);
  }

  function renderRows(refs, result) {
    refs.tbody.replaceChildren();
    if (viewState.index.records.length === 0) {
      renderEmpty(refs.tbody, 'No student records', 'Connect the student dataset to populate this table.');
      return;
    }
    if (result.total === 0) {
      renderEmpty(refs.tbody, 'No matching students', 'Try a different search or reset the filters.');
      return;
    }

    for (const student of result.items) {
      const row = document.createElement('tr');
      row.append(
        studentCell(student),
        textCell(student.center || '\u2014'),
        textCell(student.state || '\u2014'),
        textCell(metricText(student.attendance_rate, '%'), 'num'),
        textCell(metricText(student.test_score, ''), 'num'),
        riskCell(student.dropout_risk)
      );
      refs.tbody.append(row);
    }
  }

  function renderPagination(refs, result) {
    if (result.total === 0) {
      refs.showing.textContent = 'Showing 0 of 0';
      refs.prevBtn.disabled = true;
      refs.nextBtn.disabled = true;
      return;
    }

    const start = (result.page - 1) * result.pageSize + 1;
    const end = start + result.items.length - 1;
    refs.showing.textContent = `Showing ${start}\u2013${end} of ${result.total}`;
    refs.prevBtn.disabled = result.page <= 1;
    refs.nextBtn.disabled = result.page >= result.pageCount;
  }

  function renderSummary(refs) {
    const summary = viewState.index.summarize();
    refs.pill.textContent = summary.total === 0
      ? 'No records loaded'
      : `${summary.total} record${summary.total === 1 ? '' : 's'} \u00b7 ${summary.riskCounts.HIGH} high risk`;
  }

  function render() {
    const refs = viewState.refs;
    if (!refs) return;
    populateStates(refs);
    const result = viewState.index.search(viewState.query, {
      state: viewState.stateFilter,
      risk: viewState.riskFilter,
      sortKey: viewState.sortKey,
      direction: viewState.direction,
      page: viewState.page,
      pageSize: PAGE_SIZE,
    });
    viewState.page = result.page;
    renderSummary(refs);
    renderRows(refs, result);
    renderPagination(refs, result);
    updateSortHeaders(refs);
  }

  function init() {
    if (viewState.mounted || typeof document === 'undefined') return;

    const section = document.querySelector('[data-panel="students"]');
    if (!section) return;
    const toolbar = section.querySelector('.toolbar');
    const table = section.querySelector('table.table');
    const pagination = section.querySelector('.pagination');
    const pageHead = section.querySelector('.page-head');
    if (!toolbar || !table || !pagination || !pageHead) return;

    const searchInput = toolbar.querySelector('input[type="search"]');
    const selects = toolbar.querySelectorAll('select');
    const resetButton = toolbar.querySelector('button.softbtn');
    const stateSelect = selects[0];
    const riskSelect = selects[1];
    const tbody = table.querySelector('tbody');
    const showing = pagination.querySelector('span');
    const buttons = pagination.querySelectorAll('button');
    const pill = pageHead.querySelector('.pill');
    if (!searchInput || !stateSelect || !riskSelect || !resetButton || !tbody || !showing || buttons.length < 2 || !pill) {
      return;
    }

    viewState.refs = {
      table,
      tbody,
      showing,
      prevBtn: buttons[0],
      nextBtn: buttons[1],
      pill,
      searchInput,
      stateSelect,
      riskSelect,
      resetButton,
      headers: [...table.querySelectorAll('thead th')],
      stateSignature: null,
    };
    viewState.mounted = true;
    section.dataset.studentSearchReady = 'true';

    searchInput.addEventListener('input', () => {
      viewState.query = searchInput.value;
      viewState.page = 1;
      render();
    });
    stateSelect.addEventListener('change', () => {
      viewState.stateFilter = stateSelect.value;
      viewState.page = 1;
      render();
    });
    riskSelect.addEventListener('change', () => {
      viewState.riskFilter = riskSelect.value.startsWith('All') ? '' : riskSelect.value.toUpperCase();
      viewState.page = 1;
      render();
    });
    resetButton.addEventListener('click', resetFilters);
    viewState.refs.prevBtn.addEventListener('click', () => {
      if (viewState.page > 1) {
        viewState.page -= 1;
        render();
      }
    });
    viewState.refs.nextBtn.addEventListener('click', () => {
      viewState.page += 1;
      render();
    });
    setupHeaders(viewState.refs.headers);
    syncControls();
    render();

    if (typeof location !== 'undefined' && new URLSearchParams(location.search).get('demo') === '1') {
      loadDemo();
    }
  }

  const api = {
    buildIndex,
    normalizeStudent,
    sortStudents,
    binarySearchById,
    loadStudents,
    loadDemo,
    clearStudents,
    getState,
  };

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', init, { once: true });
    } else {
      init();
    }
  }

  return api;
});
</details>