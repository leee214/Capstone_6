package com.factoryguardian.sound.ui.screens

import android.app.Activity
import android.content.Intent
import androidx.annotation.DrawableRes
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded._3dRotation
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.R
import com.factoryguardian.sound.data.BandDiff
import com.factoryguardian.sound.data.InspectionRecord
import com.factoryguardian.sound.data.InspectionResult
import com.factoryguardian.sound.data.ServiceStage
import com.factoryguardian.sound.ui.components.Machine3D
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Locale
import kotlin.math.abs
import kotlin.math.log10

// ───────────────────────── 결과 화면(점검 리포트) ─────────────────────────
// 밝은 회색 바탕 + 흰 카드. 색은 상태색(빨강·주황·초록)과 버튼 파랑만 쓴다.
// 맨 위 한 문장으로 무엇을 해야 하는지 말하고, 아래로 근거·비교·원인·점검 항목을 둔다. 수치는 모두 판정 결과에서 읽는다.

private object Rp {
    val page = Color(0xFFF2F4F6)
    val card = Color.White
    val stage = Color(0xFFF6F7F9)
    val ink = Color(0xFF191F28)
    val body = Color(0xFF4E5968)
    val sub = Color(0xFF8B95A1)
    val line = Color(0xFFE5E8EB)
    val track = Color(0xFFEEF0F3)
    val muted = Color(0xFFC4CAD1)
    val blue = Color(0xFF3182F6)
    val red = Color(0xFFF04452)
    val redBg = Color(0xFFFDEDEF)
    val amber = Color(0xFFFF9500)
    val amberBg = Color(0xFFFFF4E5)
    val green = Color(0xFF00A86B)
    val greenBg = Color(0xFFE6F7F0)
}

private const val CAUSE_CONFIDENT = 0.5f

private enum class Level(val chip: String, val color: Color, val bg: Color) {
    NORMAL("정상", Rp.green, Rp.greenBg),
    CAUTION("주의", Rp.amber, Rp.amberBg),
    ANOMALY("이상", Rp.red, Rp.redBg),
}

private fun levelOf(t2: Float, ucl: Float) = when {
    t2 > ucl -> Level.ANOMALY
    t2 > ucl * 0.85f -> Level.CAUTION
    else -> Level.NORMAL
}

/** 원인 분류 클래스 → 장비 부위. */
private data class Part(val id: String, val name: String, val fault: String, @DrawableRes val mask: Int, @DrawableRes val thumb: Int, val plain: String)

private fun partOf(classId: String): Part? = when (classId) {
    "LIV" -> Part("LIV", "흡입 밸브", "누설 의심", R.drawable.hero_mask_liv, R.drawable.part_liv, "흡입 밸브가 덜 닫혀 공기가 새는 상태")
    "LOV" -> Part("LOV", "토출 밸브", "누설 의심", R.drawable.hero_mask_lov, R.drawable.part_lov, "토출 밸브가 새는 상태")
    "NRV" -> Part("NRV", "역지 밸브", "작동 이상", R.drawable.hero_mask_nrv, R.drawable.part_nrv, "탱크 쪽 역지 밸브가 제대로 닫히지 않는 상태")
    "Piston" -> Part("Piston", "피스톤 링", "마모 의심", R.drawable.hero_mask_piston, R.drawable.part_piston, "피스톤 링이 닳아 압축이 새는 상태")
    "Flywheel" -> Part("Flywheel", "플라이휠", "체결·균열 의심", R.drawable.hero_mask_flywheel, R.drawable.part_flywheel, "플라이휠 체결이 풀리거나 손상된 상태")
    "Riderbelt" -> Part("Riderbelt", "벨트", "장력·마모 이상", R.drawable.hero_mask_riderbelt, R.drawable.part_riderbelt, "벨트가 느슨하거나 닳은 상태")
    "Bearing" -> Part("Bearing", "베어링", "손상 의심", R.drawable.hero_mask_bearing, R.drawable.part_bearing, "크랭크축 베어링이 손상된 상태")
    else -> null
}

private data class HeroPins(val aspect: Float, val pins: Map<String, Offset>)

@Composable
private fun rememberHeroPins(): HeroPins? {
    val context = LocalContext.current
    return remember {
        runCatching {
            val o = JSONObject(context.assets.open("hero/compressor.json").bufferedReader().readText())
            val p = o.getJSONObject("pins")
            HeroPins(o.getInt("width").toFloat() / o.getInt("height"),
                p.keys().asSequence().associateWith { k -> p.getJSONObject(k).let { Offset(it.getDouble("x").toFloat(), it.getDouble("y").toFloat()) } })
        }.getOrNull()
    }
}

