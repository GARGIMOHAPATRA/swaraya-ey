import { apiFetch, getToken, setSession, clearSession, getCachedUser } from './api.js';
import { showToast, openModal, escapeHtml } from './components.js';
import { startHero3DCanvas, openVoiceAssistant, openVisionAssistant } from './assistant.js';
import { renderDashboard } from './views/dashboard.js';
import { renderTaskList, renderTaskWorkspace } from './views/workspace.js';
import {
  renderEscalations, renderRag, renderPredictions, renderDomainModule,
  renderEvidenceRepo, renderReports, renderNotifications, renderUsers, renderAuditLogs,
} from './views/modules.js';

let currentUser = null;
let currentView = 'dashboard';
let isRestoringHistory = false;

function pushRoute(hash) {
  if (isRestoringHistory) return;
  if (window.location.hash !== hash) {
    window.history.pushState({ hash }, '', hash);
  }
}

const NAV_ITEMS = [
  { section: 'Core Platform' },
  { id: 'dashboard', label: 'Overview Dashboard', icon: 'bi-speedometer2', roles: '*' },
  { id: 'tasks', label: 'Universal Task Engine', icon: 'bi-clipboard2-check', roles: '*' },
  { id: 'nursing', label: 'Nursing Assistant (EY)', icon: 'bi-heart-pulse', roles: ['admin', 'worker', 'reviewer'] },
  { id: 'escalations', label: 'Reviewer & Escalations', icon: 'bi-person-check', roles: ['admin', 'worker', 'reviewer'] },
  { section: 'Intelligence' },
  { id: 'predictive', label: 'Predictive Intelligence', icon: 'bi-graph-up-arrow', roles: '*' },
  { id: 'rag', label: 'Knowledge Base (RAG)', icon: 'bi-book', roles: '*' },
  { section: 'Domains' },
  { id: 'healthcare', label: 'Healthcare Intelligence', icon: 'bi-hospital', roles: ['admin', 'healthcare', 'worker', 'reviewer'] },
  { id: 'agriculture', label: 'Agriculture Intelligence', icon: 'bi-flower1', roles: ['admin', 'agriculture', 'worker'] },
  { id: 'veterinary', label: 'Veterinary Intelligence', icon: 'bi-shield-plus', roles: ['admin', 'veterinary', 'worker'] },
  { section: 'Governance' },
  { id: 'evidence', label: 'Evidence Repository', icon: 'bi-archive', roles: '*' },
  { id: 'reports', label: 'Reports & Dossiers', icon: 'bi-file-earmark-pdf', roles: '*' },
  { id: 'notifications', label: 'Notifications', icon: 'bi-bell', roles: '*' },
  { id: 'users', label: 'User Management', icon: 'bi-people', roles: ['admin'] },
  { id: 'audit', label: 'Audit Logs', icon: 'bi-journal-text', roles: ['admin', 'reviewer'] },
];

function userCanSee(item) {
  if (!item.roles || item.roles === '*') return true;
  const roles = currentUser?.roles || [];
  return roles.some(r => item.roles.includes(r));
}

function buildSidebar() {
  const nav = document.getElementById('sidebar-nav');
  nav.innerHTML = NAV_ITEMS.map(item => {
    if (item.section) return `<div class="nav-section">${escapeHtml(item.section)}</div>`;
    if (!userCanSee(item)) return '';
    return `<button class="side-link ${currentView === item.id ? 'active' : ''}" data-view="${item.id}">
      <i class="bi ${item.icon}"></i><span>${escapeHtml(item.label)}</span>
    </button>`;
  }).join('');
  nav.querySelectorAll('.side-link').forEach(btn => {
    btn.addEventListener('click', () => {
      document.getElementById('sidebar').classList.remove('open');
      navigate(btn.dataset.view);
    });
  });
}

