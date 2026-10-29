package com.factoryguardian.sound.ui.components

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.factoryguardian.sound.data.BandDiff
import com.factoryguardian.sound.data.InspectionRecord
import com.factoryguardian.sound.ui.theme.FgTheme
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin

/**
 * T² 관리도: 점검마다의 T²를 선으로 잇고, 관리한계(UCL)를 점선으로, UCL을 넘은 점은 이상 색으로 표시한다.
 * 관리한계 위쪽 영역은 옅은 이상 색으로 칠해 한눈에 보이게 한다.
 */
@Composable
fun ControlChart(
    records: List<InspectionRecord>,
    modifier: Modifier = Modifier,
    showLabels: Boolean = true,
    highlightLast: Boolean = true,
) {
    if (records.isEmpty()) return
    val colors = FgTheme.colors
    val line = colors.chartLine
    val grid = colors.chartGrid
    val anomaly = colors.anomaly.fg
    val anomalyBg = colors.anomaly.bg
    val normal = colors.normal.fg
    val labelColor = MaterialTheme.colorScheme.onSurfaceVariant
    val surface = MaterialTheme.colorScheme.surface
    val measurer = rememberTextMeasurer()
    val progress = remember { Animatable(0f) }
    LaunchedEffect(records) { progress.animateTo(1f, tween(900, easing = FastOutSlowInEasing)) }

    Canvas(modifier.fillMaxWidth().height(if (showLabels) 190.dp else 64.dp)) {
        val ucl = records.last().ucl
        val maxV = max(records.maxOf { it.t2 }, ucl) * 1.18f
        val left = if (showLabels) 34.dp.toPx() else 4.dp.toPx()
        val bottom = if (showLabels) 22.dp.toPx() else 4.dp.toPx()
        val top = 8.dp.toPx()
        val w = size.width - left - 8.dp.toPx()
        val h = size.height - bottom - top
        fun x(i: Int) = left + if (records.size == 1) w / 2 else w * i / (records.size - 1)
        fun y(v: Float) = top + h * (1 - v / maxV)

        // 관리한계 위 영역
        drawRect(anomalyBg.copy(alpha = 0.55f), topLeft = Offset(left, top), size = Size(w, y(ucl) - top))
        if (showLabels) {
            for (k in 0..3) {
                val v = maxV * k / 3
                drawLine(grid, Offset(left, y(v)), Offset(left + w, y(v)), strokeWidth = 1.dp.toPx())
                val t = measurer.measure("%.0f".format(v), TextStyle(fontSize = 9.sp, color = labelColor))
                drawText(t, topLeft = Offset(left - t.size.width - 6.dp.toPx(), y(v) - t.size.height / 2))
            }
        }
        drawLine(
            anomaly, Offset(left, y(ucl)), Offset(left + w, y(ucl)), strokeWidth = 1.5.dp.toPx(),
            pathEffect = PathEffect.dashPathEffect(floatArrayOf(10f, 8f)),
        )
        if (showLabels) {
            val t = measurer.measure("UCL %.1f".format(ucl), TextStyle(fontSize = 10.sp, color = anomaly, fontWeight = FontWeight.SemiBold))
            drawText(t, topLeft = Offset(left + 6.dp.toPx(), y(ucl) - t.size.height - 3.dp.toPx()))
        }

        // 선(진행 애니메이션)
        val shown = (records.size * progress.value).coerceAtLeast(1f)
        val path = Path()
        val area = Path()
        records.forEachIndexed { i, r ->
            if (i > shown) return@forEachIndexed
            if (i == 0) { path.moveTo(x(i), y(r.t2)); area.moveTo(x(i), top + h); area.lineTo(x(i), y(r.t2)) }
            else { path.lineTo(x(i), y(r.t2)); area.lineTo(x(i), y(r.t2)) }
        }
        val lastIdx = minOf(records.lastIndex, shown.toInt())
        area.lineTo(x(lastIdx), top + h); area.close()
        drawPath(area, Brush.verticalGradient(listOf(line.copy(alpha = 0.18f), Color.Transparent), startY = top, endY = top + h))
        drawPath(path, line, style = Stroke(width = 2.2.dp.toPx(), cap = StrokeCap.Round))

        records.forEachIndexed { i, r ->
            if (i > shown) return@forEachIndexed
            val c = if (r.isAnomaly) anomaly else if (r.t2 > ucl * 0.85f) Color(0xFFF59E0B) else normal
            val isLast = i == records.lastIndex && highlightLast
            val rad = if (isLast) 6.dp.toPx() else 3.6.dp.toPx()
            if (isLast) drawCircle(c.copy(alpha = 0.22f), radius = rad * 2.2f, center = Offset(x(i), y(r.t2)))
            drawCircle(surface, radius = rad + 1.5.dp.toPx(), center = Offset(x(i), y(r.t2)))
            drawCircle(c, radius = rad, center = Offset(x(i), y(r.t2)))
        }
        if (showLabels) {
            listOf(0, records.lastIndex / 2, records.lastIndex).distinct().forEach { i ->
                val t = measurer.measure(records[i].dateLabel, TextStyle(fontSize = 9.sp, color = labelColor))
                val tx = (x(i) - t.size.width / 2).coerceIn(left - 4f, left + w - t.size.width)
                drawText(t, topLeft = Offset(tx, top + h + 6.dp.toPx()))
            }
        }
    }
}

