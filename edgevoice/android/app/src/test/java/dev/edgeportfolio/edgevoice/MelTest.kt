package dev.edgeportfolio.edgevoice

import dev.edgeportfolio.edgevoice.asr.Mel
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** The Kotlin log-mel must equal the Python reference (which matches the Hugging Face extractor). */
class MelTest {
    @Test
    fun matchesPythonReference() {
        val filtersJson = JSONObject(File("../../../artifacts/edgevoice/mel_filters_80x201.json").readText()).getJSONArray("data")
        val filters = FloatArray(filtersJson.length()) { filtersJson.getDouble(it).toFloat() }
        val v = JSONObject(File("../../../edgevoice/core/tests/vectors/mel.json").readText())
        val a = v.getJSONArray("audio")
        val audio = FloatArray(a.length()) { a.getDouble(it).toFloat() }
        val mel = Mel(filters).compute(audio)
        val frames = v.getJSONArray("frames")
        val expected = v.getJSONObject("mel")
        var worst = 0.0
        for (i in 0 until frames.length()) {
            val f = frames.getInt(i)
            val col = expected.getJSONArray(f.toString())
            for (m in 0 until 80) worst = maxOf(worst, kotlin.math.abs(col.getDouble(m) - mel[m * Mel.FRAMES + f]))
        }
        assertEquals("largest difference to the Python features", 0.0, worst, 2e-3)
    }
}
