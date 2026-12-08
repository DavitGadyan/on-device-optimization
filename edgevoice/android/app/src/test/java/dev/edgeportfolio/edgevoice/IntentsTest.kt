package dev.edgeportfolio.edgevoice

import dev.edgeportfolio.edgevoice.asr.CommandSession
import dev.edgeportfolio.edgevoice.asr.Grammar
import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** The phone must make the same decisions as the twin: same normalisation, same scores, same winner. */
class IntentsTest {
    private val vectors = JSONArray(File("../../../edgevoice/core/tests/vectors/intents.json").readText())

    @Test
    fun matchesPythonReference() {
        for (i in 0 until vectors.length()) {
            val v = vectors.getJSONObject(i)
            val text = v.getString("text")
            assertEquals(text, v.getString("normalised"), Grammar.normalise(text))
            val scores = v.getJSONObject("scores")
            for (intent in Grammar.INTENTS) {
                val expected = scores.getDouble(intent.name)
                val actual = intent.phrases.maxOf { Grammar.score(text, it) }
                assertEquals("$text / ${intent.name}", expected, actual, 1e-9)
            }
            val m = Grammar.match(text)
            assertEquals(text, if (v.isNull("intent")) null else v.getString("intent"), m.intent?.name)
        }
    }

    @Test
    fun confirmationWindow() {
        val s = CommandSession()
        assertEquals("confirm", s.handle("stop the process", 0.0).kind)
        assertEquals("run", s.handle("yes", 3.0).kind)
        assertEquals("confirm", s.handle("stop the process", 10.0).kind)
        assertEquals("nothing_pending", s.handle("yes", 25.0).kind)
    }

    @Test
    fun slowTranscriptionDoesNotExpireATimelyYes() {
        val s = CommandSession()
        assertEquals("confirm", s.handle("stop the process", 100.0).kind)
        assertEquals("run", s.handle("yes", 125.0, spokenAtS = 104.0).kind)
    }
}
