package com.factoryguardian.sound.engine

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.util.zip.ZipFile
import kotlin.math.abs
import kotlin.math.max

/**
 * 휴대폰 등록(정상 기준 만들기)이 실험의 Python 기준과 같은 값을 내는지 확인한다.
 * - 새 설비: 공기압축기 정상 학습 녹음(상태별 번호 앞 70% = 157개)으로 buildBaseline → 기준 파일의 표준화·중심·정밀도 행렬과 같아야 한다
 * - 운전 조건 추가: DCASE 팬 새 조건 정상 10개로 registerCondition → 기준 파일의 새 조건 중심·관리한계(1250.098)와 같아야 한다
 */
class EnrollmentTest {
    private val dataRoot = File(System.getProperty("fg.data") ?: "${System.getProperty("user.home")}/fg-data/sound")
    private val assets = File("src/main/assets/engine")

    private fun clips(zip: File, filter: (String) -> Boolean): List<Pair<String, DoubleArray>> {
        assumeTrue("원본 데이터 없음: $zip", zip.exists())
        ZipFile(zip).use { z ->
            return z.entries().asSequence().filter { it.name.endsWith(".wav") && filter(it.name) }
                .map { e -> e.name to z.getInputStream(e).use { Wav.read(it).samples } }.toList()
        }
    }

    private fun maxRel(a: List<Double>, b: List<Double>): Double {
        val scale = b.maxOf { abs(it) }.coerceAtLeast(1e-12)
        return a.indices.maxOf { abs(a[it] - b[it]) } / scale
    }

    @Test
    fun newMachineBaselineMatchesPython() {
        val zip = File(dataRoot, "air-compressor/raw/AirCompressorDataset.zip")
        val healthy = clips(zip) { it.contains("/Healthy/") }
            .sortedBy { it.first.substringAfter("Reading").substringBefore(".wav").toInt() }
        val train = healthy.take((healthy.size * 0.7).toInt()) // run_experiments.block_split와 같은 앞 70%
        assertEquals(157, train.size)
        val feats = train.map { Dsp.clipFeatures(it.second) }
        val (file, _) = Enrollment.buildBaseline("t", "t", "default", "t", 50000, feats)
        val ref = T2Engine.parse(File(assets, "baseline_compressor_iit.json").readText()).baseline
        val eMean = maxRel(file.feature_mean, ref.feature_mean)
        val eScale = maxRel(file.feature_scale, ref.feature_scale)
        val eCenter = file.conditions[0].center.indices.maxOf { abs(file.conditions[0].center[it] - ref.conditions[0].center[it]) }
        var eP = 0.0
        var big = 0.0
        for (i in ref.precision.indices) for (j in ref.precision.indices) {
            eP = max(eP, abs(file.precision[i][j] - ref.precision[i][j])); big = max(big, abs(ref.precision[i][j]))
        }
        println("새 설비 기준: 평균 %.1e, 표준편차 %.1e, 중심 %.1e, 정밀도 행렬 상대 %.1e".format(eMean, eScale, eCenter, eP / big))
        assertTrue(eMean < 1e-5 && eScale < 1e-4)
        assertTrue(eCenter < 1e-4)
        assertTrue("정밀도 행렬 오차 ${eP / big}", eP / big < 1e-3)
    }

    /**
     * 새 설비 관리한계: 정상 학습 녹음 번호 1~20(3.125초)으로 각 녹음을 빼고 표준화·Ledoit-Wolf·중심을 다시 구한 T²의 최댓값.
     * Python(scikit-learn StandardScaler + LedoitWolf) 값 331.783627과 같아야 한다.
     */
    @Test
    fun newMachineControlLimitMatchesPython() {
        val zip = File(dataRoot, "air-compressor/raw/AirCompressorDataset.zip")
        val first20 = clips(zip) { it.contains("/Healthy/") }
            .sortedBy { it.first.substringAfter("Reading").substringBefore(".wav").toInt() }.take(20)
        val (file, loo) = Enrollment.buildBaseline("t", "t", "default", "t", 50000, first20.map { Dsp.clipFeatures(it.second) })
        println("새 설비 관리한계: %.6f / Python 331.783627, 중앙값 %.3f / Python 182.385361".format(file.conditions[0].ucl, loo.sorted().let { (it[9] + it[10]) / 2 }))
        assertEquals(331.783627, file.conditions[0].ucl, 331.783627 * 1e-4)
    }

    @Test
    fun conditionRegistrationMatchesPython() {
        val zip = File(dataRoot, "dcase2025-task2/raw/dev_fan.zip")
        val tgt = clips(zip) { it.contains("/train/") && it.substringAfterLast('/').startsWith("section_00_target_train") }
        assertEquals(10, tgt.size)
        val engine = T2Engine.parse(File(assets, "baseline_fan_dcase.json").readText())
        val ref = engine.condition("target")
        val p = Enrollment.registerConditionGrouped(engine, "target", "새 조건", tgt.map { listOf(Dsp.clipFeatures(it.second)) })
        val p1 = Enrollment.registerCondition(engine, "target", "새 조건", tgt.map { Dsp.clipFeatures(it.second) })
        val eCenter = p.condition.center.indices.maxOf { abs(p.condition.center[it] - ref.center[it]) }
        println("조건 추가: UCL %.3f / Python %.3f, 중심 오차 %.1e".format(p.condition.ucl, ref.ucl, eCenter))
        assertEquals(ref.ucl, p.condition.ucl, ref.ucl * 1e-4)
        assertEquals(p1.condition.ucl, p.condition.ucl, 1e-9) // 창이 1개면 두 함수가 같다
        assertTrue(eCenter < 1e-4)
    }
}
