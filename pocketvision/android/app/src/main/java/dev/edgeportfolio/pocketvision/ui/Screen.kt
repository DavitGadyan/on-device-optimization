package dev.edgeportfolio.pocketvision.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import dev.edgeportfolio.pocketvision.bench.Benchmark
import dev.edgeportfolio.pocketvision.bench.BenchmarkRecord
import dev.edgeportfolio.pocketvision.camera.CameraFeed
import dev.edgeportfolio.pocketvision.inference.DelegateChoice
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

private const val P95_MIN_FRAMES = 20

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PocketVisionScreen(vm: PocketVisionViewModel, state: UiState, onStartCamera: () -> Unit) {
    val meta = state.active?.meta
    val emulator = Benchmark.isEmulator
    val mode = when {
        state.loading -> "loading"
        state.source == Source.CAMERA && state.frozen -> "frozen"
        state.source == Source.CAMERA -> "live"
        else -> "sample"
    }
    val reading = state.reading
    val shown = reading?.detections?.filter { it.className !in state.hidden }.orEmpty()

    // Overlay cost: from the frame's result arriving to the first frame drawn with its boxes.
    LaunchedEffect(reading?.id) {
        val r = reading ?: return@LaunchedEffect
        val start = System.nanoTime()
        withFrameNanos { }
        vm.overlayDrawn(r.id, (System.nanoTime() - start) / 1e6)
    }

    Column(Modifier.fillMaxSize().background(Paper.p100).verticalScroll(rememberScrollState())) {
        // ---- App bar: what is running
        Column(Modifier.fillMaxWidth().background(Ink.c800).statusBarsPadding().padding(horizontal = 16.dp, vertical = 14.dp)) {
            Text("POCKETVISION", style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 24.sp, letterSpacing = 0.16.em, color = Paper.p0))
            Spacer(Modifier.height(12.dp))
            StatusPill("${if (emulator) "Emulator" else "On device"} · $mode", live = !state.loading && !state.frozen && state.error == null, error = state.error != null && state.active == null)
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(18.dp)) {
                val id = if (meta == null) emptyList() else listOf(meta.model_name, "LiteRT", meta.precision, "${meta.inputHw.second} x ${meta.inputHw.first}")
                id.forEach { Text(it.uppercase(), style = Label.copy(color = Paper.p0, fontSize = 12.sp)) }
            }
        }

        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            // ---- Feed: the subject. Nothing covers it.
            val aspect = when {
                state.source == Source.SAMPLE && state.sampleBitmap != null -> state.sampleBitmap.width.toFloat() / state.sampleBitmap.height
                reading != null && reading.sourceH > 0 -> reading.sourceW.toFloat() / reading.sourceH
                else -> 3f / 4f
            }
            Box(Modifier.fillMaxWidth().aspectRatio(aspect.coerceIn(0.5f, 2.2f)).clip(RoundedCornerShape(16.dp)).background(Ink.c900)) {
                when {
                    state.source == Source.CAMERA && state.frozen && state.frozenBitmap != null ->
                        Image(state.frozenBitmap.asImageBitmap(), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
                    state.source == Source.CAMERA -> CameraFeed(vm::analyze, Modifier.fillMaxSize())
                    state.sampleBitmap != null ->
                        Image(state.sampleBitmap.asImageBitmap(), "Sample desk photo", Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
                }
                if (reading != null) DetectionOverlay(shown, reading.sourceW, reading.sourceH)
                if (state.loading) Text("Loading model", style = Body.copy(color = Paper.p0), modifier = Modifier.align(Alignment.Center))
            }

            // ---- Counts
            Card(Modifier.fillMaxWidth()) {
                Column {
                    SectionTitle("Counts", size = 24)
                    Spacer(Modifier.height(14.dp))
                    val counts = shown.groupingBy { it.className }.eachCount().entries.sortedWith(compareBy({ -it.value }, { it.key }))
                    if (reading == null) Text("Counts appear once the first frame has been processed.", style = Body.copy(color = Ink.c400))
                    else if (counts.isEmpty()) Text("Nothing detected above ${"%.2f".format(state.confidence)} confidence.", style = Body.copy(color = Ink.c400))
                    counts.take(4).forEach { (name, n) ->
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("$n", style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.ExtraBold, fontSize = 44.sp, color = Ink.c900), modifier = Modifier.width(56.dp))
                            Text(name.uppercase(), style = TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 18.sp, letterSpacing = 0.18.em, color = Ink.c900))
                        }
                    }
                    if (counts.size > 4) Text("and ${counts.size - 4} more ${if (counts.size - 4 == 1) "class" else "classes"}", style = Muted)
                }
            }

            // ---- Pipeline strip: the frame's journey, inference in charcoal
            if (reading != null) {
                val where = if (state.source == Source.CAMERA) (if (state.frozen) "frozen" else "live camera") else "sample image"
                Text("Last frame, $where. Model warmed with ${PocketVisionViewModel.WARMUP} runs on load.", style = Muted)
            }
            PipelineStrip(reading)

            // ---- Controls
            FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                if (state.source == Source.CAMERA) SquareButton("Use sample", vm::useSample)
                else SquareButton("Start camera", onStartCamera, enabled = !state.loading)
                SquareButton(if (state.frozen) "Resume" else "Freeze frame", vm::toggleFreeze, enabled = state.source == Source.CAMERA)
                SquareButton("Save frame", vm::saveAnnotated, enabled = reading != null)
            }
            Column {
                Text("CONFIDENCE  ${"%.2f".format(state.confidence)}", style = Label)
                Slider(state.confidence, { vm.setConfidence((it * 20).toInt() / 20f) }, valueRange = 0.05f..0.95f, steps = 17,
                    colors = SliderDefaults.colors(thumbColor = Ink.c900, activeTrackColor = Ink.c900, inactiveTrackColor = Track))
            }
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("MODEL VARIANT", style = Label)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    state.models.forEach { m -> Chip(m.meta.precision.uppercase(), on = m.artifact == state.active?.artifact) { if (!state.loading) vm.select(m) } }
                }
                Text("DELEGATE", style = Label)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    DelegateChoice.entries.forEach { d -> Chip(d.label, on = d == state.delegate) { if (!state.loading) vm.setDelegate(d) } }
                }
            }
            if (state.seen.isNotEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("SHOW CLASSES", style = Label)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        state.seen.forEach { c -> Chip(c, on = c !in state.hidden) { vm.toggleClass(c) } }
                    }
                }
            }
            (state.error ?: state.message)?.let { msg ->
                Clickable(vm::dismissMessage) {
                    Text(msg, style = Body.copy(color = if (state.error != null) Danger else Ink.c900), modifier = Modifier.fillMaxWidth().background(Paper.p0).padding(14.dp))
                }
            }

            Sections(vm, state, emulator)
            Spacer(Modifier.navigationBarsPadding().height(24.dp))
        }
    }
}

