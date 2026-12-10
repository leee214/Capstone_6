package com.factoryguardian.sound.ui.screens

import android.Manifest
import androidx.camera.core.Camera
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AudioFile
import androidx.compose.material.icons.rounded.Badge
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ChevronRight
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.CloudSync
import androidx.compose.material.icons.rounded.Dns
import androidx.compose.material.icons.rounded.FlashlightOff
import androidx.compose.material.icons.rounded.FlashlightOn
import androidx.compose.material.icons.rounded.GraphicEq
import androidx.compose.material.icons.rounded.Keyboard
import androidx.compose.material.icons.rounded.LibraryMusic
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.PlaylistAdd
import androidx.compose.material.icons.rounded.Storage
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.ClipOp
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.camera.CameraPreview
import com.factoryguardian.sound.camera.QrAnalyzer
import com.factoryguardian.sound.data.FgRepository
import com.factoryguardian.sound.data.Machine
import com.factoryguardian.sound.data.MachineStatus
import com.factoryguardian.sound.engine.T2Engine
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.IconBadge
import com.factoryguardian.sound.ui.components.MachineThumb
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.components.machineImage
import com.factoryguardian.sound.ui.theme.FgTheme
import com.factoryguardian.sound.ui.theme.Navy700
import com.factoryguardian.sound.ui.theme.Navy950
import com.factoryguardian.sound.ui.theme.Teal500

// ───────────────────────── QR 스캔 ─────────────────────────

