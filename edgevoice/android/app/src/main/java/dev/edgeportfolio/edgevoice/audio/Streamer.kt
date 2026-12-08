package dev.edgeportfolio.edgevoice.audio

import android.os.SystemClock
import dev.edgeportfolio.edgevoice.asr.AsrResult
import dev.edgeportfolio.edgevoice.asr.Whisper

data class StreamEvent(val kind: String, val text: String = "", val result: AsrResult? = null,
                       val startS: Double = 0.0, val endS: Double = 0.0, val computeMs: Double = 0.0)

/** Port of edgevoice_core/stream.py: VAD utterances, a partial about once a second, a final at end of speech. */
class Streamer(private val whisper: Whisper, private val seg: Segmenter, partialEveryS: Double = 1.0, maxUtteranceS: Double = 15.0,
               warmupMs: Double = 0.0) {
    private val partialEvery = (partialEveryS * 16000).toInt()
    private val maxUtt = (maxUtteranceS * 16000).toInt()
    private var buf = FloatArray(0)
    private var offset = 0
    private var pending = FloatArray(0)
    private var uttStart: Int? = null
    private var lastPartial = 0
    /** Compute time of the last Whisper call. Partials are skipped while it is over half the partial interval,
     *  so a slow device does not queue work and delay the final transcript (the twin always has time for them). */
    private var lastComputeMs = warmupMs  // from the load-time warm-up, so a slow device skips partials from the start
    var partialsSkipped = 0; private set

    fun reset() { seg.reset(); buf = FloatArray(0); offset = 0; pending = FloatArray(0); uttStart = null; lastPartial = 0 }

    fun push(pcm: FloatArray): List<StreamEvent> {
        val events = mutableListOf<StreamEvent>()
        buf += pcm; pending += pcm
        while (pending.size >= 512) {
            val frame = pending.copyOfRange(0, 512); pending = pending.copyOfRange(512, pending.size)
            for ((kind, at) in seg.push(frame)) {
                if (kind == "start") { uttStart = at; lastPartial = at; events += StreamEvent("speech_start", startS = at / 16000.0) }
                else if (kind == "end") uttStart?.let { events += final(it, at) }
            }
            val pos = seg.pos
            val u = uttStart
            if (u != null && seg.inSpeech) {
                if (pos - u >= maxUtt) { events += final(u, pos); uttStart = pos }
                else if (pos - lastPartial >= partialEvery) {
                    lastPartial = pos
                    if (lastComputeMs <= partialEvery / 16.0 * 0.5) events += run("partial", u, pos) else partialsSkipped++
                }
            }
        }
        return events
    }

    fun flush(): List<StreamEvent> {
        val u = uttStart ?: return emptyList()
        if (!seg.inSpeech) return emptyList()
        seg.forceEnd()
        return listOf(final(u, seg.pos))
    }

    private fun slice(a: Int, b: Int) = buf.copyOfRange(maxOf(0, a - offset).coerceAtMost(buf.size), maxOf(0, b - offset).coerceAtMost(buf.size))

    private fun run(kind: String, a: Int, b: Int): StreamEvent {
        val t0 = SystemClock.elapsedRealtimeNanos()
        val r = whisper.transcribe(slice(a, b))
        lastComputeMs = (SystemClock.elapsedRealtimeNanos() - t0) / 1e6
        return StreamEvent(kind, r.text, r, a / 16000.0, b / 16000.0, lastComputeMs)
    }

    private fun final(a: Int, b: Int): StreamEvent {
        val ev = run("final", a, b)
        val cut = b - offset
        if (cut > 0 && cut <= buf.size) { buf = buf.copyOfRange(cut, buf.size); offset = b }
        uttStart = null
        return ev
    }
}
