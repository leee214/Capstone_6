package com.factoryguardian.sound.ui.screens

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.DocumentScanner
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Mic
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material.icons.rounded.QrCode2
import androidx.compose.material.icons.rounded.TouchApp
import androidx.compose.material.icons.rounded.Verified
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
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
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.factoryguardian.sound.R
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.IconBadge
import com.factoryguardian.sound.ui.components.InfoRow
import com.factoryguardian.sound.ui.components.MetricTile
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.StepDots
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.theme.FgTheme
import com.factoryguardian.sound.ui.theme.Teal500

/** 등록 모드 공통 틀: 상단(뒤로·제목·단계 점) + 본문 스크롤 + 하단 버튼. */
@Composable
private fun EnrollFrame(step: Int, title: String, subtitle: String, onBack: () -> Unit, button: String, onNext: () -> Unit, content: @Composable () -> Unit) {
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).statusBarsPadding()) {
        TopBar("설비 등록", "서비스 엔지니어 모드", onBack) { StepDots(5, step, Modifier.padding(end = 12.dp)) }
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
        BottomActionBar(Modifier.navigationBarsPadding()) { PrimaryButton(button, onNext) }
    }
}

// 1. QR 연결 + 설비 종류 + 명판 인식

@Composable
fun EnrollInfoScreen(onBack: () -> Unit, onNext: () -> Unit) {
    var type by remember { mutableIntStateOf(0) }
    val types = listOf(
        Triple("공기압축기", R.drawable.machine_compressor, "왕복동·스크루"),
        Triple("송풍기·팬", R.drawable.machine_fan, "원심·축류"),
        Triple("기어 감속기", R.drawable.machine_gearbox, "헬리컬·웜"),
    )
    EnrollFrame(0, "어떤 설비인가요?", "QR을 붙이고 종류를 고르면 필요한 사양 항목이 맞춰집니다.", onBack, "다음 · 사진과 녹음 위치", onNext) {
        FgCard(Modifier.fillMaxWidth(), padding = PaddingValues(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconBadge(Icons.Rounded.QrCode2, FgTheme.colors.normal.bg, FgTheme.colors.normal.fg)
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text("QR 연결됨", style = MaterialTheme.typography.titleSmall)
                    Text("FG-QR-000231 → 새 설비 FN-14", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Icon(Icons.Rounded.CheckCircle, null, tint = FgTheme.colors.normal.fg)
            }
        }
        Spacer(Modifier.height(16.dp))
        Text("설비 종류", style = MaterialTheme.typography.titleSmall)
        Spacer(Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            types.forEachIndexed { i, (name, img, sub) ->
                val sel = type == i
                Column(
                    Modifier.weight(1f).clip(RoundedCornerShape(18.dp))
                        .background(if (sel) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface)
                        .border(if (sel) 2.dp else 1.dp, if (sel) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(18.dp))
                        .clickable { type = i }.padding(10.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Image(painterResource(img), null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxWidth().aspectRatio(4f / 3f))
                    Spacer(Modifier.height(6.dp))
                    Text(name, style = MaterialTheme.typography.labelLarge)
                    Text(sub, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Spacer(Modifier.height(16.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.DocumentScanner, null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(Modifier.width(8.dp))
                    Text("명판 인식으로 자동 입력", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    TagChip("ML Kit 문자 인식", icon = Icons.Rounded.AutoAwesome, tint = MaterialTheme.colorScheme.primary)
                }
                Spacer(Modifier.height(10.dp))
                InfoRow("제조사", "OO기계")
                InfoRow("모델", "TB-75 원심 송풍기")
                InfoRow("출력", "7.5 kW · 4극")
                InfoRow("회전수", "1,780 rpm")
                InfoRow("베어링", "6308ZZ / 6306ZZ")
                Spacer(Modifier.height(6.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.Edit, null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("인식값은 저장 전에 직접 고칠 수 있습니다", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

// 2. 설비 사진 + 녹음 위치 지정

@Composable
fun EnrollPhotoScreen(onBack: () -> Unit, onNext: () -> Unit) {
    var dist by remember { mutableFloatStateOf(0.5f) }
    EnrollFrame(1, "녹음 위치를 정해 주세요", "사진에서 소리가 가장 잘 들리는 지점을 누르세요. 점검할 때 이 위치로 안내합니다.", onBack, "다음 · 운전 조건", onNext) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Box(Modifier.weight(1.25f).aspectRatio(3f / 4f).clip(RoundedCornerShape(18.dp))) {
                Image(painterResource(R.drawable.spot_fan), null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                PinOverlay(Offset(0.5f, 0.5f), Modifier.fillMaxSize(), label = "녹음 지점")
                Row(
                    Modifier.align(Alignment.BottomStart).padding(10.dp).clip(RoundedCornerShape(10.dp)).background(Color.Black.copy(alpha = 0.55f)).padding(horizontal = 8.dp, vertical = 5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Rounded.TouchApp, null, tint = Color.White, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("눌러서 이동", color = Color.White, style = MaterialTheme.typography.labelSmall)
                }
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Box(Modifier.fillMaxWidth().aspectRatio(4f / 3f).clip(RoundedCornerShape(16.dp)).background(Color(0xFFEEF1F5))) {
                    Image(painterResource(R.drawable.machine_fan), null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize().padding(6.dp))
                    Text("전체 사진", style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(8.dp))
                }
                PhotoSlot("명판 사진", true)
                PhotoSlot("배치 사진", false)
            }
        }
        Spacer(Modifier.height(16.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Row {
                    Text("녹음 거리", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Text("${(20 + dist * 60).toInt()} cm", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                }
                Slider(dist, { dist = it })
                Text("휴대폰 아래쪽 마이크를 흡입구 보호망 중심을 향하게 둡니다. 회전체에 닿지 않는 거리로 정합니다.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun PhotoSlot(label: String, done: Boolean) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
            .border(1.dp, MaterialTheme.colorScheme.outlineVariant, RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface).clickable {}.padding(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(if (done) Icons.Rounded.CheckCircle else Icons.Rounded.PhotoCamera, null,
            tint = if (done) FgTheme.colors.normal.fg else MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(20.dp))
        Spacer(Modifier.width(8.dp))
        Text(label, style = MaterialTheme.typography.labelLarge)
    }
}

// 3. 운전 조건

@Composable
fun EnrollConditionScreen(onBack: () -> Unit, onNext: () -> Unit) {
    EnrollFrame(2, "운전 조건을 등록하세요", "조건마다 정상 소리 기준을 따로 만듭니다. 평소 쓰는 운전 상태를 모두 넣어 주세요.", onBack, "다음 · 정상 소리 녹음", onNext) {
        listOf(
            Triple("고속", "인버터 60 Hz · 댐퍼 100%", "20회 녹음"),
            Triple("중속", "인버터 45 Hz · 댐퍼 70%", "20회 녹음"),
        ).forEach { (n, d, r) ->
            FgCard(Modifier.fillMaxWidth().padding(vertical = 5.dp), padding = PaddingValues(14.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(40.dp).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.primaryContainer), contentAlignment = Alignment.Center) {
                        Text(n.take(1), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
                    }
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(n, style = MaterialTheme.typography.titleSmall)
                        Text(d, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    TagChip(r)
                }
            }
        }
        Spacer(Modifier.height(6.dp))
        Row(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp))
                .border(1.5.dp, MaterialTheme.colorScheme.outline, RoundedCornerShape(16.dp)).clickable {}.padding(16.dp),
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
}

// 4. 조건별 정상 녹음

@Composable
fun EnrollRecordScreen(onBack: () -> Unit, onNext: () -> Unit) {
    EnrollFrame(3, "정상 소리를 녹음하세요", "설비가 정상일 때의 소리로 기준을 만듭니다. 시간대를 나눠 녹음하면 기준이 더 튼튼해집니다.", onBack, "다음 · 기준 만들기", onNext) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            ConditionProgress("고속", 20, 20, Modifier.weight(1f))
            ConditionProgress("중속", 7, 20, Modifier.weight(1f))
        }
        Spacer(Modifier.height(14.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Text("최근 녹음 · 중속", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                listOf("08:40" to 97, "08:38" to 95, "08:35" to 62, "08:33" to 96).forEachIndexed { i, (t, q) ->
                    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("#${7 - i}", style = MaterialTheme.typography.labelLarge, modifier = Modifier.width(32.dp))
                        Text("오늘 $t · 10.0초", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
                        val ok = q >= 80
                        TagChip(if (ok) "품질 $q" else "재녹음 필요", tint = if (ok) FgTheme.colors.normal.fg else FgTheme.colors.anomaly.fg)
                    }
                }
            }
        }
        Spacer(Modifier.height(14.dp))
        PrimaryButton("중속 다음 녹음 (8/20)", {}, icon = Icons.Rounded.Mic)
    }
}

@Composable
private fun ConditionProgress(name: String, done: Int, total: Int, modifier: Modifier = Modifier) {
    FgCard(modifier, padding = PaddingValues(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(56.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(progress = { done / total.toFloat() }, modifier = Modifier.fillMaxSize(), strokeWidth = 6.dp,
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

// 5. 기준 생성·검증

@Composable
fun EnrollVerifyScreen(onBack: () -> Unit, onDone: () -> Unit) {
    val c = FgTheme.colors
    EnrollFrame(4, "정상 기준이 준비됐습니다", "남겨 둔 정상 녹음으로 오경보를 미리 확인했습니다.", onBack, "등록 완료", onDone) {
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.Verified, null, tint = c.normal.fg)
                    Spacer(Modifier.width(8.dp))
                    Text("고속 조건 기준", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    TagChip("검증 통과", tint = c.normal.fg)
                }
                Spacer(Modifier.height(12.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    MetricTile("학습 녹음", "16", Modifier.weight(1f), unit = "개")
                    MetricTile("관리한계", "151.8", Modifier.weight(1f))
                    MetricTile("오경보", "0/4", Modifier.weight(1f), color = c.normal.fg)
                }
                Spacer(Modifier.height(14.dp))
                Text("검증 녹음 T² 분포", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(8.dp))
                val bars = listOf(2, 5, 7, 4, 2, 1, 0, 0)
                val primary = MaterialTheme.colorScheme.primary
                val danger = c.anomaly.fg
                Canvas(Modifier.fillMaxWidth().height(110.dp)) {
                    val bw = size.width / (bars.size + 1)
                    val maxB = bars.max()
                    bars.forEachIndexed { i, b ->
                        val h = size.height * 0.85f * b / maxB
                        drawRoundRect(primary.copy(alpha = 0.75f), Offset(i * bw + bw * 0.15f, size.height - h), Size(bw * 0.7f, h), CornerRadius(6f))
                    }
                    val ux = bw * 6.2f
                    drawLine(danger, Offset(ux, 0f), Offset(ux, size.height), 4f, pathEffect = PathEffect.dashPathEffect(floatArrayOf(12f, 10f)))
                }
                Row(Modifier.fillMaxWidth()) {
                    Text("낮음", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f))
                    Text("UCL", style = MaterialTheme.typography.labelSmall, color = danger)
                    Spacer(Modifier.weight(0.35f))
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        FgCard(Modifier.fillMaxWidth()) {
            Column {
                Text("남은 작업", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                InfoRow("중속 조건", "정상 녹음 13개 더 필요")
                InfoRow("점검 주기", "주 1회 · 화요일 오전")
                InfoRow("담당자", "현장 담당자 계정 2명")
            }
        }
    }
}