@Composable
private fun PipelineStrip(reading: FrameReading?) {
    val stages = listOf(
        "Capture" to reading?.captureMs, "Letterbox" to reading?.letterboxMs, "Inference" to reading?.inferenceMs,
        "Decode" to reading?.decodeMs, "Overlay" to reading?.overlayMs,
    )
    val total = stages.sumOf { it.second ?: 0.0 }.takeIf { it > 0 } ?: 1.0
    Card(Modifier.fillMaxWidth()) {
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            stages.forEach { (name, v) ->
                val emph = name == "Inference"
                val fg = if (emph) Paper.p0 else Ink.c900
                Column(Modifier.fillMaxWidth().background(if (emph) Ink.c800 else Paper.p0).padding(horizontal = 6.dp, vertical = 10.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(name.uppercase(), style = Label.copy(fontSize = 13.sp, color = if (emph) Paper.p0 else Ink.c400))
                        Spacer(Modifier.weight(1f))
                        Text(ms(v)?.let { "$it MS" } ?: "waiting for a frame",
                            style = if (v == null) Muted.copy(color = if (emph) Ink.c300 else Ink.c400)
                            else TextStyle(fontFamily = Rubik, fontWeight = FontWeight.Bold, fontSize = 22.sp, color = fg))
                    }
                    Spacer(Modifier.height(8.dp))
                    Box(Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)).background(if (emph) Ink.c500 else Track)) {
                        val share = ((v ?: 0.0) / total).toFloat().coerceIn(0f, 1f)
                        Box(Modifier.fillMaxWidth(if (v == null) 0f else share.coerceAtLeast(0.02f)).height(6.dp).background(fg))
                    }
                }
            }
        }
    }
}

