package dev.edgeportfolio.edgevoice.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import dev.edgeportfolio.edgevoice.bench.Benchmark
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

private val DECISION = mapOf("run" to "Ran", "confirm" to "Waiting for yes", "clarify" to "Did you mean", "ignored" to "No action",
    "cancelled" to "Cancelled", "nothing_pending" to "No action")

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun VoiceScreen(vm: VoiceViewModel, s: VoiceState, onMic: () -> Unit) {
    val emulator = Benchmark.isEmulator
    val mode = when { s.loading -> "loading"; s.source == "mic" -> if (s.speaking) "hearing speech" else "listening"; s.source == "clip" -> "test clip"; else -> "idle" }
    Column(Modifier.fillMaxSize().background(Paper.p100).verticalScroll(rememberScrollState())) {
        Column(Modifier.fillMaxWidth().background(Ink.c800).statusBarsPadding().padding(horizontal = 16.dp, vertical = 14.dp)) {
            Text("EDGEVOICE", style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 24.sp, letterSpacing = 0.16.em, color = Paper.p0))
            Spacer(Modifier.height(12.dp))
            StatusPill("${if (emulator) "Emulator" else "On device"} · $mode", live = s.listening, error = s.error != null && s.provider == null)
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                listOf("whisper-tiny.en", "ONNX Runtime", s.precision, s.provider?.active?.substringBefore(",") ?: "").filter { it.isNotEmpty() }
                    .forEach { Text(it.uppercase(), style = Label.copy(color = Paper.p0, fontSize = 12.sp)) }
            }
        }
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            // ---- Transcript: the subject
            Column(Modifier.fillMaxWidth().heightIn(min = 300.dp).clip(RoundedCornerShape(16.dp)).background(Ink.c800).padding(18.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("TRANSCRIPT", style = Label.copy(color = Ink.c200))
                    Spacer(Modifier.weight(1f))
                    Box(Modifier.width(96.dp).height(6.dp).clip(RoundedCornerShape(3.dp)).background(Color(0x29FFFFFF))) {
                        Box(Modifier.fillMaxWidth().height(6.dp).graphicsLayer { scaleX = (s.level * 2.5f).coerceIn(0f, 1f); transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0f, 0.5f) }.background(Accent))
                    }
                }
                Spacer(Modifier.height(14.dp))
                if (s.lines.isEmpty() && s.partial.isEmpty())
                    Text(if (s.listening) "Listening. Say “start recording” or “show the last inspection”." else "Start the microphone, or play a test clip below. Audio stays on this phone.",
                        style = Body.copy(color = Ink.c200, fontSize = 17.sp, lineHeight = 24.sp))
                s.lines.takeLast(4).forEach { l ->
                    Text(l.text, style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.SemiBold, fontSize = 22.sp, lineHeight = 28.sp, color = Paper.p0))
                    l.confidence?.let { Text("confidence ${"%.2f".format(it)}", style = Muted.copy(color = Ink.c300)) }
                    l.decision?.let { d ->
                        val bar = when (d.kind) { "run" -> Accent; "confirm", "clarify" -> Color(0xFFFFD600); else -> Ink.c400 }
                        Row(Modifier.padding(top = 6.dp).fillMaxWidth().background(Color(0x0FFFFFFF))) {
                            Box(Modifier.width(3.dp).heightIn(min = 40.dp).background(bar))
                            Column(Modifier.padding(horizontal = 10.dp, vertical = 6.dp)) {
                                Text("${DECISION[d.kind]}${d.intent?.let { ": ${it.label}" } ?: ""}", style = Body.copy(color = Paper.p0, fontWeight = FontWeight.Bold, fontSize = 14.sp))
                                Text(l.action ?: d.message, style = Body.copy(color = Ink.c100, fontSize = 14.sp))
                            }
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                }
                if (s.partial.isNotEmpty()) Text(s.partial, style = TextStyle(fontFamily = Rubik, fontSize = 20.sp, color = Ink.c300))
                Spacer(Modifier.height(10.dp))
                SquareButton(if (s.source == "mic") "Stop microphone" else "Start microphone", { if (s.source == "mic") vm.stopListening() else onMic() },
                    enabled = !s.loading && s.source != "clip", filled = false, modifier = Modifier.background(Paper.p0))
            }

            // ---- Test clips
            Text("TEST CLIPS", style = Label)
            Text("Synthetic voices, played through the same VAD, Whisper and command path as the microphone.", style = Muted)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                s.clips.filter { it.voice == "Samantha" }.forEach { c -> Chip(c.text.removeSuffix("."), on = false) { vm.playClip(c) } }
            }

            // ---- Machine state and commands
            Card(Modifier.fillMaxWidth()) {
                Column {
                    SectionTitle("Machine", size = 22)
                    Spacer(Modifier.height(12.dp))
                    Row {
                        Column(Modifier.weight(1f)) { Text("RECORDING", style = Label); Text(if (s.recording) "On" else "Off", style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.ExtraBold, fontSize = 30.sp, color = if (s.recording) Ink.c900 else Ink.c400)) }
                        Column(Modifier.weight(1f)) { Text("PROCESS", style = Label); Text(if (s.process == "running") "Running" else "Stopped", style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.ExtraBold, fontSize = 30.sp, color = if (s.process == "running") Ink.c900 else Danger)) }
                    }
                }
            }

            // ---- Strip: the utterance's journey
            val r = s.last?.result
            if (r != null) Text("Last utterance, ${"%.1f".format(s.last.endS - s.last.startS)} s of speech, real-time factor ${"%.2f".format(r.rtf)}.", style = Muted)
            Strip(listOf("End wait" to (if (r != null && s.vad) 320.0 else null), "Features" to r?.featuresMs, "Encoder" to r?.encoderMs, "Decoder" to r?.decoderMs, "Intent" to s.intentMs))

            // ---- Settings and diagnostics
            SectionTitle("Diagnostics")
            Card(Modifier.fillMaxWidth()) {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Facts(listOf(
                        "Provider" to s.provider?.active,
                        "Requested" to s.provider?.requested,
                        "Fallback" to (s.provider?.fallbackReason ?: "none"),
                        "Precision" to s.precision.uppercase(),
                        "Audio" to "16 kHz mono PCM16, 320 ms chunks, VAD frame 32 ms",
                        "VAD" to if (s.vad) "Silero v5, ends after 320 ms of silence" else "off",
                        "Threads" to VoiceViewModel.THREADS.toString(),
                    ))
                    Text("MODEL PRECISION", style = Label)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) { Chip("INT8", on = s.precision == "int8") { if (!s.loading) vm.load(precision = "int8") } }
                    Text("FP32 is not bundled (the decoder alone is 198 MB); its accuracy and speed are compared on the desktop twin.", style = Muted)
                    Text("EXECUTION PROVIDER", style = Label)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Chip("CPU", on = !s.wantQnn) { if (!s.loading) vm.load(wantQnn = false) }
                        Chip("QNN (NPU)", on = s.wantQnn) { if (!s.loading) vm.load(wantQnn = true) }
                    }
                    Text("VOICE ACTIVITY DETECTION", style = Label)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) { Chip("On", on = s.vad) { if (!s.loading) vm.load(vadOn = true) }; Chip("Off", on = !s.vad) { if (!s.loading) vm.load(vadOn = false) } }
                }
            }

            // ---- Benchmark record
            SectionTitle(if (emulator) "Emulator record" else "Device record")
            Text(if (emulator) "Runs on the development machine through the emulator, so it is filed with the twin records, not as a phone result." else "Every test clip transcribed once after a warm-up; real-time factor and command accuracy.", style = Muted)
            Card(Modifier.fillMaxWidth(), dark = !emulator) {
                Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    SquareButton(if (s.benchmarking) "Benchmark running" else "Run benchmark", vm::runBenchmark, enabled = !s.benchmarking && !s.loading, filled = emulator)
                    if (s.records.isEmpty()) Text(if (emulator) "No run recorded on this emulator yet." else "No run recorded on this device yet.", style = Muted.copy(color = if (emulator) Ink.c400 else Ink.c200))
                    s.records.take(3).forEach { rec ->
                        Facts(listOf(
                            "Model" to "${rec.model_name} ${rec.precision.uppercase()}, ${rec.provider}",
                            "Median" to "${ms(rec.latency.median_ms)} ms per clip",
                            "p95" to "${ms(rec.latency.p95_ms)} ms",
                            "Real-time factor" to rec.throughput?.let { "%.3f".format(it) },
                            "Commands" to rec.accuracy["intent_accuracy"]?.let { "%.0f %% correct".format(it * 100) },
                            "Recorded" to DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm 'UTC'").withZone(ZoneOffset.UTC).format(Instant.parse(rec.recorded_at)),
                        ), dark = !emulator)
                    }
                }
            }
            (s.error ?: s.message)?.let { msg -> Clickable(vm::dismiss) { Text(msg, style = Body.copy(color = if (s.error != null) Danger else Ink.c900), modifier = Modifier.fillMaxWidth().background(Paper.p0).padding(14.dp)) } }
            Spacer(Modifier.navigationBarsPadding().height(24.dp))
        }
    }
}

