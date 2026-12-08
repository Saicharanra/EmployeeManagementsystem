import { apiRequest } from '../api.js';
import { closeModal, escapeHtml, openModal, renderPagination, showToast, statusBadge } from '../ui.js';

export async function renderAttendancePage(container, user) {
  const isManager = user.role === 'admin' || user.role === 'hr';
  const today = new Date();
  const state = {
    page: 1,
    date_from: '',
    date_to: '',
    status: '',
    employee: '',
    year: today.getFullYear(),
    month: today.getMonth() + 1,
    employees: [],
  };

  if (isManager) {
    try {
      const empData = await apiRequest('/api/employees/?page=1');
      state.employees = empData.results || [];
    } catch {
      state.employees = [];
    }
  }

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div>
          <h3 class="card-title">Daily Attendance &amp; Time Tracking</h3>
          <p class="subtitle">Check in/out for today or review attendance logs and monthly totals.</p>
        </div>
        <div class="actions-cell">
          ${
            user.employee_id
              ? `<button type="button" class="btn btn-primary btn-sm" id="att-checkin">Check In</button>
                 <button type="button" class="btn btn-success btn-sm" id="att-checkout">Check Out</button>`
              : ''
          }
          ${isManager ? '<button type="button" class="btn btn-outline btn-sm" id="btn-add-att">+ Record Attendance</button>' : ''}
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">${isManager ? 'Monthly Report' : 'My Monthly Summary'}</h3>
        <div class="toolbar-filters">
          <input type="number" id="att-sum-year" value="${state.year}" min="2000" max="2100" style="width:95px">
          <input type="number" id="att-sum-month" value="${state.month}" min="1" max="12" style="width:75px">
          <button type="button" class="btn btn-outline btn-sm" id="btn-load-att-sum">Refresh Summary</button>
        </div>
      </div>
      <div id="att-summary-container"><div class="empty-state">Loading summary...</div></div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Attendance Records</h3>
        <div class="toolbar-filters">
          <input type="date" id="att-date-from" title="From date">
          <input type="date" id="att-date-to" title="To date">
          <select id="att-status-filter">
            <option value="">All Statuses</option>
            <option value="Present">Present</option>
            <option value="Half Day">Half Day</option>
            <option value="Absent">Absent</option>
            <option value="On Leave">On Leave</option>
          </select>
          ${
            isManager
              ? `<select id="att-emp-filter">
                  <option value="">All Employees</option>
                  ${state.employees.map((e) => `<option value="${e.id}">${escapeHtml(e.employee_id)} — ${escapeHtml(e.full_name)}</option>`).join('')}
                </select>`
              : ''
          }
        </div>
      </div>
      <div id="att-table-container"><div class="empty-state">Loading attendance records...</div></div>
      <div id="att-pagination"></div>
    </div>
  `;

  async function loadSummary() {
    const wrap = document.getElementById('att-summary-container');
    try {
      if (isManager) {
        const data = await apiRequest(`/api/attendance/monthly-report/?year=${state.year}&month=${state.month}`);
        const rows = data.results || [];
        if (!rows.length) {
          wrap.innerHTML = '<div class="empty-state">No attendance records for this month.</div>';
          return;
        }
        wrap.innerHTML = `
          <div class="table-wrap"><table>
            <thead><tr><th>Employee</th><th>Days</th><th>Present</th><th>Half Day</th><th>Absent</th><th>On Leave</th><th>Hours</th></tr></thead>
            <tbody>
              ${rows
                .map(
                  (r) => `<tr>
                    <td><strong>${escapeHtml(r.employee_code)}</strong> ${escapeHtml(r.employee_name)}</td>
                    <td>${escapeHtml(r.total_working_days)}</td>
                    <td>${escapeHtml(r.present_days)}</td>
                    <td>${escapeHtml(r.half_days)}</td>
                    <td>${escapeHtml(r.absent_days)}</td>
                    <td>${escapeHtml(r.leave_days)}</td>
                    <td><strong>${escapeHtml(r.total_working_hours)}</strong></td>
                  </tr>`
                )
                .join('')}
            </tbody>
          </table></div>
        `;
      } else if (user.employee_id) {
        const s = await apiRequest(`/api/attendance/my-summary/?year=${state.year}&month=${state.month}`);
        wrap.innerHTML = `
          <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">Total Days</div><div class="kpi-value">${escapeHtml(s.total_working_days)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Present</div><div class="kpi-value">${escapeHtml(s.present_days)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Half Day / Leave</div><div class="kpi-value">${escapeHtml(s.half_days)} / ${escapeHtml(s.leave_days)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Working Hours</div><div class="kpi-value">${escapeHtml(s.total_working_hours)}</div></div>
          </div>
        `;
      } else {
        wrap.innerHTML = '<div class="empty-state">Link an employee profile to view your personal summary.</div>';
      }
    } catch (err) {
      wrap.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
    }
  }

  async function loadRecords() {
    const params = new URLSearchParams({ page: state.page });
    if (state.date_from) params.set('date_from', state.date_from);
    if (state.date_to) params.set('date_to', state.date_to);
    if (state.status) params.set('status', state.status);
    if (state.employee) params.set('employee', state.employee);

    const wrap = document.getElementById('att-table-container');
    const pageWrap = document.getElementById('att-pagination');
    try {
      const data = await apiRequest(`/api/attendance/?${params.toString()}`);
      const rows = data.results || [];
      if (!rows.length) {
        wrap.innerHTML = '<div class="empty-state">No attendance records found.</div>';
        pageWrap.innerHTML = '';
        return;
      }

      wrap.innerHTML = `
        <div class="table-wrap"><table>
          <thead>
            <tr>
              <th>Employee</th>
              <th>Date</th>
              <th>Check In</th>
              <th>Check Out</th>
              <th>Hours</th>
              <th>Status</th>
              <th>Remarks</th>
              ${isManager ? '<th>Actions</th>' : ''}
            </tr>
          </thead>
          <tbody>
            ${rows
              .map(
                (r) => `<tr>
                  <td><strong>${escapeHtml(r.employee_code)}</strong> ${escapeHtml(r.employee_name)}</td>
                  <td>${escapeHtml(r.attendance_date)}</td>
                  <td>${escapeHtml(r.check_in || '—')}</td>
                  <td>${escapeHtml(r.check_out || '—')}</td>
                  <td><strong>${escapeHtml(r.total_working_hours)}</strong></td>
                  <td>${statusBadge(r.status)}</td>
                  <td>${escapeHtml(r.remarks || '—')}</td>
                  ${
                    isManager
                      ? `<td class="actions-cell">
                          <button type="button" class="btn btn-outline btn-sm" data-att-edit="${r.id}">Edit</button>
                          <button type="button" class="btn btn-danger btn-sm" data-att-del="${r.id}">Delete</button>
                        </td>`
                      : ''
                  }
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
          loadRecords();
        })
      );

      wrap.querySelectorAll('[data-att-edit]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const rec = rows.find((item) => item.id === Number(btn.dataset.attEdit));
          openAttendanceModal(rec, state.employees, () => {
            loadRecords();
            loadSummary();
          });
        });
      });

      wrap.querySelectorAll('[data-att-del]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          if (!confirm('Delete this attendance record?')) return;
          try {
            await apiRequest(`/api/attendance/${btn.dataset.attDel}/`, { method: 'DELETE' });
            showToast('Attendance deleted.', 'success');
            loadRecords();
            loadSummary();
          } catch (err) {
            showToast(err.message, 'error');
          }
        });
      });
    } catch (err) {
      wrap.innerHTML = `<div class="empty-state">${escapeHtml(err.message)}</div>`;
    }
  }

  document.getElementById('att-checkin')?.addEventListener('click', async () => {
    try {
      await apiRequest('/api/attendance/check-in/', { method: 'POST', body: {} });
      showToast('Checked in for today!', 'success');
      loadRecords();
      loadSummary();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('att-checkout')?.addEventListener('click', async () => {
    try {
      await apiRequest('/api/attendance/check-out/', { method: 'POST', body: {} });
      showToast('Checked out! Working hours updated.', 'success');
      loadRecords();
      loadSummary();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('btn-add-att')?.addEventListener('click', () => {
    openAttendanceModal(null, state.employees, () => {
      loadRecords();
      loadSummary();
    });
  });

  document.getElementById('btn-load-att-sum').addEventListener('click', () => {
    state.year = Number(document.getElementById('att-sum-year').value);
    state.month = Number(document.getElementById('att-sum-month').value);
    loadSummary();
  });

  ['att-date-from', 'att-date-to', 'att-status-filter', 'att-emp-filter'].forEach((id) => {
    document.getElementById(id)?.addEventListener('change', (e) => {
      if (id === 'att-date-from') state.date_from = e.target.value;
      if (id === 'att-date-to') state.date_to = e.target.value;
      if (id === 'att-status-filter') state.status = e.target.value;
      if (id === 'att-emp-filter') state.employee = e.target.value;
      state.page = 1;
      loadRecords();
    });
  });

  loadSummary();
  loadRecords();
}

function openAttendanceModal(rec, employees, onSaved) {
  const isEdit = Boolean(rec);
  const body = openModal(
    isEdit ? `Edit Attendance — ${rec.employee_name}` : 'Record Attendance (HR/Admin)',
    `
    <form id="att-modal-form" class="auth-form">
      ${
        !isEdit
          ? `<div class="field">
              <label for="a-emp">Employee</label>
              <select id="a-emp" name="employee" required>
                ${employees.map((e) => `<option value="${e.id}">${escapeHtml(e.employee_id)} — ${escapeHtml(e.full_name)}</option>`).join('')}
              </select>
            </div>`
          : ''
      }
      <div class="grid-2">
        <div class="field">
          <label for="a-date">Date</label>
          <input id="a-date" name="attendance_date" type="date" required value="${escapeHtml(rec?.attendance_date || new Date().toISOString().slice(0, 10))}">
        </div>
        <div class="field">
          <label for="a-status">Status</label>
          <select id="a-status" name="status">
            ${['Present', 'Half Day', 'Absent', 'On Leave']
              .map((s) => `<option value="${s}" ${rec?.status === s ? 'selected' : ''}>${s}</option>`)
              .join('')}
          </select>
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="a-in">Check In (optional)</label>
          <input id="a-in" name="check_in" type="time" step="1" value="${escapeHtml(rec?.check_in || '')}">
        </div>
        <div class="field">
          <label for="a-out">Check Out (optional)</label>
          <input id="a-out" name="check_out" type="time" step="1" value="${escapeHtml(rec?.check_out || '')}">
        </div>
      </div>
      <div class="field">
        <label for="a-remarks">Remarks</label>
        <input id="a-remarks" name="remarks" value="${escapeHtml(rec?.remarks || '')}">
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">${isEdit ? 'Save Changes' : 'Save Attendance'}</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#att-modal-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target;
    const payload = {
      attendance_date: f.attendance_date.value,
      status: f.status.value,
      check_in: f.check_in.value || null,
      check_out: f.check_out.value || null,
      remarks: f.remarks.value.trim(),
    };
    if (!isEdit) payload.employee = Number(f.employee.value);

    try {
      if (isEdit) {
        await apiRequest(`/api/attendance/${rec.id}/`, { method: 'PATCH', body: payload });
        showToast('Attendance updated.', 'success');
      } else {
        await apiRequest('/api/attendance/', { method: 'POST', body: payload });
        showToast('Attendance recorded.', 'success');
      }
      closeModal();
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}
