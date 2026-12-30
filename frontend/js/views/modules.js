import { apiFetch, authFileUrl } from '../api.js';
import { escapeHtml, statusBadge, showToast, openModal, emptyState } from '../components.js';

export async function renderEscalations(root, ctx) {
  const data = await apiFetch('/api/escalations');
  const canReview = (ctx.user.roles || []).some(r => ['reviewer', 'admin'].includes(r));
  root.innerHTML = `
    <div class="s-card">
      <h6 class="fw-bold mb-3"><i class="bi bi-person-check me-1 text-warning"></i>Authorised Review &amp; Escalation Queue</h6>
      ${data.escalations.length ? data.escalations.map(e => `
        <div class="border rounded p-3 mb-2 small">
          <div class="d-flex justify-content-between align-items-start gap-2">
            <div>
              <strong>${escapeHtml(e.escalation_code)}</strong> · ${escapeHtml(e.task_ref)} (${escapeHtml(e.domain_name)})
              <div class="text-muted tiny">Raised by ${escapeHtml(e.raised_by_name)} · Reviewer: ${escapeHtml(e.reviewer_name || 'Unassigned')}</div>
            </div>
            ${statusBadge(e.status)}
          </div>
          <div class="mt-2"><strong>Reason:</strong> ${escapeHtml(e.reason)}</div>
          <div class="mt-1"><strong>Question:</strong> ${escapeHtml(e.question_for_reviewer)}</div>
          ${e.reviewer_comment ? `<div class="mt-1 text-success"><strong>Reviewer Note:</strong> ${escapeHtml(e.reviewer_comment)}</div>` : ''}
          <div class="mt-2 d-flex gap-2">
            <button class="btn btn-sm btn-outline-primary open-esc-task" data-id="${e.task_id}">Inspect Task &amp; Evidence</button>
            ${canReview ? `<button class="btn btn-sm btn-primary review-esc-btn" data-id="${e.id}" data-code="${escapeHtml(e.escalation_code)}">Record Review Action</button>` : ''}
          </div>
        </div>
      `).join('') : emptyState('bi-check-circle', 'No escalations', 'Professional decision escalations appear here.')}
    </div>
  `;
  root.querySelectorAll('.open-esc-task').forEach(b => b.addEventListener('click', () => ctx.openTask(Number(b.dataset.id))));
  root.querySelectorAll('.review-esc-btn').forEach(b => b.addEventListener('click', () => {
    openModal(`Review ${b.dataset.code}`,
      `<div class="mb-2"><label class="form-label small fw-semibold">Action</label>
        <select id="rev-status" class="form-select form-select-sm">
          <option value="clarified">Clarified (return to Ready for Review)</option>
          <option value="returned_for_correction">Returned for Correction</option>
          <option value="under_review">Mark Under Review</option>
          <option value="closed">Close Escalation</option>
        </select></div>
       <div class="mb-2"><label class="form-label small fw-semibold">Authorised Reviewer Comment</label>
        <textarea id="rev-comment" class="form-control form-control-sm" rows="3" required></textarea></div>`,
      `<button class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Cancel</button>
       <button class="btn btn-primary btn-sm" id="rev-save">Save Review</button>`
    );
    document.getElementById('rev-save').onclick = async () => {
      try {
        await apiFetch(`/api/escalations/${b.dataset.id}/review`, {
          method: 'POST',
          body: JSON.stringify({ status: document.getElementById('rev-status').value, reviewer_comment: document.getElementById('rev-comment').value }),
        });
        bootstrap.Modal.getInstance(document.getElementById('appModal')).hide();
        showToast('Reviewer action logged in audit trail.', 'success');
        renderEscalations(root, ctx);
      } catch (e) { showToast(e.message, 'error'); }
    };
  }));
}

