package com.factoryguardian.sound.engine

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * 진단 엔진의 신호 처리. Python 엔진(sound/features.py, scipy)과 같은 계산을 한다.
 * - STFT: scipy.signal.stft(nperseg=1024, noverlap=512, window='hann', boundary=None, padded=True), scaling='spectrum'
 * - 로그 멜: HTK 멜 눈금 삼각형 필터 64개(0~8 kHz), log(멜 에너지 + 1e-10)
 * - 리샘플링: scipy.signal.resample_poly(x, up, down)와 같은 Kaiser(β=5) FIR·지연 보정
 */
object Dsp {
    const val FS = 16000
    const val N_FFT = 1024
    const val HOP = 512
    const val N_MELS = 64
    const val FEATURE_DIM = N_MELS * 2 + 1

    /** scipy get_window('hann', N): 주기형 Hann 창. */
    val hann: DoubleArray = DoubleArray(N_FFT) { 0.5 - 0.5 * cos(2.0 * PI * it / N_FFT) }
    private val hannSum = hann.sum()

    fun hzToMel(f: Double) = 2595.0 * kotlin.math.log10(1.0 + f / 700.0)
    fun melToHz(m: Double) = 700.0 * (Math.pow(10.0, m / 2595.0) - 1.0)

    /** 멜 필터 경계 주파수(n_mels + 2개). i번째 필터의 중심은 edges[i + 1]. */
    val melEdges: DoubleArray = run {
        val lo = hzToMel(0.0)
        val hi = hzToMel(FS / 2.0)
        DoubleArray(N_MELS + 2) { melToHz(lo + (hi - lo) * it / (N_MELS + 1)) }
    }

    /** 멜 필터 묶음 (n_mels × n_fft/2+1). */
    val melBank: Array<DoubleArray> = run {
        val nBins = N_FFT / 2 + 1
        val freqs = DoubleArray(nBins) { FS / 2.0 * it / (nBins - 1) }
        Array(N_MELS) { i ->
            val lo = melEdges[i]; val mid = melEdges[i + 1]; val hi = melEdges[i + 2]
            DoubleArray(nBins) { k ->
                val up = (freqs[k] - lo) / (mid - lo)
                val down = (hi - freqs[k]) / (hi - mid)
                max(0.0, minOf(up, down))
            }
        }
    }

    /** 각 멜 필터가 0이 아닌 FFT 칸 범위(계산을 줄이기 위함). */
    private val melRange: Array<IntRange> = Array(N_MELS) { i ->
        val row = melBank[i]
        val first = row.indexOfFirst { it > 0.0 }.coerceAtLeast(0)
        val last = row.indexOfLast { it > 0.0 }.coerceAtLeast(first)
        first..last
    }

    private val fft = Fft(N_FFT)

    /** 프레임 수: padded=True이면 끝을 0으로 채워 정수 개의 프레임을 만든다. */
    fun frameCount(n: Int): Int {
        if (n < N_FFT) return 1
        val nAdd = Math.floorMod(-(n - N_FFT), HOP) % N_FFT
        return (n + nAdd - N_FFT) / HOP + 1
    }

    /** 로그 멜 스펙트로그램 [프레임][멜 대역]. */
    fun logMel(x: DoubleArray): Array<DoubleArray> {
        val frames = frameCount(x.size)
        val re = DoubleArray(N_FFT)
        val im = DoubleArray(N_FFT)
        val power = DoubleArray(N_FFT / 2 + 1)
        val scale = 1.0 / hannSum
        return Array(frames) { t ->
            val start = t * HOP
            for (n in 0 until N_FFT) {
                val idx = start + n
                re[n] = if (idx < x.size) x[idx] * hann[n] else 0.0
                im[n] = 0.0
            }
            fft.transform(re, im)
            for (k in power.indices) {
                val r = re[k] * scale
                val i = im[k] * scale
                power[k] = r * r + i * i
            }
            DoubleArray(N_MELS) { b ->
                var e = 0.0
                val row = melBank[b]
                for (k in melRange[b]) e += row[k] * power[k]
                ln(e + 1e-10)
            }
        }
    }

    /** 녹음 단위 특징 129차원: 멜 대역별 시간 평균(64) + 표준편차(64) + 로그 RMS(1). */
    fun clipFeatures(x: DoubleArray): DoubleArray {
        val m = logMel(x)
        val t = m.size
        val out = DoubleArray(FEATURE_DIM)
        for (b in 0 until N_MELS) {
            var s = 0.0
            for (f in 0 until t) s += m[f][b]
            val mean = s / t
            var v = 0.0
            for (f in 0 until t) { val d = m[f][b] - mean; v += d * d }
            out[b] = mean
            out[N_MELS + b] = sqrt(v / t)
        }
        var e = 0.0
        for (v in x) e += v * v
        out[FEATURE_DIM - 1] = ln(sqrt(e / x.size) + 1e-10)
        return out
    }

    // ───────────── 리샘플링(scipy.signal.resample_poly) ─────────────

    private fun gcd(a: Int, b: Int): Int = if (b == 0) a else gcd(b, a % b)

    /** 0차 제1종 수정 베셀 함수(급수). Kaiser 창에 쓴다. */
    fun besselI0(x: Double): Double {
        var sum = 1.0
        var term = 1.0
        val q = x * x / 4.0
        var k = 1
        while (k < 500) {
            term *= q / (k.toDouble() * k)
            sum += term
            if (term < sum * 1e-17) break
            k++
        }
        return sum
    }

