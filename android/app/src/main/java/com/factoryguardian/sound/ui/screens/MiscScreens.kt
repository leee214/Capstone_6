package com.factoryguardian.sound.ui.screens

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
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
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ChevronRight
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudSync
import androidx.compose.material.icons.rounded.FlashlightOn
import androidx.compose.material.icons.rounded.GraphicEq
import androidx.compose.material.icons.rounded.Keyboard
import androidx.compose.material.icons.rounded.LibraryMusic
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.Storage
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.material.icons.rounded.WifiOff
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ClipOp
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.R
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.IconBadge
import com.factoryguardian.sound.ui.components.MachineThumb
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.theme.FgTheme
import com.factoryguardian.sound.ui.theme.Navy700
import com.factoryguardian.sound.ui.theme.Navy950
import com.factoryguardian.sound.ui.theme.Teal500
import kotlinx.coroutines.delay

// ───────────────────────── QR 스캔 ─────────────────────────

@Composable
fun ScanScreen(onBack: () -> Unit, onFound: (String) -> Unit) {
    var found by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { delay(2200); found = true }
    val scan = rememberInfiniteTransition(label = "scan")
    val y by scan.animateFloat(0f, 1f, infiniteRepeatable(tween(1800, easing = LinearEasing), RepeatMode.Reverse), label = "y")
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        // 카메라 미리보기 자리(실제 구현: CameraX + ML Kit 바코드 인식).
        Image(painterResource(R.drawable.scan_qr_tag), null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        Canvas(Modifier.fillMaxSize()) {
            val s = size.width * 0.66f
            val tl = Offset((size.width - s) / 2, size.height * 0.40f - s / 2)
            val hole = Path().apply { addRoundRect(androidx.compose.ui.geometry.RoundRect(tl.x, tl.y, tl.x + s, tl.y + s, CornerRadius(28.dp.toPx()))) }
            clipPath(hole, ClipOp.Difference) { drawRect(Color.Black.copy(alpha = 0.55f)) }
            val col = if (found) Teal500 else Color.White
            val l = 40.dp.toPx(); val w = 5.dp.toPx()
            listOf(tl to Offset(1f, 1f), Offset(tl.x + s, tl.y) to Offset(-1f, 1f), Offset(tl.x, tl.y + s) to Offset(1f, -1f), Offset(tl.x + s, tl.y + s) to Offset(-1f, -1f)).forEach { (p, d) ->
                drawLine(col, p, Offset(p.x + l * d.x, p.y), w, cap = androidx.compose.ui.graphics.StrokeCap.Round)
                drawLine(col, p, Offset(p.x, p.y + l * d.y), w, cap = androidx.compose.ui.graphics.StrokeCap.Round)
            }
            if (!found) {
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
            RoundIconButton(Icons.Rounded.FlashlightOn, {}, dark = true)
        }
        Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().navigationBarsPadding().padding(16.dp)) {
            if (found) {
                FgCard(Modifier.fillMaxWidth(), onClick = { onFound("AC-01") }, padding = PaddingValues(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        MachineThumb(R.drawable.machine_compressor, size = 60.dp)
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Rounded.CheckCircle, null, tint = FgTheme.colors.normal.fg, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("QR 인식됨 · AC-01", style = MaterialTheme.typography.labelMedium, color = FgTheme.colors.normal.fg)
                            }
                            Text("공기압축기 1호기", style = MaterialTheme.typography.titleSmall)
                            Text("1공장 A동 · 압축기실", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Icon(Icons.Rounded.ChevronRight, null)
                    }
                }
            } else {
                Text("설비에 붙은 QR 코드를 네모 안에 맞춰 주세요", color = Color.White, style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.align(Alignment.CenterHorizontally))
            }
            Spacer(Modifier.height(12.dp))
            Row(
                Modifier.align(Alignment.CenterHorizontally).clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.16f)).clickable {}.padding(horizontal = 16.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded.Keyboard, null, tint = Color.White, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("설비 목록에서 직접 선택", color = Color.White, style = MaterialTheme.typography.labelLarge)
            }
        }
    }
}

// ───────────────────────── 동기화 ─────────────────────────

