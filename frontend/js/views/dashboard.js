import { apiFetch } from '../api.js';
import { escapeHtml, statusBadge, emptyState } from '../components.js';

let domainChart = null;

export async function renderDashboard(root, ctx) {
  root.innerHTML = `<div class="text-center py-5 text-muted"><div class="spinner-border spinner-border-sm me-2"></div>Loading live database metrics…</div>`;
  try {
    const data = await apiFetch('/api/dashboard');
    const s = data.stats;

    root.innerHTML = `
      <div class="authority-banner mb-3">
        <i class="bi bi-shield-exclamation me-1"></i>
        <strong>Responsible AI Boundary:</strong> SAARTHI AI gathers multimodal evidence, runs deterministic rules, and prepares review-ready dossiers. It does <strong>not</strong> make independent medical, engineering, legal, financial, or safety decisions. Demo records are clearly marked <em>Fictional Demo</em>.
      </div>

      <div class="row g-3 mb-3">
        <div class="col-6 col-md-3">
          <div class="kpi-card">
            <div class="kpi-val">${s.total_tasks}</div>
            <div class="kpi-label">Total Tasks (DB)</div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="kpi-card warn">
            <div class="kpi-val">${s.escalated_tasks}</div>
            <div class="kpi-label">Escalated for Review</div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="kpi-card danger">
            <div class="kpi-val">${s.open_issues}</div>
            <div class="kpi-label">Open Unresolved Issues</div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="kpi-card teal">
            <div class="kpi-val">${s.evidence_count}</div>
            <div class="kpi-label">Evidence Files Stored</div>
          </div>
        </div>
      </div>

      <div class="row g-3 mb-3">
        <div class="col-md-4">
          <div class="domain-card">
            <img src="/assets/domain-healthcare.jpg" alt="Healthcare and Nursing" class="domain-card-img" />
            <div class="domain-card-body">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <span class="fw-bold text-navy">Healthcare / Nursing</span>
                <span class="badge-soft badge-info">EY Primary</span>
              </div>
              <div class="tiny text-muted mb-3 flex-grow-1">Medication documentation checks, voice handover, blurred Rx detection &amp; doctor escalation.</div>
              <div class="d-flex gap-2">
                <button class="btn btn-sm btn-primary flex-grow-1 open-task-btn" data-id="1">Open Demo Task</button>
                <button class="btn btn-sm btn-outline-secondary quick-nav-btn" data-nav="nursing">Queue</button>
              </div>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="domain-card">
            <img src="/assets/domain-veterinary.svg" alt="Veterinary Care" class="domain-card-img" />
            <div class="domain-card-body">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <span class="fw-bold text-navy">Veterinary Care</span>
                <span class="badge-soft badge-teal">Active</span>
              </div>
              <div class="tiny text-muted mb-3 flex-grow-1">Animal ID verification, vaccination booster reminders, caretaker notes &amp; vet escalation.</div>
              <div class="d-flex gap-2">
                <button class="btn btn-sm btn-primary flex-grow-1 open-task-btn" data-id="3">Open Vet Task</button>
                <button class="btn btn-sm btn-outline-secondary quick-nav-btn" data-nav="veterinary">Module</button>
              </div>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="domain-card">
            <img src="/assets/domain-agriculture.svg" alt="Plant and Agriculture" class="domain-card-img" />
            <div class="domain-card-body">
              <div class="d-flex justify-content-between align-items-center mb-1">
                <span class="fw-bold text-navy">Plant &amp; Agriculture</span>
                <span class="badge-soft badge-pass">Active</span>
              </div>
              <div class="tiny text-muted mb-3 flex-grow-1">Crop plot verification, daylight leaf image checks, weather notes &amp; expert escalation.</div>
              <div class="d-flex gap-2">
                <button class="btn btn-sm btn-primary flex-grow-1 open-task-btn" data-id="4">Open Crop Task</button>
                <button class="btn btn-sm btn-outline-secondary quick-nav-btn" data-nav="agriculture">Module</button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="row g-3 mb-3">
        <div class="col-lg-8">
          <div class="s-card h-100">
            <div class="d-flex justify-content-between align-items-center mb-3">
              <div>
                <h6 class="fw-bold mb-0">Active &amp; Recent Field Tasks</h6>
                <div class="tiny text-muted">Click any task to open the Guided Verification Workspace</div>
              </div>
              <button class="btn btn-sm btn-outline-primary" id="dash-open-tasks">View All</button>
            </div>
            ${data.recent_tasks.length ? `
              <div class="table-responsive">
                <table class="table table-hover align-middle small mb-0">
                  <thead class="table-light">
                    <tr><th>Task Ref</th><th>Title</th><th>Domain</th><th>Status</th><th></th></tr>
                  </thead>
                  <tbody>
                    ${data.recent_tasks.map(t => `
                      <tr>
                        <td class="fw-semibold text-nowrap">${escapeHtml(t.task_ref)} ${t.is_demo_data ? '<span class="badge bg-light text-muted border ms-1" style="font-size:9px">DEMO</span>' : ''}</td>
                        <td>
                          <div>${escapeHtml(t.title)}</div>
                          ${t.stress_tag ? `<div class="tiny text-muted"><i class="bi bi-lightning-charge text-warning"></i> ${escapeHtml(t.stress_tag)}</div>` : ''}
                        </td>
                        <td>${escapeHtml(t.domain_name)}</td>
                        <td>${statusBadge(t.status)}</td>
                        <td class="text-end"><button class="btn btn-sm btn-primary open-task-btn" data-id="${t.id}">Open</button></td>
                      </tr>
                    `).join('')}
                  </tbody>
                </table>
              </div>
            ` : emptyState('bi-clipboard', 'No tasks yet', 'Click New Task to start a guided workflow.')}
          </div>
        </div>
        <div class="col-lg-4">
          <div class="s-card h-100">
            <h6 class="fw-bold mb-3">Tasks by Domain</h6>
            <div style="height:210px"><canvas id="domainChartCanvas"></canvas></div>
            <div class="mt-3 pt-2 border-top d-flex justify-content-between tiny text-muted">
              <span>Reports generated: <strong>${s.reports_count}</strong></span>
              <span>Open escalations: <strong>${s.open_escalations}</strong></span>
            </div>
          </div>
        </div>
      </div>

      <div class="s-card">
        <h6 class="fw-bold mb-3"><i class="bi bi-activity me-1 text-primary"></i>Live Agent &amp; Workflow Audit Timeline</h6>
        ${data.recent_activity.length ? `
          <div class="list-group list-group-flush small">
            ${data.recent_activity.map(a => `
              <div class="list-group-item px-0 d-flex justify-content-between align-items-start">
                <div>
                  <span class="badge-soft ${a.actor_type === 'agent' ? 'badge-teal' : 'badge-info'} me-2">${escapeHtml(a.agent_name || a.actor_type)}</span>
                  <strong class="me-1">${escapeHtml(a.task_ref)}</strong>
                  <span>${escapeHtml(a.summary)}</span>
                </div>
                <span class="tiny text-muted text-nowrap ms-2">${escapeHtml(String(a.created_at).slice(0, 16))}</span>
              </div>
            `).join('')}
          </div>
        ` : emptyState('bi-clock-history', 'No workflow events yet', 'Activity appears here as tasks run.')}
      </div>
    `;

    root.querySelector('#dash-open-tasks')?.addEventListener('click', () => ctx.navigate('tasks'));
    root.querySelectorAll('.quick-nav-btn').forEach(btn => {
      btn.addEventListener('click', () => ctx.navigate(btn.dataset.nav));
    });
    root.querySelectorAll('.open-task-btn').forEach(btn => {
      btn.addEventListener('click', () => ctx.openTask(Number(btn.dataset.id)));
    });

    const canvas = document.getElementById('domainChartCanvas');
    if (canvas && window.Chart) {
      if (domainChart) domainChart.destroy();
      domainChart = new Chart(canvas, {
        type: 'doughnut',
        data: {
          labels: data.by_domain.map(d => d.name),
          datasets: [{
            data: data.by_domain.map(d => Number(d.count)),
            backgroundColor: ['#14243A', '#315EAB', '#16A6A0', '#D97706', '#64748B'],
            borderWidth: 1,
          }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom', labels: { boxWidth: 10, font: { size: 11 } } } } },
      });
    }
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">${escapeHtml(err.message)}</div>`;
  }
}
