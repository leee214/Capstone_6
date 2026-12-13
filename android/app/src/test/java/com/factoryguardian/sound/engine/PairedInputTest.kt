package com.factoryguardian.sound.engine

import java.io.File
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class PairedInputTest {
    @Test fun longWavUsesFirstTenSecondsAndShortWavIsRejected() {
        val tmp=File.createTempFile("comparison-input", ".wav")
        try {
            val x=DoubleArray(12*16000) { (it%256-128)/32768.0 }
            Wav.write(tmp,x,16000)
            val p=tmp.inputStream().use { ComparisonWav.read(it) }
            assertArrayEquals(x.copyOf(160000),p.samples,0.0)
            Wav.write(tmp,x.copyOf(49999),16000)
            assertThrows(IllegalArgumentException::class.java) { tmp.inputStream().use { ComparisonWav.read(it) } }
        } finally { tmp.delete() }
    }
}
