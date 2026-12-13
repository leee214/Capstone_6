package com.factoryguardian.sound.ui.screens

import android.content.Intent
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
import androidx.compose.foundation.horizontalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.AddAPhoto
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.GraphicEq
import androidx.compose.material.icons.rounded.HourglassTop
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.PhoneAndroid
import androidx.compose.material.icons.rounded.Psychology
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded.ShowChart
import androidx.compose.material.icons.rounded.WarningAmber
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
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.camera.Photos
import com.factoryguardian.sound.camera.rememberTakePhoto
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

// ───────────────────────── 추세 ─────────────────────────

@OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)
@Composable
fun TrendScreen(onBack: () -> Unit, onOpen: (String) -> Unit = {}, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine.collectAsStateWithLifecycle().value ?: return
    val references = (m.history.asReversed().map { it.conditionId to it.conditionName } +
        m.conditions.map { it.id to it.name }).distinctBy { it.first }
    var selectedReference by remember(m.id) { mutableStateOf<String?>(null) }
    var period by remember { mutableIntStateOf(2) }
    val c = FgTheme.colors
    val day = 24L * 3600 * 1000
    val since = when (period) { 0 -> System.currentTimeMillis() - 31 * day; 1 -> System.currentTimeMillis() - 92 * day; else -> 0L }
    val condId = selectedReference ?: references.firstOrNull()?.first
    val records = m.history.filter { (condId == null || it.conditionId == condId) && it.createdAt >= since }
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("상태 추세", m.name, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                references.forEach { (id, name) ->
                    FilterChip(condId == id, { selectedReference = id }, { Text(name) }, shape = RoundedCornerShape(12.dp),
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
                    if (records.isEmpty()) {
                        Text("이 조건·기간의 점검 기록이 없습니다.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(vertical = 30.dp).align(Alignment.CenterHorizontally))
                    } else {
                        ControlChart(records)
                    }
                    Spacer(Modifier.height(12.dp))
                    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                        listOf("1개월", "3개월", "전체").forEachIndexed { i, s ->
                            SegmentedButton(period == i, { period = i }, SegmentedButtonDefaults.itemShape(i, 3)) { Text(s) }
                        }
                    }
                }
            }
            Spacer(Modifier.height(12.dp))
            val rising = records.size >= 4 && records.takeLast(4).zipWithNext().all { (a, b) -> b.t2 > a.t2 }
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
            records.reversed().forEach { rec ->
                val col = if (rec.isAnomaly) c.anomaly.fg else if (rec.t2 > rec.ucl * 0.85f) c.caution.fg else c.normal.fg
                Row(Modifier.fillMaxWidth().clickable(enabled = !rec.demo) { onOpen(rec.id) }.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(10.dp).clip(CircleShape).background(col))
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(rec.dateLabel + if (rec.demo) " · 예시" else "", style = MaterialTheme.typography.titleSmall)
                        Text("${rec.conditionName} · ${rec.inspector}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("%.1f".format(rec.t2), style = MaterialTheme.typography.titleSmall, color = col)
                        Text(if (rec.demo) "예시 기록" else if (rec.synced) "동기화됨" else "전송 대기", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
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
fun RepairScreen(onBack: () -> Unit, onDone: () -> Unit, onAfterRecord: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine.collectAsStateWithLifecycle().value ?: return
    val r = vm.result.collectAsStateWithLifecycle().value
    val options = remember(m.id) { vm.causeOptions(m) }
    val predicted = r?.takeIf { it.isAnomaly }?.causes?.firstOrNull()?.name // 이상 판정일 때만 예측 원인을 미리 고른다
    var cause by remember(m.id, predicted) { mutableStateOf(predicted?.takeIf { it in options } ?: options.first()) }
    var other by remember { mutableStateOf("") }
    var action by remember { mutableStateOf("") }
    var photo by remember { mutableStateOf<String?>(null) }
    val takePhoto = rememberTakePhoto { photo = it }
    val finalCause = if (cause.startsWith("기타")) other.ifBlank { "기타" } else cause
    val canSave = action.isNotBlank() && (!cause.startsWith("기타") || other.isNotBlank())
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("수리 결과 입력", m.name, onBack)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(12.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    MachineThumb(machineImage(m), size = 52.dp)
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        if (r != null) {
                            Text("연결된 점검 · ${r.createdLabel}", style = MaterialTheme.typography.titleSmall)
                            Text("${if (r.isAnomaly) "이상" else "정상"} · T² %.1f / %.1f".format(r.t2, r.ucl) + (predicted?.let { " · 예측 1순위 $it" } ?: ""),
                                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        } else {
                            Text("연결된 점검 없음", style = MaterialTheme.typography.titleSmall)
                            Text("점검 없이 수리 기록만 남깁니다", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            Text("실제 원인", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(0.dp)) {
                options.forEach { o ->
                    FilterChip(cause == o, { cause = o }, { Text(o) }, shape = RoundedCornerShape(12.dp),
                        leadingIcon = if (cause == o) ({ Icon(Icons.Rounded.CheckCircle, null, Modifier.size(16.dp)) }) else null,
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = MaterialTheme.colorScheme.primaryContainer))
                }
            }
            if (cause.startsWith("기타")) {
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(other, { other = it }, label = { Text("원인 직접 입력") }, singleLine = true, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(14.dp))
            }
            Spacer(Modifier.height(16.dp))
            Text("조치 내용", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                action, { action = it }, modifier = Modifier.fillMaxWidth().height(110.dp), shape = RoundedCornerShape(14.dp),
                placeholder = { Text("예: 흡입 밸브 시트·스프링 교체 후 재조립") },
                colors = OutlinedTextFieldDefaults.colors(unfocusedContainerColor = MaterialTheme.colorScheme.surface, focusedContainerColor = MaterialTheme.colorScheme.surface, unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant),
            )
            Spacer(Modifier.height(16.dp))
            Text("교체 부품 사진", style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                val bmp = remember(photo) { photo?.let { Photos.load(it, 400)?.asImageBitmap() } }
                if (bmp != null) Image(bmp, null, contentScale = ContentScale.Crop, modifier = Modifier.size(84.dp).clip(RoundedCornerShape(14.dp)))
                Box(
                    Modifier.size(84.dp).clip(RoundedCornerShape(14.dp)).border(1.5.dp, MaterialTheme.colorScheme.outline, RoundedCornerShape(14.dp)).clickable { takePhoto() },
                    contentAlignment = Alignment.Center,
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Rounded.AddAPhoto, null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(if (bmp == null) "촬영" else "다시", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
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
                        TagChip("권장", tint = FgTheme.colors.caution.fg)
                    }
                    Spacer(Modifier.height(6.dp))
                    Text("저장한 뒤 같은 위치·조건에서 10초 녹음해 정상으로 돌아왔는지 확인합니다. 수리 전·후 녹음이 원인 분류 학습 데이터가 됩니다.",
                        style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(10.dp))
                    SecondaryButton("저장하고 수리 후 녹음", {
                        if (canSave) vm.saveRepair(finalCause, action, photo, r?.id, r?.condition?.id ?: m.conditions.firstOrNull()?.id, afterRecord = true) { onAfterRecord() }
                    }, Modifier.fillMaxWidth(), icon = Icons.Rounded.Mic)
                }
            }
            Spacer(Modifier.height(24.dp))
        }
        BottomActionBar(Modifier.navigationBarsPadding()) {
            PrimaryButton("저장하고 완료", { vm.saveRepair(finalCause, action, photo, r?.id, null, afterRecord = false) { onDone() } },
                icon = Icons.Rounded.CheckCircle, enabled = canSave)
        }
    }
}
