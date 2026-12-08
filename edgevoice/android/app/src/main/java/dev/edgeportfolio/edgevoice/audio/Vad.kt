package dev.edgeportfolio.edgevoice.audio

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtSession
import dev.edgeportfolio.edgevoice.asr.Ort
import java.nio.FloatBuffer
import java.nio.LongBuffer

/** Silero VAD v5: 512-sample frames at 16 kHz, with the previous 64 samples prepended (as the upstream wrapper does). */
class SileroVad(bytes: ByteArray) : AutoCloseable {
    private val session: OrtSession = Ort.session(bytes, wantQnn = false, threads = 1).first
    private var state = FloatArray(2 * 128)
    private var context = FloatArray(64)

    fun reset() { state = FloatArray(2 * 128); context = FloatArray(64) }

    fun prob(frame: FloatArray): Float {
        val env = Ort.env
        val x = context + frame
        val inputs = mapOf(
            "input" to OnnxTensor.createTensor(env, FloatBuffer.wrap(x), longArrayOf(1, x.size.toLong())),
            "state" to OnnxTensor.createTensor(env, FloatBuffer.wrap(state), longArrayOf(2, 1, 128)),
            "sr" to OnnxTensor.createTensor(env, LongBuffer.wrap(longArrayOf(16000)), longArrayOf()),
        )
        try {
            session.run(inputs).use { r ->
                val p = (r[0] as OnnxTensor).floatBuffer.get(0)
                val s = (r[1] as OnnxTensor).floatBuffer
                state = FloatArray(s.remaining()).also { s.get(it) }
                context = x.copyOfRange(x.size - 64, x.size)
                return p
            }
        } finally { inputs.values.forEach { it.close() } }
    }

    override fun close() = session.close()
}

/** Port of edgevoice_core/vad.py Segmenter. vad == null means VAD off: everything is speech. */
class Segmenter(private val vad: SileroVad?, val minSilenceMs: Int = 320) {
    private val threshold = 0.5f; private val negThreshold = 0.35f; private val minSpeechMs = 200; private val padMs = 96
    var pos = 0; private set
    var inSpeech = false; private set
    private var start = 0; private var silence = 0

    fun reset() { pos = 0; inSpeech = false; start = 0; silence = 0; vad?.reset() }

    fun push(frame: FloatArray): List<Pair<String, Int>> {
        val events = mutableListOf<Pair<String, Int>>()
        val p = vad?.prob(frame) ?: 1f
        val sr = 16
        if (!inSpeech && p >= threshold) {
            inSpeech = true; start = maxOf(0, pos - padMs * sr); silence = 0
            events += "start" to start
        } else if (inSpeech) {
            silence = if (p < negThreshold) silence + 512 else 0
            if (silence >= minSilenceMs * sr) {
                val end = pos + 512 - silence + padMs * sr
                if (end - start >= minSpeechMs * sr) events += "end" to end
                inSpeech = false
            }
        }
        pos += 512
        return events
    }

    fun forceEnd() { inSpeech = false }
}
