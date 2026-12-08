import { apiRequest } from '../api.js';
import { closeModal, escapeHtml, openModal, renderPagination, showToast } from '../ui.js';

export async function renderUsersPage(container) {
  const state = { page: 1, search: '' };

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          <input type="search" id="usr-search" placeholder="Search username or email...">
        </div>
        <button type="button" class="btn btn-primary" id="btn-add-user">+ Create User</button>
      </div>
    </div>

    <div class="card">
      <div id="usr-table-container"><div class="empty-state">Loading users...</div></div>
      <div id="usr-pagination"></div>
    </div>
  `;

  async function loadUsers() {
    const params = new URLSearchParams({ page: state.page });
    if (state.search) params.set('search', state.search);
    const wrap = document.getElementById('usr-table-container');
    const pageWrap = document.getElementById('usr-pagination');

    try {
      const data = await apiRequest(`/api/auth/users/?${params.toString()}`);
      const rows = data.results || [];
      if (!rows.length) {
        wrap.innerHTML = '<div class="empty-state">No users found.</div>';
        pageWrap.innerHTML = '';
        return;
      }

      wrap.innerHTML = `
        <div class="table-wrap"><table>
          <thead><tr><th>ID</th><th>Username</th><th>Name</th><th>Email</th><th>Role</th><th>Active</th><th>Actions</th></tr></thead>
          <tbody>
            ${rows
              .map(
                (u) => `<tr>
                  <td>${escapeHtml(u.id)}</td>
                  <td><strong>${escapeHtml(u.username)}</strong></td>
                  <td>${escapeHtml(`${u.first_name} ${u.last_name}`.trim() || '—')}</td>
                  <td>${escapeHtml(u.email)}</td>
                  <td><span class="badge badge-info">${escapeHtml(u.role.toUpperCase())}</span></td>
                  <td>${u.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-danger">Disabled</span>'}</td>
                  <td class="actions-cell">
                    <button type="button" class="btn btn-outline btn-sm" data-usr-edit="${u.id}">Edit</button>
                    <button type="button" class="btn btn-danger btn-sm" data-usr-del="${u.id}">Delete</button>
                  </td>
                </tr>`
              )
              .join('')}
          </tbody>
        </table></div>
      `;

      pageWrap.innerHTML = '';
      pageWrap.appendChild(
        renderPagination(data, state.page, (nextPage) => {
          state.page = nextPage;
          loadUsers();
        })
      );

      wrap.querySelectorAll('[data-usr-edit]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const usr = rows.find((item) => item.id === Number(btn.dataset.usrEdit));
          openUserModal(usr, loadUsers);
        });
      });

      wrap.querySelectorAll('[data-usr-del]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const usr = rows.find((item) => item.id === Number(btn.dataset.usrDel));
          if (!confirm(`Delete user "${usr.username}"?`)) return;
          try {
            await apiRequest(`/api/auth/users/${usr.id}/`, { method: 'DELETE' });
            showToast('User deleted.', 'success');
            loadUsers();
          } catch (err) {
            showToast(err.message, 'error');
          }
        });
      });
    } catch (err) {
      wrap.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
    }
  }

  let timer = null;
  document.getElementById('usr-search').addEventListener('input', (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.search = e.target.value.trim();
      state.page = 1;
      loadUsers();
    }, 250);
  });

  document.getElementById('btn-add-user').addEventListener('click', () => openUserModal(null, loadUsers));
  loadUsers();
}

function openUserModal(userObj, onSaved) {
  const isEdit = Boolean(userObj);
  const body = openModal(
    isEdit ? `Edit User — ${userObj.username}` : 'Create User Account',
    `
    <form id="usr-modal-form" class="auth-form">
      <div class="grid-2">
        <div class="field">
          <label for="u-username">Username</label>
          <input id="u-username" name="username" required value="${escapeHtml(userObj?.username || '')}">
        </div>
        <div class="field">
          <label for="u-role">Role</label>
          <select id="u-role" name="role">
            ${['employee', 'hr', 'admin']
              .map((r) => `<option value="${r}" ${userObj?.role === r ? 'selected' : ''}>${r.toUpperCase()}</option>`)
              .join('')}
          </select>
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="u-first">First Name</label>
          <input id="u-first" name="first_name" value="${escapeHtml(userObj?.first_name || '')}">
        </div>
        <div class="field">
          <label for="u-last">Last Name</label>
          <input id="u-last" name="last_name" value="${escapeHtml(userObj?.last_name || '')}">
        </div>
      </div>
      <div class="field">
        <label for="u-email">Email</label>
        <input id="u-email" name="email" type="email" required value="${escapeHtml(userObj?.email || '')}">
      </div>
      <div class="field">
        <label for="u-password">${isEdit ? 'New Password (leave blank to keep current)' : 'Password'}</label>
        <input id="u-password" name="password" type="password" ${isEdit ? '' : 'required'} minlength="8">
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">${isEdit ? 'Save User' : 'Create User'}</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#usr-modal-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target;
    const payload = {
      username: f.username.value.trim(),
      first_name: f.first_name.value.trim(),
      last_name: f.last_name.value.trim(),
      email: f.email.value.trim(),
      role: f.role.value,
    };
    if (f.password.value) payload.password = f.password.value;

    try {
      if (isEdit) {
        await apiRequest(`/api/auth/users/${userObj.id}/`, { method: 'PATCH', body: payload });
        showToast('User updated.', 'success');
      } else {
        await apiRequest('/api/auth/users/', { method: 'POST', body: payload });
        showToast('User created.', 'success');
      }
      closeModal();
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}