@Composable
fun ResultScreen(onClose: () -> Unit, onTrend: () -> Unit, onRepair: () -> Unit, onRetry: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val r = vm.result.collectAsStateWithLifecycle().value
    DarkStatusIcons()
    if (r == null) {
        Column(Modifier.fillMaxSize().background(Rp.page).statusBarsPadding().padding(24.dp)) {
            Text("판정 기록이 없습니다", color = Rp.ink, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(6.dp))
            Text("이 설비는 아직 점검하지 않았습니다.", color = Rp.body, fontSize = 15.sp)
        }
        return
    }
    val m = r.machine
    val level = levelOf(r.t2, r.ucl)
    val top = r.causes.firstOrNull()
    val causeReady = m.stage == ServiceStage.CAUSE_MODEL && top != null
    val uncertain = top == null || top.probability < CAUSE_CONFIDENT || (r.normalProbability ?: 0f) > top.probability
    val part = if (r.isAnomaly && causeReady && !uncertain) partOf(top!!.classId) else null
    val history = m.history.filter { it.conditionId == r.condition.id && it.createdAt <= r.createdAt }.sortedBy { it.createdAt }
    val prev = history.lastOrNull { it.id != r.id }
    val context = LocalContext.current
    val share = {
        val text = "[${m.name}] ${r.createdLabel} 점검: ${level.chip}\nT² %.1f / 관리한계 %.1f".format(r.t2, r.ucl) +
            (part?.let { "\n원인 후보: ${it.name} ${it.fault} %.0f%%".format(top!!.probability * 100) } ?: "")
        context.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), "판정 결과 공유"))
    }
    Column(Modifier.fillMaxSize().background(Rp.page)) {
        var lock by remember { mutableStateOf(false) }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState(), enabled = !lock)) {
            Header(r, level, part, onClose, share)
            Column(Modifier.padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (r.comparisonTop != null && r.comparisonGated != null) {
                    Column(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
                        Text(androidx.compose.ui.res.stringResource(com.factoryguardian.sound.R.string.comparison_name),
                            color = Rp.ink, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                        Text("8종 분류 1순위   ${r.comparisonTop}" + "  · 표 기준", color = Rp.body)
                        Text("기본 T² 결합 판정   ${r.comparisonGated}", color = Rp.body)
                    }
                }
                ModelCard(r, part, top?.probability) { lock = it }
                SummaryCard(r, level, part, top?.probability, prev)
                if (r.bands.isNotEmpty()) EvidenceCard(r, level, part)
                TrendCard(r, prev, history)
                if (r.isAnomaly) { if (causeReady) CauseCard(r, uncertain) else PendingCard(r) }
                ChecklistCard(r, part)
                Footer(r)
            }
        }
        BottomBar(r.isAnomaly, onRetry, onRepair, onTrend, onClose)
    }
}

/** 밝은 화면이므로 상태 표시줄 아이콘을 어둡게. */
@Composable
private fun DarkStatusIcons() {
    val view = LocalView.current
    DisposableEffect(Unit) {
        val window = (view.context as? Activity)?.window
        val ctl = window?.let { WindowCompat.getInsetsController(it, view) }
        val before = ctl?.isAppearanceLightStatusBars
        ctl?.isAppearanceLightStatusBars = true
        onDispose { if (before != null) ctl.isAppearanceLightStatusBars = before }
    }
}

// ───────────────────────── 머리말 ─────────────────────────

