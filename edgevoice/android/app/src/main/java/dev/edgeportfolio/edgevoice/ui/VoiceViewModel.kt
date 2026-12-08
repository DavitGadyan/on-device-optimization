package dev.edgeportfolio.edgevoice.ui

import android.app.ActivityManager
import android.app.Application
import android.os.Build
import android.os.SystemClock
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dev.edgeportfolio.edgevoice.BuildConfig
import dev.edgeportfolio.edgevoice.asr.CommandSession
import dev.edgeportfolio.edgevoice.asr.Decision
import dev.edgeportfolio.edgevoice.asr.ProviderInfo
import dev.edgeportfolio.edgevoice.asr.Whisper
import dev.edgeportfolio.edgevoice.audio.Mic
import dev.edgeportfolio.edgevoice.audio.Segmenter
import dev.edgeportfolio.edgevoice.audio.SileroVad
import dev.edgeportfolio.edgevoice.audio.StreamEvent
import dev.edgeportfolio.edgevoice.audio.Streamer
import dev.edgeportfolio.edgevoice.bench.Benchmark
import dev.edgeportfolio.edgevoice.bench.BenchmarkRecord
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

data class Line(val id: Long, val text: String, val confidence: Double?, val decision: Decision? = null, val action: String? = null)
data class Clip(val file: String, val text: String, val voice: String, val intent: String?)

data class VoiceState(
    val loading: Boolean = true,
    val precision: String = "int8",
    val wantQnn: Boolean = BuildConfig.FLAVOR == "qnn",
    val vad: Boolean = true,
    val provider: ProviderInfo? = null,
    val listening: Boolean = false,
    val source: String = "off", // "mic", "clip", "off"
    val speaking: Boolean = false,
    val level: Float = 0f,
    val partial: String = "",
    val lines: List<Line> = emptyList(),
    val last: StreamEvent? = null,
    val intentMs: Double? = null,
    val recording: Boolean = false,
    val process: String = "running",
    val clips: List<Clip> = emptyList(),
    val benchmarking: Boolean = false,
    val records: List<BenchmarkRecord> = emptyList(),
    val message: String? = null,
    val error: String? = null,
)

class VoiceViewModel(app: Application) : AndroidViewModel(app) {
    private val _state = MutableStateFlow(VoiceState())
    val state: StateFlow<VoiceState> = _state
    private val lock = Mutex()
    private var whisper: Whisper? = null
    private var vad: SileroVad? = null
    private var streamer: Streamer? = null
    private val session = CommandSession()
    private val mic = Mic(320)
    private var nextId = 0L
    private var recordingSince = 0L
    /** When the current utterance began. The confirmation window is measured to when the person *starts* saying
     *  "yes", so a slow transcription on a weak device does not expire it. */
    private var speechStartS = 0.0
    /** Wall time at sample 0 of the current stream: utterance times come from audio position, not from processing time. */
    private var streamStartS = 0.0

    init {
        viewModelScope.launch(Dispatchers.IO) {
            val m = JSONObject(asset("clips/manifest.json").toString(Charsets.UTF_8)).getJSONArray("items")
            val clips = List(m.length()) { i -> m.getJSONObject(i).let { Clip(it.getString("file"), it.getString("text"), it.getString("voice"), if (it.isNull("intent")) null else it.getString("intent")) } }
            _state.update { it.copy(clips = clips, records = Benchmark.load(getApplication())) }
            load()
        }
    }

    private fun asset(path: String): ByteArray = getApplication<Application>().assets.open(path).use { it.readBytes() }

    fun load(precision: String = _state.value.precision, wantQnn: Boolean = _state.value.wantQnn, vadOn: Boolean = _state.value.vad) {
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch(Dispatchers.Default) {
            try {
                lock.withLock {
                    whisper?.close(); vad?.close()
                    val filtersJson = JSONObject(asset("models/mel_filters_80x201.json").toString(Charsets.UTF_8)).getJSONArray("data")
                    val filters = FloatArray(filtersJson.length()) { filtersJson.getDouble(it).toFloat() }
                    val w = Whisper(asset("models/whisper_tiny_en_encoder_$precision.onnx"), asset("models/whisper_tiny_en_decoder_$precision.onnx"),
                        asset("models/whisper_tokenizer.json").toString(Charsets.UTF_8), filters, wantQnn, THREADS)
                    w.transcribe(FloatArray(16000)) // first call pays one-time setup
                    val warm = w.transcribe(FloatArray(16000)) // the second is a fair estimate of a call on this device
                    val v = if (vadOn) SileroVad(asset("models/silero_vad.onnx")) else null
                    whisper = w; vad = v
                    streamer = Streamer(w, Segmenter(v), warmupMs = warm.totalMs)
                    _state.update { it.copy(loading = false, precision = precision, wantQnn = wantQnn, vad = vadOn, provider = w.provider) }
                }
            } catch (t: Throwable) {
                _state.update { it.copy(loading = false, error = "Model could not be loaded: ${t.message}") }
            }
        }
    }