export async function renderRag(root, ctx = null) {
  let docsHtml = '';
  let llmBadge = '';
  try {
    const d = await apiFetch('/api/rag/documents');
    docsHtml = d.documents.map(doc => `
      <tr>
        <td><span class="badge-soft badge-info">${escapeHtml(doc.domain)}</span></td>
        <td class="fw-semibold">${escapeHtml(doc.filename)}</td>
        <td>${Math.round(doc.size_bytes / 1024 * 10) / 10} KB</td>
        <td>${statusBadge(doc.status)}</td>
      </tr>
    `).join('');
  } catch (e) {
    docsHtml = `<tr><td colspan="4" class="text-danger small">${escapeHtml(e.message)}</td></tr>`;
  }
  try {
    const ls = await apiFetch('/api/llm/status');
    const info = ls.data?.llm || {};
    llmBadge = info.connected
      ? `<span class="badge-soft badge-pass">LLM Connected: ${escapeHtml(info.provider)} (${escapeHtml(info.model || '')})</span>`
      : `<span class="badge-soft badge-warn">LLM Offline → Safe Grounded Extractive Fallback</span>`;
  } catch { llmBadge = ''; }

  const isAdmin = (ctx?.user?.roles || []).includes('admin');

  root.innerHTML = `
    <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
      <div class="small text-muted">Hybrid <strong>BM25 + TF-IDF (RRF)</strong> domain-isolated retrieval across approved SOPs.</div>
      <div>${llmBadge}</div>
    </div>
    <div class="row g-3">
      <div class="col-lg-7">
        <div class="s-card mb-3">
          <h6 class="fw-bold mb-2"><i class="bi bi-book me-1 text-primary"></i>Domain-Isolated Knowledge Query (Hybrid RAG)</h6>
          <p class="tiny text-muted">Searches only the selected domain. Refuses to fabricate answers or citations when no relevant passage matches.</p>
          <form id="rag-form" class="row g-2">
            <div class="col-md-4">
              <select id="rag-domain" class="form-select form-select-sm">
                <option value="nursing">Nursing SOPs</option>
                <option value="healthcare">General Healthcare</option>
                <option value="agriculture">Agriculture SOPs</option>
                <option value="veterinary">Veterinary SOPs</option>
              </select>
            </div>
            <div class="col-md-6">
              <input id="rag-q" class="form-control form-control-sm" placeholder="Ask about SOP (e.g., discharge continuation instruction)..." required />
            </div>
            <div class="col-md-2"><button class="btn btn-sm btn-primary w-100">Search</button></div>
          </form>
          <div id="rag-result" class="mt-3"></div>
        </div>
        ${isAdmin ? `
        <div class="s-card">
          <h6 class="fw-bold mb-2"><i class="bi bi-cloud-plus me-1 text-teal"></i>Admin — Add Approved SOP Document</h6>
          <form id="rag-upload-form" class="small">
            <div class="row g-2 mb-2">
              <div class="col-md-5">
                <select id="rag-up-domain" class="form-select form-select-sm">
                  <option value="nursing">Nursing</option>
                  <option value="healthcare">Healthcare</option>
                  <option value="veterinary">Veterinary</option>
                  <option value="agriculture">Agriculture</option>
                </select>
              </div>
              <div class="col-md-7">
                <input id="rag-up-name" class="form-control form-control-sm" placeholder="Filename (e.g., ward_handover_sop.md)" required />
              </div>
            </div>
            <textarea id="rag-up-content" class="form-control form-control-sm mb-2" rows="4" placeholder="Paste approved SOP markdown or plain text..." required></textarea>
            <button class="btn btn-sm btn-teal"><i class="bi bi-plus-circle me-1"></i>Save &amp; Index into Domain</button>
          </form>
        </div>` : `<div class="alert alert-light border tiny">Sign in as <strong>Administrator</strong> to upload new SOP documents into a domain knowledge base.</div>`}
      </div>
      <div class="col-lg-5">
        <div class="s-card">
          <h6 class="fw-bold mb-2">Indexed Knowledge Documents</h6>
          <table class="table table-sm small mb-0">
            <thead class="table-light"><tr><th>Domain</th><th>File</th><th>Size</th><th>Status</th></tr></thead>
            <tbody>${docsHtml}</tbody>
          </table>
        </div>
      </div>
    </div>
  `;
  root.querySelector('#rag-upload-form')?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    try {
      const r = await apiFetch('/api/rag/upload', {
        method: 'POST',
        body: JSON.stringify({
          domain: root.querySelector('#rag-up-domain').value,
          filename: root.querySelector('#rag-up-name').value,
          content: root.querySelector('#rag-up-content').value,
        }),
      });
      showToast(`Indexed ${r.filename} into ${r.domain} (${r.bytes} bytes).`, 'success');
      renderRag(root, ctx);
    } catch (e) { showToast(e.message, 'error'); }
  });
  root.querySelector('#rag-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const out = root.querySelector('#rag-result');
    out.innerHTML = '<div class="small text-muted">Searching isolated domain corpus…</div>';
    try {
      const r = await apiFetch('/api/rag/query', {
        method: 'POST',
        body: JSON.stringify({ domain: root.querySelector('#rag-domain').value, query: root.querySelector('#rag-q').value }),
      });
      const res = r.result;
      out.innerHTML = `
        <div class="alert ${res.found ? 'alert-light border' : 'alert-warning'} small">
          <div class="fw-semibold mb-1">${res.found ? 'Grounded Source Retrieval (Hybrid BM25 + TF-IDF)' : 'No Matching Source Found'}</div>
          <div>${escapeHtml(res.answer)}</div>
          ${res.sources?.length ? `<div class="mt-2 pt-2 border-top tiny">${res.sources.map(s => `<div>• <strong>${escapeHtml(s.source_file)}</strong> (chunk #${s.chunk_index}, TF-IDF ${s.similarity_score}, BM25 ${s.bm25_score ?? '-'})</div>`).join('')}</div>` : ''}
        </div>
      `;
    } catch (e) { out.innerHTML = `<div class="alert alert-danger small">${escapeHtml(e.message)}</div>`; }
  });
}

