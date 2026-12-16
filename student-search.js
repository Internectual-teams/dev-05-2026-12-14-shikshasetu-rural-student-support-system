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


  return {
    buildIndex,
    normalizeStudent,
    sortStudents,
    binarySearchById,
  };
});

