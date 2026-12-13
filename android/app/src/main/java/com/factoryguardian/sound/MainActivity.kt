package com.factoryguardian.sound

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.launch
import com.factoryguardian.sound.ui.navigation.FgNavHost
import com.factoryguardian.sound.ui.theme.FactoryGuardianTheme
import com.factoryguardian.sound.data.InspectionPipeline
import com.factoryguardian.sound.data.InspectionSession
import com.factoryguardian.sound.data.DemoFeed
import dagger.hilt.android.AndroidEntryPoint
import java.io.File
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    @Inject lateinit var session: InspectionSession
    @Inject lateinit var pipeline: InspectionPipeline
    @Inject lateinit var enrollStore: com.factoryguardian.sound.ui.screens.EnrollStore

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // 디버그 빌드에서만: 화면 캡처·시연을 위해 특정 화면으로 바로 이동(adb shell am start ... --es route result/AC-01)
        var debugRoute = if (BuildConfig.DEBUG) intent.getStringExtra("route") else null
        // 디버그 빌드에서만: 녹음 대신 WAV 파일로 판정해 Python 엔진과 결과를 맞춰 본다
        // (파일은 run-as로 앱 전용 저장소에 넣는다: --es analyze /data/user/0/com.factoryguardian.sound.resnet18.integration/files/test/x.wav --es machine AC-01)
        val file = if (BuildConfig.DEBUG) intent.getStringExtra("analyze") else null
        if (file != null && savedInstanceState == null) {
            val machine = intent.getStringExtra("machine") ?: "AC-01"
            try {
                session.start(machine, intent.getStringExtra("condition") ?: "default")
                val rec = pipeline.loadFile(File(file))
                session.recording = rec
                session.fromFile = true
                // 시연 시나리오: 실제 시험 녹음을 차례로 판정하면서 점검 시각만 정한다(--el at <epoch ms>)
                session.createdAtOverride = intent.getLongExtra("at", 0L).takeIf { it > 0 }
                session.quality = pipeline.quality(rec, checkLength = false)
                debugRoute = "analyzing/$machine"
            } catch (e: Exception) {
                android.util.Log.e("FG", "시험 파일을 읽지 못함: $file", e) // 앱 전용 저장소(files/)에 넣어야 읽을 수 있다
            }
        }
        if (BuildConfig.DEBUG) applyDemoFeed()
        val dark = if (BuildConfig.DEBUG) intent.getBooleanExtra("dark", false) else null
        // 디버그 빌드에서만: 명판 문자 인식 시험(--es ocr <앱 전용 저장소의 이미지 경로>), 결과는 logcat 태그 FG
        val ocr = if (BuildConfig.DEBUG) intent.getStringExtra("ocr") else null
        if (ocr != null) lifecycleScope.launch {
            runCatching {
                val bmp = com.factoryguardian.sound.camera.Photos.load(ocr, 1600) ?: error("이미지 없음")
                com.factoryguardian.sound.camera.Nameplate.parse(com.factoryguardian.sound.camera.Nameplate.recognize(bmp))
            }.onSuccess { android.util.Log.i("FG", "명판 인식: ${it.copy(raw = it.raw.replace('\n', '|'))}") }
                .onFailure { android.util.Log.e("FG", "명판 인식 실패", it) }
        }
        setContent {
            FactoryGuardianTheme(dark = dark ?: androidx.compose.foundation.isSystemInDarkTheme()) {
                FgNavHost(debugRoute = debugRoute)
            }
        }
    }

    /**
     * 디버그 빌드 전용 발표 캡처용 시연 입력(adb 인자):
     *  --es demoCamera spot|tag   카메라 대신 녹음 위치 사진 / QR 스티커 그림
     *  --es demoQr FG:AC-01       QR 인식 결과
     *  --ef demoAlign 0.86        위치 맞추기 일치도
     *  --es demoMic <wav 경로>    마이크 대신 WAV를 실시간으로 흘려 넣음
     *  --ez demoEnroll true       설비 등록 입력값 미리 채움
     */
    private fun applyDemoFeed() {
        DemoFeed.cameraImage = when (intent.getStringExtra("demoCamera")) {
            "spot" -> R.drawable.spot_compressor
            "tag" -> R.drawable.scan_qr_tag
            else -> 0
        }
        DemoFeed.qrCode = intent.getStringExtra("demoQr")
        DemoFeed.align = if (intent.hasExtra("demoAlign")) intent.getFloatExtra("demoAlign", 0f) else null
        DemoFeed.micWav = intent.getStringExtra("demoMic")
        if (intent.getBooleanExtra("demoEnroll", false)) {
            val spot = File(filesDir, "photos/demo_spot.jpg")
            if (!spot.exists()) {
                spot.parentFile?.mkdirs()
                spot.outputStream().use { android.graphics.BitmapFactory.decodeResource(resources, R.drawable.spot_compressor).compress(android.graphics.Bitmap.CompressFormat.JPEG, 90, it) }
            }
            enrollStore.draft.value = com.factoryguardian.sound.ui.screens.EnrollDraft(
                machineId = "AC-03", name = "공기압축기 3호기", typeIndex = 0, location = "1공장 B동 · 압축기실",
                maker = "OO기계", model = "1단 왕복동 5 HP", power = "3.7 kW (5 HP)", rpm = "1440", bearing = "6206ZZ",
                spotPhoto = spot.path, pinX = 0.5f, pinY = 0.5f, distanceCm = 30, recordingPoint = "흡입 밸브 커버 위 30 cm",
                conditions = listOf(com.factoryguardian.sound.ui.screens.DraftCondition("c1", "정상 운전", "평소 부하 운전", 20)),
            )
        }
    }
}
