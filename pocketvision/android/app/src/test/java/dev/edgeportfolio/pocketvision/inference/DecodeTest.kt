package dev.edgeportfolio.pocketvision.inference

import org.junit.Assert.assertEquals
import org.junit.Test

class DecodeTest {
    private val names = listOf("person", "cup")
    private val info = Letterbox.params(640, 640, 640, 640)

    /** Raw head layout (4 + C, anchors); anchors 0 and 1 overlap and share a class, anchor 2 is another class. */
    private fun head(vararg anchors: FloatArray): FloatArray {
        val n = anchors.size
        val out = FloatArray(6 * n)
        anchors.forEachIndexed { a, v -> for (c in 0 until 6) out[c * n + a] = v[c] }
        return out
    }

    @Test
    fun nmsKeepsBestPerClassAndOtherClasses() {
        val out = head(
            floatArrayOf(100f, 100f, 50f, 50f, 0.9f, 0.1f),
            floatArrayOf(102f, 101f, 50f, 50f, 0.8f, 0.1f),
            floatArrayOf(101f, 100f, 50f, 50f, 0.1f, 0.7f),
        )
        val dets = Decode.raw(out, 6, 3, info, names, boxesNormalized = false)
        assertEquals(listOf("person", "cup"), dets.map { it.className })
        assertEquals(0.9f, dets[0].confidence, 1e-6f)
        assertEquals(75f, dets[0].x1, 1e-4f)
    }

    @Test
    fun normalizedBoxesAreScaledToInput() {
        val out = head(floatArrayOf(0.5f, 0.5f, 0.25f, 0.25f, 0.9f, 0f))
        val d = Decode.raw(out, 6, 1, info, names, boxesNormalized = true).single()
        assertEquals(240f, d.x1, 1e-3f)
        assertEquals(400f, d.y2, 1e-3f)
    }

    @Test
    fun belowThresholdIsDropped() {
        val out = head(floatArrayOf(100f, 100f, 50f, 50f, 0.2f, 0.1f))
        assertEquals(0, Decode.raw(out, 6, 1, info, names, boxesNormalized = false).size)
    }
}