@Composable
private fun Header(r: InspectionResult, level: Level, part: Part?, onClose: () -> Unit, onShare: () -> Unit) {
    val headline = when {
        part != null -> "${part.name} 점검이\n필요합니다"
        level == Level.ANOMALY -> "평소와 다른 소리입니다\n점검이 필요합니다"
        level == Level.CAUTION -> "관리한계에 가까워졌습니다\n점검 일정을 앞당기세요"
        else -> "평소와 같은\n정상 소리입니다"
    }
    Column(Modifier.fillMaxWidth().background(Rp.page).statusBarsPadding()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            IconBtn(Icons.AutoMirrored.Rounded.ArrowBack, "닫기", onClose)
            Text("점검 결과", color = Rp.ink, fontSize = 17.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f), textAlign = TextAlign.Center)
            IconBtn(Icons.Rounded.Share, "공유", onShare)
        }
        Column(Modifier.padding(start = 24.dp, end = 24.dp, top = 12.dp, bottom = 20.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                StatusChip(level)
                Spacer(Modifier.width(8.dp))
                Text("${r.machine.name} · ${if (r.demo) "예시 기록" else r.createdLabel}", color = Rp.sub, fontSize = 14.sp)
            }
            Spacer(Modifier.height(12.dp))
            Text(headline, color = Rp.ink, fontSize = 26.sp, lineHeight = 35.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun IconBtn(icon: ImageVector, desc: String, onClick: () -> Unit) {
    Box(Modifier.size(44.dp).clip(CircleShape).clickable(onClick = onClick), contentAlignment = Alignment.Center) {
        Icon(icon, desc, tint = Rp.ink, modifier = Modifier.size(24.dp))
    }
}

@Composable
private fun StatusChip(level: Level) {
    Row(Modifier.clip(RoundedCornerShape(8.dp)).background(level.bg).padding(horizontal = 8.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(6.dp).clip(CircleShape).background(level.color))
        Spacer(Modifier.width(5.dp))
        Text(level.chip, color = level.color, fontSize = 13.sp, fontWeight = FontWeight.Bold)
    }
}

// ───────────────────────── 3D 모델 ─────────────────────────

@Composable
private fun ModelCard(r: InspectionResult, part: Part?, prob: Float?, onTouch: (Boolean) -> Unit) {
    Card(pad = 0.dp) {
        Box(
            Modifier.fillMaxWidth().height(320.dp).clip(RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp))
                .background(Brush.verticalGradient(listOf(Color(0xFFF1F3F6), Color.White))),
        ) {
            // 손가락으로 돌리고 확대할 수 있는 3D 모델. 원인 1순위 부위를 빨갛게 칠하고 표식을 띄운다
            Machine3D(r.machine, Modifier.fillMaxSize(), highlight = part?.id, showRecPin = part == null, pinColor = Rp.blue, highlightColor = Rp.red, zoom = 1.6f, onTouch = onTouch)
            Column(
                Modifier.padding(14.dp).shadow(6.dp, RoundedCornerShape(12.dp), ambientColor = Color(0x22000000), spotColor = Color(0x22000000))
                    .clip(RoundedCornerShape(12.dp)).background(Color.White).padding(horizontal = 12.dp, vertical = 8.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(8.dp).clip(CircleShape).background(if (part != null) Rp.red else Rp.blue))
                    Spacer(Modifier.width(6.dp))
                    Text(if (part != null) part.name else "녹음 위치", color = Rp.ink, fontSize = 14.sp, fontWeight = FontWeight.Bold)
                    if (part != null && prob != null) {
                        Spacer(Modifier.width(8.dp))
                        Text("%.0f%%".format(prob * 100), color = Rp.red, fontSize = 14.sp, fontWeight = FontWeight.Bold)
                    }
                }
                Text(part?.fault ?: if (r.isAnomaly) "원인은 아래에서 확인" else "모든 부위 정상", color = Rp.sub, fontSize = 12.sp)
            }
            Row(
                Modifier.align(Alignment.BottomEnd).padding(12.dp).clip(RoundedCornerShape(50)).background(Color(0x99191F28)).padding(horizontal = 10.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded._3dRotation, null, tint = Color.White, modifier = Modifier.size(14.dp))
                Spacer(Modifier.width(4.dp))
                Text("돌리고 확대", color = Color.White, fontSize = 11.sp, fontWeight = FontWeight.Medium)
            }
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            if (part != null) {
                Box(Modifier.size(8.dp).clip(CircleShape).background(Rp.red))
                Spacer(Modifier.width(6.dp))
                Text("의심 부위", color = Rp.body, fontSize = 13.sp)
                Spacer(Modifier.width(14.dp))
            }
            Text("녹음 위치  ${r.machine.recordingPoint}", color = Rp.sub, fontSize = 13.sp, maxLines = 1)
        }
    }
}

// ───────────────────────── 요약 ─────────────────────────

