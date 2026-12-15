# Référence du code — version 1.25

Référence régénérée depuis les sources par `python scripts/build_documentation.py`. Les signatures Python sont extraites par AST ; TS/Rust sont indexés lexicalement. Les fonctions nommées sont listées ; les gestionnaires anonymes suivent le rôle de leur module. Les numéros servent à retrouver la source dans un éditeur et peuvent changer après modification.

## apps/desktop/src/AcademicFeatures.tsx

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### AcademicFeatures

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 16.

```typescript
export function AcademicFeatures() {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### importFile

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 37.

```typescript
async function importFile(file?:File){
```

Transmet un média importé au backend après conversion en Base64.

### speak

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 43.

```typescript
function speak(){const utterance=new SpeechSynthesisUtterance("Bienvenue dans Polyglot Live Translator. La synthèse vocale est opérationnelle.");utterance.lang="fr-FR";utterance.rate=1;speechSynthesis.cancel();speechS…
```

Démonstration de la synthèse vocale intégrée au système.

### toggleTarget

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 45.

```typescript
function toggleTarget(language:string){setTargets(current=>current.includes(language)?current.filter(item=>item!==language):[...current,language])}
```

Ajoute ou retire une langue de la sélection multiple.

### downloadModel

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 47.

```typescript
function downloadModel(language:string){setMessage(`Téléchargement simulé du modèle ${language}…`);setTimeout(()=>{setOffline(current=>[...new Set([...current,language])]);setMessage(`Modèle ${language} disponible hor…
```

Simule le téléchargement d'un modèle hors ligne pour la présentation académique.

### addTerm

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 49.

```typescript
async function addTerm(){if(!newTerm.source||!newTerm.translation)return;await invoke("upsert_glossary",{entry:newTerm});setGlossary(await invoke("list_glossary"));setNewTerm({source:"",translation:"",domain:"Géomatiq…
```

Enregistre un terme métier dans le glossaire local.

### Panel

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 68.

```typescript
function Panel({title,children}:{title:string;children:ReactNode}){return <div className="panel"><h3>{title}</h3>{children}</div>}
```

Composants visuels simples réutilisés dans les différents onglets.

### Check

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 69.

```typescript
function Check({text}:{text:string}){return <label className="check"><input type="checkbox" defaultChecked/><span>{text}</span></label>}
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### Metric

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 70.

```typescript
function Metric({name,value}:{name:string;value:string}){return <div className="metric"><span>{name}</span><strong>{value}</strong></div>}
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### label

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 72.

```typescript
function label(tab:Tab){return({audio:"Audio avancé",languages:"Langues",voice:"Voix",share:"Partage",transcripts:"Transcriptions",glossary:"Terminologie",account:"Compte",admin:"Administration"})[tab]}
```

Traduit l'identifiant technique d'un onglet en libellé lisible.

### fileToBase64

Source : `apps/desktop/src/AcademicFeatures.tsx`, ligne 74.

```typescript
function fileToBase64(file:File){return new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(",")[1]||"");reader.onerror=()=>reject(reader.error);r…
```

Lit un fichier et retire le préfixe Data URL pour ne conserver que son contenu Base64.

## apps/desktop/src/App.tsx

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### App

Source : `apps/desktop/src/App.tsx`, ligne 17.

```typescript
export function App() {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### storeApiKey

Source : `apps/desktop/src/App.tsx`, ligne 52.

```typescript
async function storeApiKey() {
```

Confie la clé au coffre Windows puis efface sa copie de l'interface.

### toggleDemoMode

Source : `apps/desktop/src/App.tsx`, ligne 58.

```typescript
async function toggleDemoMode() {
```

Bascule entre le service réel et les réponses locales de démonstration.

### toggleCapture

Source : `apps/desktop/src/App.tsx`, ligne 138.

```typescript
async function toggleCapture() {
```

Démarre ou arrête la capture tout en maintenant l'interface cohérente en cas d'erreur.

## apps/desktop/src/Onboarding.tsx

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### Onboarding

Source : `apps/desktop/src/Onboarding.tsx`, ligne 17.

```typescript
export function Onboarding(){
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### finish

Source : `apps/desktop/src/Onboarding.tsx`, ligne 22.

```typescript
function finish(){localStorage.setItem("polyglot-onboarding-complete","1");setOpen(false)}
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src/audio.ts

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

Données, types, composant ou initialisation au niveau du module ; pas de fonction nommée indexée.

## apps/desktop/src/main.tsx

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

Données, types, composant ou initialisation au niveau du module ; pas de fonction nommée indexée.

## apps/desktop/src/subtitle.tsx

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### SubtitleWindow

Source : `apps/desktop/src/subtitle.tsx`, ligne 9.

```typescript
function SubtitleWindow() {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/ai.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### default

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 20.

```rust
fn default() -> Self {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### set_demo_mode

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 32.

```rust
pub fn set_demo_mode(&self, _enabled: bool) { /* Démonstration désactivée. */ }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### demo_mode

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 33.

```rust
pub fn demo_mode(&self) -> bool { false }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### glossary

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 34.

```rust
pub fn glossary(&self) -> Vec<GlossaryEntry> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### upsert_glossary

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 38.

```rust
pub fn upsert_glossary(&self, entry: GlossaryEntry) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### process_audio

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 45.

```rust
pub async fn process_audio(&self, _encoded: &str, _mime_type: &str, _source_language: &str, _target_language: &str) -> Result<(String, String), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### generate_study_aid

Source : `apps/desktop/src-tauri/src/ai.rs`, ligne 49.

```rust
pub async fn generate_study_aid(&self, _transcript: &str, _kind: &str) -> Result<String, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/audio/mod.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### default

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 41.

```rust
fn default() -> Self {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### configure

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 54.

```rust
pub(crate) fn configure(&mut self, sample_rate: u32, channels: u16) {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### extend

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 62.

```rust
pub(crate) fn extend(&mut self, samples: impl IntoIterator<Item = i16>) {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### take_wav

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 66.

```rust
fn take_wav(&mut self) -> Option<Vec<u8>> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### start

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 87.

```rust
pub fn start(&self, source: CaptureSource) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### stop

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 113.

```rust
pub fn stop(&self) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### meter

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 122.

```rust
pub fn meter(&self) -> AudioMeter {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### take_wav_segment

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 126.

```rust
pub fn take_wav_segment(&self) -> Result<Option<Vec<u8>>, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### encode_pcm16_wav

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 131.

```rust
fn encode_pcm16_wav(samples: &[i16], sample_rate: u32, channels: u16) -> Vec<u8> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### list_devices

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 152.

```rust
pub fn list_devices() -> Result<Vec<AudioDevice>, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### update_meter

Source : `apps/desktop/src-tauri/src/audio/mod.rs`, ligne 162.

```rust
pub(crate) fn update_meter(meter: &Arc<Mutex<AudioMeter>>, level: f32, peak: f32, started: Instant) {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/audio/windows_capture.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### initialize_com

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 15.

```rust
fn initialize_com() -> Result<ComGuard, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### enumerator

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 21.

```rust
fn enumerator() -> Result<IMMDeviceEnumerator, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### default_device

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 26.

```rust
fn default_device(source: CaptureSource) -> Result<IMMDevice, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### default_devices

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 32.

```rust
pub fn default_devices() -> Result<Vec<AudioDevice>, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### capture_default

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 42.

```rust
pub fn capture_default(
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### to_pcm16

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 96.

```rust
fn to_pcm16(bytes: &[u8], bits: u16) -> Vec<i16> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### calculate_level

Source : `apps/desktop/src-tauri/src/audio/windows_capture.rs`, ligne 107.

```rust
fn calculate_level(samples: &[i16]) -> (f32, f32) {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/lib.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### create_pairing_code

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 18.

```rust
fn create_pairing_code() -> String {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### get_pairing_code

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 23.

```rust
fn get_pairing_code(pairing: tauri::State<'_, PairingState>) -> String { pairing.code() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### get_browser_capture_status

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 26.

```rust
fn get_browser_capture_status(pairing: tauri::State<'_, PairingState>) -> BrowserCaptureStatus { pairing.status() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### list_glossary

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 29.

```rust
fn list_glossary(pipeline: tauri::State<'_, AiPipeline>) -> Vec<GlossaryEntry> { pipeline.glossary() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### upsert_glossary

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 32.

```rust
fn upsert_glossary(entry: GlossaryEntry, pipeline: tauri::State<'_, AiPipeline>) -> Result<(), String> { pipeline.upsert_glossary(entry) }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### set_demo_mode

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 35.

```rust
fn set_demo_mode(enabled: bool, pipeline: tauri::State<'_, AiPipeline>) { pipeline.set_demo_mode(enabled); }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### get_demo_mode

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 38.

```rust
fn get_demo_mode(pipeline: tauri::State<'_, AiPipeline>) -> bool { pipeline.demo_mode() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### open_subtitle_window

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 41.

```rust
fn open_subtitle_window(app: tauri::AppHandle) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### save_api_key

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 51.

```rust
fn save_api_key(value: String) -> Result<(), String> { security::save_api_key(&value) }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### delete_api_key

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 54.

```rust
fn delete_api_key() -> Result<(), String> { security::delete_api_key() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### has_api_key

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 57.

```rust
fn has_api_key() -> bool { security::has_api_key() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### list_sessions

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 60.

```rust
fn list_sessions(store: tauri::State<'_, SessionStore>) -> Result<Vec<SessionSummary>, String> { store.sessions() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### get_session_segments

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 63.

```rust
fn get_session_segments(session_id: i64, store: tauri::State<'_, SessionStore>) -> Result<Vec<TranscriptSegment>, String> { store.segments(session_id) }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### export_session

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 66.

```rust
fn export_session(session_id: i64, format: String, output_path: String, store: tauri::State<'_, SessionStore>) -> Result<(), String> { store.export(session_id, &format, &PathBuf::from(output_path)) }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### generate_study_aid

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 69.

```rust
async fn generate_study_aid(session_id: i64, kind: String, store: tauri::State<'_, SessionStore>, pipeline: tauri::State<'_, AiPipeline>) -> Result<String, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### process_imported_media

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 76.

```rust
async fn process_imported_media(data: String, mime_type: String, source_language: String, target_language: String, pipeline: tauri::State<'_, AiPipeline>) -> Result<serde_json::Value, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### list_audio_devices

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 82.

```rust
fn list_audio_devices() -> Result<Vec<AudioDevice>, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### start_audio_capture

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 87.

```rust
fn start_audio_capture(
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### stop_audio_capture

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 95.

```rust
fn stop_audio_capture(engine: tauri::State<'_, AudioEngine>) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### get_audio_meter

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 100.

```rust
fn get_audio_meter(engine: tauri::State<'_, AudioEngine>) -> AudioMeter {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### process_live_audio

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 115.

```rust
async fn process_live_audio(
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### run

Source : `apps/desktop/src-tauri/src/lib.rs`, ligne 143.

```rust
pub fn run() {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/local_api.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### default

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 27.

```rust
fn default() -> Self {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### with_pipeline

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 55.

```rust
pub fn with_pipeline(mut self, pipeline: AiPipeline) -> Self { self.pipeline = Some(pipeline); self }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### with_store

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 56.

```rust
pub fn with_store(mut self, store: SessionStore) -> Self { self.store = Some(store); self }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### code

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 57.

```rust
pub fn code(&self) -> String {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### status

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 60.

```rust
pub fn status(&self) -> BrowserCaptureStatus {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### run

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 66.

```rust
pub async fn run(state: PairingState) {
```

Écoute uniquement l'adresse locale afin de ne jamais exposer le service sur Internet.

### handle_connection

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 89.

```rust
async fn handle_connection(stream: TcpStream, state: PairingState) -> Result<(), String> {
```

Traite une connexion, vérifie son association puis distribue ses messages JSON.

### validate_token

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 156.

```rust
fn validate_token(state: &PairingState, value: &Value) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### send_json

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 161.

```rust
async fn send_json(socket: &mut WebSocketStream<TcpStream>, value: Value) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### now_seconds

Source : `apps/desktop/src-tauri/src/local_api.rs`, ligne 165.

```rust
fn now_seconds() -> u64 {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/main.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### main

Source : `apps/desktop/src-tauri/src/main.rs`, ligne 2.

```rust
fn main() { polyglot_live_translator_lib::run() }
```

Point d'entrée natif minimal : toute la configuration réside dans la bibliothèque.

## apps/desktop/src-tauri/src/security.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### entry

Source : `apps/desktop/src-tauri/src/security.rs`, ligne 5.

```rust
fn entry() -> Result<keyring::Entry, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### save_api_key

Source : `apps/desktop/src-tauri/src/security.rs`, ligne 10.

```rust
pub fn save_api_key(value: &str) -> Result<(), String> {
```

Enregistre une clé non vide sans l'écrire dans les fichiers du projet.

### get_api_key

Source : `apps/desktop/src-tauri/src/security.rs`, ligne 15.

```rust
pub fn get_api_key() -> Result<String, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### delete_api_key

Source : `apps/desktop/src-tauri/src/security.rs`, ligne 19.

```rust
pub fn delete_api_key() -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### has_api_key

Source : `apps/desktop/src-tauri/src/security.rs`, ligne 23.

```rust
pub fn has_api_key() -> bool { get_api_key().is_ok() || std::env::var("OPENAI_API_KEY").is_ok() }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/desktop/src-tauri/src/storage.rs

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

### open

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 40.

```rust
pub fn open(path: &Path) -> Result<Self, String> {
```

Ouvre la base et crée automatiquement les tables et index manquants.

### start

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 53.

```rust
pub fn start(&self, source: &str, target: &str) -> Result<i64, String> {
```

Crée une nouvelle session et la marque comme session active.

### add_segment

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 64.

```rust
pub fn add_segment(&self, sequence: i64, original: &str, translation: &str, source: &str, target: &str) -> Result<(), String> {
```

Ajoute un couple texte original/traduction à la session active.

### stop

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 74.

```rust
pub fn stop(&self) { if let Ok(mut active) = self.active_session.lock() { *active = None; } }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### sessions

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 77.

```rust
pub fn sessions(&self) -> Result<Vec<SessionSummary>, String> {
```

Retourne l'historique résumé, du plus récent au plus ancien.

### segments

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 97.

```rust
pub fn segments(&self, session_id: i64) -> Result<Vec<TranscriptSegment>, String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### export

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 116.

```rust
pub fn export(&self, session_id: i64, format: &str, path: &Path) -> Result<(), String> {
```

Exporte une session dans le format choisi par l'utilisateur.

### now_ms

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 133.

```rust
fn now_ms() -> i64 { SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_millis() as i64 }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### srt_time

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 134.

```rust
fn srt_time(seconds: u64) -> String { format!("{:02}:{:02}:{:02},000", seconds/3600, (seconds%3600)/60, seconds%60) }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### vtt_time

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 135.

```rust
fn vtt_time(seconds: u64) -> String { format!("{:02}:{:02}:{:02}.000", seconds/3600, (seconds%3600)/60, seconds%60) }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### export_docx

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 137.

```rust
fn export_docx(path: &Path, segments: &[TranscriptSegment]) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### export_pdf

Source : `apps/desktop/src-tauri/src/storage.rs`, ligne 148.

```rust
fn export_pdf(path: &Path, segments: &[TranscriptSegment]) -> Result<(), String> {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/extension/src/background.ts

Coordination des messages, onglets, réglages, diagnostic et sessions exclusives.

### applyOriginalAudio

Source : `apps/extension/src/background.ts`, ligne 11.

```typescript
async function applyOriginalAudio(active: ActiveCapture) {
```

Applique la coupure de restitution sans couper le flux capturé ; conserve le silence initial de l’onglet.

### restoreOriginalAudio

Source : `apps/extension/src/background.ts`, ligne 21.

```typescript
async function restoreOriginalAudio(active?: ActiveCapture) {
```

Rétablit l’état sonore initial de l’onglet à l’arrêt ou après une erreur.

### activeCapture

Source : `apps/extension/src/background.ts`, ligne 28.

```typescript
async function activeCapture(): Promise<ActiveCapture | undefined> {
```

Lit la session vidéo active dans le stockage temporaire de l’extension.

### ensureOffscreenDocument

Source : `apps/extension/src/background.ts`, ligne 33.

```typescript
async function ensureOffscreenDocument() {
```

Crée le document invisible seulement s'il n'existe pas déjà.

### createOffscreenDocument

Source : `apps/extension/src/background.ts`, ligne 40.

```typescript
async function createOffscreenDocument() {
```

Mutualise la création entre la sonde du panneau et un clic Démarrer rapide.

### ensureContent

Source : `apps/extension/src/background.ts`, ligne 57.

```typescript
async function ensureContent(tabId: number) {
```

Vérifie le script de sous-titres dans la page et l’injecte si nécessaire sur une page autorisée.

### closePageTab

Source : `apps/extension/src/background.ts`, ligne 324.

```typescript
async function closePageTab(tabId: number) {
```

Libère la session de page locale quand son onglet est fermé ou change de document.

## apps/extension/src/builtin_terms.ts

Termes IA intégrés pour les langues classiques ; données uniquement.

Données, types, composant ou initialisation au niveau du module ; pas de fonction nommée indexée.

## apps/extension/src/connection.ts

Sonde locale sans capture ni association exclusive.

### diagnoseEngine

Source : `apps/extension/src/connection.ts`, ligne 2.

```typescript
export function diagnoseEngine(): Promise<{ok: boolean; message: string; version?: string; busy?: boolean}> {
```

Sonde sans capture : ne prend pas la session exclusive du moteur.

## apps/extension/src/content.ts

Fenêtre de sous-titres, historique, corrections, document, étude, exports et observation des pistes.

### saveArchive

Source : `apps/extension/src/content.ts`, ligne 30.

```typescript
function saveArchive() {
```

Sauvegarde les seuls passages finaux et les retouches dans la dernière session locale, avec écritures regroupées.

### ensureOverlay

Source : `apps/extension/src/content.ts`, ligne 47.

```typescript
function ensureOverlay() {
```

Construit la fenêtre de sous-titres dans un shadow DOM et installe ses commandes.

### applyOverlaySize

Source : `apps/extension/src/content.ts`, ligne 222.

```typescript
function applyOverlaySize(requestedWidth: number, requestedHeight: number) {
```

Borne la taille de la fenêtre à l’espace disponible et mémorise le choix.

### setNotice

Source : `apps/extension/src/content.ts`, ligne 244.

```typescript
function setNotice(text: string) { if (root) root.querySelector<HTMLElement>('.notice')!.textContent = text; }
```

Affiche un avis dans la fenêtre de traduction sans interpréter de HTML.

### displayedHistory

Source : `apps/extension/src/content.ts`, ligne 247.

```typescript
function displayedHistory() { return finalOnly ? transcriptHistory.filter(item => item.final) : transcriptHistory; }
```

Retourne les lignes visibles selon le choix entre lecture finale et progressive.

### renderHistory

Source : `apps/extension/src/content.ts`, ligne 250.

```typescript
function renderHistory() {
```

Met à jour les lignes de l’historique en préservant défilement et correction ouverte.

### updateHistoryControls

Source : `apps/extension/src/content.ts`, ligne 315.

```typescript
function updateHistoryControls() {
```

Actualise les commandes de pagination et de retour à la lecture en direct.

### makeDraggable

Source : `apps/extension/src/content.ts`, ligne 328.

```typescript
function makeDraggable(element: HTMLElement, handle: HTMLElement) {
```

Permet de déplacer la fenêtre depuis sa poignée sans bloquer les contrôles internes.

### renderOriginal

Source : `apps/extension/src/content.ts`, ligne 418.

```typescript
function renderOriginal(element: HTMLElement, item: TranscriptRow) {
```

Affiche le texte source et marque les mots de reconnaissance incertains.

### openCorrection

Source : `apps/extension/src/content.ts`, ligne 427.

```typescript
function openCorrection(row: HTMLElement, item: TranscriptRow) {
```

Ouvre l’éditeur d’une phrase finale et permet de mémoriser une correction locale.

### srtTime

Source : `apps/extension/src/content.ts`, ligne 451.

```typescript
function srtTime(seconds: number) {
```

Convertit un nombre de secondes en horodatage SRT avec millisecondes.

### clearStudy

Source : `apps/extension/src/content.ts`, ligne 456.

```typescript
function clearStudy() {
```

Efface les résumés et questions après une modification du texte utilisé.

### buildStudy

Source : `apps/extension/src/content.ts`, ligne 462.

```typescript
function buildStudy(kind: string) {
```

Prépare le texte relu et calcule les outils d’étude extractifs locaux.

### renderDocument

Source : `apps/extension/src/content.ts`, ligne 495.

```typescript
function renderDocument() {
```

Affiche le document complet et les retouches de la session.

### downloadText

Source : `apps/extension/src/content.ts`, ligne 511.

```typescript
function downloadText(text: string, extension: string, label: string) {
```

Crée un téléchargement local de texte puis libère son URL temporaire.

### exportDocument

Source : `apps/extension/src/content.ts`, ligne 517.

```typescript
function exportDocument() {
```

Exporte le document relu dans le format choisi.

### setDocumentNotice

Source : `apps/extension/src/content.ts`, ligne 529.

```typescript
function setDocumentNotice(text: string) {
```

Affiche l’état d’une action sur le document complet.

### exportTranscript

Source : `apps/extension/src/content.ts`, ligne 534.

```typescript
function exportTranscript(format: string) {
```

Exporte les phrases finalisées en TXT ou SRT avec leurs temps disponibles.

### accessibleCaptions

Source : `apps/extension/src/content.ts`, ligne 546.

```typescript
function accessibleCaptions(source: string) {
```

Cherche une piste textuelle accessible correspondant à la langue choisie.

### startCaptions

Source : `apps/extension/src/content.ts`, ligne 558.

```typescript
function startCaptions(source: string): {ok: boolean; error?: string} {
```

Observe les sous-titres du lecteur et transmet les nouveaux passages sans capturer le microphone.

## apps/extension/src/offscreen.ts

Capture du son de l’onglet, fichiers WebM, WebSocket, arrêt et lecture WAV.

### stopVoice

Source : `apps/extension/src/offscreen.ts`, ligne 31.

```typescript
function stopVoice() {
```

Arrête le WAV Piper, libère son URL temporaire et termine les demandes vocales en attente.

### receiveVoice

Source : `apps/extension/src/offscreen.ts`, ligne 38.

```typescript
function receiveVoice(response: {id: number; audio?: string; error?: string}) {
```

Joue la réponse WAV locale et répond après lecture, erreur ou annulation.

### start

Source : `apps/extension/src/offscreen.ts`, ligne 114.

```typescript
async function start(message: { streamId: string; tabId: number; settings: Record<string, string | boolean> }) {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### beginSegment

Source : `apps/extension/src/offscreen.ts`, ligne 192.

```typescript
function beginSegment(run: number) {
```

Un nouveau MediaRecorder par segment conserve l’en-tête WebM de chaque fichier.

### watchForReply

Source : `apps/extension/src/offscreen.ts`, ligne 219.

```typescript
function watchForReply(run: number) {
```

Surveille le délai sans acquittement d’un segment pour signaler un moteur bloqué.

### drainOverload

Source : `apps/extension/src/offscreen.ts`, ligne 224.

```typescript
function drainOverload(detail: string) {
```

Arrête la collecte en surcharge et attend la finalisation des segments déjà reçus.

### finishStop

Source : `apps/extension/src/offscreen.ts`, ligne 239.

```typescript
function finishStop(drainTimeout = 15000): Promise<void> {
```

Arrête immédiatement la collecte, puis laisse le moteur stabiliser le texte déjà capturé. Aucune nouvelle voix n'est lancée pendant cette finalisation.

### stop

Source : `apps/extension/src/offscreen.ts`, ligne 269.

```typescript
function stop(notify = true) {
```

Ferme immédiatement flux, socket, temporisateurs et contexte audio ; invalide les réponses anciennes.

### fail

Source : `apps/extension/src/offscreen.ts`, ligne 284.

```typescript
function fail(text: string) {
```

Publie une erreur de capture avec l’onglet concerné et nettoie les ressources.

### blobToBase64

Source : `apps/extension/src/offscreen.ts`, ligne 291.

```typescript
function blobToBase64(blob: Blob) {
```

Encode un fichier audio en base64 pour le transport JSON local.

### report

Source : `apps/extension/src/offscreen.ts`, ligne 301.

```typescript
function report(text: string) {
```

Transmet un état du moteur à la fenêtre de traduction de l’onglet actif.

## apps/extension/src/output.ts

Choix texte/voix, file vocale et livraison des mises à jour.

### outputMode

Source : `apps/extension/src/output.ts`, ligne 4.

```typescript
export function outputMode(value: unknown): OutputMode {
```

Normalise le choix de sortie et conserve les sous-titres pour les anciennes valeurs inconnues.

### stopSpeech

Source : `apps/extension/src/output.ts`, ligne 16.

```typescript
export function stopSpeech() {
```

Interrompt la lecture vocale en cours et invalide les anciennes demandes.

### deliverTranslation

Source : `apps/extension/src/output.ts`, ligne 26.

```typescript
export function deliverTranslation(tabId: number, mode: OutputMode, language: string, original: string, translation: string, update?: SubtitleUpdate, allowSpeech = true, settings: VoiceSettings = {}) {
```

Livre une mise à jour de sous-titre et lit uniquement les passages finaux selon le mode choisi.

## apps/extension/src/page.ts

Parcours et traduction des nœuds textuels, exclusion des champs/code et restauration de l’original.

### show

Source : `apps/extension/src/page.ts`, ligne 12.

```typescript
function show(text: string) { host.style.display = ""; if (!host.isConnected) document.documentElement.append(host); status.textContent = text; }
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### restore

Source : `apps/extension/src/page.ts`, ligne 14.

```typescript
function restore() {
```

Arrête la traduction et restaure les nœuds originaux encore présents et non modifiés par le site.

### texts

Source : `apps/extension/src/page.ts`, ligne 23.

```typescript
function texts() {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### translate

Source : `apps/extension/src/page.ts`, ligne 40.

```typescript
async function translate(nextLanguageKey = "") {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

## apps/extension/src/page_client.ts

Socket de traduction de page, requêtes successives, propriété par onglet et délais.

### pageOwner

Source : `apps/extension/src/page_client.ts`, ligne 7.

```typescript
export function pageOwner() { return owner; }
```

Identifiant de l'onglet réellement connecté, pour purger un état périmé.

### closePage

Source : `apps/extension/src/page_client.ts`, ligne 11.

```typescript
function closePage() {
```

Ferme la session de page, rejette les requêtes restantes et informe le service worker.

### exchange

Source : `apps/extension/src/page_client.ts`, ligne 20.

```typescript
function exchange(message: object, match: (value: any) => boolean): Promise<any> {
```

Envoie une requête de page et attend uniquement sa réponse corrélée, avec délai limite.

### startPage

Source : `apps/extension/src/page_client.ts`, ligne 29.

```typescript
async function startPage(tabId: number, settings: Record<string, unknown>) {
```

Associe le client au moteur compatible puis ouvre une session de traduction de page.

## apps/extension/src/popup.ts

Actions du panneau utilisateur, persistance et éditeur de glossaire.

### checkConnection

Source : `apps/extension/src/popup.ts`, ligne 28.

```typescript
async function checkConnection() {
```

Point d’entrée du module décrit ci-dessus ; consultez la source pour ses paramètres et appels.

### updateButton

Source : `apps/extension/src/popup.ts`, ligne 41.

```typescript
function updateButton() {
```

Aligne les boutons et champs de préférences sur l’état réel de la capture.

### restore

Source : `apps/extension/src/popup.ts`, ligne 55.

```typescript
async function restore() {
```

Recharge les réglages et l’état de session pour présenter un panneau cohérent à sa réouverture.

### renderCorrections

Source : `apps/extension/src/popup.ts`, ligne 140.

```typescript
function renderCorrections(items: {original: string; translation: string; source: string; target: string}[]) {
```

Affiche la liste des corrections personnelles enregistrées et leur nombre.

### showState

Source : `apps/extension/src/popup.ts`, ligne 160.

```typescript
function showState(text: string, error = false) { state.textContent = text; state.classList.toggle("error", error); }
```

Affiche un message lisible et son état erreur dans le panneau de l’extension.

### parsedTerms

Source : `apps/extension/src/popup.ts`, ligne 176.

```typescript
function parsedTerms() {
```

Valide les données JSON du glossaire avant import, ajout, export ou enregistrement.

### advancedSettings

Source : `apps/extension/src/popup.ts`, ligne 191.

```typescript
function advancedSettings() {
```

Construit les options avancées et refuse les alias Ollama cloud dans ce mode local.

### refreshTermCount

Source : `apps/extension/src/popup.ts`, ligne 218.

```typescript
function refreshTermCount() {
```

Actualise le nombre de termes ou signale un glossaire invalide.

## apps/extension/src/study.ts

Résumé et quiz extractifs, calculés uniquement à partir du texte fourni.

### generateStudyAid

Source : `apps/extension/src/study.ts`, ligne 19.

```typescript
export function generateStudyAid(text: string): StudyAid {
```

Extrait un résumé et des questions du texte fourni ; ne fabrique pas de connaissances absentes.

## apps/local-engine/african_translation.py

Routes NLLB/baoulé, pivot français et contrôle de mémoire.

### translation_route

Source : `apps/local-engine/african_translation.py`, ligne 19.

```python
translation_route(source, target)
```

Détermine les étapes Argos et NLLB, avec pivot français lorsque nécessaire pour le baoulé.

### AfricanTranslator.__init__

Source : `apps/local-engine/african_translation.py`, ligne 31.

```python
__init__(self, root)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### AfricanTranslator.require_pair

Source : `apps/local-engine/african_translation.py`, ligne 37.

```python
require_pair(self, source, target)
```

Vérifie les modèles africains requis par une route avant d’accepter la session.

### AfricanTranslator.load

Source : `apps/local-engine/african_translation.py`, ligne 49.

```python
load(self, name)
```

Charge un modèle africain CTranslate2 local après le contrôle de mémoire disponible.

### AfricanTranslator.direct

Source : `apps/local-engine/african_translation.py`, ligne 70.

```python
direct(self, text, name, source, target)
```

Tokenise un passage, traduit avec le modèle africain indiqué et décode sa sortie dans la langue cible.

### AfricanTranslator.translate

Source : `apps/local-engine/african_translation.py`, ligne 98.

```python
translate(self, text, source, target, classic)
```

Exécute la route de traduction africaine complète, avec le traducteur classique fourni pour les étapes Argos.

### AfricanTranslation.__init__

Source : `apps/local-engine/african_translation.py`, ligne 107.

```python
__init__(self, manager, source, target, classic)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### AfricanTranslation.hypotheses

Source : `apps/local-engine/african_translation.py`, ligne 110.

```python
hypotheses(self, text, num_hypotheses=1)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/ai_experts.py

Appels bornés à Ollama local et validation du résultat avant repli classique.

### local_request

Source : `apps/local-engine/ai_experts.py`, ligne 17.

```python
local_request(path, payload=None, timeout=8)
```

Effectue une requête HTTP bornée vers Ollama sur localhost uniquement.

### choose_installed_model

Source : `apps/local-engine/ai_experts.py`, ligne 37.

```python
choose_installed_model(models, available)
```

Choisit un modèle Ollama déjà présent et adapté à la mémoire disponible, sans téléchargement.

### LocalExpert.__init__

Source : `apps/local-engine/ai_experts.py`, ligne 50.

```python
__init__(self, preferences)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalExpert.translate

Source : `apps/local-engine/ai_experts.py`, ligne 57.

```python
translate(self, text, source, target, domain, terms, history)
```

Applique l’expert Ollama au texte avec domaine, glossaire et contexte ; refuse les sorties invalides et retourne None pour le repli classique.

### LocalExpert.translate.request

Source : `apps/local-engine/ai_experts.py`, ligne 62.

```python
request(path, payload=None)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/auto_start.py

Raccourcis Windows et démarrage automatique du compte utilisateur.

### ps_quote

Source : `apps/local-engine/auto_start.py`, ligne 10.

```python
ps_quote(value)
```

Protège une valeur littérale dans une commande PowerShell, y compris les apostrophes du chemin.

### create_shortcut

Source : `apps/local-engine/auto_start.py`, ligne 15.

```python
create_shortcut(link, pythonw, root, precision=False, light=False)
```

Crée un raccourci Windows vers le lanceur local, avec chemins correctement protégés et options de profil.

### shortcut_path

Source : `apps/local-engine/auto_start.py`, ligne 29.

```python
shortcut_path()
```

Retourne l’emplacement du raccourci Polyglot dans le démarrage du compte Windows courant.

### install

Source : `apps/local-engine/auto_start.py`, ligne 34.

```python
install(precision=False)
```

Active le démarrage du moteur pour le compte Windows en utilisant l’environnement réellement installé.

### main

Source : `apps/local-engine/auto_start.py`, ligne 53.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/benchmark.py

Mesure de transcription contre une référence humaine sur un vrai extrait audio.

### word_error_rate

Source : `apps/local-engine/benchmark.py`, ligne 11.

```python
word_error_rate(reference, actual)
```

Calcule le taux d’erreur de mots d’une transcription contre une référence humaine.

### main

Source : `apps/local-engine/benchmark.py`, ligne 26.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/caption_buffer.py

Accumulation de sous-titres accessibles, révisions et frontières de phrase.

### CaptionBuffer.__init__

Source : `apps/local-engine/caption_buffer.py`, ligne 7.

```python
__init__(self, translate, translate_final=None, reset_context=None, translate_drafts=True)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### CaptionBuffer.result

Source : `apps/local-engine/caption_buffer.py`, ligne 15.

```python
result(self, final, bounded=False)
```

Construit une mise à jour de sous-titre avec identifiant, révision, état final, langues et repères temporels.

### CaptionBuffer.finish

Source : `apps/local-engine/caption_buffer.py`, ligne 31.

```python
finish(self)
```

Finalise le dernier passage en attente lors de l’arrêt, sans inventer de texte absent.

### CaptionBuffer.flush_expired

Source : `apps/local-engine/caption_buffer.py`, ligne 39.

```python
flush_expired(self, position)
```

Finalise une phrase de sous-titres après le délai de pause observé dans le lecteur vidéo.

### CaptionBuffer.process

Source : `apps/local-engine/caption_buffer.py`, ligne 46.

```python
process(self, text, language, target, start, end)
```

Assemble les révisions de sous-titres accessibles avec leurs temps et finalise les phrases aux frontières reconnues.

## apps/local-engine/contextual_translation.py

Utilisation bornée des passages précédents par le traducteur classique.

### contextual_translation

Source : `apps/local-engine/contextual_translation.py`, ligne 9.

```python
contextual_translation(translation, text, history, budget=0.8)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### contextual_translation.keep_going

Source : `apps/local-engine/contextual_translation.py`, ligne 32.

```python
keep_going(_step)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/diagnostic_espace.py

Mesure des tailles de dossiers, sans suppression automatique.

### linked

Source : `apps/local-engine/diagnostic_espace.py`, ligne 8.

```python
linked(path)
```

Détecte les liens et points de jonction à ne pas parcourir dans un diagnostic disque.

### measure

Source : `apps/local-engine/diagnostic_espace.py`, ligne 17.

```python
measure(path)
```

Mesure la taille d’un dossier sans suivre les liens et sans supprimer de fichier.

### measure.onerror

Source : `apps/local-engine/diagnostic_espace.py`, ligne 22.

```python
onerror(_error)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### collect

Source : `apps/local-engine/diagnostic_espace.py`, ligne 39.

```python
collect(root)
```

Collecte séparément les tailles des environnements, modèles, journaux et autres fichiers du dossier moteur.

### format_report

Source : `apps/local-engine/diagnostic_espace.py`, ligne 57.

```python
format_report(report)
```

Transforme les mesures disque en explications lisibles et en actions prudentes.

### format_report.mib

Source : `apps/local-engine/diagnostic_espace.py`, ligne 59.

```python
mib(item)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main

Source : `apps/local-engine/diagnostic_espace.py`, ligne 74.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/engine.py

Reconnaissance audio, construction des phrases et traduction contextualisée. Voir aussi les préférences et les routes de langues.

### recognition_tokens

Source : `apps/local-engine/engine.py`, ligne 24.

```python
recognition_tokens(text)
```

Découpe le texte en unités comparables, y compris les caractères chinois, pour suivre les révisions audio.

### translation_input

Source : `apps/local-engine/engine.py`, ligne 31.

```python
translation_input(text, language, domain)
```

Précise le sens de certains mots dans le domaine choisi avant traduction, sans modifier la transcription affichée.

### stable_passage_boundary

Source : `apps/local-engine/engine.py`, ligne 42.

```python
stable_passage_boundary(prefix, previous, following, language)
```

Frontière courte et prudente, pas un analyseur sémantique.

Une virgule/point-virgule doit se répéter dans deux reconnaissances,
avec assez de mots avant et après. Les introductions subordonnées et
les énumérations numériques restent dans la fenêtre de reconnaissance.

### LocalSentenceSplitter.__init__

Source : `apps/local-engine/engine.py`, ligne 77.

```python
__init__(self, pkg)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalSentenceSplitter.split_sentences

Source : `apps/local-engine/engine.py`, ligne 80.

```python
split_sentences(self, text)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### configure_local_translation

Source : `apps/local-engine/engine.py`, ligne 84.

```python
configure_local_translation(module)
```

Configure le découpage local Argos pour éviter un téléchargement implicite de Stanza.

### LocalEngine.__init__

Source : `apps/local-engine/engine.py`, ligne 95.

```python
__init__(self)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalEngine.ensure_audio_ready

Source : `apps/local-engine/engine.py`, ligne 122.

```python
ensure_audio_ready(self)
```

Charge Whisper une seule fois, à la première demande audio.

Appelé dans le travailleur ordonné du serveur, hors de sa boucle réseau.
Les pages et pistes de sous-titres n'ont pas besoin de ce modèle.

### LocalEngine.configure_session

Source : `apps/local-engine/engine.py`, ligne 143.

```python
configure_session(self, options)
```

Valide les préférences puis initialise vocabulaire, corrections, glossaire, expert et contexte de cette session.

### LocalEngine.reset_session

Source : `apps/local-engine/engine.py`, ligne 157.

```python
reset_session(self)
```

Réinitialise fenêtres audio, horodatages, identifiants et cache pour une nouvelle capture.

### LocalEngine.require_languages

Source : `apps/local-engine/engine.py`, ligne 176.

```python
require_languages(self, source, target)
```

Vérifie que la paire demandée possède une route locale ; signale un modèle manquant avant de traduire.

### LocalEngine.translate_text

Source : `apps/local-engine/engine.py`, ligne 194.

```python
translate_text(self, text, language, target, final=False)
```

Traduit un passage : correction personnelle prioritaire, puis expert facultatif ou moteur classique avec glossaire et contexte.

### LocalEngine.translate_text.classic

Source : `apps/local-engine/engine.py`, ligne 209.

```python
classic(value, a, b)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalEngine.translate_text.plain

Source : `apps/local-engine/engine.py`, ligne 220.

```python
plain(value)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalEngine.cache_translation

Source : `apps/local-engine/engine.py`, ligne 258.

```python
cache_translation(self, key, value)
```

Mémorise une traduction dans un cache borné et ajoute les avis heuristiques de relecture pour les passages finaux.

### LocalEngine.take_notices

Source : `apps/local-engine/engine.py`, ligne 273.

```python
take_notices(self)
```

Retourne les avis de traduction accumulés et vide leur file pour éviter de les afficher deux fois.

### LocalEngine.reset_translation_context

Source : `apps/local-engine/engine.py`, ligne 278.

```python
reset_translation_context(self)
```

Efface les deux passages précédents et la paire de langues courante.

### LocalEngine.remember_translation

Source : `apps/local-engine/engine.py`, ligne 283.

```python
remember_translation(self, original, translated, language, target, bounded, uncertain=())
```

Conserve au plus deux passages complets et fiables comme contexte ; ignore les fragments incertains ou forcés.

### LocalEngine.translate_final_caption

Source : `apps/local-engine/engine.py`, ligne 295.

```python
translate_final_caption(self, text, language, target, bounded)
```

Traduit un passage final puis enregistre son contexte pour le passage suivant.

### LocalEngine.result

Source : `apps/local-engine/engine.py`, ligne 301.

```python
result(self, original, language, target, final, bounded=False)
```

Construit une mise à jour de sous-titre avec identifiant, révision, état final, langues et repères temporels.

### LocalEngine.advance

Source : `apps/local-engine/engine.py`, ligne 317.

```python
advance(self, original)
```

Avance le contexte de reconnaissance et efface le passage audio déjà finalisé.

### LocalEngine.process

Source : `apps/local-engine/engine.py`, ligne 325.

```python
process(self, audio: bytes, source: str, target: str)
```

Réévalue une fenêtre audio courte ; les mises à jour partagent un ID.

### LocalEngine.finish

Source : `apps/local-engine/engine.py`, ligne 434.

```python
finish(self, target)
```

Stabilise la dernière proposition disponible à l'arrêt explicite.

## apps/local-engine/install_african_models.py

Téléchargement/conversion facultatifs des modèles africains avec contrôles RAM/disque.

### install

Source : `apps/local-engine/install_african_models.py`, ligne 16.

```python
install(name, root=ROOT / 'models' / 'african')
```

Télécharge puis convertit le modèle africain demandé après vérification de RAM et disque ; écrit les fichiers dans models/african.

### main

Source : `apps/local-engine/install_african_models.py`, ligne 73.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/install_models.py

Téléchargement initial des modèles Whisper/Argos et contrôle des routes installées.

### install_translation_models

Source : `apps/local-engine/install_models.py`, ligne 8.

```python
install_translation_models(packages)
```

Télécharge uniquement les paires Argos manquantes et conserve les paquets déjà installés.

### main

Source : `apps/local-engine/install_models.py`, ligne 23.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/install_precision.py

Installation facultative du modèle Whisper small.

### main

Source : `apps/local-engine/install_precision.py`, ligne 5.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/install_voice.py

Installation facultative de Piper et d’une voix sélectionnée.

### main

Source : `apps/local-engine/install_voice.py`, ligne 14.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/languages.py

Codes de langues, paires de modèles et textes de contrôle. Constantes uniquement.

Données, types, composant ou initialisation au niveau du module ; pas de fonction nommée indexée.

## apps/local-engine/launcher.py

Exécution cachée sous Windows avec journal rotatif et remontée visible des échecs.

### LogStream.isatty

Source : `apps/local-engine/launcher.py`, ligne 14.

```python
isatty(self)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LogStream.__init__

Source : `apps/local-engine/launcher.py`, ligne 15.

```python
__init__(self, logger)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LogStream.write

Source : `apps/local-engine/launcher.py`, ligne 16.

```python
write(self, text)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LogStream.flush

Source : `apps/local-engine/launcher.py`, ligne 23.

```python
flush(self)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### show_startup_error

Source : `apps/local-engine/launcher.py`, ligne 26.

```python
show_startup_error(detail)
```

Présente un échec du lancement caché sur Windows, sans bloquer les tests.

### run

Source : `apps/local-engine/launcher.py`, ligne 34.

```python
run()
```

Configure le journal rotatif du lancement en arrière-plan et exécute le serveur local.

## apps/local-engine/local_translate.py

Contrat Argos exécuté directement par CTranslate2, sans charger Stanza/spaCy/PyTorch.

### DirectTranslation.__init__

Source : `apps/local-engine/local_translate.py`, ligne 18.

```python
__init__(self, pkg, settings, translator_factory)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### DirectTranslation.translate

Source : `apps/local-engine/local_translate.py`, ligne 24.

```python
translate(self, text)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### DirectTranslation.hypotheses

Source : `apps/local-engine/local_translate.py`, ligne 27.

```python
hypotheses(self, text, num_hypotheses=1)
```

Produit les hypothèses de traduction locale et leurs scores en respectant le contrat attendu par le moteur.

### IdentityTranslation.translate

Source : `apps/local-engine/local_translate.py`, ligne 60.

```python
translate(self, text)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### IdentityTranslation.hypotheses

Source : `apps/local-engine/local_translate.py`, ligne 61.

```python
hypotheses(self, text, num_hypotheses=1)
```

Produit les hypothèses de traduction locale et leurs scores en respectant le contrat attendu par le moteur.

### PivotTranslation.__init__

Source : `apps/local-engine/local_translate.py`, ligne 67.

```python
__init__(self, route)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### PivotTranslation.translate

Source : `apps/local-engine/local_translate.py`, ligne 68.

```python
translate(self, text)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### PivotTranslation.hypotheses

Source : `apps/local-engine/local_translate.py`, ligne 69.

```python
hypotheses(self, text, num_hypotheses=1)
```

Produit les hypothèses de traduction locale et leurs scores en respectant le contrat attendu par le moteur.

### Language.__init__

Source : `apps/local-engine/local_translate.py`, ligne 81.

```python
__init__(self, code, direct)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### Language.get_translation

Source : `apps/local-engine/local_translate.py`, ligne 86.

```python
get_translation(self, target)
```

Retourne une traduction directe, identité ou une route par langues pivots, sans charger les poids inutilement.

### get_installed_languages

Source : `apps/local-engine/local_translate.py`, ligne 106.

```python
get_installed_languages()
```

Inventorie les paquets Argos installés et construit leurs routes CTranslate2 légères.

## apps/local-engine/neural_voice.py

Synthèse Piper locale avec les voix installées.

### NeuralVoice.__init__

Source : `apps/local-engine/neural_voice.py`, ligne 10.

```python
__init__(self, root)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### NeuralVoice.synthesize

Source : `apps/local-engine/neural_voice.py`, ligne 15.

```python
synthesize(self, text, language)
```

Génère un WAV local avec Piper et la voix installée ; signale une voix absente au lieu de l’inventer.

## apps/local-engine/offline_guard.py

Blocage des connexions Python hors boucle locale pendant l’utilisation.

### is_local

Source : `apps/local-engine/offline_guard.py`, ligne 6.

```python
is_local(host)
```

Vérifie qu’un hôte correspond à localhost ou à une adresse IP de boucle locale.

### enable

Source : `apps/local-engine/offline_guard.py`, ligne 13.

```python
enable()
```

Installe les garde-fous réseau Python pour refuser les connexions sortantes hors de l’ordinateur.

### enable.check

Source : `apps/local-engine/offline_guard.py`, ligne 19.

```python
check(address)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### enable.connect

Source : `apps/local-engine/offline_guard.py`, ligne 23.

```python
connect(self, address)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### enable.connect_ex

Source : `apps/local-engine/offline_guard.py`, ligne 26.

```python
connect_ex(self, address)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### enable.getaddrinfo

Source : `apps/local-engine/offline_guard.py`, ligne 29.

```python
getaddrinfo(host, *args, **kwargs)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/preferences.py

Domaines techniques, normalisation et validation des options reçues.

### validate_preferences

Source : `apps/local-engine/preferences.py`, ligne 34.

```python
validate_preferences(options)
```

Valide et borne toutes les options reçues avant de les confier aux moteurs locaux.

### normalized

Source : `apps/local-engine/preferences.py`, ligne 78.

```python
normalized(text)
```

Normalise casse et espaces pour comparer une phrase avec les corrections personnelles.

## apps/local-engine/resources.py

CPU/RAM disponibles, profils Whisper et repli après un échec mémoire.

### detect_resources

Source : `apps/local-engine/resources.py`, ligne 23.

```python
detect_resources()
```

Mesure les cœurs utilisables et la RAM disponible en tenant compte de l’affinité du processus.

### choose_profile

Source : `apps/local-engine/resources.py`, ligne 40.

```python
choose_profile(resources, mode='auto')
```

Choisit tiny, base ou small et limite les threads selon RAM disponible, CPU et préférence de précision.

### installed_model

Source : `apps/local-engine/resources.py`, ligne 53.

```python
installed_model(root, name)
```

Vérifie la présence des trois fichiers essentiels d’un modèle Whisper déjà téléchargé.

### load_model

Source : `apps/local-engine/resources.py`, ligne 62.

```python
load_model(factory, root, profile)
```

Charge un modèle Whisper installé hors ligne ; tente un modèle plus petit après un manque de mémoire.

## apps/local-engine/runtime_tools.py

Maintenance utilisateur indépendante des bibliothèques IA : environnement, sonde, démarrage et rapport local.

### select_runtime

Source : `apps/local-engine/runtime_tools.py`, ligne 25.

```python
select_runtime(root=ROOT)
```

Retourne (python, profil léger), en respectant une installation déplacée.

Une configuration ne peut pointer que vers les deux environnements du
dossier sélectionné. Un chemin ancien n'est jamais exécuté ailleurs.

### _receive

Source : `apps/local-engine/runtime_tools.py`, ligne 46.

```python
_receive(sock, length)
```

Lit exactement length octets ou signale une connexion fermée.

### probe_engine

Source : `apps/local-engine/runtime_tools.py`, ligne 57.

```python
probe_engine(host='127.0.0.1', port=47833, timeout=2)
```

Sonde WebSocket bornée, sans prendre la session de traduction.

Le client est écrit en bibliothèque standard pour rester utilisable
quand l'environnement IA est cassé. Seuls les petits cadres texte du
diagnostic sont acceptés ; il ne s'agit pas d'un client audio général.

### write_diagnostic

Source : `apps/local-engine/runtime_tools.py`, ligne 108.

```python
write_diagnostic(root=ROOT)
```

Écrit un rapport local sans audio, transcription, jeton ni journal brut.

### stop_engine

Source : `apps/local-engine/runtime_tools.py`, ligne 134.

```python
stop_engine(root=ROOT)
```

Arrête seulement les lanceurs du dossier choisi, via l'outil installé.

### start_engine

Source : `apps/local-engine/runtime_tools.py`, ligne 145.

```python
start_engine(root=ROOT, precision=False, visible=False)
```

Lance le bon Python ; le modèle audio sera chargé à la demande.

### main

Source : `apps/local-engine/runtime_tools.py`, ligne 168.

```python
main()
```

Interface des raccourcis VBS et des lanceurs CMD de secours.

## apps/local-engine/server.py

Serveur WebSocket local, diagnostic, association et traitement ordonné des commandes. Les erreurs sont renvoyées au client.

### LocalService.__init__

Source : `apps/local-engine/server.py`, ligne 27.

```python
__init__(self, engine)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalService.handle

Source : `apps/local-engine/server.py`, ligne 33.

```python
async handle(self, socket)
```

Gère une connexion WebSocket : diagnostic, association locale, file ordonnée de commandes et libération de la session.

### LocalService.handle.send

Source : `apps/local-engine/server.py`, ligne 45.

```python
async send(message)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### LocalService.handle.process_message

Source : `apps/local-engine/server.py`, ligne 56.

```python
async process_message(message, received_at)
```

Valide et exécute un message du protocole local ; transforme les erreurs en réponses explicites.

### LocalService.handle.process_message.synthesize

Source : `apps/local-engine/server.py`, ligne 128.

```python
async synthesize()
```

Génère un WAV local avec Piper et la voix installée ; signale une voix absente au lieu de l’inventer.

### LocalService.handle.engine_worker

Source : `apps/local-engine/server.py`, ligne 230.

```python
async engine_worker()
```

Traite une commande de moteur à la fois afin de préserver l’ordre des textes et l’état de reconnaissance.

### serve_local

Source : `apps/local-engine/server.py`, ligne 282.

```python
async serve_local()
```

Initialise le moteur léger et ouvre le serveur WebSocket uniquement sur 127.0.0.1:47833.

### main

Source : `apps/local-engine/server.py`, ligne 300.

```python
async main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/startup.py

Verrou système partagé par les lanceurs du même dossier moteur.

### single_instance

Source : `apps/local-engine/startup.py`, ligne 10.

```python
single_instance(root=ROOT)
```

Empêche deux moteurs du même dossier de démarrer simultanément grâce à un verrou système libéré à la fermeture.

## apps/local-engine/terminology.py

Glossaire versionné : validation, appariement et traduction avec termes imposés.

### validate_terms

Source : `apps/local-engine/terminology.py`, ligne 7.

```python
validate_terms(value)
```

Valide le format versionné du glossaire, ses codes de langues, limites et doublons.

### matching_terms

Source : `apps/local-engine/terminology.py`, ligne 35.

```python
matching_terms(entries, text, source, target, domain)
```

Sélectionne les termes correspondant au texte, à la direction de traduction et au domaine.

### translate_with_terms

Source : `apps/local-engine/terminology.py`, ligne 53.

```python
translate_with_terms(text, matches, translate)
```

Essayer les marqueurs, puis conserver une traduction de phrase entière.

Aucun remplacement aveugle ni assemblage de fragments indépendants.

## apps/local-engine/translation_checks.py

Comparaison heuristique des nombres et négations. Ne vérifie pas le sens complet.

### numbers

Source : `apps/local-engine/translation_checks.py`, ligne 14.

```python
numbers(text)
```

Extrait les nombres écrits en chiffres et leurs occurrences pour comparer original et traduction.

### translation_issues

Source : `apps/local-engine/translation_checks.py`, ligne 28.

```python
translation_issues(original, translated, source, target)
```

Signale une sortie vide ou certains écarts de nombres et négations ; ne constitue pas une validation du sens.

## apps/local-engine/validate_translation.py

Contrôles texte contre un moteur réellement lancé et rapport à relire.

### write_report

Source : `apps/local-engine/validate_translation.py`, ligne 15.

```python
write_report(report, output)
```

Enregistre les résultats observés du test de traduction en JSON et HTML, avec échappement du texte et rappel de relecture humaine.

### validate

Source : `apps/local-engine/validate_translation.py`, ligne 35.

```python
async validate(cases, url='ws://127.0.0.1:47833', engine='classic')
```

Teste de vrais échanges WebSocket texte avec le moteur lancé et relève traductions, avis et temps de réponse.

### validate.send

Source : `apps/local-engine/validate_translation.py`, ligne 40.

```python
async send(value)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### validate.receive

Source : `apps/local-engine/validate_translation.py`, ligne 41.

```python
async receive()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main

Source : `apps/local-engine/validate_translation.py`, ligne 91.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## apps/local-engine/verification_legere.py

Comparaison locale de l’adaptateur léger avec des traductions de référence.

### reference_data

Source : `apps/local-engine/verification_legere.py`, ligne 21.

```python
reference_data(module)
```

Produit les traductions de référence locales utilisées pour comparer ancien et nouvel adaptateur.

### compare

Source : `apps/local-engine/verification_legere.py`, ligne 38.

```python
compare(module, items)
```

Compare l’adaptateur léger aux sorties de référence sur les mêmes modèles installés.

### main

Source : `apps/local-engine/verification_legere.py`, ligne 50.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

## packages/shared/src/index.ts

Code historique Tauri, distinct du moteur Python actuel. Composant historique du bureau ou contrat associé : ne participe pas au moteur Python sur le port 47833.

Données, types, composant ou initialisation au niveau du module ; pas de fonction nommée indexée.

## scripts/build_documentation.py

Génération de cette référence et du manuel HTML hors ligne.

### python_symbols

Source : `scripts/build_documentation.py`, ligne 59.

```python
python_symbols(path)
```

Extrait les fonctions, méthodes et signatures par AST, sans imports IA.

### python_symbols.visit

Source : `scripts/build_documentation.py`, ligne 64.

```python
visit(node, scope='')
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### lexical_symbols

Source : `scripts/build_documentation.py`, ligne 79.

```python
lexical_symbols(path)
```

Indexe les fonctions nommées TS/TSX/Rust et leur commentaire voisin.

### build_reference

Source : `scripts/build_documentation.py`, ligne 99.

```python
build_reference()
```

Documente chaque module actif et inventorie séparément l’héritage Tauri.

### inline

Source : `scripts/build_documentation.py`, ligne 116.

```python
inline(text)
```

Échappe le texte et rend les liens internes du manuel sans HTML brut.

### inline.link

Source : `scripts/build_documentation.py`, ligne 121.

```python
link(match)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### render_markdown

Source : `scripts/build_documentation.py`, ligne 128.

```python
render_markdown(text)
```

Rend le sous-ensemble utilisé dans le manuel avec la bibliothèque standard.

### main

Source : `scripts/build_documentation.py`, ligne 157.

```python
main()
```

Vérifie la référence ou écrit référence, Markdown et HTML autonome.

## scripts/package_extension.py

Archive reproductible du moteur, de l’extension, des raccourcis et du manuel.

### package

Source : `scripts/package_extension.py`, ligne 12.

```python
package(output, extension_only=False)
```

Assemble uniquement les fichiers livrables et vérifie version/protocole.

## scripts/windows_installer.py

Interface Tkinter d’installation et maintenance du moteur du dossier choisi.

### copy_distribution

Source : `scripts/windows_installer.py`, ligne 15.

```python
copy_distribution(source, destination)
```

Copie les fichiers livrés en préservant modèles, environnements et vocabulaire personnalisé existants.

### installation_lock

Source : `scripts/windows_installer.py`, ligne 45.

```python
installation_lock(folder)
```

Verrouille le dossier moteur pendant sa mise à jour pour éviter d’écraser un moteur actif.

### run_logged

Source : `scripts/windows_installer.py`, ligne 63.

```python
run_logged(args, cwd, log, env=None)
```

Exécute une commande d’installation et transmet sa sortie au journal de l’interface ; lève une erreur en cas d’échec.

### stop_installed_engine

Source : `scripts/windows_installer.py`, ligne 73.

```python
stop_installed_engine(destination)
```

Arrête uniquement les processus launcher.py/server.py appartenant au dossier choisi.

### install

Source : `scripts/windows_installer.py`, ligne 98.

```python
install(destination, startup, log)
```

Installe ou met à jour le dossier choisi, vérifie bibliothèques et modèles, crée les raccourcis puis demande le démarrage.

### main

Source : `scripts/windows_installer.py`, ligne 168.

```python
main()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.log

Source : `scripts/windows_installer.py`, ligne 190.

```python
log(value)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.log.append

Source : `scripts/windows_installer.py`, ligne 191.

```python
append()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.choose

Source : `scripts/windows_installer.py`, ligne 194.

```python
choose()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.stop_engine

Source : `scripts/windows_installer.py`, ligne 198.

```python
stop_engine()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.maintain

Source : `scripts/windows_installer.py`, ligne 205.

```python
maintain(action)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.start

Source : `scripts/windows_installer.py`, ligne 222.

```python
start()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.start.done

Source : `scripts/windows_installer.py`, ligne 227.

```python
done(root=None, error=None)
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.start.work

Source : `scripts/windows_installer.py`, ligne 235.

```python
work()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.test_engine

Source : `scripts/windows_installer.py`, ligne 247.

```python
test_engine()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.test_engine.work

Source : `scripts/windows_installer.py`, ligne 262.

```python
work()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.

### main.test_engine.work.finish

Source : `scripts/windows_installer.py`, ligne 269.

```python
finish()
```

Fonction interne du module ; son rôle est décrit par le flux du module et ses appels dans la source.
