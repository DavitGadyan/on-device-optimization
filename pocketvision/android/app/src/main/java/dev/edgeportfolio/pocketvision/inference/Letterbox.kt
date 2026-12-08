package dev.edgeportfolio.pocketvision.inference

import kotlin.math.min
import kotlin.math.round

/**
 * Letterbox arithmetic, a line-by-line port of foundation/shared/edge_shared/preprocessing.py.
 * Python's round() is round-half-to-even; kotlin.math.round is the same rule.
 */
data class LetterboxInfo(
    val scale: Double,
    val padX: Double,
    val padY: Double,
    val srcW: Int,
    val srcH: Int,
    val dstW: Int,
    val dstH: Int,
    val newW: Int,
    val newH: Int,
)

object Letterbox {
    const val PAD_VALUE = 114

    fun params(srcW: Int, srcH: Int, dstW: Int, dstH: Int): LetterboxInfo {
        val scale = min(dstW.toDouble() / srcW, dstH.toDouble() / srcH)
        val newW = round(srcW * scale).toInt()
        val newH = round(srcH * scale).toInt()
        // Same rounding as Ultralytics: the -0.1 bias puts the odd pixel bottom/right.
        val left = round((dstW - newW) / 2.0 - 0.1)
        val top = round((dstH - newH) / 2.0 - 0.1)
        return LetterboxInfo(scale, left, top, srcW, srcH, dstW, dstH, newW, newH)
    }
}