async function openNewTaskModal() {
  try {
    const tpls = await apiFetch('/api/templates');
    openModal(
      'Create Guided Field Task',
      `<form id="new-task-form">
        <div class="mb-2">
          <label class="form-label small fw-semibold">Task Template</label>
          <select id="nt-tpl" class="form-select form-select-sm">
            ${tpls.templates.map(t => `<option value="${t.id}">${escapeHtml(t.code)} — ${escapeHtml(t.name)} (${escapeHtml(t.domain_name)})</option>`).join('')}
          </select>
        </div>
        <div class="mb-2">
          <label class="form-label small fw-semibold">Task Title</label>
          <input type="text" id="nt-title" class="form-control form-control-sm" placeholder="e.g., Ward 3B Discharge Medication Check" required />
        </div>
        <div class="mb-2">
          <label class="form-label small fw-semibold">Subject / Patient / Crop / Asset Reference (Fictional for Demo)</label>
          <input type="text" id="nt-ref" class="form-control form-control-sm" placeholder="e.g., PT-DEMO-305" />
        </div>
        <div class="mb-2">
          <label class="form-label small fw-semibold">Notes / Stress Scenario Tag (Optional)</label>
          <input type="text" id="nt-notes" class="form-control form-control-sm" placeholder="e.g., Hindi-English noisy audio test" />
        </div>
      </form>`,
      `<button class="btn btn-secondary btn-sm" data-bs-dismiss="modal">Cancel</button>
       <button class="btn btn-primary btn-sm" id="nt-save">Create &amp; Open Workspace</button>`
    );
    document.getElementById('nt-save').onclick = async () => {
      try {
        const res = await apiFetch('/api/tasks', {
          method: 'POST',
          body: JSON.stringify({
            template_id: Number(document.getElementById('nt-tpl').value),
            title: document.getElementById('nt-title').value,
            subject_ref: document.getElementById('nt-ref').value,
            notes: document.getElementById('nt-notes').value,
          }),
        });
        bootstrap.Modal.getInstance(document.getElementById('appModal')).hide();
        showToast(`Created ${res.task_ref}`, 'success');
        openTask(res.task_id);
      } catch (e) { showToast(e.message, 'error'); }
    };
  } catch (e) { showToast(e.message, 'error'); }
}

const ctx = {
  get user() { return currentUser; },
  navigate,
  openTask,
  openNewTaskModal,
};

async function openTask(taskId, skipHistory = false) {
  currentView = 'tasks';
  if (!skipHistory) pushRoute(`#task/${taskId}`);
  buildSidebar();
  document.getElementById('page-title').textContent = 'Guided Task Workspace';
  document.getElementById('page-subtitle').textContent = 'Split-screen evidence verification, deterministic rules & dossier export';
  await renderTaskWorkspace(document.getElementById('view-root'), ctx, taskId);
}

async function navigate(view, skipHistory = false) {
  currentView = view;
  if (!skipHistory) pushRoute(`#${view}`);
  buildSidebar();
  const root = document.getElementById('view-root');
  const title = document.getElementById('page-title');
  const sub = document.getElementById('page-subtitle');

  const meta = {
    dashboard: ['Overview Dashboard', 'Real-time database metrics, domain distribution & audit timeline'],
    tasks: ['Universal Task Intelligence', 'Reusable checklist-driven engine for any organizer-issued task pack'],
    nursing: ['Nursing Assistant (EY Primary)', 'Medication administration & documentation verification workflow'],
    escalations: ['Authorised Review & Escalations', 'Human-in-the-loop authority boundary'],
    predictive: ['Predictive Intelligence', 'Clearly separated facts, scheduled reminders & ML delay risk'],
    rag: ['Knowledge Base (RAG)', 'Domain-isolated source-grounded document retrieval'],
    healthcare: ['Healthcare Intelligence', 'Multi-speciality record organisation (never autonomous diagnosis)'],
    agriculture: ['Agriculture Intelligence', 'Crop profiles, leaf observations & expert escalation'],
    veterinary: ['Veterinary Intelligence', 'Animal profiles, vaccination reminders & vet documentation'],
    evidence: ['Evidence Repository', 'Access-controlled original files & quality scores'],
    reports: ['Reports & Quality Dossiers', 'Exportable 9-section PDF/JSON EY dossiers'],
    notifications: ['Notifications', 'Task assignments, conflicts & reviewer updates'],
    users: ['User Management', 'Role-based access control directory'],
    audit: ['Audit Logs', 'Complete chronological activity trail'],
  };
  const [t, s] = meta[view] || ['SAARTHI AI', ''];
  title.textContent = t;
  sub.textContent = s;

  if (view === 'dashboard') return renderDashboard(root, ctx);
  if (view === 'tasks') return renderTaskList(root, ctx);
  if (view === 'nursing') return renderTaskList(root, ctx, 'nursing');
  if (view === 'escalations') return renderEscalations(root, ctx);
  if (view === 'predictive') return renderPredictions(root);
  if (view === 'rag') return renderRag(root, ctx);
  if (view === 'healthcare') return renderDomainModule(root, 'healthcare', 'Healthcare Intelligence', 'Supports documentation across general, lab, pharmacy, cardio, derma, ortho & nutrition. Does not diagnose.', ctx);
  if (view === 'agriculture') return renderDomainModule(root, 'agriculture', 'Agriculture Intelligence', 'Tracks crop observations and escalates suspected disease or chemical treatment requests to agricultural experts.', ctx);
  if (view === 'veterinary') return renderDomainModule(root, 'veterinary', 'Veterinary Intelligence', 'Tracks animal profiles and calendar-based vaccination/deworming reminders. Clinical diagnosis requires a licensed vet.', ctx);
  if (view === 'evidence') return renderEvidenceRepo(root);
  if (view === 'reports') return renderReports(root);
  if (view === 'notifications') return renderNotifications(root);
  if (view === 'users') return renderUsers(root);
  if (view === 'audit') return renderAuditLogs(root);
}

