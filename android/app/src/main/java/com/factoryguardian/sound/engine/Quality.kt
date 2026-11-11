package com.factoryguardian.sound.engine

import kotlin.math.abs
import kotlin.math.max

/** 녹음 품질 검사 한 항목. */
data class QualityItem(val key: String, val name: String, val value: String, val passed: Boolean, val guide: String)

data class QualityReport(val items: List<QualityItem>) {
    val passed: Boolean get() = items.all { it.passed }
    /** 0~100: 통과 항목 비율과 여유(소리 크기·클리핑)를 반영한 표시용 점수. */
    val score: Int get() = (items.count { it.passed } * 100 / items.size.coerceAtLeast(1))
}

/**
 * 판정 전 녹음 품질 검사(설계값). 하나라도 실패하면 판정하지 않고 재녹음을 안내한다.
 * - 길이: 요청 길이의 95% 이상(10초 녹음이면 9.5초)
 * - 소리 크기: RMS −45 dBFS 이상
 * - 클리핑: |x| ≥ 0.99 표본 비율 0.1% 미만
 * - 끊김·무음: 20 ms 구간 RMS가 −60 dBFS 미만인 구간이 0.2초 이상 이어지지 않음
 * - 흔들림: 본 녹음과 예비 구간(녹음 직전 2초)의 음량 차이 6 dB 이내(휴대폰을 움직이거나 위치가 바뀌면 커진다)
 */
object QualityChecker {
    const val MIN_RMS_DBFS = -45.0
    const val CLIP_LEVEL = 0.99
    const val MAX_CLIP_RATIO = 0.001
    const val SILENCE_DBFS = -60.0
    const val MAX_SILENCE_S = 0.2
    const val MAX_LEVEL_SHIFT_DB = 6.0

    fun check(
        signal: DoubleArray,
        sampleRate: Int,
        requestedSeconds: Double,
        preRoll: DoubleArray?,
        sourceLabel: String,
        sourceUnprocessed: Boolean,
        checkLength: Boolean = true,
    ): QualityReport {
        val items = mutableListOf<QualityItem>()
        val seconds = signal.size.toDouble() / sampleRate
        if (checkLength) {
            items += QualityItem("length", "녹음 길이", "%.1f초".format(seconds), seconds >= requestedSeconds * 0.95,
                "${requestedSeconds.toInt()}초를 채워 녹음합니다")
        }
        val level = Dsp.dbfs(Dsp.rms(signal))
        items += QualityItem("level", "소리 크기", "%.0f dBFS".format(level), level >= MIN_RMS_DBFS,
            "녹음 위치 표시에 휴대폰을 더 가까이 둡니다")
        val clipped = signal.count { abs(it) >= CLIP_LEVEL }.toDouble() / max(1, signal.size)
        items += QualityItem("clip", "소리 찢어짐(클리핑)", "%.2f%%".format(clipped * 100), clipped < MAX_CLIP_RATIO,
            "케이스나 손이 설비에 닿지 않게 하고 조금 떨어져 녹음합니다")
        val gap = longestSilence(signal, sampleRate)
        items += QualityItem("gap", "끊김·무음 구간", if (gap < 0.02) "없음" else "%.1f초".format(gap), gap < MAX_SILENCE_S,
            "녹음 중 마이크(휴대폰 아래쪽)를 손으로 가리지 않습니다")
        if (preRoll != null && preRoll.isNotEmpty()) {
            val pre = Dsp.dbfs(Dsp.rms(preRoll))
            val shift = level - pre
            items += QualityItem("stable", "녹음 중 흔들림", "%+.1f dB".format(shift), abs(shift) <= MAX_LEVEL_SHIFT_DB,
                "녹음이 끝날 때까지 휴대폰을 같은 위치에 고정합니다")
        }
        items += QualityItem("source", "원본 녹음", sourceLabel, true,
            if (sourceUnprocessed) "통화용 소음 제거·자동 음량이 없는 원본 소리입니다" else "이 기기는 원본(UNPROCESSED) 녹음을 지원하지 않아 음성 인식용 소스를 씁니다")
        return QualityReport(items)
    }

    /** 가장 긴 무음 구간 길이(초). */
    fun longestSilence(x: DoubleArray, sampleRate: Int): Double {
        val frame = sampleRate / 50
        var run = 0
        var best = 0
        var i = 0
        while (i + frame <= x.size) {
            if (Dsp.dbfs(Dsp.rms(x, i, i + frame)) < SILENCE_DBFS) { run++; best = max(best, run) } else run = 0
            i += frame
        }
        return best * frame.toDouble() / sampleRate
    }
}
