package com.factoryguardian.sound.ui.screens

import android.Manifest
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.DocumentScanner
import androidx.compose.material.icons.rounded.ErrorOutline
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material.icons.rounded.QrCode2
import androidx.compose.material.icons.rounded.Stop
import androidx.compose.material.icons.rounded.TouchApp
import androidx.compose.material.icons.rounded.Verified
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.R
import com.factoryguardian.sound.audio.AudioCapture
import com.factoryguardian.sound.camera.Photos
import com.factoryguardian.sound.camera.rememberTakePhoto
import com.factoryguardian.sound.data.FgRepository
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.IconBadge
import com.factoryguardian.sound.ui.components.InfoRow
import com.factoryguardian.sound.ui.components.LevelMeter
import com.factoryguardian.sound.ui.components.MetricTile
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.SecondaryButton
import com.factoryguardian.sound.ui.components.StepDots
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.theme.FgTheme

/** 등록 모드 공통 틀: 상단(뒤로·제목·단계 점) + 본문 스크롤 + 하단 버튼. */
@Composable
private fun EnrollFrame(
    step: Int, title: String, subtitle: String, onBack: () -> Unit, button: String, onNext: () -> Unit,
    enabled: Boolean = true, addMode: Boolean = false, content: @Composable () -> Unit,
) {
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar(if (addMode) "운전 조건 추가" else "설비 등록", "서비스 엔지니어 모드", onBack) { StepDots(5, step, Modifier.padding(end = 12.dp)) }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
            Text("${step + 1} / 5", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.height(2.dp))
            Text(title, style = MaterialTheme.typography.headlineSmall)
            Spacer(Modifier.height(4.dp))
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(18.dp))
            content()
            Spacer(Modifier.height(24.dp))
        }
        BottomActionBar(Modifier.navigationBarsPadding()) { PrimaryButton(button, onNext, enabled = enabled) }
    }
}

@Composable
private fun Field(label: String, value: String, onChange: (String) -> Unit, modifier: Modifier = Modifier) {
    OutlinedTextField(value, onChange, label = { Text(label) }, singleLine = true, shape = RoundedCornerShape(14.dp),
        modifier = modifier.fillMaxWidth().padding(vertical = 3.dp))
}

@Composable
private fun MessageEffect(vm: EnrollViewModel) {
    val msg by vm.message.collectAsStateWithLifecycle()
    msg?.let {
        AlertDialog(onDismissRequest = vm::clearMessage, confirmButton = { TextButton(vm::clearMessage) { Text("확인") } }, text = { Text(it) })
    }
}

// 1. 설비 id·QR + 종류 + 명판 인식

