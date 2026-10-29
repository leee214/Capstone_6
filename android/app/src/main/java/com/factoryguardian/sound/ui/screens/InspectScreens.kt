package com.factoryguardian.sound.ui.screens

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.MoreVert
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material.icons.rounded.Place
import androidx.compose.material.icons.rounded.Psychology
import androidx.compose.material.icons.rounded.ShowChart
import androidx.compose.material.icons.rounded.Straighten
import androidx.compose.material.icons.rounded.StayCurrentPortrait
import androidx.compose.material.icons.rounded.Verified
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.factoryguardian.sound.data.Machine
import com.factoryguardian.sound.data.ServiceStage
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.CheckLine
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.IconBadge
import com.factoryguardian.sound.ui.components.InfoRow
import com.factoryguardian.sound.ui.components.LevelMeter
import com.factoryguardian.sound.ui.components.MetricTile
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.SecondaryButton
import com.factoryguardian.sound.ui.components.SectionTitle
import com.factoryguardian.sound.ui.components.Sparkline
import com.factoryguardian.sound.ui.components.Spectrogram
import com.factoryguardian.sound.ui.components.StatusChip
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.components.drawCountdownRing
import com.factoryguardian.sound.ui.components.machineImage
import com.factoryguardian.sound.ui.components.recordingSpotImage
import com.factoryguardian.sound.ui.theme.FgTheme
import com.factoryguardian.sound.ui.theme.Navy950
import com.factoryguardian.sound.ui.theme.Teal500
import kotlinx.coroutines.delay
import kotlin.math.exp
import kotlin.math.sin
import kotlin.random.Random

/** 녹음 위치 사진에서 핀 위치(사진 너비·높이 대비 비율). 등록 때 엔지니어가 찍은 위치. */
@Suppress("UNUSED_PARAMETER")
fun spotPin(m: Machine): Offset = Offset(0.5f, 0.5f) // 근접 사진은 녹음 지점을 화면 중심에 두고 촬영(렌더)했다

/** 사진 위에 녹음 위치 핀(맥동하는 원 + 중심점)을 그린다. */
@Composable
fun PinOverlay(pin: Offset, modifier: Modifier = Modifier, label: String? = null) {
    val pulse = rememberInfiniteTransition(label = "pin")
    val r by pulse.animateFloat(0f, 1f, infiniteRepeatable(tween(1600, easing = LinearEasing)), label = "r")
    BoxWithConstraints(modifier) {
        val px = maxWidth * pin.x
        val py = maxHeight * pin.y
        Canvas(Modifier.fillMaxSize()) {
            val c = Offset(size.width * pin.x, size.height * pin.y)
            drawCircle(Teal500.copy(alpha = 0.35f * (1 - r)), radius = 18.dp.toPx() + 30.dp.toPx() * r, center = c)
            drawCircle(Color.White, radius = 13.dp.toPx(), center = c)
            drawCircle(Teal500, radius = 9.dp.toPx(), center = c)
            drawCircle(Color.White, radius = 3.dp.toPx(), center = c)
        }
        if (label != null) {
            Text(
                label, color = Color.White, style = MaterialTheme.typography.labelMedium,
                modifier = Modifier.offset(x = px - 46.dp, y = py + 20.dp)
                    .clip(RoundedCornerShape(8.dp)).background(Navy950.copy(alpha = 0.82f)).padding(horizontal = 8.dp, vertical = 4.dp),
            )
        }
    }
}

// ───────────────────────── 설비 상세 ─────────────────────────

