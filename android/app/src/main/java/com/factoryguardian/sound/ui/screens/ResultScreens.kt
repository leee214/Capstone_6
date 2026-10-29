package com.factoryguardian.sound.ui.screens

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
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
import androidx.compose.material.icons.rounded.AddAPhoto
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.GraphicEq
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.Psychology
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded.ShowChart
import androidx.compose.material.icons.rounded.Timer
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material.icons.rounded.HourglassTop
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.factoryguardian.sound.data.InspectionResult
import com.factoryguardian.sound.data.ServiceStage
import com.factoryguardian.sound.ui.components.BandBars
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.CheckLine
import com.factoryguardian.sound.ui.components.ControlChart
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.MachineThumb
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.SecondaryButton
import com.factoryguardian.sound.ui.components.SpectrumOverlay
import com.factoryguardian.sound.ui.components.StatusChip
import com.factoryguardian.sound.ui.components.T2Gauge
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.components.machineImage
import com.factoryguardian.sound.ui.theme.FgTheme
import kotlin.math.exp

/** 화면 표시용 스펙트럼 모양(정규화 로그 파워). 실제 구현은 정상 기준 평균 멜 스펙트럼과 이번 녹음의 멜 스펙트럼. */
private fun spectrumShape(anomaly: Boolean, baseline: Boolean): List<Float> = List(64) { i ->
    val f = i / 63f
    val base = 0.82f * exp(-f * 2.1f) + 0.06f + 0.05f * kotlin.math.sin(i * 0.9f)
    val bump = if (!baseline && anomaly) 0.33f * exp(-((f - 0.38f) * (f - 0.38f)) / 0.006f) else 0f
    (base + bump + if (!baseline) 0.015f * kotlin.math.cos(i * 1.7f) else 0f).coerceIn(0.02f, 0.98f)
}

@Composable
fun ResultScreen(onClose: () -> Unit, onTrend: () -> Unit, onRepair: () -> Unit, onRetry: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val r = vm.result ?: return
    val m = r.machine
    val c = FgTheme.colors
    val caution = !r.isAnomaly && r.t2 > r.ucl * 0.85f
    val sc = if (r.isAnomaly) c.anomaly else if (caution) c.caution else c.normal
    val over = (r.t2 / r.ucl - 1) * 100
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            Box(
                Modifier.fillMaxWidth()
                    .background(Brush.verticalGradient(listOf(sc.fg, sc.fg.copy(alpha = 0.86f))))
                    .statusBarsPadding().padding(start = 8.dp, end = 8.dp, bottom = 44.dp),
            ) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        RoundIconButton(Icons.Rounded.Close, onClose, dark = true)
                        Spacer(Modifier.weight(1f))
                        RoundIconButton(Icons.Rounded.Share, {}, dark = true)
                    }
                    Column(Modifier.padding(horizontal = 12.dp)) {
                        Spacer(Modifier.height(10.dp))
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(if (r.isAnomaly || caution) Icons.Rounded.WarningAmber else Icons.Rounded.CheckCircle, null, tint = Color.White, modifier = Modifier.size(30.dp))
                            Spacer(Modifier.width(8.dp))
                            Text(if (r.isAnomaly) "이상 소리 감지" else if (caution) "주의 · 한계에 가까움" else "정상", color = Color.White, style = MaterialTheme.typography.headlineMedium)
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(
                            if (r.isAnomaly) "정상 기준의 관리한계를 %.0f%% 넘었습니다. 아래 근거와 점검 항목을 확인하세요.".format(over)
                            else if (caution) "아직 관리한계 안이지만 %.0f%%까지 올라왔고 최근 계속 오르고 있습니다. 점검 일정을 앞당기세요.".format(r.t2 / r.ucl * 100)
                            else "정상 기준의 관리한계 안에 있습니다. 지난 점검과 비슷한 소리입니다.",
                            color = Color.White.copy(alpha = 0.9f), style = MaterialTheme.typography.bodyMedium,
                        )
                        Spacer(Modifier.height(12.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            HeaderPill(m.name)
                            HeaderPill(r.condition.name)
                            HeaderPill("오늘 09:12")
                        }
                    }
                }
            }
            Column(Modifier.offset(y = (-28).dp).padding(horizontal = 16.dp)) {
                FgCard(Modifier.fillMaxWidth()) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        T2Gauge(r.t2, r.ucl, Modifier.padding(horizontal = 12.dp))
                    }
                }
                Spacer(Modifier.height(12.dp))
                EvidenceCard(r)
                Spacer(Modifier.height(12.dp))
                if (r.isAnomaly) {
                    if (m.stage == ServiceStage.CAUSE_MODEL && r.causes.isNotEmpty()) CauseCard(r) else PendingCauseCard(r)
                    Spacer(Modifier.height(12.dp))
                }
                ChecklistCard(r)
                Spacer(Modifier.height(12.dp))
                MetaCard(r)
            }
        }
        BottomActionBar(Modifier.navigationBarsPadding()) {
            if (r.isAnomaly) {
                SecondaryButton("다시 녹음", onRetry, Modifier.weight(0.4f), icon = Icons.Rounded.Refresh)
                PrimaryButton("수리 결과 입력", onRepair, Modifier.weight(0.6f), icon = Icons.Rounded.Build)
            } else {
                SecondaryButton("추세 보기", onTrend, Modifier.weight(0.4f), icon = Icons.Rounded.ShowChart)
                PrimaryButton("완료", onClose, Modifier.weight(0.6f))
            }
        }
    }
}

