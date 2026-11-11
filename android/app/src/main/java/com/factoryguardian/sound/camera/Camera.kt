package com.factoryguardian.sound.camera

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.factoryguardian.sound.engine.Fft
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.File
import java.util.concurrent.Executors
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.PI
import kotlin.math.sqrt

/** CameraX 후면 카메라 미리보기. 분석기·사진 촬영은 선택. 화면을 벗어나면 카메라를 놓는다. */
@Composable
fun CameraPreview(
    modifier: Modifier = Modifier,
    analyzer: ImageAnalysis.Analyzer? = null,
    imageCapture: ImageCapture? = null,
    onCamera: (Camera) -> Unit = {},
    onError: (String) -> Unit = {},
) {
    if (com.factoryguardian.sound.data.DemoFeed.cameraImage != 0) {
        // 디버그 시연: 카메라 대신 그림
        androidx.compose.foundation.Image(
            androidx.compose.ui.res.painterResource(com.factoryguardian.sound.data.DemoFeed.cameraImage), null, modifier,
            contentScale = androidx.compose.ui.layout.ContentScale.Crop,
        )
        return
    }
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val previewView = remember { PreviewView(context).apply { scaleType = PreviewView.ScaleType.FILL_CENTER } }
    val executor = remember { Executors.newSingleThreadExecutor() }
    DisposableEffect(owner, analyzer, imageCapture) {
        val future = ProcessCameraProvider.getInstance(context)
        var provider: ProcessCameraProvider? = null
        future.addListener({
            try {
                val p = future.get()
                provider = p
                val preview = Preview.Builder().build().also { it.surfaceProvider = previewView.surfaceProvider }
                val useCases = mutableListOf<androidx.camera.core.UseCase>(preview)
                if (analyzer != null) {
                    useCases += ImageAnalysis.Builder().setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build()
                        .also { it.setAnalyzer(executor, analyzer) }
                }
                if (imageCapture != null) useCases += imageCapture
                p.unbindAll()
                onCamera(p.bindToLifecycle(owner, CameraSelector.DEFAULT_BACK_CAMERA, *useCases.toTypedArray()))
            } catch (e: Exception) {
                onError(e.message ?: "카메라를 열 수 없습니다")
            }
        }, ContextCompat.getMainExecutor(context))
        onDispose { provider?.unbindAll() }
    }
    DisposableEffect(Unit) { onDispose { executor.shutdown() } }
    AndroidView({ previewView }, modifier)
}

/** ML Kit 바코드 인식(QR 전용). 같은 값을 연속으로 여러 번 알리지 않도록 처리 중에는 다음 프레임을 건너뛴다. */
class QrAnalyzer(private val onCode: (String) -> Unit) : ImageAnalysis.Analyzer {
    private val scanner = BarcodeScanning.getClient(BarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build())
    @Volatile private var busy = false

    @OptIn(ExperimentalGetImage::class)
    override fun analyze(image: ImageProxy) {
        val media = image.image
        if (busy || media == null) { image.close(); return }
        busy = true
        scanner.process(InputImage.fromMediaImage(media, image.imageInfo.rotationDegrees))
            .addOnSuccessListener { list -> list.firstNotNullOfOrNull { it.rawValue }?.let(onCode) }
            .addOnCompleteListener { busy = false; image.close() }
    }
}

/**
 * 녹음 위치 맞추기: 등록 사진과 지금 카메라 화면을 64×64 흑백으로 줄여 위상 상관으로 어긋남(dx, dy)을 찾고,
 * 그만큼 옮긴 뒤 정규화 상호상관(NCC)을 일치도로 쓴다. 화면 비율(aspect = 가로/세로)에 맞춰 가운데를 잘라 비교한다.
 */
class AlignAnalyzer(reference: Bitmap, private val aspect: Float, private val onScore: (score: Float, dx: Float, dy: Float) -> Unit) : ImageAnalysis.Analyzer {
    private val ref = Aligner.prepare(Aligner.grayFromBitmap(reference, aspect))

