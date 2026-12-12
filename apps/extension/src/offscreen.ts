// Document invisible qui conserve la capture audio active en arrière-plan.
const LOCAL_WS_URL = "ws://127.0.0.1:47832";
let socket: WebSocket | null = null;
let recorder: MediaRecorder | null = null;
let stream: MediaStream | null = null;
let audioContext: AudioContext | null = null;
let analyser: AnalyserNode | null = null;
let monitor: number | null = null;
let sequence = 0;
let token = "";
let activeTabId: number | null = null;

// Reçoit du service worker les ordres de démarrage et d'arrêt.
chrome.runtime.onMessage.addListener((message) => {
  if (message.target !== "offscreen") return;
  if (message.type === "offscreen.start") start(message).catch((error) => report(`Erreur : ${String(error)}`));
  if (message.type === "offscreen.stop") stop();
});

// Ouvre le son de l'onglet et l'associe à l'application Windows avec le code temporaire.
async function start(message: { streamId: string; tabId: number; settings: Record<string, string> }) {
  stop();
  activeTabId = message.tabId;
  stream = await navigator.mediaDevices.getUserMedia({
    audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: message.streamId } } as MediaTrackConstraints,
    video: false
  });
  audioContext = new AudioContext();
  const source = audioContext.createMediaStreamSource(stream);
  // Le son reste audible dans l'onglet pendant la capture.
  source.connect(audioContext.destination);
  analyser = audioContext.createAnalyser();
  analyser.fftSize = 2048;
  source.connect(analyser);
  socket = new WebSocket(LOCAL_WS_URL);
  await waitForSocket(socket);
  socket.send(JSON.stringify({ type: "pair.request", code: message.settings.pairingCode ?? "", extensionId: chrome.runtime.id }));
  socket.addEventListener("message", (event) => {
    const response = JSON.parse(String(event.data));
    if (response.type === "pair.accepted") {
      token = response.token;
      socket?.send(JSON.stringify({ type: "session.start", token, options: { sourceLanguage: message.settings.sourceLanguage ?? "auto", targetLanguage: message.settings.targetLanguage ?? "fr", showOriginal: true, speechOutput: false } }));
      beginRecording();
      report("● Capture de l’onglet en cours");
    }
    if (response.type === "pair.rejected" || response.type === "error") report(response.reason ?? response.message);
    if (response.type === "subtitle") {
      chrome.runtime.sendMessage({ type: "subtitle", tabId: activeTabId, original: response.original, translation: response.translation }).catch(() => undefined);
    }
  });
}

// Paramètres du découpage : un segment est coupé sur une pause de la voix, entre
// 2 et 8 secondes. Chaque segment est un fichier WebM complet (en-tête compris),
// ce que le service de transcription exige.
const MIN_SEGMENT_MS = 2000;
const MAX_SEGMENT_MS = 8000;
const PAUSE_MS = 300;
const VOICE_MIN_MS = 200;
const SILENCE_RMS = 0.01;
const MONITOR_MS = 50;

// Lance l'enregistrement segmenté et la surveillance du niveau sonore.
function beginRecording() {
  if (!stream) return;
  const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
  const samples = new Float32Array(analyser?.fftSize ?? 2048);
  let segmentStart = performance.now();
  let voicedMs = 0;
  let silentMs = 0;
  recorder = startSegment(mimeType, () => voicedMs);

  monitor = window.setInterval(() => {
    if (!analyser || !recorder) return;
    analyser.getFloatTimeDomainData(samples);
    let energy = 0;
    for (const value of samples) energy += value * value;
    const rms = Math.sqrt(energy / samples.length);
    if (rms >= SILENCE_RMS) { voicedMs += MONITOR_MS; silentMs = 0; } else { silentMs += MONITOR_MS; }

    const elapsed = performance.now() - segmentStart;
    const pauseAfterSpeech = elapsed >= MIN_SEGMENT_MS && silentMs >= PAUSE_MS && voicedMs > 0;
    if (pauseAfterSpeech || elapsed >= MAX_SEGMENT_MS) {
      const finished = recorder;
      const voiced = voicedMs;
      segmentStart = performance.now();
      voicedMs = 0;
      silentMs = 0;
      recorder = startSegment(mimeType, () => voiced);
      finished.stop();
    }
  }, MONITOR_MS);
}

// Démarre un MediaRecorder pour un seul segment ; à son arrêt, le fichier complet
// est envoyé, sauf s'il ne contient pratiquement pas de voix.
function startSegment(mimeType: string, voicedMs: () => number) {
  const current = new MediaRecorder(stream!, { mimeType, audioBitsPerSecond: 32_000 });
  const chunks: Blob[] = [];
  current.addEventListener("dataavailable", (event) => { if (event.data.size) chunks.push(event.data); });
  current.addEventListener("stop", async () => {
    if (!chunks.length || voicedMs() < VOICE_MIN_MS || socket?.readyState !== WebSocket.OPEN || !token) return;
    const data = await blobToBase64(new Blob(chunks, { type: mimeType }));
    socket.send(JSON.stringify({ type: "audio.chunk", token, sequence: sequence++, mimeType, data }));
  });
  current.start();
  return current;
}

// Ferme le MediaRecorder, les pistes audio et le WebSocket pour libérer les ressources.
function stop() {
  if (monitor !== null) window.clearInterval(monitor);
  if (recorder && recorder.state !== "inactive") recorder.stop();
  audioContext?.close().catch(() => undefined);
  stream?.getTracks().forEach((track) => track.stop());
  if (socket?.readyState === WebSocket.OPEN && token) socket.send(JSON.stringify({ type: "session.stop", token }));
  socket?.close();
  recorder = null; stream = null; socket = null; audioContext = null; analyser = null; monitor = null; token = ""; sequence = 0; activeTabId = null;
}

// Attend que la connexion locale soit réellement ouverte avant de poursuivre.
function waitForSocket(ws: WebSocket) {
  return new Promise<void>((resolve, reject) => {
    ws.addEventListener("open", () => resolve(), { once: true });
    ws.addEventListener("error", () => reject(new Error("Application Windows non détectée sur 127.0.0.1")), { once: true });
  });
}

// Transforme les données audio binaires en Base64 transportable dans du JSON.
function blobToBase64(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

// Communique l'état courant au reste de l'extension.
function report(text: string) {
  chrome.runtime.sendMessage({ type: "capture.state", tabId: activeTabId, text }).catch(() => undefined);
}
