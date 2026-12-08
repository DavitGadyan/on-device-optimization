package dev.edgeportfolio.pocketvision.inference

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import android.os.SystemClock
import org.tensorflow.lite.Interpreter
import org.tensorflow.lite.gpu.CompatibilityList
import org.tensorflow.lite.gpu.GpuDelegate
import org.tensorflow.lite.nnapi.NnApiDelegate
import java.io.Closeable
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel

enum class DelegateChoice(val label: String) { AUTO("Auto"), GPU("GPU"), NNAPI("NNAPI"), CPU("CPU") }

/** What actually runs, after fallback. Shown in the app; never what was merely requested. */
data class RuntimeInfo(
    val runtime: String,
    val runtimeVersion: String,
    val provider: String,
    val threads: Int?,
    val fallbackReason: String?,
)

data class FrameResult(
    val detections: List<Detection>,
    val preprocessMs: Double,
    val inferenceMs: Double,
    val postprocessMs: Double,
    val sourceW: Int,
    val sourceH: Int,
)

/**
 * The shared inference contract (load_model / warmup / infer / get_runtime_info / close) on LiteRT.
 * Not thread-safe: callers serialise frames, one in flight.
 */
class Detector private constructor(
    val artifact: String,
    val meta: ArtifactMeta,
    private val interpreter: Interpreter,
    private val closeables: List<Closeable>,
    val runtime: RuntimeInfo,
) : Closeable {
    private val inH = meta.inputHw.first
    private val inW = meta.inputHw.second
    private val outShape = interpreter.getOutputTensor(0).shape() // [1, 4 + C, anchors]
    private val channels = outShape[1]
    private val anchors = outShape[2]
    private val input: ByteBuffer = ByteBuffer.allocateDirect(4 * 3 * inH * inW).order(ByteOrder.nativeOrder())
    private val output = Array(1) { Array(channels) { FloatArray(anchors) } }
    private val flat = FloatArray(channels * anchors)
    private val canvasBitmap = Bitmap.createBitmap(inW, inH, Bitmap.Config.ARGB_8888)
    private val canvas = Canvas(canvasBitmap)
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private val pixels = IntArray(inW * inH)
    private val tensor = FloatArray(3 * inW * inH)

    fun warmup(runs: Int) {
        repeat(runs) { interpreter.run(input, output) }
    }

    /** Model-only timing, for the benchmark: the same buffers, no pre/post work. */
    fun invokeOnce(): Double {
        val t0 = SystemClock.elapsedRealtimeNanos()
        interpreter.run(input, output)
        return (SystemClock.elapsedRealtimeNanos() - t0) / 1e6
    }

    fun detect(bitmap: Bitmap, conf: Float): FrameResult {
        val t0 = SystemClock.elapsedRealtimeNanos()
        val info = Letterbox.params(bitmap.width, bitmap.height, inW, inH)
        canvas.drawColor(Color.rgb(Letterbox.PAD_VALUE, Letterbox.PAD_VALUE, Letterbox.PAD_VALUE))
        val left = info.padX.toInt()
        val top = info.padY.toInt()
        canvas.drawBitmap(bitmap, null, Rect(left, top, left + info.newW, top + info.newH), paint)
        canvasBitmap.getPixels(pixels, 0, inW, 0, 0, inW, inH)
        val plane = inW * inH
        if (meta.layout == "NHWC") {
            for (p in 0 until plane) {
                val c = pixels[p]
                tensor[3 * p] = ((c shr 16) and 0xFF) * INV255
                tensor[3 * p + 1] = ((c shr 8) and 0xFF) * INV255
                tensor[3 * p + 2] = (c and 0xFF) * INV255
            }
        } else {
            for (p in 0 until plane) {
                val c = pixels[p]
                tensor[p] = ((c shr 16) and 0xFF) * INV255
                tensor[plane + p] = ((c shr 8) and 0xFF) * INV255
                tensor[2 * plane + p] = (c and 0xFF) * INV255
            }
        }
        input.rewind()
        input.asFloatBuffer().put(tensor) // one bulk copy into the direct buffer
        val t1 = SystemClock.elapsedRealtimeNanos()
        interpreter.run(input, output)
        val t2 = SystemClock.elapsedRealtimeNanos()
        for (c in 0 until channels) System.arraycopy(output[0][c], 0, flat, c * anchors, anchors)
        val dets = Decode.raw(flat, channels, anchors, info, meta.class_names, meta.boxes_normalized, conf)
        val t3 = SystemClock.elapsedRealtimeNanos()
        return FrameResult(dets, (t1 - t0) / 1e6, (t2 - t1) / 1e6, (t3 - t2) / 1e6, bitmap.width, bitmap.height)
    }

    override fun close() {
        interpreter.close()
        closeables.forEach { runCatching { it.close() } }
    }

    companion object {
        /** Emulator vCPUs share the host; more threads than that make XNNPACK wait on itself. */
        val THREADS: Int get() = (System.getProperty("pv.threads")?.toIntOrNull()) ?: if (dev.edgeportfolio.pocketvision.bench.Benchmark.isEmulator) 2 else 4
        private const val INV255 = 1f / 255f
        private val LITERT_VERSION = runCatching { org.tensorflow.lite.TensorFlowLite.runtimeVersion() }.getOrDefault("unknown")

        private fun mapAsset(context: Context, path: String): MappedByteBuffer {
            val fd = context.assets.openFd(path)
            FileInputStream(fd.fileDescriptor).use { stream ->
                return stream.channel.map(FileChannel.MapMode.READ_ONLY, fd.startOffset, fd.declaredLength)
            }
        }

        /** Load with the requested delegate; fall back to CPU (XNNPACK) and say why. Runs one invoke to prove the delegate works. */
        fun load(context: Context, artifact: String, meta: ArtifactMeta, choice: DelegateChoice): Detector {
            val model = mapAsset(context, "models/$artifact")
            val emulator = dev.edgeportfolio.pocketvision.bench.Benchmark.isEmulator
            val wantGpu = choice == DelegateChoice.GPU ||
                (choice == DelegateChoice.AUTO && !emulator && CompatibilityList().isDelegateSupportedOnThisDevice)
            var reason: String? = when {
                choice != DelegateChoice.AUTO || wantGpu -> null
                emulator -> "Auto picks CPU on an emulator: its GPU is emulated on the host"
                else -> "GPU delegate not supported on this device"
            }

            fun cpu(): Detector {
                val opts = Interpreter.Options().setNumThreads(THREADS).setUseXNNPACK(true)
                return Detector(artifact, meta, Interpreter(model, opts), emptyList(),
                    RuntimeInfo("litert", LITERT_VERSION, "CPU (XNNPACK)", THREADS, reason))
            }

            if (wantGpu) {
                try {
                    val gpu = GpuDelegate(CompatibilityList().bestOptionsForThisDevice)
                    val d = Detector(artifact, meta, Interpreter(model, Interpreter.Options().addDelegate(gpu)), listOf(gpu),
                        RuntimeInfo("litert", LITERT_VERSION, "GPU delegate", null, null))
                    d.warmup(1)
                    return d
                } catch (t: Throwable) {
                    reason = "GPU delegate failed: ${t.message ?: t.javaClass.simpleName}"
                }
            }
            if (choice == DelegateChoice.NNAPI) {
                try {
                    val nnapi = NnApiDelegate()
                    val d = Detector(artifact, meta, Interpreter(model, Interpreter.Options().addDelegate(nnapi)), listOf(nnapi),
                        RuntimeInfo("litert", LITERT_VERSION, "NNAPI delegate", null, null))
                    d.warmup(1)
                    return d
                } catch (t: Throwable) {
                    reason = "NNAPI delegate failed: ${t.message ?: t.javaClass.simpleName}"
                }
            }
            return cpu()
        }
    }
}
