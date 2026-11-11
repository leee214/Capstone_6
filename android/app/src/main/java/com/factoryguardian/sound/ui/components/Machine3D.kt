package com.factoryguardian.sound.ui.components

import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import com.factoryguardian.sound.data.Machine
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.math.Scale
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
import kotlin.math.sin

/**
 * 설비 3D 모델(Blender에서 만든 GLB). 한 손가락으로 돌리고 두 손가락으로 확대한다.
 * GLB 안의 빈 노드 'rec_point'(녹음 지점), 'mark_<원인>'(고장 부위 표시 지점)과
 * 이름이 'fault_<원인>__'으로 시작하는 부위 메시를 읽어, 지정한 원인의 부위를 빨갛게 칠하고 표식을 띄운다.
 * 좌표는 glTF 기준(Y 위, Z 앞).
 */
data class Machine3DSpec(val asset: String, val center: Position, val camera: Position)

fun machine3DSpec(m: Machine): Machine3DSpec = when {
    // 카메라는 Blender 렌더와 같은 앞 왼쪽 위 방향에서 본다
    m.type.contains("압축기") -> spec("models/compressor.glb", Position(-0.05f, 0.62f, 0f), Position(-0.608f, 0.392f, 0.689f), 3.15f)
    m.type.contains("송풍기") || m.type.contains("팬") -> spec("models/fan.glb", Position(0.15f, 0.78f, 0f), Position(-0.61f, 0.29f, 0.74f), 3.7f)
    else -> spec("models/gearbox.glb", Position(0.12f, 0.30f, 0f), Position(-0.585f, 0.316f, 0.748f), 2.85f)
}

private fun spec(asset: String, c: Position, dir: Position, dist: Float) =
    Machine3DSpec(asset, c, Position(c.x + dir.x * dist, c.y + dir.y * dist, c.z + dir.z * dist))

/**
 * @param highlight 원인 분류 클래스 id(LIV, Bearing 등). 해당 부위를 빨갛게 칠하고 그 위치에 빨간 표식.
 * @param showRecPin 녹음 지점 표식(highlight가 없을 때만).
 */
@Composable
fun Machine3D(
    machine: Machine,
    modifier: Modifier = Modifier,
    highlight: String? = null,
    showRecPin: Boolean = true,
    pinColor: Color = Color(0xFF3182F6),
    highlightColor: Color = Color(0xFFF04452),
    zoom: Float = 1f,
    /** 손가락이 3D 위에 있는 동안 true. 스크롤 화면 안에서는 이 동안 페이지 스크롤을 멈춘다. */
    onTouch: ((Boolean) -> Unit)? = null,
) {
    val spec = machine3DSpec(machine)
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val materialLoader = rememberMaterialLoader(engine)
    val environmentLoader = rememberEnvironmentLoader(engine)
    val centerNode = rememberNode(engine) { position = spec.center }
    val cameraNode = rememberCameraNode(engine) {
        val c = spec.center
        val p = spec.camera
        position = Position(c.x + (p.x - c.x) / zoom, c.y + (p.y - c.y) / zoom, c.z + (p.z - c.z) / zoom)
        lookAt(centerNode)
    }
    val model = remember(spec.asset) { ModelNode(modelInstance = modelLoader.createModelInstance(assetFileLocation = spec.asset)) }
    // 고장 부위 칠하기 + 표식 위치
    val markPos: Position? = remember(model, highlight, showRecPin) {
        if (highlight != null) {
            val red = materialLoader.createColorInstance(highlightColor, 0.1f, 0.45f)
            model.renderableNodes.filter { it.name?.startsWith("fault_${highlight}__") == true }.forEach { it.setMaterialInstances(red) }
            model.emptyNodes.firstOrNull { it.name == "mark_$highlight" }?.worldPosition
        } else if (showRecPin) {
            model.emptyNodes.firstOrNull { it.name == "rec_point" }?.worldPosition
        } else null
    }
    val color = if (highlight != null) highlightColor else pinColor
    val pin = remember(markPos, color) {
        markPos?.let { SphereNode(engine, radius = 0.028f, materialInstance = materialLoader.createColorInstance(color = color)).apply { position = it } }
    }
    val halo = remember(markPos, color) {
        markPos?.let { SphereNode(engine, radius = 0.05f, materialInstance = materialLoader.createColorInstance(color = color.copy(alpha = 0.33f))).apply { position = it } }
    }
    val nodes = rememberNodes {
        add(centerNode)
        add(model)
    }
    remember(pin, halo) {
        nodes.removeAll { it is SphereNode }
        halo?.let { nodes.add(it) }
        pin?.let { nodes.add(it) }
        true
    }
    Scene(
        modifier = if (onTouch == null) modifier else modifier.pointerInput(Unit) {
            awaitPointerEventScope {
                while (true) {
                    val e = awaitPointerEvent(PointerEventPass.Initial)
                    onTouch(e.changes.any { it.pressed })
                }
            }
        },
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
        onFrame = { t ->
            val k = 1f + 0.45f * ((sin(t / 2.8e8) + 1) / 2).toFloat()
            halo?.scale = Scale(k)
        },
    )
}
