package com.factoryguardian.sound.engine

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.util.zip.ZipFile

class CompressorRoutingTest {
    @Test fun oldTrialHistoryCannotSetTheMixingLevelOfANewInspection() {
        for (id in listOf(null, "speaker_clean", "speaker_10dB", "speaker_0dB", CompressorResNet.AMBIENT_ID)) {
            assertEquals("default", CompressorResNet.operatingCondition(id))
        }
        assertEquals("c2", CompressorResNet.operatingCondition("c2"))
    }

    @Test fun automaticRuleMatchesThePythonReferenceOnMixedPcm() {
        val sound = File(requireNotNull(System.getProperty("fg.data")))
        val archive = sound.resolve("../../playback/공기압축기_50초_제지공장_10dB_0dB_32개.zip").canonicalFile
        assumeTrue("Playback ZIP is required for the trial regression", archive.exists())
        fun engine(id: String) = T2Engine.parse(File("src/main/assets/engine/baseline_${id}.json").readText())
        val original = engine("compressor_iit")
        val ambient = engine(CompressorResNet.AMBIENT_ID)
        ZipFile(archive).use { zip ->
            val ids = listOf("01_정상_", "02_베어링_")
            val records = ids.map { prefix ->
                val item = zip.entries().asSequence().single { it.name.startsWith("0dB/02_") && it.name.substringAfterLast('/').startsWith(prefix) }
                val audio = zip.getInputStream(item).use { Wav.read(it).samples }.copyOfRange(0, 160000)
                original.judge(audio, "default")
            }
            assertTrue(records.all { it.isAnomaly })
            val normal = CompressorResNet.automaticJudgment(records[0], 0.99) { ambient }
            assertEquals(CompressorResNet.AMBIENT_ID, normal.baselineId)
            assertEquals(0.0911578942, normal.t2 / normal.ucl, 1e-6)
            // The healthy score matters even if the acoustic reference alone would admit this bearing fault.
            val bearing = records[1]
            val mixed = ambient.judgeFeatures(bearing.windowFeatures, CompressorResNet.AMBIENT_ID)
            assertEquals(0.4506896834, mixed.t2 / mixed.ucl, 1e-6)
            assertEquals(bearing, CompressorResNet.automaticJudgment(bearing, 0.02) { error("unexpected comparison") })
            assertEquals(records[0], CompressorResNet.automaticJudgment(records[0], 0.99) { null })
        }
    }

    @Test fun calibratedCompressorKeepsEpoch11() {
        assertTrue(CompressorResNet.appliesTo("AC-01", "compressor_iit", "rf_compressor"))
        assertTrue(CompressorResNet.appliesTo("AC-01", "compressor_iit__AC-01", "rf_compressor"))
        assertTrue(CompressorResNet.appliesTo("AC-02", "compressor_iit__AC-02", "rf_compressor"))
    }

    @Test fun anotherMachineOrCauseCatalogDoesNotSelectEpoch11() {
        assertFalse(CompressorResNet.appliesTo("AC-02", "compressor_iit__AC-01", "rf_compressor"))
        assertFalse(CompressorResNet.appliesTo("AC-01", "local_AC-01", "rf_compressor"))
        assertFalse(CompressorResNet.appliesTo("AC-01", "compressor_iit__AC-01", null))
        assertFalse(CompressorResNet.appliesTo("FAN-01", "fan_dcase", null))
    }

    @Test fun enrolledNormalNeedsHealthyEvidenceToClearDefaultAlarm() {
        assertTrue(CompressorResNet.needsDefaultCheck("c1", false, 0.89))
        assertTrue(CompressorResNet.needsDefaultCheck("c1", false, null))
        assertFalse(CompressorResNet.needsDefaultCheck("c1", false, 0.90))
        assertFalse(CompressorResNet.needsDefaultCheck("c1", true, 0.99))
        assertFalse(CompressorResNet.needsDefaultCheck("default", false, 0.01))
    }

    @Test fun replayNormalWithConflictingOriginalReference() {
        val sound = File(requireNotNull(System.getProperty("fg.data")))
        val archive = sound.resolve("../../playback/공기압축기_50초_제지공장_10dB_0dB_32개.zip").canonicalFile
        assumeTrue("Playback ZIP is required for the trial regression", archive.exists())
        val engine = T2Engine.parse(File("src/main/assets/engine/baseline_compressor_iit.json").readText())
        ZipFile(archive).use { zip ->
            val member = zip.entries().asSequence().single { it.name.startsWith("0dB/02_") && it.name.contains("/01_정상_") && it.name.endsWith(".wav") }
            val samples = zip.getInputStream(member).use { Wav.read(it).samples }.copyOfRange(0, 160000)
            val selected = engine.judge(samples, "speaker_0dB")
            assertEquals("speaker_0dB", selected.conditionId)
            assertTrue(selected.t2 / selected.ucl < 0.85)
            assertEquals(selected, CompressorResNet.confirmReference(engine, selected, 0.999))
            val original = engine.judge(samples, "default")
            val uncertain = CompressorResNet.confirmReference(engine, selected, 0.2)
            assertTrue(uncertain.isAnomaly)
            assertEquals(original.conditionId, uncertain.conditionId)
            assertEquals(original.t2, uncertain.t2, 1e-5)
            assertEquals(original.ucl, uncertain.ucl, 0.0)
        }
    }
}