    override fun analyze(image: ImageProxy) {
        try {
            val gray = Aligner.grayFromY(image, aspect)
            val (score, dx, dy) = Aligner.compare(ref, Aligner.prepare(gray))
            onScore(score, dx, dy)
        } finally {
            image.close()
        }
    }
}

object Aligner {
    const val N = 64
    private val fft = Fft(N)
    private val win = DoubleArray(N) { 0.5 - 0.5 * cos(2 * PI * it / (N - 1)) }

    class Prepared(val norm: DoubleArray, val re: DoubleArray, val im: DoubleArray)

    /** 중앙을 aspect 비율로 잘라 N×N 평균 축소한 흑백(0~1). */
    fun grayFromBitmap(b: Bitmap, aspect: Float): DoubleArray {
        val (cx, cy, cw, ch) = crop(b.width, b.height, aspect)
        val px = IntArray(b.width * b.height)
        b.getPixels(px, 0, b.width, 0, 0, b.width, b.height)
        return sample(cw, ch) { x, y ->
            val p = px[(cy + y) * b.width + cx + x]
            (0.299 * (p shr 16 and 255) + 0.587 * (p shr 8 and 255) + 0.114 * (p and 255)) / 255.0
        }
    }

    /** 카메라 프레임의 Y(밝기) 면을 세운 방향으로 돌려 같은 방식으로 줄인다. */
    fun grayFromY(image: ImageProxy, aspect: Float): DoubleArray {
        val plane = image.planes[0]
        val buf = plane.buffer
        val rs = plane.rowStride
        val ps = plane.pixelStride
        val w = image.width
        val h = image.height
        val rot = image.imageInfo.rotationDegrees
        val uw = if (rot % 180 == 0) w else h
        val uh = if (rot % 180 == 0) h else w
        val (cx, cy, cw, ch) = crop(uw, uh, aspect)
        return sample(cw, ch) { x, y ->
            val ux = cx + x
            val uy = cy + y
            val (sx, sy) = when (rot) {
                90 -> uy to (h - 1 - ux)
                180 -> (w - 1 - ux) to (h - 1 - uy)
                270 -> (w - 1 - uy) to ux
                else -> ux to uy
            }
            (buf.get(sy * rs + sx * ps).toInt() and 255) / 255.0
        }
    }

    private data class Crop(val x: Int, val y: Int, val w: Int, val h: Int)

    private fun crop(w: Int, h: Int, aspect: Float): Crop {
        val cw: Int
        val ch: Int
        if (w.toFloat() / h > aspect) { ch = h; cw = (h * aspect).toInt() } else { cw = w; ch = (w / aspect).toInt() }
        return Crop((w - cw) / 2, (h - ch) / 2, max(1, cw), max(1, ch))
    }

    /** 칸 평균 대신 칸마다 4×4점을 고르게 뽑아 평균한다(속도와 잡음 사이 절충). */
    private fun sample(cw: Int, ch: Int, at: (Int, Int) -> Double): DoubleArray = DoubleArray(N * N) { i ->
        val gx = i % N
        val gy = i / N
        var s = 0.0
        for (a in 0 until 4) for (b in 0 until 4) {
            val x = min(cw - 1, ((gx + (a + 0.5) / 4) * cw / N).toInt())
            val y = min(ch - 1, ((gy + (b + 0.5) / 4) * ch / N).toInt())
            s += at(x, y)
        }
        s / 16
    }

    fun prepare(g: DoubleArray): Prepared {
        val mean = g.average()
        var v = 0.0
        g.forEach { v += (it - mean) * (it - mean) }
        val sd = sqrt(v / g.size).coerceAtLeast(1e-6)
        val norm = DoubleArray(g.size) { (g[it] - mean) / sd }
        val re = DoubleArray(g.size) { norm[it] * win[it % N] * win[it / N] }
        val im = DoubleArray(g.size)
        fft2(re, im, inverse = false)
        return Prepared(norm, re, im)
    }

