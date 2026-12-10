package com.factoryguardian.sound.camera

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.random.Random

/** 위치 맞추기 정합: 같은 장면을 옮기면 이동량을 찾고 일치도가 높아야 하며, 다른 장면이면 낮아야 한다(알고리즘 확인용 무늬). */
class AlignerTest {
    private val n = Aligner.N

    /** 크기가 제각각인 밝기 사각형을 겹친 무늬(장면 대용). */
    private fun scene(seed: Int, size: Int = 96): Array<DoubleArray> {
        val r = Random(seed)
        val img = Array(size) { DoubleArray(size) { 0.5 } }
        repeat(40) {
            val x = r.nextInt(size); val y = r.nextInt(size); val w = 4 + r.nextInt(20); val h = 4 + r.nextInt(20); val v = r.nextDouble()
            for (yy in y until minOf(size, y + h)) for (xx in x until minOf(size, x + w)) img[yy][xx] = v
        }
        return img
    }

    private fun crop(img: Array<DoubleArray>, ox: Int, oy: Int) = DoubleArray(n * n) { img[oy + it / n][ox + it % n] }

    @Test
    fun findsShiftAndScoresSameSceneHigh() {
        val img = scene(1)
        val ref = Aligner.prepare(crop(img, 16, 16))
        val moved = Aligner.prepare(crop(img, 21, 13)) // 등록 사진의 x 위치 = 카메라 화면의 x − 5, y + 3
        val (score, dx, dy) = Aligner.compare(ref, moved)
        println("같은 장면(어긋남): 일치도 %.2f, dx %.0f, dy %.0f (화소)".format(score, dx * n, dy * n))
        assertEquals(5f, dx * n, 0.01f)
        assertEquals(-3f, dy * n, 0.01f)
        assertTrue(score > 0.7f)
        val (same, _, _) = Aligner.compare(ref, ref)
        assertTrue(same > 0.99f)
    }

    @Test
    fun differentSceneScoresLow() {
        val ref = Aligner.prepare(crop(scene(1), 16, 16))
        val other = Aligner.prepare(crop(scene(2), 16, 16))
        val (score, _, _) = Aligner.compare(ref, other)
        println("다른 장면: 일치도 %.2f".format(score))
        assertTrue(score < 0.4f)
    }
}