    private suspend fun feed(pcm: FloatArray) {
        val events = lock.withLock { streamer?.push(pcm) } ?: return
        events.forEach(::onEvent)
    }

    private fun onEvent(ev: StreamEvent) {
        when (ev.kind) {
            "speech_start" -> { speechStartS = streamStartS + ev.startS; _state.update { it.copy(speaking = true, partial = "") } }
            "partial" -> _state.update { it.copy(partial = ev.text) }
            "final" -> {
                val t0 = SystemClock.elapsedRealtimeNanos()
                val nowS = SystemClock.elapsedRealtime() / 1000.0
                val d = if (ev.text.isNotBlank()) session.handle(ev.text, nowS, speechStartS) else null
                android.util.Log.i("EdgeVoice", "final '${ev.text}' now=$nowS spokenAt=$speechStartS decision=${d?.kind} intent=${d?.intent?.name}")
                val intentMs = (SystemClock.elapsedRealtimeNanos() - t0) / 1e6
                val action = if (d?.kind == "run" && d.intent != null) act(d.intent.name) else null
                _state.update { s ->
                    s.copy(speaking = false, partial = "", last = ev, intentMs = if (d != null) intentMs else s.intentMs,
                        lines = if (ev.text.isBlank()) s.lines else (s.lines + Line(++nextId, ev.text, ev.result?.confidence, d, action)).takeLast(8))
                }
            }
        }
    }

    /** Deterministic local actions; the command layer is the only caller. */
    private fun act(name: String): String = when (name) {
        "start_recording" -> if (_state.value.recording) "Already recording." else { recordingSince = SystemClock.elapsedRealtime(); _state.update { it.copy(recording = true) }; "Recording started on this phone." }
        "stop_recording" -> if (!_state.value.recording) "Nothing is being recorded." else { _state.update { it.copy(recording = false) }; "Recording stopped after ${(SystemClock.elapsedRealtime() - recordingSince) / 1000} s." }
        "show_last_inspection" -> "No inspection records on this phone. SentinelEdge keeps them on the site gateway."
        "count_boxes" -> "Box counting runs in PocketVision; open it to count."
        "translate_sentence" -> "Translation needs a multilingual model. Whisper tiny.en is English-only, so this command is refused."
        "stop_process" -> { _state.update { it.copy(process = "stopped") }; "Process stopped (simulated machine state)." }
        else -> "No action is defined for this command."
    }

    fun startMic() {
        if (_state.value.listening) return
        viewModelScope.launch { lock.withLock { streamer?.reset() } }
        streamStartS = SystemClock.elapsedRealtime() / 1000.0
        _state.update { it.copy(listening = true, source = "mic") }
        mic.start(viewModelScope, { pcm, peak -> _state.update { it.copy(level = peak) }; viewModelScope.launch(Dispatchers.Default) { feed(pcm) } },
            { err -> _state.update { it.copy(error = err, listening = false, source = "off") } })
    }

    fun stopListening() {
        mic.stop()
        viewModelScope.launch(Dispatchers.Default) {
            val events = lock.withLock { streamer?.flush() } ?: emptyList()
            events.forEach(::onEvent)
            _state.update { it.copy(listening = false, source = "off", level = 0f, speaking = false) }
        }
    }

    /** Plays a bundled test clip through the same pipeline as the microphone, at real-time pace in 320 ms chunks. */
    fun playClip(clip: Clip) {
        if (_state.value.listening || _state.value.loading) return
        _state.update { it.copy(listening = true, source = "clip") }
        viewModelScope.launch(Dispatchers.Default) {
            lock.withLock { streamer?.reset() }
            streamStartS = SystemClock.elapsedRealtime() / 1000.0
            val pcm = wav(asset("clips/${clip.file}"))
            val step = 16 * 320
            var i = 0
            while (i < pcm.size) {
                val chunk = pcm.copyOfRange(i, minOf(pcm.size, i + step))
                _state.update { it.copy(level = chunk.maxOf { kotlin.math.abs(it) }) }
                val t0 = SystemClock.elapsedRealtime()
                feed(chunk)
                delay(maxOf(0L, 320L - (SystemClock.elapsedRealtime() - t0)))
                i += step
            }
            feed(FloatArray(16000)) // a second of silence closes the utterance as a speaker's pause would
            val events = lock.withLock { streamer?.flush() } ?: emptyList()
            events.forEach(::onEvent)
            _state.update { it.copy(listening = false, source = "off", level = 0f) }
        }
    }

