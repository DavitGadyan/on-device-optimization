import java.io.File

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

android {
    namespace = "dev.edgeportfolio.pocketvision"
    compileSdk = 35

    defaultConfig {
        applicationId = "dev.edgeportfolio.pocketvision"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        // Phones (arm64) and the x86 emulator images on this development machine.
        // -Pabis=x86 gives a small APK for the emulator; the default covers phones too.
        val abis = (project.findProperty("abis") as String?)?.split(",") ?: listOf("arm64-v8a", "x86", "x86_64")
        ndk { abiFilters += abis }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true }
    androidResources { noCompress += "tflite" }
    sourceSets["main"].assets.srcDir(layout.buildDirectory.dir("generated/models"))
    testOptions { unitTests.isReturnDefaultValues = true }
}

// The models are build outputs of foundation/model-training, never committed: copy the
// LiteRT artifacts and their sidecars from the repo's artifacts/ folder at build time.
val copyModels by tasks.registering(Copy::class) {
    val repo = rootProject.projectDir.parentFile.parentFile
    from(File(repo, "artifacts")) {
        include("*.tflite", "*.tflite.meta.json")
        into("models")
    }
    // Accuracy is a property of the artifact (scored once on coco_eval500), so the app shows the recorded mAP.
    from(File(repo, "docs/benchmark-results/accuracy")) {
        include("*.tflite.json")
        into("accuracy")
    }
    from(File(repo, "pocketvision/twin/web/public/plates")) {
        include("feed.png")
        into("samples")
    }
    into(layout.buildDirectory.dir("generated/models"))
    doFirst {
        val found = File(repo, "artifacts").listFiles { f -> f.name.endsWith(".tflite") }?.size ?: 0
        if (found == 0) throw GradleException("No .tflite in artifacts/. Run foundation/scripts/export_models.sh first.")
    }
}
tasks.named("preBuild") { dependsOn(copyModels) }

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.core:core-ktx:1.15.0")

    val camerax = "1.4.1"
    implementation("androidx.camera:camera-core:$camerax")
    implementation("androidx.camera:camera-camera2:$camerax")
    implementation("androidx.camera:camera-lifecycle:$camerax")
    implementation("androidx.camera:camera-view:$camerax")

    implementation("com.google.ai.edge.litert:litert:1.4.2")
    implementation("com.google.ai.edge.litert:litert-gpu:1.4.2")
    implementation("com.google.ai.edge.litert:litert-gpu-api:1.4.2")

    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