@Composable
fun ScanScreen(onBack: () -> Unit, onFound: (String) -> Unit, vm: ScanViewModel = hiltViewModel()) {
    var found by remember { mutableStateOf<Machine?>(null) }
    var unknown by remember { mutableStateOf<String?>(null) }
    var camera by remember { mutableStateOf<Camera?>(null) }
    var torch by remember { mutableStateOf(false) }
    var picker by remember { mutableStateOf(false) }
    var cameraError by remember { mutableStateOf<String?>(null) }
    val machines by vm.machines.collectAsStateWithLifecycle()
    val (camOk, askCam) = rememberPermission(Manifest.permission.CAMERA)
    LaunchedEffect(Unit) { if (!camOk) askCam() }
    val analyzer = remember { QrAnalyzer { code -> vm.resolve(code)?.let { found = it; unknown = null } ?: run { if (found == null) unknown = code } } }
    LaunchedEffect(Unit) { com.factoryguardian.sound.data.DemoFeed.qrCode?.let { kotlinx.coroutines.delay(900); found = vm.resolve(it) } }
    val scan = rememberInfiniteTransition(label = "scan")
    val y by scan.animateFloat(0f, 1f, infiniteRepeatable(tween(1800, easing = LinearEasing), RepeatMode.Reverse), label = "y")
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        if (camOk && cameraError == null) {
            CameraPreview(Modifier.fillMaxSize(), analyzer = analyzer, onCamera = { camera = it }, onError = { cameraError = it })
        }
        Canvas(Modifier.fillMaxSize()) {
            val s = size.width * 0.66f
            val tl = Offset((size.width - s) / 2, size.height * 0.40f - s / 2)
            val hole = Path().apply { addRoundRect(androidx.compose.ui.geometry.RoundRect(tl.x, tl.y, tl.x + s, tl.y + s, CornerRadius(28.dp.toPx()))) }
            clipPath(hole, ClipOp.Difference) { drawRect(Color.Black.copy(alpha = 0.55f)) }
            val col = if (found != null) Teal500 else Color.White
            val l = 40.dp.toPx(); val w = 5.dp.toPx()
            listOf(tl to Offset(1f, 1f), Offset(tl.x + s, tl.y) to Offset(-1f, 1f), Offset(tl.x, tl.y + s) to Offset(1f, -1f), Offset(tl.x + s, tl.y + s) to Offset(-1f, -1f)).forEach { (p, d) ->
                drawLine(col, p, Offset(p.x + l * d.x, p.y), w, cap = androidx.compose.ui.graphics.StrokeCap.Round)
                drawLine(col, p, Offset(p.x, p.y + l * d.y), w, cap = androidx.compose.ui.graphics.StrokeCap.Round)
            }
            if (found == null && camOk) {
                val ly = tl.y + 16.dp.toPx() + (s - 32.dp.toPx()) * y
                drawRect(Brush.verticalGradient(listOf(Color.Transparent, Teal500.copy(alpha = 0.55f)), startY = ly - 40.dp.toPx(), endY = ly), Offset(tl.x + 12.dp.toPx(), ly - 40.dp.toPx()), Size(s - 24.dp.toPx(), 40.dp.toPx()))
                drawLine(Teal500, Offset(tl.x + 12.dp.toPx(), ly), Offset(tl.x + s - 12.dp.toPx(), ly), 2.dp.toPx())
            }
        }
        Row(Modifier.statusBarsPadding().padding(12.dp).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            RoundIconButton(Icons.Rounded.Close, onBack, dark = true)
            Spacer(Modifier.weight(1f))
            Text("설비 QR 스캔", color = Color.White, style = MaterialTheme.typography.titleMedium)
            Spacer(Modifier.weight(1f))
            RoundIconButton(if (torch) Icons.Rounded.FlashlightOff else Icons.Rounded.FlashlightOn, {
                val cam = camera ?: return@RoundIconButton
                if (cam.cameraInfo.hasFlashUnit()) { torch = !torch; cam.cameraControl.enableTorch(torch) }
            }, dark = true)
        }
        Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().navigationBarsPadding().padding(16.dp)) {
            val f = found
            when {
                f != null -> FgCard(Modifier.fillMaxWidth(), onClick = { onFound(f.id) }, padding = PaddingValues(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        MachineThumb(machineImage(f), size = 60.dp)
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Rounded.CheckCircle, null, tint = FgTheme.colors.normal.fg, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("QR 인식됨 · ${f.id}", style = MaterialTheme.typography.labelMedium, color = FgTheme.colors.normal.fg)
                            }
                            Text(f.name, style = MaterialTheme.typography.titleSmall)
                            Text(f.location, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Icon(Icons.Rounded.ChevronRight, null)
                    }
                }
                !camOk || cameraError != null -> Text(cameraError ?: "카메라 권한이 없어 QR을 읽을 수 없습니다. 목록에서 고르세요.", color = Color.White,
                    style = MaterialTheme.typography.titleSmall, modifier = Modifier.align(Alignment.CenterHorizontally))
                unknown != null -> Text("등록되지 않은 QR입니다: ${unknown!!.take(40)}", color = Color(0xFFFBBF24), style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.align(Alignment.CenterHorizontally))
                else -> Text("설비에 붙은 QR 코드를 네모 안에 맞춰 주세요", color = Color.White, style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.align(Alignment.CenterHorizontally))
            }
            Spacer(Modifier.height(12.dp))
            Row(
                Modifier.align(Alignment.CenterHorizontally).clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.16f)).clickable { picker = true }.padding(horizontal = 16.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded.Keyboard, null, tint = Color.White, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("설비 목록에서 직접 선택", color = Color.White, style = MaterialTheme.typography.labelLarge)
            }
        }
    }
    if (picker) {
        AlertDialog(
            onDismissRequest = { picker = false },
            confirmButton = { TextButton({ picker = false }) { Text("닫기") } },
            title = { Text("설비 선택") },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    machines.filter { it.status != MachineStatus.ENROLLING }.forEach { m ->
                        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { picker = false; onFound(m.id) }.padding(vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            MachineThumb(machineImage(m), size = 40.dp)
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text(m.name, style = MaterialTheme.typography.titleSmall)
                                Text("${m.id} · ${m.location}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
            },
        )
    }
}

// ───────────────────────── 동기화 ─────────────────────────

@Composable
fun SyncScreen(onBack: () -> Unit, onSettings: () -> Unit, vm: SyncViewModel = hiltViewModel()) {
    val pending by vm.pending.collectAsStateWithLifecycle()
    val s by vm.settings.collectAsStateWithLifecycle()
    val running by vm.running.collectAsStateWithLifecycle()
    val machines by vm.machines.collectAsStateWithLifecycle()
    val c = FgTheme.colors
    val noServer = s.serverUrl.isBlank()
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("동기화", null, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(Brush.linearGradient(listOf(Navy950, Navy700))).padding(20.dp)) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        IconBadge(if (noServer) Icons.Rounded.CloudOff else Icons.Rounded.CloudSync, Color.White.copy(alpha = 0.12f), Color.White)
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text(if (noServer) "서버 미연결 · 휴대폰에 보관 중" else if (running) "동기화하는 중" else "서버 연결 설정됨",
                                color = Color.White, style = MaterialTheme.typography.titleMedium)
                            Text(
                                if (s.lastSyncAt > 0) "마지막 시도 ${FgRepository.dateLabel(s.lastSyncAt)} · ${s.lastSyncMessage}" else "아직 동기화하지 않았습니다",
                                color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelMedium,
                            )
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                    Text(
                        if (noServer) "판정은 휴대폰에서 끝났습니다. 서버 주소를 설정하면 아래 ${pending.size}건이 자동으로 올라갑니다."
                        else "판정은 휴대폰에서 끝났습니다. 아래 ${pending.size}건은 연결되면 자동으로 올라가고, 실패하면 간격을 늘려 다시 시도합니다.",
                        color = Color.White.copy(alpha = 0.85f), style = MaterialTheme.typography.bodySmall,
                    )
                    if (running) {
                        Spacer(Modifier.height(14.dp))
                        LinearProgressIndicator(modifier = Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)), color = Teal500, trackColor = Color.White.copy(alpha = 0.15f))
                    }
                }
            }
            Spacer(Modifier.height(18.dp))
            Text("전송 대기 ${pending.size}건", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(vertical = 6.dp))
            if (pending.isEmpty()) {
                Text("모두 전송했습니다.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(vertical = 8.dp))
            }
            pending.forEach { p ->
                FgCard(Modifier.fillMaxWidth().padding(vertical = 5.dp), padding = PaddingValues(14.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        val icon = when {
                            p.kind.contains("수리") -> Icons.Rounded.Build
                            p.kind.contains("등록") -> Icons.Rounded.LibraryMusic
                            else -> Icons.Rounded.AudioFile
                        }
                        IconBadge(icon, MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.primary)
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text(p.machineName, style = MaterialTheme.typography.titleSmall)
                            Text("${p.kind} · ${p.createdLabel}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            if (p.error != null) Text(p.error, style = MaterialTheme.typography.labelSmall, color = c.caution.fg)
                        }
                        Text(p.sizeLabel, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            Spacer(Modifier.height(14.dp))
            FgCard(Modifier.fillMaxWidth()) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Storage, null, tint = MaterialTheme.colorScheme.primary)
                        Spacer(Modifier.width(8.dp))
                        Text("휴대폰 저장 공간(녹음·사진·기준)", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        Text(FgRepository.sizeLabel(vm.storageBytes()).ifBlank { "0 KB" }, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.CloudDone, null, tint = c.normal.fg)
                        Spacer(Modifier.width(8.dp))
                        val withBase = machines.count { it.baselineId != null }
                        val withCause = machines.count { it.causeModelId != null }
                        Text("정상 기준 ${withBase}대 · 원인 분류기 ${withCause}대 휴대폰에 있음", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            Spacer(Modifier.height(20.dp))
        }
        BottomActionBar(Modifier.navigationBarsPadding()) {
            if (noServer) PrimaryButton("서버 주소 설정", onSettings, icon = Icons.Rounded.Dns)
            else PrimaryButton(if (running) "동기화 중" else "지금 동기화", { vm.syncNow() }, icon = Icons.Rounded.CloudSync, enabled = !running)
        }
    }
}

// ───────────────────────── 설정 ─────────────────────────

@Composable
fun SettingsScreen(onBack: () -> Unit, vm: SettingsViewModel = hiltViewModel()) {
    val s by vm.settings.collectAsStateWithLifecycle()
    val demo by vm.demoCount.collectAsStateWithLifecycle()
    val machines by vm.machines.collectAsStateWithLifecycle()
    var edit by remember { mutableStateOf<String?>(null) }
    var text by remember { mutableStateOf("") }
    val c = FgTheme.colors
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("설정", null, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            FgCard(Modifier.fillMaxWidth(), onClick = { text = s.inspector; edit = "inspector" }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(52.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primaryContainer), contentAlignment = Alignment.Center) {
                        Text("보전", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                    }
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text(s.inspector, style = MaterialTheme.typography.titleMedium)
                        Text("${s.company} · 점검 기록에 남는 이름(눌러서 변경)", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    TagChip("점검 권한")
                }
            }
            SettingsGroup("녹음") {
                SettingRow(Icons.Rounded.Mic, "원본 녹음(UNPROCESSED)", if (vm.unprocessed) "소음 제거·자동 음량을 거치지 않은 소리" else "이 기기는 미지원 · 음성 인식 소스(소음 제거·AGC 꺼짐) 사용",
                    trailing = { TagChip(if (vm.unprocessed) "지원" else "미지원", icon = if (vm.unprocessed) Icons.Rounded.CheckCircle else Icons.Rounded.WarningAmber, tint = if (vm.unprocessed) c.normal.fg else c.caution.fg) })
                SettingRow(Icons.Rounded.GraphicEq, "샘플링·길이", "48 kHz 녹음 → 16 kHz 변환(Kaiser FIR) · 10초 + 예비 2초")
                SettingRow(Icons.Rounded.PhoneAndroid, "휴대폰 내 판정", "엔진 v${T2Engine.ENGINE_VERSION} · STFT·로그 멜 129차원 · Hotelling T²")
            }
            SettingsGroup("설비 기준") {
                machines.filter { it.baselineId != null }.forEach { m ->
                    SettingRow(Icons.Rounded.Badge, m.name, "${m.baselineTitle ?: m.baselineId} · ${vm.baselineSource(m.baselineId)}")
                }
            }
            SettingsGroup("알림·동기화") {
                SettingRow(Icons.Rounded.Dns, "서비스 서버 주소", s.serverUrl.ifBlank { "설정 안 됨 · 결과는 휴대폰에 보관" }, onClick = { text = s.serverUrl; edit = "server" },
                    trailing = { Icon(Icons.Rounded.ChevronRight, null) })
                SettingRow(Icons.Rounded.Notifications, "이상 판정 알림", "이 휴대폰에 알림 표시", trailing = {
                    Switch(s.notifyAnomaly, { vm.setNotify(it) }, colors = SwitchDefaults.colors(checkedTrackColor = MaterialTheme.colorScheme.primary))
                })
                SettingRow(Icons.Rounded.CloudSync, "와이파이에서만 녹음 업로드", "판정 결과(JSON)는 모바일 데이터로도 전송", trailing = {
                    Switch(s.wifiOnlyAudio, { vm.setWifiOnly(it) }, colors = SwitchDefaults.colors(checkedTrackColor = MaterialTheme.colorScheme.primary))
                })
            }
            SettingsGroup("시연") {
                SettingRow(Icons.Rounded.PlaylistAdd, "시연용 예시 기록", "공기압축기 1호기에 지난 점검 추세 예시 11건(실제 판정 아님, '예시'로 표시)", trailing = {
                    Switch(demo > 0, { vm.toggleDemo(it) }, colors = SwitchDefaults.colors(checkedTrackColor = MaterialTheme.colorScheme.primary))
                })
            }
            Text("Factory Guardian 설비 소리 점검 · 버전 0.2.0", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.align(Alignment.CenterHorizontally).padding(vertical = 24.dp))
        }
    }
    if (edit != null) {
        AlertDialog(
            onDismissRequest = { edit = null },
            title = { Text(if (edit == "server") "서비스 서버 주소" else "점검자 이름") },
            text = {
                Column {
                    OutlinedTextField(text, { text = it }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text(if (edit == "server") "https://서버주소/api/" else "이름") })
                    if (edit == "server") {
                        Spacer(Modifier.height(6.dp))
                        Text("비우면 업로드하지 않습니다. 개발용 PC 서버는 http://10.0.2.2:포트/ (에뮬레이터)", style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            },
            confirmButton = {
                TextButton({
                    val ok = edit != "server" || text.isBlank() || text.startsWith("http://") || text.startsWith("https://")
                    if (ok) {
                        if (edit == "server") vm.setServer(text) else vm.setInspector(text.ifBlank { "현장 담당자" })
                        edit = null
                    }
                }) { Text("저장") }
            },
            dismissButton = { TextButton({ edit = null }) { Text("취소") } },
        )
    }
}

@Composable
private fun SettingsGroup(title: String, content: @Composable () -> Unit) {
    Text(title, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 20.dp, bottom = 8.dp, start = 4.dp))
    FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(vertical = 4.dp)) { Column { content() } }
}

@Composable
private fun SettingRow(icon: ImageVector, title: String, desc: String, onClick: (() -> Unit)? = null, trailing: (@Composable () -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier).padding(horizontal = 16.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(desc, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        trailing?.invoke()
    }
}
