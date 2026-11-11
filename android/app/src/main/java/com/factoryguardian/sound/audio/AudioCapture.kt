package com.factoryguardian.sound.audio

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.MediaRecorder
import com.factoryguardian.sound.engine.Dsp
import com.factoryguardian.sound.engine.Fft
import com.factoryguardian.sound.engine.Wav
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton
import kotlin.coroutines.coroutineContext
import kotlin.math.abs
import kotlin.math.log10
import kotlin.math.sqrt

/**
 * 점검 녹음. AudioRecord로 원본(UNPROCESSED, 미지원이면 VOICE_RECOGNITION) PCM을 48 kHz(안 되면 44.1 kHz)로 받고,
 * 끝난 뒤 resample_poly와 같은 필터로 16 kHz로 바꾼다. 기기 OS 리샘플러마다 다른 처리를 피하려고 변환은 앱에서 한다.
 * 녹음 직전 예비 구간(기본 2초)은 판정에 쓰지 않고 흔들림 검사의 기준으로만 쓴다.
 */
@Singleton
class AudioCapture @Inject constructor(@ApplicationContext private val context: Context) {

    enum class Phase { PREPARING, RECORDING, PROCESSING }

    data class Live(
        val phase: Phase,
        val elapsedS: Float,
        val totalS: Float,
        val levelDbfs: Double,
        /** 0~8 kHz를 48칸으로 나눈 스펙트럼(0~1). 화면 스펙트로그램 한 열. */
        val column: FloatArray?,
        val clipping: Boolean,
        val silent: Boolean,
    )

    data class Result(
        val signal: DoubleArray,
        val preRoll: DoubleArray,
        val captureRate: Int,
        val sourceLabel: String,
        val unprocessed: Boolean,
    )

    class CaptureException(message: String) : Exception(message)

    /** 이 기기가 원본(UNPROCESSED) 녹음 소스를 지원하는가(Android 7.0+ AudioManager 속성). */
    fun supportsUnprocessed(): Boolean {
        val am = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
        return am.getProperty(AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED) == "true"
    }

