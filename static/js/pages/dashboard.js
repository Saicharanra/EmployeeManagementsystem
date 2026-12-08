import { apiRequest } from '../api.js';
import { escapeHtml, formatDateTime, renderBarList, showToast, statusBadge } from '../ui.js';

export async function renderDashboardPage(container, user) {
  container.innerHTML = '<div class="card"><div class="empty-state">Loading dashboard...</div></div>';

  try {
    if (user.role === 'admin') {
      const data = await apiRequest('/api/dashboard/admin/');
      renderAdminDashboard(container, data);
    } else if (user.role === 'hr') {
      const data = await apiRequest('/api/dashboard/hr/');
      renderHRDashboard(container, data);
    } else {
      const data = await apiRequest('/api/dashboard/employee/');
      renderEmployeeDashboard(container, data);
    }
  } catch (err) {
    container.innerHTML = `<div class="card"><div class="empty-state">${escapeHtml(err.message)}</div></div>`;
  }
}

function renderAdminDashboard(container, data) {
  const att = data.today_attendance_summary || {};
  container.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Total Employees</div>
        <div class="kpi-value">${escapeHtml(data.total_employees)}</div>
        <div class="kpi-sub">${escapeHtml(data.active_employees)} Active &middot; ${escapeHtml(data.inactive_employees)} Inactive &middot; ${escapeHtml(data.on_leave_employees)} On Leave</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Departments</div>
        <div class="kpi-value">${escapeHtml(data.total_departments)}</div>
        <div class="kpi-sub">Active organizational units</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Today's Attendance</div>
        <div class="kpi-value">${escapeHtml(att.present ?? 0)} / ${escapeHtml(att.total_marked ?? 0)}</div>
        <div class="kpi-sub">${escapeHtml(att.absent ?? 0)} Absent &middot; ${escapeHtml(att.half_day ?? 0)} Half Day &middot; ${escapeHtml(att.on_leave ?? 0)} On Leave</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Pending Leaves</div>
        <div class="kpi-value">${escapeHtml(data.pending_leave_count)}</div>
        <div class="kpi-sub">Awaiting HR or Admin review</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Department Headcounts</h3>
        </div>
        ${renderBarList(data.department_employee_counts, (d) => d.name, (d) => d.employee_count)}
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Monthly Attendance Trends</h3>
        </div>
        ${
          data.monthly_attendance_trends.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>Month</th><th>Records</th><th>Present</th><th>Absent</th><th>Hours</th></tr></thead>
                <tbody>
                  ${data.monthly_attendance_trends
                    .map(
                      (row) => `<tr>
                        <td>${escapeHtml(row.month)}</td>
                        <td>${escapeHtml(row.total_records)}</td>
                        <td>${escapeHtml(row.present)}</td>
                        <td>${escapeHtml(row.absent)}</td>
                        <td>${escapeHtml(row.total_working_hours)}</td>
                      </tr>`
                    )
                    .join('')}
                </tbody>
              </table></div>`
            : '<div class="empty-state">No attendance trends recorded yet.</div>'
        }
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Pending Leave Applications</h3>
        </div>
        ${renderPendingLeavesTable(data.pending_leave_applications, () => renderDashboardPage(container, { role: 'admin' }))}
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Recent Employee Registrations</h3>
        </div>
        ${
          data.recent_employee_registrations.length
            ? `<div class="table-wrap"><table>
                <thead><tr><th>ID</th><th>Name</th><th>Department</th><th>Status</th></tr></thead>
                <tbody>
                  ${data.recent_employee_registrations
                    .map(
                      (e) => `<tr>
                        <td><strong>${escapeHtml(e.employee_id)}</strong></td>
                        <td>${escapeHtml(e.full_name)}</td>
                        <td>${escapeHtml(e.department_name)}</td>
                        <td>${statusBadge(e.employment_status)}</td>
                      </tr>`
                    )
                    .join('')}
                </tbody>
              </table></div>`
            : '<div class="empty-state">No employees registered yet.</div>'
        }
      </div>
    </div>
  `;
  wireLeaveQuickActions(container, () => renderDashboardPage(container, { role: 'admin' }));
}

function renderHRDashboard(container, data) {
  const emp = data.employee_overview || {};
  const att = data.today_attendance || {};
  container.innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Employees</div>
        <div class="kpi-value">${escapeHtml(emp.total_employees ?? 0)}</div>
        <div class="kpi-sub">${escapeHtml(emp.active_employees ?? 0)} Active &middot; ${escapeHtml(emp.on_leave_employees ?? 0)} On Leave</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Today's Attendance</div>
        <div class="kpi-value">${escapeHtml(att.present ?? 0)} / ${escapeHtml(att.total_marked ?? 0)}</div>
        <div class="kpi-sub">${escapeHtml(att.date || '')}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Pending Leave Approvals</div>
        <div class="kpi-value">${escapeHtml(data.pending_leave_count)}</div>
        <div class="kpi-sub">Action required</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Departments</div>
        <div class="kpi-value">${escapeHtml((data.department_employee_counts || []).length)}</div>
        <div class="kpi-sub">Active teams</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header"><h3 class="card-title">Pending Leave Approvals</h3></div>
        ${renderPendingLeavesTable(data.pending_leave_approvals)}
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Department Headcounts</h3></div>
        ${renderBarList(data.department_employee_counts, (d) => d.name, (d) => d.employee_count)}
      </div>
    </div>

    <div class="card">
      <div class="card-header"><h3 class="card-title">Monthly Attendance Summary (Current Month)</h3></div>
      ${
        data.monthly_attendance_summaries.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>Employee</th><th>Working Days</th><th>Present</th><th>Half Day</th><th>Absent</th><th>Hours</th></tr></thead>
              <tbody>
                ${data.monthly_attendance_summaries
                  .map(
                    (row) => `<tr>
                      <td><strong>${escapeHtml(row.employee_code)}</strong> ${escapeHtml(row.employee_name)}</td>
                      <td>${escapeHtml(row.total_working_days)}</td>
                      <td>${escapeHtml(row.present_days)}</td>
                      <td>${escapeHtml(row.half_days)}</td>
                      <td>${escapeHtml(row.absent_days)}</td>
                      <td>${escapeHtml(row.total_working_hours)}</td>
                    </tr>`
                  )
                  .join('')}
              </tbody>
            </table></div>`
          : '<div class="empty-state">No attendance records for the current month yet.</div>'
      }
    </div>
  `;
  wireLeaveQuickActions(container, () => renderDashboardPage(container, { role: 'hr' }));
}

function renderEmployeeDashboard(container, data) {
  const profile = data.own_profile_summary;
  const todayAtt = data.today_attendance;
  const monthly = data.monthly_attendance_summary || {};
  const leaveSum = data.leave_summary || {};

  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">${profile ? escapeHtml(profile.full_name) : 'Employee Self-Service'}</h3>
          <p class="subtitle">${profile ? `${escapeHtml(profile.employee_id)} &middot; ${escapeHtml(profile.job_title)} &middot; ${escapeHtml(profile.department_name)}` : 'No employee profile linked to this account yet.'}</p>
        </div>
        ${
          profile
            ? `<div class="actions-cell">
                <button type="button" class="btn btn-primary btn-sm" id="dash-checkin" ${todayAtt ? 'disabled' : ''}>Check In Today</button>
                <button type="button" class="btn btn-success btn-sm" id="dash-checkout" ${!todayAtt || !todayAtt.check_in || todayAtt.check_out ? 'disabled' : ''}>Check Out</button>
              </div>`
            : ''
        }
      </div>
      ${
        todayAtt
          ? `<p class="subtitle">Today (${escapeHtml(todayAtt.attendance_date)}): ${statusBadge(todayAtt.status)} &middot; In: <strong>${escapeHtml(todayAtt.check_in || '—')}</strong> &middot; Out: <strong>${escapeHtml(todayAtt.check_out || '—')}</strong> &middot; Hours: <strong>${escapeHtml(todayAtt.total_working_hours)}</strong></p>`
          : '<p class="subtitle">You have not checked in today.</p>'
      }
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Month Working Days</div>
        <div class="kpi-value">${escapeHtml(monthly.total_working_days ?? 0)}</div>
        <div class="kpi-sub">${escapeHtml(monthly.present_days ?? 0)} Present &middot; ${escapeHtml(monthly.half_days ?? 0)} Half Day</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Month Working Hours</div>
        <div class="kpi-value">${escapeHtml(monthly.total_working_hours ?? '0.00')}</div>
        <div class="kpi-sub">${escapeHtml(monthly.year)}-${String(monthly.month || '').padStart(2, '0')}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Leave Applications</div>
        <div class="kpi-value">${escapeHtml(leaveSum.total_applications ?? 0)}</div>
        <div class="kpi-sub">${escapeHtml(leaveSum.pending ?? 0)} Pending &middot; ${escapeHtml(leaveSum.approved ?? 0)} Approved</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Approved Leave Days</div>
        <div class="kpi-value">${escapeHtml(leaveSum.total_approved_days ?? 0)}</div>
        <div class="kpi-sub">${escapeHtml(data.leave_balance_note || '')}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><h3 class="card-title">Recent Leave Applications</h3></div>
      ${
        data.recent_leave_applications.length
          ? `<div class="table-wrap"><table>
              <thead><tr><th>Type</th><th>Dates</th><th>Days</th><th>Status</th><th>Applied</th></tr></thead>
              <tbody>
                ${data.recent_leave_applications
                  .map(
                    (l) => `<tr>
                      <td>${escapeHtml(l.leave_type)}</td>
                      <td>${escapeHtml(l.start_date)} to ${escapeHtml(l.end_date)}</td>
                      <td>${escapeHtml(l.duration_days)}</td>
                      <td>${statusBadge(l.status)}</td>
                      <td>${formatDateTime(l.applied_at)}</td>
                    </tr>`
                  )
                  .join('')}
              </tbody>
            </table></div>`
          : '<div class="empty-state">No leave applications submitted yet.</div>'
      }
    </div>
  `;

  document.getElementById('dash-checkin')?.addEventListener('click', async () => {
    try {
      await apiRequest('/api/attendance/check-in/', { method: 'POST', body: {} });
      showToast('Checked in successfully!', 'success');
      renderDashboardPage(container, { role: 'employee' });
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('dash-checkout')?.addEventListener('click', async () => {
    try {
      await apiRequest('/api/attendance/check-out/', { method: 'POST', body: {} });
      showToast('Checked out and calculated working hours!', 'success');
      renderDashboardPage(container, { role: 'employee' });
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}

function renderPendingLeavesTable(items) {
  if (!items || !items.length) {
    return '<div class="empty-state">No pending leave applications.</div>';
  }
  return `
    <div class="table-wrap">
      <table>
        <thead><tr><th>Employee</th><th>Type</th><th>Dates</th><th>Action</th></tr></thead>
        <tbody>
          ${items
            .map(
              (l) => `<tr>
                <td><strong>${escapeHtml(l.employee_code)}</strong> ${escapeHtml(l.employee_name)}</td>
                <td>${escapeHtml(l.leave_type)}</td>
                <td>${escapeHtml(l.start_date)} &rarr; ${escapeHtml(l.end_date)}</td>
                <td class="actions-cell">
                  <button type="button" class="btn btn-success btn-sm" data-quick-approve="${l.id}">Approve</button>
                  <button type="button" class="btn btn-danger btn-sm" data-quick-reject="${l.id}">Reject</button>
                </td>
              </tr>`
            )
            .join('')}
        </tbody>
      </table>
    </div>
  `;
}

function wireLeaveQuickActions(container, reload) {
  container.querySelectorAll('[data-quick-approve]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/leaves/${btn.dataset.quickApprove}/approve/`, {
          method: 'POST',
          body: { review_comment: 'Approved from dashboard' },
        });
        showToast('Leave approved.', 'success');
        reload();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  });

  container.querySelectorAll('[data-quick-reject]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      try {
        await apiRequest(`/api/leaves/${btn.dataset.quickReject}/reject/`, {
          method: 'POST',
          body: { review_comment: 'Rejected from dashboard' },
        });
        showToast('Leave rejected.', 'info');
        reload();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  });
}
