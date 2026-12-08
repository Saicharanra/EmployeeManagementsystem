import { apiRequest, downloadReportFile } from '../api.js';
import { escapeHtml, renderPagination, showToast, statusBadge } from '../ui.js';

export async function renderReportsPage(container) {
  const today = new Date();
  const state = {
    tab: 'employees',
    page: 1,
    department: '',
    employment_status: '',
    date_from: '',
    date_to: '',
    status: '',
    year: today.getFullYear(),
    month: today.getMonth() + 1,
    departments: [],
  };

  try {
    const deptData = await apiRequest('/api/departments/?page=1');
    state.departments = deptData.results || [];
  } catch {
    state.departments = [];
  }

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="subtabs">
          <button type="button" class="subtab active" data-rep-tab="employees">Employees &amp; Joining</button>
          <button type="button" class="subtab" data-rep-tab="departments">Departments</button>
          <button type="button" class="subtab" data-rep-tab="attendance">Attendance</button>
          <button type="button" class="subtab" data-rep-tab="monthly">Monthly Attendance</button>
          <button type="button" class="subtab" data-rep-tab="leaves">Leaves</button>
        </div>
        <div class="actions-cell" id="export-buttons">
          <button type="button" class="btn btn-outline btn-sm" id="btn-export-csv">Export CSV</button>
          <button type="button" class="btn btn-primary btn-sm" id="btn-export-xlsx">Export Excel (.xlsx)</button>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="toolbar" style="margin-bottom:14px">
        <div class="toolbar-filters" id="rep-filters"></div>
      </div>
      <div id="rep-table-container"><div class="empty-state">Loading report...</div></div>
      <div id="rep-pagination"></div>
    </div>
  `;

  function renderFilterBar() {
    const filtersEl = document.getElementById('rep-filters');
    const deptSelect = `
      <select id="rf-dept">
        <option value="">All Departments</option>
        ${state.departments.map((d) => `<option value="${d.id}" ${state.department == d.id ? 'selected' : ''}>${escapeHtml(d.name)}</option>`).join('')}
      </select>`;
    const empStatusSelect = `
      <select id="rf-emp-status">
        <option value="">All Emp Statuses</option>
        ${['Active', 'Inactive', 'On Leave']
          .map((s) => `<option value="${s}" ${state.employment_status === s ? 'selected' : ''}>${s}</option>`)
          .join('')}
      </select>`;

    if (state.tab === 'employees') {
      filtersEl.innerHTML = `
        ${deptSelect}
        ${empStatusSelect}
        <input type="date" id="rf-from" value="${escapeHtml(state.date_from)}" title="Joining date from">
        <input type="date" id="rf-to" value="${escapeHtml(state.date_to)}" title="Joining date to">
      `;
    } else if (state.tab === 'departments') {
      filtersEl.innerHTML = deptSelect;
    } else if (state.tab === 'attendance') {
      filtersEl.innerHTML = `
        ${deptSelect}
        ${empStatusSelect}
        <input type="date" id="rf-from" value="${escapeHtml(state.date_from)}">
        <input type="date" id="rf-to" value="${escapeHtml(state.date_to)}">
      `;
    } else if (state.tab === 'monthly') {
      filtersEl.innerHTML = `
        ${deptSelect}
        <input type="number" id="rf-year" value="${state.year}" min="2000" max="2100" style="width:90px">
        <input type="number" id="rf-month" value="${state.month}" min="1" max="12" style="width:70px">
      `;
    } else {
      filtersEl.innerHTML = `
        ${deptSelect}
        ${empStatusSelect}
        <input type="date" id="rf-from" value="${escapeHtml(state.date_from)}">
        <input type="date" id="rf-to" value="${escapeHtml(state.date_to)}">
      `;
    }

    document.getElementById('rf-dept')?.addEventListener('change', (e) => {
      state.department = e.target.value;
      state.page = 1;
      loadReport();
    });
    document.getElementById('rf-emp-status')?.addEventListener('change', (e) => {
      state.employment_status = e.target.value;
      state.page = 1;
      loadReport();
    });
    document.getElementById('rf-from')?.addEventListener('change', (e) => {
      state.date_from = e.target.value;
      state.page = 1;
      loadReport();
    });
    document.getElementById('rf-to')?.addEventListener('change', (e) => {
      state.date_to = e.target.value;
      state.page = 1;
      loadReport();
    });
    document.getElementById('rf-year')?.addEventListener('change', (e) => {
      state.year = Number(e.target.value);
      state.page = 1;
      loadReport();
    });
    document.getElementById('rf-month')?.addEventListener('change', (e) => {
      state.month = Number(e.target.value);
      state.page = 1;
      loadReport();
    });

    const exportBtns = document.getElementById('export-buttons');
    exportBtns.classList.toggle('hidden', !['employees', 'attendance'].includes(state.tab));
  }

  function buildParams() {
    const params = new URLSearchParams({ page: state.page });
    if (state.department) params.set('department', state.department);
    if (state.employment_status) params.set('employment_status', state.employment_status);
    if (state.tab === 'employees') {
      if (state.date_from) params.set('joining_date_from', state.date_from);
      if (state.date_to) params.set('joining_date_to', state.date_to);
    } else if (state.tab === 'monthly') {
      params.set('year', state.year);
      params.set('month', state.month);
    } else {
      if (state.date_from) params.set('date_from', state.date_from);
      if (state.date_to) params.set('date_to', state.date_to);
    }
    return params;
  }

  async function loadReport() {
    const wrap = document.getElementById('rep-table-container');
    const pageWrap = document.getElementById('rep-pagination');
    const params = buildParams();
    const pathMap = {
      employees: '/api/reports/employees/',
      departments: '/api/reports/departments/',
      attendance: '/api/reports/attendance/',
      monthly: '/api/reports/attendance/monthly/',
      leaves: '/api/reports/leaves/',
    };

    try {
      const data = await apiRequest(`${pathMap[state.tab]}?${params.toString()}`);
      const rows = data.results || [];
      if (!rows.length) {
        wrap.innerHTML = '<div class="empty-state">No records matched the report criteria.</div>';
        pageWrap.innerHTML = '';
        return;
      }

      if (state.tab === 'employees') {
        wrap.innerHTML = `<div class="table-wrap"><table>
          <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Job Title</th><th>Department</th><th>Joined</th><th>Status</th></tr></thead>
          <tbody>${rows.map((r) => `<tr><td><strong>${escapeHtml(r.employee_id)}</strong></td><td>${escapeHtml(r.full_name)}</td><td>${escapeHtml(r.email)}</td><td>${escapeHtml(r.job_title)}</td><td>${escapeHtml(r.department_name)}</td><td>${escapeHtml(r.date_of_joining)}</td><td>${statusBadge(r.employment_status)}</td></tr>`).join('')}</tbody>
        </table></div>`;
      } else if (state.tab === 'departments') {
        wrap.innerHTML = `<div class="table-wrap"><table>
          <thead><tr><th>Department</th><th>Total</th><th>Active</th><th>Inactive</th><th>On Leave</th></tr></thead>
          <tbody>${rows.map((r) => `<tr><td><strong>${escapeHtml(r.name)}</strong></td><td>${escapeHtml(r.total_employees)}</td><td>${escapeHtml(r.active_employees)}</td><td>${escapeHtml(r.inactive_employees)}</td><td>${escapeHtml(r.on_leave_employees)}</td></tr>`).join('')}</tbody>
        </table></div>`;
      } else if (state.tab === 'attendance') {
        wrap.innerHTML = `<div class="table-wrap"><table>
          <thead><tr><th>Employee</th><th>Department</th><th>Date</th><th>In</th><th>Out</th><th>Hours</th><th>Status</th></tr></thead>
          <tbody>${rows.map((r) => `<tr><td><strong>${escapeHtml(r.employee_code)}</strong> ${escapeHtml(r.employee_name)}</td><td>${escapeHtml(r.department_name)}</td><td>${escapeHtml(r.attendance_date)}</td><td>${escapeHtml(r.check_in || '—')}</td><td>${escapeHtml(r.check_out || '—')}</td><td>${escapeHtml(r.total_working_hours)}</td><td>${statusBadge(r.status)}</td></tr>`).join('')}</tbody>
        </table></div>`;
      } else if (state.tab === 'monthly') {
        wrap.innerHTML = `<div class="table-wrap"><table>
          <thead><tr><th>Employee</th><th>Department</th><th>Days</th><th>Present</th><th>Half Day</th><th>Absent</th><th>Hours</th></tr></thead>
          <tbody>${rows.map((r) => `<tr><td><strong>${escapeHtml(r.employee_code)}</strong> ${escapeHtml(r.employee_name)}</td><td>${escapeHtml(r.department_name)}</td><td>${escapeHtml(r.total_working_days)}</td><td>${escapeHtml(r.present_days)}</td><td>${escapeHtml(r.half_days)}</td><td>${escapeHtml(r.absent_days)}</td><td><strong>${escapeHtml(r.total_working_hours)}</strong></td></tr>`).join('')}</tbody>
        </table></div>`;
      } else {
        wrap.innerHTML = `<div class="table-wrap"><table>
          <thead><tr><th>Employee</th><th>Department</th><th>Type</th><th>Dates</th><th>Days</th><th>Status</th><th>Reviewer</th></tr></thead>
          <tbody>${rows.map((r) => `<tr><td><strong>${escapeHtml(r.employee_code)}</strong> ${escapeHtml(r.employee_name)}</td><td>${escapeHtml(r.department_name)}</td><td>${escapeHtml(r.leave_type)}</td><td>${escapeHtml(r.start_date)} &rarr; ${escapeHtml(r.end_date)}</td><td>${escapeHtml(r.duration_days)}</td><td>${statusBadge(r.status)}</td><td>${escapeHtml(r.reviewed_by_username || '—')}</td></tr>`).join('')}</tbody>
        </table></div>`;
      }

      pageWrap.innerHTML = '';
      pageWrap.appendChild(
        renderPagination(data, state.page, (nextPage) => {
          state.page = nextPage;
          loadReport();
        })
      );
    } catch (err) {
      wrap.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
    }
  }

  container.querySelectorAll('[data-rep-tab]').forEach((btn) => {
    btn.addEventListener('click', () => {
      container.querySelectorAll('[data-rep-tab]').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      state.tab = btn.dataset.repTab;
      state.page = 1;
      state.date_from = '';
      state.date_to = '';
      renderFilterBar();
      loadReport();
    });
  });

  async function handleExport(fmt) {
    const params = buildParams();
    params.delete('page');
    params.set('export_format', fmt);
    const endpoint =
      state.tab === 'attendance' ? '/api/reports/export/attendance/' : '/api/reports/export/employees/';
    const ext = fmt === 'xlsx' ? 'xlsx' : 'csv';
    try {
      await downloadReportFile(`${endpoint}?${params.toString()}`, `${state.tab}_report.${ext}`);
      showToast(`Exported ${state.tab} report (${ext.toUpperCase()}).`, 'success');
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  document.getElementById('btn-export-csv').addEventListener('click', () => handleExport('csv'));
  document.getElementById('btn-export-xlsx').addEventListener('click', () => handleExport('xlsx'));

  renderFilterBar();
  loadReport();
}