    @SuppressLint("MissingPermission") // 호출하는 화면이 RECORD_AUDIO 권한을 먼저 받는다
    suspend fun record(seconds: Double = 10.0, preRollSeconds: Double = 2.0, onLive: (Live) -> Unit): Result = withContext(Dispatchers.Default) {
        com.factoryguardian.sound.data.DemoFeed.micWav?.let { return@withContext recordFromFile(java.io.File(it), seconds, preRollSeconds, onLive) }
        val unprocessed = supportsUnprocessed()
        val source = if (unprocessed) MediaRecorder.AudioSource.UNPROCESSED else MediaRecorder.AudioSource.VOICE_RECOGNITION
        var record: AudioRecord? = null
        var rate = 0
        for (r in intArrayOf(48000, 44100)) {
            val min = AudioRecord.getMinBufferSize(r, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            if (min <= 0) continue
            val ar = AudioRecord(source, r, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(min * 2, r / 5 * 2))
            if (ar.state == AudioRecord.STATE_INITIALIZED) { record = ar; rate = r; break }
            ar.release()
        }
        val ar = record ?: throw CaptureException("마이크를 열 수 없습니다. 다른 앱이 마이크를 쓰고 있는지 확인하세요.")
        val preN = (preRollSeconds * rate).toInt()
        val mainN = (seconds * rate).toInt()
        val total = ShortArray(preN + mainN)
        val chunk = ShortArray(rate / 50) // 20 ms
        val fftN = 1024
        val fft = Fft(fftN)
        val re = DoubleArray(fftN)
        val im = DoubleArray(fftN)
        var filled = 0
        var lastLive = 0
        try {
            ar.startRecording()
            if (ar.recordingState != AudioRecord.RECORDSTATE_RECORDING) throw CaptureException("녹음을 시작하지 못했습니다.")
            while (filled < total.size) {
                coroutineContext.ensureActive()
                val want = minOf(chunk.size, total.size - filled)
                val n = ar.read(chunk, 0, want)
                if (n < 0) throw CaptureException("녹음 중 오류가 났습니다(코드 $n).")
                System.arraycopy(chunk, 0, total, filled, n)
                filled += n
                if (filled - lastLive >= rate / 12 || filled == total.size) { // 약 83 ms마다 화면 갱신
                    lastLive = filled
                    val from = maxOf(0, filled - rate / 12)
                    var e = 0.0
                    var clip = false
                    for (i in from until filled) {
                        val v = total[i] / 32768.0
                        e += v * v
                        if (abs(v) >= 0.99) clip = true
                    }
                    val level = Dsp.dbfs(sqrt(e / maxOf(1, filled - from)))
                    val column = if (filled >= fftN) {
                        for (k in 0 until fftN) { re[k] = total[filled - fftN + k] / 32768.0 * Dsp.hann[k]; im[k] = 0.0 }
                        fft.transform(re, im)
                        val maxBin = (8000.0 / rate * fftN).toInt()
                        FloatArray(48) { row ->
                            val b0 = 1 + row * maxBin / 48
                            val b1 = maxOf(b0 + 1, 1 + (row + 1) * maxBin / 48)
                            var p = 0.0
                            for (b in b0 until b1) p += re[b] * re[b] + im[b] * im[b]
                            val db = 10 * log10(p / (b1 - b0) / (fftN * fftN / 4.0) + 1e-14)
                            ((db + 100) / 80).toFloat().coerceIn(0f, 1f)
                        }
                    } else null
                    val recording = filled > preN
                    onLive(
                        Live(
                            phase = if (recording) Phase.RECORDING else Phase.PREPARING,
                            elapsedS = (maxOf(0, filled - preN).toDouble() / rate).toFloat(),
                            totalS = seconds.toFloat(), levelDbfs = level, column = column, clipping = clip,
                            silent = level < -60.0,
                        )
                    )
                }
            }
        } finally {
            runCatching { ar.stop() }
            ar.release()
        }
        onLive(Live(Phase.PROCESSING, seconds.toFloat(), seconds.toFloat(), -120.0, null, false, false))
        val x = DoubleArray(total.size) { total[it] / 32768.0 }
        val y = if (rate == 48000) Dsp.resamplePoly(x, 1, 3) else Dsp.resamplePoly(x, 160, 441)
        val pre16 = (preRollSeconds * Dsp.FS).toInt().coerceAtMost(y.size)
        Result(
            signal = y.copyOfRange(pre16, y.size),
            preRoll = y.copyOfRange(0, pre16),
            captureRate = rate,
            sourceLabel = (if (unprocessed) "UNPROCESSED" else "VOICE_RECOGNITION") + " · ${rate / 1000.0} kHz",
            unprocessed = unprocessed,
        )
    }

    /** 디버그 시연: WAV(16 kHz)를 실시간 속도로 흘려 넣어 마이크처럼 쓴다. 짧으면 처음부터 다시 이어 붙인다. */
    private suspend fun recordFromFile(file: java.io.File, seconds: Double, preRollSeconds: Double, onLive: (Live) -> Unit): Result {
        val a = Wav.read(file)
        val rate = Dsp.FS
        val src = if (a.sampleRate == rate) a.samples else Dsp.resamplePoly(a.samples, rate, a.sampleRate)
        val preN = (preRollSeconds * rate).toInt()
        val total = DoubleArray(preN + (seconds * rate).toInt()) { src[it % src.size] }
        val fftN = 1024
        val fft = Fft(fftN)
        val re = DoubleArray(fftN)
        val im = DoubleArray(fftN)
        val step = rate / 12
        var filled = 0
        while (filled < total.size) {
            coroutineContext.ensureActive()
            filled = minOf(total.size, filled + step)
            kotlinx.coroutines.delay(1000L / 12)
            var e = 0.0
            for (i in maxOf(0, filled - step) until filled) e += total[i] * total[i]
            val level = Dsp.dbfs(sqrt(e / step))
            val column = if (filled >= fftN) {
                for (k in 0 until fftN) { re[k] = total[filled - fftN + k] * Dsp.hann[k]; im[k] = 0.0 }
                fft.transform(re, im)
                val maxBin = fftN / 2
                FloatArray(48) { row ->
                    val b0 = 1 + row * maxBin / 48
                    val b1 = maxOf(b0 + 1, 1 + (row + 1) * maxBin / 48)
                    var p = 0.0
                    for (b in b0 until b1) p += re[b] * re[b] + im[b] * im[b]
                    val db = 10 * log10(p / (b1 - b0) / (fftN * fftN / 4.0) + 1e-14)
                    ((db + 100) / 80).toFloat().coerceIn(0f, 1f)
                }
            } else null
            val recording = filled > preN
            onLive(Live(if (recording) Phase.RECORDING else Phase.PREPARING, (maxOf(0, filled - preN).toDouble() / rate).toFloat(),
                seconds.toFloat(), level, column, false, level < -60.0))
        }
        onLive(Live(Phase.PROCESSING, seconds.toFloat(), seconds.toFloat(), -120.0, null, false, false))
        return Result(signal = total.copyOfRange(preN, total.size), preRoll = total.copyOfRange(0, preN), captureRate = rate,
            sourceLabel = "시연 입력 · ${file.name}", unprocessed = false)
    }
}
