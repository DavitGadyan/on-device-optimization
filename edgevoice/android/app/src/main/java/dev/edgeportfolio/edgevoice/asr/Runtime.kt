package dev.edgeportfolio.edgevoice.asr

import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession

/** Which execution provider a session really got. Requested is not the same as running: this records the fallback. */
data class ProviderInfo(val requested: String, val active: String, val fallbackReason: String?)

object Ort {
    val env: OrtEnvironment by lazy { OrtEnvironment.getEnvironment() }

    /** QNN first when asked (HTP backend on the Snapdragon NPU), CPU otherwise or when QNN is not in this build or SoC. */
    fun session(bytes: ByteArray, wantQnn: Boolean, threads: Int): Pair<OrtSession, ProviderInfo> {
        if (wantQnn) {
            try {
                val opts = OrtSession.SessionOptions()
                opts.addQnn(mapOf("backend_path" to "libQnnHtp.so", "htp_performance_mode" to "burst"))
                return env.createSession(bytes, opts) to ProviderInfo("QNN (HTP)", "QNN (HTP), CPU fallback per operator", null)
            } catch (t: Throwable) {
                val reason = "QNN unavailable: ${t.message?.lineSequence()?.firstOrNull() ?: t.javaClass.simpleName}"
                val opts = OrtSession.SessionOptions().apply { setIntraOpNumThreads(threads) }
                return env.createSession(bytes, opts) to ProviderInfo("QNN (HTP)", "CPU", reason)
            }
        }
        val opts = OrtSession.SessionOptions().apply { setIntraOpNumThreads(threads) }
        return env.createSession(bytes, opts) to ProviderInfo("CPU", "CPU", null)
    }
}