async function checkSystemHealth() {
  const pill = document.getElementById('ai-health-pill');
  try {
    const h = await fetch('/api/health').then(r => r.json());
    if (h.ok && h.python_ai?.status === 'ok') {
      pill.innerHTML = '<i class="bi bi-circle-fill text-success me-1" style="font-size:.5rem"></i>DB &amp; Python AI Online';
    } else if (h.ok) {
      pill.innerHTML = '<i class="bi bi-circle-fill text-warning me-1" style="font-size:.5rem"></i>DB Online · AI Offline';
    } else {
      pill.innerHTML = '<i class="bi bi-circle-fill text-danger me-1" style="font-size:.5rem"></i>Backend Error';
    }
  } catch {
    pill.innerHTML = '<i class="bi bi-circle-fill text-danger me-1" style="font-size:.5rem"></i>API Unreachable';
  }
}

function showLanding(skipHistory = false) {
  currentUser = null;
  if (!skipHistory) pushRoute('#home');
  document.getElementById('app-shell').classList.add('d-none');
  document.getElementById('auth-screen').classList.add('d-none');
  document.getElementById('landing-screen').classList.remove('d-none');
  window.scrollTo({ top: 0, behavior: 'instant' });
}

function openUserGuideModal() {
  openModal(
    'Quick User Manual — How to Use SAARTHI AI',
    `
      <div class="small">
        <div class="mb-3 p-2 rounded bg-light border">
          <strong>1. Start Here (Front Page)</strong>
          <div class="text-muted mt-1">Click <strong>Try Free Demo</strong> to jump straight into the dashboard without a password, or click <strong>Sign In</strong> to choose a role. Use the top links (<em>Why Us, Features, Domains, FAQ</em>) to scroll down the home page.</div>
        </div>
        <div class="mb-3 p-2 rounded bg-light border">
          <strong>2. Use the Top Mic &amp; Camera Anywhere</strong>
          <div class="text-muted mt-1">• <strong>Red Mic button:</strong> Speak in any of 11 Indian languages (English, Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi, Odia).<br/>• <strong>Teal Camera button:</strong> Open your camera, snap a photo from mobile, or upload a document to read text automatically.</div>
        </div>
        <div class="mb-3 p-2 rounded bg-light border">
          <strong>3. Navigate the Dashboard</strong>
          <div class="text-muted mt-1">• Click the <strong>SAARTHI AI logo</strong> (top-left) to return to the Home Page.<br/>• Click the <strong>Sidebar icon</strong> (left of the title) to hide or show the left menu for more screen space.<br/>• Click your <strong>initials circle</strong> (top-right) to see your name, role, or Sign Out.</div>
        </div>
        <div class="p-2 rounded bg-light border">
          <strong>4. Complete One Task</strong>
          <div class="text-muted mt-1">Pick <strong>Healthcare / Nursing</strong>, <strong>Veterinary Care</strong>, or <strong>Plant &amp; Agriculture</strong> → upload evidence (or click Load Demo Docs) → click <strong>Run 9-Agent Pipeline</strong> → confirm extracted values → escalate if needed → click <strong>Generate Dossier</strong> to download your PDF report.</div>
        </div>
      </div>
    `
  );
}

function getInitials(name) {
  const parts = String(name || 'U').replace(/\(.*?\)/g, '').trim().split(/\s+/);
  return ((parts[0]?.[0] || '') + (parts[1]?.[0] || parts[0]?.[1] || '')).toUpperCase() || 'U';
}