@Composable
private fun HeaderPill(text: String) {
    Text(text, color = Color.White, style = MaterialTheme.typography.labelMedium,
        modifier = Modifier.clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.2f)).padding(horizontal = 10.dp, vertical = 5.dp))
}

@Composable
private fun EvidenceCard(r: InspectionResult) {
    val flagged = r.bands.firstOrNull { it.flagged }
    FgCard(Modifier.fillMaxWidth()) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("판정 근거", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                if (flagged != null) TagChip("${flagged.band} 증가", tint = FgTheme.colors.anomaly.fg)
            }
            Spacer(Modifier.height(4.dp))
            Text("정상 기준(점선)과 이번 녹음(실선)의 스펙트럼", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(10.dp))
            SpectrumOverlay(spectrumShape(r.isAnomaly, true), spectrumShape(r.isAnomaly, false), if (flagged != null) 0.25f..0.5f else null)
            Spacer(Modifier.height(14.dp))
            Text("대역별 차이", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(4.dp))
            BandBars(r.bands)
        }
    }
}

@Composable
private fun CauseCard(r: InspectionResult) {
    val c = FgTheme.colors
    FgCard(Modifier.fillMaxWidth()) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.Psychology, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(6.dp))
                Text("원인 후보", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                Text("이 설비 수리 기록으로 학습", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.height(12.dp))
            r.causes.forEachIndexed { i, cause ->
                val top = i == 0
                Column(
                    Modifier.fillMaxWidth().padding(vertical = 4.dp).clip(RoundedCornerShape(14.dp))
                        .background(if (top) c.anomaly.bg.copy(alpha = 0.6f) else Color.Transparent)
                        .then(if (top) Modifier.border(1.dp, c.anomaly.fg.copy(alpha = 0.25f), RoundedCornerShape(14.dp)) else Modifier)
                        .padding(horizontal = 12.dp, vertical = 10.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("${i + 1}", style = MaterialTheme.typography.labelLarge, color = if (top) c.anomaly.fg else MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(18.dp))
                        Text(cause.name, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f), fontWeight = if (top) FontWeight.Bold else FontWeight.Medium)
                        Text("%.0f%%".format(cause.probability * 100), style = MaterialTheme.typography.titleSmall, color = if (top) c.anomaly.fg else MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.height(6.dp))
                    LinearProgressIndicator(
                        progress = { cause.probability },
                        modifier = Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)),
                        color = if (top) c.anomaly.fg else MaterialTheme.colorScheme.outline,
                        trackColor = MaterialTheme.colorScheme.surfaceVariant,
                    )
                    if (top) {
                        Spacer(Modifier.height(8.dp))
                        cause.checkItems.forEach {
                            Text("· $it", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurface)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PendingCauseCard(r: InspectionResult) {
    val m = r.machine
    FgCard(Modifier.fillMaxWidth()) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.HourglassTop, null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(6.dp))
                Text("원인 분류 준비 중", style = MaterialTheme.typography.titleSmall)
            }
            Spacer(Modifier.height(6.dp))
            Text("이 설비는 아직 원인별 수리 기록이 부족해 원인 후보 대신 달라진 대역과 기본 점검 항목을 드립니다. 수리 결과를 입력하면 원인 분류가 가까워집니다.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(10.dp))
            LinearProgressIndicator(
                progress = { m.causeTypesCollected.toFloat() / m.causeTypesRequired },
                modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
                trackColor = MaterialTheme.colorScheme.surfaceVariant,
            )
            Spacer(Modifier.height(6.dp))
            Text("원인 유형 ${m.causeTypesCollected} / ${m.causeTypesRequired} 확보", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun ChecklistCard(r: InspectionResult) {
    val checked = remember { mutableStateListOf<Int>() }
    val items = (r.causes.firstOrNull()?.checkItems.orEmpty().takeIf { r.isAnomaly && r.machine.stage == ServiceStage.CAUSE_MODEL } ?: emptyList()) + r.baseChecklist
    FgCard(Modifier.fillMaxWidth()) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("점검 항목", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                Text("${checked.size} / ${items.size}", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
            }
            Spacer(Modifier.height(4.dp))
            items.forEachIndexed { i, s -> CheckLine(s, i in checked, { if (i in checked) checked.remove(i) else checked.add(i) }) }
        }
    }
}

@Composable
private fun MetaCard(r: InspectionResult) {
    FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(14.dp)) {
        Row(horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
            Meta(Icons.Rounded.GraphicEq, "녹음 품질", "${r.qualityScore}점")
            Meta(Icons.Rounded.PhoneAndroid, "휴대폰 분석", "${r.analyzedOnDeviceMs} ms")
            Meta(Icons.Rounded.CloudOff, "서버 전송", "대기 중")
        }
    }
}

@Composable
private fun Meta(icon: androidx.compose.ui.graphics.vector.ImageVector, label: String, value: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(6.dp))
        Column {
            Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value, style = MaterialTheme.typography.labelLarge)
        }
    }
}

