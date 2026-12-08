import { apiRequest } from '../api.js';
import { closeModal, escapeHtml, openModal, renderPagination, showToast, statusBadge } from '../ui.js';

export async function renderDepartmentsPage(container, user) {
  const isManager = user.role === 'admin' || user.role === 'hr';
  const state = { page: 1, search: '' };

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          <input type="search" id="dept-search" placeholder="Search departments...">
        </div>
        ${isManager ? '<button type="button" class="btn btn-primary" id="btn-add-dept">+ Add Department</button>' : ''}
      </div>
    </div>

    <div class="card">
      <div id="dept-table-container"><div class="empty-state">Loading departments...</div></div>
      <div id="dept-pagination"></div>
    </div>
  `;

  async function loadDepartments() {
    const params = new URLSearchParams({ page: state.page });
    if (state.search) params.set('search', state.search);
    const wrap = document.getElementById('dept-table-container');
    const pageWrap = document.getElementById('dept-pagination');

    try {
      const data = await apiRequest(`/api/departments/?${params.toString()}`);
      const rows = data.results || [];
      if (!rows.length) {
        wrap.innerHTML = '<div class="empty-state">No departments found.</div>';
        pageWrap.innerHTML = '';
        return;
      }

      wrap.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Description</th>
                <th>Employees</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (d) => `<tr>
                    <td>${escapeHtml(d.id)}</td>
                    <td><strong>${escapeHtml(d.name)}</strong></td>
                    <td>${escapeHtml(d.description || '—')}</td>
                    <td><span class="badge badge-info">${escapeHtml(d.employee_count)}</span></td>
                    <td class="actions-cell">
                      <button type="button" class="btn btn-outline btn-sm" data-dept-stats="${d.id}">Stats &amp; Team</button>
                      ${
                        isManager
                          ? `<button type="button" class="btn btn-outline btn-sm" data-dept-edit="${d.id}">Edit</button>
                             <button type="button" class="btn btn-danger btn-sm" data-dept-del="${d.id}">Delete</button>`
                          : ''
                      }
                    </td>
                  </tr>`
                )
                .join('')}
            </tbody>
          </table>
        </div>
      `;

      pageWrap.innerHTML = '';
      pageWrap.appendChild(
        renderPagination(data, state.page, (nextPage) => {
          state.page = nextPage;
          loadDepartments();
        })
      );

      wrap.querySelectorAll('[data-dept-stats]').forEach((btn) => {
        btn.addEventListener('click', () => openDepartmentStatsModal(btn.dataset.deptStats, isManager, loadDepartments));
      });

      wrap.querySelectorAll('[data-dept-edit]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const dept = rows.find((item) => item.id === Number(btn.dataset.deptEdit));
          openDepartmentFormModal(dept, loadDepartments);
        });
      });

      wrap.querySelectorAll('[data-dept-del]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const dept = rows.find((item) => item.id === Number(btn.dataset.deptDel));
          if (!confirm(`Delete department "${dept.name}"?`)) return;
          try {
            await apiRequest(`/api/departments/${dept.id}/`, { method: 'DELETE' });
            showToast('Department deleted.', 'success');
            loadDepartments();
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
  document.getElementById('dept-search').addEventListener('input', (e) => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.search = e.target.value.trim();
      state.page = 1;
      loadDepartments();
    }, 250);
  });

  document.getElementById('btn-add-dept')?.addEventListener('click', () => {
    openDepartmentFormModal(null, loadDepartments);
  });

  loadDepartments();
}

function openDepartmentFormModal(dept, onSaved) {
  const isEdit = Boolean(dept);
  const body = openModal(
    isEdit ? `Edit Department — ${dept.name}` : 'Create Department',
    `
    <form id="dept-form" class="auth-form">
      <div class="field">
        <label for="d-name">Department Name</label>
        <input id="d-name" name="name" required value="${escapeHtml(dept?.name || '')}">
      </div>
      <div class="field">
        <label for="d-desc">Description</label>
        <textarea id="d-desc" name="description" rows="3">${escapeHtml(dept?.description || '')}</textarea>
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">${isEdit ? 'Save Changes' : 'Create Department'}</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#dept-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      name: e.target.name.value.trim(),
      description: e.target.description.value.trim(),
    };
    try {
      if (isEdit) {
        await apiRequest(`/api/departments/${dept.id}/`, { method: 'PUT', body: payload });
        showToast('Department updated.', 'success');
      } else {
        await apiRequest('/api/departments/', { method: 'POST', body: payload });
        showToast('Department created.', 'success');
      }
      closeModal();
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}

async function openDepartmentStatsModal(deptId, isManager, onAssigned) {
  const body = openModal('Department Statistics & Team', '<div class="empty-state">Loading...</div>');
  try {
    const [stats, empData] = await Promise.all([
      apiRequest(`/api/departments/${deptId}/statistics/`),
      apiRequest(`/api/departments/${deptId}/employees/?page=1`),
    ]);
    const members = empData.results || [];
    let allEmployees = [];
    if (isManager) {
      const allResp = await apiRequest('/api/employees/?page=1');
      allEmployees = allResp.results || [];
    }

    body.innerHTML = `
      <div class="kpi-grid" style="margin-bottom:16px">
        <div class="kpi-card"><div class="kpi-label">Total</div><div class="kpi-value">${escapeHtml(stats.total_employees)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Active</div><div class="kpi-value">${escapeHtml(stats.active_employees)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Inactive</div><div class="kpi-value">${escapeHtml(stats.inactive_employees)}</div></div>
        <div class="kpi-card"><div class="kpi-label">On Leave</div><div class="kpi-value">${escapeHtml(stats.on_leave_employees)}</div></div>
      </div>

      ${
        isManager && allEmployees.length
          ? `<form id="assign-emp-form" class="toolbar" style="margin-bottom:16px">
              <select name="employee_id" style="flex:1;padding:8px;border:1px solid var(--border);border-radius:8px;">
                ${allEmployees.map((e) => `<option value="${e.id}">${escapeHtml(e.employee_id)} — ${escapeHtml(e.full_name)}</option>`).join('')}
              </select>
              <button type="submit" class="btn btn-primary btn-sm">Assign Employee</button>
            </form>`
          : ''
      }

      ${
        members.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Job Title</th><th>Status</th></tr></thead>
              <tbody>
                ${members
                  .map(
                    (m) => `<tr>
                      <td><strong>${escapeHtml(m.employee_id)}</strong></td>
                      <td>${escapeHtml(m.full_name)}</td>
                      <td>${escapeHtml(m.email)}</td>
                      <td>${escapeHtml(m.job_title)}</td>
                      <td>${statusBadge(m.employment_status)}</td>
                    </tr>`
                  )
                  .join('')}
              </tbody>
            </table></div>`
          : '<div class="empty-state">No employees currently assigned to this department.</div>'
      }
    `;

    body.querySelector('#assign-emp-form')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await apiRequest(`/api/departments/${deptId}/assign-employee/`, {
          method: 'POST',
          body: { employee_id: Number(e.target.employee_id.value) },
        });
        showToast('Employee assigned to department.', 'success');
        onAssigned();
        openDepartmentStatsModal(deptId, isManager, onAssigned);
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  } catch (err) {
    body.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
  }
}
