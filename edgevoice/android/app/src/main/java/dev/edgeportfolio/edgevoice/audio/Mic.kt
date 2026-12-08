package dev.edgeportfolio.edgevoice.audio

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/** AudioRecord at 16 kHz mono PCM16, delivered in fixed chunks (320 ms by default) as floats. */
class Mic(private val chunkMs: Int = 320) {
    private var job: Job? = null
    private var record: AudioRecord? = null

    @SuppressLint("MissingPermission") // the caller asks for RECORD_AUDIO first
    fun start(scope: CoroutineScope, onChunk: (FloatArray, Float) -> Unit, onError: (String) -> Unit) {
        val samples = 16 * chunkMs
        val min = AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val r = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, 16000, AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT, maxOf(min, samples * 4))
        if (r.state != AudioRecord.STATE_INITIALIZED) { onError("The microphone could not be opened."); r.release(); return }
        record = r
        r.startRecording()
        job = scope.launch(Dispatchers.IO) {
            val buf = ShortArray(samples)
            while (isActive) {
                var n = 0
                while (n < samples && isActive) { val k = r.read(buf, n, samples - n); if (k <= 0) break; n += k }
                if (n < samples) continue
                var peak = 0f
                val f = FloatArray(samples) { val v = buf[it] / 32768f; if (kotlin.math.abs(v) > peak) peak = kotlin.math.abs(v); v }
                onChunk(f, peak)
            }
        }
    }

    fun stop() {
        job?.cancel(); job = null
        record?.run { runCatching { stop() }; release() }
        record = null
    }
}
