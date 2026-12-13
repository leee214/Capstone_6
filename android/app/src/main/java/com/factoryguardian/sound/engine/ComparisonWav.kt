package com.factoryguardian.sound.engine

import java.io.DataInputStream
import java.io.InputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** Read at most ten seconds; long exhibition recordings need no temporary copy. */
object ComparisonWav {
    fun read(input: InputStream): Wav.Audio {
        val stream = DataInputStream(input.buffered())
        fun bytes(n: Int) = ByteArray(n).also { stream.readFully(it) }
        fun tag() = String(bytes(4), Charsets.US_ASCII)
        fun little(b: ByteArray) = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN)
        require(tag() == "RIFF") { "PCM WAV 파일을 선택하세요." }
        bytes(4)
        require(tag() == "WAVE") { "PCM WAV 파일을 선택하세요." }
        var channels = 0
        var rate = 0
        var headerBytes = 0L
        while (headerBytes < 4 * 1024 * 1024) {
            val id = tag()
            val size = little(bytes(4)).int.toLong() and 0xffffffffL
            headerBytes += 8
            if (id == "data") {
                require(rate > 0 && channels > 0) { "WAV 형식 정보가 없습니다." }
                val frames = minOf((size / (channels * 2)), rate * 10L).toInt()
                require(frames * 16000L >= rate * 50000L) { "3.125초 이상의 WAV가 필요합니다." }
                val data = little(bytes(frames * channels * 2))
                val samples = DoubleArray(frames) {
                    var sum = 0
                    repeat(channels) { sum += data.short.toInt() }
                    sum / (32768.0 * channels)
                }
                require(samples.any { it != samples[0] }) { "무음 또는 일정한 신호입니다." }
                return Wav.Audio(samples, rate)
            }
            require(size + headerBytes <= 4 * 1024 * 1024) { "WAV 헤더가 너무 큽니다." }
            val meta = bytes(size.toInt())
            if (id == "fmt ") {
                require(meta.size >= 16)
                val fmt = little(meta)
                require(fmt.short.toInt() == 1) { "16비트 PCM WAV를 선택하세요." }
                channels = fmt.short.toInt()
                rate = fmt.int
                require(channels in 1..2 && rate in listOf(8000,16000,22050,24000,32000,44100,48000,88200,96000)
                    && fmt.getShort(12).toInt() == channels * 2 && fmt.getShort(14).toInt() == 16) {
                    "지원하는 모노 또는 스테레오 16비트 PCM WAV를 선택하세요."
                }
            }
            if (size % 2 == 1L) bytes(1)
            headerBytes += size + size % 2
        }
        error("WAV 오디오를 찾지 못했습니다.")
    }
}
