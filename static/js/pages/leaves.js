import { apiRequest } from '../api.js';
import { closeModal, escapeHtml, openModal, renderPagination, showToast, statusBadge } from '../ui.js';

export async function renderLeavesPage(container, user) {
  const isManager = user.role === 'admin' || user.role === 'hr';
  const state = { page: 1, status: '', leave_type: '', scope: isManager ? 'all' : 'mine' };

  container.innerHTML = `
    <div class="card">
      <div class="toolbar">
        <div class="subtabs">
          ${
            isManager
              ? `<button type="button" class="subtab active" data-leave-scope="all">All Applications</button>
                 ${user.employee_id ? '<button type="button" class="subtab" data-leave-scope="mine">My Applications</button>' : ''}`
              : '<button type="button" class="subtab active" data-leave-scope="mine">My Applications</button>'
          }
        </div>
        ${user.employee_id ? '<button type="button" class="btn btn-primary" id="btn-apply-leave">+ Apply for Leave</button>' : ''}
      </div>
    </div>

    <div id="leave-summary-cards" class="kpi-grid"></div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Leave Applications</h3>
        <div class="toolbar-filters">
          <select id="leave-type-filter">
            <option value="">All Types</option>
            <option value="Casual">Casual</option>
            <option value="Sick">Sick</option>
            <option value="Earned">Earned</option>
            <option value="Unpaid">Unpaid</option>
          </select>
          <select id="leave-status-filter">
            <option value="">All Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
            <option value="Cancelled">Cancelled</option>
          </select>
        </div>
      </div>
      <div id="leave-table-container"><div class="empty-state">Loading leave applications...</div></div>
      <div id="leave-pagination"></div>
    </div>
  `;

  async function loadSummary() {
    const wrap = document.getElementById('leave-summary-cards');
    try {
      const s = await apiRequest('/api/leaves/summary/');
      wrap.innerHTML = `
        <div class="kpi-card"><div class="kpi-label">Total</div><div class="kpi-value">${escapeHtml(s.total_applications)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Pending</div><div class="kpi-value">${escapeHtml(s.pending)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Approved</div><div class="kpi-value">${escapeHtml(s.approved)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Approved Days</div><div class="kpi-value">${escapeHtml(s.total_approved_days)}</div></div>
      `;
    } catch {
      wrap.innerHTML = '';
    }
  }

  async function loadLeaves() {
    const params = new URLSearchParams({ page: state.page });
    if (state.status) params.set('status', state.status);
    if (state.leave_type) params.set('leave_type', state.leave_type);

    const endpoint = state.scope === 'mine' ? '/api/leaves/my-leaves/' : '/api/leaves/';
    const wrap = document.getElementById('leave-table-container');
    const pageWrap = document.getElementById('leave-pagination');

    try {
      const data = await apiRequest(`${endpoint}?${params.toString()}`);
      const rows = data.results || [];
      if (!rows.length) {
        wrap.innerHTML = '<div class="empty-state">No leave applications found.</div>';
        pageWrap.innerHTML = '';
        return;
      }

      wrap.innerHTML = `
        <div class="table-wrap"><table>
          <thead>
            <tr>
              <th>Employee</th>
              <th>Type</th>
              <th>Dates</th>
              <th>Days</th>
              <th>Reason</th>
              <th>Status</th>
              <th>Reviewer / Comment</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${rows
              .map((l) => {
                const isOwn = user.employee_id && l.employee === user.employee_id;
                const canReview = isManager && !isOwn && l.status === 'Pending';
                const canCancel = (isOwn || isManager) && l.status === 'Pending';
                return `<tr>
                  <td><strong>${escapeHtml(l.employee_code)}</strong> ${escapeHtml(l.employee_name)}</td>
                  <td>${escapeHtml(l.leave_type)}</td>
                  <td>${escapeHtml(l.start_date)} &rarr; ${escapeHtml(l.end_date)}</td>
                  <td>${escapeHtml(l.duration_days)}</td>
                  <td>${escapeHtml(l.reason)}</td>
                  <td>${statusBadge(l.status)}</td>
                  <td>${l.reviewed_by_username ? `${escapeHtml(l.reviewed_by_username)}${l.review_comment ? `: ${escapeHtml(l.review_comment)}` : ''}` : '—'}</td>
                  <td class="actions-cell">
                    ${canReview ? `<button type="button" class="btn btn-success btn-sm" data-leave-review="${l.id}" data-target="Approved">Approve</button>` : ''}
                    ${canReview ? `<button type="button" class="btn btn-danger btn-sm" data-leave-review="${l.id}" data-target="Rejected">Reject</button>` : ''}
                    ${canCancel ? `<button type="button" class="btn btn-outline btn-sm" data-leave-cancel="${l.id}">Cancel</button>` : ''}
                    ${!canReview && !canCancel ? '—' : ''}
                  </td>
                </tr>`;
              })
              .join('')}
          </tbody>
        </table></div>
      `;

      pageWrap.innerHTML = '';
      pageWrap.appendChild(
        renderPagination(data, state.page, (nextPage) => {
          state.page = nextPage;
          loadLeaves();
        })
      );

      wrap.querySelectorAll('[data-leave-review]').forEach((btn) => {
        btn.addEventListener('click', () => {
          openReviewModal(btn.dataset.leaveReview, btn.dataset.target, () => {
            loadLeaves();
            loadSummary();
          });
        });
      });

      wrap.querySelectorAll('[data-leave-cancel]').forEach((btn) => {
        btn.addEventListener('click', async () => {
          if (!confirm('Cancel this pending leave application?')) return;
          try {
            await apiRequest(`/api/leaves/${btn.dataset.leaveCancel}/cancel/`, { method: 'POST', body: {} });
            showToast('Leave application cancelled.', 'info');
            loadLeaves();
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

  container.querySelectorAll('[data-leave-scope]').forEach((tab) => {
    tab.addEventListener('click', () => {
      container.querySelectorAll('[data-leave-scope]').forEach((t) => t.classList.remove('active'));
      tab.classList.add('active');
      state.scope = tab.dataset.leaveScope;
      state.page = 1;
      loadLeaves();
    });
  });

  document.getElementById('leave-type-filter').addEventListener('change', (e) => {
    state.leave_type = e.target.value;
    state.page = 1;
    loadLeaves();
  });

  document.getElementById('leave-status-filter').addEventListener('change', (e) => {
    state.status = e.target.value;
    state.page = 1;
    loadLeaves();
  });

  document.getElementById('btn-apply-leave')?.addEventListener('click', () => {
    openApplyLeaveModal(() => {
      loadLeaves();
      loadSummary();
    });
  });

  loadSummary();
  loadLeaves();
}

function openApplyLeaveModal(onSaved) {
  const todayStr = new Date().toISOString().slice(0, 10);
  const body = openModal(
    'Apply for Leave',
    `
    <form id="leave-apply-form" class="auth-form">
      <div class="field">
        <label for="l-type">Leave Type</label>
        <select id="l-type" name="leave_type">
          <option value="Casual">Casual</option>
          <option value="Sick">Sick</option>
          <option value="Earned">Earned</option>
          <option value="Unpaid">Unpaid</option>
        </select>
      </div>
      <div class="grid-2">
        <div class="field">
          <label for="l-start">Start Date</label>
          <input id="l-start" name="start_date" type="date" required value="${todayStr}">
        </div>
        <div class="field">
          <label for="l-end">End Date</label>
          <input id="l-end" name="end_date" type="date" required value="${todayStr}">
        </div>
      </div>
      <div class="field">
        <label for="l-reason">Reason</label>
        <textarea id="l-reason" name="reason" rows="3" required placeholder="Briefly explain your leave request..."></textarea>
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn btn-primary">Submit Application</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#leave-apply-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const f = e.target;
    try {
      await apiRequest('/api/leaves/', {
        method: 'POST',
        body: {
          leave_type: f.leave_type.value,
          start_date: f.start_date.value,
          end_date: f.end_date.value,
          reason: f.reason.value.trim(),
        },
      });
      closeModal();
      showToast('Leave application submitted!', 'success');
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}

function openReviewModal(leaveId, targetStatus, onSaved) {
  const body = openModal(
    `${targetStatus === 'Approved' ? 'Approve' : 'Reject'} Leave Application`,
    `
    <form id="leave-review-form" class="auth-form">
      <div class="field">
        <label for="r-comment">Review Comment (optional)</label>
        <textarea id="r-comment" name="review_comment" rows="3" placeholder="Add review note..."></textarea>
      </div>
      <div class="modal-actions">
        <button type="button" class="btn btn-outline" id="cancel-modal">Cancel</button>
        <button type="submit" class="btn ${targetStatus === 'Approved' ? 'btn-success' : 'btn-danger'}">Confirm ${targetStatus}</button>
      </div>
    </form>
  `
  );

  body.querySelector('#cancel-modal').addEventListener('click', closeModal);
  body.querySelector('#leave-review-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await apiRequest(`/api/leaves/${leaveId}/`, {
        method: 'PATCH',
        body: {
          status: targetStatus,
          review_comment: e.target.review_comment.value.trim(),
        },
      });
      closeModal();
      showToast(`Leave ${targetStatus.toLowerCase()}.`, 'success');
      onSaved();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
}
