(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ShikshaSetuStudentsView = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const MISSING = '\u2014';
  const HEADER_KEYS = {
    student: 'student',
    center: 'center',
    state: 'state',
    attendance: 'attendance',
    score: 'score',
    risk: 'risk',
  };

  function collectRefs(documentRef) {
    if (!documentRef || typeof documentRef.querySelector !== 'function') {
      return { ok: false, reason: 'no-document' };
    }

    const panel = documentRef.querySelector('[data-panel="students"]');
    if (!panel) return { ok: false, reason: 'missing-panel' };

    const toolbar = panel.querySelector('.toolbar');
    if (!toolbar) return { ok: false, reason: 'missing-toolbar' };

    const table = panel.querySelector('table.table');
    if (!table) return { ok: false, reason: 'missing-table' };

    const pagination = panel.querySelector('.pagination');
    if (!pagination) return { ok: false, reason: 'missing-pagination' };

    const pageHead = panel.querySelector('.page-head');
    if (!pageHead) return { ok: false, reason: 'missing-page-head' };

    const searchInput = toolbar.querySelector('input[type="search"]');
    if (!searchInput) return { ok: false, reason: 'missing-search' };

    const selects = toolbar.querySelectorAll('select');
    if (!selects || selects.length < 2) return { ok: false, reason: 'missing-selects' };

    const resetButton = toolbar.querySelector('button.softbtn');
    if (!resetButton) return { ok: false, reason: 'missing-reset' };

    const tbody = table.querySelector('tbody');
    if (!tbody) return { ok: false, reason: 'missing-tbody' };

    const showing = pagination.querySelector('span');
    const buttons = pagination.querySelectorAll('button');
    if (!showing || !buttons || buttons.length < 2) {
      return { ok: false, reason: 'missing-pagination-controls' };
    }

    const pill = pageHead.querySelector('.pill');
    if (!pill) return { ok: false, reason: 'missing-pill' };

    const headers = [...table.querySelectorAll('thead th')];
    if (!headers.length) return { ok: false, reason: 'missing-headers' };

    return {
      ok: true,
      refs: {
        panel,
        toolbar,
        table,
        pagination,
        pageHead,
        searchInput,
        stateSelect: selects[0],
        riskSelect: selects[1],
        resetButton,
        tbody,
        showing,
        prevBtn: buttons[0],
        nextBtn: buttons[1],
        pill,
        headers,
        stateSignature: null,
      },
    };
  }

  function riskLabel(risk) {
    if (!risk) return 'All risk levels';
    return risk.charAt(0) + risk.slice(1).toLowerCase();
  }

  function metricText(value, suffix) {
    if (!Number.isFinite(value)) return MISSING;
    return (Number.isInteger(value) ? String(value) : value.toFixed(1)) + suffix;
  }

  function initials(student) {
    const source = student && (student.name || student.student_id) ? student.name || student.student_id : '';
    const parts = source.split(/\s+/).filter(Boolean);
    if (parts.length >= 2) return (parts[0].charAt(0) + parts[1].charAt(0)).toUpperCase();
    return source.slice(0, 2).toUpperCase();
  }

  function avatarColor(student) {
    const palette = ['#dfedb8', '#e5d9fa', '#ffddc9', '#f7c8c4', '#d7e6f5'];
    const source = (student && student.student_id) || '';
    let hash = 0;
    for (const character of source) hash = (hash + character.charCodeAt(0)) % palette.length;
    return palette[hash];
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
      cell.textContent = MISSING;
      return cell;
    }
    const badge = document.createElement('span');
    badge.className = `risk ${risk.toLowerCase()}`;
    badge.textContent = riskLabel(risk);
    cell.append(badge);
    return cell;
  }

  function renderEmpty(tbody, title, message) {
    if (!tbody) return { ok: false, reason: 'missing-tbody' };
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
    tbody.replaceChildren(row);
    return { ok: true };
  }

  function renderStateOptions(refs, states, selected) {
    if (!refs || !refs.stateSelect) return { ok: false, reason: 'missing-state-select' };
    const names = Array.isArray(states) ? states.filter(Boolean) : [];
    const signature = names.join('\u0001');
    if (refs.stateSignature !== signature) {
      const all = document.createElement('option');
      all.value = '';
      all.textContent = 'All states';
      const options = names.map((stateName) => {
        const option = document.createElement('option');
        option.value = stateName;
        option.textContent = stateName;
        return option;
      });
      refs.stateSelect.replaceChildren(all, ...options);
      refs.stateSignature = signature;
    }
    refs.stateSelect.value = names.includes(selected) ? selected : '';
    return { ok: true };
  }

  function syncControls(refs, model) {
    if (!refs || typeof refs !== 'object') return { ok: false, reason: 'missing-refs' };
    if (!model || typeof model !== 'object') return { ok: false, reason: 'missing-model' };
    renderStateOptions(refs, model.states || [], model.stateFilter || '');
    refs.searchInput.value = model.query || '';
    refs.stateSelect.value = model.stateFilter || '';
    refs.riskSelect.value = riskLabel(model.riskFilter);
    return { ok: true };
  }

  function renderSummary(refs, model) {
    const summary = model.summary || {};
    const total = Number.isFinite(summary.total) ? summary.total : model.totalRecords || 0;
    if (!total) {
      refs.pill.textContent = 'No records loaded';
      return;
    }

    const high = summary.riskCounts && Number.isFinite(summary.riskCounts.HIGH) ? summary.riskCounts.HIGH : 0;
    let text = `${total} record${total === 1 ? '' : 's'} \u00b7 ${high} high risk`;
    if (model.skipped) text += ` \u00b7 ${model.skipped} skipped`;
    if (model.duplicateCount) {
      text += ` \u00b7 ${model.duplicateCount} duplicate${model.duplicateCount === 1 ? '' : 's'}`;
    }
    refs.pill.textContent = text;
  }

  function renderRows(refs, model) {
    const result = model.result;
    if (!refs.tbody) return { ok: false, reason: 'missing-tbody' };
    if (!model.totalRecords) {
      return renderEmpty(refs.tbody, 'No student records', 'Connect the student dataset to populate this table.');
    }
    if (!result.total) {
      return renderEmpty(refs.tbody, 'No matching students', 'Try a different search or reset the filters.');
    }

    const rows = result.items.map((student) => {
      const row = document.createElement('tr');
      row.append(
        studentCell(student),
        textCell(student.center || MISSING),
        textCell(student.state || MISSING),
        textCell(metricText(student.attendance_rate, '%'), 'num'),
        textCell(metricText(student.test_score, ''), 'num'),
        riskCell(student.dropout_risk)
      );
      return row;
    });
    refs.tbody.replaceChildren(...rows);
    return { ok: true };
  }

  function renderPagination(result, refs) {
    if (!result.total) {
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

  function renderSortHeaders(refs, sortKey, direction) {
    if (!refs || !Array.isArray(refs.headers)) return { ok: false, reason: 'missing-headers' };
    for (const header of refs.headers) {
      const key = header.dataset ? header.dataset.sortKey : null;
      if (!key) continue;
      const active = key === sortKey;
      header.setAttribute(
        'aria-sort',
        active ? (direction === 'asc' ? 'ascending' : 'descending') : 'none'
      );
      let mark = header.querySelector('.sort-mark');
      if (!mark) {
        mark = document.createElement('span');
        mark.className = 'sort-mark';
        mark.setAttribute('aria-hidden', 'true');
        mark.style.marginLeft = '4px';
        header.append(mark);
      }
      mark.textContent = active ? (direction === 'asc' ? '\u2191' : '\u2193') : '';
    }
    return { ok: true };
  }

  function setupHeaders(headers, onSort) {
    if (!Array.isArray(headers)) return { ok: false, reason: 'missing-headers' };
    if (typeof onSort !== 'function') return { ok: false, reason: 'missing-callback' };

    for (const header of headers) {
      const label = header.textContent.trim();
      const key = HEADER_KEYS[label.toLowerCase()];
      if (!key) continue;

      header.dataset.sortKey = key;
      header.dataset.label = label;
      header.tabIndex = 0;
      header.setAttribute('role', 'button');
      header.setAttribute('aria-sort', 'none');
      header.title = `Sort by ${label}`;
      header.addEventListener('click', () => onSort(key));
      header.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          onSort(key);
        }
      });
    }
    return { ok: true };
  }

  function render(refs, model) {
    if (!refs || typeof refs !== 'object') return { ok: false, reason: 'missing-refs' };
    if (!model || typeof model !== 'object' || !model.result) return { ok: false, reason: 'missing-model' };

    try {
      renderStateOptions(refs, model.states || [], model.stateFilter || '');
      renderSummary(refs, model);
      renderRows(refs, model);
      renderPagination(model.result, refs);
      renderSortHeaders(refs, model.sortKey, model.direction);
      return { ok: true };
    } catch (error) {
      return { ok: false, reason: 'render-error', error };
    }
  }

  function renderLoading(refs, message) {
    if (!refs || typeof refs !== 'object') return { ok: false, reason: 'missing-refs' };
    refs.pill.textContent = message || 'Loading records\u2026';
    refs.showing.textContent = 'Loading\u2026';
    refs.prevBtn.disabled = true;
    refs.nextBtn.disabled = true;
    return renderEmpty(refs.tbody, 'Loading records', 'Fetching the offline sample dataset.');
  }

  function renderError(refs, message) {
    if (!refs || typeof refs !== 'object') return { ok: false, reason: 'missing-refs' };
    refs.pill.textContent = 'Load failed';
    refs.showing.textContent = 'Showing 0 of 0';
    refs.prevBtn.disabled = true;
    refs.nextBtn.disabled = true;
    return renderEmpty(refs.tbody, 'Could not load records', message || 'Try again in a moment.');
  }

  return {
    collectRefs,
    render,
    syncControls,
    setupHeaders,
    renderLoading,
    renderError,
    metricText,
    riskLabel,
    initials,
  };
});
