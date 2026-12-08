package dev.edgeportfolio.pocketvision.ui

import android.app.Application
import android.content.ContentValues
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Typeface
import android.os.SystemClock
import android.provider.MediaStore
import androidx.camera.core.ImageProxy
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import dev.edgeportfolio.pocketvision.bench.Benchmark
import dev.edgeportfolio.pocketvision.bench.BenchmarkRecord
import dev.edgeportfolio.pocketvision.inference.DelegateChoice
import dev.edgeportfolio.pocketvision.inference.Detection
import dev.edgeportfolio.pocketvision.inference.Detector
import dev.edgeportfolio.pocketvision.inference.ModelEntry
import dev.edgeportfolio.pocketvision.inference.ModelRepository
import dev.edgeportfolio.pocketvision.inference.RuntimeInfo
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.concurrent.atomic.AtomicBoolean

enum class Source { SAMPLE, CAMERA }
enum class CameraState { OFF, DENIED, ON }

/** One processed frame and the time each stage of its journey took. */
data class FrameReading(
    val detections: List<Detection>,
    val sourceW: Int,
    val sourceH: Int,
    val captureMs: Double,
    val letterboxMs: Double,
    val inferenceMs: Double,
    val decodeMs: Double,
    val overlayMs: Double? = null,
    val id: Long,
)

data class UiState(
    val models: List<ModelEntry> = emptyList(),
    val active: ModelEntry? = null,
    val runtime: RuntimeInfo? = null,
    val delegate: DelegateChoice = DelegateChoice.AUTO,
    val source: Source = Source.SAMPLE,
    val camera: CameraState = CameraState.OFF,
    val frozen: Boolean = false,
    val confidence: Float = 0.25f,
    val reading: FrameReading? = null,
    val sampleBitmap: Bitmap? = null,
    val frozenBitmap: Bitmap? = null,
    val hidden: Set<String> = emptySet(),
    val seen: List<String> = emptyList(),
    val frames: Int = 0,
    val inference: List<Double> = emptyList(),
    val peak: Map<String, Int> = emptyMap(),
    val loading: Boolean = true,
    val benchmarking: Boolean = false,
    val records: List<BenchmarkRecord> = emptyList(),
    val message: String? = null,
    val error: String? = null,
)

class PocketVisionViewModel(app: Application) : AndroidViewModel(app) {
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state

    private val lock = Mutex()
    private var detector: Detector? = null
    private val busy = AtomicBoolean(false)
    private var frameId = 0L
    @Volatile private var lastCameraBitmap: Bitmap? = null

    init {
        viewModelScope.launch(Dispatchers.IO) {
            val ctx = getApplication<Application>()
            val sample = ctx.assets.open("samples/feed.png").use { BitmapFactory.decodeStream(it) }
            val models = ModelRepository.list(ctx)
            _state.update { it.copy(models = models, sampleBitmap = sample, records = Benchmark.load(ctx)) }
            val first = models.firstOrNull { it.meta.precision == "fp32" } ?: models.firstOrNull()
            if (first == null) _state.update { it.copy(loading = false, error = "No models were bundled. Export them, then rebuild the app.") }
            else select(first)
        }
    }

    fun select(entry: ModelEntry, delegate: DelegateChoice = _state.value.delegate) {
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch(Dispatchers.Default) {
            val ctx = getApplication<Application>()
            try {
                ModelRepository.verify(ctx, entry)
                lock.withLock {
                    detector?.close()
                    detector = null
                    val d = Detector.load(ctx, entry.artifact, entry.meta, delegate)
                    d.warmup(WARMUP)
                    detector = d
                }
                _state.update {
                    it.copy(active = entry, delegate = delegate, runtime = detector?.runtime, loading = false,
                        frames = 0, inference = emptyList(), peak = emptyMap())
                }
                if (_state.value.source == Source.SAMPLE) runSample()
            } catch (t: Throwable) {
                _state.update { it.copy(loading = false, error = "${entry.artifact} could not be loaded: ${t.message}") }
            }
        }
    }

    fun setDelegate(choice: DelegateChoice) { _state.value.active?.let { select(it, choice) } }

    fun setConfidence(value: Float) {
        _state.update { it.copy(confidence = value) }
        val s = _state.value
        if (s.source == Source.SAMPLE) runSample() else if (s.frozen) s.frozenBitmap?.let { reprocess(it) }
    }

    fun toggleClass(name: String) = _state.update { s -> s.copy(hidden = if (name in s.hidden) s.hidden - name else s.hidden + name) }

    fun cameraPermission(granted: Boolean) {
        // A new source: boxes from the previous one must not sit on the new feed.
        _state.update { it.copy(camera = if (granted) CameraState.ON else CameraState.DENIED, source = if (granted) Source.CAMERA else Source.SAMPLE, reading = if (granted) null else it.reading) }
        if (!granted) runSample()
    }

    fun useSample() {
        _state.update { it.copy(source = Source.SAMPLE, camera = CameraState.OFF, frozen = false, frozenBitmap = null, reading = null) }
        runSample()
    }

    fun toggleFreeze() {
        val s = _state.value
        if (s.source != Source.CAMERA) return
        _state.update { it.copy(frozen = !s.frozen, frozenBitmap = if (!s.frozen) lastCameraBitmap else null) }
    }

