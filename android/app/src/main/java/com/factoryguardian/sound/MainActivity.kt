package com.factoryguardian.sound

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.factoryguardian.sound.ui.navigation.FgNavHost
import com.factoryguardian.sound.ui.theme.FactoryGuardianTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // 디버그 빌드에서만: 화면 캡처·시연을 위해 특정 화면으로 바로 이동(adb shell am start ... --es route result/AC-01)
        val debugRoute = if (BuildConfig.DEBUG) intent.getStringExtra("route") else null
        val dark = if (BuildConfig.DEBUG) intent.getBooleanExtra("dark", false) else null
        setContent {
            FactoryGuardianTheme(dark = dark ?: androidx.compose.foundation.isSystemInDarkTheme()) {
                FgNavHost(debugRoute = debugRoute)
            }
        }
    }
}
