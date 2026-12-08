package dev.edgeportfolio.pocketvision.inference

import android.content.Context
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.security.MessageDigest

data class ModelEntry(
    val artifact: String,
    val meta: ArtifactMeta,
    /** mAP50 / mAP50-95 from the accuracy record, or null when none was recorded. */
    val map50: Double?,
    val map5095: Double?,
)

/** Models bundled at build time from artifacts/; each must carry a valid sidecar. */
object ModelRepository {
    private val json = Json { ignoreUnknownKeys = true }

    fun list(context: Context): List<ModelEntry> {
        val names = context.assets.list("models")?.filter { it.endsWith(".tflite") }?.sorted() ?: emptyList()
        return names.mapNotNull { name ->
            val meta = runCatching {
                ArtifactMeta.parse(context.assets.open("models/$name.meta.json").bufferedReader().use { it.readText() })
            }.getOrNull() ?: return@mapNotNull null // no sidecar, not offered
            val acc = runCatching {
                val obj = json.parseToJsonElement(context.assets.open("accuracy/$name.json").bufferedReader().use { it.readText() }).jsonObject
                val m = obj["metrics"]!!.jsonObject
                (m["mAP50"]?.jsonPrimitive?.doubleOrNull) to (m["mAP50-95"]?.jsonPrimitive?.doubleOrNull)
            }.getOrNull()
            ModelEntry(name, meta, acc?.first, acc?.second)
        }
    }

    /** Refuse an artifact whose bytes do not match its sidecar, as the Python adapters do. */
    fun verify(context: Context, entry: ModelEntry) {
        val digest = MessageDigest.getInstance("SHA-256")
        context.assets.open("models/${entry.artifact}").use { input ->
            val buf = ByteArray(1 shl 16)
            while (true) {
                val n = input.read(buf)
                if (n <= 0) break
                digest.update(buf, 0, n)
            }
        }
        val actual = digest.digest().joinToString("") { "%02x".format(it) }
        check(actual == entry.meta.sha256) { "${entry.artifact}: checksum mismatch (sidecar ${entry.meta.sha256.take(12)}, file ${actual.take(12)})" }
    }
}