export async function renderPredictions(root) {
  const data = await apiFetch('/api/predictions');
  root.innerHTML = `
    <div class="authority-banner mb-3">
      <strong>Fact vs Reminder vs ML Prediction Separation:</strong> Upcoming vaccination dates are <em>scheduled reminders</em>, NOT ML predictions. Prototype logistic risk model uses synthetic demo features and is clearly labeled.
    </div>
    <div class="row g-3">
      <div class="col-lg-5">
        <div class="s-card">
          <h6 class="fw-bold mb-2">Run Documentation Delay Risk Estimator</h6>
          <form id="pred-form" class="small">
            <div class="mb-2"><label>Missing fields count</label><input type="number" id="p-miss" class="form-control form-control-sm" value="2" min="0" /></div>
            <div class="mb-2"><label>Conflict count</label><input type="number" id="p-conf" class="form-control form-control-sm" value="1" min="0" /></div>
            <div class="mb-2"><label>Image/Audio quality warnings</label><input type="number" id="p-warn" class="form-control form-control-sm" value="1" min="0" /></div>
            <div class="mb-2"><label>Checklist incomplete ratio (0–1)</label><input type="number" step="0.1" id="p-ratio" class="form-control form-control-sm" value="0.4" min="0" max="1" /></div>
            <div class="form-check mb-2"><input type="checkbox" id="p-aud" class="form-check-input" checked /><label class="form-check-label">Uncertain / noisy audio note</label></div>
            <button class="btn btn-sm btn-primary w-100">Run Explainable Prediction</button>
          </form>
          <div id="pred-out" class="mt-3"></div>
        </div>
      </div>
      <div class="col-lg-7">
        <div class="s-card mb-3">
          <h6 class="fw-bold mb-2">Scheduled Reminders (Calendar-based, NOT ML)</h6>
          ${data.scheduled_reminders.length ? data.scheduled_reminders.map(r => `
            <div class="d-flex justify-content-between border rounded p-2 mb-2 small">
              <div><span class="badge-soft badge-info me-1">Scheduled Reminder</span><strong>${escapeHtml(r.title)}</strong><div class="tiny text-muted">${escapeHtml(r.domain_name)} · ${escapeHtml(r.ref_code)}</div></div>
              <div class="fw-semibold text-nowrap">Due: ${escapeHtml(r.due_date)}</div>
            </div>
          `).join('') : '<div class="small text-muted">No scheduled reminders.</div>'}
        </div>
        <div class="s-card">
          <h6 class="fw-bold mb-2">Recent ML Prediction Logs</h6>
          ${data.predictions.length ? data.predictions.map(p => `
            <div class="border rounded p-2 mb-2 small">
              <div class="d-flex justify-content-between"><strong>${escapeHtml(p.prediction_output)}</strong><span class="badge-soft badge-teal">${escapeHtml(p.record_kind)}</span></div>
              <div class="tiny text-muted">${escapeHtml(p.model_name)} v${escapeHtml(p.model_version)} · ${escapeHtml(p.time_horizon || '')}</div>
              <div class="tiny text-warning mt-1">${escapeHtml(p.uncertainty_note || '')}</div>
            </div>
          `).join('') : '<div class="small text-muted">Run the estimator on the left to record a prediction.</div>'}
        </div>
      </div>
    </div>
  `;
  root.querySelector('#pred-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    try {
      const r = await apiFetch('/api/predictions/run', {
        method: 'POST',
        body: JSON.stringify({
          missing_fields_count: Number(root.querySelector('#p-miss').value),
          conflict_count: Number(root.querySelector('#p-conf').value),
          quality_warnings_count: Number(root.querySelector('#p-warn').value),
          checklist_incomplete_ratio: Number(root.querySelector('#p-ratio').value),
          has_uncertain_audio: root.querySelector('#p-aud').checked,
        }),
      });
      const pr = r.prediction;
      root.querySelector('#pred-out').innerHTML = `
        <div class="alert alert-light border small">
          <strong>${escapeHtml(pr.prediction_output)}</strong>
          <div class="tiny text-muted mt-1">${escapeHtml(pr.uncertainty_note)}</div>
          <div class="mt-2 tiny fw-semibold">Feature contributions (logistic regression):</div>
          ${pr.explanation.feature_contributions.map(c => `<div class="tiny">${escapeHtml(c.feature)}: val=${c.value}, contrib=${c.contribution}</div>`).join('')}
        </div>
      `;
    } catch (e) { showToast(e.message, 'error'); }
  });
}