@Composable
private fun SummaryCard(r: InspectionResult, level: Level, part: Part?, prob: Float?, prev: InspectionRecord?) {
    val ratio = r.t2 / r.ucl
    val pLevel = prev?.let { levelOf(it.t2, it.ucl) }
    Card {
        Row(Modifier.fillMaxWidth()) {
            Metric("이상 정도", when { ratio >= 100 -> "%.0f배".format(ratio); ratio < 2 -> "%.2f배".format(ratio); else -> "%.1f배".format(ratio) }, "관리한계 대비", level.color, Modifier.weight(1f))
            VLine()
            Metric("원인 후보", part?.name ?: if (r.isAnomaly) "확인 중" else "없음",
                prob?.takeIf { part != null }?.let { "확률 %.0f%%".format(it * 100) } ?: if (r.isAnomaly) "점검 항목 참고" else "-",
                Rp.ink, Modifier.weight(1.1f))
            VLine()
            Metric("지난 점검", pLevel?.chip ?: "-", prev?.let { "${shortDate(it.createdAt)} · T² %,.0f".format(it.t2) } ?: "첫 점검", pLevel?.color ?: Rp.sub, Modifier.weight(1f))
        }
        Spacer(Modifier.height(20.dp))
        LevelBar(ratio, prev?.let { it.t2 / it.ucl }, level)
    }
}

@Composable
private fun Metric(label: String, value: String, caption: String, color: Color, modifier: Modifier) {
    Column(modifier.padding(horizontal = 6.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(label, color = Rp.sub, fontSize = 13.sp)
        Spacer(Modifier.height(6.dp))
        Text(value, color = color, fontSize = 20.sp, fontWeight = FontWeight.Bold, maxLines = 1)
        Spacer(Modifier.height(2.dp))
        Text(caption, color = Rp.sub, fontSize = 12.sp, maxLines = 1)
    }
}

@Composable
private fun VLine() = Box(Modifier.padding(vertical = 6.dp).width(1.dp).height(56.dp).background(Rp.line))

/** 관리한계 대비 비율(로그 눈금 0.1~20배). 지난 점검은 빈 원, 이번은 채운 원. */
@Composable
private fun LevelBar(ratio: Float, prevRatio: Float?, level: Level) {
    val measurer = rememberTextMeasurer()
    fun pos(x: Float) = (log10(x.coerceIn(0.1f, 20f)) + 1f) / (log10(20f) + 1f)
    var started by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { started = true }
    val anim by animateFloatAsState(if (started) 1f else 0f, tween(900, easing = FastOutSlowInEasing), label = "bar")
    Canvas(Modifier.fillMaxWidth().height(54.dp)) {
        val w = size.width
        val y = 20.dp.toPx()
        val h = 8.dp.toPx()
        val g1 = pos(0.85f) * w
        val g2 = pos(1f) * w
        val gap = 3.dp.toPx()
        drawRoundRect(Rp.green.copy(alpha = 0.22f), Offset(0f, y), Size(g1 - gap / 2, h), CornerRadius(h / 2))
        drawRoundRect(Rp.amber.copy(alpha = 0.25f), Offset(g1 + gap / 2, y), Size(g2 - g1 - gap, h), CornerRadius(h / 2))
        drawRoundRect(Rp.red.copy(alpha = 0.18f), Offset(g2 + gap / 2, y), Size(w - g2 - gap / 2, h), CornerRadius(h / 2))
        val style = TextStyle(color = Rp.sub, fontSize = 11.sp)
        listOf("정상" to g1 / 2, "주의" to (g1 + g2) / 2, "이상" to (g2 + w) / 2).forEach { (t, x) ->
            val l = measurer.measure(t, style)
            drawText(l, topLeft = Offset(x - l.size.width / 2, y + h + 8.dp.toPx()))
        }
        if (prevRatio != null) {
            val px = pos(prevRatio) * w
            drawCircle(Color.White, 7.dp.toPx(), Offset(px, y + h / 2))
            drawCircle(Rp.sub, 7.dp.toPx(), Offset(px, y + h / 2), style = Stroke(2.dp.toPx()))
            val l = measurer.measure("지난", TextStyle(color = Rp.sub, fontSize = 11.sp))
            val cxFinal = pos(ratio) * w
            val near = abs(px - cxFinal) < 34.dp.toPx()
            // 이번 표식과 가까우면 '지난' 글자를 반대쪽으로 비켜 쓴다
            val lx = if (!near) px - l.size.width / 2 else if (px <= cxFinal) px - l.size.width - 6.dp.toPx() else px + 6.dp.toPx()
            drawText(l, topLeft = Offset(lx.coerceIn(0f, w - l.size.width), 0f))
        }
        val cx = pos(ratio) * w * anim
        drawCircle(Color.White, 9.dp.toPx(), Offset(cx, y + h / 2))
        drawCircle(level.color, 7.dp.toPx(), Offset(cx, y + h / 2))
        val l = measurer.measure("이번", TextStyle(color = level.color, fontSize = 11.sp, fontWeight = FontWeight.Bold))
        val pxPrev = prevRatio?.let { pos(it) * w }
        val nearPrev = pxPrev != null && abs(pxPrev - pos(ratio) * w) < 34.dp.toPx()
        val tx = if (!nearPrev) cx - l.size.width / 2 else if (pxPrev!! <= pos(ratio) * w) cx + 6.dp.toPx() else cx - l.size.width - 6.dp.toPx()
        drawText(l, topLeft = Offset(tx.coerceIn(0f, w - l.size.width), 0f))
    }
}

// ───────────────────────── 판정 근거 ─────────────────────────

@Composable
private fun EvidenceCard(r: InspectionResult, level: Level, part: Part?) {
    val flagged = r.bands.filter { it.flagged }.maxByOrNull { abs(it.diffDb) }
    val color = if (r.isAnomaly) level.color else Rp.green
    Card {
        Title("왜 이렇게 판정했나요")
        Spacer(Modifier.height(8.dp))
        val text = buildString {
            if (flagged != null) append("평소(정상 기준)보다 ${flagged.band} 소리가 %.1f dB ${if (flagged.diffDb > 0) "커졌습니다" else "작아졌습니다"}. ".format(abs(flagged.diffDb)))
            else append("평소(정상 기준)와 비교해 크게 달라진 소리 대역이 없습니다. ")
            if (part != null) append("${part.plain}에서 나는 소리와 가장 비슷합니다.")
        }
        Text(text, color = Rp.body, fontSize = 15.sp, lineHeight = 23.sp)
        Spacer(Modifier.height(16.dp))
        Spectrum(r.baselineSpectrum, r.currentSpectrum, r.flaggedRange, color)
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Legend(Color(0xFFB0B8C1), true, "정상 기준")
            Spacer(Modifier.width(16.dp))
            Legend(color, false, "이번 녹음")
        }
        Spacer(Modifier.height(18.dp))
        Box(Modifier.fillMaxWidth().height(1.dp).background(Rp.line))
        Spacer(Modifier.height(14.dp))
        Text("소리 대역별 변화", color = Rp.ink, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.height(6.dp))
        r.bands.forEach { BandRow(it, color) }
    }
}

