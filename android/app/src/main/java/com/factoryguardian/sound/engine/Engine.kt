package com.factoryguardian.sound.engine

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlin.math.ln

/** 설비별 정상 기준 파일(sound/export_app_models.py가 만든다). 조건마다 중심과 관리한계가 있고 정밀도 행렬은 공유한다. */
@Serializable
data class BaselineFile(
    val format: String,
    val engine_version: Int,
    val id: String,
    val title: String,
    val source: String,
    val sample_rate: Int,
    val n_fft: Int,
    val hop: Int,
    val n_mels: Int,
    /** 판정 창 길이(표본). 녹음을 이 길이로 나눠 창마다 T²를 계산하고 중앙값으로 판정한다. */
    val window_len: Int,
    val aggregate: String,
    val feature_mean: List<Double>,
    val feature_scale: List<Double>,
    val precision: List<List<Double>>,
    val conditions: List<BaselineCondition>,
)

@Serializable
data class BaselineCondition(
    val id: String,
    val name: String,
    val detail: String = "",
    val center: List<Double>,
    val ucl: Double,
    val enrolled: Int,
)

/** 정상 대비 대역별 평균 로그 멜 에너지 차이. */
data class BandDelta(val label: String, val loHz: Double, val hiHz: Double, val diffDb: Double, val flagged: Boolean)

/** 판정 1회의 결과. */
data class Judgment(
    val baselineId: String,
    val conditionId: String,
    val conditionName: String,
    val windowT2: List<Double>,
    val t2: Double,
    val ucl: Double,
    val bands: List<BandDelta>,
    /** 판정에 쓴 창들의 평균 특징(원인 분류 입력). */
    val windowFeatures: List<DoubleArray>,
    val elapsedMs: Long,
) {
    val isAnomaly: Boolean get() = t2 > ucl
}

/**
 * 휴대폰 내 T² 판정. 계산식은 Python 엔진과 같다.
 * z = (특징 − 평균) / 표준편차, T² = (z − 중심)ᵀ P (z − 중심), 이상 = T² > UCL
 */
class T2Engine(val baseline: BaselineFile) {
    private val dim = Dsp.FEATURE_DIM
    private val mean = baseline.feature_mean.toDoubleArray()
    private val scale = baseline.feature_scale.toDoubleArray()
    private val precision: Array<DoubleArray> = Array(dim) { baseline.precision[it].toDoubleArray() }
    private val centers: Map<String, DoubleArray> = baseline.conditions.associate { it.id to it.center.toDoubleArray() }

    init {
        require(baseline.format == "fg-baseline") { "정상 기준 파일 형식이 아니다: ${baseline.format}" }
        require(baseline.engine_version == ENGINE_VERSION) { "엔진 버전 불일치: 파일 ${baseline.engine_version}, 앱 $ENGINE_VERSION" }
        require(baseline.sample_rate == Dsp.FS && baseline.n_fft == Dsp.N_FFT && baseline.hop == Dsp.HOP && baseline.n_mels == Dsp.N_MELS) {
            "특징 설정이 앱과 다르다"
        }
        require(mean.size == dim && scale.size == dim && precision.all { it.size == dim }) { "차원 불일치" }
    }

    fun condition(id: String): BaselineCondition =
        baseline.conditions.firstOrNull { it.id == id } ?: baseline.conditions.first()

    fun standardize(f: DoubleArray) = DoubleArray(dim) { (f[it] - mean[it]) / scale[it] }

    fun t2(features: DoubleArray, conditionId: String): Double {
        val c = centers[condition(conditionId).id]!!
        val z = standardize(features)
        val d = DoubleArray(dim) { z[it] - c[it] }
        var s = 0.0
        for (i in 0 until dim) {
            var row = 0.0
            val p = precision[i]
            for (j in 0 until dim) row += p[j] * d[j]
            s += d[i] * row
        }
        return s
    }

    /** 판정 창 수. 녹음이 창 하나보다 짧으면 0. */
    fun windowCount(samples: Int) = samples / baseline.window_len

    /** 16 kHz 녹음 전체를 판정한다. 창마다 T²를 계산하고 중앙값을 관리한계와 비교한다. */
    fun judge(signal: DoubleArray, conditionId: String): Judgment {
        val started = System.nanoTime()
        val cond = condition(conditionId)
        val n = windowCount(signal.size)
        require(n >= 1) { "녹음이 판정 창(${baseline.window_len}표본)보다 짧다" }
        val feats = (0 until n).map { w ->
            Dsp.clipFeatures(signal.copyOfRange(w * baseline.window_len, (w + 1) * baseline.window_len))
        }
        return judgeFeatures(feats, cond.id, started)
    }

