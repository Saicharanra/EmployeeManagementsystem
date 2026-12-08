export function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 4000);
}

export function openModal(title, htmlContent) {
  const overlay = document.getElementById('modal-overlay');
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML = htmlContent;
  overlay.classList.remove('hidden');
  return document.getElementById('modal-body');
}

export function closeModal() {
  document.getElementById('modal-overlay').classList.add('hidden');
  document.getElementById('modal-body').innerHTML = '';
}

export function statusBadge(statusValue) {
  const s = String(statusValue || '');
  const lower = s.toLowerCase();
  let variant = 'badge-neutral';
  if (['active', 'present', 'approved'].includes(lower)) variant = 'badge-success';
  else if (['pending', 'half day', 'on leave'].includes(lower)) variant = 'badge-warning';
  else if (['inactive', 'absent', 'rejected'].includes(lower)) variant = 'badge-danger';
  else if (['cancelled'].includes(lower)) variant = 'badge-neutral';
  return `<span class="badge ${variant}">${escapeHtml(s)}</span>`;
}

export function renderPagination(data, currentPage, onPageChange) {
  const total = data.count || 0;
  const pageSize = 10;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const wrap = document.createElement('div');
  wrap.className = 'pagination';
  wrap.innerHTML = `
    <span>Showing page ${currentPage} of ${totalPages} (${total} total)</span>
    <div class="actions-cell">
      <button type="button" class="btn btn-outline btn-sm" ${!data.previous ? 'disabled' : ''} data-page="${currentPage - 1}">Previous</button>
      <button type="button" class="btn btn-outline btn-sm" ${!data.next ? 'disabled' : ''} data-page="${currentPage + 1}">Next</button>
    </div>
  `;
  wrap.querySelectorAll('button[data-page]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = Number(btn.dataset.page);
      if (next >= 1) onPageChange(next);
    });
  });
  return wrap;
}

export function renderBarList(items, labelFn, valueFn) {
  if (!items || !items.length) {
    return '<div class="empty-state">No data available yet.</div>';
  }
  const maxVal = Math.max(1, ...items.map((item) => Number(valueFn(item)) || 0));
  return `
    <div class="bar-list">
      ${items
        .map((item) => {
          const val = Number(valueFn(item)) || 0;
          const pct = Math.round((val / maxVal) * 100);
          return `
            <div class="bar-row">
              <div class="bar-meta">
                <span>${escapeHtml(labelFn(item))}</span>
                <strong>${escapeHtml(val)}</strong>
              </div>
              <div class="bar-track">
                <div class="bar-fill" style="width:${pct}%"></div>
              </div>
            </div>
          `;
        })
        .join('')}
    </div>
  `;
}

export function formatDateTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return escapeHtml(iso);
  return d.toLocaleString();
}
