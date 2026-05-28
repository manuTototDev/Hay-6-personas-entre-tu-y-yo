// ============================================================
// HAY 6 PERSONAS ENTRE TÚ Y YO
// app.js — Core application logic
// Manuel Mendoza — 2026
// ============================================================

'use strict';

/* ── Constants ──────────────────────────────────────────── */
const STORAGE_KEY  = 'hay6_last_visitor';
const MORPH_STEPS  = 6;   // cells 2–7
const FADE_DELAY   = 300; // ms between each morph appearing

/* ── State ──────────────────────────────────────────────── */
const state = {
  stream: null,
  isCapturing: false,
  sessionCount: parseInt(localStorage.getItem('hay6_session_count') || '0', 10),
};

/* ── DOM refs ───────────────────────────────────────────── */
const dom = {
  landing:      () => document.getElementById('landing'),
  experience:   () => document.getElementById('experience'),
  enterBtn:     () => document.getElementById('btn-enter'),
  backBtn:      () => document.getElementById('btn-back'),
  captureBtn:   () => document.getElementById('btn-capture'),
  video:        () => document.getElementById('camera-feed'),
  snapshotCanvas: () => document.getElementById('snapshot-canvas'),
  counter:      () => document.getElementById('session-counter'),
  status:       () => document.getElementById('exp-status'),
  errorToast:   () => document.getElementById('error-toast'),
  cells: {
    // morphs: cells index 1-6 (positions 2–7 in the grid)
    morphImgs:   () => document.querySelectorAll('[data-morph-index]'),
    lastVisitor: () => document.getElementById('img-last-visitor'),
    camCell:     () => document.getElementById('cell-camera'),
    loadings:    () => document.querySelectorAll('.cell__loading'),
  }
};

/* ── Navigation ─────────────────────────────────────────── */
function showExperience() {
  dom.landing().style.display = 'none';
  const exp = dom.experience();
  exp.style.display = 'flex';
  startCamera();
  loadLastVisitor();
  updateCounter();
}

function showLanding() {
  unfreezeCamera();
  stopCamera();
  dom.experience().style.display = 'none';
  dom.landing().style.display    = 'flex';
}

/* ── Camera ─────────────────────────────────────────────── */
async function startCamera() {
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    const video = dom.video();
    video.srcObject = state.stream;
    await video.play();
    setStatus('');
  } catch (err) {
    console.error('Camera error:', err);
    const camCell = dom.cells.camCell();
    camCell.innerHTML = `
      <div class="cell--no-cam">
        <p>Sin acceso a cámara.<br>Permite el permiso y recarga.</p>
      </div>`;
    setStatus('Sin cámara');
    showError('No se pudo acceder a la cámara. Verifica los permisos.');
  }
}

function stopCamera() {
  if (state.stream) {
    state.stream.getTracks().forEach(t => t.stop());
    state.stream = null;
  }
}

/* ── Snapshot ───────────────────────────────────────────── */
function takeSnapshot() {
  const video  = dom.video();
  const canvas = dom.snapshotCanvas();
  canvas.width  = video.videoWidth  || 640;
  canvas.height = video.videoHeight || 480;
  const ctx = canvas.getContext('2d');
  // Mirror horizontally to match natural selfie orientation
  ctx.translate(canvas.width, 0);
  ctx.scale(-1, 1);
  ctx.drawImage(video, 0, 0);
  return canvas.toDataURL('image/jpeg', 0.85);
}

/** Congela la celda 1: muestra el canvas, oculta el video, detiene la cámara */
function freezeCameraCell() {
  const video  = dom.video();
  const canvas = dom.snapshotCanvas();

  // Mostrar canvas como imagen fija
  canvas.style.display = 'block';
  canvas.style.position = 'absolute';
  canvas.style.inset = '0';
  canvas.style.width = '100%';
  canvas.style.height = '100%';
  canvas.style.objectFit = 'cover';
  canvas.style.transform = 'none'; // ya está reflejado en el drawImage

  // Ocultar video
  video.style.opacity = '0';

  // Detener stream
  stopCamera();
}

/** Reactiva la cámara para el siguiente uso */
function unfreezeCamera() {
  const video  = dom.video();
  const canvas = dom.snapshotCanvas();
  canvas.style.display = 'none';
  video.style.opacity = '1';
}

/* ── LocalStorage ───────────────────────────────────────── */
const SEED_IMAGE = 'ultimo.png'; // Imagen semilla cuando no hay visitante previo

function loadLastVisitor() {
  const imgEl = dom.cells.lastVisitor();
  // Modo prueba: siempre mostrar ultimo.png (la imagen raíz del proyecto)
  imgEl.src = SEED_IMAGE;
  imgEl.classList.add('visible');
}

