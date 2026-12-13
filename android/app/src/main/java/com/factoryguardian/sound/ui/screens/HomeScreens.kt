package com.factoryguardian.sound.ui.screens

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CloudUpload
import androidx.compose.material.icons.rounded.Factory
import androidx.compose.material.icons.rounded.GraphicEq
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.Person
import androidx.compose.material.icons.rounded.QrCodeScanner
import androidx.compose.material.icons.rounded.Route
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.ChevronRight
import androidx.compose.material.icons.rounded.AddCircleOutline
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.WifiOff
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.FabPosition
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.R
import com.factoryguardian.sound.data.Machine
import com.factoryguardian.sound.data.MachineStatus
import com.factoryguardian.sound.ui.components.FgCard
import com.factoryguardian.sound.ui.components.MachineThumb
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.SectionTitle
import com.factoryguardian.sound.ui.components.Sparkline
import com.factoryguardian.sound.ui.components.StatusChip
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.components.machineImage
import com.factoryguardian.sound.ui.theme.FgTheme
import com.factoryguardian.sound.ui.theme.Navy700
import com.factoryguardian.sound.ui.theme.Navy900
import com.factoryguardian.sound.ui.theme.Navy950
import com.factoryguardian.sound.ui.theme.Teal500

// ───────────────────────── 로그인 ─────────────────────────

@Composable
fun LoginScreen(onLogin: () -> Unit) {
    var company by remember { mutableStateOf("OO정밀") }
    var userId by remember { mutableStateOf("maint01") }
    var pw by remember { mutableStateOf("password") }
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).verticalScroll(rememberScrollState()).imePadding()) {
        Box(
            Modifier.fillMaxWidth()
                .clip(RoundedCornerShape(bottomStart = 32.dp, bottomEnd = 32.dp))
                .background(Brush.verticalGradient(listOf(Navy950, Navy900, Navy700))),
        ) {
            Column(Modifier.statusBarsPadding().padding(start = 28.dp, end = 28.dp, top = 28.dp, bottom = 20.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(40.dp).clip(RoundedCornerShape(12.dp)).background(Teal500.copy(alpha = 0.18f)), contentAlignment = Alignment.Center) {
                        Icon(Icons.Rounded.GraphicEq, null, tint = Teal500, modifier = Modifier.size(24.dp))
                    }
                    Spacer(Modifier.width(10.dp))
                    Text(androidx.compose.ui.res.stringResource(R.string.comparison_name), color = Color.White, style = MaterialTheme.typography.titleMedium)
                }
                Spacer(Modifier.height(22.dp))
                Text("10초 녹음으로\n설비 상태를 확인하세요", color = Color.White, style = MaterialTheme.typography.headlineSmall)
                Spacer(Modifier.height(8.dp))
                Text("설비별 정상 기준으로 이상을 찾고, 원인 후보와 점검 항목을 알려 드립니다.",
                    color = Color.White.copy(alpha = 0.72f), style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(18.dp))
                // 시연 설비 3종(같은 3D 모델의 렌더). 가운데를 크게, 아래에 바닥 반사광.
                Box(Modifier.fillMaxWidth().height(150.dp)) {
                    Box(
                        Modifier.align(Alignment.BottomCenter).fillMaxWidth(0.9f).height(26.dp)
                            .background(Brush.radialGradient(listOf(Teal500.copy(alpha = 0.22f), Color.Transparent))),
                    )
                    Image(painterResource(R.drawable.machine_fan), null, contentScale = ContentScale.Fit,
                        modifier = Modifier.align(Alignment.BottomStart).width(118.dp).height(96.dp).offset(x = (-10).dp, y = (-4).dp))
                    Image(painterResource(R.drawable.machine_gearbox), null, contentScale = ContentScale.Fit,
                        modifier = Modifier.align(Alignment.BottomEnd).width(124.dp).height(92.dp).offset(x = 10.dp, y = (-4).dp))
                    Image(painterResource(R.drawable.machine_compressor), null, contentScale = ContentScale.Fit,
                        modifier = Modifier.align(Alignment.BottomCenter).width(178.dp).height(146.dp))
                }
            }
        }
        Column(Modifier.padding(horizontal = 24.dp).padding(top = 24.dp, bottom = 24.dp)) {
            LoginField("고객사 코드", company, { company = it }, Icons.Rounded.Factory)
            Spacer(Modifier.height(12.dp))
            LoginField("아이디", userId, { userId = it }, Icons.Rounded.Person)
            Spacer(Modifier.height(12.dp))
            LoginField("비밀번호", pw, { pw = it }, Icons.Rounded.Lock, password = true)
            Spacer(Modifier.height(20.dp))
            PrimaryButton("로그인", onLogin)
            Spacer(Modifier.height(14.dp))
            Text(
                "계정은 서비스 등록 때 발급됩니다 · 문의 1588-0000",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.align(Alignment.CenterHorizontally),
            )
        }
    }
}