/**
 * 판정 게이지: 반원 눈금 위에 T²/UCL 비율을 바늘로 표시. 0~1(관리한계 이하)은 정상 색, 1 이상은 이상 색.
 */
@Composable
fun T2Gauge(t2: Float, ucl: Float, modifier: Modifier = Modifier) {
    val colors = FgTheme.colors
    val ratioTarget = (t2 / ucl).coerceIn(0f, 2f)
    val anim = remember { Animatable(0f) }
    LaunchedEffect(t2) { anim.animateTo(ratioTarget, tween(1100, easing = FastOutSlowInEasing)) }
    val track = MaterialTheme.colorScheme.surfaceVariant
    val onSurface = MaterialTheme.colorScheme.onSurface
    val sub = MaterialTheme.colorScheme.onSurfaceVariant
    val isAnomaly = t2 > ucl
    val statusColor = if (isAnomaly) colors.anomaly.fg else colors.normal.fg
    val surface = MaterialTheme.colorScheme.surface
    val measurer = rememberTextMeasurer()
    Column(modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.fillMaxWidth().aspectRatio(1.9f), contentAlignment = Alignment.BottomCenter) {
            Canvas(Modifier.fillMaxSize()) {
                val stroke = 18.dp.toPx()
                val r = size.width / 2 - stroke
                val c = Offset(size.width / 2, size.height - stroke / 2)
                val tl = Offset(c.x - r, c.y - r)
                val sz = Size(r * 2, r * 2)
                // 바탕: 정상 구간(왼쪽 반)과 이상 구간(오른쪽 반)을 옅게
                drawArc(colors.normal.bg, 180f, 90f, false, tl, sz, style = Stroke(stroke, cap = StrokeCap.Round))
                drawArc(colors.anomaly.bg, 270f, 90f, false, tl, sz, style = Stroke(stroke, cap = StrokeCap.Round))
                // 값 호
                val sweep = 180f * (anim.value / 2f)
                drawArc(statusColor, 180f, sweep.coerceAtLeast(0.5f), false, tl, sz, style = Stroke(stroke, cap = StrokeCap.Round))
                // 관리한계 눈금 + 글자
                drawLine(onSurface, Offset(c.x, c.y - r - stroke * 0.75f), Offset(c.x, c.y - r + stroke * 0.75f), strokeWidth = 2.dp.toPx(), cap = StrokeCap.Round)
                val t = measurer.measure("UCL", TextStyle(fontSize = 10.sp, color = sub, fontWeight = FontWeight.SemiBold))
                drawText(t, topLeft = Offset(c.x - t.size.width / 2, c.y - r - stroke * 0.75f - t.size.height - 2.dp.toPx()))
                // 현재 위치 표식
                val ang = PI + PI * (anim.value / 2f)
                val p = Offset(c.x + r * cos(ang).toFloat(), c.y + r * sin(ang).toFloat())
                drawCircle(surface, stroke * 0.62f, p)
                drawCircle(statusColor, stroke * 0.42f, p)
            }
            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.padding(bottom = 4.dp)) {
                Text("%.1f".format(t2), style = MaterialTheme.typography.headlineMedium.copy(fontSize = 34.sp), color = statusColor)
                Text("T² 점수 · 관리한계 %.1f".format(ucl), style = MaterialTheme.typography.labelMedium, color = sub)
            }
        }
        Row(Modifier.fillMaxWidth().padding(top = 6.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("정상", style = MaterialTheme.typography.labelMedium, color = colors.normal.fg)
            Text("관리한계의 %.0f%%".format(t2 / ucl * 100), style = MaterialTheme.typography.labelLarge, color = statusColor)
            Text("이상", style = MaterialTheme.typography.labelMedium, color = colors.anomaly.fg)
        }
    }
}

