(function (root, factory) {
  const api = factory(root);
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ShikshaSetuStudentsController = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (root) {
  'use strict';

  function resolveDependency(globalName, path) {
    if (root && root[globalName]) return root[globalName];
    if (typeof require === 'function') {
      try {
        return require(path);
      } catch (error) {
        return null;
      }
    }
    return null;
  }

  const core = resolveDependency('ShikshaSetuStudents', './student-search.js');
  const view = resolveDependency('ShikshaSetuStudentsView', './students-view.js');
  const mockApi = resolveDependency('ShikshaSetuMockApi', './students-mock-api.js');
  const PAGE_SIZE = 5;

  const state = {
    index: core ? core.buildIndex([]) : null,
    query: '',
    stateFilter: '',
    riskFilter: '',
    sortKey: 'student',
    direction: 'asc',
    page: 1,
    loading: false,
    error: null,
    refs: null,
    mounted: false,
  };

  function warn(message) {
    if (typeof console !== 'undefined' && console.warn) {
      console.warn(`[ShikshaSetu] ${message}`);
    }
  }

  function statesList() {
    return state.index ? [...state.index.byState.keys()] : [];
  }

  function getState() {
    return {
      ok: Boolean(state.index),
      total: state.index ? state.index.records.length : 0,
      query: state.query,
      state: state.stateFilter,
      risk: state.riskFilter,
      sortKey: state.sortKey,
      direction: state.direction,
      page: state.page,
      loading: state.loading,
      error: state.error,
      summary: state.index ? state.index.summarize() : null,
    };
  }

  function resetState() {
    state.query = '';
    state.stateFilter = '';
    state.riskFilter = '';
    state.sortKey = 'student';
    state.direction = 'asc';
    state.page = 1;
  }

  function syncControls() {
    if (!view || !state.refs) return { ok: false, reason: 'missing-refs' };
    return view.syncControls(state.refs, {
      query: state.query,
      stateFilter: state.stateFilter,
      riskFilter: state.riskFilter,
      states: statesList(),
    });
  }

  function refresh() {
    if (!state.index) return { ok: false, reason: 'missing-core' };
    if (!view) return { ok: false, reason: 'missing-view' };
    if (!state.refs) return { ok: false, reason: 'missing-refs' };

    const result = state.index.search(state.query, {
      state: state.stateFilter,
      risk: state.riskFilter,
      sortKey: state.sortKey,
      direction: state.direction,
      page: state.page,
      pageSize: PAGE_SIZE,
    });
    state.page = result.page;

    const rendered = view.render(state.refs, {
      result,
      summary: state.index.summarize(),
      totalRecords: state.index.records.length,
      skipped: state.index.skipped,
      duplicateCount: state.index.duplicateCount,
      states: statesList(),
      stateFilter: state.stateFilter,
      sortKey: state.sortKey,
      direction: state.direction,
    });

    if (!rendered.ok) {
      state.error = rendered.reason;
      warn(`Could not render student records: ${rendered.reason}`);
      return rendered;
    }

    return { ok: true, total: result.total, page: result.page };
  }

  function loadStudents(records) {
    if (!core) return { ok: false, reason: 'missing-core' };
    state.index = core.buildIndex(records);
    resetState();
    state.error = null;
    syncControls();
    refresh();
    return { ok: true, total: state.index.records.length };
  }

  function loadDemo(options) {
    const settings = options || {};
    if (!mockApi) return Promise.resolve({ ok: false, reason: 'missing-mock-api' });
    if (!core) return Promise.resolve({ ok: false, reason: 'missing-core' });

    state.loading = true;
    state.error = null;
    if (view && state.refs) view.renderLoading(state.refs, 'Loading sample records\u2026');

    const delay = settings.delay === undefined ? 180 : settings.delay;
    return mockApi
      .listStudents({ delay, fail: Boolean(settings.fail) })
      .then((response) => {
        const records = Array.isArray(response) ? response : response.records;
        const loaded = loadStudents(records);
        state.loading = false;
        return { ok: true, total: loaded.total };
      })
      .catch((error) => {
        state.loading = false;
        state.error = error && error.message ? error.message : 'Mock API failed';
        if (view && state.refs) {
          view.renderError(state.refs, 'Could not load sample records. Try again in a moment.');
        }
        if (typeof console !== 'undefined' && console.error) {
          console.error('[ShikshaSetu] Mock student API failed:', error);
        }
        return { ok: false, reason: 'mock-api-failed', error: state.error };
      });
  }

  function reset() {
    resetState();
    state.error = null;
    syncControls();
    refresh();
    return { ok: true, ...getState() };
  }

  function toggleSort(key) {
    if (state.sortKey === key) {
      state.direction = state.direction === 'asc' ? 'desc' : 'asc';
    } else {
      state.sortKey = key;
      state.direction = key === 'student' || key === 'center' || key === 'state' ? 'asc' : 'desc';
    }
    state.page = 1;
    refresh();
  }

  function bindEvents(refs) {
    refs.searchInput.addEventListener('input', () => {
      state.query = refs.searchInput.value;
      state.page = 1;
      refresh();
    });

    refs.stateSelect.addEventListener('change', () => {
      state.stateFilter = refs.stateSelect.value;
      state.page = 1;
      refresh();
    });

    refs.riskSelect.addEventListener('change', () => {
      state.riskFilter = refs.riskSelect.value.startsWith('All') ? '' : refs.riskSelect.value.toUpperCase();
      state.page = 1;
      refresh();
    });

    refs.resetButton.addEventListener('click', reset);

    refs.prevBtn.addEventListener('click', () => {
      if (state.page > 1) {
        state.page -= 1;
        refresh();
      }
    });

    refs.nextBtn.addEventListener('click', () => {
      state.page += 1;
      refresh();
    });

    view.setupHeaders(refs.headers, toggleSort);
  }

  function init(options) {
    const settings = options || {};
    if (state.mounted) return { ok: true, already: true };

    const documentRef = settings.document || (typeof document !== 'undefined' ? document : null);
    if (!documentRef) return { ok: false, reason: 'no-document' };
    if (!core) return { ok: false, reason: 'missing-core' };
    if (!view) return { ok: false, reason: 'missing-view' };
    if (!mockApi) return { ok: false, reason: 'missing-mock-api' };

    const collected = view.collectRefs(documentRef);
    if (!collected.ok) {
      warn(`Student Records view is unavailable: ${collected.reason}`);
      return collected;
    }

    state.refs = collected.refs;
    state.mounted = true;
    bindEvents(state.refs);
    syncControls();
    refresh();

    let demoMode = settings.demo;
    if (demoMode === undefined && typeof location !== 'undefined') {
      demoMode = new URLSearchParams(location.search).get('demo');
    }
    if (demoMode === '1') loadDemo();
    else if (demoMode === 'error') loadDemo({ fail: true });

    return { ok: true };
  }

  const api = {
    init,
    loadStudents,
    loadDemo,
    reset,
    refresh,
    getState,
    toggleSort,
  };

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', () => init(), { once: true });
    } else {
      init();
    }
  }

  return api;
});
