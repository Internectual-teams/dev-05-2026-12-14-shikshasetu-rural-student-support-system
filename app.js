'use strict';

const app = document.getElementById('app');
const panels = [...document.querySelectorAll('[data-panel]')];
const navItems = [...document.querySelectorAll('.navitem[data-view]')];
const crumb = document.getElementById('crumbCurrent');
const menuBtn = document.getElementById('menuBtn');
const scrim = document.getElementById('scrim');
const sidebar = document.getElementById('sidebar');
const railToggle = document.getElementById('railToggle');
const themeBtn = document.getElementById('themeBtn');
const search = document.getElementById('globalSearch');
let lastFocus = null;

function setView(view) {
  const target = navItems.find((item) => item.dataset.view === view);
  if (!target) return;

  panels.forEach((panel) => {
    panel.hidden = panel.dataset.panel !== view;
  });

  navItems.forEach((item) => {
    const active = item === target;
    item.classList.toggle('is-active', active);
    if (active) {
      item.setAttribute('aria-current', 'page');
    } else {
      item.removeAttribute('aria-current');
    }
  });

  crumb.textContent = target.dataset.title;
  document.title = `ShikshaSetu — ${target.dataset.title}`;
  closeMenu();
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
}

function openMenu() {
  lastFocus = document.activeElement;
  app.classList.add('menu-open');
  menuBtn.setAttribute('aria-expanded', 'true');
  railToggle.setAttribute('aria-label', 'Close navigation');
  const activeItem = sidebar.querySelector('.navitem.is-active');
  (activeItem || sidebar.querySelector('button, a')).focus();
}

function closeMenu() {
  if (!app.classList.contains('menu-open')) return;
  app.classList.remove('menu-open');
  menuBtn.setAttribute('aria-expanded', 'false');
  railToggle.setAttribute('aria-label', 'Collapse sidebar');
  if (lastFocus && lastFocus.isConnected && lastFocus !== document.body) {
    lastFocus.focus({ preventScroll: true });
  } else {
    menuBtn.focus({ preventScroll: true });
  }
  lastFocus = null;
}

navItems.forEach((item) => {
  item.addEventListener('click', () => setView(item.dataset.view));
});

document.querySelectorAll('[data-go]').forEach((el) => {
  el.addEventListener('click', (event) => {
    event.preventDefault();
    setView(el.dataset.go);
  });
});

document.querySelector('.brand').addEventListener('click', (event) => {
  event.preventDefault();
  setView('overview');
});

menuBtn.addEventListener('click', () => {
  if (app.classList.contains('menu-open')) {
    closeMenu();
  } else {
    openMenu();
  }
});

scrim.addEventListener('click', closeMenu);

railToggle.addEventListener('click', () => {
  if (window.matchMedia('(max-width: 840px)').matches) {
    closeMenu();
    return;
  }
  const collapsed = app.classList.toggle('rail-collapsed');
  railToggle.setAttribute('aria-expanded', String(!collapsed));
  railToggle.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
});

themeBtn.addEventListener('click', () => {
  const dark = document.documentElement.dataset.theme !== 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  document.querySelector('meta[name="theme-color"]').content = dark ? '#1b1d19' : '#f6f6f0';
  themeBtn.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
});

document.addEventListener('keydown', (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    search.focus();
  }
  if (event.key === 'Escape') {
    closeMenu();
    search.blur();
  }
});

document.getElementById('exportBtn').addEventListener('click', () => window.print());

const composer = document.querySelector('.composer');
const assistantInput = document.getElementById('assistantInput');

composer.addEventListener('submit', (event) => event.preventDefault());

document.querySelectorAll('[data-prompt]').forEach((button) => {
  button.addEventListener('click', () => {
    assistantInput.value = button.dataset.prompt;
    assistantInput.focus();
  });
});