// ───────────────────────── 추세 ─────────────────────────

@OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)
@Composable
fun TrendScreen(onBack: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    var cond by remember { mutableIntStateOf(0) }
    var period by remember { mutableIntStateOf(1) }
    val c = FgTheme.colors
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("상태 추세", m.name, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                m.conditions.forEachIndexed { i, oc ->
                    FilterChip(cond == i, { cond = i }, { Text(oc.name) }, shape = RoundedCornerShape(12.dp),
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = MaterialTheme.colorScheme.primaryContainer))
                }
            }
            Spacer(Modifier.height(8.dp))
            FgCard(Modifier.fillMaxWidth()) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("T² 관리도", style = MaterialTheme.typography.titleSmall)
                            Text("점선 위로 올라가면 이상", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        StatusChip(m.status)
                    }
                    Spacer(Modifier.height(14.dp))
                    ControlChart(m.history)
                    Spacer(Modifier.height(12.dp))
                    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                        listOf("1개월", "3개월", "전체").forEachIndexed { i, s ->
                            SegmentedButton(period == i, { period = i }, SegmentedButtonDefaults.itemShape(i, 3)) { Text(s) }
                        }
                    }
                }
            }
            Spacer(Modifier.height(12.dp))
            val rising = m.history.takeLast(4).zipWithNext().all { (a, b) -> b.t2 > a.t2 }
            if (rising) {
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(c.caution.bg).padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Rounded.WarningAmber, null, tint = c.caution.fg)
                    Spacer(Modifier.width(10.dp))
                    Text("최근 4회 연속 상승 중입니다. 관리한계에 닿기 전에 점검 일정을 앞당기는 것을 권장합니다.",
                        style = MaterialTheme.typography.bodySmall, color = c.caution.fg)
                }
                Spacer(Modifier.height(12.dp))
            }
            Text("점검 기록", style = MaterialTheme.typography.titleSmall, modifier = Modifier.padding(vertical = 6.dp))
            m.history.reversed().forEach { rec ->
                val col = if (rec.isAnomaly) c.anomaly.fg else if (rec.t2 > rec.ucl * 0.85f) c.caution.fg else c.normal.fg
                Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(10.dp).clip(CircleShape).background(col))
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(rec.dateLabel, style = MaterialTheme.typography.titleSmall)
                        Text("${rec.conditionName} · ${rec.inspector}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("%.1f".format(rec.t2), style = MaterialTheme.typography.titleSmall, color = col)
                        Text(if (rec.synced) "동기화됨" else "전송 대기", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Box(Modifier.fillMaxWidth().height(1.dp).background(MaterialTheme.colorScheme.outlineVariant))
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
fun TopBar(title: String, subtitle: String?, onBack: () -> Unit, action: (@Composable () -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        androidx.compose.material3.IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Rounded.ArrowBack, "뒤로") }
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleLarge)
            if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        action?.invoke()
    }
}