@Composable
fun SyncScreen(onBack: () -> Unit, vm: SyncViewModel = hiltViewModel()) {
    val pending by vm.pending.collectAsStateWithLifecycle()
    val c = FgTheme.colors
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("동기화", null, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(Brush.linearGradient(listOf(Navy950, Navy700))).padding(20.dp)) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        IconBadge(Icons.Rounded.WifiOff, Color.White.copy(alpha = 0.12f), Color.White)
                        Spacer(Modifier.width(12.dp))
                        Column {
                            Text("오프라인 상태", color = Color.White, style = MaterialTheme.typography.titleMedium)
                            Text("마지막 동기화 오늘 08:31", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelMedium)
                        }
                    }
                    Spacer(Modifier.height(16.dp))
                    Text("판정은 휴대폰에서 이미 끝났습니다. 아래 ${pending.size}건은 연결되는 즉시 자동으로 서버에 올라갑니다.",
                        color = Color.White.copy(alpha = 0.85f), style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(14.dp))
                    LinearProgressIndicator(progress = { 0.0f }, modifier = Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)),
                        color = Teal500, trackColor = Color.White.copy(alpha = 0.15f))
                }
            }
            Spacer(Modifier.height(18.dp))
            Text("전송 대기 ${pending.size}건", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(vertical = 6.dp))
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
                        Text("휴대폰 저장 공간", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        Text("2.5 MB / 500 MB", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.CloudDone, null, tint = c.normal.fg)
                        Spacer(Modifier.width(8.dp))
                        Text("설비 기준 5대 최신 · 원인 모델 2대 최신", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            Spacer(Modifier.height(20.dp))
        }
        BottomActionBar(Modifier.navigationBarsPadding()) { PrimaryButton("지금 동기화", {}, icon = Icons.Rounded.CloudSync) }
    }
}

// ───────────────────────── 설정 ─────────────────────────

@Composable
fun SettingsScreen(onBack: () -> Unit, vm: SyncViewModel = hiltViewModel()) {
    var notify by remember { mutableStateOf(true) }
    var wifiOnly by remember { mutableStateOf(false) }
    val c = FgTheme.colors
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("설정", null, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            FgCard(Modifier.fillMaxWidth()) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(52.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primaryContainer), contentAlignment = Alignment.Center) {
                        Text("보전", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                    }
                    Spacer(Modifier.width(14.dp))
                    Column(Modifier.weight(1f)) {
                        Text(vm.user.name, style = MaterialTheme.typography.titleMedium)
                        Text("${vm.user.company} · ${vm.user.role}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    TagChip("점검 권한")
                }
            }
            SettingsGroup("녹음") {
                SettingRow(Icons.Rounded.Mic, "원본 녹음(UNPROCESSED)", "소음 제거·자동 음량을 거치지 않은 소리", trailing = { TagChip("지원", icon = Icons.Rounded.CheckCircle, tint = c.normal.fg) })
                SettingRow(Icons.Rounded.GraphicEq, "샘플링·길이", "16 kHz · 16비트 · 10초 (주변 소음 2초 별도)")
                SettingRow(Icons.Rounded.Tune, "기기 마이크 보정", "이 기종의 주파수 응답 보정 프로필 적용됨", trailing = { Icon(Icons.Rounded.ChevronRight, null) })
                SettingRow(Icons.Rounded.PhoneAndroid, "휴대폰 내 판정", "엔진 v0.1 · 설비 기준 5대 내려받음")
            }
            SettingsGroup("알림·동기화") {
                SettingRow(Icons.Rounded.Notifications, "이상 판정 알림", "보전 책임자에게 즉시 알림", trailing = {
                    Switch(notify, { notify = it }, colors = SwitchDefaults.colors(checkedTrackColor = MaterialTheme.colorScheme.primary))
                })
                SettingRow(Icons.Rounded.CloudSync, "와이파이에서만 녹음 업로드", "판정 결과는 항상 바로 전송", trailing = {
                    Switch(wifiOnly, { wifiOnly = it }, colors = SwitchDefaults.colors(checkedTrackColor = MaterialTheme.colorScheme.primary))
                })
            }
            Text("Factory Guardian 설비 소리 점검 · 버전 0.1.0", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.align(Alignment.CenterHorizontally).padding(vertical = 24.dp))
        }
    }
}

@Composable
private fun SettingsGroup(title: String, content: @Composable () -> Unit) {
    Text(title, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 20.dp, bottom = 8.dp, start = 4.dp))
    FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(vertical = 4.dp)) { Column { content() } }
}

@Composable
private fun SettingRow(icon: ImageVector, title: String, desc: String, trailing: (@Composable () -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().clickable {}.padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(14.dp))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(desc, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        trailing?.invoke()
    }
}
