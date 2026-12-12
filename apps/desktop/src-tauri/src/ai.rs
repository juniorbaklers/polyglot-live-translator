//! Pipeline d'intelligence artificielle : transcription audio, traduction et mode démo.
//! Les appels distants sont isolés ici afin de garder l'interface indépendante du fournisseur.
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::sync::{Arc, Mutex};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

/// Délai maximal d'un appel pendant la traduction en direct : au-delà, le
/// segment est abandonné au lieu de bloquer toute la chaîne.
pub const LIVE_TIMEOUT: Duration = Duration::from_secs(20);
/// Délai accordé aux fichiers importés, potentiellement longs.
pub const IMPORT_TIMEOUT: Duration = Duration::from_secs(180);
/// Nombre de caractères du texte précédent transmis comme contexte.
const CONTEXT_CHARS: usize = 200;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct GlossaryEntry {
    pub source: String,
    pub translation: String,
    pub domain: String,
}

#[derive(Clone)]
pub struct AiPipeline {
    client: reqwest::Client,
    glossary: Arc<Mutex<Vec<GlossaryEntry>>>,
    demo_mode: Arc<AtomicBool>,
}

impl Default for AiPipeline {
    fn default() -> Self {
        Self {
            client: reqwest::Client::builder()
                .connect_timeout(Duration::from_secs(10))
                .pool_idle_timeout(Duration::from_secs(90))
                .build()
                .unwrap_or_else(|_| reqwest::Client::new()),
            glossary: Arc::new(Mutex::new(vec![
                GlossaryEntry { source: "SIG".into(), translation: "SIG".into(), domain: "Géomatique".into() },
                GlossaryEntry { source: "QGIS".into(), translation: "QGIS".into(), domain: "Géomatique".into() },
                GlossaryEntry { source: "télédétection".into(), translation: "remote sensing".into(), domain: "Géomatique".into() },
            ])),
            demo_mode: Arc::new(AtomicBool::new(false)),
        }
    }
}

impl AiPipeline {
    pub fn set_demo_mode(&self, enabled: bool) { self.demo_mode.store(enabled, Ordering::SeqCst); }
    pub fn demo_mode(&self) -> bool { self.demo_mode.load(Ordering::SeqCst) }
    pub fn glossary(&self) -> Vec<GlossaryEntry> {
        self.glossary.lock().map(|items| items.clone()).unwrap_or_default()
    }

    pub fn upsert_glossary(&self, entry: GlossaryEntry) -> Result<(), String> {
        let mut items = self.glossary.lock().map_err(|_| "Glossaire indisponible")?;
        if let Some(existing) = items.iter_mut().find(|item| item.source.eq_ignore_ascii_case(&entry.source)) { *existing = entry; }
        else { items.push(entry); }
        Ok(())
    }

    /// Transcrit puis traduit un segment audio brut. `previous` contient la fin
    /// du texte précédent : il aide le modèle à raccorder les phrases coupées.
    pub async fn process_audio(&self, bytes: Vec<u8>, mime_type: &str, source_language: &str, target_language: &str, previous: Option<&str>, timeout: Duration) -> Result<(String, String), String> {
        if self.demo_mode() {
            return Ok((
                "Bienvenue dans le mode démonstration de Polyglot Live Translator.".into(),
                format!("Traduction de démonstration vers {target_language} : le flux audio est correctement transmis."),
            ));
        }
        if bytes.is_empty() { return Err("Segment audio vide".into()); }
        let key = api_key()?;
        let filename = audio_filename(mime_type);
        let model = std::env::var("OPENAI_TRANSCRIPTION_MODEL").unwrap_or_else(|_| "gpt-4o-mini-transcribe".into());
        let context = previous.map(tail_chars).filter(|text| !text.is_empty());
        let value = self.send_with_retry("transcription", || {
            let part = reqwest::multipart::Part::bytes(bytes.clone()).file_name(filename).mime_str(mime_type).map_err(|error| format!("Format audio invalide : {error}"))?;
            let mut form = reqwest::multipart::Form::new().part("file", part).text("model", model.clone());
            if source_language != "auto" { form = form.text("language", source_language.to_string()); }
            if let Some(context) = &context { form = form.text("prompt", context.clone()); }
            Ok(self.client.post("https://api.openai.com/v1/audio/transcriptions").bearer_auth(&key).timeout(timeout).multipart(form))
        }).await?;
        let original = value.get("text").and_then(Value::as_str).unwrap_or_default().trim().to_string();
        if original.is_empty() { return Err("Aucune parole reconnue dans ce segment".into()); }

        let translation = self.translate(&key, &original, target_language, timeout).await?;
        Ok((original, translation))
    }

