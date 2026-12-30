// Reusable UI components for SAARTHI AI

export function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function statusBadge(status) {
  const s = String(status || 'Unknown');
  let cls = 'badge-neutral';
  if (['Passed', 'Completed', 'verified', 'confirmed', 'clarified', 'processed', 'good', 'High'].includes(s)) cls = 'badge-pass';
  else if (['Escalated', 'Requires Human Review', 'quality_warning', 'Awaiting Confirmation', 'Awaiting confirmation', 'open', 'Medium', 'pending'].includes(s)) cls = 'badge-warn';
  else if (['Conflict Detected', 'Conflicting', 'Failed', 'Validation Failed', 'Missing', 'Unreadable', 'missing', 'flagged', 'critical', 'high', 'Low', 'poor_quality_retake_recommended'].includes(s)) cls = 'badge-fail';
  else if (['In Progress', 'Ready for Review', 'Under Review', 'captured', 'edited'].includes(s)) cls = 'badge-info';
  return `<span class="badge-soft ${cls}">${escapeHtml(s)}</span>`;
}

export function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const bg = { success: 'bg-success', error: 'bg-danger', warning: 'bg-warning text-dark', info: 'bg-primary' }[type] || 'bg-primary';
  const el = document.createElement('div');
  el.className = `toast align-items-center text-white ${bg} border-0 show mb-2`;
  el.setAttribute('role', 'alert');
  el.innerHTML = `<div class="d-flex"><div class="toast-body small">${escapeHtml(message)}</div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

export function openModal(title, bodyHtml, footerHtml = '') {
  document.getElementById('appModalTitle').textContent = title;
  document.getElementById('appModalBody').innerHTML = bodyHtml;
  document.getElementById('appModalFooter').innerHTML = footerHtml || '<button type="button" class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Close</button>';
  const modal = bootstrap.Modal.getOrCreateInstance(document.getElementById('appModal'));
  modal.show();
  return modal;
}

export function emptyState(icon, title, desc) {
  return `<div class="text-center py-5 text-muted">
    <i class="bi ${icon} fs-1 opacity-50 d-block mb-2"></i>
    <div class="fw-semibold text-dark">${escapeHtml(title)}</div>
    <div class="small">${escapeHtml(desc)}</div>
  </div>`;
}
