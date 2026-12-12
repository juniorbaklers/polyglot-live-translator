//! Serveur WebSocket local reliant l'extension navigateur à l'application Windows.
//! L'association par code et jeton empêche un client non autorisé d'envoyer de l'audio.
use base64::{engine::general_purpose::STANDARD, Engine};
use futures_util::{SinkExt, StreamExt};
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::HashSet;
use std::sync::{Arc, Mutex};
use std::time::{SystemTime, UNIX_EPOCH};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::mpsc;
use tokio_tungstenite::{accept_async, tungstenite::Message};
use uuid::Uuid;
use crate::ai::{AiPipeline, LIVE_TIMEOUT};
use crate::storage::SessionStore;

pub const LOCAL_WS_ADDRESS: &str = "127.0.0.1:47832";
/// Segments en attente de traitement IA. Au-delà, les nouveaux segments sont
/// abandonnés : mieux vaut sauter quelques secondes que d'accumuler du retard.
const AUDIO_QUEUE: usize = 2;

/// Segment audio prêt à être transcrit.
struct AudioJob {
    sequence: u64,
    bytes: Vec<u8>,
    mime_type: String,
    source_language: String,
    target_language: String,
}

#[derive(Clone)]
pub struct PairingState {
    code: Arc<Mutex<String>>,
    tokens: Arc<Mutex<HashSet<String>>>,
    status: Arc<Mutex<BrowserCaptureStatus>>,
    pipeline: Option<AiPipeline>,
    store: Option<SessionStore>,
}

impl Default for PairingState {
    fn default() -> Self {
        Self {
            code: Arc::new(Mutex::new(format!("{:06}", rand::random::<u32>() % 1_000_000))),
            tokens: Arc::new(Mutex::new(HashSet::new())),
            status: Arc::new(Mutex::new(BrowserCaptureStatus::default())),
            pipeline: None,
            store: None,
        }
    }
}

#[derive(Debug, Clone, Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BrowserCaptureStatus {
    pub connected: bool,
    pub capturing: bool,
    pub extension_id: Option<String>,
    pub chunks_received: u64,
    pub bytes_received: u64,
    pub last_chunk_at: Option<u64>,
    pub error: Option<String>,
    pub source_language: String,
    pub target_language: String,
    pub latest_original: String,
    pub latest_translation: String,
}

impl PairingState {
    pub fn with_pipeline(mut self, pipeline: AiPipeline) -> Self { self.pipeline = Some(pipeline); self }
    pub fn with_store(mut self, store: SessionStore) -> Self { self.store = Some(store); self }
    pub fn code(&self) -> String {
        self.code.lock().map(|value| value.clone()).unwrap_or_default()
    }
    pub fn status(&self) -> BrowserCaptureStatus {
        self.status.lock().map(|value| value.clone()).unwrap_or_default()
    }
}

/// Écoute uniquement l'adresse locale afin de ne jamais exposer le service sur Internet.
pub async fn run(state: PairingState) {
    let listener = match TcpListener::bind(LOCAL_WS_ADDRESS).await {
        Ok(listener) => listener,
        Err(error) => {
            if let Ok(mut status) = state.status.lock() { status.error = Some(format!("API locale indisponible : {error}")); }
            return;
        }
    };
    while let Ok((stream, _)) = listener.accept().await {
        let state = state.clone();
        tokio::spawn(async move {
            if let Err(error) = handle_connection(stream, state.clone()).await {
                if let Ok(mut status) = state.status.lock() {
                    status.connected = false;
                    status.capturing = false;
                    status.error = Some(error);
                }
            }
        });
    }
}

// Traite une connexion : la lecture des messages, le traitement IA et l'envoi
// des réponses tournent en parallèle pour que la transcription d'un segment ne
// bloque jamais la réception des suivants.
async fn handle_connection(stream: TcpStream, state: PairingState) -> Result<(), String> {
    let socket = accept_async(stream).await.map_err(|error| format!("Connexion WebSocket refusée : {error}"))?;
    let (mut sink, mut incoming) = socket.split();

    let (out_tx, mut out_rx) = mpsc::unbounded_channel::<Value>();
    let writer = tokio::spawn(async move {
        while let Some(value) = out_rx.recv().await {
            if sink.send(Message::Text(value.to_string())).await.is_err() { break; }
        }
    });

    let (job_tx, job_rx) = mpsc::channel::<AudioJob>(AUDIO_QUEUE);
    let worker = tokio::spawn(process_audio_jobs(state.clone(), job_rx, out_tx.clone()));

    let result = read_messages(&mut incoming, &state, &job_tx, &out_tx).await;
    drop(job_tx);
    let _ = worker.await;
    drop(out_tx);
    let _ = writer.await;
    if let Ok(mut status) = state.status.lock() { status.connected = false; status.capturing = false; }
    result
}

