import { apiRequest, clearSession, getTokens, setSession } from './api.js';
import { closeModal, escapeHtml, openModal, showToast } from './ui.js';
import { renderDashboardPage } from './pages/dashboard.js';
import { renderEmployeesPage } from './pages/employees.js';
import { renderDepartmentsPage } from './pages/departments.js';
import { renderAttendancePage } from './pages/attendance.js';
import { renderLeavesPage } from './pages/leaves.js';
import { renderReportsPage } from './pages/reports.js';
import { renderUsersPage } from './pages/users.js';

const PAGES = {
  dashboard: { label: 'Dashboard', subtitle: 'Role-based metrics & operational overview', roles: ['admin', 'hr', 'employee'], render: renderDashboardPage },
  employees: { label: 'Employees', subtitle: 'Directory, profiles & employment details', roles: ['admin', 'hr', 'employee'], render: renderEmployeesPage },
  departments: { label: 'Departments', subtitle: 'Teams, statistics & assignments', roles: ['admin', 'hr', 'employee'], render: renderDepartmentsPage },
  attendance: { label: 'Attendance', subtitle: 'Daily check-in/out & monthly hours', roles: ['admin', 'hr', 'employee'], render: renderAttendancePage },
  leaves: { label: 'Leaves', subtitle: 'Applications, reviews & balances', roles: ['admin', 'hr', 'employee'], render: renderLeavesPage },
  reports: { label: 'Reports & Export', subtitle: 'Analytics, CSV & Excel exports', roles: ['admin', 'hr'], render: renderReportsPage },
  users: { label: 'User Accounts', subtitle: 'Manage accounts & Admin/HR/Employee roles', roles: ['admin'], render: renderUsersPage },
};

let currentUser = null;
let activePage = 'dashboard';

const authView = document.getElementById('auth-view');
const appView = document.getElementById('app-view');
const sidebar = document.getElementById('sidebar');
const backdrop = document.getElementById('sidebar-backdrop');

function toggleSidebar(open) {
  sidebar.classList.toggle('open', open);
  backdrop.classList.toggle('hidden', !open);
}

function showAuthView() {
  currentUser = null;
  appView.classList.add('hidden');
  authView.classList.remove('hidden');
}

function showAppView(user) {
  currentUser = user;
  authView.classList.add('hidden');
  appView.classList.remove('hidden');

  const displayName = `${user.first_name} ${user.last_name}`.trim() || user.username;
  document.getElementById('sidebar-username').textContent = displayName;
  document.getElementById('sidebar-role').textContent = user.role.toUpperCase();
  document.getElementById('sidebar-avatar').textContent = displayName.slice(0, 1).toUpperCase();
  document.getElementById('topbar-admin-link').classList.toggle('hidden', user.role !== 'admin');

  buildSidebarNav();
  navigateTo('dashboard');
}

function buildSidebarNav() {
  const nav = document.getElementById('sidebar-nav');
  const allowedEntries = Object.entries(PAGES).filter(([, cfg]) => cfg.roles.includes(currentUser.role));
  nav.innerHTML = allowedEntries
    .map(
      ([key, cfg]) => `
      <button type="button" class="nav-item ${key === activePage ? 'active' : ''}" data-nav="${key}">
        <span>${escapeHtml(cfg.label)}</span>
      </button>`
    )
    .join('');

  nav.querySelectorAll('[data-nav]').forEach((btn) => {
    btn.addEventListener('click', () => {
      toggleSidebar(false);
      navigateTo(btn.dataset.nav);
    });
  });
}

function navigateTo(pageKey) {
  const cfg = PAGES[pageKey];
  if (!cfg || !cfg.roles.includes(currentUser.role)) {
    pageKey = 'dashboard';
  }
  activePage = pageKey;

  document.querySelectorAll('#sidebar-nav .nav-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.nav === pageKey);
  });

  const activeCfg = PAGES[pageKey];
  document.getElementById('page-title').textContent = activeCfg.label;
  document.getElementById('page-subtitle').textContent = activeCfg.subtitle;

  const content = document.getElementById('page-content');
  activeCfg.render(content, currentUser);
}

