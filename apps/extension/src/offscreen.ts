import "./page_client.ts";
import { diagnoseEngine } from "./connection.ts";
import { pageOwner } from "./page_client.ts";
// Capture réelle vers le moteur local gratuit uniquement.
const LOCAL_WS_URL = "ws://127.0.0.1:47833";
const FREE_ENGINE_ID = "polyglot-local-free-v12";
let socket: WebSocket | null = null;
let recorder: MediaRecorder | null = null;
let stream: MediaStream | null = null;
let audioContext: AudioContext | null = null;
let originalGain: GainNode | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
let watchdog: ReturnType<typeof setTimeout> | undefined;
let sequence = 0;
let pending = 0;
let token = "";
let activeTabId: number | null = null;
let generation = 0;
let sending = Promise.resolve();
let delivering = Promise.resolve();
let stopping = false;
let inputMode = "audio";
const sentAt = new Map<number, number>();
let stopReply: (() => void) | undefined;
let stopTask: Promise<void> | undefined;
let voiceSequence = 0;
let voiceAudio: HTMLAudioElement | null = null;
let voiceUrl: string | null = null;
const voiceReplies = new Map<number, {reply: (value: {ok: boolean; error?: string}) => void; timer: ReturnType<typeof setTimeout>; rate: number}>();
/** Arrête le WAV Piper, libère son URL temporaire et termine les demandes vocales en attente. */
function stopVoice() {
  voiceAudio?.pause(); voiceAudio = null;
  if (voiceUrl) URL.revokeObjectURL(voiceUrl); voiceUrl = null;
  for (const pendingVoice of voiceReplies.values()) { clearTimeout(pendingVoice.timer); pendingVoice.reply({ok: false, error: "Lecture annulée"}); }
  voiceReplies.clear();
}
/** Joue la réponse WAV locale et répond après lecture, erreur ou annulation. */
function receiveVoice(response: {id: number; audio?: string; error?: string}) {
  const request = voiceReplies.get(response.id); if (!request) return;
  const finish = (error?: string) => {
    if (!voiceReplies.delete(response.id)) return;
    clearTimeout(request.timer);
    voiceAudio?.pause(); voiceAudio = null;
    if (voiceUrl) URL.revokeObjectURL(voiceUrl); voiceUrl = null;
    request.reply({ok: !error, error});
  };
  if (response.error || !response.audio) { finish(response.error ?? "Audio absent"); return; }
  try {
    const bytes = Uint8Array.from(atob(response.audio), char => char.charCodeAt(0));
    voiceUrl = URL.createObjectURL(new Blob([bytes], {type: "audio/wav"}));
    const audio = new Audio(voiceUrl); voiceAudio = audio;
    audio.playbackRate = request.rate;
    audio.addEventListener("ended", () => finish(), {once: true});
    audio.addEventListener("error", () => finish("Lecture audio impossible"), {once: true});
    audio.play().catch(() => finish("Lecture audio refusée"));
  } catch { finish("Audio local invalide"); }
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message.target !== "offscreen") return;
  if (message.type === "offscreen.diagnose") {
    diagnoseEngine().then(result => sendResponse({...result, captureActive: socket?.readyState === WebSocket.OPEN && Boolean(token), pageTabId: pageOwner()}));
    return true;
  }
  if (message.type === "offscreen.voice.stop") { stopVoice(); sendResponse({ok: true}); return; }
  if (message.type === "offscreen.voice") {
    if (stopping || !token || socket?.readyState !== WebSocket.OPEN) { sendResponse({ok: false, error: "Session vocale inactive"}); return; }
    if (voiceReplies.size) { sendResponse({ok: false, error: "Lecture déjà active"}); return; }
    const id = voiceSequence++;
    const timer = setTimeout(() => { stopVoice(); }, 90000);
    voiceReplies.set(id, {reply: sendResponse, timer, rate: Math.max(0.8, Math.min(1.4, Number(message.rate) || 1))});
    socket.send(JSON.stringify({type: "voice.synthesize", token, id, text: message.text, language: message.language}));
    return true;
  }
  if (message.type === "offscreen.start") {
    start(message).then(() => sendResponse({ ok: true })).catch((error) => {
      fail(String(error)); sendResponse({ ok: false, error: String(error) });
    });
    return true;
  }
  if (message.type === "offscreen.reading") {
    if (!stopping && token && socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({type: "session.reading", token, translateDrafts: message.translateDrafts === true}));
      sendResponse({ok: true});
    } else sendResponse({ok: false, error: "Session inactive"});
    return;
  }
  if (message.type === "offscreen.audio") {
    if (originalGain) originalGain.gain.value = message.muteOriginal === true ? 0 : 1;
    sendResponse({ok: true});
    return;
  }
  if (message.type === "offscreen.text" || message.type === "offscreen.flush") {
    try {
      if (inputMode !== "captions" || stopping || !token || socket?.readyState !== WebSocket.OPEN) throw new Error("Session de sous-titres inactive");
      const next = sequence++;
      socket.send(JSON.stringify(message.type === "offscreen.flush"
        ? {type: "text.flush", token, sequence: next, position: message.position}
        : {...message.cue, type: "text.chunk", token, sequence: next}));
      sentAt.set(next, Date.now()); pending++;
      if (pending === 3) report("Le moteur prend du retard sur les sous-titres : mettez la vidéo en pause.");
      if (pending === 1) watchForReply(generation);
      if (pending >= 6) drainOverload("Le moteur ne suit plus les sous-titres. Mettez la vidéo en pause puis relancez la traduction ; les passages affichés restent dans l’historique.");
      sendResponse({ok: true});
    } catch (error) { sendResponse({ok: false, error: String(error)}); }
    return;
  }
  if (message.type === "offscreen.stop") {
    finishStop().then(() => sendResponse({ ok: true })).catch((error) => sendResponse({ ok: false, error: String(error) }));
    return true;
  }
});