    /** scipy get_window(('kaiser', beta), n, fftbins=False): 대칭형 Kaiser 창. */
    fun kaiser(n: Int, beta: Double): DoubleArray {
        if (n == 1) return doubleArrayOf(1.0)
        val denom = besselI0(beta)
        return DoubleArray(n) {
            val r = 2.0 * it / (n - 1) - 1.0
            besselI0(beta * sqrt(max(0.0, 1.0 - r * r))) / denom
        }
    }

    private fun sinc(x: Double) = if (x == 0.0) 1.0 else sin(PI * x) / (PI * x)

    /** scipy firwin(numtaps, cutoff, window=('kaiser', beta)): 저역통과, DC 이득 1로 정규화. cutoff는 나이퀴스트 대비 비율. */
    fun firwin(numTaps: Int, cutoff: Double, beta: Double = 5.0): DoubleArray {
        val alpha = 0.5 * (numTaps - 1)
        val win = kaiser(numTaps, beta)
        val h = DoubleArray(numTaps) { val m = it - alpha; cutoff * sinc(cutoff * m) * win[it] }
        val s = h.sum()
        for (i in h.indices) h[i] /= s
        return h
    }

    /** 다상 리샘플링 필터 설계 결과(같은 비율이면 재사용한다). */
    class PolyFilter(val up: Int, val down: Int, val h: DoubleArray, val halfLen: Int)

    fun polyFilter(upIn: Int, downIn: Int): PolyFilter {
        val g = gcd(upIn, downIn)
        val up = upIn / g
        val down = downIn / g
        val maxRate = max(up, down)
        val halfLen = 10 * maxRate
        val h = firwin(2 * halfLen + 1, 1.0 / maxRate)
        for (i in h.indices) h[i] *= up
        return PolyFilter(up, down, h, halfLen)
    }

    private fun upfirdnLen(nH: Int, nIn: Int, up: Int, down: Int): Int {
        val nPadded = (nIn - 1) * up + nH
        return nPadded / down + if (nPadded % down != 0) 1 else 0
    }

    /** scipy.signal.resample_poly(x, up, down)와 같은 결과. */
    fun resamplePoly(x: DoubleArray, upIn: Int, downIn: Int, filter: PolyFilter = polyFilter(upIn, downIn)): DoubleArray {
        val up = filter.up
        val down = filter.down
        if (up == 1 && down == 1) return x.copyOf()
        val nIn = x.size
        val nOutRaw = nIn.toLong() * up
        val nOut = (nOutRaw / down + if (nOutRaw % down != 0L) 1 else 0).toInt()
        val nPrePad = down - filter.halfLen % down
        var nPostPad = 0
        val nPreRemove = (filter.halfLen + nPrePad) / down
        while (upfirdnLen(filter.h.size + nPrePad + nPostPad, nIn, up, down) < nOut + nPreRemove) nPostPad++
        val h = DoubleArray(nPrePad + filter.h.size + nPostPad)
        System.arraycopy(filter.h, 0, h, nPrePad, filter.h.size)
        val y = DoubleArray(nOut)
        val maxN = (nIn - 1).toLong() * up
        for (k in 0 until nOut) {
            val n = (nPreRemove + k).toLong() * down // 업샘플 축 위치
            var j = (n % up).toInt() // h 인덱스: n - j가 up의 배수여야 한다
            var acc = 0.0
            while (j < h.size) {
                val pos = n - j
                if (pos < 0) break
                if (pos <= maxN) acc += h[j] * x[(pos / up).toInt()]
                j += up
            }
            y[k] = acc
        }
        return y
    }

    /** 데시벨 표시용. */
    fun dbfs(rms: Double) = if (rms <= 1e-12) -120.0 else 20.0 * kotlin.math.log10(rms)

    fun rms(x: DoubleArray, from: Int = 0, to: Int = x.size): Double {
        var e = 0.0
        for (i in from until to) e += x[i] * x[i]
        return sqrt(e / max(1, to - from))
    }

    fun absMax(x: DoubleArray) = x.maxOfOrNull { abs(it) } ?: 0.0
}

/** 반복형 기수-2 복소 FFT(제자리 변환). */
class Fft(private val n: Int) {
    private val levels = Integer.numberOfTrailingZeros(n)
    private val cosT = DoubleArray(n / 2) { cos(2.0 * PI * it / n) }
    private val sinT = DoubleArray(n / 2) { sin(2.0 * PI * it / n) }
    private val rev = IntArray(n) { Integer.reverse(it) ushr (32 - levels) }

    init {
        require(n > 1 && n and (n - 1) == 0) { "FFT 길이는 2의 거듭제곱이어야 한다: $n" }
    }

    fun transform(re: DoubleArray, im: DoubleArray) {
        for (i in 0 until n) {
            val j = rev[i]
            if (j > i) {
                var t = re[i]; re[i] = re[j]; re[j] = t
                t = im[i]; im[i] = im[j]; im[j] = t
            }
        }
        var size = 2
        while (size <= n) {
            val half = size / 2
            val step = n / size
            var i = 0
            while (i < n) {
                var k = 0
                for (j in i until i + half) {
                    val l = j + half
                    val tr = re[l] * cosT[k] + im[l] * sinT[k]
                    val ti = -re[l] * sinT[k] + im[l] * cosT[k]
                    re[l] = re[j] - tr
                    im[l] = im[j] - ti
                    re[j] += tr
                    im[j] += ti
                    k += step
                }
                i += size
            }
            size *= 2
        }
    }
}
