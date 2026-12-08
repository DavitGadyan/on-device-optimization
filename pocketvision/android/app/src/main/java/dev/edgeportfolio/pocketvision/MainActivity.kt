package dev.edgeportfolio.pocketvision

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import dev.edgeportfolio.pocketvision.ui.PocketVisionScreen
import dev.edgeportfolio.pocketvision.ui.PocketVisionTheme
import dev.edgeportfolio.pocketvision.ui.PocketVisionViewModel

class MainActivity : ComponentActivity() {
    private val vm: PocketVisionViewModel by viewModels()
    private val askCamera = registerForActivityResult(ActivityResultContracts.RequestPermission()) { vm.cameraPermission(it) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            PocketVisionTheme {
                val state by vm.state.collectAsStateWithLifecycle()
                PocketVisionScreen(vm, state) {
                    if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) vm.cameraPermission(true)
                    else askCamera.launch(Manifest.permission.CAMERA)
                }
            }
        }
    }
}
