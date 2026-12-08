package dev.edgeportfolio.pocketvision.ui

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp

const val NOT_MEASURED = "not yet measured"

val Label = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 11.sp, letterSpacing = 0.175.em, color = Ink.c400)
val Body = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Normal, fontSize = 15.sp, lineHeight = 22.sp, color = Ink.c900)
val Muted = Body.copy(color = Ink.c400, fontSize = 13.sp, lineHeight = 18.sp)

fun ms(v: Double?): String? = v?.takeIf { it.isFinite() }?.let { if (it >= 100) "%.0f".format(it) else "%.1f".format(it) }

/** Card: white, one soft shadow, round container (DESIGN.md "One Shadow", "Round Container"). */
@Composable
fun Card(modifier: Modifier = Modifier, dark: Boolean = false, content: @Composable () -> Unit) {
    Box(
        modifier
            .shadow(6.dp, RoundedCornerShape(22.dp), ambientColor = Color(0x14000000), spotColor = Color(0x14000000))
            .clip(RoundedCornerShape(22.dp))
            .background(if (dark) Ink.c700 else Paper.p0)
            .padding(20.dp),
    ) { content() }
}

/** Bold, tracked, uppercase title under a short thick rule. */
@Composable
fun SectionTitle(text: String, size: Int = 26, dark: Boolean = false) {
    Column {
        Box(Modifier.width(48.dp).height(5.dp).background(if (dark) Paper.p0 else Ink.c400))
        Spacer(Modifier.height(12.dp))
        Text(text.uppercase(), style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = size.sp,
            letterSpacing = 0.12.em, color = if (dark) Paper.p0 else Ink.c400))
    }
}

/** Status is always a dot plus words, never colour alone. Live breathes; nothing else moves. */
@Composable
fun StatusPill(label: String, live: Boolean, error: Boolean = false) {
    val pulse by rememberInfiniteTransition(label = "live").animateFloat(1f, 0.45f,
        infiniteRepeatable(tween(1200), RepeatMode.Reverse), label = "dot")
    Row(
        Modifier.border(2.dp, Paper.p0, RoundedCornerShape(50)).padding(horizontal = 12.dp, vertical = 6.dp)
            .semantics { contentDescription = label },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val dot = Modifier.size(10.dp).clip(CircleShape)
        when {
            error -> Box(dot.background(Danger))
            live -> Box(dot.graphicsLayer { alpha = pulse }.background(Accent))
            else -> Box(dot.border(2.dp, Paper.p0, CircleShape))
        }
        Spacer(Modifier.width(8.dp))
        Text(label.uppercase(), style = Label.copy(color = Paper.p0, fontSize = 12.sp, letterSpacing = 0.12.em), maxLines = 1)
    }
}

/** Square control (DESIGN.md "Square Control"). */
@Composable
fun SquareButton(text: String, onClick: () -> Unit, enabled: Boolean = true, filled: Boolean = false, modifier: Modifier = Modifier) {
    Box(
        modifier
            .heightIn(min = 44.dp)
            .alpha(if (enabled) 1f else 0.4f)
            .border(2.dp, Ink.c900)
            .background(if (filled) Ink.c900 else Color.Transparent)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 12.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text.uppercase(), style = Label.copy(color = if (filled) Paper.p0 else Ink.c900), maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun Chip(text: String, on: Boolean, onClick: () -> Unit) {
    Box(
        Modifier
            .heightIn(min = 36.dp)
            .border(2.dp, if (on) Ink.c500 else Ink.c300)
            .background(if (on) Ink.c500 else Color.Transparent)
            .clickable(role = Role.Checkbox, onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center,
    ) { Text(text, style = Body.copy(fontSize = 13.sp, fontWeight = FontWeight.Medium, color = if (on) Paper.p0 else Ink.c400)) }
}

/** A recorded value, or the words saying it was not measured. Never an estimate. */
@Composable
fun Measured(value: String?, unit: String = "", style: TextStyle = Body) {
    if (value == null) Text(NOT_MEASURED, style = style.copy(color = Ink.c400, fontWeight = FontWeight.Normal))
    else Text(if (unit.isEmpty()) value else "$value $unit", style = style)
}

@Composable
fun Facts(rows: List<Pair<String, String?>>, dark: Boolean = false) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        rows.forEach { (k, v) ->
            Row(Modifier.fillMaxWidth()) {
                Text(k.uppercase(), style = Label.copy(color = if (dark) Ink.c200 else Ink.c400), modifier = Modifier.width(120.dp).padding(top = 3.dp))
                Measured(v, style = Body.copy(fontSize = 14.sp, color = if (dark) Paper.p0 else Ink.c900))
            }
        }
    }
}

@Composable
fun Clickable(onClick: () -> Unit, content: @Composable () -> Unit) = Box(Modifier.clickable(onClick = onClick)) { content() }
