import { apiRequest } from '../api.js';
import { closeModal, escapeHtml, openModal, renderPagination, showToast, statusBadge } from '../ui.js';

export async function renderEmployeesPage(container, user) {
  const isManager = user.role === 'admin' || user.role === 'hr';
  const state = { page: 1, search: '', department: '', employment_status: '', departments: [] };

  try {
    const deptData = await apiRequest('/api/departments/?page=1');
    state.departments = deptData.results || [];
  } catch {
    state.departments = [];
  }

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="toolbar-filters">
          <input type="search" id="emp-search" placeholder="Search name, email, or ID...">
          ${
            isManager
              ? `<select id="emp-dept-filter">
                  <option value="">All Departments</option>
                  ${state.departments.map((d) => `<option value="${d.id}">${escapeHtml(d.name)}</option>`).join('')}
                </select>
                <select id="emp-status-filter">
                  <option value="">All Statuses</option>
                  <option value="Active">Active</option>
                  <option value="Inactive">Inactive</option>
                  <option value="On Leave">On Leave</option>
                </select>`
              : ''
          }
        </div>
        ${isManager ? '<button type="button" class="btn btn-primary" id="btn-add-emp">+ Add Employee</button>' : ''}
      </div>
    </div>

    <div class="card">
      <div id="emp-table-container"><div class="empty-state">Loading employees...</div></div>
      <div id="emp-pagination"></div>
    </div>
  `;

  async function loadEmployees() {
    const params = new URLSearchParams({ page: state.page });
    if (state.search) params.set('search', state.search);
    if (state.department) params.set('department', state.department);
    if (state.employment_status) params.set('employment_status', state.employment_status);

    const tableWrap = document.getElementById('emp-table-container');
    const pageWrap = document.getElementById('emp-pagination');
    try {
      const data = await apiRequest(`/api/employees/?${params.toString()}`);
      const rows = data.results || [];
      if (!rows.length) {
        tableWrap.innerHTML = '<div class="empty-state">No employees matched your filters.</div>';
        pageWrap.innerHTML = '';
        return;
      }

      tableWrap.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Employee ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Department</th>
                <th>Job Title</th>
                <th>Salary</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (emp) => `<tr>
                    <td><strong>${escapeHtml(emp.employee_id)}</strong></td>
                    <td>${escapeHtml(emp.full_name)}</td>
                    <td>${escapeHtml(emp.email)}</td>
                    <td>${escapeHtml(emp.department?.name || '—')}</td>
                    <td>${escapeHtml(emp.job_title)}</td>
                    <td>$${escapeHtml(emp.salary)}</td>
                    <td>${statusBadge(emp.employment_status)}</td>
                    <td class="actions-cell">
                      <button type="button" class="btn btn-outline btn-sm" data-emp-profile="${emp.id}">Profile</button>
                      <button type="button" class="btn btn-outline btn-sm" data-emp-edit="${emp.id}">Edit</button>
                      ${
                        isManager
                          ? `<button type="button" class="btn btn-danger btn-sm" data-emp-del="${emp.id}">Delete</button>`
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
          loadEmployees();
        })
      );

      tableWrap.querySelectorAll('[data-emp-edit]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const emp = rows.find((item) => item.id === Number(btn.dataset.empEdit));
          openEmployeeFormModal(emp, state.departments, isManager, loadEmployees);
        });
      });

      tableWrap.querySelectorAll('[data-emp-profile]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const emp = rows.find((item) => item.id === Number(btn.dataset.empProfile));
          openProfileModal(emp, loadEmployees);
        });
      });

      tableWrap.querySelectorAll('[data-emp-del]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          const emp = rows.find((item) => item.id === Number(btn.dataset.empDel));
          if (!confirm(`Delete employee ${emp.full_name} (${emp.employee_id})?`)) return;
          try {
            await apiRequest(`/api/employees/${emp.id}/`, { method: 'DELETE' });
            showToast('Employee deleted.', 'success');
            loadEmployees();
          } catch (err) {
            showToast(err.message, 'error');
          }
        });
      });
    } catch (err) {
      tableWrap.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
    }
  }

  let searchTimer = null;
  document.getElementById('emp-search').addEventListener('input', (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.search = e.target.value.trim();
      state.page = 1;
      loadEmployees();
    }, 250);
  });

  document.getElementById('emp-dept-filter')?.addEventListener('change', (e) => {
    state.department = e.target.value;
    state.page = 1;
    loadEmployees();
  });

  document.getElementById('emp-status-filter')?.addEventListener('change', (e) => {
    state.employment_status = e.target.value;
    state.page = 1;
    loadEmployees();
  });

  document.getElementById('btn-add-emp')?.addEventListener('click', () => {
    openEmployeeFormModal(null, state.departments, isManager, loadEmployees);
  });

  loadEmployees();
}