async function start(message: { streamId: string; tabId: number; settings: Record<string, string | boolean> }) {
  stop();
  const run = generation;
  activeTabId = message.tabId;
  inputMode = String(message.settings.inputMode ?? "audio");
  if (inputMode === "audio") {
    const captured = await navigator.mediaDevices.getUserMedia({
      audio: { mandatory: { chromeMediaSource: "tab", chromeMediaSourceId: message.streamId } } as MediaTrackConstraints,
      video: false
    });
    if (generation !== run) { captured.getTracks().forEach((track) => track.stop()); throw new Error("Capture annulée"); }
    stream = captured;
    stream.getTracks().forEach((track) => track.addEventListener("ended", () => { if (generation === run) fail("L’onglet ou le flux audio a été fermé."); }));
    audioContext = new AudioContext();
    // Seule la restitution est coupée : MediaRecorder garde le flux original.
    originalGain = audioContext.createGain();
    originalGain.gain.value = message.settings.muteOriginal === true && message.settings.outputMode !== "subtitles" ? 0 : 1;
    audioContext.createMediaStreamSource(stream).connect(originalGain);
    originalGain.connect(audioContext.destination);
    await audioContext.resume();
  }
  const ws = new WebSocket(LOCAL_WS_URL);
  socket = ws;
  await new Promise<void>((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error("Le moteur n’a pas confirmé le démarrage. Ouvrez DIAGNOSTIC_POLYGLOT.vbs ; le premier chargement audio peut être lent.")), 90000);
    const rejectConnection = (detail: string) => { clearTimeout(timeout); reject(new Error(detail)); };
    ws.addEventListener("error", () => rejectConnection("Moteur non connecté. Si le démarrage automatique est activé, attendez son chargement et réessayez. Sinon, ouvrez DEMARRER_POLYGLOT.vbs."), { once: true });
    ws.addEventListener("close", () => {
      if (generation !== run) return;
      rejectConnection("Connexion au moteur local fermée.");
      fail("Connexion au moteur local fermée.");
    }, { once: true });
    ws.addEventListener("open", () => {
      ws.send(JSON.stringify({ type: "pair.request", extensionId: chrome.runtime.id }));
    }, { once: true });
    ws.addEventListener("message", (event) => {
      if (generation !== run) return;
      try {
        const response = JSON.parse(String(event.data));
        if (response.type === "voice.result") { receiveVoice(response); return; }
        if (response.type === "state" && response.state === "loading") { report(response.detail ?? "Chargement du modèle audio…"); return; }
        if (response.type === "notice") { report(response.message); return; }
        if (response.type === "pair.accepted") {
          if (response.engine !== FREE_ENGINE_ID) { rejectConnection("Le moteur et l’extension ne sont pas compatibles. Mettez à jour leurs fichiers ensemble, puis relancez le moteur."); return; }
          token = response.token;
          ws.send(JSON.stringify({ type: "session.start", token, options: { ...message.settings, outputMode: undefined, sourceLanguage: message.settings.sourceLanguage ?? "auto", targetLanguage: message.settings.targetLanguage ?? "fr" } }));
        } else if (response.type === "state" && response.state === "capturing") {
          clearTimeout(timeout);
          if (inputMode === "audio") beginSegment(run); report("● Moteur local gratuit — traduction en cours"); resolve();
        } else if (response.type === "pair.rejected" || response.type === "error") {
          const reason = response.reason ?? response.message ?? "Erreur du moteur local";
          const detail = /code.*association/i.test(reason) ? "Un ancien moteur demande encore un code. Mettez à jour le moteur et l’extension ensemble, puis redémarrez le moteur." : reason;
          rejectConnection(detail); fail(detail);
        } else if (response.type === "subtitle") {
          const tabId = activeTabId;
          delivering = delivering.then(async () => {
            if (generation !== run) return;
            await chrome.runtime.sendMessage({ type: "subtitle", tabId, original: response.original, translation: response.translation,
              id: response.id, revision: response.revision, final: response.final, bounded: response.bounded, start: response.start, end: response.end, timing: response.timing, origin: response.origin,
              uncertainWords: response.uncertainWords, sourceLanguage: response.sourceLanguage, targetLanguage: response.targetLanguage }).catch(() => undefined);
          });
        } else if (response.type === "state" && response.state === "stopped") {
          const completed = stopReply;
          delivering.then(() => { if (generation === run) completed?.(); });
        } else if (response.type === "audio.ack") {
          const sent = sentAt.get(response.sequence); sentAt.delete(response.sequence);
          pending = Math.max(0, pending - 1);
          chrome.runtime.sendMessage({type: "capture.metrics", tabId: activeTabId, processingMs: response.processingMs,
            responseMs: sent === undefined ? undefined : Date.now() - sent, queueMs: response.queueMs, pending, inputMode}).catch(() => undefined);
          clearTimeout(watchdog);
          if (pending) watchForReply(run);
        }
      } catch { rejectConnection("Réponse locale invalide"); fail("Réponse locale invalide"); }
    });
  });
}