    private fun fft2(re: DoubleArray, im: DoubleArray, inverse: Boolean) {
        val r = DoubleArray(N)
        val i = DoubleArray(N)
        for (pass in 0..1) for (k in 0 until N) {
            for (j in 0 until N) {
                val idx = if (pass == 0) k * N + j else j * N + k
                r[j] = re[idx]; i[j] = if (inverse) -im[idx] else im[idx]
            }
            fft.transform(r, i)
            for (j in 0 until N) {
                val idx = if (pass == 0) k * N + j else j * N + k
                re[idx] = r[j]; im[idx] = if (inverse) -i[j] else i[j]
            }
        }
    }

    /** (일치도 0~1, dx, dy). dx·dy는 카메라 화면을 등록 사진에 맞추려면 옮겨야 할 방향(화면 너비·높이 비율). */
    fun compare(a: Prepared, b: Prepared): Triple<Float, Float, Float> {
        val re = DoubleArray(N * N)
        val im = DoubleArray(N * N)
        for (k in 0 until N * N) {
            val cr = a.re[k] * b.re[k] + a.im[k] * b.im[k]
            val ci = a.im[k] * b.re[k] - a.re[k] * b.im[k]
            val mag = sqrt(cr * cr + ci * ci).coerceAtLeast(1e-12)
            re[k] = cr / mag; im[k] = ci / mag
        }
        fft2(re, im, inverse = true)
        var best = 0
        for (k in 1 until N * N) if (re[k] > re[best]) best = k
        var dx = best % N
        var dy = best / N
        if (dx > N / 2) dx -= N
        if (dy > N / 2) dy -= N
        // b를 (dx, dy)만큼 옮겨 겹치는 영역의 NCC
        var s = 0.0; var sa = 0.0; var sb = 0.0; var n = 0
        for (y in 0 until N) for (x in 0 until N) {
            val bx = x - dx
            val by = y - dy
            if (bx !in 0 until N || by !in 0 until N) continue
            val va = a.norm[y * N + x]
            val vb = b.norm[by * N + bx]
            s += va * vb; sa += va * va; sb += vb * vb; n++
        }
        val ncc = if (n < N * N / 4 || sa == 0.0 || sb == 0.0) 0.0 else s / sqrt(sa * sb)
        // 많이 어긋날수록 일치도를 깎는다(겹침 비율)
        val overlap = n.toDouble() / (N * N)
        return Triple((ncc.coerceIn(0.0, 1.0) * overlap).toFloat(), dx.toFloat() / N, dy.toFloat() / N)
    }
}

object Photos {
    fun dir(context: Context) = File(context.filesDir, "photos").apply { mkdirs() }

    /** ImageCapture로 JPEG을 저장한다. */
    suspend fun take(capture: ImageCapture, file: File, context: Context): File = suspendCancellableCoroutine { cont ->
        capture.takePicture(ImageCapture.OutputFileOptions.Builder(file).build(), ContextCompat.getMainExecutor(context),
            object : ImageCapture.OnImageSavedCallback {
                override fun onImageSaved(output: ImageCapture.OutputFileResults) = cont.resume(file)
                override fun onError(exception: ImageCaptureException) = cont.resumeWithException(exception)
            })
    }

    /** EXIF 방향을 반영해 긴 변 maxSide 이하로 읽는다. */
    fun load(path: String, maxSide: Int = 1280): Bitmap? {
        val opts = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(path, opts)
        if (opts.outWidth <= 0) return null
        var sample = 1
        while (max(opts.outWidth, opts.outHeight) / sample > maxSide) sample *= 2
        val bmp = BitmapFactory.decodeFile(path, BitmapFactory.Options().apply { inSampleSize = sample }) ?: return null
        val deg = when (ExifInterface(path).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
            ExifInterface.ORIENTATION_ROTATE_90 -> 90f
            ExifInterface.ORIENTATION_ROTATE_180 -> 180f
            ExifInterface.ORIENTATION_ROTATE_270 -> 270f
            else -> 0f
        }
        return if (deg == 0f) bmp else Bitmap.createBitmap(bmp, 0, 0, bmp.width, bmp.height, Matrix().apply { postRotate(deg) }, true)
    }
}

