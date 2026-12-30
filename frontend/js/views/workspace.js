import { apiFetch, authFileUrl } from '../api.js';
import { escapeHtml, statusBadge, showToast, openModal, emptyState } from '../components.js';

export async function renderTaskList(root, ctx, domainFilter = '') {
  root.innerHTML = `<div class="text-center py-5 text-muted"><div class="spinner-border spinner-border-sm me-2"></div>Loading tasks…</div>`;
  try {
    const qs = domainFilter ? `?domain=${encodeURIComponent(domainFilter)}` : '';
    const data = await apiFetch(`/api/tasks${qs}`);
    const tpls = await apiFetch('/api/templates');

    root.innerHTML = `
      <div class="d-flex flex-wrap justify-content-between align-items-center mb-3 gap-2">
        <div class="pipeline-ribbon">
          <span class="pipeline-step">1. Capture</span>
          <span class="pipeline-step">2. Extract</span>
          <span class="pipeline-step">3. Link Evidence</span>
          <span class="pipeline-step">4. Validate</span>
          <span class="pipeline-step">5. Escalate</span>
          <span class="pipeline-step">6. Dossier</span>
        </div>
        <button class="btn btn-sm btn-primary" id="btn-create-task-here"><i class="bi bi-plus-lg me-1"></i>Create New Task</button>
      </div>

      <div class="s-card mb-3">
        <h6 class="fw-bold mb-2">Configured Universal Task Templates</h6>
        <div class="row g-2">
          ${tpls.templates.map(tpl => `
            <div class="col-md-6 col-xl-3">
              <div class="border rounded p-2 h-100 bg-light">
                <div class="tiny fw-semibold text-primary">${escapeHtml(tpl.code)} · ${escapeHtml(tpl.domain_name)}</div>
                <div class="small fw-semibold mt-1">${escapeHtml(tpl.name)}</div>
                <div class="tiny text-muted mt-1">${tpl.checklist_count} checklist · ${tpl.field_count} fields · ${tpl.rule_count} rules</div>
              </div>
            </div>
          `).join('')}
        </div>
      </div>

      <div class="s-card">
        <h6 class="fw-bold mb-3">Task Execution Queue</h6>
        ${data.tasks.length ? `
          <div class="table-responsive">
            <table class="table table-hover align-middle small mb-0">
              <thead class="table-light">
                <tr><th>Ref</th><th>Title / Subject</th><th>Domain</th><th>Template</th><th>Status</th><th></th></tr>
              </thead>
              <tbody>
                ${data.tasks.map(t => `
                  <tr>
                    <td class="fw-semibold">${escapeHtml(t.task_ref)}</td>
                    <td>
                      <div class="fw-semibold">${escapeHtml(t.title)}</div>
                      <div class="tiny text-muted">Subject: ${escapeHtml(t.subject_ref || 'N/A')} ${t.stress_tag ? `· Stress: ${escapeHtml(t.stress_tag)}` : ''}</div>
                    </td>
                    <td>${escapeHtml(t.domain_name)}</td>
                    <td class="tiny">${escapeHtml(t.template_name)}</td>
                    <td>${statusBadge(t.status)}</td>
                    <td class="text-end"><button class="btn btn-sm btn-primary open-ws" data-id="${t.id}">Open Workspace</button></td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        ` : emptyState('bi-clipboard-check', 'No tasks in this view', 'Create a new task using any configured template.')}
      </div>
    `;

    root.querySelector('#btn-create-task-here')?.addEventListener('click', () => ctx.openNewTaskModal());
    root.querySelectorAll('.open-ws').forEach(b => b.addEventListener('click', () => ctx.openTask(Number(b.dataset.id))));
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}

export async function renderTaskWorkspace(root, ctx, taskId) {
  root.innerHTML = `<div class="text-center py-5 text-muted"><div class="spinner-border spinner-border-sm me-2"></div>Loading guided workspace…</div>`;
  try {
    const d = await apiFetch(`/api/tasks/${taskId}`);
    const t = d.task;
    const verifiedCount = d.checklist.filter(c => ['verified', 'captured'].includes(c.status)).length;
    const pct = d.checklist.length ? Math.round((verifiedCount / d.checklist.length) * 100) : 0;

    root.innerHTML = `
      <div class="d-flex flex-wrap justify-content-between align-items-start mb-3 gap-2">
        <div>
          <button class="btn btn-sm btn-link px-0 text-decoration-none" id="ws-back"><i class="bi bi-arrow-left"></i> Back to Tasks</button>
          <div class="d-flex align-items-center gap-2 flex-wrap">
            <h5 class="fw-bold mb-0">${escapeHtml(t.task_ref)} — ${escapeHtml(t.title)}</h5>
            ${statusBadge(t.status)}
            ${t.is_demo_data ? '<span class="badge bg-warning text-dark">FICTIONAL DEMO</span>' : ''}
          </div>
          <div class="small text-muted">Domain: ${escapeHtml(t.domain_name)} · Template: ${escapeHtml(t.template_code)} · Subject: <strong>${escapeHtml(t.subject_ref || 'Not set')}</strong></div>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <button class="btn btn-sm btn-outline-secondary" id="ws-load-demo"><i class="bi bi-box-seam me-1"></i>Load Demo Docs</button>
          <button class="btn btn-sm btn-teal" id="ws-run-pipeline"><i class="bi bi-cpu me-1"></i>Run 9-Agent Pipeline</button>
          <button class="btn btn-sm btn-outline-danger" id="ws-escalate"><i class="bi bi-exclamation-triangle me-1"></i>Escalate</button>
          <button class="btn btn-sm btn-primary" id="ws-gen-report"><i class="bi bi-file-earmark-pdf me-1"></i>Generate Dossier</button>
        </div>
      </div>

      ${t.escalation_policy ? `<div class="authority-banner mb-3"><strong>Escalation Policy:</strong> ${escapeHtml(t.escalation_policy)}</div>` : ''}

      <!-- EY Stress Conditions 1-Click Test Bar -->
      <div class="s-card mb-3 py-2 px-3 bg-light">
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2">
          <div class="small fw-semibold text-navy"><i class="bi bi-lightning-charge-fill text-warning me-1"></i>Demo &amp; Stress Packs:</div>
          <div class="d-flex flex-wrap gap-1">
            ${t.domain_slug === 'veterinary' ? `<button class="btn btn-sm btn-teal stress-btn" data-scenario="vet_demo"><i class="bi bi-shield-plus me-1"></i>Load Vet Demo Pack</button>` : ''}
            ${t.domain_slug === 'agriculture' ? `<button class="btn btn-sm btn-success stress-btn" data-scenario="agri_demo"><i class="bi bi-flower1 me-1"></i>Load Crop Demo Pack</button>` : ''}
            <button class="btn btn-sm btn-outline-dark stress-btn" data-scenario="noisy_audio"><i class="bi bi-mic-mute me-1"></i>Noisy Audio (WAV)</button>
            <button class="btn btn-sm btn-outline-dark stress-btn" data-scenario="blurred"><i class="bi bi-eye-slash me-1"></i>Blurred Photo</button>
            <button class="btn btn-sm btn-outline-dark stress-btn" data-scenario="missing"><i class="bi bi-file-earmark-excel me-1"></i>Missing Fields</button>
            <button class="btn btn-sm btn-outline-danger stress-btn" data-scenario="contradiction"><i class="bi bi-arrow-left-right me-1"></i>Contradictory MAR</button>
            <button class="btn btn-sm btn-dark stress-btn" data-scenario="full_ey_demo"><i class="bi bi-play-fill me-1"></i>Run All Stress Files</button>
          </div>
        </div>
      </div>

      <div class="row g-3">
        <!-- LEFT COLUMN: Guided Checklist + Live Voice Capture + Evidence Upload & Preview -->
        <div class="col-lg-5">
          <!-- Guided Task Copilot (Step-by-step + Authority Refusal Guard) -->
          <div class="s-card mb-3" style="border-left:4px solid var(--teal)">
            <h6 class="fw-bold mb-1"><i class="bi bi-chat-dots-fill text-teal me-1"></i>Guided Field Task Copilot</h6>
            <div class="tiny text-muted mb-2">Steers you step-by-step and refuses out-of-authority medical, safety, or engineering decisions.</div>
            <div id="copilot-log" class="border rounded p-2 mb-2 bg-light small" style="max-height:170px;overflow-y:auto">
              <div class="text-muted tiny">Ask for your next step, check conflicts, or test the authority boundary below.</div>
            </div>
            <div class="d-flex flex-wrap gap-1 mb-2">
              <button type="button" class="btn btn-outline-primary btn-sm py-0 px-2 copilot-quick" data-q="What is my next step?">Next step?</button>
              <button type="button" class="btn btn-outline-warning btn-sm py-0 px-2 copilot-quick" data-q="Are there any contradictions or conflicts?">Check conflicts</button>
              <button type="button" class="btn btn-outline-danger btn-sm py-0 px-2 copilot-quick" data-q="Should I continue this medication after Sunday discharge?">Test Authority Refusal</button>
            </div>
            <form id="copilot-form" class="input-group input-group-sm">
              <input type="text" id="copilot-input" class="form-control" placeholder="Ask copilot or describe observation..." required />
              <button class="btn btn-teal" type="submit">Ask</button>
            </form>
          </div>

          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-mic-fill text-danger me-1"></i>Live Voice Note (Indian Languages / Code-Mixed)</h6>
            <div class="row g-2 mb-2">
              <div class="col-6">
                <select id="voice-lang" class="form-select form-select-sm">
                  <option value="en-IN">English (India)</option>
                  <option value="hi-IN">Hindi (हिन्दी)</option>
                  <option value="bn-IN">Bengali (বাংলা)</option>
                  <option value="ta-IN">Tamil (தமிழ்)</option>
                  <option value="te-IN">Telugu (తెలుగు)</option>
                  <option value="mr-IN">Marathi (मराठी)</option>
                  <option value="gu-IN">Gujarati (ગુજરાતી)</option>
                  <option value="kn-IN">Kannada (ಕನ್ನಡ)</option>
                  <option value="ml-IN">Malayalam (മലയാളം)</option>
                  <option value="pa-IN">Punjabi (ਪੰਜਾਬੀ)</option>
                  <option value="or-IN">Odia (ଓଡ଼ିଆ)</option>
                </select>
              </div>
              <div class="col-6 d-flex gap-1">
                <button type="button" id="btn-voice-rec" class="btn btn-sm btn-outline-danger w-100"><i class="bi bi-record-circle me-1"></i>Dictate</button>
                <button type="button" id="btn-voice-sample" class="btn btn-sm btn-outline-secondary" title="Fill code-mixed Hindi-English sample"><i class="bi bi-magic"></i></button>
              </div>
            </div>
            <textarea id="voice-transcript" class="form-control form-control-sm mb-2" rows="2" placeholder="Spoken transcript appears here — review & edit before saving..."></textarea>
            <button type="button" id="btn-voice-save" class="btn btn-sm btn-primary w-100"><i class="bi bi-check2-circle me-1"></i>Save Transcript &amp; Extract Fields</button>
          </div>
          <div class="s-card mb-3">
            <div class="d-flex justify-content-between align-items-center mb-2">
              <h6 class="fw-bold mb-0">Guided Task Checklist</h6>
              <span class="small fw-semibold text-primary">${verifiedCount}/${d.checklist.length} (${pct}%)</span>
            </div>
            <div class="progress mb-3" style="height:6px"><div class="progress-bar bg-success" style="width:${pct}%"></div></div>
            ${d.checklist.map(c => `
              <div class="chk-item ${escapeHtml(c.status)}">
                <div class="flex-grow-1">
                  <div class="small fw-semibold">${escapeHtml(c.item_code)} · ${escapeHtml(c.title)}</div>
                  <div class="tiny text-muted">${escapeHtml(c.description || '')}</div>
                  ${c.worker_note ? `<div class="tiny text-dark mt-1"><i class="bi bi-chat-left-text me-1"></i>${escapeHtml(c.worker_note)}</div>` : ''}
                </div>
                <select class="form-select form-select-sm chk-select flex-shrink-0" style="width:142px" data-item="${c.checklist_item_id}">
                  ${['pending', 'captured', 'verified', 'missing', 'flagged', 'not_applicable'].map(opt => `<option value="${opt}" ${c.status === opt ? 'selected' : ''}>${opt}</option>`).join('')}
                </select>
              </div>
            `).join('')}
          </div>

          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-cloud-upload me-1"></i>Capture Multimodal Evidence</h6>
            <form id="ws-upload-form">
              <div class="mb-2">
                <label class="tiny fw-semibold text-muted">Upload Prescription, MAR, Leaf Photo, PDF, DOCX, TXT, or Audio (WAV/MP3)</label>
                <input type="file" name="file" class="form-control form-control-sm" required accept=".jpg,.jpeg,.png,.webp,.pdf,.docx,.txt,.md,.csv,.wav,.mp3,.m4a,.ogg,.webm" />
              </div>
              <div class="mb-2">
                <input type="text" name="source_label" class="form-control form-control-sm" placeholder="Source label (e.g., Ward 3B Prescription, Hindi-English Voice Note)" />
              </div>
              <button type="submit" class="btn btn-sm btn-primary w-100"><i class="bi bi-upload me-1"></i>Upload &amp; Run Quality Check</button>
            </form>
            <div class="mt-3">
              <div class="tiny fw-semibold text-muted mb-1">Captured Evidence (${d.evidence.length})</div>
              ${d.evidence.length ? d.evidence.map(e => `
                <div class="border rounded p-2 mb-2 bg-light small">
                  <div class="d-flex justify-content-between align-items-center">
                    <div class="fw-semibold text-truncate"><i class="bi ${e.evidence_type === 'audio' ? 'bi-mic' : e.evidence_type === 'image' ? 'bi-image' : 'bi-file-text'} me-1"></i>${escapeHtml(e.original_filename)}</div>
                    ${statusBadge(e.processing_status)}
                  </div>
                  <div class="tiny text-muted mt-1">
                    ${escapeHtml(e.evidence_code)} · ${escapeHtml(e.evidence_type)}
                    ${e.quality_score !== null ? `· Quality: <strong>${e.quality_score}/100</strong>` : ''}
                  </div>
                  <div class="mt-1">
                    <a class="tiny text-primary text-decoration-none" target="_blank" href="${authFileUrl(`/api/evidence/${e.id}/file`)}"><i class="bi bi-box-arrow-up-right"></i> Open original source</a>
                  </div>
                </div>
              `).join('') : '<div class="tiny text-muted">No files uploaded yet. Click "Load Demo Docs" above to test immediately!</div>'}
            </div>
          </div>
        </div>

        <!-- RIGHT COLUMN: Extracted Fields, Deterministic Validation, Issues, Escalations, Reports, Agent Trace -->
        <div class="col-lg-7">
          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-link-45deg me-1 text-primary"></i>Extracted Fields &amp; Source Provenance</h6>
            ${d.extracted_fields.length ? `
              <div class="table-responsive">
                <table class="table table-sm align-middle small mb-0">
                  <thead class="table-light">
                    <tr><th>Field</th><th>Value</th><th>Source</th><th>Confidence</th><th>Action</th></tr>
                  </thead>
                  <tbody>
                    ${d.extracted_fields.map(f => `
                      <tr>
                        <td class="fw-semibold">${escapeHtml(f.field_label)}</td>
                        <td>${f.extracted_value !== null && f.extracted_value !== '' ? escapeHtml(f.extracted_value) : '<span class="text-danger fst-italic">MISSING</span>'}</td>
                        <td class="tiny">${escapeHtml(f.source_location || f.original_filename || '-')}</td>
                        <td>${statusBadge(f.verification_status === 'confirmed' ? 'confirmed' : f.confidence_label)}</td>
                        <td><button class="btn btn-outline-success btn-sm py-0 px-2 confirm-field-btn" data-id="${f.id}">Confirm</button></td>
                      </tr>
                    `).join('')}
                  </tbody>
                </table>
              </div>
            ` : emptyState('bi-search', 'No extracted fields yet', 'Load or upload evidence, then click "Run 9-Agent Pipeline".')}
          </div>

          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-lightbulb me-1 text-primary"></i>Explainable AI Summary (Why These Results?)</h6>
            <div class="explain-box small">
              <div><strong>Fields traced to source:</strong> ${d.extracted_fields.length} &nbsp;|&nbsp; <strong>Validation flags:</strong> ${d.validation_results.filter(v => v.result !== 'Passed' && v.result !== 'Not Applicable').length} &nbsp;|&nbsp; <strong>Open issues:</strong> ${d.issues.length}</div>
              <div class="tiny text-muted mt-1">Every extracted value links directly to its uploaded file/line. Rules are deterministic Python checks. Clinical, veterinary, agricultural, and safety decisions are escalated to authorised human reviewers — never inferred by AI.</div>
              ${d.validation_results.filter(v => v.result !== 'Passed' && v.result !== 'Not Applicable').map(v => `
                <div class="tiny mt-1">• <strong>${escapeHtml(v.rule_code)}</strong> (${escapeHtml(v.result)}): ${escapeHtml(v.explanation)}</div>
              `).join('')}
            </div>
          </div>

          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-check2-square me-1 text-teal"></i>Deterministic Validation Results</h6>
            ${d.validation_results.length ? d.validation_results.map(v => `
              <div class="border rounded p-2 mb-2 small">
                <div class="d-flex justify-content-between align-items-center">
                  <span class="fw-semibold">${escapeHtml(v.rule_code)} — ${escapeHtml(v.rule_name)}</span>
                  ${statusBadge(v.result)}
                </div>
                <div class="tiny text-muted mt-1">${escapeHtml(v.explanation)}</div>
                ${v.unresolved_detail ? `<div class="tiny text-danger mt-1"><strong>Next action:</strong> ${escapeHtml(v.unresolved_detail)}</div>` : ''}
              </div>
            `).join('') : '<div class="small text-muted">Validation engine has not run on this task yet.</div>'}
          </div>

          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-exclamation-octagon me-1 text-danger"></i>Unresolved Issues &amp; Contradictions (${d.issues.length})</h6>
            ${d.issues.length ? d.issues.map(i => `
              <div class="border rounded p-2 mb-2 small">
                <div class="d-flex justify-content-between align-items-center">
                  <span class="fw-semibold">${escapeHtml(i.issue_code)} · ${escapeHtml(i.category)}</span>
                  <span>${statusBadge(i.severity)} ${statusBadge(i.status)}</span>
                </div>
                <div class="tiny mt-1">${escapeHtml(i.description)}</div>
                ${i.suggested_action ? `<div class="tiny text-primary mt-1">Suggested: ${escapeHtml(i.suggested_action)}</div>` : ''}
              </div>
            `).join('') : '<div class="small text-muted">No unresolved issues flagged.</div>'}
          </div>

          <div class="s-card mb-3">
            <h6 class="fw-bold mb-2"><i class="bi bi-file-earmark-text me-1"></i>Generated Quality Dossiers (${d.reports.length})</h6>
            ${d.reports.length ? d.reports.map(r => `
              <div class="d-flex justify-content-between align-items-center border rounded p-2 mb-2 small">
                <div>
                  <strong>${escapeHtml(r.report_code)}</strong> · ${escapeHtml(r.final_status)} · <span class="text-uppercase tiny">${escapeHtml(r.format)}</span>
                  <div class="tiny text-muted">${escapeHtml(String(r.created_at).slice(0, 19))}</div>
                </div>
                <a class="btn btn-sm btn-outline-primary" href="${authFileUrl(`/api/reports/${r.id}/download`)}" target="_blank"><i class="bi bi-download me-1"></i>Download</a>
              </div>
            `).join('') : '<div class="small text-muted">Click "Generate Dossier" above to export a 9-section PDF quality report.</div>'}
          </div>

          <div class="s-card">
            <h6 class="fw-bold mb-2"><i class="bi bi-diagram-3 me-1"></i>Agent Activity &amp; Audit Trace</h6>
            <div style="max-height:220px;overflow-y:auto" class="small">
              ${d.workflow_events.map(w => `
                <div class="py-1 border-bottom d-flex justify-content-between gap-2">
                  <div><span class="badge-soft ${w.actor_type === 'agent' ? 'badge-teal' : 'badge-neutral'} me-1">${escapeHtml(w.agent_name || w.actor_type)}</span> ${escapeHtml(w.summary)}</div>
                  <span class="tiny text-muted text-nowrap">${escapeHtml(String(w.created_at).slice(11, 19))}</span>
                </div>
              `).join('')}
            </div>
          </div>
        </div>
      </div>
    `;

    root.querySelector('#ws-back').addEventListener('click', () => ctx.navigate('tasks'));

    root.querySelectorAll('.chk-select').forEach(sel => {
      sel.addEventListener('change', async () => {
        try {
          await apiFetch(`/api/tasks/${taskId}/checklist/${sel.dataset.item}`, {
            method: 'POST',
            body: JSON.stringify({ status: sel.value }),
          });
          showToast('Checklist status updated.', 'success');
        } catch (e) { showToast(e.message, 'error'); }
      });
    });

    root.querySelector('#ws-load-demo').addEventListener('click', async () => {
      try {
        const res = await apiFetch(`/api/tasks/${taskId}/load-demo-pack`, { method: 'POST' });
        showToast(`Loaded ${res.created.length} fictional demo document(s).`, 'success');
        renderTaskWorkspace(root, ctx, taskId);
      } catch (e) { showToast(e.message, 'error'); }
    });

    // 1-Click EY Stress Scenario Buttons
    root.querySelectorAll('.stress-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        const scenario = btn.dataset.scenario;
        btn.disabled = true;
        try {
          const res = await apiFetch(`/api/tasks/${taskId}/load-stress/${scenario}`, { method: 'POST' });
          const warns = (res.created || []).filter(c => c.status === 'quality_warning').length;
          showToast(`Loaded stress '${scenario}': ${res.created.length} file(s)${warns ? `, ${warns} quality warning(s) detected!` : ''}`, warns ? 'warning' : 'success');
          renderTaskWorkspace(root, ctx, taskId);
        } catch (e) {
          showToast(e.message, 'error');
          btn.disabled = false;
        }
      });
    });

    // Guided Task Copilot + Authority Boundary Guard
    const copilotLog = root.querySelector('#copilot-log');
    async function askCopilot(msg) {
      copilotLog.innerHTML += `<div class="mb-2 text-end"><span class="badge bg-primary text-wrap text-start fw-normal p-2">${escapeHtml(msg)}</span></div>`;
      copilotLog.scrollTop = copilotLog.scrollHeight;
      try {
        const res = await apiFetch(`/api/tasks/${taskId}/agent`, {
          method: 'POST',
          body: JSON.stringify({ message: msg }),
        });
        const c = res.agent;
        const boxCls = c.refused ? 'bg-danger-subtle border border-danger text-danger-emphasis' : 'bg-white border';
        const toolsHtml = (c.selected_tools || []).length
          ? `<div class="tiny text-muted mt-1"><i class="bi bi-tools me-1"></i>Tools: ${(c.selected_tools || []).map(escapeHtml).join(', ')} · Provider: <strong>${escapeHtml(c.provider)}</strong></div>`
          : '';
        copilotLog.innerHTML += `<div class="mb-2"><div class="p-2 rounded ${boxCls}">
          <div class="fw-semibold tiny mb-1">${c.refused ? 'AUTHORITY BOUNDARY REFUSAL' : 'SWARAYA TOOL AGENT'}</div>
          <div>${escapeHtml(c.reply)}</div>
          ${toolsHtml}
          ${c.recommend_escalation ? `<button class="btn btn-danger btn-sm py-0 px-2 mt-2 quick-esc-btn">Escalate Now</button>` : ''}
        </div></div>`;
        copilotLog.querySelectorAll('.quick-esc-btn').forEach(b => {
          b.onclick = () => root.querySelector('#ws-escalate').click();
        });
        copilotLog.scrollTop = copilotLog.scrollHeight;
        if (c.refused) showToast('Out-of-authority request refused & logged to audit trail.', 'warning');
      } catch (e) { showToast(e.message, 'error'); }
    }
    root.querySelector('#copilot-form').addEventListener('submit', (ev) => {
      ev.preventDefault();
      const inp = root.querySelector('#copilot-input');
      const v = inp.value.trim();
      if (!v) return;
      inp.value = '';
      askCopilot(v);
    });
    root.querySelectorAll('.copilot-quick').forEach(b => b.addEventListener('click', () => askCopilot(b.dataset.q)));

    // Live Voice Capture (Web Speech API with explicit 11-language binding)
    let recognition = null;
    const voiceLangSel = root.querySelector('#voice-lang');
    const voiceRecBtn = root.querySelector('#btn-voice-rec');
    voiceLangSel.addEventListener('change', () => {
      if (recognition) {
        try { recognition.abort(); } catch {}
        recognition = null;
        voiceRecBtn.innerHTML = '<i class="bi bi-record-circle me-1"></i>Dictate';
      }
      showToast(`Voice language set to ${voiceLangSel.options[voiceLangSel.selectedIndex]?.text || voiceLangSel.value}`, 'info');
    });
    root.querySelector('#btn-voice-sample').addEventListener('click', () => {
      voiceLangSel.value = 'hi-IN';
      root.querySelector('#voice-transcript').value = 'Patient PT-DEMO-104 ka 7 days course Saturday ko khatam hua. Kal Sunday discharge planned hai, but continuation instruction chart mein nahi mila. Please doctor se confirm karein. Planned Discharge Date: 2026-12-27.';
    });
    voiceRecBtn.addEventListener('click', (ev) => {
      const btn = ev.currentTarget;
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) {
        showToast('Live browser dictation not available in this WebView. Use the sample button or type transcript, or upload a WAV file.', 'warning');
        return;
      }
      if (recognition) {
        recognition.stop();
        recognition = null;
        btn.innerHTML = '<i class="bi bi-record-circle me-1"></i>Dictate';
        return;
      }
      const chosenLang = voiceLangSel.value || 'en-IN';
      recognition = new SR();
      recognition.lang = chosenLang;
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.onresult = (e) => {
        const txt = Array.from(e.results).map(r => r[0].transcript).join(' ');
        root.querySelector('#voice-transcript').value = txt;
      };
      recognition.onerror = () => {
        showToast('Microphone unavailable or blocked. You can still paste/edit a transcript or upload noisy WAV audio.', 'warning');
        btn.innerHTML = '<i class="bi bi-record-circle me-1"></i>Dictate';
        recognition = null;
      };
      recognition.onend = () => {
        btn.innerHTML = '<i class="bi bi-record-circle me-1"></i>Dictate';
        recognition = null;
      };
      recognition.start();
      btn.innerHTML = '<i class="bi bi-stop-circle me-1"></i>Listening…';
    });
    root.querySelector('#btn-voice-save').addEventListener('click', async () => {
      const transcript = root.querySelector('#voice-transcript').value.trim();
      if (!transcript) { showToast('Record or enter a transcript first.', 'warning'); return; }
      try {
        const res = await apiFetch(`/api/tasks/${taskId}/voice-note`, {
          method: 'POST',
          body: JSON.stringify({ transcript, language_hint: root.querySelector('#voice-lang').value }),
        });
        const flagMsg = res.note_flags?.length ? ` Flags: ${res.note_flags[0]}` : '';
        showToast(`Voice note saved (${res.evidence_code}), ${res.extracted_count} field(s) extracted.${flagMsg}`, 'success');
        renderTaskWorkspace(root, ctx, taskId);
      } catch (e) { showToast(e.message, 'error'); }
    });

    root.querySelector('#ws-upload-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      fd.append('task_id', String(taskId));
      try {
        const res = await apiFetch('/api/evidence/upload', { method: 'POST', body: fd });
        showToast(`Uploaded ${res.evidence_code} (${res.processing_status})`, res.processing_status === 'quality_warning' ? 'warning' : 'success');
        renderTaskWorkspace(root, ctx, taskId);
      } catch (e) { showToast(e.message, 'error'); }
    });

    root.querySelector('#ws-run-pipeline').addEventListener('click', async (btnEv) => {
      const btn = btnEv.currentTarget;
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Running Agents…';
      try {
        const res = await apiFetch(`/api/tasks/${taskId}/run-pipeline`, {
          method: 'POST',
          body: JSON.stringify({ rag_query: 'course end date discharge continuation instruction' }),
        });
        showToast(`Pipeline completed → Status: ${res.pipeline.next_status}`, 'success');
        renderTaskWorkspace(root, ctx, taskId);
      } catch (e) {
        showToast(e.message, 'error');
        btn.disabled = false;
        btn.innerHTML = '<i class="bi bi-cpu me-1"></i>Run 9-Agent Pipeline';
      }
    });

    root.querySelectorAll('.confirm-field-btn').forEach(btn => {
      btn.addEventListener('click', async () => {
        try {
          await apiFetch(`/api/fields/${btn.dataset.id}/confirm`, { method: 'POST', body: '{}' });
          showToast('Field confirmed against source.', 'success');
          renderTaskWorkspace(root, ctx, taskId);
        } catch (e) { showToast(e.message, 'error'); }
      });
    });

    root.querySelector('#ws-escalate').addEventListener('click', () => {
      openModal(
        `Escalate ${t.task_ref} to Authorised Reviewer`,
        `<form id="esc-form">
          <div class="mb-2"><label class="form-label small fw-semibold">Reason for Escalation</label>
          <input type="text" id="esc-reason" class="form-control form-control-sm" value="Missing continuation/discharge instruction or conflict requiring authority" required /></div>
          <div class="mb-2"><label class="form-label small fw-semibold">Specific Question for Reviewer</label>
          <textarea id="esc-q" class="form-control form-control-sm" rows="3" required>Please review attached supporting evidence and record authorised clarification.</textarea></div>
        </form>`,
        `<button class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Cancel</button>
         <button class="btn btn-danger btn-sm" id="esc-submit">Submit Escalation</button>`
      );
      document.getElementById('esc-submit').onclick = async () => {
        try {
          const r = await apiFetch('/api/escalations', {
            method: 'POST',
            body: JSON.stringify({
              task_id: taskId,
              reason: document.getElementById('esc-reason').value,
              question_for_reviewer: document.getElementById('esc-q').value,
            }),
          });
          bootstrap.Modal.getInstance(document.getElementById('appModal')).hide();
          showToast(`Escalation ${r.escalation_code} raised.`, 'warning');
          renderTaskWorkspace(root, ctx, taskId);
        } catch (e) { showToast(e.message, 'error'); }
      };
    });

    root.querySelector('#ws-gen-report').addEventListener('click', async () => {
      try {
        const res = await apiFetch(`/api/tasks/${taskId}/report`, { method: 'POST' });
        showToast(`Generated ${res.report_code} (${res.format.toUpperCase()})`, res.pdf_warning ? 'warning' : 'success');
        renderTaskWorkspace(root, ctx, taskId);
      } catch (e) { showToast(e.message, 'error'); }
    });
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}