function openEmployeeFormModal(emp, departments, isManager, onSaved) {
  const isEdit = Boolean(emp);
  const title = isEdit ? `Edit Employee (${emp.employee_id})` : 'Add New Employee';

  if (isEdit && !isManager) {
    const body = openModal(
      'Update Personal Contact',
      `
      <form id="emp-self-form" class="auth-form">
        <div class="field">
          <label for="self-phone">Phone Number</label>
          <input id="self-phone" name="phone_number" required value="${escapeHtml(emp.phone_number)}">
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
          <button type="submit" class="btn btn-primary">Save</button>
        </div>
      </form>`
    );
    body.querySelector('#cancel-modal').addEventListener('click', closeModal);
    body.querySelector('#emp-self-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await apiRequest(`/api/employees/${emp.id}/`, {
          method: 'PATCH',
          body: { phone_number: e.target.phone_number.value.trim() },
        });
        closeModal();
        showToast('Contact updated.', 'success');
        onSaved();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
    return;
  }

  const body = openModal(
    title,
    `
    <form id="emp-modal-form" class="auth-form">
      <div class="grid-2">
        <div class="field">
          <label for="f-emp-id">Employee ID</label>
          <input id="f-emp-id" name="employee_id" required value="${escapeHtml(emp?.employee_id || '')}" placeholder="EMP011">
        </div>
        <div class="field">
          <label for="f-status">Employment Status</label>
          <select id="f-status" name="employment_status">
            ${['Active', 'Inactive', 'On Leave']
              .map((s) => `<option value="${s}" ${emp?.employment_status === s ? 'selected' : ''}>${s}</option>`)
              .join('')}
          </select>
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="f-first">First Name</label>
          <input id="f-first" name="first_name" required value="${escapeHtml(emp?.first_name || '')}">
        </div>
        <div class="field">
          <label for="f-last">Last Name</label>
          <input id="f-last" name="last_name" required value="${escapeHtml(emp?.last_name || '')}">
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="f-email">Email</label>
          <input id="f-email" name="email" type="email" required value="${escapeHtml(emp?.email || '')}">
        </div>
        <div class="field">
          <label for="f-phone">Phone Number</label>
          <input id="f-phone" name="phone_number" required value="${escapeHtml(emp?.phone_number || '')}">
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="f-job">Job Title</label>
          <input id="f-job" name="job_title" required value="${escapeHtml(emp?.job_title || '')}">
        </div>
        <div class="field">
          <label for="f-dept">Department</label>
          <select id="f-dept" name="department" required>
            ${departments
              .map((d) => `<option value="${d.id}" ${emp?.department?.id === d.id ? 'selected' : ''}>${escapeHtml(d.name)}</option>`)
              .join('')}
          </select>
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="f-join">Date of Joining</label>
          <input id="f-join" name="date_of_joining" type="date" required value="${escapeHtml(emp?.date_of_joining || '')}">
        </div>
        <div class="field">
          <label for="f-salary">Salary</label>
          <input id="f-salary" name="salary" type="number" step="0.01" min="0.01" required value="${escapeHtml(emp?.salary || '')}">
        </div>
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">${isEdit ? 'Update Employee' : 'Create Employee'}</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#emp-modal-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const payload = {
      employee_id: form.employee_id.value.trim(),
      first_name: form.first_name.value.trim(),
      last_name: form.last_name.value.trim(),
      email: form.email.value.trim(),
      phone_number: form.phone_number.value.trim(),
      job_title: form.job_title.value.trim(),
      department: Number(form.department.value),
      date_of_joining: form.date_of_joining.value,
      salary: form.salary.value,
      employment_status: form.employment_status.value,
    };

    try {
      if (isEdit) {
        await apiRequest(`/api/employees/${emp.id}/`, { method: 'PUT', body: payload });
        showToast('Employee updated.', 'success');
      } else {
        await apiRequest('/api/employees/', { method: 'POST', body: payload });
        showToast('Employee created.', 'success');
      }
      closeModal();
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}

function openProfileModal(emp, onSaved) {
  const prof = emp.profile;
  const hasProfile = Boolean(prof);
  const body = openModal(
    `Personal Profile — ${emp.full_name}`,
    `
    <form id="profile-modal-form" class="auth-form">
      <div class="field">
        <label for="p-address">Address</label>
        <textarea id="p-address" name="address" rows="2" required>${escapeHtml(prof?.address || '')}</textarea>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="p-dob">Date of Birth</label>
          <input id="p-dob" name="date_of_birth" type="date" required value="${escapeHtml(prof?.date_of_birth || '')}">
        </div>
        <div class="field">
          <label for="p-emergency">Emergency Contact</label>
          <input id="p-emergency" name="emergency_contact" required value="${escapeHtml(prof?.emergency_contact || '')}">
        </div>
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">${hasProfile ? 'Update Profile' : 'Create Profile'}</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#profile-modal-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const payload = {
      address: form.address.value.trim(),
      date_of_birth: form.date_of_birth.value,
      emergency_contact: form.emergency_contact.value.trim(),
    };

    try {
      await apiRequest(`/api/employees/${emp.id}/profile/`, {
        method: hasProfile ? 'PATCH' : 'POST',
        body: payload,
      });
      closeModal();
      showToast('Profile saved.', 'success');
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}