@Composable
fun EnrollInfoScreen(onBack: () -> Unit, onNext: () -> Unit, vm: EnrollViewModel = hiltViewModel()) {
    val d by vm.draft.collectAsStateWithLifecycle()
    val busy by vm.ocrBusy.collectAsStateWithLifecycle()
    val takeNameplate = rememberTakePhoto { vm.recognizeNameplate(it) }
    val types = listOf(R.drawable.machine_compressor to "왕복동·스크루", R.drawable.machine_fan to "원심·축류", R.drawable.machine_gearbox to "헬리컬·웜")
    MessageEffect(vm)
    EnrollFrame(0, "어떤 설비인가요?", "설비 번호를 정하고 종류를 고른 뒤 명판을 찍으면 사양이 채워집니다.", onBack, "다음 · 사진과 녹음 위치",
        { vm.saveDraft(onNext) }, enabled = d.machineId.isNotBlank() && d.name.isNotBlank()) {
        FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconBadge(Icons.Rounded.QrCode2, FgTheme.colors.normal.bg, FgTheme.colors.normal.fg)
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text("설비 QR 내용", style = MaterialTheme.typography.titleSmall)
                    Text("FG:${d.machineId} · 이 내용으로 QR 스티커를 만들어 붙입니다", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Spacer(Modifier.height(10.dp))
        Field("설비 번호", d.machineId, { v -> vm.update { it.copy(machineId = v.uppercase().filter { c -> c.isLetterOrDigit() || c == '-' }) } })
        Spacer(Modifier.height(12.dp))
        Text("설비 종류", style = MaterialTheme.typography.titleSmall)
        Spacer(Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            types.forEachIndexed { i, (img, sub) ->
                val sel = d.typeIndex == i
                Column(
                    Modifier.weight(1f).clip(RoundedCornerShape(18.dp))
                        .background(if (sel) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface)
                        .border(if (sel) 2.dp else 1.dp, if (sel) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(18.dp))
                        .clickable { vm.setType(i) }.padding(10.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Image(painterResource(img), null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxWidth().aspectRatio(4f / 3f))
                    Spacer(Modifier.height(6.dp))
                    Text(com.factoryguardian.sound.ui.screens.EnrollDraft.TYPES[i].first, style = MaterialTheme.typography.labelLarge)
                    Text(sub, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        Field("설비 이름", d.name, { v -> vm.update { it.copy(name = v) } })
        Field("설치 위치", d.location, { v -> vm.update { it.copy(location = v) } })
        Spacer(Modifier.height(12.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.DocumentScanner, null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(8.dp))
                    Text("명판 인식으로 자동 입력", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    TagChip("ML Kit 문자 인식", icon = Icons.Rounded.AutoAwesome, tint = MaterialTheme.colorScheme.primary)
                }
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    val bmp = remember(d.nameplatePhoto) { d.nameplatePhoto?.let { Photos.load(it, 400)?.asImageBitmap() } }
                    if (bmp != null) {
                        Image(bmp, null, contentScale = ContentScale.Crop, modifier = Modifier.size(64.dp).clip(RoundedCornerShape(12.dp)))
                        Spacer(Modifier.width(10.dp))
                    }
                    SecondaryButton(if (busy) "인식하는 중…" else if (bmp == null) "명판 촬영" else "다시 촬영", { if (!busy) takeNameplate() },
                        Modifier.weight(1f), icon = Icons.Rounded.PhotoCamera)
                }
                Spacer(Modifier.height(8.dp))
                Field("제조사", d.maker, { v -> vm.update { it.copy(maker = v) } })
                Field("모델", d.model, { v -> vm.update { it.copy(model = v) } })
                Field("출력", d.power, { v -> vm.update { it.copy(power = v) } })
                Field("회전수", d.rpm, { v -> vm.update { it.copy(rpm = v) } })
                Field("베어링", d.bearing, { v -> vm.update { it.copy(bearing = v) } })
                Text("인식값은 저장 전에 직접 고칠 수 있습니다", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

// 2. 녹음 위치 사진 + 지점 지정

@Composable
fun EnrollPhotoScreen(onBack: () -> Unit, onNext: () -> Unit, vm: EnrollViewModel = hiltViewModel()) {
    val d by vm.draft.collectAsStateWithLifecycle()
    val takeSpot = rememberTakePhoto { p -> vm.update { it.copy(spotPhoto = p, pinX = 0.5f, pinY = 0.5f) } }
    EnrollFrame(1, "녹음 위치를 정해 주세요", "녹음할 지점을 가까이서 찍고, 사진에서 그 지점을 누르세요. 점검할 때 이 사진과 위치로 안내합니다.", onBack,
        if (d.spotPhoto == null) "사진 없이 다음" else "다음 · 운전 조건", { vm.saveDraft(onNext) }) {
        Box(
            Modifier.fillMaxWidth().aspectRatio(3f / 4f).clip(RoundedCornerShape(18.dp)).background(Color(0xFFEEF1F5))
                .pointerInput(d.spotPhoto) {
                    detectTapGestures { o -> if (d.spotPhoto != null) vm.update { it.copy(pinX = o.x / size.width, pinY = o.y / size.height) } }
                },
        ) {
            val bmp = remember(d.spotPhoto) { d.spotPhoto?.let { Photos.load(it)?.asImageBitmap() } }
            if (bmp != null) {
                Image(bmp, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                PinOverlay(Offset(d.pinX, d.pinY), Modifier.fillMaxSize(), label = "녹음 지점")
                Row(
                    Modifier.align(Alignment.BottomStart).padding(10.dp).clip(RoundedCornerShape(10.dp)).background(Color.Black.copy(alpha = 0.55f)).padding(horizontal = 8.dp, vertical = 5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Rounded.TouchApp, null, tint = Color.White, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("눌러서 지점 이동", color = Color.White, style = MaterialTheme.typography.labelSmall)
                }
            } else {
                Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(Icons.Rounded.PhotoCamera, null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(40.dp))
                    Spacer(Modifier.height(6.dp))
                    Text("녹음 지점 근접 사진", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Spacer(Modifier.height(10.dp))
        SecondaryButton(if (d.spotPhoto == null) "사진 찍기" else "다시 찍기", takeSpot, Modifier.fillMaxWidth(), icon = Icons.Rounded.PhotoCamera)
        Spacer(Modifier.height(16.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Row {
                    Text("녹음 거리", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Text("${d.distanceCm} cm", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                }
                Slider(((d.distanceCm - 10) / 70f).coerceIn(0f, 1f), { v -> vm.update { it.copy(distanceCm = (10 + v * 70).toInt()) } })
                Field("녹음 위치 설명", d.recordingPoint, { v -> vm.update { it.copy(recordingPoint = v) } })
                Text("예: 흡입구 보호망 정면 50 cm. 회전체에 닿지 않는 거리로 정합니다.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

// 3. 운전 조건

@Composable
fun EnrollConditionScreen(onBack: () -> Unit, onNext: () -> Unit, vm: EnrollViewModel = hiltViewModel()) {
    val d by vm.draft.collectAsStateWithLifecycle()
    var adding by remember { mutableStateOf(false) }
    var name by remember { mutableStateOf("") }
    var desc by remember { mutableStateOf("") }
    EnrollFrame(2, if (d.addCondition) "추가할 운전 조건" else "운전 조건을 등록하세요",
        if (d.addCondition) "${d.name}에 새 운전 조건을 추가합니다. 기존 조건의 기준은 그대로 두고, 새 조건의 정상 녹음 ${com.factoryguardian.sound.engine.Enrollment.MIN_CLIPS_CONDITION}개로 중심과 관리한계를 정합니다."
        else "조건마다 정상 소리 기준을 따로 만듭니다. 평소 쓰는 운전 상태를 모두 넣어 주세요.",
        onBack, "다음 · 정상 소리 녹음", { vm.saveDraft(onNext) }, enabled = d.conditions.any { !it.locked }, addMode = d.addCondition) {
        d.conditions.forEach { c ->
            FgCard(Modifier.fillMaxWidth().padding(vertical = 5.dp), padding = PaddingValues(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(40.dp).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.primaryContainer), contentAlignment = Alignment.Center) {
                        Text(c.name.take(1), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
                    }
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(c.name, style = MaterialTheme.typography.titleSmall)
                        Text(c.description.ifBlank { "-" }, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (c.locked) TagChip("등록됨", icon = Icons.Rounded.Lock)
                    else {
                        TagChip("${c.required}회 녹음")
                        IconButton({ vm.removeCondition(c.id) }) { Icon(Icons.Rounded.Delete, "삭제", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                    }
                }
            }
        }
        Spacer(Modifier.height(6.dp))
        Row(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
                .border(1.5.dp, MaterialTheme.colorScheme.outline, RoundedCornerShape(16.dp)).clickable { name = ""; desc = ""; adding = true }.padding(16.dp),
            horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Rounded.Add, null, tint = MaterialTheme.colorScheme.primary)
            Spacer(Modifier.width(6.dp))
            Text("조건 추가", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
        }
        Spacer(Modifier.height(16.dp))
        Text("조건이 바뀌면 소리도 바뀝니다. 등록하지 않은 조건에서 점검하면 정상도 이상으로 판정될 수 있어, 점검 화면에서는 등록된 조건만 고를 수 있습니다.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
    if (adding) {
        AlertDialog(
            onDismissRequest = { adding = false },
            title = { Text("운전 조건 추가") },
            text = {
                Column {
                    Field("조건 이름(예: 고속)", name, { name = it })
                    Field("설명(예: 인버터 60 Hz · 댐퍼 100%)", desc, { desc = it })
                }
            },
            confirmButton = { TextButton({ if (name.isNotBlank()) { vm.addCondition(name, desc); adding = false } }) { Text("추가") } },
            dismissButton = { TextButton({ adding = false }) { Text("취소") } },
        )
    }
}

// 4. 조건별 정상 녹음

@Composable
fun EnrollRecordScreen(onBack: () -> Unit, onNext: () -> Unit, vm: EnrollViewModel = hiltViewModel()) {
    val d by vm.draft.collectAsStateWithLifecycle()
    val clips by vm.clips.collectAsStateWithLifecycle()
    val recording by vm.recording.collectAsStateWithLifecycle()
    val live by vm.live.collectAsStateWithLifecycle()
    val quality by vm.lastQuality.collectAsStateWithLifecycle()
    val open = d.conditions.filterNot { it.locked }
    var selected by remember(open.map { it.id }) { mutableStateOf(open.firstOrNull { c -> clips.count { it.conditionId == c.id } < c.required }?.id ?: open.firstOrNull()?.id) }
    val (micOk, askMic) = rememberPermission(Manifest.permission.RECORD_AUDIO)
    MessageEffect(vm)
    EnrollFrame(3, "정상 소리를 녹음하세요", "설비가 정상일 때의 소리로 기준을 만듭니다. 시간대를 나눠 녹음하면 기준이 더 튼튼해집니다.", onBack, "다음 · 기준 만들기",
        onNext, enabled = recording == null && open.isNotEmpty(), addMode = d.addCondition) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            open.take(2).forEach { c -> ConditionProgress(c.name, clips.count { it.conditionId == c.id }, c.required, Modifier.weight(1f)) }
        }
        if (open.size > 2) {
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                open.drop(2).take(2).forEach { c -> ConditionProgress(c.name, clips.count { it.conditionId == c.id }, c.required, Modifier.weight(1f)) }
            }
        }
        Spacer(Modifier.height(14.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            open.forEach { c ->
                FilterChip(selected == c.id, { if (recording == null) selected = c.id }, { Text(c.name) }, shape = RoundedCornerShape(12.dp),
                    colors = FilterChipDefaults.filterChipColors(selectedContainerColor = MaterialTheme.colorScheme.primaryContainer))
            }
        }
        Spacer(Modifier.height(10.dp))
        val cur = open.firstOrNull { it.id == selected }
        val l = live
        if (recording != null && l != null) {
            FgCard(Modifier.fillMaxWidth()) {
                Column {
                    Text(when (l.phase) {
                        AudioCapture.Phase.PREPARING -> "준비 중 · 휴대폰을 고정하세요"
                        AudioCapture.Phase.RECORDING -> "녹음 중 · %.1f초 남음".format((l.totalS - l.elapsedS).coerceAtLeast(0f))
                        AudioCapture.Phase.PROCESSING -> "16 kHz 변환 · 품질 검사"
                    }, style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(8.dp))
                    LevelMeter(((l.levelDbfs + 70) / 70).toFloat().coerceIn(0f, 1f))
                }
            }
            Spacer(Modifier.height(10.dp))
            SecondaryButton("녹음 취소", vm::cancelRecord, Modifier.fillMaxWidth(), icon = Icons.Rounded.Stop)
        } else if (cur != null) {
            val n = clips.count { it.conditionId == cur.id }
            PrimaryButton("${cur.name} 녹음 (${n + 1}/${cur.required})", { if (micOk) vm.record(cur.id) else askMic() }, icon = Icons.Rounded.Mic)
        }
        quality?.let { q ->
            Spacer(Modifier.height(10.dp))
            FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(12.dp)) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(if (q.passed) Icons.Rounded.CheckCircle else Icons.Rounded.ErrorOutline, null,
                            tint = if (q.passed) FgTheme.colors.normal.fg else FgTheme.colors.anomaly.fg)
                        Spacer(Modifier.width(8.dp))
                        Text(if (q.passed) "저장했습니다 · 품질 ${q.score}" else "품질 불합격 · 저장하지 않았습니다", style = MaterialTheme.typography.titleSmall)
                    }
                    q.items.filterNot { it.passed }.forEach { Text("· ${it.name} ${it.value}: ${it.guide}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                }
            }
        }
        Spacer(Modifier.height(14.dp))
        if (cur != null) {
            val list = clips.filter { it.conditionId == cur.id }.reversed()
            FgCard(Modifier.fillMaxWidth()) {
                Column {
                    Text("녹음 목록 · ${cur.name}", style = MaterialTheme.typography.titleSmall)
                    if (list.isEmpty()) Text("아직 없습니다", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(vertical = 8.dp))
                    list.forEachIndexed { i, c ->
                        Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                            Text("#${list.size - i}", style = MaterialTheme.typography.labelLarge, modifier = Modifier.width(36.dp))
                            Text("${FgRepository.dateLabel(c.createdAt)} · 10.0초", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                            TagChip("품질 ${c.qualityScore}", tint = FgTheme.colors.normal.fg)
                            IconButton({ vm.deleteClip(c) }, enabled = recording == null) { Icon(Icons.Rounded.Delete, "삭제", tint = MaterialTheme.colorScheme.onSurfaceVariant) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ConditionProgress(name: String, done: Int, total: Int, modifier: Modifier = Modifier) {
    FgCard(modifier, padding = PaddingValues(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(56.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(progress = { (done / total.toFloat()).coerceAtMost(1f) }, modifier = Modifier.fillMaxSize(), strokeWidth = 6.dp,
                    color = if (done >= total) FgTheme.colors.normal.fg else MaterialTheme.colorScheme.primary, trackColor = MaterialTheme.colorScheme.surfaceVariant)
                if (done >= total) Icon(Icons.Rounded.CheckCircle, null, tint = FgTheme.colors.normal.fg)
                else Text("$done", style = MaterialTheme.typography.titleSmall)
            }
            Spacer(Modifier.width(12.dp))
            Column {
                Text(name, style = MaterialTheme.typography.titleSmall)
                Text("$done / $total", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

// 5. 기준 생성·확인

@Composable
fun EnrollVerifyScreen(onBack: () -> Unit, onDone: () -> Unit, vm: EnrollViewModel = hiltViewModel()) {
    val d by vm.draft.collectAsStateWithLifecycle()
    val rows by vm.verify.collectAsStateWithLifecycle()
    val c = FgTheme.colors
    LaunchedEffect(Unit) { vm.buildBaselines() }
    MessageEffect(vm)
    val ready = rows?.isNotEmpty() == true && rows!!.all { it.message == null }
    EnrollFrame(4, if (ready) "정상 기준이 준비됐습니다" else "정상 기준 만들기",
        if (d.addCondition) "등록 녹음으로 휴대폰에서 기준을 계산했습니다. 관리한계는 각 녹음을 나머지 녹음 평균으로 평가한 T²의 최댓값입니다. 서버 기준을 받으면 그것으로 바뀝니다."
        else "등록 녹음으로 휴대폰에서 기준을 계산했습니다. 관리한계는 각 녹음을 빼고 나머지로 다시 만든 기준으로 그 녹음을 평가한 T²의 최댓값입니다. 서버 기준을 받으면 그것으로 바뀝니다.",
        onBack, if (ready) "등록 완료" else "녹음을 더 해 주세요", { vm.finish(onDone) }, enabled = ready, addMode = d.addCondition) {
        if (rows == null) {
            Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        }
        rows?.forEach { row ->
            FgCard(Modifier.fillMaxWidth().padding(vertical = 5.dp)) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(if (row.message == null) Icons.Rounded.Verified else Icons.Rounded.ErrorOutline, null, tint = if (row.message == null) c.normal.fg else c.caution.fg)
                        Spacer(Modifier.width(8.dp))
                        Text("${row.condition.name} 조건 기준", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        TagChip(if (row.message == null) "계산 완료" else "녹음 부족", tint = if (row.message == null) c.normal.fg else c.caution.fg)
                    }
                    Spacer(Modifier.height(12.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        MetricTile("정상 녹음", "${row.clips}", Modifier.weight(1f), unit = "개")
                        MetricTile("관리한계", row.ucl?.let { "%.1f".format(it) } ?: "-", Modifier.weight(1f))
                        MetricTile("필요", "${row.condition.required}", Modifier.weight(1f), unit = "개")
                    }
                    if (row.message != null) {
                        Spacer(Modifier.height(8.dp))
                        Text(row.message, style = MaterialTheme.typography.bodySmall, color = c.caution.fg)
                    }
                    if (row.loo.isNotEmpty() && row.ucl != null) {
                        Spacer(Modifier.height(14.dp))
                        Text("등록 녹음 T² 분포(각 녹음을 나머지로 평가)", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Spacer(Modifier.height(8.dp))
                        LooHistogram(row.loo, row.ucl)
                    }
                }
            }
        }
        Spacer(Modifier.height(8.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Text("등록 정보", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                InfoRow("설비", "${d.name} (${d.machineId})")
                InfoRow("녹음 위치", d.recordingPoint.ifBlank { "${d.distanceCm} cm" })
                InfoRow("서버 전송", "등록 녹음·설비 정보는 동기화 대기열로")
            }
        }
    }
}

@Composable
private fun LooHistogram(values: List<Double>, ucl: Double) {
    val primary = MaterialTheme.colorScheme.primary
    val danger = FgTheme.colors.anomaly.fg
    val top = maxOf(ucl, values.max()) * 1.15
    val bins = IntArray(8)
    values.forEach { v -> bins[(v / top * bins.size).toInt().coerceIn(0, bins.size - 1)]++ }
    Canvas(Modifier.fillMaxWidth().height(110.dp)) {
        val bw = size.width / bins.size
        val maxB = bins.max().coerceAtLeast(1)
        bins.forEachIndexed { i, b ->
            val h = size.height * 0.85f * b / maxB
            drawRoundRect(primary.copy(alpha = 0.75f), Offset(i * bw + bw * 0.15f, size.height - h), Size(bw * 0.7f, h), CornerRadius(6f))
        }
        val ux = (size.width * (ucl / top)).toFloat()
        drawLine(danger, Offset(ux, 0f), Offset(ux, size.height), 4f, pathEffect = PathEffect.dashPathEffect(floatArrayOf(12f, 10f)))
    }
    Row(Modifier.fillMaxWidth()) {
        Text("0", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f))
        Text("UCL %.1f".format(ucl), style = MaterialTheme.typography.labelSmall, color = danger)
    }
}
