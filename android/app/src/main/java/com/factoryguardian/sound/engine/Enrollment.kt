package com.factoryguardian.sound.engine

import kotlin.math.sqrt

/**
 * 등록 녹음으로 정상 기준을 만든다(휴대폰 내 계산). 규칙은 엔진 실험에서 정한 것과 같다(dcase_engine_select.py).
 * - 기존 기준에 새 운전 조건 추가: 기준의 표준화·정밀도 행렬을 그대로 쓰고, 중심 = 새 조건 등록 녹음 평균,
 *   관리한계 = 각 등록 녹음을 나머지 등록 녹음 평균으로 평가한 T²의 최댓값.
 * - 기준이 없는 새 설비(임시 기준): 등록 녹음으로 표준화·Ledoit-Wolf 공분산을 추정하고 관리한계는 같은 최댓값 규칙.
 *   서버가 같은 녹음으로 만든 기준을 내려보내면 그것으로 바꾼다.
 */
object Enrollment {
    const val MIN_CLIPS_CONDITION = 10
    const val MIN_CLIPS_NEW_MACHINE = 20

    data class Provisional(val condition: BaselineCondition, val looT2: List<Double>)

    /** 기존 기준에 운전 조건을 추가한다. features: 등록 녹음(창)별 129차원 특징. */
    fun registerCondition(engine: T2Engine, id: String, name: String, features: List<DoubleArray>): Provisional {
        require(features.size >= 2) { "등록 녹음이 2개 이상 필요하다" }
        val z = features.map { engine.standardize(it) }
        val p = Array(Dsp.FEATURE_DIM) { engine.baseline.precision[it].toDoubleArray() }
        val center = mean(z)
        val loo = looT2(z, p)
        return Provisional(BaselineCondition(id, name, "휴대폰 등록", center.toList(), loo.max(), features.size), loo)
    }

    /** 기준이 없는 새 설비의 임시 기준 파일을 만든다. */
    fun buildBaseline(id: String, title: String, conditionId: String, conditionName: String, windowLen: Int, features: List<DoubleArray>): Pair<BaselineFile, List<Double>> {
        require(features.size >= 2) { "등록 녹음이 2개 이상 필요하다" }
        val d = Dsp.FEATURE_DIM
        val n = features.size
        val mean = DoubleArray(d) { i -> features.sumOf { it[i] } / n }
        val scale = DoubleArray(d) { i ->
            val s = sqrt(features.sumOf { (it[i] - mean[i]) * (it[i] - mean[i]) } / n)
            if (s == 0.0) 1.0 else s // scikit-learn StandardScaler와 같이 0이면 1
        }
        val z = features.map { f -> DoubleArray(d) { (f[it] - mean[it]) / scale[it] } }
        val (location, precision) = ledoitWolf(z)
        val loo = looT2(z, precision)
        val file = BaselineFile(
            format = "fg-baseline", engine_version = T2Engine.ENGINE_VERSION, id = id, title = title,
            source = "휴대폰 등록 녹음 ${n}개(임시 기준)", sample_rate = Dsp.FS, n_fft = Dsp.N_FFT, hop = Dsp.HOP, n_mels = Dsp.N_MELS,
            window_len = windowLen, aggregate = "median", feature_mean = mean.toList(), feature_scale = scale.toList(),
            precision = precision.map { it.toList() },
            conditions = listOf(BaselineCondition(conditionId, conditionName, "휴대폰 등록", location.toList(), loo.max(), n)),
        )
        return file to loo
    }

    /**
     * 녹음 한 개가 판정 창 여러 개일 때(예: 3.125초 창 기준에 10초 녹음): 중심 = 모든 창 평균,
     * 관리한계 = 각 녹음의 창 T² 중앙값(판정과 같은 방식)을 나머지 녹음 창 평균으로 계산한 값의 최댓값.
     * 녹음마다 창이 1개이면 registerCondition과 같다.
     */
    fun registerConditionGrouped(engine: T2Engine, id: String, name: String, clips: List<List<DoubleArray>>): Provisional {
        require(clips.size >= 2) { "등록 녹음이 2개 이상 필요하다" }
        val z = clips.map { c -> c.map { engine.standardize(it) } }
        val p = Array(Dsp.FEATURE_DIM) { engine.baseline.precision[it].toDoubleArray() }
        val center = mean(z.flatten())
        val loo = z.indices.map { i ->
            val c = mean(z.filterIndexed { j, _ -> j != i }.flatten())
            T2Engine.median(z[i].map { w -> quad(DoubleArray(c.size) { w[it] - c[it] }, p) })
        }
        return Provisional(BaselineCondition(id, name, "휴대폰 등록", center.toList(), loo.max(), clips.size), loo)
    }

