package dev.edgeportfolio.pocketvision.inference

import kotlin.math.max
import kotlin.math.min

data class Detection(
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float,
    val confidence: Float,
    val classId: Int,
    val className: String,
)

/** Port of decode_detections() for the raw head: (4 + C, anchors), class-aware NMS. */
object Decode {
    fun raw(
        out: FloatArray,
        channels: Int,
        anchors: Int,
        info: LetterboxInfo,
        classNames: List<String>,
        boxesNormalized: Boolean,
        confThreshold: Float = 0.25f,
        iouThreshold: Float = 0.45f,
        maxDet: Int = 300,
    ): List<Detection> {
        val numClasses = channels - 4
        val boxes = ArrayList<FloatArray>()
        val scores = ArrayList<Float>()
        val classes = ArrayList<Int>()
        for (a in 0 until anchors) {
            var best = -1
            var bestScore = -Float.MAX_VALUE
            for (c in 0 until numClasses) {
                val s = out[(4 + c) * anchors + a]
                if (s > bestScore) { bestScore = s; best = c }
            }
            if (bestScore < confThreshold) continue
            var cx = out[a]; var cy = out[anchors + a]; var w = out[2 * anchors + a]; var h = out[3 * anchors + a]
            if (boxesNormalized) {
                cx *= info.dstW; w *= info.dstW; cy *= info.dstH; h *= info.dstH
            }
            boxes += floatArrayOf(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            scores += bestScore
            classes += best
        }
        val keep = classAwareNms(boxes, scores, classes, iouThreshold, maxDet)
        val result = ArrayList<Detection>(keep.size)
        for (i in keep) {
            val b = boxes[i]
            val x1 = ((b[0] - info.padX) / info.scale).toFloat().coerceIn(0f, info.srcW.toFloat())
            val y1 = ((b[1] - info.padY) / info.scale).toFloat().coerceIn(0f, info.srcH.toFloat())
            val x2 = ((b[2] - info.padX) / info.scale).toFloat().coerceIn(0f, info.srcW.toFloat())
            val y2 = ((b[3] - info.padY) / info.scale).toFloat().coerceIn(0f, info.srcH.toFloat())
            if (x2 - x1 < 1 || y2 - y1 < 1) continue
            val cid = classes[i]
            result += Detection(x1, y1, x2, y2, scores[i].coerceIn(0f, 1f), cid, classNames.getOrElse(cid) { cid.toString() })
        }
        return result
    }

    fun iou(a: FloatArray, b: FloatArray): Float {
        val ix = max(0f, min(a[2], b[2]) - max(a[0], b[0]))
        val iy = max(0f, min(a[3], b[3]) - max(a[1], b[1]))
        val inter = ix * iy
        val union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
        return if (union <= 0f) 0f else inter / union
    }

    /** Per-class greedy NMS, highest score first; same result as the Python offset trick. */
    fun classAwareNms(boxes: List<FloatArray>, scores: List<Float>, classes: List<Int>, iouThreshold: Float, maxDet: Int): List<Int> {
        val order = scores.indices.sortedByDescending { scores[it] }
        val kept = ArrayList<Int>()
        val suppressed = BooleanArray(boxes.size)
        for (i in order) {
            if (suppressed[i]) continue
            kept += i
            if (kept.size >= maxDet) break
            for (j in order) {
                if (j == i || suppressed[j] || classes[j] != classes[i]) continue
                if (iou(boxes[i], boxes[j]) > iouThreshold) suppressed[j] = true
            }
        }
        return kept
    }
}
