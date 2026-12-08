package dev.edgeportfolio.pocketvision.inference

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The `<artifact>.meta.json` sidecar written by foundation/model-training. Same fields as the Python schema. */
@Serializable
data class ArtifactMeta(
    val model_name: String,
    val model_version: String,
    val task: String,
    val format: String,
    val precision: String,
    val input_shape: List<Int>,
    val layout: String,
    val input_dtype: String,
    val output_format: String? = null,
    val boxes_normalized: Boolean = false,
    val class_names: List<String>,
    val source_checkpoint: String? = null,
    val sha256: String,
    val size_bytes: Long,
    val license: String? = null,
) {
    /** Model input height and width, whatever the layout. */
    val inputHw: Pair<Int, Int>
        get() = if (layout == "NHWC") input_shape[1] to input_shape[2] else input_shape[2] to input_shape[3]

    companion object {
        private val json = Json { ignoreUnknownKeys = true }
        fun parse(text: String): ArtifactMeta = json.decodeFromString(serializer(), text)
    }
}