export async function renderDomainModule(root, slug, title, desc, ctx = null) {
  const data = await apiFetch(`/api/domain-records?domain=${encodeURIComponent(slug)}`);
  const imgMap = {
    healthcare: '/assets/domain-healthcare.jpg',
    veterinary: '/assets/domain-veterinary.jpg',
    agriculture: '/assets/domain-agriculture.jpg',
  };
  const taskMap = { healthcare: 1, veterinary: 3, agriculture: 4 };
  const imgSrc = imgMap[slug] || '/assets/domain-healthcare.jpg';
  const demoTaskId = taskMap[slug] || 1;
  root.innerHTML = `
    <div class="s-card p-0 overflow-hidden mb-3">
      <div class="row g-0 align-items-center">
        <div class="col-md-4"><img src="${imgSrc}" alt="${escapeHtml(title)}" class="w-100 h-100" style="min-height:150px;max-height:190px;object-fit:cover" /></div>
        <div class="col-md-8 p-3 p-md-4">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
            <h5 class="fw-bold mb-0 text-navy">${escapeHtml(title)}</h5>
            <span class="badge-soft badge-warn">Expert Escalation Enforced</span>
          </div>
          <p class="small text-muted mb-3">${escapeHtml(desc)}</p>
          <div class="d-flex flex-wrap gap-2">
            <button class="btn btn-sm btn-primary" id="dm-open-task"><i class="bi bi-clipboard2-check me-1"></i>Open Guided Task Workspace</button>
            <button class="btn btn-sm btn-outline-secondary" id="dm-open-rag"><i class="bi bi-book me-1"></i>Query ${escapeHtml(title)} SOP</button>
          </div>
        </div>
      </div>
    </div>
    <div class="s-card">
      <h6 class="fw-bold mb-3">Recorded Profiles &amp; Observations (${data.records.length})</h6>
      ${data.records.length ? `<div class="row g-3">${data.records.map(r => {
        const d = typeof r.data_json === 'string' ? JSON.parse(r.data_json) : r.data_json;
        return `<div class="col-md-6"><div class="border rounded p-3 h-100 small">
          <div class="d-flex justify-content-between"><strong>${escapeHtml(r.title)}</strong><span class="badge-soft badge-info">${escapeHtml(r.ref_code)}</span></div>
          ${r.due_date ? `<div class="tiny text-warning fw-semibold mt-1">Scheduled reminder due: ${escapeHtml(r.due_date)} (calendar reminder, NOT ML)</div>` : ''}
          <pre class="tiny bg-light p-2 rounded mt-2 mb-0">${escapeHtml(JSON.stringify(d, null, 2))}</pre>
        </div></div>`;
      }).join('')}</div>` : emptyState('bi-folder2-open', `No ${title} records yet`, 'Domain records share the Universal Task Engine and Evidence Repository.')}
    </div>
  `;
  root.querySelector('#dm-open-task')?.addEventListener('click', () => { if (ctx) ctx.openTask(demoTaskId); });
  root.querySelector('#dm-open-rag')?.addEventListener('click', () => { if (ctx) ctx.navigate('rag'); });
}

export async function renderEvidenceRepo(root) {
  const data = await apiFetch('/api/evidence');
  root.innerHTML = `<div class="s-card"><h6 class="fw-bold mb-3">Central Evidence Repository</h6>
    ${data.evidence.length ? `<div class="table-responsive"><table class="table table-sm small align-middle mb-0">
      <thead class="table-light"><tr><th>Code</th><th>File</th><th>Task</th><th>Type</th><th>Quality</th><th>Status</th><th></th></tr></thead>
      <tbody>${data.evidence.map(e => `<tr>
        <td class="fw-semibold">${escapeHtml(e.evidence_code)}</td>
        <td>${escapeHtml(e.original_filename)}</td>
        <td>${escapeHtml(e.task_ref)}</td>
        <td>${escapeHtml(e.evidence_type)}</td>
        <td>${e.quality_score !== null ? `${e.quality_score}/100` : 'N/A'}</td>
        <td>${statusBadge(e.processing_status)}</td>
        <td><a class="btn btn-sm btn-outline-primary py-0" target="_blank" href="${authFileUrl(`/api/evidence/${e.id}/file`)}">Open</a></td>
      </tr>`).join('')}</tbody></table></div>` : emptyState('bi-archive', 'Evidence repository empty', 'Upload evidence from any task workspace.')}
  </div>`;
}