// ───────────────────────── 수리 결과 ─────────────────────────

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun RepairScreen(onBack: () -> Unit, onDone: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    var cause by remember { mutableStateOf(vm.causeOptions.first()) }
    var action by remember { mutableStateOf("흡입 밸브 시트 교체, 밸브 스프링 교체, 가스켓 교체 후 재조립") }
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("수리 결과 입력", m.name, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(12.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    MachineThumb(machineImage(m), size = 52.dp)
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text("연결된 점검 · 오늘 09:12", style = MaterialTheme.typography.titleSmall)
                        Text("이상 · T² 236.4 / 174.2 · 예측 1순위 흡입 밸브 누설", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            Text("실제 원인", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(0.dp)) {
                vm.causeOptions.forEach { o ->
                    FilterChip(cause == o, { cause = o }, { Text(o) }, shape = RoundedCornerShape(12.dp),
                        leadingIcon = if (cause == o) ({ Icon(Icons.Rounded.CheckCircle, null, Modifier.size(16.dp)) }) else null,
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = MaterialTheme.colorScheme.primaryContainer))
                }
            }
            Spacer(Modifier.height(16.dp))
            Text("조치 내용", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                action, { action = it }, modifier = Modifier.fillMaxWidth().height(110.dp), shape = RoundedCornerShape(14.dp),
                colors = OutlinedTextFieldDefaults.colors(unfocusedContainerColor = MaterialTheme.colorScheme.surface, focusedContainerColor = MaterialTheme.colorScheme.surface, unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant),
            )
            Spacer(Modifier.height(16.dp))
            Text("교체 부품 사진", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Image(painterResource(com.factoryguardian.sound.R.drawable.spot_compressor), null, contentScale = ContentScale.Crop,
                    modifier = Modifier.size(84.dp).clip(RoundedCornerShape(14.dp)))
                Box(
                    Modifier.size(84.dp).clip(RoundedCornerShape(14.dp)).border(1.5.dp, MaterialTheme.colorScheme.outline, RoundedCornerShape(14.dp)).clickable {},
                    contentAlignment = Alignment.Center,
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Rounded.AddAPhoto, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("추가", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            FgCard(Modifier.fillMaxWidth()) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Mic, null, tint = MaterialTheme.colorScheme.primary)
                        Spacer(Modifier.width(8.dp))
                        Text("수리 후 녹음", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        TagChip("필수", tint = FgTheme.colors.anomaly.fg)
                    }
                    Spacer(Modifier.height(6.dp))
                    Text("같은 위치·조건에서 10초 녹음해 정상으로 돌아왔는지 확인합니다. 수리 전·후 녹음이 원인 분류 학습 데이터가 됩니다.",
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(10.dp))
                    SecondaryButton("수리 후 녹음하기", {}, Modifier.fillMaxWidth(), icon = Icons.Rounded.Mic)
                }
            }
            Spacer(Modifier.height(24.dp))
        }
        BottomActionBar(Modifier.navigationBarsPadding()) { PrimaryButton("저장하고 완료", onDone, icon = Icons.Rounded.CheckCircle) }
    }
}
