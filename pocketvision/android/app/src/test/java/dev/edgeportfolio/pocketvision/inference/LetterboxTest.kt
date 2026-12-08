package dev.edgeportfolio.pocketvision.inference

import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** The Kotlin letterbox must match the Python one on the shared test vectors. */
class LetterboxTest {
    private val vectors = JSONArray(File("../../../foundation/shared/tests/vectors/letterbox.json").readText())

    @Test
    fun matchesSharedVectors() {
        for (i in 0 until vectors.length()) {
            val v = vectors.getJSONObject(i)
            val info = Letterbox.params(v.getInt("src_w"), v.getInt("src_h"), v.getInt("dst_w"), v.getInt("dst_h"))
            val case = v.toString()
            assertEquals(case, v.getDouble("scale"), info.scale, 1e-9)
            assertEquals(case, v.getInt("new_w"), info.newW)
            assertEquals(case, v.getInt("new_h"), info.newH)
            assertEquals(case, v.getInt("pad_left").toDouble(), info.padX, 0.0)
            assertEquals(case, v.getInt("pad_top").toDouble(), info.padY, 0.0)
        }
    }
}