@Composable
private fun Spectrum(base: List<Float>, cur: List<Float>, range: ClosedFloatingPointRange<Float>?, color: Color) {
    val measurer = rememberTextMeasurer()
    var started by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { started = true }
    val reveal by animateFloatAsState(if (started) 1f else 0f, tween(1000, easing = FastOutSlowInEasing), label = "reveal")
    Canvas(Modifier.fillMaxWidth().height(160.dp)) {
        val bottom = size.height - 20.dp.toPx()
        val top = 6.dp.toPx()
        val w = size.width
        val h = bottom - top
        if (range != null) {
            val x0 = w * range.start
            val x1 = w * range.endInclusive
            drawRoundRect(color.copy(alpha = 0.08f), Offset(x0, top), Size(x1 - x0, h), CornerRadius(8.dp.toPx()))
        }
        drawLine(Rp.line, Offset(0f, bottom), Offset(w, bottom), 1.dp.toPx())
        fun path(v: List<Float>, n: Int = v.size) = Path().apply {
            for (i in 0 until n) { val x = w * i / (v.size - 1); val y = bottom - h * v[i]; if (i == 0) moveTo(x, y) else lineTo(x, y) }
        }
        val n = (cur.size * reveal).toInt().coerceIn(2, cur.size)
        drawPath(path(cur, n).apply { lineTo(w * (n - 1) / (cur.size - 1), bottom); lineTo(0f, bottom); close() }, color.copy(alpha = 0.07f))
        drawPath(path(base), Color(0xFFB0B8C1), style = Stroke(1.5.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(8f, 6f))))
        drawPath(path(cur, n), color, style = Stroke(2.2.dp.toPx(), cap = StrokeCap.Round))
        listOf("0", "2", "4", "6", "8 kHz").forEachIndexed { i, s ->
            val l = measurer.measure(s, TextStyle(color = Rp.sub, fontSize = 11.sp))
            drawText(l, topLeft = Offset((w * i / 4 - l.size.width / 2).coerceIn(0f, w - l.size.width), bottom + 5.dp.toPx()))
        }
    }
}