@Composable
fun MachineDetailScreen(onBack: () -> Unit, onStart: () -> Unit, onTrend: () -> Unit, onRepair: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    val sc = FgTheme.colors.of(m.status)
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            Box(Modifier.fillMaxWidth().background(Color(0xFFEEF1F5))) {
                Image(painterResource(machineImage(m)), null, contentScale = ContentScale.Fit,
                    modifier = Modifier.fillMaxWidth().statusBarsPadding().padding(top = 40.dp, bottom = 26.dp, start = 24.dp, end = 24.dp).aspectRatio(4f / 3f))
                Row(Modifier.statusBarsPadding().padding(8.dp).fillMaxWidth()) {
                    RoundIconButton(Icons.AutoMirrored.Rounded.ArrowBack, onBack)
                    Spacer(Modifier.weight(1f))
                    RoundIconButton(Icons.Rounded.MoreVert, {})
                }
            }
            Column(Modifier.offset(y = (-22).dp).clip(RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp)).background(MaterialTheme.colorScheme.background).padding(20.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(m.id, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(8.dp))
                    TagChip(m.stage.label, icon = if (m.stage == ServiceStage.CAUSE_MODEL) Icons.Rounded.Psychology else Icons.Rounded.Verified)
                    Spacer(Modifier.weight(1f))
                    StatusChip(m.status, large = true)
                }
                Spacer(Modifier.height(8.dp))
                Text(m.name, style = MaterialTheme.typography.headlineSmall)
                Spacer(Modifier.height(2.dp))
                Text(m.location, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(18.dp))

                val last = m.history.lastOrNull()
                if (last != null) {
                    FgCard(Modifier.fillMaxWidth(), onClick = onTrend) {
                        Column {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text("최근 판정", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                                Text("${m.lastInspected} · ${last.conditionName}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            Spacer(Modifier.height(12.dp))
                            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                MetricTile("T² 점수", "%.1f".format(last.t2), Modifier.weight(1f), color = sc.fg)
                                MetricTile("관리한계", "%.1f".format(last.ucl), Modifier.weight(1f))
                                MetricTile("한계 대비", "%.0f".format(last.t2 / last.ucl * 100), Modifier.weight(1f), unit = "%", color = sc.fg)
                            }
                            Spacer(Modifier.height(12.dp))
                            Sparkline(m.history.map { it.t2 }, last.ucl, sc.fg, Modifier.fillMaxWidth().height(46.dp))
                            Spacer(Modifier.height(8.dp))
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Rounded.ShowChart, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("최근 ${m.history.size}회 추세 · 관리도 보기", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                            }
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                }

                FgCard(Modifier.fillMaxWidth()) {
                    Column {
                        Text("녹음 위치", style = MaterialTheme.typography.titleSmall)
                        Spacer(Modifier.height(10.dp))
                        Row {
                            Box(Modifier.width(112.dp).aspectRatio(3f / 4f).clip(RoundedCornerShape(14.dp))) {
                                Image(painterResource(recordingSpotImage(m)), null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                                PinOverlay(spotPin(m), Modifier.fillMaxSize())
                            }
                            Spacer(Modifier.width(14.dp))
                            Column(Modifier.weight(1f)) {
                                GuideLine(Icons.Rounded.Place, "위치", m.recordingPoint)
                                GuideLine(Icons.Rounded.StayCurrentPortrait, "방향", "휴대폰 아래쪽(마이크)을 설비 쪽으로")
                                GuideLine(Icons.Rounded.Straighten, "조건", m.conditions.joinToString(" · ") { it.name })
                            }
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))

                FgCard(Modifier.fillMaxWidth()) {
                    Column {
                        Text(if (m.stage == ServiceStage.CAUSE_MODEL) "원인 분류 적용됨" else "원인 분류 준비 중", style = MaterialTheme.typography.titleSmall)
                        Spacer(Modifier.height(6.dp))
                        Text(
                            if (m.stage == ServiceStage.CAUSE_MODEL) "이상이면 원인 후보와 확신도를 함께 알려 드립니다."
                            else "수리 결과가 쌓이면 원인 분류가 자동으로 적용됩니다.",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Spacer(Modifier.height(10.dp))
                        LinearProgressIndicator(
                            progress = { m.causeTypesCollected.toFloat() / m.causeTypesRequired },
                            modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
                            color = if (m.stage == ServiceStage.CAUSE_MODEL) FgTheme.colors.normal.fg else MaterialTheme.colorScheme.primary,
                            trackColor = MaterialTheme.colorScheme.surfaceVariant,
                        )
                        Spacer(Modifier.height(6.dp))
                        Text("원인 유형 ${m.causeTypesCollected} / ${m.causeTypesRequired} 확보", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Spacer(Modifier.height(12.dp))

                FgCard(Modifier.fillMaxWidth()) {
                    Column {
                        Text("설비 정보", style = MaterialTheme.typography.titleSmall)
                        Spacer(Modifier.height(4.dp))
                        InfoRow("종류", m.type)
                        InfoRow("모델", m.model)
                        InfoRow("정격", m.ratedSpec)
                        InfoRow("운전 조건", m.conditions.joinToString { "${it.name}(${it.enrolledClips}/${it.requiredClips})" })
                    }
                }
            }
        }
        BottomActionBar(Modifier.navigationBarsPadding()) {
            SecondaryButton("수리 결과", onRepair, Modifier.weight(0.42f), icon = Icons.Rounded.Build)
            PrimaryButton("점검 시작", onStart, Modifier.weight(0.58f), icon = Icons.Rounded.Mic)
        }
    }
}

@Composable
private fun GuideLine(icon: androidx.compose.ui.graphics.vector.ImageVector, label: String, value: String) {
    Row(Modifier.padding(vertical = 5.dp)) {
        Icon(icon, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(18.dp).padding(top = 1.dp))
        Spacer(Modifier.width(8.dp))
        Column {
            Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
fun RoundIconButton(icon: androidx.compose.ui.graphics.vector.ImageVector, onClick: () -> Unit, dark: Boolean = false) {
    IconButton(
        onClick = onClick,
        modifier = Modifier.size(42.dp).clip(CircleShape)
            .background(if (dark) Color.Black.copy(alpha = 0.38f) else Color.White.copy(alpha = 0.92f)),
    ) { Icon(icon, null, tint = if (dark) Color.White else MaterialTheme.colorScheme.onSurface) }
}

// ───────────────────────── 녹음 위치 맞추기 ─────────────────────────

@Composable
fun GuideScreen(onBack: () -> Unit, onReady: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    var condition by remember { mutableStateOf(m.conditions.first().id) }
    var c1 by remember { mutableStateOf(true) }
    var c2 by remember { mutableStateOf(true) }
    var c3 by remember { mutableStateOf(false) }
    // 위치 일치도(실제 구현: 등록 사진과 카메라 영상의 특징점 정합). 화면에서는 맞춰지는 모습을 보여준다.
    val match = remember { Animatable(0.58f) }
    LaunchedEffect(Unit) { match.animateTo(0.93f, tween(2600)) }
    val ok = match.value > 0.85f
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        // 카메라 미리보기 자리: 실제 구현은 CameraX PreviewView. 화면 시연에서는 현장 사진을 조금 어긋나게 보여준다.
        Image(
            painterResource(recordingSpotImage(m)), null, contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxWidth().fillMaxHeight(0.66f)
                .graphicsLayer { val k = 1 - match.value; translationX = 90f * k; translationY = -60f * k; scaleX = 1 + 0.12f * k; scaleY = 1 + 0.12f * k },
        )
        // 등록 사진 반투명 겹침(고스트)
        Image(
            painterResource(recordingSpotImage(m)), null, contentScale = ContentScale.Crop, alpha = 0.32f,
            modifier = Modifier.fillMaxWidth().fillMaxHeight(0.66f),
        )
        PinOverlay(spotPin(m), Modifier.fillMaxWidth().fillMaxHeight(0.66f), label = "여기에 마이크")
        // 정렬 테두리
        Canvas(Modifier.fillMaxWidth().fillMaxHeight(0.62f).statusBarsPadding().padding(start = 28.dp, end = 28.dp, top = 76.dp, bottom = 12.dp)) {
            val col = if (ok) Teal500 else Color.White
            val l = 34.dp.toPx(); val sw = 4.dp.toPx()
            listOf(Offset(0f, 0f) to Offset(1f, 1f), Offset(size.width, 0f) to Offset(-1f, 1f), Offset(0f, size.height) to Offset(1f, -1f), Offset(size.width, size.height) to Offset(-1f, -1f))
                .forEach { (p, d) ->
                    drawLine(col, p, Offset(p.x + l * d.x, p.y), sw)
                    drawLine(col, p, Offset(p.x, p.y + l * d.y), sw)
                }
        }
        Row(Modifier.statusBarsPadding().padding(12.dp).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            RoundIconButton(Icons.Rounded.Close, onBack, dark = true)
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text("녹음 위치 맞추기", color = Color.White, style = MaterialTheme.typography.titleMedium)
                Text(m.name, color = Color.White.copy(alpha = 0.75f), style = MaterialTheme.typography.labelMedium)
            }
            Row(
                Modifier.clip(RoundedCornerShape(50)).background(if (ok) Teal500 else Color.Black.copy(alpha = 0.45f)).padding(horizontal = 12.dp, vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(if (ok) Icons.Rounded.CheckCircle else Icons.Rounded.PhotoCamera, null, tint = Color.White, modifier = Modifier.size(16.dp))
                Spacer(Modifier.width(5.dp))
                Text("일치 %.0f%%".format(match.value * 100), color = Color.White, style = MaterialTheme.typography.labelLarge)
            }
        }
        Column(
            Modifier.align(Alignment.BottomCenter).fillMaxWidth().fillMaxHeight(0.42f)
                .clip(RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp)).background(MaterialTheme.colorScheme.surface)
                .navigationBarsPadding().padding(horizontal = 20.dp, vertical = 16.dp),
        ) {
            Box(Modifier.align(Alignment.CenterHorizontally).width(40.dp).height(4.dp).clip(RoundedCornerShape(2.dp)).background(MaterialTheme.colorScheme.outlineVariant))
            Spacer(Modifier.height(12.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TagChip(m.recordingPoint, icon = Icons.Rounded.Place)
                TagChip("마이크를 설비 쪽으로", icon = Icons.Rounded.StayCurrentPortrait)
            }
            Spacer(Modifier.height(12.dp))
            Text("운전 조건", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(6.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                m.conditions.forEach { c ->
                    FilterChip(
                        selected = condition == c.id, onClick = { condition = c.id },
                        label = { Text(c.name) },
                        leadingIcon = if (condition == c.id) ({ Icon(Icons.Rounded.CheckCircle, null, Modifier.size(16.dp)) }) else null,
                        shape = RoundedCornerShape(12.dp),
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = MaterialTheme.colorScheme.primaryContainer),
                    )
                }
            }
            Spacer(Modifier.height(4.dp))
            CheckLine("설비가 선택한 조건으로 5분 이상 운전 중", c1, { c1 = !c1 })
            CheckLine("주변 작업 소음(타격·그라인더)이 없음", c2, { c2 = !c2 })
            CheckLine("휴대폰 케이스가 설비에 닿지 않음", c3, { c3 = !c3 })
            Spacer(Modifier.weight(1f))
            PrimaryButton("녹음 시작 · 10초", onReady, icon = Icons.Rounded.Mic, enabled = ok)
        }
    }
}

// ───────────────────────── 녹음 ─────────────────────────

@Composable
fun RecordScreen(onCancel: () -> Unit, onDone: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    val total = 10f
    var elapsed by remember { mutableFloatStateOf(0f) }
    var level by remember { mutableFloatStateOf(0.5f) }
    val columns = remember { mutableStateListOf<FloatArray>() }
    val capacity = 120
    val rnd = remember { Random(7) }
    var phase by remember { mutableIntStateOf(0) } // 0 = 주변 소음 측정, 1 = 녹음
    LaunchedEffect(Unit) {
        // 화면 시연용 가짜 신호: 배음 줄무늬 + 2~4 kHz 대역 에너지 + 잡음. 실제 구현은 AudioRecord 버퍼의 STFT.
        var t = 0
        while (elapsed < total) {
            delay(80)
            t++
            if (t > 18) { phase = 1; elapsed += 0.08f }
            val col = FloatArray(48) { b ->
                val f = b / 47f
                val harmonic = if (b % 6 == 2) 0.35f else 0f
                val band = 0.55f * exp(-((f - 0.42f) * (f - 0.42f)) / 0.012f)
                val base = 0.65f * exp(-f * 2.6f)
                (base + band + harmonic + rnd.nextFloat() * 0.18f + 0.06f * sin(t * 0.7f + b)).coerceIn(0f, 1f) * (if (phase == 0) 0.45f else 1f)
            }
            columns.add(col)
            if (columns.size > capacity) columns.removeAt(0)
            level = if (phase == 0) 0.22f + rnd.nextFloat() * 0.05f else 0.58f + rnd.nextFloat() * 0.1f
        }
        delay(300)
        onDone()
    }
    val good = FgTheme.colors.normal.fg
    Column(Modifier.fillMaxSize().background(Navy950).statusBarsPadding().navigationBarsPadding().padding(horizontal = 20.dp)) {
        Row(Modifier.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(m.name, color = Color.White, style = MaterialTheme.typography.titleMedium)
                Text("${m.conditions.first().name} · ${m.recordingPoint}", color = Color.White.copy(alpha = 0.6f), style = MaterialTheme.typography.labelMedium)
            }
            Row(Modifier.clip(RoundedCornerShape(50)).background(Color(0xFFDC2626)).padding(horizontal = 10.dp, vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(7.dp).clip(CircleShape).background(Color.White))
                Spacer(Modifier.width(6.dp))
                Text("REC", color = Color.White, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Bold)
            }
        }
        Spacer(Modifier.height(18.dp))
        Box(Modifier.align(Alignment.CenterHorizontally).size(220.dp), contentAlignment = Alignment.Center) {
            Canvas(Modifier.fillMaxSize()) { drawCountdownRing(elapsed / total, Color.White.copy(alpha = 0.1f), Teal500, 12f) }
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                if (phase == 0) {
                    Text("주변 소음 측정", color = Color.White.copy(alpha = 0.8f), style = MaterialTheme.typography.titleSmall)
                    Text("잠시 그대로", color = Color.White.copy(alpha = 0.5f), style = MaterialTheme.typography.labelMedium)
                } else {
                    Text("%.1f".format(total - elapsed), color = Color.White, fontSize = 56.sp, fontWeight = FontWeight.Bold)
                    Text("초 남음 · 움직이지 마세요", color = Color.White.copy(alpha = 0.6f), style = MaterialTheme.typography.labelMedium)
                }
            }
        }
        Spacer(Modifier.height(22.dp))
        Text("실시간 스펙트로그램", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelLarge)
        Spacer(Modifier.height(8.dp))
        Box(Modifier.fillMaxWidth().height(150.dp).clip(RoundedCornerShape(16.dp)).border(1.dp, Color.White.copy(alpha = 0.08f), RoundedCornerShape(16.dp))) {
            Spectrogram(columns.toList(), capacity, Modifier.fillMaxSize())
            Column(Modifier.align(Alignment.CenterStart).padding(start = 8.dp), verticalArrangement = Arrangement.spacedBy(30.dp)) {
                listOf("8k", "4k", "0 Hz").forEach { Text(it, color = Color.White.copy(alpha = 0.55f), fontSize = 9.sp) }
            }
        }
        Spacer(Modifier.height(18.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("입력 크기", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelLarge, modifier = Modifier.weight(1f))
            Text(if (phase == 0) "주변 −58 dBFS" else "−21 dBFS · 적정", color = if (phase == 0) Color.White.copy(alpha = 0.6f) else good, style = MaterialTheme.typography.labelLarge)
        }
        Spacer(Modifier.height(8.dp))
        LevelMeter(level)
        Spacer(Modifier.height(16.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            LiveCheck("원본 녹음", true, Modifier.weight(1f))
            LiveCheck("클리핑 없음", true, Modifier.weight(1f))
            LiveCheck("끊김 없음", true, Modifier.weight(1f))
        }
        Spacer(Modifier.weight(1f))
        SecondaryDarkButton("녹음 취소", onCancel)
        Spacer(Modifier.height(12.dp))
    }
}

@Composable
private fun LiveCheck(text: String, ok: Boolean, modifier: Modifier = Modifier) {
    Row(
        modifier.clip(RoundedCornerShape(12.dp)).background(Color.White.copy(alpha = 0.07f)).padding(horizontal = 10.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(if (ok) Icons.Rounded.CheckCircle else Icons.Rounded.ErrorOutline, null, tint = if (ok) Teal500 else Color(0xFFFBBF24), modifier = Modifier.size(16.dp))
        Spacer(Modifier.width(6.dp))
        Text(text, color = Color.White.copy(alpha = 0.85f), style = MaterialTheme.typography.labelMedium, maxLines = 1)
    }
}

@Composable
private fun SecondaryDarkButton(text: String, onClick: () -> Unit) {
    androidx.compose.material3.OutlinedButton(
        onClick = onClick, modifier = Modifier.fillMaxWidth().height(54.dp), shape = RoundedCornerShape(16.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, Color.White.copy(alpha = 0.25f)),
    ) { Text(text, color = Color.White, style = MaterialTheme.typography.titleSmall) }
}

// ───────────────────────── 품질 불합격 ─────────────────────────

@Composable
fun QualityScreen(onRetry: () -> Unit, onBack: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val checks = vm.quality(failed = true)
    val c = FgTheme.colors
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        Row(Modifier.padding(8.dp)) { RoundIconButton(Icons.Rounded.Close, onBack) }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp)) {
            IconBadge(Icons.Rounded.ErrorOutline, c.caution.bg, c.caution.fg, size = 56.dp)
            Spacer(Modifier.height(16.dp))
            Text("다시 녹음해 주세요", style = MaterialTheme.typography.headlineSmall)
            Spacer(Modifier.height(6.dp))
            Text("녹음 품질이 기준에 못 미쳐 판정하지 않았습니다. 잘못된 판정을 막기 위한 확인입니다.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(20.dp))
            checks.forEach { q ->
                FgCard(Modifier.fillMaxWidth().padding(vertical = 5.dp), padding = PaddingValues(14.dp)) {
                    Row(verticalAlignment = Alignment.Top) {
                        Icon(if (q.passed) Icons.Rounded.CheckCircle else Icons.Rounded.ErrorOutline, null,
                            tint = if (q.passed) c.normal.fg else c.anomaly.fg, modifier = Modifier.size(22.dp))
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Row {
                                Text(q.name, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                                Text(q.value, style = MaterialTheme.typography.labelLarge, color = if (q.passed) MaterialTheme.colorScheme.onSurfaceVariant else c.anomaly.fg)
                            }
                            if (!q.passed) {
                                Spacer(Modifier.height(4.dp))
                                Text(q.guide, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
            }
        }
        BottomActionBar(Modifier.navigationBarsPadding()) { PrimaryButton("다시 녹음", onRetry, icon = Icons.Rounded.Mic) }
    }
}

// ───────────────────────── 분석 중 ─────────────────────────

@Composable
fun AnalyzingScreen(onDone: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    val steps = listOf(
        "녹음 품질 검사" to "길이·크기·클리핑·끊김",
        "특징 추출" to "STFT → 로그 멜 64대역 → 129차원",
        "정상 기준과 비교" to "Hotelling T² · ${m.conditions.first().name} 기준",
        if (m.stage == ServiceStage.CAUSE_MODEL) "원인 후보 계산" to "원인 분류기 · 확신도" else "달라진 대역 계산" to "정상 대비 대역별 차이",
        "결과 저장" to "휴대폰 저장 후 서버 동기화",
    )
    var done by remember { mutableIntStateOf(0) }
    LaunchedEffect(Unit) {
        while (done < steps.size) { delay(520); done++ }
        delay(350); onDone()
    }
    Column(
        Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(Modifier.height(36.dp))
        Box(Modifier.size(120.dp), contentAlignment = Alignment.Center) {
            CircularProgressIndicator(progress = { done / steps.size.toFloat() }, modifier = Modifier.fillMaxSize(), strokeWidth = 8.dp, trackColor = MaterialTheme.colorScheme.surfaceVariant)
            Image(painterResource(machineImage(m)), null, contentScale = ContentScale.Fit, modifier = Modifier.size(84.dp).clip(CircleShape).background(Color(0xFFEEF1F5)).padding(8.dp))
        }
        Spacer(Modifier.height(20.dp))
        Text("휴대폰에서 분석하는 중", style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(4.dp))
        Text("인터넷 연결 없이도 판정합니다", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.height(28.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                steps.forEachIndexed { i, (t, d) ->
                    Row(Modifier.padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(26.dp), contentAlignment = Alignment.Center) {
                            when {
                                i < done -> Icon(Icons.Rounded.CheckCircle, null, tint = FgTheme.colors.normal.fg)
                                i == done -> CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.5.dp)
                                else -> Box(Modifier.size(10.dp).clip(CircleShape).background(MaterialTheme.colorScheme.outlineVariant))
                            }
                        }
                        Spacer(Modifier.width(12.dp))
                        Column {
                            Text(t, style = MaterialTheme.typography.titleSmall, color = if (i <= done) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant)
                            Text(d, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}
