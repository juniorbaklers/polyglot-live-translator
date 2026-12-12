//! Moteur audio : capture WASAPI, jauge et constitution de segments WAV.
use serde::{Deserialize, Serialize};
use std::sync::{
    atomic::{AtomicBool, Ordering},
    Arc, Mutex,
};
use std::thread::JoinHandle;
use std::time::{Duration, Instant};

#[cfg(windows)]
mod windows_capture;

#[derive(Debug, Clone, Copy, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum CaptureSource {
    Microphone,
    SystemAudio,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AudioDevice {
    pub id: String,
    pub label: String,
    pub kind: String,
    pub is_default: bool,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AudioMeter {
    pub active: bool,
    pub level: f32,
    pub peak: f32,
    pub signal_detected: bool,
    pub elapsed_ms: u64,
    pub error: Option<String>,
}

impl Default for AudioMeter {
    fn default() -> Self {
        Self { active: false, level: 0.0, peak: 0.0, signal_detected: false, elapsed_ms: 0, error: None }
    }
}

/// Fréquence envoyée au service de transcription : suffisante pour la parole
/// et environ 12 fois plus légère que du 48 kHz stéréo.
pub(crate) const TARGET_SAMPLE_RATE: u32 = 16_000;
/// Durée minimale d'un segment avant de chercher une pause.
const MIN_SEGMENT_MS: usize = 2_000;
/// Au-delà, le segment est coupé même sans pause pour limiter la latence.
const MAX_SEGMENT_MS: usize = 8_000;
/// Durée de silence qui marque une fin de phrase exploitable.
const PAUSE_MS: usize = 300;
/// Fenêtre d'analyse énergétique.
const FRAME_MS: usize = 20;
/// En dessous de ce niveau RMS (0..1), une fenêtre est considérée silencieuse.
const SILENCE_RMS: f32 = 0.01;
/// Garde-fou mémoire si personne ne consomme le tampon.
const MAX_BUFFER_MS: usize = 30_000;

/// Tampon mono 16 kHz : convertit les échantillons entrelacés au fil de l'eau
/// (mixage des canaux et décimation par moyenne), puis découpe les segments
/// sur les pauses de la voix.
#[derive(Default)]
pub(crate) struct AudioBuffer {
    input_rate: u32,
    channels: u16,
    output_rate: u32,
    ratio: f64,
    position: f64,
    next_output: f64,
    accumulator: f32,
    accumulated: u32,
    pending_channels: Vec<i16>,
    samples: Vec<i16>,
}

impl AudioBuffer {
    pub(crate) fn configure(&mut self, sample_rate: u32, channels: u16) {
        let channels = channels.max(1);
        if self.input_rate != sample_rate || self.channels != channels {
            self.samples.clear();
            self.pending_channels.clear();
        }
        self.input_rate = sample_rate;
        self.channels = channels;
        // On ne suréchantillonne jamais : une source plus lente garde sa fréquence.
        self.output_rate = sample_rate.min(TARGET_SAMPLE_RATE).max(1);
        self.ratio = sample_rate.max(1) as f64 / self.output_rate as f64;
        self.position = 0.0;
        self.next_output = self.ratio;
        self.accumulator = 0.0;
        self.accumulated = 0;
    }

    /// Reçoit des échantillons entrelacés au format natif du périphérique.
    pub(crate) fn extend(&mut self, samples: impl IntoIterator<Item = i16>) {
        if self.input_rate == 0 { return; }
        let channels = self.channels.max(1) as usize;
        for sample in samples {
            self.pending_channels.push(sample);
            if self.pending_channels.len() < channels { continue; }
            let mono = self.pending_channels.iter().map(|value| *value as f32).sum::<f32>() / channels as f32;
            self.pending_channels.clear();
            self.accumulator += mono;
            self.accumulated += 1;
            self.position += 1.0;
            if self.position >= self.next_output {
                let value = self.accumulator / self.accumulated.max(1) as f32;
                self.samples.push(value.round().clamp(i16::MIN as f32, i16::MAX as f32) as i16);
                self.accumulator = 0.0;
                self.accumulated = 0;
                self.next_output += self.ratio;
            }
        }
        let limit = self.samples_for(MAX_BUFFER_MS);
        if self.samples.len() > limit {
            let excess = self.samples.len() - limit;
            self.samples.drain(..excess);
        }
    }

    fn samples_for(&self, ms: usize) -> usize { self.output_rate as usize * ms / 1000 }

    /// Choisit l'indice de coupe : fin de la dernière pause après la durée
    /// minimale, ou durée maximale à défaut. `None` tant qu'il faut attendre.
    fn cut_index(&self) -> Option<usize> {
        let min = self.samples_for(MIN_SEGMENT_MS);
        let max = self.samples_for(MAX_SEGMENT_MS);
        let frame = self.samples_for(FRAME_MS).max(1);
        let pause_frames = (PAUSE_MS / FRAME_MS).max(1);
        if self.samples.len() < min { return None; }

        let mut silent_run = 0usize;
        let mut cut = None;
        let mut start = 0usize;
        while start + frame <= self.samples.len().min(max) {
            if frame_rms(&self.samples[start..start + frame]) < SILENCE_RMS {
                silent_run += 1;
                if silent_run >= pause_frames && start + frame >= min { cut = Some(start + frame); }
            } else {
                silent_run = 0;
            }
            start += frame;
        }
        cut.or_else(|| (self.samples.len() >= max).then_some(max))
    }

    fn take_wav(&mut self) -> Option<Vec<u8>> {
        let cut = self.cut_index()?;
        let segment: Vec<i16> = self.samples.drain(..cut).collect();
        // Un segment sans voix coûte un appel API et provoque des transcriptions inventées.
        if !contains_voice(&segment, self.samples_for(FRAME_MS).max(1)) { return None; }
        Some(encode_pcm16_wav(&segment, self.output_rate, 1))
    }
}

fn frame_rms(samples: &[i16]) -> f32 {
    if samples.is_empty() { return 0.0; }
    let energy = samples.iter().map(|s| { let v = *s as f32 / i16::MAX as f32; v * v }).sum::<f32>();
    (energy / samples.len() as f32).sqrt()
}

/// Exige au moins ~200 ms de fenêtres au-dessus du seuil de silence.
fn contains_voice(samples: &[i16], frame: usize) -> bool {
    samples.chunks(frame).filter(|chunk| frame_rms(chunk) >= SILENCE_RMS * 2.0).count() >= 10
}

#[derive(Default)]
pub struct AudioEngine {
    meter: Arc<Mutex<AudioMeter>>,
    buffer: Arc<Mutex<AudioBuffer>>,
    stop: Arc<AtomicBool>,
    worker: Mutex<Option<JoinHandle<()>>>,
}

impl AudioEngine {
    pub fn start(&self, source: CaptureSource) -> Result<(), String> {
        self.stop()?;
        self.stop.store(false, Ordering::SeqCst);
        *self.meter.lock().map_err(|_| "Jauge audio indisponible")? = AudioMeter { active: true, ..AudioMeter::default() };
        *self.buffer.lock().map_err(|_| "Tampon audio indisponible")? = AudioBuffer::default();

        let stop = Arc::clone(&self.stop);
        let meter = Arc::clone(&self.meter);
        let buffer = Arc::clone(&self.buffer);
        let worker = std::thread::spawn(move || {
            let started = Instant::now();
            #[cfg(windows)]
            let result = windows_capture::capture_default(source, &stop, &meter, &buffer, started);
            #[cfg(not(windows))]
            let result: Result<(), String> = Err("La capture WASAPI est disponible uniquement sous Windows 10 et 11.".into());

            if let Ok(mut current) = meter.lock() {
                current.active = false;
                current.elapsed_ms = started.elapsed().as_millis() as u64;
                if let Err(message) = result { current.error = Some(message); }
            }
        });
        *self.worker.lock().map_err(|_| "Moteur audio indisponible")? = Some(worker);
        Ok(())
    }

    pub fn stop(&self) -> Result<(), String> {
        self.stop.store(true, Ordering::SeqCst);
        if let Some(worker) = self.worker.lock().map_err(|_| "Moteur audio indisponible")?.take() {
            worker.join().map_err(|_| "Arrêt anormal de la capture audio")?;
        }
        if let Ok(mut meter) = self.meter.lock() { meter.active = false; }
        Ok(())
    }

    pub fn meter(&self) -> AudioMeter {
        self.meter.lock().map(|value| value.clone()).unwrap_or_default()
    }

    pub fn take_wav_segment(&self) -> Result<Option<Vec<u8>>, String> {
        Ok(self.buffer.lock().map_err(|_| "Tampon audio indisponible")?.take_wav())
    }
}

fn encode_pcm16_wav(samples: &[i16], sample_rate: u32, channels: u16) -> Vec<u8> {
    let data_len = (samples.len() * 2) as u32;
    let byte_rate = sample_rate * channels as u32 * 2;
    let block_align = channels * 2;
    let mut wav = Vec::with_capacity(44 + data_len as usize);
    wav.extend_from_slice(b"RIFF");
    wav.extend_from_slice(&(36 + data_len).to_le_bytes());
    wav.extend_from_slice(b"WAVEfmt ");
    wav.extend_from_slice(&16u32.to_le_bytes());
    wav.extend_from_slice(&1u16.to_le_bytes());
    wav.extend_from_slice(&channels.to_le_bytes());
    wav.extend_from_slice(&sample_rate.to_le_bytes());
    wav.extend_from_slice(&byte_rate.to_le_bytes());
    wav.extend_from_slice(&block_align.to_le_bytes());
    wav.extend_from_slice(&16u16.to_le_bytes());
    wav.extend_from_slice(b"data");
    wav.extend_from_slice(&data_len.to_le_bytes());
    for sample in samples { wav.extend_from_slice(&sample.to_le_bytes()); }
    wav
}

pub fn list_devices() -> Result<Vec<AudioDevice>, String> {
    #[cfg(windows)]
    return windows_capture::default_devices();
    #[cfg(not(windows))]
    Ok(vec![
        AudioDevice { id: "default-render".into(), label: "Sortie Windows par défaut".into(), kind: "output".into(), is_default: true },
        AudioDevice { id: "default-capture".into(), label: "Microphone Windows par défaut".into(), kind: "input".into(), is_default: true },
    ])
}

pub(crate) fn update_meter(meter: &Arc<Mutex<AudioMeter>>, level: f32, peak: f32, started: Instant) {
    if let Ok(mut current) = meter.lock() {
        current.active = true;
        current.level = level.clamp(0.0, 1.0);
        current.peak = current.peak.max(peak.clamp(0.0, 1.0));
        current.signal_detected |= peak > 0.01;
        current.elapsed_ms = started.elapsed().as_millis() as u64;
        current.error = None;
    }
}

pub(crate) const POLL_INTERVAL: Duration = Duration::from_millis(20);

#[cfg(test)]
mod tests {
    use super::*;

    /// Génère `ms` millisecondes de signal stéréo 48 kHz (sinusoïde ou silence).
    fn stereo_48k(ms: usize, amplitude: f32) -> Vec<i16> {
        let frames = 48 * ms;
        (0..frames).flat_map(|i| {
            let value = (amplitude * (i as f32 * 440.0 * std::f32::consts::TAU / 48_000.0).sin() * i16::MAX as f32) as i16;
            [value, value]
        }).collect()
    }

    fn buffer() -> AudioBuffer {
        let mut buffer = AudioBuffer::default();
        buffer.configure(48_000, 2);
        buffer
    }

    #[test]
    fn converts_to_mono_16k() {
        let mut buffer = buffer();
        buffer.extend(stereo_48k(1_000, 0.3));
        assert!((buffer.samples.len() as i64 - 16_000).abs() <= 1);
    }

    #[test]
    fn waits_for_a_pause_before_cutting() {
        let mut buffer = buffer();
        buffer.extend(stereo_48k(3_000, 0.3));
        assert!(buffer.take_wav().is_none(), "pas de coupe en pleine parole avant 8 s");
        buffer.extend(stereo_48k(500, 0.0));
        let wav = buffer.take_wav().expect("segment livré après la pause");
        assert_eq!(u32::from_le_bytes(wav[24..28].try_into().unwrap()), 16_000);
        assert_eq!(u16::from_le_bytes(wav[22..24].try_into().unwrap()), 1);
    }

    #[test]
    fn cuts_at_max_duration_without_pause() {
        let mut buffer = buffer();
        buffer.extend(stereo_48k(9_000, 0.3));
        let wav = buffer.take_wav().expect("coupe forcée à 8 s");
        assert_eq!(wav.len() - 44, 8 * 16_000 * 2);
        assert_eq!(buffer.samples.len(), 16_000);
    }

    #[test]
    fn drops_silent_segments() {
        let mut buffer = buffer();
        buffer.extend(stereo_48k(9_000, 0.0));
        assert!(buffer.take_wav().is_none());
        assert!(buffer.samples.len() < 16_000 * 8, "le silence est retiré du tampon");
    }

    #[test]
    fn buffer_is_bounded() {
        let mut buffer = buffer();
        buffer.extend(stereo_48k(40_000, 0.3));
        assert_eq!(buffer.samples.len(), 16_000 * 30);
    }
}