// Un nouveau MediaRecorder par segment conserve l’en-tête WebM de chaque fichier.
function beginSegment(run: number) {
  if (generation !== run || !stream || stopping) return;
  const currentStream = stream;
  const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
  const segment = new MediaRecorder(currentStream, { mimeType, audioBitsPerSecond: 64000 });
  recorder = segment;
  segment.addEventListener("dataavailable", (event) => {
    sending = sending.then(async () => {
      if (generation !== run || !event.data.size || socket?.readyState !== WebSocket.OPEN || !token) return;
      const data = await blobToBase64(event.data);
      if (generation !== run || socket?.readyState !== WebSocket.OPEN) return;
      const next = sequence++;
      socket.send(JSON.stringify({ type: "audio.chunk", token, sequence: next, mimeType, data }));
      sentAt.set(next, Date.now());
      pending++;
      if (pending === 3) report("Le moteur prend du retard. Réduisez la vitesse de la vidéo si ce message revient.");
      if (pending === 1) watchForReply(run);
      if (pending >= 6 && !stopping) drainOverload("Le moteur prend trop de retard. La capture a été arrêtée pour finaliser les passages reçus. Mettez la vidéo en pause puis relancez la traduction.");
    }).catch((error) => { if (generation === run) fail(String(error)); });
  });
  segment.addEventListener("stop", () => { if (generation === run) beginSegment(run); });
  segment.addEventListener("error", () => { if (generation === run) fail("Erreur de capture audio"); });
  segment.start();
  timer = setTimeout(() => { if (segment.state !== "inactive") segment.stop(); }, 3000);
}