function startLandingEffects() {
  // Smooth scroll for front-page nav links (never jumps to login!)
  document.querySelectorAll('.scroll-link').forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const targetId = link.dataset.scroll || link.getAttribute('href');
      const el = document.querySelector(targetId);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  // Word Flipper / Rotator in Hero Headline
  const rot = document.getElementById('hero-word-rotator');
  if (rot) {
    const words = ['Verify', 'Guide', 'Protect', 'Simplify'];
    let idx = 0;
    setInterval(() => {
      rot.classList.add('swap-out');
      setTimeout(() => {
        idx = (idx + 1) % words.length;
        rot.textContent = words[idx];
        rot.classList.remove('swap-out');
        rot.classList.add('swap-in');
        requestAnimationFrame(() => requestAnimationFrame(() => rot.classList.remove('swap-in')));
      }, 320);
    }, 2500);
  }

  // Interactive Cursor Spotlight on Hero
  const hero = document.getElementById('top');
  const spot = document.getElementById('hero-spotlight');
  if (hero && spot) {
    hero.addEventListener('mousemove', (e) => {
      const r = hero.getBoundingClientRect();
      spot.style.setProperty('--mx', `${e.clientX - r.left}px`);
      spot.style.setProperty('--my', `${e.clientY - r.top}px`);
    });
  }

  // Scroll-Triggered Smooth Section Reveal
  const io = new IntersectionObserver((entries) => {
    entries.forEach(en => {
      if (en.isIntersecting) en.target.classList.add('in-view');
    });
  }, { threshold: 0.12 });
  document.querySelectorAll('.reveal-on-scroll').forEach(el => io.observe(el));
}

function showApp(user, initialHash = '#dashboard') {
  currentUser = user;
  document.getElementById('landing-screen').classList.add('d-none');
  document.getElementById('auth-screen').classList.add('d-none');
  document.getElementById('app-shell').classList.remove('d-none');
  document.getElementById('user-display-name').textContent = user.full_name;
  document.getElementById('user-display-role').textContent = (user.role_labels || user.roles || []).join(', ');
  const av = document.getElementById('user-avatar-btn');
  if (av) av.textContent = getInitials(user.full_name);
  buildSidebar();
  if (initialHash && initialHash.startsWith('#task/')) {
    const tid = Number(initialHash.split('/')[1]);
    if (tid > 0) return openTask(tid, false);
  }
  const viewName = initialHash && initialHash.startsWith('#') ? initialHash.slice(1) : 'dashboard';
  const validViews = new Set(NAV_ITEMS.filter(i => i.id).map(i => i.id));
  navigate(validViews.has(viewName) ? viewName : 'dashboard', false);
}

function showAuth(skipHistory = false) {
  currentUser = null;
  if (!skipHistory) pushRoute('#login');
  document.getElementById('landing-screen').classList.add('d-none');
  document.getElementById('app-shell').classList.add('d-none');
  document.getElementById('auth-screen').classList.remove('d-none');
}

function applyRouteFromHash() {
  const hash = window.location.hash || '#home';
  isRestoringHistory = true;
  try {
    if (hash === '#home' || hash === '') {
      showLanding(true);
    } else if (hash === '#login') {
      showAuth(true);
    } else if (currentUser) {
      document.getElementById('landing-screen').classList.add('d-none');
      document.getElementById('auth-screen').classList.add('d-none');
      document.getElementById('app-shell').classList.remove('d-none');
      if (hash.startsWith('#task/')) {
        const tid = Number(hash.split('/')[1]);
        if (tid > 0) openTask(tid, true);
      } else {
        const v = hash.slice(1);
        const valid = new Set(NAV_ITEMS.filter(i => i.id).map(i => i.id));
        navigate(valid.has(v) ? v : 'dashboard', true);
      }
    } else {
      showAuth(true);
    }
  } finally {
    isRestoringHistory = false;
  }
}