export async function renderReports(root) {
  const data = await apiFetch('/api/reports');
  root.innerHTML = `<div class="s-card"><h6 class="fw-bold mb-3">Generated Task-Completion Quality Dossiers</h6>
    ${data.reports.length ? `<div class="table-responsive"><table class="table table-sm small align-middle mb-0">
      <thead class="table-light"><tr><th>Report Code</th><th>Task</th><th>Final Status</th><th>Format</th><th>Created</th><th></th></tr></thead>
      <tbody>${data.reports.map(r => `<tr>
        <td class="fw-semibold">${escapeHtml(r.report_code)}</td>
        <td>${escapeHtml(r.task_ref)} — ${escapeHtml(r.title)}</td>
        <td>${statusBadge(r.final_status)}</td>
        <td class="text-uppercase">${escapeHtml(r.format)}</td>
        <td class="tiny">${escapeHtml(String(r.created_at).slice(0, 19))}</td>
        <td><a class="btn btn-sm btn-primary py-0" target="_blank" href="${authFileUrl(`/api/reports/${r.id}/download`)}">Download</a></td>
      </tr>`).join('')}</tbody></table></div>` : emptyState('bi-file-earmark-pdf', 'No dossiers generated yet', 'Open any task workspace and click Generate Dossier.')}
  </div>`;
}

export async function renderNotifications(root) {
  const data = await apiFetch('/api/notifications');
  root.innerHTML = `<div class="s-card"><h6 class="fw-bold mb-3">Notifications</h6>
    ${data.notifications.length ? data.notifications.map(n => `
      <div class="border rounded p-2 mb-2 small">
        <div class="d-flex justify-content-between"><strong>${escapeHtml(n.title)}</strong><span class="tiny text-muted">${escapeHtml(String(n.created_at).slice(0, 16))}</span></div>
        <div class="tiny text-muted mt-1">${escapeHtml(n.message)}</div>
      </div>`).join('') : emptyState('bi-bell', 'All caught up', 'No notifications.')}
  </div>`;
}

export async function renderUsers(root) {
  try {
    const data = await apiFetch('/api/users');
    root.innerHTML = `<div class="s-card"><h6 class="fw-bold mb-3">User &amp; Role Management</h6>
      <table class="table table-sm small mb-0"><thead class="table-light"><tr><th>Name</th><th>Email</th><th>Roles</th><th>Department</th><th>Last Login</th></tr></thead>
      <tbody>${data.users.map(u => `<tr><td>${escapeHtml(u.full_name)}</td><td>${escapeHtml(u.email)}</td><td>${escapeHtml(u.role_names || '')}</td><td>${escapeHtml(u.department || '')}</td><td class="tiny">${escapeHtml(u.last_login_at || 'Never')}</td></tr>`).join('')}</tbody></table></div>`;
  } catch (e) { root.innerHTML = `<div class="alert alert-warning small">${escapeHtml(e.message)}</div>`; }
}

export async function renderAuditLogs(root) {
  try {
    const data = await apiFetch('/api/audit-logs');
    root.innerHTML = `<div class="s-card"><h6 class="fw-bold mb-3">Immutable Audit Trail</h6>
      <div class="table-responsive"><table class="table table-sm small mb-0"><thead class="table-light"><tr><th>Time</th><th>User</th><th>Action</th><th>Entity</th><th>IP</th></tr></thead>
      <tbody>${data.logs.map(l => `<tr><td class="tiny text-nowrap">${escapeHtml(String(l.created_at).slice(0, 19))}</td><td>${escapeHtml(l.user_name || 'System')}</td><td><span class="badge-soft badge-info">${escapeHtml(l.action)}</span></td><td class="tiny">${escapeHtml(l.entity_type || '')} #${escapeHtml(l.entity_id || '')}</td><td class="tiny">${escapeHtml(l.ip_address || '')}</td></tr>`).join('')}</tbody></table></div></div>`;
  } catch (e) { root.innerHTML = `<div class="alert alert-warning small">${escapeHtml(e.message)}</div>`; }
}
