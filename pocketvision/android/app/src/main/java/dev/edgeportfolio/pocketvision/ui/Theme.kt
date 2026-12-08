package dev.edgeportfolio.pocketvision.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import dev.edgeportfolio.pocketvision.R

/** Tokens from DESIGN.md (davidgadyan.com match). Green is for live status only; yellow is for focus only. */
object Ink {
    val c900 = Color(0xFF212121)
    val c800 = Color(0xFF2B2C2F)
    val c700 = Color(0xFF313131)
    val c500 = Color(0xFF4D4D4D)
    val c400 = Color(0xFF6F6F6F)
    val c300 = Color(0xFF999999)
    val c200 = Color(0xFFCFCFCF)
    val c100 = Color(0xFFE6E6E6)
}

object Paper {
    val p0 = Color(0xFFFFFFFF)
    val p50 = Color(0xFFFAFAFA)
    val p100 = Color(0xFFF6F6F6)
}

val Accent = Color(0xFF1FAA55)
val Warn = Color(0xFFB26A00)
val Danger = Color(0xFFB3261E)
val Track = Color(0xFFE6E6E6)

@OptIn(ExperimentalTextApi::class)
private fun rubik(weight: Int) = Font(
    R.font.rubik,
    weight = FontWeight(weight),
    variationSettings = FontVariation.Settings(FontVariation.weight(weight)),
)

@OptIn(ExperimentalTextApi::class)
val Rubik = FontFamily(rubik(400), rubik(500), rubik(700), rubik(800))

@Composable
fun PocketVisionTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = lightColorScheme(
            primary = Ink.c900,
            onPrimary = Paper.p0,
            background = Paper.p100,
            surface = Paper.p0,
            onSurface = Ink.c900,
            onBackground = Ink.c900,
        ),
        content = content,
    )
}