    async fn translate(&self, key: &str, original: &str, target_language: &str, timeout: Duration) -> Result<String, String> {
        let glossary = self.glossary().into_iter().map(|item| format!("{} => {}", item.source, item.translation)).collect::<Vec<_>>().join("\n");
        let translation_model = std::env::var("OPENAI_TRANSLATION_MODEL").unwrap_or_else(|_| "gpt-5.6-sol".into());
        // Partie fixe en tête : elle reste identique d'un appel à l'autre et profite du cache de prompt.
        let body = json!({
            "model": translation_model,
            "input": [
                { "role": "system", "content": [{ "type": "input_text", "text": format!("Tu es un traducteur de sous-titres en direct. Réponds uniquement par la traduction, sans commentaire. Respecte prioritairement ce glossaire :\n{glossary}\n\nLangue cible : {target_language}") }] },
                { "role": "user", "content": [{ "type": "input_text", "text": original }] }
            ]
        });
        let value = self.send_with_retry("traduction", || Ok(self.client.post("https://api.openai.com/v1/responses").bearer_auth(key).timeout(timeout).json(&body))).await?;
        extract_output_text(&value).ok_or_else(|| "Traduction vide".to_string())
    }

    /// Envoie une requête et retente une seule fois après une erreur réseau,
    /// un dépassement de délai, une limite de débit (429) ou une erreur serveur (5xx).
    async fn send_with_retry(&self, label: &str, build: impl Fn() -> Result<reqwest::RequestBuilder, String>) -> Result<Value, String> {
        let mut last_error = String::new();
        for attempt in 0..2 {
            if attempt > 0 { tokio::time::sleep(Duration::from_millis(600)).await; }
            match build()?.send().await {
                Ok(response) if response.status().is_success() => {
                    return response.json::<Value>().await.map_err(|error| format!("Réponse de {label} invalide : {error}"));
                }
                Ok(response) => {
                    let status = response.status();
                    last_error = format!("{label} refusée ({status}) : {}", response.text().await.unwrap_or_default());
                    if !(status.as_u16() == 429 || status.is_server_error()) { return Err(capitalize(&last_error)); }
                }
                Err(error) if error.is_timeout() => last_error = format!("Service de {label} trop lent (délai dépassé)"),
                Err(error) => last_error = format!("Service de {label} inaccessible : {error}"),
            }
        }
        Err(capitalize(&last_error))
    }

    pub async fn generate_study_aid(&self, transcript: &str, kind: &str) -> Result<String, String> {
        if self.demo_mode() { return Ok(format!("Mode démonstration — {kind}\n\n• Idée essentielle\n• Définition importante\n• Question de révision")); }
        let key = api_key()?;
        let model = std::env::var("OPENAI_TRANSLATION_MODEL").unwrap_or_else(|_| "gpt-5.6-sol".into());
        let instruction = match kind {
            "quiz" => "Crée 10 questions à choix multiple avec réponses, sans inventer d'information.",
            "flashcards" => "Crée des cartes mémoire Question/Réponse fidèles au contenu.",
            "revision" => "Crée une fiche de révision structurée avec notions, définitions et exemples.",
            _ => "Rédige un résumé structuré, fidèle et concis, sans inventer d'information.",
        };
        let body = json!({ "model": model, "input": [{ "role": "system", "content": [{ "type": "input_text", "text": instruction }] }, { "role": "user", "content": [{ "type": "input_text", "text": transcript }] }] });
        let value = self.send_with_retry("génération", || Ok(self.client.post("https://api.openai.com/v1/responses").bearer_auth(&key).timeout(IMPORT_TIMEOUT).json(&body))).await?;
        extract_output_text(&value).ok_or_else(|| "Résultat vide".into())
    }
}

fn api_key() -> Result<String, String> {
    std::env::var("OPENAI_API_KEY").or_else(|_| crate::security::get_api_key()).map_err(|_| "Clé API absente de l’application Windows".to_string())
}

fn audio_filename(mime_type: &str) -> &'static str {
    if mime_type.contains("webm") { "segment.webm" }
    else if mime_type.contains("wav") { "segment.wav" }
    else if mime_type.contains("ogg") { "segment.ogg" }
    else if mime_type.contains("mpeg") || mime_type.contains("mp3") { "segment.mp3" }
    else if mime_type.contains("mp4") || mime_type.contains("m4a") { "segment.m4a" }
    else { "segment.audio" }
}

fn tail_chars(text: &str) -> String {
    let count = text.chars().count();
    text.chars().skip(count.saturating_sub(CONTEXT_CHARS)).collect()
}

fn capitalize(text: &str) -> String {
    let mut chars = text.chars();
    chars.next().map(|first| first.to_uppercase().chain(chars).collect()).unwrap_or_default()
}

fn extract_output_text(value: &Value) -> Option<String> {
    if let Some(text) = value.get("output_text").and_then(Value::as_str) { return Some(text.trim().into()); }
    value.get("output")?.as_array()?.iter().flat_map(|item| item.get("content").and_then(Value::as_array).into_iter().flatten()).find_map(|content| content.get("text").and_then(Value::as_str).map(|text| text.trim().to_string()))
}
