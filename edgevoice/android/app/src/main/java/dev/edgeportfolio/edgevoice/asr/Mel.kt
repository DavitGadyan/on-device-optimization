package dev.edgeportfolio.edgevoice.asr

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.sin

/**
 * Whisper log-mel, port of edgevoice_core/features.py: 400-point periodic Hann, hop 160, centred reflect padding,
 * power spectrum, 80 mel bands (the exported filter matrix), log10, dynamic range 8, (x + 4) / 4. Output (80, 3000).
 * Frames that only see the zero padding after the audio are computed once: their spectrum is zero.
 */
class Mel(private val filters: FloatArray /* 80 x 201, row-major */) {
    companion object {
        const val N_FFT = 400
        const val HOP = 160
        const val BINS = 201
        const val MELS = 80
        const val FRAMES = 3000
        const val SAMPLES = 480000
    }

    private val window = FloatArray(N_FFT) { (0.5 - 0.5 * cos(2 * PI * it / N_FFT)).toFloat() }
    private val cosT = FloatArray(BINS * N_FFT) { val k = it / N_FFT; val n = it % N_FFT; cos(2 * PI * k * n / N_FFT).toFloat() }
    private val sinT = FloatArray(BINS * N_FFT) { val k = it / N_FFT; val n = it % N_FFT; sin(2 * PI * k * n / N_FFT).toFloat() }

    fun compute(audio: FloatArray): FloatArray {
        val n = minOf(audio.size, SAMPLES)
        val half = N_FFT / 2
        // Reflect-padded signal value at padded index p (signal is audio[0..n) followed by zeros up to SAMPLES).
        fun x(p: Int): Float {
            var i = p - half
            if (i < 0) i = -i
            if (i >= SAMPLES) i = 2 * (SAMPLES - 1) - i
            return if (i < n) audio[i] else 0f
        }
        val out = FloatArray(MELS * FRAMES)
        val frame = FloatArray(N_FFT)
        val power = FloatArray(BINS)
        // Last frame whose window can touch real audio; later frames are all-zero (except the reflected tail, also zero).
        val lastReal = minOf(FRAMES - 1, (n + half) / HOP + 1)
        for (t in 0 until FRAMES) {
            if (t > lastReal) {
                for (m in 0 until MELS) out[m * FRAMES + t] = 0f
                continue
            }
            for (i in 0 until N_FFT) frame[i] = x(t * HOP + i) * window[i]
            for (k in 0 until BINS) {
                var re = 0f; var im = 0f
                val base = k * N_FFT
                for (i in 0 until N_FFT) { re += frame[i] * cosT[base + i]; im -= frame[i] * sinT[base + i] }
                power[k] = re * re + im * im
            }
            for (m in 0 until MELS) {
                var s = 0f
                val base = m * BINS
                for (k in 0 until BINS) s += filters[base + k] * power[k]
                out[m * FRAMES + t] = s
            }
        }
        var maxLog = -Float.MAX_VALUE
        for (i in out.indices) { val v = log10(max(out[i], 1e-10f)); out[i] = v; if (v > maxLog) maxLog = v }
        for (i in out.indices) out[i] = (max(out[i], maxLog - 8f) + 4f) / 4f
        return out
    }
}