    /** Compare the same recorded windows with another reference without rerunning the FFT. */
    fun judgeFeatures(feats: List<DoubleArray>, conditionId: String, started: Long = System.nanoTime()): Judgment {
        val cond = condition(conditionId)
        val n = feats.size
        require(n > 0)
        val scores = feats.map { t2(it, cond.id) }
        val mean = DoubleArray(dim) { i -> feats.sumOf { it[i] } / n }
        return Judgment(
            baselineId = baseline.id, conditionId = cond.id, conditionName = cond.name,
            windowT2 = scores, t2 = median(scores), ucl = cond.ucl,
            bands = bandDeltas(mean, cond), windowFeatures = feats,
            elapsedMs = (System.nanoTime() - started) / 1_000_000,
        )
    }

    /**
     * 표시용: 대역별(0.2–1, 1–2, 2–4, 4–8 kHz) 평균 로그 멜 에너지가 해당 조건 정상 중심보다 몇 dB 다른가.
     * 멜 필터 중심 주파수가 대역 안에 있는 필터들의 평균. |차이| ≥ 3 dB이면 표시한다.
     */
    fun bandDeltas(features: DoubleArray, cond: BaselineCondition): List<BandDelta> {
        val center = cond.center
        return BANDS.map { (label, lo, hi) ->
            val idx = (0 until Dsp.N_MELS).filter { val c = Dsp.melEdges[it + 1]; c >= lo && c < hi }
            val diffNat = idx.sumOf { b ->
                val ref = mean[b] + center[b] * scale[b]
                features[b] - ref
            } / idx.size
            val db = diffNat * 10.0 / ln(10.0)
            BandDelta(label, lo, hi, db, kotlin.math.abs(db) >= BAND_FLAG_DB)
        }
    }

    companion object {
        const val ENGINE_VERSION = 1
        const val BAND_FLAG_DB = 3.0
        val BANDS = listOf(
            Triple("0.2–1 kHz", 200.0, 1000.0), Triple("1–2 kHz", 1000.0, 2000.0),
            Triple("2–4 kHz", 2000.0, 4000.0), Triple("4–8 kHz", 4000.0, 8001.0),
        )
        val json = Json { ignoreUnknownKeys = true }

        fun parse(text: String): T2Engine = T2Engine(json.decodeFromString(BaselineFile.serializer(), text))

        fun median(v: List<Double>): Double {
            val s = v.sorted()
            val m = s.size / 2
            return if (s.size % 2 == 1) s[m] else (s[m - 1] + s[m]) / 2.0
        }
    }
}

/** 원인 분류 랜덤 포레스트(scikit-learn 트리를 그대로 옮긴 것). 확률 = 트리별 잎 클래스 비율의 평균. */
@Serializable
data class ForestFile(
    val format: String,
    val engine_version: Int,
    val id: String,
    val classes: List<String>,
    val class_names: List<String>,
    val normal_class: String,
    val trees: List<TreeFile>,
    val trained_on: String = "",
)

@Serializable
data class TreeFile(
    val feature: List<Int>,
    val threshold: List<Double>,
    val left: List<Int>,
    val right: List<Int>,
    val value: List<List<Double>>,
)

data class CauseScore(val classId: String, val name: String, val probability: Double)

class ForestClassifier(val file: ForestFile) {
    private class Tree(val feature: IntArray, val threshold: DoubleArray, val left: IntArray, val right: IntArray, val value: Array<DoubleArray>)

    private val trees = file.trees.map { t ->
        Tree(t.feature.toIntArray(), t.threshold.toDoubleArray(), t.left.toIntArray(), t.right.toIntArray(),
            Array(t.value.size) { t.value[it].toDoubleArray() })
    }

    init {
        require(file.format == "fg-random-forest" && file.engine_version == T2Engine.ENGINE_VERSION) { "원인 분류기 형식·버전 불일치" }
    }

    /** scikit-learn predict_proba와 같다(특징은 float32로 비교: 트리 분할 기준이 float32이다). */
    fun predictProba(features: DoubleArray): DoubleArray {
        val k = file.classes.size
        val out = DoubleArray(k)
        val f32 = DoubleArray(features.size) { features[it].toFloat().toDouble() }
        for (t in trees) {
            var node = 0
            while (t.left[node] != -1) {
                node = if (f32[t.feature[node]] <= t.threshold[node]) t.left[node] else t.right[node]
            }
            val v = t.value[node]
            for (c in 0 until k) out[c] += v[c]
        }
        for (c in 0 until k) out[c] /= trees.size
        return out
    }

    /** 창별 확률의 평균으로 원인 후보를 확률 순으로 돌려준다. */
    fun rank(windowFeatures: List<DoubleArray>): List<CauseScore> {
        val k = file.classes.size
        val acc = DoubleArray(k)
        windowFeatures.forEach { f -> predictProba(f).forEachIndexed { c, p -> acc[c] += p } }
        return (0 until k).map { CauseScore(file.classes[it], file.class_names[it], acc[it] / windowFeatures.size) }
            .sortedByDescending { it.probability }
    }

    companion object {
        fun parse(text: String) = ForestClassifier(T2Engine.json.decodeFromString(ForestFile.serializer(), text))
    }
}
