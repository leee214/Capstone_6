package com.factoryguardian.sound.data

import android.content.Context
import com.factoryguardian.sound.engine.BaselineFile
import com.factoryguardian.sound.engine.ForestClassifier
import com.factoryguardian.sound.engine.T2Engine
import dagger.hilt.android.qualifiers.ApplicationContext
import java.io.File
import java.io.FileNotFoundException
import java.util.concurrent.ConcurrentHashMap
import javax.inject.Inject
import javax.inject.Singleton

/**
 * 설비 정상 기준·원인 분류기 파일. 휴대폰 저장소(서버에서 받은 것, 휴대폰에서 등록한 것)가 앱에 들어 있는 기본 파일보다 우선한다.
 * 파일은 임시 파일에 다 쓴 뒤 이름을 바꿔(원자적 교체) 쓰다 끊겨도 기존 기준이 남게 한다.
 */
@Singleton
class BaselineStore @Inject constructor(@ApplicationContext private val context: Context) {
    private val dir = File(context.filesDir, "engine").apply { mkdirs() }
    private val engines = ConcurrentHashMap<String, T2Engine>()
    private val forests = ConcurrentHashMap<String, ForestClassifier>()

    private fun read(name: String): String? {
        val local = File(dir, name)
        if (local.exists()) return local.readText()
        return try {
            context.assets.open("engine/$name").bufferedReader().use { it.readText() }
        } catch (_: FileNotFoundException) {
            null
        }
    }

    fun engine(baselineId: String): T2Engine? = engines[baselineId] ?: read("baseline_$baselineId.json")?.let {
        var engine = T2Engine.parse(it)
        if (isLocal(baselineId) && (baselineId == "compressor_iit" || baselineId.startsWith("compressor_iit__"))) {
            // Older enrollments live on the phone and take precedence over packaged assets.
            val stock = context.assets.open("engine/baseline_compressor_iit.json").bufferedReader().use { r ->
                T2Engine.parse(r.readText()).baseline
            }
            val local = engine.baseline
            val additions = stock.conditions.filter { c -> c.id.startsWith("speaker_") && local.conditions.none { it.id == c.id } }
            if (additions.isNotEmpty() && local.feature_mean == stock.feature_mean && local.feature_scale == stock.feature_scale
                && local.precision == stock.precision && local.window_len == stock.window_len) {
                engine = T2Engine(local.copy(conditions = local.conditions + additions))
            }
        }
        engine.also { e -> engines[baselineId] = e }
    }

    fun forest(modelId: String): ForestClassifier? = forests[modelId] ?: read("$modelId.json")?.let {
        ForestClassifier.parse(it).also { f -> forests[modelId] = f }
    }

    /** 검증(파싱·버전 확인)을 통과한 기준만 저장한다. */
    fun save(file: BaselineFile) {
        val text = T2Engine.json.encodeToString(BaselineFile.serializer(), file)
        saveText("baseline_${file.id}.json", text)
        engines.remove(file.id)
    }

    fun saveDownloaded(baselineId: String, text: String): Boolean {
        val engine = runCatching { T2Engine.parse(text) }.getOrNull() ?: return false
        if (engine.baseline.id != baselineId) return false
        saveText("baseline_$baselineId.json", text)
        engines.remove(baselineId)
        return true
    }

    /** 서버가 내려보낸 설비별 원인 분류기(fg-random-forest). 파싱되고 id·정상 클래스가 맞을 때만 저장한다. */
    fun saveDownloadedForest(modelId: String, text: String): Boolean {
        val forest = runCatching { ForestClassifier.parse(text) }.getOrNull() ?: return false
        if (forest.file.id != modelId || forest.file.normal_class !in forest.file.classes) return false
        saveText("$modelId.json", text)
        forests.remove(modelId)
        return true
    }

    private fun saveText(name: String, text: String) {
        val tmp = File(dir, "$name.tmp")
        tmp.writeText(text)
        val target = File(dir, name)
        if (!tmp.renameTo(target)) {
            target.delete()
            check(tmp.renameTo(target)) { "기준 파일 교체 실패: $name" }
        }
    }

    fun isLocal(baselineId: String) = File(dir, "baseline_$baselineId.json").exists()
}