/** Surveille le délai sans acquittement d’un segment pour signaler un moteur bloqué. */
function watchForReply(run: number) {
  watchdog = setTimeout(() => { if (generation === run) fail("Le moteur local n’a pas répondu au segment audio depuis deux minutes."); }, 120000);
}

/** Arrête la collecte en surcharge et attend la finalisation des segments déjà reçus. */
function drainOverload(detail: string) {
  if (stopping) return;
  const tabId = activeTabId;
  const run = generation;
  // Arrêter la collecte, envoyer le dernier fichier et attendre les réponses,
  // au lieu de fermer le socket et de perdre les phrases encore en attente.
  finishStop(120000).then(() => {
    if (tabId !== null && generation === run + 1 && activeTabId === null) chrome.runtime.sendMessage({type: "capture.failed", tabId, text: detail}).catch(() => undefined);
  }).catch(error => {
    if (tabId !== null && generation === run + 1 && activeTabId === null) chrome.runtime.sendMessage({type: "capture.failed", tabId, text: `Finalisation interrompue : ${String(error)}. Les passages affichés restent dans l’historique.`}).catch(() => undefined);
  });
}

// Arrête immédiatement la collecte, puis laisse le moteur stabiliser le texte
// déjà capturé. Aucune nouvelle voix n'est lancée pendant cette finalisation.
function finishStop(drainTimeout = 15000): Promise<void> {
  if (stopTask) return stopTask;
  if (socket?.readyState !== WebSocket.OPEN || !token) { stop(); return Promise.resolve(); }
  stopping = true;
  stopVoice();
  if (originalGain) originalGain.gain.value = 1;
  clearTimeout(timer);
  const run = generation;
  const ws = socket;
  const sessionToken = token;
  stopTask = (async () => {
    if (recorder && recorder.state !== "inactive") {
      await new Promise<void>((resolve) => {
        recorder!.addEventListener("stop", () => resolve(), { once: true });
        recorder!.stop();
      });
    }
    await sending;
    if (generation !== run || ws.readyState !== WebSocket.OPEN) return;
    report("Capture arrêtée — finalisation du dernier texte…");
    await new Promise<void>((resolve, reject) => {
      const deadline = setTimeout(() => reject(new Error("Le moteur n’a pas confirmé la finalisation des passages en attente")), drainTimeout);
      stopReply = () => { clearTimeout(deadline); resolve(); };
      ws.send(JSON.stringify({ type: "session.stop", token: sessionToken }));
    });
  })().finally(() => { if (generation === run) stop(false); });
  return stopTask;
}

/** Ferme immédiatement flux, socket, temporisateurs et contexte audio ; invalide les réponses anciennes. */
function stop(notify = true) {
  generation++;
  stopVoice();
  clearTimeout(timer); clearTimeout(watchdog);
  if (recorder && recorder.state !== "inactive") recorder.stop();
  stream?.getTracks().forEach((track) => track.stop());
  if (notify && socket?.readyState === WebSocket.OPEN && token) socket.send(JSON.stringify({ type: "session.stop", token }));
  socket?.close(); audioContext?.close().catch(() => undefined);
  recorder = null; stream = null; socket = null; audioContext = null; originalGain = null;
  token = ""; sequence = 0; pending = 0; activeTabId = null; sending = Promise.resolve(); delivering = Promise.resolve();
  stopping = false; sentAt.clear();
  stopReply?.(); stopReply = undefined; stopTask = undefined;
}

/** Publie une erreur de capture avec l’onglet concerné et nettoie les ressources. */
function fail(text: string) {
  const tabId = activeTabId;
  stop();
  if (tabId !== null) chrome.runtime.sendMessage({ type: "capture.failed", tabId, text }).catch(() => undefined);
}

/** Encode un fichier audio en base64 pour le transport JSON local. */
function blobToBase64(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

/** Transmet un état du moteur à la fenêtre de traduction de l’onglet actif. */
function report(text: string) {
  chrome.runtime.sendMessage({ type: "capture.state", tabId: activeTabId, text }).catch(() => undefined);
}