    private fun mean(z: List<DoubleArray>) = DoubleArray(z[0].size) { i -> z.sumOf { it[i] } / z.size }

    private fun quad(d: DoubleArray, p: Array<DoubleArray>): Double {
        var s = 0.0
        for (i in d.indices) {
            var row = 0.0
            for (j in d.indices) row += p[i][j] * d[j]
            s += d[i] * row
        }
        return s
    }

    /** 각 녹음을 나머지 녹음 평균으로 평가한 T². */
    fun looT2(z: List<DoubleArray>, p: Array<DoubleArray>): List<Double> = z.indices.map { i ->
        val others = z.filterIndexed { j, _ -> j != i }
        val c = mean(others)
        quad(DoubleArray(c.size) { z[i][it] - c[it] }, p)
    }

    /** scikit-learn LedoitWolf().fit(z)와 같은 위치·정밀도 행렬. */
    fun ledoitWolf(z: List<DoubleArray>): Pair<DoubleArray, Array<DoubleArray>> {
        val n = z.size
        val p = z[0].size
        val loc = mean(z)
        val x = z.map { r -> DoubleArray(p) { r[it] - loc[it] } }
        val emp = Array(p) { DoubleArray(p) }
        for (r in x) for (i in 0 until p) { val xi = r[i]; for (j in 0 until p) emp[i][j] += xi * r[j] }
        for (i in 0 until p) for (j in 0 until p) emp[i][j] /= n
        val traceDiag = DoubleArray(p) { i -> x.sumOf { it[i] * it[i] } / n }
        val mu = traceDiag.sum() / p
        var beta = 0.0
        for (i in 0 until p) for (j in 0 until p) { var s = 0.0; for (r in x) s += r[i] * r[i] * r[j] * r[j]; beta += s }
        var delta = 0.0
        for (i in 0 until p) for (j in 0 until p) { val v = emp[i][j] * n; delta += v * v }
        delta /= n.toDouble() * n
        var b = 1.0 / (p.toDouble() * n) * (beta / n - delta)
        var dd = delta - 2.0 * mu * traceDiag.sum() + p * mu * mu
        dd /= p
        b = minOf(b, dd)
        val shrink = if (b == 0.0) 0.0 else b / dd
        val cov = Array(p) { i -> DoubleArray(p) { j -> (1 - shrink) * emp[i][j] + if (i == j) shrink * mu else 0.0 } }
        return loc to invertSpd(cov)
    }

    /** 대칭 양의 정부호 행렬의 역행렬(촐레스키 분해). */
    fun invertSpd(a: Array<DoubleArray>): Array<DoubleArray> {
        val n = a.size
        val l = Array(n) { DoubleArray(n) }
        for (i in 0 until n) for (j in 0..i) {
            var s = a[i][j]
            for (k in 0 until j) s -= l[i][k] * l[j][k]
            if (i == j) { require(s > 0) { "공분산이 양의 정부호가 아니다" }; l[i][i] = sqrt(s) } else l[i][j] = s / l[j][j]
        }
        // L⁻¹ 후 (L⁻¹)ᵀ L⁻¹
        val li = Array(n) { DoubleArray(n) }
        for (i in 0 until n) {
            li[i][i] = 1.0 / l[i][i]
            for (j in 0 until i) {
                var s = 0.0
                for (k in j until i) s -= l[i][k] * li[k][j]
                li[i][j] = s / l[i][i]
            }
        }
        return Array(n) { i -> DoubleArray(n) { j -> var s = 0.0; for (k in maxOf(i, j) until n) s += li[k][i] * li[k][j]; s } }
    }
}
