package dev.edgeportfolio.pocketvision.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.sp
import dev.edgeportfolio.pocketvision.inference.Detection
import kotlin.math.max

private data class R(val x: Float, val y: Float, val w: Float, val h: Float) {
    fun hits(o: R) = x < o.x + o.w && o.x < x + w && y < o.y + o.h && o.y < y + h
}

/**
 * Tag placement, port of foundation/ui-kit/src/tags.ts: above the box, inside its top, below, inside its bottom,
 * then steps down inside the box; the first spot in frame that touches no earlier tag wins.
 */
private fun placeTags(boxes: List<R>, sizes: List<Pair<Float, Float>>, frameW: Float, frameH: Float): List<Offset> {
    val gap = 2f
    val placed = ArrayList<R>()
    return boxes.mapIndexed { i, b ->
        val (w, h) = sizes[i]
        fun cx(x: Float) = x.coerceIn(0f, max(frameW - w, 0f))
        val c = mutableListOf(
            R(cx(b.x - gap), b.y - h - gap, w, h),
            R(cx(b.x + gap), b.y + gap, w, h),
            R(cx(b.x - gap), b.y + b.h + gap, w, h),
            R(cx(b.x + gap), b.y + b.h - h - gap, w, h),
        )
        var y = b.y + h + 2 * gap
        while (y + h <= b.y + b.h - gap) { c += R(cx(b.x + gap), y, w, h); y += h + gap }
        val inFrame = { r: R -> r.y >= 0 && r.y + r.h <= frameH }
        val chosen = c.firstOrNull { inFrame(it) && placed.none { p -> p.hits(it) } } ?: c.firstOrNull(inFrame)
            ?: R(cx(b.x + gap), (b.y + gap).coerceIn(0f, max(frameH - h, 0f)), w, h)
        placed += chosen
        Offset(chosen.x, chosen.y)
    }
}

/** Boxes mapped from source pixels onto a cover-fitted view: the same transform as fitTransform(…, "cover"). */
@Composable
fun DetectionOverlay(detections: List<Detection>, sourceW: Int, sourceH: Int, modifier: Modifier = Modifier) {
    val measurer = rememberTextMeasurer()
    val style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color.White)
    Canvas(modifier.fillMaxSize()) {
        if (sourceW <= 0 || sourceH <= 0) return@Canvas
        val scale = max(size.width / sourceW, size.height / sourceH)
        val dx = (size.width - sourceW * scale) / 2
        val dy = (size.height - sourceH * scale) / 2
        val shown = detections.sortedByDescending { it.confidence }.map { d ->
            val l = (d.x1 * scale + dx).coerceAtLeast(0f)
            val t = (d.y1 * scale + dy).coerceAtLeast(0f)
            val r = (d.x2 * scale + dx).coerceAtMost(size.width)
            val b = (d.y2 * scale + dy).coerceAtMost(size.height)
            d to R(l, t, r - l, b - t)
        }.filter { it.second.w >= 4 && it.second.h >= 4 }
        val texts = shown.map { (d, _) -> measurer.measure("${d.className} ${"%.2f".format(d.confidence)}", style) }
        val pad = 8.dp2px(density)
        val sizes = texts.map { it.size.width + 2 * pad to it.size.height + pad }
        val spots = placeTags(shown.map { it.second }, sizes, size.width, size.height)
        shown.forEach { (_, r) ->
            drawRect(Color(0x4D212121), Offset(r.x - 1, r.y - 1), Size(r.w + 2, r.h + 2), style = Stroke(1f))
            drawRect(Color.White, Offset(r.x, r.y), Size(r.w, r.h), style = Stroke(2f * density))
        }
        texts.forEachIndexed { i, t ->
            val o = spots[i]
            drawRect(Ink.c900, o, Size(sizes[i].first, sizes[i].second))
            drawText(t, topLeft = Offset(o.x + pad, o.y + pad / 2))
        }
    }
}

private fun Int.dp2px(density: Float) = this * density
