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
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.factoryguardian.sound.data.Machine
import com.factoryguardian.sound.ui.components.BottomActionBar
import com.factoryguardian.sound.ui.components.PrimaryButton
import com.factoryguardian.sound.ui.components.TagChip
import com.factoryguardian.sound.ui.theme.Teal500
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.node.ModelNode
import io.github.sceneview.node.SphereNode
import io.github.sceneview.rememberCameraManipulator
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberEnvironment
import io.github.sceneview.rememberEnvironmentLoader
import io.github.sceneview.rememberMainLightNode
import io.github.sceneview.rememberMaterialLoader
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNode
import io.github.sceneview.rememberNodes

/** 설비 종류 → 앱에 내장한 3D 모델(Blender에서 만든 GLB)과 녹음 지점(glTF 좌표, m). */
data class MachineModel(val asset: String, val recPoint: Position, val center: Position, val camera: Position)

fun machineModel(m: Machine): MachineModel = when {
    m.type.contains("압축기") -> MachineModel("models/compressor.glb", Position(-0.26f, 1.178f, -0.02f), Position(0f, 0.62f, 0f), Position(1.75f, 2.05f, 2.9f))
    m.type.contains("송풍기") -> MachineModel("models/fan.glb", Position(-0.12f, 0.62f, 0.24f), Position(0.25f, 0.62f, 0f), Position(1.9f, 1.55f, 3.2f))
    else -> MachineModel("models/gearbox.glb", Position(-0.1f, 0.51f, 0.12f), Position(0.16f, 0.27f, 0f), Position(1.55f, 1.5f, 2.75f))
}

/**
 * 3D로 녹음 위치 보기: Blender로 만든 설비 모델을 손가락으로 돌려 보며, 녹음 지점(청록 구)과 거리·방향 안내를 확인한다.
 * 실제 위치 맞추기는 이어지는 화면에서 등록 사진을 카메라 화면에 겹쳐 한다.
 */
@Composable
fun ModelScreen(onBack: () -> Unit, onGuide: () -> Unit, vm: MachineViewModel = hiltViewModel()) {
    val m = vm.machine ?: return
    val spec = machineModel(m)
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val materialLoader = rememberMaterialLoader(engine)
    val environmentLoader = rememberEnvironmentLoader(engine)
    val centerNode = rememberNode(engine) { position = spec.center }
    val cameraNode = rememberCameraNode(engine) {
        position = spec.camera
        lookAt(centerNode)
    }
    // 녹음 지점 표식: 청록 구(맥동) + 반투명 바깥 구
    val pin = remember {
        SphereNode(
            engine = engine, radius = 0.04f,
            materialInstance = materialLoader.createColorInstance(color = androidx.compose.ui.graphics.Color(0xFF14B8A6)),
        ).apply { position = spec.recPoint }
    }
    val halo = remember {
        SphereNode(
            engine = engine, radius = 0.07f,
            materialInstance = materialLoader.createColorInstance(color = androidx.compose.ui.graphics.Color(0x5514B8A6)),
        ).apply { position = spec.recPoint }
    }
    val nodes = rememberNodes {
        add(centerNode)
        add(ModelNode(modelInstance = modelLoader.createModelInstance(assetFileLocation = spec.asset)))
        add(halo)
        add(pin)
    }
    Column(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFFF5F7FA), Color(0xFFDCE3EC))))) {
        Box(Modifier.weight(1f).fillMaxWidth()) {
            Scene(
                modifier = Modifier.fillMaxSize(),
                engine = engine,
                modelLoader = modelLoader,
                materialLoader = materialLoader,
                environmentLoader = environmentLoader,
                cameraNode = cameraNode,
                cameraManipulator = rememberCameraManipulator(orbitHomePosition = cameraNode.worldPosition, targetPosition = centerNode.worldPosition),
                childNodes = nodes,
                environment = rememberEnvironment(environmentLoader, isOpaque = false),
                mainLightNode = rememberMainLightNode(engine) { intensity = 110_000f },
                isOpaque = false,
                onFrame = { frameTimeNanos ->
                    val k = 1f + 0.35f * ((kotlin.math.sin(frameTimeNanos / 2.5e8) + 1) / 2).toFloat()
                    halo.scale = io.github.sceneview.math.Scale(k)
                },
            )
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
