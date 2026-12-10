package com.factoryguardian.sound.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.RoundedCornerShape
import com.factoryguardian.sound.data.MachineStatus

// 기본 색: 산업 현장용 남색 + 청록 포인트. 상태 색은 녹·황·적 신호 체계를 따른다.
val Navy950 = Color(0xFF191F28)   // 어두운 바탕(녹음 화면 등) — 남색 대신 짙은 회색
val Navy900 = Color(0xFF1B64DA)
val Navy700 = Color(0xFF3182F6)   // 주 버튼 파랑(결과 화면과 같음)
val Navy100 = Color(0xFFE8F3FF)
val Teal500 = Color(0xFF3182F6)   // 강조색도 파랑으로 통일(청록 형광 제거)
val Teal100 = Color(0xFFE8F3FF)
val Teal900 = Color(0xFF1B64DA)
val Gray50 = Color(0xFFF2F4F6)
val Gray100 = Color(0xFFF2F4F6)
val Gray200 = Color(0xFFE5E8EB)
val Gray300 = Color(0xFFD1D6DB)
val Gray500 = Color(0xFF8B95A1)
val Gray700 = Color(0xFF4E5968)
val Gray900 = Color(0xFF191F28)

@Immutable
data class StatusColors(val fg: Color, val bg: Color)

@Immutable
data class FgExtraColors(
    val normal: StatusColors,
    val caution: StatusColors,
    val anomaly: StatusColors,
    val enrolling: StatusColors,
    val unchecked: StatusColors,
    val chartGrid: Color,
    val chartLine: Color,
) {
    fun of(status: MachineStatus): StatusColors = when (status) {
        MachineStatus.NORMAL -> normal
        MachineStatus.CAUTION -> caution
        MachineStatus.ANOMALY -> anomaly
        MachineStatus.ENROLLING -> enrolling
        MachineStatus.UNCHECKED -> unchecked
    }
}

private val LightExtra = FgExtraColors(
    normal = StatusColors(Color(0xFF00A86B), Color(0xFFE6F7F0)),
    caution = StatusColors(Color(0xFFFF9500), Color(0xFFFFF4E5)),
    anomaly = StatusColors(Color(0xFFF04452), Color(0xFFFDEDEF)),
    enrolling = StatusColors(Navy700, Navy100),
    unchecked = StatusColors(Gray500, Gray100),
    chartGrid = Gray200,
    chartLine = Navy700,
)

private val DarkExtra = FgExtraColors(
    normal = StatusColors(Color(0xFF4ADE80), Color(0xFF14321F)),
    caution = StatusColors(Color(0xFFFBBF24), Color(0xFF3A2A0A)),
    anomaly = StatusColors(Color(0xFFF87171), Color(0xFF3B1515)),
    enrolling = StatusColors(Color(0xFF93C5FD), Color(0xFF16294A)),
    unchecked = StatusColors(Gray300, Color(0xFF232B38)),
    chartGrid = Color(0xFF2A3342),
    chartLine = Color(0xFF93C5FD),
)

val LocalFgColors = staticCompositionLocalOf { LightExtra }

private val LightScheme = lightColorScheme(
    primary = Navy700, onPrimary = Color.White,
    primaryContainer = Navy100, onPrimaryContainer = Navy900,
    secondary = Teal500, onSecondary = Color.White,
    secondaryContainer = Teal100, onSecondaryContainer = Teal900,
    background = Gray50, onBackground = Gray900,
    surface = Color.White, onSurface = Gray900,
    surfaceVariant = Gray100, onSurfaceVariant = Gray500,
    surfaceContainer = Color.White, surfaceContainerHigh = Gray100, surfaceContainerLow = Gray50,
    outline = Gray300, outlineVariant = Gray200,
    error = Color(0xFFF04452),
)

private val DarkScheme = darkColorScheme(
    primary = Color(0xFF93C5FD), onPrimary = Navy950,
    primaryContainer = Color(0xFF1E3A64), onPrimaryContainer = Navy100,
    secondary = Color(0xFF5EEAD4), onSecondary = Teal900,
    background = Color(0xFF0D131C), onBackground = Color(0xFFE6EAF0),
    surface = Color(0xFF151C27), onSurface = Color(0xFFE6EAF0),
    surfaceVariant = Color(0xFF1E2633), onSurfaceVariant = Color(0xFF9AA6B8),
    surfaceContainer = Color(0xFF151C27), surfaceContainerHigh = Color(0xFF1E2633), surfaceContainerLow = Color(0xFF111821),
    outline = Color(0xFF3A4556), outlineVariant = Color(0xFF2A3342),
)

private val FgTypography = Typography(
    headlineMedium = TextStyle(fontSize = 26.sp, lineHeight = 34.sp, fontWeight = FontWeight.Bold),
    headlineSmall = TextStyle(fontSize = 22.sp, lineHeight = 30.sp, fontWeight = FontWeight.Bold),
    titleLarge = TextStyle(fontSize = 20.sp, lineHeight = 28.sp, fontWeight = FontWeight.Bold),
    titleMedium = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.SemiBold),
    titleSmall = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 21.sp),
    bodySmall = TextStyle(fontSize = 12.sp, lineHeight = 17.sp),
    labelLarge = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold),
    labelMedium = TextStyle(fontSize = 12.sp, lineHeight = 16.sp, fontWeight = FontWeight.Medium),
    labelSmall = TextStyle(fontSize = 11.sp, lineHeight = 14.sp, fontWeight = FontWeight.Medium),
)

private val FgShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp),
)

@Composable
fun FactoryGuardianTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    androidx.compose.runtime.CompositionLocalProvider(LocalFgColors provides if (dark) DarkExtra else LightExtra) {
        MaterialTheme(
            colorScheme = if (dark) DarkScheme else LightScheme,
            typography = FgTypography,
            shapes = FgShapes,
            content = content,
        )
    }
}

/** 상태 색 등 Material 색 체계 밖의 색. */
object FgTheme {
    val colors: FgExtraColors
        @Composable get() = LocalFgColors.current
}