async fn read_messages(
    incoming: &mut (impl StreamExt<Item = Result<Message, tokio_tungstenite::tungstenite::Error>> + Unpin),
    state: &PairingState,
    job_tx: &mpsc::Sender<AudioJob>,
    out: &mpsc::UnboundedSender<Value>,
) -> Result<(), String> {
    while let Some(message) = incoming.next().await {
        let message = message.map_err(|error| format!("Message local illisible : {error}"))?;
        if !message.is_text() { continue; }
        let value: Value = serde_json::from_str(message.to_text().unwrap_or_default()).map_err(|error| format!("Message JSON invalide : {error}"))?;
        match value.get("type").and_then(Value::as_str).unwrap_or_default() {
            "pair.request" => {
                let code = value.get("code").and_then(Value::as_str).unwrap_or_default();
                let extension_id = value.get("extensionId").and_then(Value::as_str).unwrap_or_default();
                if code != state.code() || extension_id.is_empty() {
                    let _ = out.send(json!({ "type": "pair.rejected", "reason": "Code d’association incorrect ou expiré" }));
                    continue;
                }
                let token = Uuid::new_v4().to_string();
                state.tokens.lock().map_err(|_| "Coffre de jetons indisponible")?.insert(token.clone());
                if let Ok(mut status) = state.status.lock() { status.connected = true; status.extension_id = Some(extension_id.into()); status.error = None; }
                let _ = out.send(json!({ "type": "pair.accepted", "token": token, "expiresAt": "fermeture-application" }));
            }
            "session.start" => {
                validate_token(state, &value)?;
                if let Ok(mut status) = state.status.lock() {
                    status.capturing = true;
                    status.source_language = value.pointer("/options/sourceLanguage").and_then(Value::as_str).unwrap_or("auto").into();
                    status.target_language = value.pointer("/options/targetLanguage").and_then(Value::as_str).unwrap_or("fr").into();
                }
                let _ = out.send(json!({ "type": "state", "state": "capturing", "detail": "Audio de l’onglet reçu" }));
            }
            "audio.chunk" => {
                validate_token(state, &value)?;
                let encoded = value.get("data").and_then(Value::as_str).unwrap_or_default();
                let sequence = value.get("sequence").and_then(Value::as_u64).unwrap_or(0);
                let (source_language, target_language) = {
                    let mut status = state.status.lock().map_err(|_| "État local indisponible")?;
                    status.capturing = true;
                    status.chunks_received += 1;
                    status.bytes_received += encoded.len() as u64;
                    status.last_chunk_at = Some(now_seconds());
                    (status.source_language.clone(), status.target_language.clone())
                };
                let Ok(bytes) = STANDARD.decode(encoded) else {
                    let _ = out.send(json!({ "type": "error", "code": "BAD_AUDIO", "message": "Segment audio Base64 invalide" }));
                    continue;
                };
                let job = AudioJob {
                    sequence,
                    bytes,
                    mime_type: value.get("mimeType").and_then(Value::as_str).unwrap_or("audio/webm").to_string(),
                    source_language,
                    target_language,
                };
                if job_tx.try_send(job).is_err() {
                    let _ = out.send(json!({ "type": "state", "state": "translating", "detail": "Traitement en retard : segment ignoré" }));
                }
            }
            "session.stop" => {
                validate_token(state, &value)?;
                if let Ok(mut status) = state.status.lock() { status.capturing = false; }
                if let Some(store) = &state.store { store.stop(); }
                let _ = out.send(json!({ "type": "state", "state": "stopped" }));
            }
            _ => { let _ = out.send(json!({ "type": "error", "code": "UNKNOWN_MESSAGE", "message": "Message local non reconnu" })); }
        }
    }
    Ok(())
}

/// Transcrit et traduit les segments un par un, dans l'ordre de réception.
async fn process_audio_jobs(state: PairingState, mut jobs: mpsc::Receiver<AudioJob>, out: mpsc::UnboundedSender<Value>) {
    let Some(pipeline) = state.pipeline.clone() else { return; };
    let mut previous = String::new();
    while let Some(job) = jobs.recv().await {
        match pipeline.process_audio(job.bytes, &job.mime_type, &job.source_language, &job.target_language, Some(&previous), LIVE_TIMEOUT).await {
            Ok((original, translation)) => {
                previous = original.clone();
                if let Ok(mut status) = state.status.lock() { status.latest_original = original.clone(); status.latest_translation = translation.clone(); status.error = None; }
                if let Some(store) = &state.store { let _ = store.add_segment(job.sequence as i64, &original, &translation, &job.source_language, &job.target_language); }
                let _ = out.send(json!({ "type": "subtitle", "sequence": job.sequence, "original": original, "translation": translation, "final": true }));
            }
            Err(error) => {
                if let Ok(mut status) = state.status.lock() { status.error = Some(error.clone()); }
                let _ = out.send(json!({ "type": "error", "code": "AI_PIPELINE", "message": error }));
            }
        }
    }
}

fn validate_token(state: &PairingState, value: &Value) -> Result<(), String> {
    let token = value.get("token").and_then(Value::as_str).unwrap_or_default();
    if state.tokens.lock().map_err(|_| "Coffre de jetons indisponible")?.contains(token) { Ok(()) } else { Err("Jeton local absent ou expiré".into()) }
}

fn now_seconds() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs()
}