    private fun wav(bytes: ByteArray): FloatArray {
        val bb = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
        var p = 12
        while (p + 8 <= bytes.size) {
            val id = String(bytes, p, 4); val size = bb.getInt(p + 4)
            if (id == "data") return FloatArray(size / 2) { bb.getShort(p + 8 + it * 2) / 32768f }
            p += 8 + size
        }
        return FloatArray(0)
    }

    /** Transcribes every bundled clip once (after one warm-up) and writes a benchmark record with RTF and command accuracy. */
    fun runBenchmark() {
        if (_state.value.benchmarking || _state.value.loading) return
        _state.update { it.copy(benchmarking = true, message = null) }
        viewModelScope.launch(Dispatchers.Default) {
            try {
                val ctx = getApplication<Application>()
                val clips = _state.value.clips
                val lat = mutableListOf<Double>(); val rtf = mutableListOf<Double>()
                var hit = 0; var cmds = 0
                val prov = lock.withLock {
                    val w = whisper ?: error("model not loaded")
                    w.transcribe(FloatArray(32000))
                    for (c in clips) {
                        val r = w.transcribe(wav(asset("clips/${c.file}")))
                        lat += r.totalMs; rtf += r.rtf
                        if (c.intent != null && c.intent != "confirm") {
                            cmds++
                            val d = CommandSession().handle(r.text, 0.0)
                            if (d.intent?.name == c.intent && d.kind in setOf("run", "confirm")) hit++
                        }
                    }
                    w.provider
                }
                val s = _state.value
                val now = Instant.now()
                val device = "${Build.MANUFACTURER} ${Build.MODEL}".trim()
                val emu = Benchmark.isEmulator
                val mem = ActivityManager.MemoryInfo().also { ctx.getSystemService(ActivityManager::class.java).getMemoryInfo(it) }
                val stamp = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'").withZone(ZoneOffset.UTC).format(now)
                val slug = device.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-').take(28)
                val rec = BenchmarkRecord(
                    record_id = "edgevoice_${slug}_onnxruntime_whisper-tiny-en_${s.precision}_clips_$stamp",
                    kind = "end_to_end", is_desktop_twin = emu,
                    device = if (emu) "Android Emulator ($device, ${Build.SUPPORTED_ABIS.first()})" else device,
                    soc = if (Build.VERSION.SDK_INT >= 31) "${Build.SOC_MANUFACTURER} ${Build.SOC_MODEL}" else Build.HARDWARE,
                    ram_gb = mem.totalMem / 1e9, os_version = "${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})",
                    runtime = "onnxruntime", runtime_version = ai.onnxruntime.OrtEnvironment.getEnvironment().version ?: "unknown",
                    provider = prov.active, threads = THREADS, model_name = "whisper-tiny.en", model_version = "whisper-tiny.en",
                    precision = s.precision, input_desc = "16 kHz mono command clips (${clips.size}), whole clip per call",
                    warmup_iterations = 1, measured_iterations = lat.size, latency = Benchmark.stats(lat),
                    throughput = Benchmark.percentile(rtf.sorted(), 50.0), throughput_unit = "rtf",
                    accuracy = mapOf("intent_accuracy" to hit.toDouble() / maxOf(cmds, 1)),
                    accuracy_dataset = "EdgeVoice command clips (macOS say, 4 voices)",
                    peak_rss_mb = Benchmark.peakRssMb(),
                    notes = listOfNotNull(if (emu) "Android emulator on a development machine; not a device result." else null, prov.fallbackReason).joinToString(" ").ifBlank { null },
                    recorded_at = DateTimeFormatter.ISO_INSTANT.format(now),
                )
                val file = Benchmark.save(ctx, rec)
                _state.update { it.copy(records = Benchmark.load(ctx), message = "Saved ${file.name}") }
            } catch (t: Throwable) {
                _state.update { it.copy(error = "Benchmark failed: ${t.message}") }
            } finally {
                _state.update { it.copy(benchmarking = false) }
            }
        }
    }

    fun dismiss() = _state.update { it.copy(message = null, error = null) }

    override fun onCleared() { mic.stop(); whisper?.close(); vad?.close() }

    companion object { const val THREADS = 2 }
}