// Auth tabs
document.querySelectorAll('.auth-tab').forEach((tab) => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.auth-tab').forEach((t) => t.classList.remove('active'));
    tab.classList.add('active');
    const mode = tab.dataset.authTab;
    document.getElementById('login-form').classList.toggle('hidden', mode !== 'login');
    document.getElementById('register-form').classList.toggle('hidden', mode !== 'register');
  });
});

// Demo fill buttons
document.querySelectorAll('[data-demo-user]').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.getElementById('login-username').value = btn.dataset.demoUser;
    document.getElementById('login-password').value = btn.dataset.demoPass;
  });
});

// Login form
document.getElementById('login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target;
  try {
    const data = await apiRequest('/api/auth/login/', {
      method: 'POST',
      auth: false,
      body: {
        username: f.username.value.trim(),
        password: f.password.value,
      },
    });
    setSession({ access: data.access, refresh: data.refresh, user: data.user });
    showToast(`Welcome back, ${data.user.username}!`, 'success');
    showAppView(data.user);
  } catch (err) {
    showToast(err.message, 'error');
  }
});

// Register form
document.getElementById('register-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target;
  try {
    const data = await apiRequest('/api/auth/register/', {
      method: 'POST',
      auth: false,
      body: {
        first_name: f.first_name.value.trim(),
        last_name: f.last_name.value.trim(),
        username: f.username.value.trim(),
        email: f.email.value.trim(),
        password: f.password.value,
        password_confirm: f.password_confirm.value,
      },
    });
    setSession({ access: data.access, refresh: data.refresh, user: data.user });
    showToast('Account created and signed in!', 'success');
    showAppView(data.user);
  } catch (err) {
    showToast(err.message, 'error');
  }
});

// Logout
document.getElementById('btn-logout').addEventListener('click', async () => {
  const { refresh } = getTokens();
  try {
    if (refresh) {
      await apiRequest('/api/auth/logout/', { method: 'POST', body: { refresh } });
    }
  } catch {
    // Clear local session regardless
  }
  clearSession();
  showToast('Signed out.', 'info');
  showAuthView();
});

// Change Password modal
document.getElementById('btn-account-security').addEventListener('click', () => {
  const body = openModal(
    'Change Password',
    `
    <form id="change-pwd-form" class="auth-form">
      <div class="field">
        <label for="cp-old">Current Password</label>
        <input id="cp-old" name="old_password" type="password" required>
      </div>
      <div class="field">
        <label for="cp-new">New Password</label>
        <input id="cp-new" name="new_password" type="password" required minlength="8">
      </div>
      <div class="field">
        <label for="cp-confirm">Confirm New Password</label>
        <input id="cp-confirm" name="new_password_confirm" type="password" required minlength="8">
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">Update Password</button>
      </div>
    </form>
  `
  );
  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#change-pwd-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target;
    try {
      await apiRequest('/api/auth/change-password/', {
        method: 'POST',
        body: {
          old_password: f.old_password.value,
          new_password: f.new_password.value,
          new_password_confirm: f.new_password_confirm.value,
        },
      });
      closeModal();
      showToast('Password updated successfully.', 'success');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
});

// Modal & mobile menu controls
document.getElementById('modal-close').addEventListener('click', closeModal);
document.getElementById('modal-overlay').addEventListener('click', (e) => {
  if (e.target.id === 'modal-overlay') closeModal();
});
document.getElementById('btn-menu-toggle').addEventListener('click', () => toggleSidebar(true));
backdrop.addEventListener('click', () => toggleSidebar(false));
window.addEventListener('ems:auth-expired', () => {
  clearSession();
  showToast('Session expired. Please sign in again.', 'error');
  showAuthView();
});

// Bootstrap session on page load
async function init() {
  const { access } = getTokens();
  if (!access) {
    showAuthView();
    return;
  }
  try {
    const me = await apiRequest('/api/auth/me/');
    setSession({ user: me });
    showAppView(me);
  } catch {
    clearSession();
    showAuthView();
  }
}

init();