@Composable
private fun BandRow(b: BandDiff, color: Color) {
    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(b.band, color = Rp.body, fontSize = 14.sp, modifier = Modifier.width(84.dp))
        Canvas(Modifier.weight(1f).height(6.dp)) {
            drawRoundRect(Rp.track, cornerRadius = CornerRadius(size.height / 2))
            val f = (abs(b.diffDb) / 12f).coerceIn(0.02f, 1f)
            drawRoundRect(if (b.flagged) color else Rp.muted, size = Size(size.width * f, size.height), cornerRadius = CornerRadius(size.height / 2))
        }
        Text("%+.1f dB".format(b.diffDb), color = if (b.flagged) Rp.ink else Rp.sub, fontSize = 14.sp, fontWeight = if (b.flagged) FontWeight.SemiBold else FontWeight.Normal,
            modifier = Modifier.width(72.dp), textAlign = TextAlign.End)
    }
}

// ───────────────────────── 추세 ─────────────────────────

@Composable
private fun TrendCard(r: InspectionResult, prev: InspectionRecord?, history: List<InspectionRecord>) {
    Card {
        Title("지난 점검과 비교")
        Spacer(Modifier.height(14.dp))
        Row(Modifier.fillMaxWidth()) {
            Compare("지난 점검", prev?.let { shortDateTime(it.createdAt) } ?: "기록 없음", prev?.let { levelOf(it.t2, it.ucl) }, prev?.t2, Modifier.weight(1f))
            Spacer(Modifier.width(10.dp))
            Compare("이번 점검", shortDateTime(r.createdAt), levelOf(r.t2, r.ucl), r.t2, Modifier.weight(1f))
        }
        if (history.size >= 2) {
            Spacer(Modifier.height(18.dp))
            Text("최근 ${history.takeLast(8).size}회 이상 점수(T²)", color = Rp.sub, fontSize = 13.sp)
            Spacer(Modifier.height(8.dp))
            Trend(history.takeLast(8), r)
        }
    }
}

