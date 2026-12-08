import java.io.File

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

android {
    namespace = "dev.edgeportfolio.edgevoice"
    compileSdk = 35
    defaultConfig {
        applicationId = "dev.edgeportfolio.edgevoice"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }
    // cpu: ONNX Runtime CPU, every ABI (emulator, any phone).
    // qnn: ONNX Runtime with the QNN execution provider, arm64 Snapdragon phones only.
    flavorDimensions += "runtime"
    productFlavors {
        create("cpu") { dimension = "runtime"; ndk { abiFilters += listOf("arm64-v8a", "x86_64") } }
        create("qnn") { dimension = "runtime"; applicationIdSuffix = ".qnn"; ndk { abiFilters += listOf("arm64-v8a") } }
    }
    buildTypes { release { isMinifyEnabled = false; signingConfig = signingConfigs.getByName("debug") } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true; buildConfig = true }
    androidResources { noCompress += listOf("onnx", "wav") }
    sourceSets["main"].assets.srcDir(layout.buildDirectory.dir("generated/edgevoice"))
    testOptions { unitTests.isReturnDefaultValues = true }
}

// Models and test clips are build outputs, never committed.
val copyAssets by tasks.registering(Copy::class) {
    val repo = rootProject.projectDir.parentFile.parentFile
    from(File(repo, "artifacts/edgevoice")) {
        // INT8 only: the FP32 decoder alone is 198 MB. FP32 is compared on the desktop twin.
        include("whisper_tiny_en_*_int8.onnx*", "silero_vad.onnx*", "whisper_tokenizer.json", "mel_filters_80x201.json")
        into("models")
    }
    from(File(repo, "edgevoice/data/commands")) { include("*.wav", "manifest.json"); into("clips") }
    into(layout.buildDirectory.dir("generated/edgevoice"))
}
tasks.named("preBuild") { dependsOn(copyAssets) }

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.core:core-ktx:1.15.0")
    "cpuImplementation"("com.microsoft.onnxruntime:onnxruntime-android:1.20.0")
    "qnnImplementation"("com.microsoft.onnxruntime:onnxruntime-android-qnn:1.20.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