@Composable
private fun Strip(stages: List<Pair<String, Double?>>) {
    val total = stages.sumOf { it.second ?: 0.0 }.takeIf { it > 0 } ?: 1.0
    Card(Modifier.fillMaxWidth()) {
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            stages.forEach { (name, v) ->
                val emph = name == "Encoder"
                val fg = if (emph) Paper.p0 else Ink.c900
                Column(Modifier.fillMaxWidth().background(if (emph) Ink.c800 else Paper.p0).padding(horizontal = 6.dp, vertical = 10.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(name.uppercase(), style = Label.copy(fontSize = 13.sp, color = if (emph) Paper.p0 else Ink.c400))
                        Spacer(Modifier.weight(1f))
                        Text(ms(v)?.let { "$it MS" } ?: "waiting for speech",
                            style = if (v == null) Muted.copy(color = if (emph) Ink.c300 else Ink.c400) else TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 22.sp, color = fg))
                    }
                    Spacer(Modifier.height(8.dp))
                    Box(Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)).background(if (emph) Ink.c500 else Track)) {
                        Box(Modifier.fillMaxWidth(if (v == null) 0f else ((v / total).toFloat()).coerceIn(0.02f, 1f)).height(6.dp).background(fg))
                    }
                }
            }
        }
    }
}
