// SAARTHI AI — Continuous 3D Canvas + Global Voice Assistant (EN/HI) + Live Camera OCR
import { escapeHtml, openModal, showToast } from './components.js';

let activeStream = null;
let recognition = null;
let isListening = false;

/* ------------------------------------------------------------------
   1. REAL CONTINUOUS 3D ROTATING ORBITAL CANVAS (100% Offline, 60fps)
   ------------------------------------------------------------------ */
export function startHero3DCanvas() {
  const canvas = document.getElementById('hero-3d-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let w = 0, h = 0, dpr = 1;

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvas.parentElement.getBoundingClientRect();
    w = Math.max(300, rect.width);
    h = Math.max(300, rect.height);
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  resize();
  window.addEventListener('resize', resize);

  // Build 3D sphere points (Fibonacci lattice)
  const N = 42;
  const pts = [];
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < N; i++) {
    const y = 1 - (i / (N - 1)) * 2;
    const r = Math.sqrt(1 - y * y);
    const theta = golden * i;
    pts.push({ x: Math.cos(theta) * r, y, z: Math.sin(theta) * r, color: i % 5 === 0 ? '#FFE600' : (i % 2 === 0 ? '#16A6A0' : '#60A5FA') });
  }

  let angleY = 0;
  let angleX = 0.25;
  function frame() {
    ctx.clearRect(0, 0, w, h);
    angleY += 0.006;
    angleX = Math.sin(angleY * 0.45) * 0.28 + 0.18;

    const cx = w * 0.5;
    const cy = h * 0.5;
    const radius = Math.min(w, h) * 0.36;
    const cosY = Math.cos(angleY), sinY = Math.sin(angleY);
    const cosX = Math.cos(angleX), sinX = Math.sin(angleX);

    // Draw 3D tilted orbital rings
    for (let ring = 0; ring < 3; ring++) {
      ctx.beginPath();
      const tilt = (ring - 1) * 0.65;
      for (let a = 0; a <= 64; a++) {
        const ang = (a / 64) * Math.PI * 2;
        const rx = Math.cos(ang) * radius * (1.06 + ring * 0.12);
        const rz = Math.sin(ang) * radius * (1.06 + ring * 0.12);
        const ry = Math.sin(ang + angleY * (ring + 1) * 0.4) * radius * 0.22 * Math.sin(tilt + 0.8);
        const x1 = rx * cosY - rz * sinY;
        const z1 = rx * sinY + rz * cosY;
        const y2 = ry * cosX - z1 * sinX;
        const z2 = ry * sinX + z1 * cosX;
        const persp = 520 / (520 + z2);
        const px = cx + x1 * persp;
        const py = cy + y2 * persp;
        if (a === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.strokeStyle = ring === 1 ? 'rgba(255, 230, 0, 0.32)' : 'rgba(22, 166, 160, 0.25)';
      ctx.lineWidth = ring === 1 ? 1.6 : 1.1;
      ctx.stroke();
    }

    // Project sphere nodes
    const proj = pts.map(p => {
      const x1 = p.x * cosY - p.z * sinY;
      const z1 = p.x * sinY + p.z * cosY;
      const y2 = p.y * cosX - z1 * sinX;
      const z2 = p.y * sinX + z1 * cosX;
      const persp = 420 / (420 + z2 * radius);
      return {
        x: cx + x1 * radius * persp,
        y: cy + y2 * radius * persp,
        z: z2,
        s: persp,
        color: p.color,
      };
    });

    // Connect nearby 3D nodes
    for (let i = 0; i < proj.length; i++) {
      for (let j = i + 1; j < proj.length; j++) {
        const dx = proj[i].x - proj[j].x;
        const dy = proj[i].y - proj[j].y;
        const dist = Math.hypot(dx, dy);
        if (dist < radius * 0.62) {
          const alpha = (1 - dist / (radius * 0.62)) * 0.28;
          ctx.beginPath();
          ctx.moveTo(proj[i].x, proj[i].y);
          ctx.lineTo(proj[j].x, proj[j].y);
          ctx.strokeStyle = `rgba(96, 165, 250, ${alpha.toFixed(3)})`;
          ctx.lineWidth = 0.9;
          ctx.stroke();
        }
      }
    }

    // Depth-sorted glowing spheres
    proj.sort((a, b) => b.z - a.z);
    for (const p of proj) {
      const rad = Math.max(1.8, 3.8 * p.s);
      ctx.beginPath();
      ctx.arc(p.x, p.y, rad, 0, Math.PI * 2);
      ctx.fillStyle = p.color;
      ctx.globalAlpha = Math.max(0.3, Math.min(1, 0.72 - p.z * 0.35));
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

/* ------------------------------------------------------------------
   2. GLOBAL VOICE ASSISTANT (English en-IN + Hindi hi-IN + Whisper)
   ------------------------------------------------------------------ */
function interpretVoiceCommand(text, hooks) {
  const lower = text.toLowerCase();

  // Authority boundary check (English + Hindi phrases)
  if (/(should i continue|stop medication|diagnose|prescribe|discharge|band kar|chalu rakh|dawai badal|certify|safe to)/i.test(lower)) {
    return {
      refused: true,
      reply: 'Outside Authority: I cannot prescribe, diagnose, continue/stop medicine, or certify safety. Please escalate to a Doctor or authorised reviewer.',
    };
  }
  if (/(try demo|free demo|open demo|demo kholo|demo dikhao)/i.test(lower)) {
    hooks.enterDemo?.();
    return { reply: 'Launching Free Demo Workspace…' };
  }
  if (/(nursing|nurse|ward|patient|medication)/i.test(lower)) {
    hooks.navigateAuthed?.('nursing');
    return { reply: 'Opening Healthcare / Nursing workflow.' };
  }
  if (/(veterinary|vet|animal|cow|cattle|goat|pashu|jaanwar|gay)/i.test(lower)) {
    hooks.navigateAuthed?.('veterinary');
    return { reply: 'Opening Veterinary Care module.' };
  }
  if (/(agriculture|agri|plant|crop|leaf|paddy|tomato|fasal|kheti|paudha)/i.test(lower)) {
    hooks.navigateAuthed?.('agriculture');
    return { reply: 'Opening Plant & Agriculture module.' };
  }
  if (/(report|dossier|pdf)/i.test(lower)) {
    hooks.navigateAuthed?.('reports');
    return { reply: 'Opening Reports & Quality Dossiers.' };
  }
  if (/(rag|sop|knowledge)/i.test(lower)) {
    hooks.navigateAuthed?.('rag');
    return { reply: 'Opening Domain-Isolated Knowledge Base (RAG).' };
  }
  if (/(dashboard|overview|home)/i.test(lower)) {
    hooks.navigateAuthed?.('dashboard');
    return { reply: 'Opening Overview Dashboard.' };
  }
  if (/(camera|ocr|scan|photo)/i.test(lower)) {
    setTimeout(() => openVisionAssistant(), 150);
    return { reply: 'Opening Camera & OCR Vision Assistant.' };
  }
  return { reply: `Captured speech note: "${text}". Switch to any task workspace to attach it as verified evidence.` };
}

const INDIAN_LANGUAGES = [
  { code: 'en-IN', label: 'English (India)' },
  { code: 'hi-IN', label: 'Hindi (हिन्दी)' },
  { code: 'bn-IN', label: 'Bengali (বাংলা)' },
  { code: 'ta-IN', label: 'Tamil (தமிழ்)' },
  { code: 'te-IN', label: 'Telugu (తెలుగు)' },
  { code: 'mr-IN', label: 'Marathi (मराठी)' },
  { code: 'gu-IN', label: 'Gujarati (ગુજરાતી)' },
  { code: 'kn-IN', label: 'Kannada (ಕನ್ನಡ)' },
  { code: 'ml-IN', label: 'Malayalam (മലയാളം)' },
  { code: 'pa-IN', label: 'Punjabi (ਪੰਜਾਬੀ)' },
  { code: 'or-IN', label: 'Odia (ଓଡ଼ିଆ)' },
];

export function openVoiceAssistant(hooks = {}) {
  const modal = openModal(
    'Voice Assistant — 11 Indian Languages',
    `
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div class="d-flex gap-2">
          <select id="gv-lang" class="form-select form-select-sm" style="width:190px">
            ${INDIAN_LANGUAGES.map(l => `<option value="${l.code}">${l.label}</option>`).join('')}
          </select>
          <select id="gv-task" class="form-select form-select-sm" style="width:155px" title="Whisper audio upload mode">
            <option value="transcribe">Transcribe</option>
            <option value="translate">Translate → EN</option>
          </select>
        </div>
        <div id="gv-status" class="small fw-semibold text-muted"><i class="bi bi-mic me-1"></i>Ready — tap the mic and speak</div>
      </div>

      <div class="text-center py-3 rounded bg-light border mb-3">
        <button id="gv-mic-btn" type="button" class="btn btn-danger rounded-circle shadow" style="width:74px;height:74px;font-size:28px">
          <i class="bi bi-mic-fill"></i>
        </button>
        <div class="tiny text-muted mt-2">Try saying: <em>"Open veterinary"</em>, <em>"Open agriculture"</em>, <em>"Open nursing"</em>, <em>"Open camera"</em>, or Hindi <em>"Pashu kholo"</em> / <em>"Kheti kholo"</em></div>
      </div>

      <div class="mb-2">
        <label class="form-label tiny fw-semibold text-muted">Live Transcript (editable)</label>
        <textarea id="gv-transcript" class="form-control form-control-sm" rows="2" placeholder="Spoken words will appear here in real time…"></textarea>
      </div>
      <div class="d-flex gap-2 mb-3">
        <button id="gv-run-btn" type="button" class="btn btn-sm btn-primary flex-grow-1"><i class="bi bi-play-fill me-1"></i>Run Voice Command</button>
        <label class="btn btn-sm btn-outline-secondary mb-0">
          <i class="bi bi-upload me-1"></i>Upload Audio (Whisper)
          <input type="file" id="gv-audio-file" accept=".wav,.mp3,.m4a,.ogg,.webm" hidden />
        </label>
      </div>
      <div id="gv-reply" class="alert alert-light border small d-none mb-0"></div>
    `
  );

  const micBtn = document.getElementById('gv-mic-btn');
  const langEl = document.getElementById('gv-lang');
  const statusEl = document.getElementById('gv-status');
  const textEl = document.getElementById('gv-transcript');
  const replyEl = document.getElementById('gv-reply');

  function speakText(text) {
    if (!('speechSynthesis' in window) || !text) return;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = langEl.value || 'en-IN';
      u.rate = 0.98;
      window.speechSynthesis.speak(u);
    } catch {}
  }

  function showReply(msg, refused = false, autoSpeak = false) {
    replyEl.classList.remove('d-none', 'alert-light', 'alert-danger', 'alert-success');
    replyEl.classList.add(refused ? 'alert-danger' : 'alert-success');
    replyEl.innerHTML = `<div class="d-flex justify-content-between align-items-start gap-2">
      <span>${escapeHtml(msg)}</span>
      <button type="button" class="btn btn-sm btn-outline-secondary py-0 px-2 flex-shrink-0" id="gv-speak-btn" title="Read aloud (TTS)"><i class="bi bi-volume-up-fill"></i></button>
    </div>`;
    document.getElementById('gv-speak-btn')?.addEventListener('click', () => speakText(msg));
    if (autoSpeak) speakText(msg);
  }

  function stopMic() {
    if (recognition) { try { recognition.stop(); } catch {} recognition = null; }
    isListening = false;
    micBtn.classList.remove('mic-pulse');
    statusEl.innerHTML = `<i class="bi bi-mic me-1"></i>Stopped (${escapeHtml(langEl.value)})`;
  }

  // Always reset mic session when user changes language so new lang takes effect immediately
  langEl.onchange = () => {
    if (isListening) stopMic();
    const label = langEl.options[langEl.selectedIndex]?.text || langEl.value;
    textEl.value = '';
    statusEl.innerHTML = `<i class="bi bi-translate me-1 text-primary"></i>Language set to <strong>${escapeHtml(label)}</strong> — tap mic`;
  };

  micBtn.onclick = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      statusEl.innerHTML = '<span class="text-warning">Browser mic API unavailable — use Upload Audio (Whisper) or type below.</span>';
      return;
    }
    if (isListening) { stopMic(); return; }
    if (recognition) { try { recognition.abort(); } catch {} recognition = null; }
    const chosenLang = langEl.value || 'en-IN';
    const chosenLabel = langEl.options[langEl.selectedIndex]?.text || chosenLang;
    recognition = new SR();
    recognition.lang = chosenLang;
    recognition.continuous = true;
    recognition.interimResults = true;
    let finalText = '';
    recognition.onstart = () => {
      isListening = true;
      micBtn.classList.add('mic-pulse');
      statusEl.innerHTML = `<span class="text-danger fw-bold">● Listening in ${escapeHtml(chosenLabel)} (${escapeHtml(chosenLang)})…</span>`;
    };
    recognition.onresult = (ev) => {
      let interim = '';
      for (let i = ev.resultIndex; i < ev.results.length; i++) {
        const piece = ev.results[i][0].transcript;
        if (ev.results[i].isFinal) finalText += piece + ' ';
        else interim += piece;
      }
      textEl.value = (finalText + interim).trim();
    };
    recognition.onerror = (e) => {
      statusEl.innerHTML = `<span class="text-danger">Mic error (${escapeHtml(e.error)}). Allow mic permission or upload WAV for local Whisper.</span>`;
      stopMic();
    };
    recognition.onend = () => {
      if (isListening) stopMic();
    };
    recognition.start();
  };

  document.getElementById('gv-run-btn').onclick = () => {
    const t = textEl.value.trim();
    if (!t) { showToast('Speak or type a command first.', 'warning'); return; }
    const out = interpretVoiceCommand(t, hooks);
    showReply(out.reply, !!out.refused, true);
  };

  document.getElementById('gv-audio-file').onchange = async (ev) => {
    const file = ev.target.files?.[0];
    if (!file) return;
    statusEl.innerHTML = '<span class="text-primary">Running local Faster-Whisper (CPU)…</span>';
    const fd = new FormData();
    fd.append('file', file);
    const langCode = langEl.value || 'en-IN';
    fd.append('language_hint', langCode.split('-')[0]);
    fd.append('task', document.getElementById('gv-task')?.value || 'transcribe');
    try {
      const r = await fetch('/api/ai/quick-speech', { method: 'POST', body: fd }).then(x => x.json());
      if (!r.ok) throw new Error(r.error || 'ASR failed');
      const a = r.asr;
      textEl.value = a.transcript || '';
      statusEl.innerHTML = `<span class="text-success">Whisper: ${escapeHtml(a.status)} (${a.duration_ms} ms)</span>`;
      showReply(a.transcript ? `Transcript: ${a.transcript}` : (a.message || 'No speech detected in audio.'), !a.transcript);
    } catch (e) {
      statusEl.innerHTML = `<span class="text-danger">${escapeHtml(e.message)}</span>`;
    }
  };

  document.getElementById('appModal').addEventListener('hidden.bs.modal', stopMic, { once: true });
  return modal;
}

/* ------------------------------------------------------------------
   3. GLOBAL VISION & OCR ASSISTANT (Live Camera + Mobile + Upload)
   ------------------------------------------------------------------ */
function stopCamera() {
  if (activeStream) {
    activeStream.getTracks().forEach(t => t.stop());
    activeStream = null;
  }
}

export function openVisionAssistant() {
  const modal = openModal(
    'SAARTHI Vision & OCR Scanner (Camera / Photo / PDF)',
    `
      <div class="d-flex flex-wrap gap-2 mb-3">
        <button id="vis-open-cam" type="button" class="btn btn-sm btn-primary"><i class="bi bi-camera-video-fill me-1"></i>Open Live Camera</button>
        <label class="btn btn-sm btn-teal mb-0">
          <i class="bi bi-phone me-1"></i>Mobile Camera Snap
          <input type="file" id="vis-mobile-cam" accept="image/*" capture="environment" hidden />
        </label>
        <label class="btn btn-sm btn-outline-secondary mb-0">
          <i class="bi bi-upload me-1"></i>Upload Photo / PDF
          <input type="file" id="vis-upload" accept=".jpg,.jpeg,.png,.webp,.pdf,.docx,.txt" hidden />
        </label>
      </div>

      <div id="vis-cam-wrap" class="d-none text-center bg-dark rounded p-2 mb-3">
        <video id="vis-video" autoplay playsinline class="w-100 rounded" style="max-height:240px;object-fit:cover"></video>
        <button id="vis-snap-btn" type="button" class="btn btn-ey btn-sm mt-2 px-4"><i class="bi bi-camera-fill me-1"></i>Capture &amp; Run OCR</button>
      </div>
      <canvas id="vis-canvas" class="d-none"></canvas>

      <div id="vis-result" class="small text-muted border rounded p-3 bg-light">
        Capture a prescription, vaccination card, crop leaf photo, or upload a PDF to run real <strong>OpenCV blur check + Tesseract 5.4 OCR</strong>.
      </div>
    `
  );

  const resBox = document.getElementById('vis-result');
  const camWrap = document.getElementById('vis-cam-wrap');
  const video = document.getElementById('vis-video');
  const canvas = document.getElementById('vis-canvas');

  async function runQuickOcr(blobOrFile, filename) {
    resBox.innerHTML = '<div class="text-primary"><span class="spinner-border spinner-border-sm me-2"></span>Running OpenCV quality check &amp; Tesseract 5.4 OCR…</div>';
    const fd = new FormData();
    fd.append('file', blobOrFile, filename);
    try {
      const r = await fetch('/api/ai/quick-ocr', { method: 'POST', body: fd }).then(x => x.json());
      if (!r.ok) throw new Error(r.error || 'OCR failed');
      const o = r.ocr;
      const iq = o.image_quality;
      const fields = r.extracted_fields || [];
      resBox.innerHTML = `
        <div class="d-flex flex-wrap justify-content-between align-items-center mb-2">
          <strong>${escapeHtml(r.filename)}</strong>
          <span class="badge bg-success">${escapeHtml(o.status)} (${escapeHtml(o.method)})</span>
        </div>
        ${iq ? `<div class="tiny mb-2"><strong>Image Quality:</strong> ${iq.image_quality_score}/100 (${escapeHtml(iq.quality_status)}) · Blur variance: ${iq.metrics?.laplacian_blur_variance}</div>` : ''}
        ${o.warnings?.length ? `<div class="alert alert-warning py-1 px-2 tiny mb-2">${o.warnings.map(escapeHtml).join('<br/>')}</div>` : ''}
        ${fields.length ? `<div class="mb-2"><div class="tiny fw-bold mb-1">Extracted Fields (source-linked):</div>${fields.map(f => `<div class="tiny">• <strong>${escapeHtml(f.field_label)}:</strong> ${escapeHtml(f.extracted_value)}</div>`).join('')}</div>` : ''}
        <div class="tiny fw-bold mb-1">Raw Extracted Text:</div>
        <pre class="bg-white border rounded p-2 tiny mb-0" style="max-height:160px;overflow:auto">${escapeHtml(o.text || '(No readable text detected)')}</pre>
      `;
    } catch (e) {
      resBox.innerHTML = `<div class="text-danger">${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById('vis-open-cam').onclick = async () => {
    try {
      activeStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      video.srcObject = activeStream;
      camWrap.classList.remove('d-none');
    } catch (e) {
      showToast('Camera blocked or unavailable. Use Mobile Camera Snap or Upload Photo/PDF.', 'warning');
    }
  };

  document.getElementById('vis-snap-btn').onclick = () => {
    if (!video.videoWidth) return;
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0);
    canvas.toBlob((blob) => {
      stopCamera();
      camWrap.classList.add('d-none');
      if (blob) runQuickOcr(blob, 'camera_capture.png');
    }, 'image/png');
  };

  document.getElementById('vis-mobile-cam').onchange = (ev) => {
    const f = ev.target.files?.[0];
    if (f) runQuickOcr(f, f.name);
  };
  document.getElementById('vis-upload').onchange = (ev) => {
    const f = ev.target.files?.[0];
    if (f) runQuickOcr(f, f.name);
  };

  document.getElementById('appModal').addEventListener('hidden.bs.modal', stopCamera, { once: true });
  return modal;
}
