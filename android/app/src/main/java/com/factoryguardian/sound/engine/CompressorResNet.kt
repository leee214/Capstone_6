package com.factoryguardian.sound.engine

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import dagger.hilt.android.qualifiers.ApplicationContext
import java.nio.FloatBuffer
import javax.inject.Inject
import javax.inject.Singleton
import kotlin.math.roundToInt

/** IIT 압축기용 8종 원인 분류기. 앱이 16 kHz로 변환한 본 녹음을 받는다. */
@Singleton
class CompressorResNet @Inject constructor(@ApplicationContext private val context: Context) {
    companion object {
        const val MODEL_ID = "compressor-resnet18-e11"
        const val AMBIENT_ID = "compressor_ambient_v1"
        private val legacyPresets = setOf("speaker_clean", "speaker_10dB", "speaker_0dB")
        internal fun isLegacyPreset(id: String) = id in legacyPresets
        internal fun operatingCondition(id: String?) =
            if (id == null || id == AMBIENT_ID || id in legacyPresets) "default" else id
        /** Adding an operating condition saves a machine-specific copy of the IIT baseline. */
        internal fun appliesTo(machineId: String, baselineId: String?, causeModelId: String?): Boolean =
            causeModelId == "rf_compressor" && (baselineId == "compressor_iit" || baselineId == "compressor_iit__${machineId}")

        // An enrolled reference may clear a default alarm only with corroborating Healthy evidence.
        internal fun needsDefaultCheck(conditionId: String, enrolledAnomaly: Boolean, healthy: Double?): Boolean =
            conditionId != "default" && !enrolledAnomaly && !(healthy != null && healthy >= 0.90)

        internal fun confirmReference(engine: T2Engine, selected: Judgment, healthy: Double?): Judgment {
            if (!needsDefaultCheck(selected.conditionId, selected.isAnomaly, healthy)) return selected
            if (engine.baseline.conditions.none { it.id == "default" }) return selected
            return engine.judgeFeatures(selected.windowFeatures, "default").takeIf { it.isAnomaly } ?: selected
        }

        /** The default inspection accepts one PCM recording. Both normal checks must agree to clear its alarm. */
        internal fun automaticJudgment(original: Judgment, healthy: Double?, ambient: () -> T2Engine?): Judgment {
            if (!original.isAnomaly || healthy == null || !(healthy >= 0.90)) return original
            val reference = ambient() ?: return original
            val candidate = reference.judgeFeatures(original.windowFeatures, AMBIENT_ID)
            return if (candidate.isAnomaly) original else candidate
        }

        private const val WINDOW = 50000
        internal fun pixels(clip: DoubleArray): FloatArray {
            val mel = Dsp.logMel(clip)
            check(mel.size == 97 && Dsp.N_MELS == 64)
            return FloatArray(64 * 97) { i ->
                val value = mel[i % 97][63 - i / 97]
                (((value + 23) / 19).coerceIn(0.0, 1.0) * 255).toInt() / 255f
            }
        }
        private val classes = listOf("Healthy", "Bearing", "Flywheel", "LIV", "LOV", "NRV", "Piston", "Riderbelt")
    }

    private val env by lazy { OrtEnvironment.getEnvironment() }
    private val session by lazy {
        val model = context.assets.open("engine/$MODEL_ID.onnx").use { it.readBytes() }
        OrtSession.SessionOptions().use { options ->
            options.setIntraOpNumThreads(2)
            env.createSession(model, options)
        }
    }

    /** 완전한 3.125초 창의 클래스별 softmax를 평균하고 앱의 기존 원인 이름을 연결한다. */
    fun rank(signal: DoubleArray, names: Map<String, String>): List<CauseScore> {
        val windows = signal.size / WINDOW
        require(windows > 0) { "압축기 분석에는 3.125초 이상 녹음이 필요합니다" }
        val sums = DoubleArray(classes.size)
        for (w in 0 until windows) {
            val clip = DoubleArray(WINDOW) { i ->
                (signal[w * WINDOW + i] * 32768).roundToInt().coerceIn(-32768, 32767) / 32768.0
            }
            val pixels = pixels(clip)
            OnnxTensor.createTensor(env, FloatBuffer.wrap(pixels), longArrayOf(1, 1, 64, 97)).use { input ->
                session.run(mapOf("mel" to input)).use { result ->
                    val scores = (result[0] as OnnxTensor).floatBuffer
                    check(scores.remaining() == classes.size)
                    for (i in sums.indices) sums[i] += scores.get(i).toDouble()
                }
            }
        }
        return classes.mapIndexed { i, label -> CauseScore(label, names.getValue(label), sums[i] / windows) }
            .sortedByDescending { it.probability }
    }
}