@Composable
private fun LoginField(label: String, value: String, onChange: (String) -> Unit, icon: androidx.compose.ui.graphics.vector.ImageVector, password: Boolean = false) {
    OutlinedTextField(
        value = value, onValueChange = onChange, label = { Text(label) }, singleLine = true,
        leadingIcon = { Icon(icon, null) },
        trailingIcon = if (password) ({ Icon(Icons.Rounded.Visibility, null) }) else null,
        visualTransformation = if (password) PasswordVisualTransformation() else androidx.compose.ui.text.input.VisualTransformation.None,
        keyboardOptions = KeyboardOptions(keyboardType = if (password) KeyboardType.Password else KeyboardType.Text),
        shape = RoundedCornerShape(14.dp),
        colors = OutlinedTextFieldDefaults.colors(
            unfocusedContainerColor = MaterialTheme.colorScheme.surface,
            focusedContainerColor = MaterialTheme.colorScheme.surface,
            unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant,
        ),
        modifier = Modifier.fillMaxWidth(),
    )
}

// ───────────────────────── 홈 ─────────────────────────

@Composable
fun FgBottomBar(selected: Int, onHome: () -> Unit, onSync: () -> Unit, onSettings: () -> Unit, pending: Int) {
    NavigationBar(containerColor = MaterialTheme.colorScheme.surface, tonalElevation = 0.dp) {
        val colors = NavigationBarItemDefaults.colors(
            indicatorColor = MaterialTheme.colorScheme.primaryContainer,
            selectedIconColor = MaterialTheme.colorScheme.primary,
            selectedTextColor = MaterialTheme.colorScheme.primary,
        )
        NavigationBarItem(selected == 0, onHome, { Icon(Icons.Rounded.Home, null) }, label = { Text("홈") }, colors = colors)
        NavigationBarItem(false, {}, { Spacer(Modifier.size(24.dp)) }, label = { Text("") }, enabled = false)
        NavigationBarItem(
            selected == 1, onSync,
            {
                BadgedBox(badge = { if (pending > 0) Badge { Text("$pending") } }) { Icon(Icons.Rounded.CloudUpload, null) }
            },
            label = { Text("동기화") }, colors = colors,
        )
        NavigationBarItem(selected == 2, onSettings, { Icon(Icons.Rounded.Settings, null) }, label = { Text("설정") }, colors = colors)
    }
}

@Composable
fun ScanFab(onScan: () -> Unit) {
    FloatingActionButton(
        onClick = onScan,
        shape = CircleShape,
        containerColor = MaterialTheme.colorScheme.primary,
        contentColor = Color.White,
        modifier = Modifier.size(64.dp).offset(y = 42.dp),
    ) { Icon(Icons.Rounded.QrCodeScanner, "QR 점검", modifier = Modifier.size(28.dp)) }
}

@Composable
fun HomeScreen(
    onMachine: (String) -> Unit,
    onScan: () -> Unit,
    onSync: () -> Unit,
    onSettings: () -> Unit,
    onEnroll: () -> Unit,
    onContinueEnroll: (String) -> Unit,
    vm: HomeViewModel = hiltViewModel(),
) {
    val machines by vm.machines.collectAsStateWithLifecycle()
    val user by vm.user.collectAsStateWithLifecycle()
    if (android.os.Build.VERSION.SDK_INT >= 33) {
        val (granted, ask) = rememberPermission(android.Manifest.permission.POST_NOTIFICATIONS)
        androidx.compose.runtime.LaunchedEffect(Unit) { if (!granted) ask() } // 이상 판정 알림용
    }
    val pending by vm.pending.collectAsStateWithLifecycle()
    Scaffold(
        bottomBar = { FgBottomBar(0, {}, onSync, onSettings, pending.size) },
        floatingActionButton = { ScanFab(onScan) },
        floatingActionButtonPosition = FabPosition.Center,
        containerColor = MaterialTheme.colorScheme.background,
        contentWindowInsets = WindowInsets(0),
    ) { inner ->
        LazyColumn(
            contentPadding = PaddingValues(bottom = inner.calculateBottomPadding() + 24.dp),
            modifier = Modifier.fillMaxSize(),
        ) {
            item {
                val active = machines.filter { it.status != MachineStatus.ENROLLING }
                val today = active.count { it.lastInspected.startsWith("오늘") }
                HomeHeader(user.company, user.site, user.name, today, active.size, machines.count { it.status == MachineStatus.ANOMALY })
            }
            item { SummaryRow(machines, Modifier.padding(horizontal = 20.dp).offset(y = (-28).dp)) }
            if (pending.isNotEmpty()) item { OfflineBanner(pending.size, onSync, Modifier.padding(horizontal = 20.dp).offset(y = (-14).dp)) }
            item {
                SectionTitle("오늘 순회 점검", Modifier.padding(horizontal = 20.dp), action = "경로 보기")
            }
            items(machines.filter { it.status != MachineStatus.ENROLLING }, key = { it.id }) { m ->
                MachineRow(m, order = machines.filter { it.status != MachineStatus.ENROLLING }.indexOf(m) + 1, onClick = { onMachine(m.id) })
            }
            item { SectionTitle("등록 진행 중", Modifier.padding(horizontal = 20.dp).padding(top = 12.dp), action = "새 설비 등록", onAction = onEnroll) }
            items(machines.filter { it.status == MachineStatus.ENROLLING }, key = { it.id + "e" }) { m -> EnrollRow(m) { onContinueEnroll(m.id) } }
        }
    }
}