/**
 * 정상 기준 스펙트럼과 이번 녹음 스펙트럼을 겹쳐 그리고, 차이가 큰 대역을 음영으로 강조한다.
 * spectrum 값은 0~1로 정규화된 로그 파워(가짜 데이터에서는 형태만 의미 있음).
 */
@Composable
fun SpectrumOverlay(baseline: List<Float>, current: List<Float>, flaggedRange: ClosedFloatingPointRange<Float>?, modifier: Modifier = Modifier) {
    val colors = FgTheme.colors
    val measurer = rememberTextMeasurer()
    val label = MaterialTheme.colorScheme.onSurfaceVariant
    val grid = colors.chartGrid
    Canvas(modifier.fillMaxWidth().height(150.dp)) {
        val bottom = 18.dp.toPx()
        val h = size.height - bottom
        if (flaggedRange != null) {
            val x0 = size.width * flaggedRange.start
            val x1 = size.width * flaggedRange.endInclusive
            drawRoundRect(colors.anomaly.bg, Offset(x0, 0f), Size(x1 - x0, h), CornerRadius(8.dp.toPx()))
        }
        for (k in 1..3) drawLine(grid, Offset(0f, h * k / 4), Offset(size.width, h * k / 4), 1.dp.toPx())
        fun pathOf(v: List<Float>): Path = Path().apply {
            v.forEachIndexed { i, y ->
                val px = size.width * i / (v.size - 1)
                val py = h * (1 - y)
                if (i == 0) moveTo(px, py) else lineTo(px, py)
            }
        }
        drawPath(pathOf(baseline), label.copy(alpha = 0.55f), style = Stroke(2.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(8f, 6f))))
        drawPath(pathOf(current), colors.chartLine, style = Stroke(2.4.dp.toPx(), cap = StrokeCap.Round))
        listOf(0f to "0", 0.25f to "2k", 0.5f to "4k", 0.75f to "6k", 1f to "8 kHz").forEach { (f, s) ->
            val t = measurer.measure(s, TextStyle(fontSize = 9.sp, color = label))
            val tx = (size.width * f - t.size.width / 2).coerceIn(0f, size.width - t.size.width)
            drawText(t, topLeft = Offset(tx, h + 4.dp.toPx()))
        }
    }
}

/** 대역별 정상 대비 차이(dB) 막대. 기준을 넘은 대역은 이상 색. */
@Composable
fun BandBars(bands: List<BandDiff>, modifier: Modifier = Modifier) {
    val colors = FgTheme.colors
    val maxAbs = max(bands.maxOf { kotlin.math.abs(it.diffDb) }, 3f)
    Column(modifier) {
        bands.forEach { b ->
            androidx.compose.foundation.layout.Row(
                Modifier.fillMaxWidth().height(30.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(b.band, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.width(76.dp))
                val c = if (b.flagged) colors.anomaly.fg else colors.chartLine.copy(alpha = 0.55f)
                val track = MaterialTheme.colorScheme.surfaceVariant
                Canvas(Modifier.weight(1f).height(10.dp)) {
                    drawRoundRect(track, cornerRadius = CornerRadius(5.dp.toPx()))
                    val frac = (kotlin.math.abs(b.diffDb) / maxAbs).coerceIn(0.03f, 1f)
                    drawRoundRect(c, size = Size(size.width * frac, size.height), cornerRadius = CornerRadius(5.dp.toPx()))
                }
                Text(
                    (if (b.diffDb >= 0) "+" else "") + "%.1f dB".format(b.diffDb),
                    style = MaterialTheme.typography.labelMedium,
                    color = if (b.flagged) colors.anomaly.fg else MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.padding(start = 10.dp).width(70.dp),
                )
            }
        }
    }
}

/** 작은 추세선(카드용). */
@Composable
fun Sparkline(values: List<Float>, ucl: Float, color: Color, modifier: Modifier = Modifier) {
    if (values.size < 2) return
    val danger = FgTheme.colors.anomaly.fg
    Canvas(modifier) {
        val maxV = max(values.max(), ucl) * 1.1f
        fun x(i: Int) = size.width * i / (values.size - 1)
        fun y(v: Float) = size.height * (1 - v / maxV)
        drawLine(danger.copy(alpha = 0.6f), Offset(0f, y(ucl)), Offset(size.width, y(ucl)), 1.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(6f, 5f)))
        val p = Path()
        values.forEachIndexed { i, v -> if (i == 0) p.moveTo(x(i), y(v)) else p.lineTo(x(i), y(v)) }
        drawPath(p, color, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round))
        drawCircle(color, 3.dp.toPx(), Offset(x(values.lastIndex), y(values.last())))
    }
}