@Composable
private fun Sections(vm: PocketVisionViewModel, state: UiState, emulator: Boolean) {
    Spacer(Modifier.height(16.dp))
    SectionTitle("Variants")
    Text("One checkpoint, exported at each precision. Accuracy is scored on the same frozen 500-image COCO split for every variant.", style = Muted)
    Card(Modifier.fillMaxWidth()) {
        Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            state.models.forEach { m ->
                Column {
                    Text(m.artifact + if (m.artifact == state.active?.artifact) "  (running)" else "", style = Body.copy(fontWeight = FontWeight.Bold, fontSize = 14.sp))
                    Spacer(Modifier.height(6.dp))
                    Facts(listOf(
                        "Precision" to m.meta.precision.uppercase(),
                        "File size" to "%.2f MB".format(m.meta.size_bytes / 1e6),
                        "mAP50" to m.map50?.let { "%.3f".format(it) },
                        "mAP50-95" to m.map5095?.let { "%.3f".format(it) },
                    ))
                }
            }
        }
    }

    SectionTitle(if (emulator) "Emulator record" else "Device record")
    Text(
        if (emulator) "Model-only latency on this Android emulator. It runs on the development machine, so it is not a device result and is filed with the twin records."
        else "Model-only latency recorded on this phone: 20 warm-up runs, then 100 timed runs.",
        style = Muted,
    )
    Card(Modifier.fillMaxWidth(), dark = !emulator) {
        Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            SquareButton(if (state.benchmarking) "Benchmark running" else "Run benchmark", vm::runBenchmark,
                enabled = !state.benchmarking && !state.loading && state.active != null, filled = emulator)
            val records = state.records
            state.models.forEach { m ->
                val r: BenchmarkRecord? = records.firstOrNull { it.artifact_sha256 == m.meta.sha256 }
                Column {
                    Text(m.artifact, style = Body.copy(fontWeight = FontWeight.Bold, fontSize = 14.sp, color = if (emulator) Ink.c900 else Paper.p0))
                    Spacer(Modifier.height(6.dp))
                    if (r == null) Text(if (emulator) "No run recorded on this emulator yet." else "No run recorded on this device yet.",
                        style = Muted.copy(color = if (emulator) Ink.c400 else Ink.c200))
                    else Facts(listOf(
                        "Runtime" to "${r.runtime} ${r.runtime_version}, ${r.provider}",
                        "Median" to "${ms(r.latency.median_ms)} ms",
                        "p95" to "${ms(r.latency.p95_ms)} ms",
                        "FPS" to r.throughput?.let { "%.1f".format(it) },
                        "Runs" to "${r.measured_iterations} (+${r.warmup_iterations} warm-up)",
                        "Recorded" to DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm 'UTC'").withZone(ZoneOffset.UTC).format(Instant.parse(r.recorded_at)),
                    ), dark = !emulator)
                }
            }
        }
    }

    SectionTitle("Model")
    Card(Modifier.fillMaxWidth()) {
        val meta = state.active?.meta
        val rt = state.runtime
        Facts(listOf(
            "Name" to meta?.model_name,
            "Version" to meta?.model_version,
            "Artifact" to state.active?.artifact,
            "Input" to meta?.let { "${it.input_shape.joinToString(" x ")}, ${it.layout}, ${it.input_dtype}" },
            "SHA-256" to meta?.sha256,
            "Classes" to meta?.class_names?.size?.toString(),
            "Runtime" to rt?.let { "${it.runtime} ${it.runtimeVersion}" },
            "Delegate" to rt?.provider,
            "Fallback" to (rt?.fallbackReason ?: "none"),
            "Threads" to (rt?.threads?.toString() ?: "set by delegate"),
            "Licence" to meta?.license,
        ))
    }

    SectionTitle("Session")
    Card(Modifier.fillMaxWidth()) {
        val inf = state.inference.sorted()
        val n = inf.size
        Facts(listOf(
            "Frames" to state.frames.toString(),
            "Inference, median" to (if (n > 0) "${ms(Benchmark.percentile(inf, 50.0))} ms over $n ${if (n == 1) "frame" else "frames"}" else null),
            "Inference, p95" to (if (n >= P95_MIN_FRAMES) "${ms(Benchmark.percentile(inf, 95.0))} ms over $n frames"
                else if (n > 0) "$NOT_MEASURED (needs $P95_MIN_FRAMES frames, has $n)" else null),
            "Peak per class" to state.peak.entries.sortedByDescending { it.value }.joinToString(", ") { "${it.value} ${it.key}" }.ifEmpty { "nothing counted yet" },
        ))
    }

    SectionTitle("How this is measured")
    Text(
        "Capture is CameraX handing over the frame and its conversion to an upright bitmap (zero for the sample image). " +
            "Letterbox is resizing and padding to the model input and building the tensor. Inference is the LiteRT interpreter call alone. " +
            "Decode turns the output tensor into boxes in frame pixels. Overlay is the time from the answer to the next drawn frame. " +
            "Benchmark numbers come only from records this app writes; anything else reads \"$NOT_MEASURED\".",
        style = Body.copy(fontSize = 14.sp, color = Ink.c500),
    )
}