    fun overlayDrawn(id: Long, ms: Double) = _state.update { s ->
        if (s.reading?.id == id && s.reading.overlayMs == null) s.copy(reading = s.reading.copy(overlayMs = ms)) else s
    }

    private fun runSample() {
        val bmp = _state.value.sampleBitmap ?: return
        reprocess(bmp)
    }

    private fun reprocess(bmp: Bitmap) {
        viewModelScope.launch(Dispatchers.Default) { process(bmp, captureMs = 0.0) }
    }

    /** CameraX analyzer: one frame in flight; frames that arrive while busy are dropped, not queued. */
    fun analyze(proxy: ImageProxy) {
        val s = _state.value
        if (s.source != Source.CAMERA || s.frozen || !busy.compareAndSet(false, true)) { proxy.close(); return }
        try {
            val t0 = SystemClock.elapsedRealtimeNanos()
            val raw = proxy.toBitmap()
            val rotation = proxy.imageInfo.rotationDegrees
            val bmp = if (rotation == 0) raw else Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, Matrix().apply { postRotate(rotation.toFloat()) }, true)
            val captureMs = (SystemClock.elapsedRealtimeNanos() - t0) / 1e6
            proxy.close()
            lastCameraBitmap = bmp
            runBlocking { process(bmp, captureMs) }
        } finally {
            busy.set(false)
        }
    }

    private suspend fun process(bmp: Bitmap, captureMs: Double) {
        val conf = _state.value.confidence
        val result = lock.withLock { detector?.detect(bmp, conf) } ?: return
        val counts = result.detections.groupingBy { it.className }.eachCount()
        _state.update { s ->
            val peak = s.peak.toMutableMap().apply { counts.forEach { (k, v) -> this[k] = maxOf(this[k] ?: 0, v) } }
            s.copy(
                reading = FrameReading(result.detections, result.sourceW, result.sourceH, captureMs, result.preprocessMs,
                    result.inferenceMs, result.postprocessMs, id = ++frameId),
                frames = s.frames + 1,
                inference = (s.inference + result.inferenceMs).takeLast(5000),
                peak = peak,
                seen = (s.seen + counts.keys).distinct().sorted(),
            )
        }
    }

    fun runBenchmark() {
        if (_state.value.benchmarking) return
        _state.update { it.copy(benchmarking = true, message = null) }
        viewModelScope.launch(Dispatchers.Default) {
            val ctx = getApplication<Application>()
            try {
                val record = lock.withLock { detector?.let { Benchmark.run(ctx, it) } } ?: return@launch
                val file = Benchmark.save(ctx, record)
                _state.update { it.copy(records = Benchmark.load(ctx), message = "Saved ${file.name}") }
            } catch (t: Throwable) {
                _state.update { it.copy(error = "Benchmark failed: ${t.message}") }
            } finally {
                _state.update { it.copy(benchmarking = false) }
            }
        }
    }

    /** Draw the boxes on the frame shown and save it to Pictures/PocketVision. */
    fun saveAnnotated() {
        val s = _state.value
        val source = when {
            s.source == Source.SAMPLE -> s.sampleBitmap
            s.frozen -> s.frozenBitmap
            else -> lastCameraBitmap
        } ?: return
        val dets = s.reading?.detections?.filter { it.className !in s.hidden } ?: return
        viewModelScope.launch(Dispatchers.IO) {
            val out = source.copy(Bitmap.Config.ARGB_8888, true)
            val c = Canvas(out)
            val stroke = Paint().apply { style = Paint.Style.STROKE; strokeWidth = out.width / 320f; color = android.graphics.Color.WHITE }
            val tagBg = Paint().apply { color = 0xFF212121.toInt() }
            val text = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = android.graphics.Color.WHITE; textSize = out.width / 48f; typeface = Typeface.DEFAULT_BOLD }
            for (d in dets) {
                c.drawRect(d.x1, d.y1, d.x2, d.y2, stroke)
                val label = "${d.className} ${"%.2f".format(d.confidence)}"
                val w = text.measureText(label) + text.textSize
                val top = (d.y1 - text.textSize * 1.4f).coerceAtLeast(0f)
                c.drawRect(d.x1, top, d.x1 + w, top + text.textSize * 1.4f, tagBg)
                c.drawText(label, d.x1 + text.textSize / 2, top + text.textSize * 1.05f, text)
            }
            val ctx = getApplication<Application>()
            val values = ContentValues().apply {
                put(MediaStore.Images.Media.DISPLAY_NAME, "pocketvision_${System.currentTimeMillis()}.png")
                put(MediaStore.Images.Media.MIME_TYPE, "image/png")
                if (android.os.Build.VERSION.SDK_INT >= 29) put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/PocketVision")
            }
            val uri = ctx.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
            if (uri == null) { _state.update { it.copy(error = "The frame could not be saved.") }; return@launch }
            ctx.contentResolver.openOutputStream(uri)?.use { out.compress(Bitmap.CompressFormat.PNG, 100, it) }
            _state.update { it.copy(message = "Saved to Pictures/PocketVision") }
        }
    }

    fun dismissMessage() = _state.update { it.copy(message = null, error = null) }

    override fun onCleared() {
        runBlocking { lock.withLock { detector?.close(); detector = null } }
    }

    companion object { const val WARMUP = 10 }
}
