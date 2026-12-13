package com.factoryguardian.sound.engine

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.double
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.util.zip.ZipFile
import kotlin.math.abs
import kotlin.math.max

/**
 * Kotlin 엔진이 Python 엔진(sound/export_app_models.py가 저장한 기준값)과 같은 값을 내는지 확인한다.
 * 녹음은 저장소에 없으므로 원본 zip(FG_DATA_SOUND, 기본 <홈>/fg-data/sound)이 없으면 건너뛴다.
 */
class EngineTest {
    private val vectors: JsonObject = Json.parseToJsonElement(
        javaClass.classLoader!!.getResource("engine_vectors.json")!!.readText()
    ).jsonObject
    private val dataRoot = File(System.getProperty("fg.data") ?: "${System.getProperty("user.home")}/fg-data/sound")
    private val assets = File("src/main/assets/engine")

    private fun zipFor(dataset: String) = when (dataset) {
        "compressor" -> File(dataRoot, "air-compressor/raw/AirCompressorDataset.zip")
        else -> File(dataRoot, "dcase2025-task2/raw/dev_$dataset.zip")
    }

    private fun readClip(dataset: String, entry: String): DoubleArray {
        val zf = zipFor(dataset)
        assumeTrue("원본 데이터 없음: $zf", zf.exists())
        ZipFile(zf).use { z ->
            val e = z.entries().asSequence().first { it.name == entry || it.name.endsWith("/$entry") }
            val audio = z.getInputStream(e).use { Wav.read(it) }
            assertEquals(Dsp.FS, audio.sampleRate)
            return audio.samples
        }
    }

    private fun JsonArray.doubles() = map { it.jsonPrimitive.double }.toDoubleArray()

    private val engines = mutableMapOf<String, T2Engine>()
    private fun engine(id: String) = engines.getOrPut(id) { T2Engine.parse(File(assets, "baseline_$id.json").readText()) }

    @Test
    fun resampleMatchesScipy() {
        for (v in vectors["resample"]!!.jsonArray.map { it.jsonObject }) {
            val x = readClip("compressor", v["zip_entry"]!!.jsonPrimitive.content)
            val up = v["up"]!!.jsonPrimitive.int
            val down = v["down"]!!.jsonPrimitive.int
            val step = v["step"]!!.jsonPrimitive.int
            val hi = Dsp.resamplePoly(x, up, down)
            assertEquals(v["len_hi"]!!.jsonPrimitive.int, hi.size)
            val back = Dsp.resamplePoly(hi, down, up)
            assertEquals(v["len_back"]!!.jsonPrimitive.int, back.size)
            val eh = v["hi_samples"]!!.jsonArray.doubles()
            val eb = v["back_samples"]!!.jsonArray.doubles()
            var errH = 0.0; var errB = 0.0
            eh.indices.forEach { errH = max(errH, abs(hi[it * step] - eh[it])) }
            eb.indices.forEach { errB = max(errB, abs(back[it * step] - eb[it])) }
            println("resample $up/$down: 최대 오차 올림 %.2e, 내림 %.2e".format(errH, errB))
            assertTrue(errH < 1e-9 && errB < 1e-9)
        }
    }

    @Test
    fun featuresT2AndCausesMatchPython() {
        val flavor = com.factoryguardian.sound.BuildConfig.FLAVOR
        val forest = ForestClassifier.parse(File("src/$flavor/assets/engine/rf_compressor.json").readText())
        for (c in vectors["clips"]!!.jsonArray.map { it.jsonObject }) {
            val dataset = c["dataset"]!!.jsonPrimitive.content
            val x = readClip(dataset, c["zip_entry"]!!.jsonPrimitive.content)
            val f = Dsp.clipFeatures(x)
            val ef = c["features"]!!.jsonArray.doubles()
            val featErr = f.indices.maxOf { abs(f[it] - ef[it]) }
            val e = engine(c["baseline"]!!.jsonPrimitive.content)
            val t2 = e.t2(f, c["condition"]!!.jsonPrimitive.content)
            val et2 = c["t2"]!!.jsonPrimitive.double
            val rel = abs(t2 - et2) / et2
            // 같은 특징값(Python)을 넣으면 T² 식 자체는 반올림 오차 수준이어야 한다
            val relSame = abs(e.t2(ef, c["condition"]!!.jsonPrimitive.content) - et2) / et2
            println("%-9s %-50s 특징 오차 %.1e  T² %.3f / Python %.3f (상대 %.1e, 같은 특징 %.1e)".format(
                dataset, c["zip_entry"]!!.jsonPrimitive.content.takeLast(50), featErr, t2, et2, rel, relSame))
            assertTrue("특징 오차 $featErr", featErr < 1e-4)
            assertTrue("T² 상대 오차 $rel", rel < 1e-4)
            assertTrue(relSame < 1e-9)
            assertEquals(c["ucl"]!!.jsonPrimitive.double, e.condition(c["condition"]!!.jsonPrimitive.content).ucl, 1e-9)
            val proba = c["rf_proba"]
            if (proba != null && proba !is JsonNull) {
                val ep = proba.jsonArray.doubles()
                val p = forest.predictProba(f)
                val err = p.indices.maxOf { abs(p[it] - ep[it]) }
                assertTrue("원인 확률 오차 $err", err < 1e-5)
            }
        }
    }

    @Test
    fun judgeUsesWindowMedian() {
        val e = engine("compressor_iit")
        val c = vectors["clips"]!!.jsonArray.map { it.jsonObject }.first { it["dataset"]!!.jsonPrimitive.content == "compressor" }
        val x = readClip("compressor", c["zip_entry"]!!.jsonPrimitive.content)
        val j = e.judge(x, "default")
        assertEquals(1, j.windowT2.size) // 3.125초 녹음 = 판정 창 1개
        assertEquals(c["t2"]!!.jsonPrimitive.double, j.t2, j.t2 * 1e-4)
        assertEquals(4, j.bands.size)
    }

    @Test
    fun ledoitWolfInverseIsInverse() {
        // 엔진 정밀도 행렬의 역(공분산)을 다시 뒤집으면 원래 행렬이 나와야 한다
        val e = engine("compressor_iit")
        val p = Array(Dsp.FEATURE_DIM) { e.baseline.precision[it].toDoubleArray() }
        val cov = Enrollment.invertSpd(p)
        val back = Enrollment.invertSpd(cov)
        var err = 0.0
        var big = 0.0
        for (i in p.indices) for (j in p.indices) { err = max(err, abs(back[i][j] - p[i][j])); big = max(big, abs(p[i][j])) }
        assertTrue("역행렬 오차 ${err / big}", err / big < 1e-8)
    }
}
