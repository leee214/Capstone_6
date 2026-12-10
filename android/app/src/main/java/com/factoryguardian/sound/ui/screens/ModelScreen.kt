package com.factoryguardian.sound.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Place
import androidx.compose.material.icons.rounded.StayCurrentPortrait
import androidx.compose.material.icons.rounded._3dRotation
import androidx.compose.material.icons.rounded.PhotoCamera
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.Machine3D
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.theme.Teal500

/**
 * 3D로 녹음 위치 보기: Blender로 만든 설비 모델을 손가락으로 돌려 보며, 녹음 지점(청록 구)과 거리·방향 안내를 확인한다.
 * 실제 위치 맞추기는 이어지는 화면에서 등록 사진을 카메라 화면에 겹쳐 한다.
 */
@Composable
fun ModelScreen(onBack: () -> Unit, onGuide: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine.collectAsStateWithLifecycle().value ?: return
    Column(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFFF5F7FA), Color(0xFFDCE3EC))))) {
        Box(Modifier.weight(1f).fillMaxWidth()) {
            // 녹음 지점은 GLB의 'rec_point' 노드 위치(청록 표식)
            Machine3D(m, Modifier.fillMaxSize(), showRecPin = true, pinColor = Teal500)
            Row(Modifier.statusBarsPadding().padding(12.dp).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                RoundIconButton(Icons.AutoMirrored.Rounded.ArrowBack, onBack)
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text("3D로 녹음 위치 보기", style = MaterialTheme.typography.titleMedium)
                    Text(m.name, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            Row(
                Modifier.align(Alignment.BottomCenter).padding(bottom = 14.dp).clip(RoundedCornerShape(50))
                    .background(Color.Black.copy(alpha = 0.55f)).padding(horizontal = 14.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Rounded._3dRotation, null, tint = Color.White, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(6.dp))
                Text("한 손가락으로 돌리고, 두 손가락으로 확대", color = Color.White, style = MaterialTheme.typography.labelLarge)
            }
        }
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp))
                .background(MaterialTheme.colorScheme.surface).padding(horizontal = 20.dp, vertical = 16.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(14.dp).clip(RoundedCornerShape(7.dp)).background(Teal500))
                Spacer(Modifier.width(8.dp))
                Text("녹음 지점", style = MaterialTheme.typography.titleSmall)
            }
            Spacer(Modifier.height(8.dp))
            Text(m.recordingPoint, style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TagChip("마이크를 설비 쪽으로", icon = Icons.Rounded.StayCurrentPortrait)
                TagChip(m.conditions.first().name, icon = Icons.Rounded.Place)
            }
        }
        BottomActionBar(Modifier.navigationBarsPadding()) { PrimaryButton("실제 사진으로 위치 맞추기", onGuide, icon = Icons.Rounded.PhotoCamera) }
    }
}