function bindEvents() {
  startLandingEffects();
  startHero3DCanvas();
  document.querySelectorAll('.btn-open-guide').forEach(btn => {
    btn.addEventListener('click', openUserGuideModal);
  });
  document.getElementById('sidebar-logo-home')?.addEventListener('click', () => showLanding(false));
  document.getElementById('menu-go-home')?.addEventListener('click', () => showLanding(false));
  document.getElementById('menu-signout')?.addEventListener('click', () => document.getElementById('btn-logout')?.click());
  document.getElementById('btn-collapse-sidebar')?.addEventListener('click', () => {
    document.getElementById('sidebar').classList.add('collapsed');
    document.getElementById('main-content').classList.add('expanded');
  });
  const assistantHooks = {
    navigateAuthed: (view) => { if (currentUser) navigate(view); else showToast('Click Demo or Sign In first to open this module.', 'info'); },
    enterDemo: () => document.querySelector('.btn-try-demo')?.click(),
  };
  document.querySelectorAll('.btn-open-mic').forEach(btn => {
    btn.addEventListener('click', () => openVoiceAssistant(assistantHooks));
  });
  document.querySelectorAll('.btn-open-cam').forEach(btn => {
    btn.addEventListener('click', () => openVisionAssistant());
  });
  document.querySelectorAll('.btn-goto-login').forEach(btn => {
    btn.addEventListener('click', showAuth);
  });
  document.querySelectorAll('.btn-try-demo').forEach(btn => {
    btn.addEventListener('click', async () => {
      const orig = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Launching Demo…';
      try {
        const res = await apiFetch('/api/auth/demo', { method: 'POST' });
        setSession(res.token, res.user);
        showApp(res.user);
        showToast('Entered Free Demo Workspace (no login needed)!', 'success');
      } catch (e) {
        showToast(e.message, 'error');
      } finally {
        btn.disabled = false;
        btn.innerHTML = orig;
      }
    });
  });
  document.getElementById('btn-back-home')?.addEventListener('click', showLanding);
  document.getElementById('contact-form')?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const st = document.getElementById('contact-status');
    st.classList.add('d-none');
    try {
      const r = await apiFetch('/api/contact', {
        method: 'POST',
        body: JSON.stringify({
          name: document.getElementById('contact-name').value,
          email: document.getElementById('contact-email').value,
          message: document.getElementById('contact-msg').value,
        }),
      });
      st.className = 'alert alert-success small py-2';
      st.textContent = r.message;
      ev.target.reset();
    } catch (e) {
      st.className = 'alert alert-danger small py-2';
      st.textContent = e.message;
    }
  });

  document.querySelectorAll('[data-auth-tab]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-auth-tab]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      const isLogin = btn.dataset.authTab === 'login';
      document.getElementById('login-form').classList.toggle('d-none', !isLogin);
      document.getElementById('register-form').classList.toggle('d-none', isLogin);
    });
  });

  document.querySelectorAll('.demo-fill').forEach(btn => {
    btn.addEventListener('click', () => {
      document.getElementById('login-email').value = btn.dataset.email;
      document.getElementById('login-password').value = 'Saarthi@2026';
    });
  });

  document.getElementById('login-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const errBox = document.getElementById('auth-error');
    errBox.classList.add('d-none');
    try {
      const res = await apiFetch('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          email: document.getElementById('login-email').value,
          password: document.getElementById('login-password').value,
        }),
      });
      setSession(res.token, res.user);
      showApp(res.user);
    } catch (e) {
      errBox.textContent = e.message;
      errBox.classList.remove('d-none');
    }
  });

  document.getElementById('register-form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const errBox = document.getElementById('auth-error');
    const okBox = document.getElementById('auth-success');
    errBox.classList.add('d-none'); okBox.classList.add('d-none');
    try {
      await apiFetch('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({
          full_name: document.getElementById('reg-name').value,
          email: document.getElementById('reg-email').value,
          role: document.getElementById('reg-role').value,
          password: document.getElementById('reg-password').value,
        }),
      });
      okBox.textContent = 'Account created! Switch to Sign In to log in.';
      okBox.classList.remove('d-none');
    } catch (e) {
      errBox.textContent = e.message;
      errBox.classList.remove('d-none');
    }
  });

  document.getElementById('btn-logout').addEventListener('click', async () => {
    try { await apiFetch('/api/auth/logout', { method: 'POST' }); } catch {}
    clearSession();
    showLanding();
  });

  document.getElementById('btn-new-task-top').addEventListener('click', openNewTaskModal);
  document.getElementById('btn-toggle-sidebar').addEventListener('click', () => {
    const sb = document.getElementById('sidebar');
    const mc = document.getElementById('main-content');
    if (window.innerWidth < 992) {
      sb.classList.toggle('open');
    } else {
      sb.classList.toggle('collapsed');
      mc.classList.toggle('expanded');
    }
  });
  window.addEventListener('saarthi:unauthorized', () => showAuth(false));
  window.addEventListener('popstate', applyRouteFromHash);
}

// Boot
bindEvents();
(async () => {
  const startHash = window.location.hash || '#home';
  if (getToken()) {
    try {
      const me = await apiFetch('/api/auth/me');
      showApp(me.user, startHash === '#home' || startHash === '#login' ? '#dashboard' : startHash);
    } catch {
      const cached = getCachedUser();
      if (!cached) clearSession();
      startHash === '#login' ? showAuth(true) : showLanding(true);
    }
  } else {
    startHash === '#login' ? showAuth(true) : showLanding(true);
  }
})();
