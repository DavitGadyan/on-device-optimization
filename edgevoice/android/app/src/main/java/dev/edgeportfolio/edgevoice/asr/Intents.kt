package dev.edgeportfolio.edgevoice.asr

/**
 * Port of edgevoice/core/edgevoice_core/intents.py. Scores must match the Python reference exactly
 * (test vectors in edgevoice/core/tests/vectors/intents.json), so the phone and the twin act the same.
 */
data class Intent(val name: String, val label: String, val phrases: List<String>, val confirm: Boolean = false)

data class Decision(val kind: String, val intent: Intent?, val confidence: Double, val message: String)

object Grammar {
    val INTENTS = listOf(
        Intent("start_recording", "Start recording", listOf("start recording", "begin recording", "record", "start the recording")),
        Intent("stop_recording", "Stop recording", listOf("stop recording", "end recording", "finish recording")),
        Intent("show_last_inspection", "Show the last inspection", listOf("show last inspection", "show me last inspection", "open last inspection", "last inspection")),
        Intent("count_boxes", "Count the boxes", listOf("count boxes", "count the boxes", "how many boxes")),
        Intent("translate_sentence", "Translate this sentence", listOf("translate this sentence", "translate this", "translate")),
        Intent("stop_process", "Stop the process", listOf("stop process", "stop the process", "halt process", "emergency stop process"), confirm = true),
    )
    private val NUMBERS = mapOf("zero" to "0", "one" to "1", "two" to "2", "three" to "3", "four" to "4", "five" to "5",
        "six" to "6", "seven" to "7", "eight" to "8", "nine" to "9", "ten" to "10")
    private val FILLERS = setOf("please", "now", "the", "a", "an", "uh", "um", "okay", "ok", "hey", "can", "you", "could", "would", "just")
    val CONFIRM = setOf("yes", "confirm", "confirmed", "do it", "affirmative")
    val CANCEL = setOf("no", "cancel", "abort", "never mind", "nevermind")

    fun normalise(text: String): String =
        text.lowercase().replace(Regex("[^a-z0-9' ]+"), " ").split(" ").filter { it.isNotEmpty() }
            .map { NUMBERS[it] ?: it }.filter { it !in FILLERS }.joinToString(" ")

    /** difflib.SequenceMatcher(None, a, b).ratio() without autojunk (inputs are short). */
    fun ratio(a: String, b: String): Double {
        if (a.isEmpty() && b.isEmpty()) return 1.0
        fun matches(alo: Int, ahi: Int, blo: Int, bhi: Int): Int {
            var bi = alo; var bj = blo; var bk = 0
            for (i in alo until ahi) for (j in blo until bhi) {
                var k = 0
                while (i + k < ahi && j + k < bhi && a[i + k] == b[j + k]) k++
                if (k > bk) { bi = i; bj = j; bk = k }
            }
            if (bk == 0) return 0
            return bk + matches(alo, bi, blo, bj) + matches(bi + bk, ahi, bj + bk, bhi)
        }
        return 2.0 * matches(0, a.length, 0, b.length) / (a.length + b.length)
    }

    private fun round3(x: Double) = Math.round(x * 1000) / 1000.0

    fun score(text: String, phrase: String): Double {
        val t = normalise(text); val p = normalise(phrase)
        if (t.isEmpty() || p.isEmpty()) return 0.0
        if (Regex("\\b" + Regex.escape(p) + "\\b").containsMatchIn(t)) return 1.0
        val whole = ratio(t, p)
        val tw = t.split(" "); val n = p.split(" ").size
        val windows = (0 until maxOf(1, tw.size - n + 1)).map { tw.subList(it, minOf(tw.size, it + n)).joinToString(" ") }
        val best = windows.maxOf { ratio(it, p) }
        return round3(maxOf(whole, best * 0.97))
    }

    data class Match(val intent: Intent?, val confidence: Double, val runnerUp: Double)

    fun match(text: String): Match {
        val scored = INTENTS.map { i -> i.phrases.maxOf { score(text, it) } to i }.sortedByDescending { it.first }
        val (best, intent) = scored[0]
        return Match(if (best > 0) intent else null, best, scored[1].first)
    }
}

class CommandSession(
    val accept: Double = 0.82,
    val clarify: Double = 0.72,
    val margin: Double = 0.08,
    val confirmWindowS: Double = 10.0,
) {
    private var pending: Pair<Intent, Double>? = null

    /** [nowS] is when the decision is made (a confirmation window opens then); [spokenAtS] is when the utterance began,
     *  which is what a "yes" is checked against, so a slow transcription cannot expire a timely answer. */
    fun handle(text: String, nowS: Double, spokenAtS: Double = nowS): Decision {
        val norm = Grammar.normalise(text)
        val words = norm.split(" ").toSet()
        pending?.let { (intent, since) ->
            if (spokenAtS - since > confirmWindowS) pending = null
            else if (norm in Grammar.CONFIRM || "yes" in words || "confirm" in words) {
                pending = null; return Decision("run", intent, 1.0, "Confirmed: ${intent.label}.")
            } else if (norm in Grammar.CANCEL || "no" in words || "cancel" in words || "abort" in words) {
                pending = null; return Decision("cancelled", intent, 1.0, "Cancelled: ${intent.label}.")
            }
        }
        if (norm in Grammar.CONFIRM) return Decision("nothing_pending", null, 0.0, "Nothing is waiting for confirmation.")
        val m = Grammar.match(text)
        if (m.intent == null || m.confidence < clarify) return Decision("ignored", null, m.confidence, "No command recognised. No action taken.")
        if (m.confidence < accept || m.confidence - m.runnerUp < margin)
            return Decision("clarify", m.intent, m.confidence, "Did you mean \"${m.intent.label}\"? Say the command again.")
        if (m.intent.confirm) {
            pending = m.intent to nowS
            return Decision("confirm", m.intent, m.confidence, "${m.intent.label}: say \"yes\" to confirm or \"cancel\".")
        }
        return Decision("run", m.intent, m.confidence, "${m.intent.label}.")
    }
}