@Composable
private fun Compare(label: String, date: String, level: Level?, t2: Float?, modifier: Modifier) {
    Column(modifier.clip(RoundedCornerShape(16.dp)).background(Rp.stage).padding(14.dp)) {
        Text(label, color = Rp.sub, fontSize = 13.sp)
        Spacer(Modifier.height(2.dp))
        Text(date, color = Rp.body, fontSize = 13.sp)
        Spacer(Modifier.height(10.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (level != null) StatusChip(level)
            Spacer(Modifier.weight(1f))
            Text(t2?.let { "%,.0f".format(it) } ?: "-", color = Rp.ink, fontSize = 20.sp, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
private fun Trend(records: List<InspectionRecord>, r: InspectionResult) {
    val measurer = rememberTextMeasurer()
    val ucl = r.ucl
    val maxV = maxOf(records.maxOf { it.t2 }, ucl) * 1.5f
    val minV = minOf(records.minOf { it.t2 }, ucl) * 0.5f
    Canvas(Modifier.fillMaxWidth().height(170.dp)) {
        val left = 34.dp.toPx()
        val right = size.width - 8.dp.toPx()
        val top = 14.dp.toPx()
        val bottom = size.height - 22.dp.toPx()
        fun y(v: Float) = bottom - (log10(v) - log10(minV)) / (log10(maxV) - log10(minV)) * (bottom - top)
        fun x(i: Int) = left + (right - left) * i / (records.size - 1).coerceAtLeast(1)
        listOf(100f, 1000f).filter { it in minV..maxV }.forEach { v ->
            drawLine(Rp.line, Offset(left, y(v)), Offset(right, y(v)), 1f)
            val l = measurer.measure(if (v >= 1000) "1천" else "100", TextStyle(color = Rp.sub, fontSize = 10.sp))
            drawText(l, topLeft = Offset(left - l.size.width - 6.dp.toPx(), y(v) - l.size.height / 2))
        }
        drawLine(Rp.red.copy(alpha = 0.7f), Offset(left, y(ucl)), Offset(right, y(ucl)), 1.2.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(8f, 6f)))
        val ul = measurer.measure("관리한계", TextStyle(color = Rp.red, fontSize = 10.sp))
        drawText(ul, topLeft = Offset(left + 4.dp.toPx(), y(ucl) - ul.size.height - 2.dp.toPx()))
        val pts = records.mapIndexed { i, rec -> Offset(x(i), y(rec.t2)) }
        drawPath(Path().apply { pts.forEachIndexed { i, p -> if (i == 0) moveTo(p.x, p.y) else lineTo(p.x, p.y) } }, Rp.muted, style = Stroke(1.5.dp.toPx()))
        records.forEachIndexed { i, rec ->
            val lv = levelOf(rec.t2, rec.ucl)
            val last = rec.id == r.id
            drawCircle(Color.White, (if (last) 7 else 5).dp.toPx(), pts[i])
            drawCircle(lv.color, (if (last) 5.5f else 3.5f).dp.toPx(), pts[i])
            if (last) {
                val l = measurer.measure("%,.0f".format(rec.t2), TextStyle(color = lv.color, fontSize = 12.sp, fontWeight = FontWeight.Bold))
                drawText(l, topLeft = Offset((pts[i].x - l.size.width / 2).coerceAtMost(right - l.size.width), (pts[i].y - l.size.height - 8.dp.toPx()).coerceAtLeast(0f)))
            }
            val d = measurer.measure(shortDate(rec.createdAt), TextStyle(color = if (last) Rp.ink else Rp.sub, fontSize = 10.sp, fontWeight = if (last) FontWeight.SemiBold else FontWeight.Normal))
            drawText(d, topLeft = Offset((pts[i].x - d.size.width / 2).coerceIn(0f, size.width - d.size.width), bottom + 6.dp.toPx()))
        }
    }
}

// ───────────────────────── 원인 ─────────────────────────

@Composable
private fun CauseCard(r: InspectionResult, uncertain: Boolean) {
    Card {
        Title("원인 후보")
        Spacer(Modifier.height(4.dp))
        Text("학습한 고장 7종의 소리와 비교한 결과입니다", color = Rp.sub, fontSize = 13.sp)
        if (uncertain) {
            Spacer(Modifier.height(8.dp))
            Text("가장 높은 확률이 낮거나 정상과 더 비슷해 원인을 단정하지 않습니다.", color = Rp.amber, fontSize = 13.sp)
        }
        Spacer(Modifier.height(8.dp))
        r.causes.forEachIndexed { i, c ->
            val p = partOf(c.classId)
            val first = i == 0 && !uncertain
            Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                if (p != null) {
                    Image(painterResource(p.thumb), null, Modifier.size(52.dp).clip(RoundedCornerShape(14.dp)), contentScale = ContentScale.Crop)
                    Spacer(Modifier.width(14.dp))
                }
                Column(Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(p?.name ?: c.name, color = Rp.ink, fontSize = 16.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                        Text("%.0f%%".format(c.probability * 100), color = if (first) Rp.red else Rp.body, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                    }
                    Text(p?.fault ?: "", color = Rp.sub, fontSize = 13.sp)
                    Spacer(Modifier.height(8.dp))
                    Progress(c.probability, if (first) Rp.red else Rp.muted)
                }
            }
        }
    }
}

@Composable
private fun PendingCard(r: InspectionResult) {
    val m = r.machine
    Card {
        Title("원인 분석 준비 중")
        Spacer(Modifier.height(8.dp))
        Text("원인별 수리 기록이 쌓이면 원인 후보를 알려 드립니다. 그 전에는 달라진 소리 대역과 기본 점검 항목을 확인하세요.", color = Rp.body, fontSize = 14.sp, lineHeight = 21.sp)
        Spacer(Modifier.height(12.dp))
        Progress(m.causeTypesCollected.toFloat() / m.causeTypesRequired.coerceAtLeast(1), Rp.blue)
        Spacer(Modifier.height(6.dp))
        Text("원인 유형 ${m.causeTypesCollected} / ${m.causeTypesRequired} 확보", color = Rp.sub, fontSize = 13.sp)
    }
}

// ───────────────────────── 점검 항목 ─────────────────────────

@Composable
private fun ChecklistCard(r: InspectionResult, part: Part?) {
    val checks = r.causes.firstOrNull()?.checkItems.orEmpty().takeIf { part != null }.orEmpty()
    val items = if (r.isAnomaly) {
        listOf("설비를 멈추고 탱크 압력 빼기") + checks + (if (part == null) r.baseChecklist else emptyList()) + "수리 후 같은 위치에서 다시 녹음"
    } else r.baseChecklist
    val done = remember(r.id) { mutableStateListOf<Int>() }
    Card {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Title(if (r.isAnomaly) "점검 항목" else "다음 점검", Modifier.weight(1f))
            Text("${done.size}/${items.size}", color = Rp.sub, fontSize = 14.sp)
        }
        Spacer(Modifier.height(6.dp))
        items.forEachIndexed { i, s ->
            val on = i in done
            Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { if (on) done.remove(i) else done.add(i) }.padding(vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Box(
                    Modifier.size(24.dp).clip(CircleShape).background(if (on) Rp.blue else Color.White).border(1.5.dp, if (on) Rp.blue else Color(0xFFD1D6DB), CircleShape),
                    contentAlignment = Alignment.Center,
                ) { if (on) Icon(Icons.Rounded.Check, null, tint = Color.White, modifier = Modifier.size(16.dp)) }
                Spacer(Modifier.width(12.dp))
                Text(s, color = if (on) Rp.sub else Rp.ink, fontSize = 15.sp, modifier = Modifier.weight(1f))
                if (i == 0 && r.isAnomaly) {
                    Text("안전", color = Rp.amber, fontSize = 12.sp, fontWeight = FontWeight.Bold,
                        modifier = Modifier.clip(RoundedCornerShape(6.dp)).background(Rp.amberBg).padding(horizontal = 6.dp, vertical = 2.dp))
                }
            }
        }
    }
}

@Composable
private fun Footer(r: InspectionResult) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp)) {
        Text("녹음 ${r.sourceLabel} · 품질 ${r.qualityScore}점 · 휴대폰 분석 ${r.analyzedOnDeviceMs} ms", color = Rp.sub, fontSize = 12.sp, lineHeight = 18.sp)
        Text("적용 기준 ${r.condition.name} · T² %.1f / 관리한계 %.1f".format(r.t2, r.ucl), color = Rp.sub, fontSize = 12.sp, lineHeight = 18.sp)
        r.normalProbability?.let { score ->
            Text("원인 분류기의 정상 점수 %.1f%%".format(score * 100), color = Rp.body, fontSize = 14.sp)
        }
        Spacer(Modifier.height(16.dp))
    }
}

