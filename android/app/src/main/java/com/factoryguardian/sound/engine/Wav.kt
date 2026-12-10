package com.factoryguardian.sound.engine

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.roundToInt

/** 16비트 PCM WAV 읽기·쓰기. 값 범위는 −1~1(Python 엔진과 같이 32768로 나눈다). */
object Wav {
    data class Audio(val samples: DoubleArray, val sampleRate: Int)

    fun write(file: File, samples: DoubleArray, sampleRate: Int) {
        val data = ByteBuffer.allocate(samples.size * 2).order(ByteOrder.LITTLE_ENDIAN)
        samples.forEach { data.putShort((it * 32768.0).roundToInt().coerceIn(-32768, 32767).toShort()) }
        val header = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN).apply {
            put("RIFF".toByteArray()); putInt(36 + samples.size * 2); put("WAVE".toByteArray())
            put("fmt ".toByteArray()); putInt(16); putShort(1); putShort(1); putInt(sampleRate); putInt(sampleRate * 2)
            putShort(2); putShort(16)
            put("data".toByteArray()); putInt(samples.size * 2)
        }
        file.outputStream().use { it.write(header.array()); it.write(data.array()) }
    }

    fun read(file: File): Audio = file.inputStream().use { read(it) }

    /** 모노 16비트 PCM만 읽는다(앱 녹음과 공개 데이터 형식). 다채널이면 평균해 모노로 만든다. */
    fun read(input: InputStream): Audio {
        val bytes = ByteArrayOutputStream().also { input.copyTo(it) }.toByteArray()
        val b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
        require(String(bytes, 0, 4) == "RIFF" && String(bytes, 8, 4) == "WAVE") { "WAV 파일이 아니다" }
        var pos = 12
        var channels = 1
        var rate = 0
        var bits = 16
        while (pos + 8 <= bytes.size) {
            val id = String(bytes, pos, 4)
            val size = b.getInt(pos + 4)
            val body = pos + 8
            when (id) {
                "fmt " -> {
                    require(b.getShort(body).toInt() == 1) { "PCM WAV만 지원한다" }
                    channels = b.getShort(body + 2).toInt()
                    rate = b.getInt(body + 4)
                    bits = b.getShort(body + 14).toInt()
                }
                "data" -> {
                    require(bits == 16) { "16비트 WAV만 지원한다" }
                    val frames = minOf(size, bytes.size - body) / (2 * channels)
                    val out = DoubleArray(frames) { f ->
                        var s = 0.0
                        for (c in 0 until channels) s += b.getShort(body + (f * channels + c) * 2) / 32768.0
                        s / channels
                    }
                    return Audio(out, rate)
                }
            }
            pos = body + size + (size and 1)
        }
        error("WAV data 청크가 없다")
    }
}