/** Convierte una URL de imagen local a base64 data URL */
async function imageUrlToDataUrl(url) {
  const response = await fetch(url);
  const blob = await response.blob();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

function saveLastVisitor(dataUrl) {
  try {
    localStorage.setItem(STORAGE_KEY, dataUrl);
  } catch (e) {
    // Storage quota exceeded — clear old data and retry
    localStorage.removeItem(STORAGE_KEY);
    try { localStorage.setItem(STORAGE_KEY, dataUrl); } catch (_) {}
  }
}

function updateCounter() {
  const el = dom.counter();
  if (el) {
    el.textContent = state.sessionCount > 0
      ? `Visitante ${state.sessionCount + 1}`
      : 'Primer visitante';
  }
}

/* ── Servidor local de morphing (Python / FastAPI) ───────── */
const MORPHER_URL = 'http://localhost:8000/morph';

async function generateMorphings(userDataUrl, lastVisitorDataUrl) {
  // Verificar que el servidor Python esté corriendo
  try {
    const health = await fetch('http://localhost:8000/health', { signal: AbortSignal.timeout(3000) });
    if (!health.ok) throw new Error();
  } catch (_) {
    throw new Error('El servidor de morphing no responde.\nEjecuta en otra terminal:\n  cd morpher\n  uvicorn main:app --port 8000');
  }

  const body = {
    imageA: userDataUrl,
    imageB: lastVisitorDataUrl || userDataUrl,
  };

  const response = await fetch(MORPHER_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errText = await response.text();
    throw new Error(`Error del servidor de morphing (${response.status}): ${errText}`);
  }

  const data = await response.json();
  const images = data.images || [];

  if (images.length === 0) throw new Error('El servidor no devolvio imagenes.');

  console.log(`[morph] metodo: ${data.method} | ${data.elapsed_ms}ms`);

  while (images.length < MORPH_STEPS) images.push(images[images.length - 1] || '');
  return images.slice(0, MORPH_STEPS);
}


/* ── UI helpers ─────────────────────────────────────────── */
function setStatus(msg) {
  const el = dom.status();
  if (el) el.textContent = msg;
}

function showError(msg) {
  const toast = dom.errorToast();
  if (!toast) return;
  toast.textContent = msg;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 5000);
}

function setCaptureEnabled(enabled) {
  const btn = dom.captureBtn();
  if (btn) btn.disabled = !enabled;
}

function showCellLoading(index, active) {
  const imgs = dom.cells.morphImgs();
  if (imgs[index]) {
    const loading = imgs[index].parentElement.querySelector('.cell__loading');
    if (loading) loading.classList.toggle('active', active);
  }
}

function clearMorphCells() {
  const imgs = dom.cells.morphImgs();
  imgs.forEach(img => {
    img.src = '';
    img.classList.remove('visible');
  });
}

/* ── Capture flow ───────────────────────────────────────── */
async function handleCapture() {
  if (state.isCapturing) return;
  state.isCapturing = true;
  setCaptureEnabled(false);
  clearMorphCells();
  setStatus('Procesando…');

  try {
    // 1. Take snapshot + freeze cell 1
    const userDataUrl = takeSnapshot();
    freezeCameraCell();

    // 2. Siempre usar ultimo.png como visitante anterior (modo prueba)
    let lastVisitorDataUrl = null;
    try {
      lastVisitorDataUrl = await imageUrlToDataUrl(SEED_IMAGE);
    } catch (e) {
      console.warn('No se pudo cargar ultimo.png:', e);
    }

    // 3. Show loading dots on morph cells
    for (let i = 0; i < MORPH_STEPS; i++) showCellLoading(i, true);

    // 4. Call Gemini
    setStatus('Generando seres intermedios…');
    const morphImages = await generateMorphings(userDataUrl, lastVisitorDataUrl);

    // 5. Reveal morphings one by one
    const morphImgEls = dom.cells.morphImgs();
    for (let i = 0; i < MORPH_STEPS; i++) {
      showCellLoading(i, false);
      if (morphImages[i] && morphImgEls[i]) {
        morphImgEls[i].src = morphImages[i];
        // Small delay so browser can decode before fade
        await delay(50);
        morphImgEls[i].classList.add('visible');
      }
      await delay(FADE_DELAY);
    }

    // 6. Save current user as last visitor for next person
    saveLastVisitor(userDataUrl);
    state.sessionCount++;
    localStorage.setItem('hay6_session_count', state.sessionCount.toString());
    updateCounter();

    setStatus('');

  } catch (err) {
    console.error('Capture error:', err);
    setStatus('Error');
    showError(err.message || 'Error al generar los morphings.');
    for (let i = 0; i < MORPH_STEPS; i++) showCellLoading(i, false);
  } finally {
    state.isCapturing = false;
    setCaptureEnabled(true);
  }
}

/* ── Utility ────────────────────────────────────────────── */
const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

/* ── Init ───────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  // Wire up buttons
  const enterBtn   = dom.enterBtn();
  const backBtn    = dom.backBtn();
  const captureBtn = dom.captureBtn();

  if (enterBtn)   enterBtn.addEventListener('click', showExperience);
  if (backBtn)    backBtn.addEventListener('click', showLanding);
  if (captureBtn) captureBtn.addEventListener('click', handleCapture);

  // Keep video mirror effect via CSS transform
  const video = dom.video();
  if (video) video.style.transform = 'scaleX(-1)';
});