@Composable
private fun BottomBar(anomaly: Boolean, onRetry: () -> Unit, onRepair: () -> Unit, onTrend: () -> Unit, onClose: () -> Unit) {
    Column(Modifier.fillMaxWidth().background(Color.White).navigationBarsPadding()) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(Rp.line))
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Btn(if (anomaly) "다시 녹음" else "추세 보기", if (anomaly) onRetry else onTrend, Modifier.weight(1f), Rp.page, Rp.body)
            Btn(if (anomaly) "수리 결과 입력" else "확인", if (anomaly) onRepair else onClose, Modifier.weight(1.6f), Rp.blue, Color.White)
        }
    }
}

@Composable
private fun Btn(text: String, onClick: () -> Unit, modifier: Modifier, bg: Color, fg: Color) {
    Box(modifier.height(56.dp).clip(RoundedCornerShape(16.dp)).background(bg).clickable(onClick = onClick), contentAlignment = Alignment.Center) {
        Text(text, color = fg, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
    }
}

// ───────────────────────── 공통 ─────────────────────────

@Composable
private fun Card(pad: Dp = 20.dp, content: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(Rp.card).padding(pad)) { content() }
}

@Composable
private fun Title(text: String, modifier: Modifier = Modifier) {
    Text(text, color = Rp.ink, fontSize = 18.sp, fontWeight = FontWeight.Bold, modifier = modifier)
}

@Composable
private fun Legend(color: Color, dashed: Boolean, label: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Canvas(Modifier.width(16.dp).height(8.dp)) {
            drawLine(color, Offset(0f, size.height / 2), Offset(size.width, size.height / 2), 2.dp.toPx(),
                pathEffect = if (dashed) PathEffect.dashPathEffect(floatArrayOf(5f, 4f)) else null, cap = StrokeCap.Round)
        }
        Spacer(Modifier.width(6.dp))
        Text(label, color = Rp.body, fontSize = 13.sp)
    }
}

@Composable
private fun Progress(value: Float, color: Color) {
    var started by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { started = true }
    val v by animateFloatAsState(if (started) value.coerceIn(0f, 1f) else 0f, tween(900, easing = FastOutSlowInEasing), label = "p")
    Canvas(Modifier.fillMaxWidth().height(6.dp)) {
        drawRoundRect(Rp.track, cornerRadius = CornerRadius(size.height / 2))
        drawRoundRect(color, size = Size(size.width * v, size.height), cornerRadius = CornerRadius(size.height / 2))
    }
}

private val dateFmt = SimpleDateFormat("M/d", Locale.KOREA)
private val dateTimeFmt = SimpleDateFormat("M월 d일 HH:mm", Locale.KOREA)
private fun shortDate(t: Long) = dateFmt.format(t)
private fun shortDateTime(t: Long) = dateTimeFmt.format(t)
