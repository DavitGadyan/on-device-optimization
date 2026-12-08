package dev.edgeportfolio.edgevoice.bench

import android.app.ActivityManager
import android.content.Context
import android.os.Build
import android.os.PowerManager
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
    val project: String = "edgevoice",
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
    val throughput_unit: String? = "rtf",
    val accuracy: Map<String, Double> = emptyMap(),
    val accuracy_dataset: String? = null,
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

    fun peakRssMb(): Double? = runCatching {
        File("/proc/self/status").readLines().first { it.startsWith("VmHWM:") }
            .split(Regex("\\s+"))[1].toDouble() / 1024.0
    }.getOrNull()

    fun dir(context: Context): File = File(context.getExternalFilesDir(null), "benchmarks").apply { mkdirs() }

    fun save(context: Context, record: BenchmarkRecord): File =
        File(dir(context), "${record.record_id}.json").apply { writeText(json.encodeToString(BenchmarkRecord.serializer(), record)) }

    fun load(context: Context): List<BenchmarkRecord> =
        dir(context).listFiles { f -> f.extension == "json" }.orEmpty()
            .mapNotNull { runCatching { json.decodeFromString(BenchmarkRecord.serializer(), it.readText()) }.getOrNull() }
            .sortedByDescending { it.recorded_at }
}

