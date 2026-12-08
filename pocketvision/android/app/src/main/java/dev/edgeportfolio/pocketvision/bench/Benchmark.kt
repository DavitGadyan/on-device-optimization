package dev.edgeportfolio.pocketvision.bench

import android.app.ActivityManager
import android.content.Context
import android.os.Build
import android.os.PowerManager
import dev.edgeportfolio.pocketvision.inference.Detector
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.io.File
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.math.ceil

@Serializable
data class LatencyStats(
    val median_ms: Double,
    val p90_ms: Double,
    val p95_ms: Double,
    val mean_ms: Double,
    val min_ms: Double,
    val max_ms: Double,
)

/** Same fields as foundation/shared BenchmarkRecord (schema_version 1). Unmeasured fields stay null. */
@Serializable
data class BenchmarkRecord(
    val schema_version: Int = 1,
    val record_id: String,
    val project: String = "pocketvision",
    val kind: String = "model_only",
    val is_desktop_twin: Boolean,
    val device: String,
    val soc: String? = null,
    val ram_gb: Double? = null,
    val os: String = "Android",
    val os_version: String,
    val runtime: String,
    val runtime_version: String,
    val provider: String,
    val threads: Int? = null,
    val model_name: String,
    val model_version: String,
    val artifact_sha256: String? = null,
    val artifact_size_bytes: Long? = null,
    val precision: String,
    val input_desc: String,
    val warmup_iterations: Int,
    val measured_iterations: Int,
    val duration_s: Double? = null,
    val latency: LatencyStats,
    val throughput: Double? = null,
    val throughput_unit: String? = "fps",
    val peak_rss_mb: Double? = null,
    val throttling_observed: Boolean? = null,
    val notes: String? = null,
    val recorded_at: String,
)

object Benchmark {
    private val json = Json { prettyPrint = true; encodeDefaults = true; ignoreUnknownKeys = true }

    /** Emulators are development machines, not target devices; their records are kept out of the device table. */
    val isEmulator: Boolean
        get() = Build.FINGERPRINT.startsWith("generic") || Build.HARDWARE.contains("ranchu") ||
            Build.HARDWARE.contains("goldfish") || Build.PRODUCT.contains("sdk")

    fun percentile(sorted: List<Double>, p: Double): Double {
        if (sorted.isEmpty()) return Double.NaN
        // numpy "linear" interpolation, as the Python harness.
        val rank = (sorted.size - 1) * p / 100.0
        val lo = rank.toInt()
        val hi = ceil(rank).toInt()
        return sorted[lo] + (sorted[hi] - sorted[lo]) * (rank - lo)
    }

    fun stats(samples: List<Double>): LatencyStats {
        val s = samples.sorted()
        return LatencyStats(percentile(s, 50.0), percentile(s, 90.0), percentile(s, 95.0), s.average(), s.first(), s.last())
    }

    private fun peakRssMb(): Double? = runCatching {
        File("/proc/self/status").readLines().first { it.startsWith("VmHWM:") }
            .split(Regex("\\s+"))[1].toDouble() / 1024.0
    }.getOrNull()

    fun run(context: Context, detector: Detector, warmup: Int = 20, runs: Int = 100): BenchmarkRecord {
        val power = context.getSystemService(PowerManager::class.java)
        detector.warmup(warmup)
        val started = System.nanoTime()
        val samples = List(runs) { detector.invokeOnce() }
        val duration = (System.nanoTime() - started) / 1e9
        val throttled = if (Build.VERSION.SDK_INT >= 29) power.currentThermalStatus >= PowerManager.THERMAL_STATUS_MODERATE else null
        val mem = ActivityManager.MemoryInfo().also { context.getSystemService(ActivityManager::class.java).getMemoryInfo(it) }
        val stats = stats(samples)
        val now = Instant.now()
        val device = "${Build.MANUFACTURER} ${Build.MODEL}".trim()
        val meta = detector.meta
        val (h, w) = meta.inputHw
        val slug = device.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-').take(28)
        val stamp = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'").withZone(ZoneOffset.UTC).format(now)
        return BenchmarkRecord(
            record_id = "pocketvision_${slug}_litert_${meta.model_name}_${meta.precision}_${w}_model_only_$stamp",
            is_desktop_twin = isEmulator,
            device = if (isEmulator) "Android Emulator ($device, ${Build.SUPPORTED_ABIS.first()})" else device,
            soc = if (Build.VERSION.SDK_INT >= 31) "${Build.SOC_MANUFACTURER} ${Build.SOC_MODEL}" else Build.HARDWARE,
            ram_gb = mem.totalMem / 1e9,
            os_version = "${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})",
            runtime = detector.runtime.runtime,
            runtime_version = detector.runtime.runtimeVersion,
            provider = detector.runtime.provider,
            threads = detector.runtime.threads,
            model_name = meta.model_name,
            model_version = meta.model_version,
            artifact_sha256 = meta.sha256,
            artifact_size_bytes = meta.size_bytes,
            precision = meta.precision,
            input_desc = "${meta.input_shape.joinToString("x")} ${meta.layout} ${meta.input_dtype}",
            warmup_iterations = warmup,
            measured_iterations = runs,
            duration_s = duration,
            latency = stats,
            throughput = 1000.0 / stats.median_ms,
            peak_rss_mb = peakRssMb(),
            throttling_observed = throttled,
            notes = if (isEmulator) "Android emulator on a development machine; not a device result." else detector.runtime.fallbackReason,
            recorded_at = DateTimeFormatter.ISO_INSTANT.format(now),
        )
    }

    fun dir(context: Context): File = File(context.getExternalFilesDir(null), "benchmarks").apply { mkdirs() }

    fun save(context: Context, record: BenchmarkRecord): File =
        File(dir(context), "${record.record_id}.json").apply { writeText(json.encodeToString(BenchmarkRecord.serializer(), record)) }

    fun load(context: Context): List<BenchmarkRecord> =
        dir(context).listFiles { f -> f.extension == "json" }.orEmpty()
            .mapNotNull { runCatching { json.decodeFromString(BenchmarkRecord.serializer(), it.readText()) }.getOrNull() }
            .sortedByDescending { it.recorded_at }
}