@Composable
private fun HomeHeader(company: String, site: String, name: String, todayDone: Int, total: Int, anomalies: Int) {
    Box(
        Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(bottomStart = 28.dp, bottomEnd = 28.dp))
            .background(Brush.linearGradient(listOf(Navy950, Navy700))),
    ) {
        Column(Modifier.statusBarsPadding().padding(start = 20.dp, end = 12.dp, top = 12.dp, bottom = 52.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("$company · $site", color = Color.White.copy(alpha = 0.7f), style = MaterialTheme.typography.labelLarge)
                    Spacer(Modifier.height(2.dp))
                    Text("안녕하세요, $name", color = Color.White, style = MaterialTheme.typography.titleLarge)
                }
                IconButton(onClick = {}) {
                    BadgedBox(badge = { if (anomalies > 0) Badge(containerColor = Color(0xFFF87171)) { Text("$anomalies") } }) {
                        Icon(Icons.Rounded.Notifications, "알림", tint = Color.White)
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            Row(
                Modifier.clip(RoundedCornerShape(14.dp)).background(Color.White.copy(alpha = 0.1f)).padding(horizontal = 12.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded.Route, null, tint = Teal500, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(java.text.SimpleDateFormat("M월 d일 EEEE", java.util.Locale.KOREA).format(java.util.Date()) + " · 오늘 점검 ${total}대 중 ${todayDone}대 완료", color = Color.White, style = MaterialTheme.typography.labelLarge)
            }
        }
    }
}

@Composable
private fun SummaryRow(machines: List<Machine>, modifier: Modifier = Modifier) {
    val c = FgTheme.colors
    FgCard(modifier.fillMaxWidth(), padding = PaddingValues(vertical = 14.dp, horizontal = 8.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            listOf(MachineStatus.ANOMALY, MachineStatus.CAUTION, MachineStatus.NORMAL, MachineStatus.UNCHECKED).forEach { s ->
                val n = machines.count { it.status == s }
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.weight(1f)) {
                    Text("$n", style = MaterialTheme.typography.headlineSmall, color = if (n > 0) c.of(s).fg else MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(2.dp))
                    Text(s.label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
private fun OfflineBanner(count: Int, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val c = FgTheme.colors.enrolling
    Row(
        modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(c.bg).clickable(onClick = onClick).padding(horizontal = 14.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Rounded.WifiOff, null, tint = c.fg, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(10.dp))
        Text("오프라인 저장 ${count}건 · 연결되면 자동으로 올립니다", style = MaterialTheme.typography.labelLarge, color = c.fg, modifier = Modifier.weight(1f))
        Icon(Icons.Rounded.ChevronRight, null, tint = c.fg)
    }
}

@Composable
private fun MachineRow(m: Machine, order: Int, onClick: () -> Unit) {
    val c = FgTheme.colors.of(m.status)
    FgCard(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 6.dp), onClick = onClick, padding = PaddingValues(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box {
                MachineThumb(machineImage(m), size = 76.dp)
                Box(
                    Modifier.padding(5.dp).size(20.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surface),
                    contentAlignment = Alignment.Center,
                ) { Text("$order", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold) }
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(m.name, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f), maxLines = 1)
                    StatusChip(m.status)
                }
                Spacer(Modifier.height(3.dp))
                Text(m.location, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("최근 ${m.lastInspected}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        val last = m.history.lastOrNull()
                        if (last != null) Text("T² %.1f / %.1f".format(last.t2, last.ucl), style = MaterialTheme.typography.labelMedium, color = c.fg)
                    }
                    if (m.history.size >= 2) Sparkline(m.history.map { it.t2 }, m.history.last().ucl, c.fg, Modifier.width(78.dp).height(30.dp))
                }
            }
        }
    }
}

@Composable
private fun EnrollRow(m: Machine, onClick: () -> Unit) {
    val total = m.conditions.sumOf { it.requiredClips }
    val done = m.conditions.sumOf { minOf(it.enrolledClips, it.requiredClips) }
    FgCard(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 6.dp), onClick = onClick, padding = PaddingValues(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            MachineThumb(machineImage(m), size = 56.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(m.name, style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                androidx.compose.material3.LinearProgressIndicator(
                    progress = { if (total == 0) 0f else done.toFloat() / total },
                    modifier = Modifier.fillMaxWidth().height(6.dp).clip(RoundedCornerShape(3.dp)),
                    color = MaterialTheme.colorScheme.primary,
                    trackColor = MaterialTheme.colorScheme.surfaceVariant,
                )
                Spacer(Modifier.height(5.dp))
                Text("정상 녹음 $done / $total · 조건 ${m.conditions.count { it.isReady }}/${m.conditions.size} 완료",
                    style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.width(8.dp))
            TagChip("이어서", icon = Icons.Rounded.AddCircleOutline, tint = MaterialTheme.colorScheme.primary)
        }
    }
}
