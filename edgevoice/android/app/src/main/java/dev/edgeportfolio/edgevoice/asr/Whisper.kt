package dev.edgeportfolio.edgevoice.asr

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtSession
import android.os.SystemClock
import org.json.JSONObject
import java.nio.FloatBuffer
import java.nio.LongBuffer
import kotlin.math.exp
import kotlin.math.ln

data class AsrResult(val text: String, val tokens: List<Int>, val avgLogprob: Double, val audioS: Double,
                     val featuresMs: Double, val encoderMs: Double, val decoderMs: Double) {
    val totalMs get() = featuresMs + encoderMs + decoderMs
    val rtf get() = if (audioS > 0) totalMs / 1000.0 / audioS else 0.0
    val confidence get() = exp(avgLogprob)
}

/** Port of edgevoice_core/asr.py: encoder once, greedy decoder without KV cache, timestamps and special tokens suppressed. */
class Whisper(
    encoderBytes: ByteArray, decoderBytes: ByteArray, tokenizerJson: String, filters: FloatArray,
    wantQnn: Boolean, threads: Int,
) : AutoCloseable {
    private val encoder: OrtSession
    private val decoder: OrtSession
    val provider: ProviderInfo
    private val mel = Mel(filters)
    private val bytes: List<ByteArray>
    private val sot: Int; private val eot: Int; private val noTs: Int; private val firstTs: Int
    private val suppress: IntArray; private val beginSuppress: IntArray
    private val encIn: String; private val decIds: String; private val decHidden: String

    init {
        val (e, p) = Ort.session(encoderBytes, wantQnn, threads)
        val (d, _) = Ort.session(decoderBytes, wantQnn, threads)
        encoder = e; decoder = d; provider = p
        val tok = JSONObject(tokenizerJson)
        val hex = tok.getJSONArray("bytes_hex")
        bytes = List(hex.length()) { i -> hex.getString(i).chunked(2).map { it.toInt(16).toByte() }.toByteArray() }
        val sp = tok.getJSONObject("special")
        sot = sp.getInt("sot"); eot = sp.getInt("eot"); noTs = sp.getInt("no_timestamps"); firstTs = sp.getInt("first_timestamp")
        suppress = sp.getJSONArray("suppress").let { a -> IntArray(a.length()) { a.getInt(it) } }
        beginSuppress = sp.getJSONArray("begin_suppress").let { a -> IntArray(a.length()) { a.getInt(it) } }
        encIn = encoder.inputNames.first()
        decIds = decoder.inputNames.first { it.contains("input_ids") }
        decHidden = decoder.inputNames.first { it.contains("encoder") }
    }

    fun decodeText(tokens: List<Int>): String =
        tokens.filter { it < eot && it < bytes.size }.flatMap { bytes[it].toList() }.toByteArray().toString(Charsets.UTF_8).trim()

    fun transcribe(audio: FloatArray, maxTokens: Int = 96): AsrResult {
        val env = Ort.env
        val t0 = SystemClock.elapsedRealtimeNanos()
        val features = mel.compute(audio)
        val t1 = SystemClock.elapsedRealtimeNanos()
        val hidden = OnnxTensor.createTensor(env, FloatBuffer.wrap(features), longArrayOf(1, 80, 3000)).use { x ->
            encoder.run(mapOf(encIn to x)).use { r -> (r[0] as OnnxTensor).let { OnnxTensor.createTensor(env, it.floatBuffer, it.info.shape) } }
        }
        val t2 = SystemClock.elapsedRealtimeNanos()
        val tokens = mutableListOf(sot, noTs)
        val out = mutableListOf<Int>()
        val logps = mutableListOf<Double>()
        hidden.use {
            for (step in 0 until maxTokens) {
                val ids = OnnxTensor.createTensor(env, LongBuffer.wrap(tokens.map { it.toLong() }.toLongArray()), longArrayOf(1, tokens.size.toLong()))
                val logits = ids.use { decoder.run(mapOf(decIds to ids, decHidden to hidden)).use { r ->
                    val t = r[0] as OnnxTensor
                    val vocab = t.info.shape[2].toInt()
                    val fb = t.floatBuffer
                    FloatArray(vocab) { fb.get((tokens.size - 1) * vocab + it) }
                } }
                for (s in suppress) if (s < logits.size) logits[s] = Float.NEGATIVE_INFINITY
                for (i in firstTs until logits.size) logits[i] = Float.NEGATIVE_INFINITY
                if (step == 0) for (s in beginSuppress) if (s < logits.size) logits[s] = Float.NEGATIVE_INFINITY
                var best = 0
                for (i in logits.indices) if (logits[i] > logits[best]) best = i
                val m = logits[best].toDouble()
                var sum = 0.0
                for (v in logits) if (v.isFinite()) sum += exp(v - m)
                logps += -ln(sum)
                if (best == eot) break
                tokens += best; out += best
            }
        }
        val t3 = SystemClock.elapsedRealtimeNanos()
        return AsrResult(decodeText(out), out, if (logps.isEmpty()) 0.0 else logps.average(), audio.size / 16000.0,
            (t1 - t0) / 1e6, (t2 - t1) / 1e6, (t3 - t2) / 1e6)
    }

    override fun close() { encoder.close(); decoder.close() }
}