/** 명판 사진 문자 인식(ML Kit Latin) 후 사양 항목을 뽑는다. 인식값은 화면에서 고칠 수 있다. */
object Nameplate {
    data class Fields(val raw: String, val maker: String = "", val model: String = "", val power: String = "", val rpm: String = "", val bearing: String = "", val serial: String = "")

    suspend fun recognize(bitmap: Bitmap): String = suspendCancellableCoroutine { cont ->
        TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS).process(InputImage.fromBitmap(bitmap, 0))
            .addOnSuccessListener { cont.resume(it.text) }
            .addOnFailureListener { cont.resumeWithException(it) }
    }

    @SuppressLint("DefaultLocale")
    fun parse(text: String): Fields {
        val lines = text.lines().map { it.trim() }.filter { it.isNotEmpty() }
        fun after(keys: List<String>): String = lines.firstNotNullOfOrNull { l ->
            val k = keys.firstOrNull { l.contains(it, ignoreCase = true) } ?: return@firstNotNullOfOrNull null
            l.substring(l.indexOf(k, ignoreCase = true) + k.length).trimStart(' ', ':', '.', '-', '#').takeIf { it.isNotBlank() }
        } ?: ""
        val rpm = Regex("""(\d[\d,.]*)\s*(r/min|rpm|min-1|min⁻¹)""", RegexOption.IGNORE_CASE).find(text)?.groupValues?.get(1).orEmpty()
        val kw = Regex("""(\d+(?:\.\d+)?)\s*kW""", RegexOption.IGNORE_CASE).find(text)?.let { "${it.groupValues[1]} kW" }
        val hp = Regex("""(\d+(?:\.\d+)?)\s*HP""", RegexOption.IGNORE_CASE).find(text)?.let { "${it.groupValues[1]} HP" }
        val bearing = Regex("""\b6[0-4]\d{2}(?:ZZ|DDU|2RS|LLU|Z)?\b""").findAll(text).map { it.value }.distinct().joinToString(" / ")
        return Fields(
            raw = text,
            maker = after(listOf("MANUFACTURER", "MFG", "MAKER", "MADE BY")).ifBlank { lines.firstOrNull().orEmpty() },
            model = after(listOf("MODEL", "TYPE")),
            power = listOfNotNull(kw, hp).joinToString(" · "),
            rpm = if (rpm.isNotBlank()) "$rpm rpm" else "",
            bearing = bearing,
            serial = after(listOf("SERIAL", "S/N", "MFG NO", "NO.")),
        )
    }
}

/** 기기 카메라 앱으로 사진을 찍어 앱 전용 저장소(photos/)에 받는다. 돌려준 함수를 부르면 촬영을 시작한다. */
@Composable
fun rememberTakePhoto(onSaved: (String) -> Unit): () -> Unit {
    val context = LocalContext.current
    val pending = remember { arrayOfNulls<File>(1) }
    val launcher = androidx.activity.compose.rememberLauncherForActivityResult(androidx.activity.result.contract.ActivityResultContracts.TakePicture()) { ok ->
        val f = pending[0]
        if (ok && f != null && f.length() > 0) onSaved(f.absolutePath) else f?.delete()
    }
    return {
        val f = File(Photos.dir(context), "${java.util.UUID.randomUUID()}.jpg")
        pending[0] = f
        launcher.launch(androidx.core.content.FileProvider.getUriForFile(context, "${context.packageName}.files", f))
    }
}