/** 스펙트로그램 색 지도: 남색 → 청록 → 노랑. */
fun heatColor(v: Float): Color {
    val t = v.coerceIn(0f, 1f)
    val stops = listOf(Color(0xFF0A1A30), Color(0xFF1D4E89), Color(0xFF14B8A6), Color(0xFFA3E635), Color(0xFFFDE047))
    val pos = t * (stops.size - 1)
    val i = pos.toInt().coerceAtMost(stops.size - 2)
    val f = pos - i
    val a = stops[i]; val b = stops[i + 1]
    return Color(a.red + (b.red - a.red) * f, a.green + (b.green - a.green) * f, a.blue + (b.blue - a.blue) * f)
}

/** 실시간 스펙트로그램: columns[t][f] (0~1). 오른쪽이 최신. */
@Composable
fun Spectrogram(columns: List<FloatArray>, capacity: Int, modifier: Modifier = Modifier) {
    Canvas(modifier) {
        drawRect(Color(0xFF0A1A30))
        if (columns.isEmpty()) return@Canvas
        val bins = columns[0].size
        val cw = size.width / capacity
        val ch = size.height / bins
        val start = capacity - columns.size
        columns.forEachIndexed { ci, col ->
            for (b in 0 until bins) {
                drawRect(heatColor(col[b]), Offset((start + ci) * cw, size.height - (b + 1) * ch), Size(cw + 0.6f, ch + 0.6f))
            }
        }
    }
}

/** 음량계: 막대 여러 칸, 적정 구간 표시. level 0~1. */
@Composable
fun LevelMeter(level: Float, modifier: Modifier = Modifier, bars: Int = 28) {
    val colors = FgTheme.colors
    val off = MaterialTheme.colorScheme.surfaceVariant
    Canvas(modifier.fillMaxWidth().height(28.dp)) {
        val gap = 3.dp.toPx()
        val bw = (size.width - gap * (bars - 1)) / bars
        for (i in 0 until bars) {
            val f = (i + 1f) / bars
            val on = f <= level
            val c = when {
                f > 0.88f -> colors.anomaly.fg
                f > 0.72f -> Color(0xFFF59E0B)
                f < 0.25f -> colors.chartLine.copy(alpha = 0.6f)
                else -> colors.normal.fg
            }
            val h = size.height * (0.45f + 0.55f * f)
            drawRoundRect(if (on) c else off, Offset(i * (bw + gap), size.height - h), Size(bw, h), CornerRadius(2.dp.toPx()))
        }
    }
}

/** 원형 카운트다운: 남은 비율 progress(0~1). */
fun DrawScope.drawCountdownRing(progress: Float, track: Color, active: Color, strokeDp: Float = 10f) {
    val stroke = strokeDp * density
    val d = size.minDimension - stroke
    val tl = Offset((size.width - d) / 2, (size.height - d) / 2)
    drawArc(track, -90f, 360f, false, tl, Size(d, d), style = Stroke(stroke))
    drawArc(active, -90f, 360f * progress, false, tl, Size(d, d), style = Stroke(stroke, cap = StrokeCap.Round))
}
