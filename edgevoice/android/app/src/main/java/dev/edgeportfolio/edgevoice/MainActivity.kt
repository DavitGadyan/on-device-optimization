package dev.edgeportfolio.edgevoice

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
import dev.edgeportfolio.edgevoice.ui.EdgeVoiceTheme
import dev.edgeportfolio.edgevoice.ui.VoiceScreen
import dev.edgeportfolio.edgevoice.ui.VoiceViewModel

class MainActivity : ComponentActivity() {
    private val vm: VoiceViewModel by viewModels()
    private val askMic = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) vm.startMic()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            EdgeVoiceTheme {
                val s by vm.state.collectAsStateWithLifecycle()
                VoiceScreen(vm, s) {
                    if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) vm.startMic()
                    else askMic.launch(Manifest.permission.RECORD_AUDIO)
                }
            }
        }
    }

    override fun onStop() {
        super.onStop()
        if (vm.state.value.source == "mic") vm.stopListening() // never keep the microphone open in the background
    }
}
