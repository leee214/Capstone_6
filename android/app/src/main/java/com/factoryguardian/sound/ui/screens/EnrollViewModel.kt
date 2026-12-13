package com.factoryguardian.sound.ui.screens

import android.content.Context
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.factoryguardian.sound.audio.AudioCapture
import com.factoryguardian.sound.camera.Nameplate
import com.factoryguardian.sound.camera.Photos
import com.factoryguardian.sound.data.BaselineStore
import com.factoryguardian.sound.data.FgRepository
import com.factoryguardian.sound.data.InspectionPipeline
import com.factoryguardian.sound.data.db.ConditionEntity
import com.factoryguardian.sound.data.db.EnrollClipEntity
import com.factoryguardian.sound.data.db.MachineEntity
import com.factoryguardian.sound.data.db.UploadState
import com.factoryguardian.sound.engine.BaselineFile
import com.factoryguardian.sound.engine.Dsp
import com.factoryguardian.sound.engine.Enrollment
import com.factoryguardian.sound.engine.CompressorResNet
import com.factoryguardian.sound.engine.QualityChecker
import com.factoryguardian.sound.engine.QualityReport
import com.factoryguardian.sound.engine.Wav
import com.factoryguardian.sound.sync.SyncScheduler
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import java.io.File
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/** 등록 모드 입력값. 새 설비 등록 또는 기존 설비에 운전 조건 추가. */
data class EnrollDraft(
    val addCondition: Boolean = false,
    val machineId: String = "",
    val name: String = "",
    val typeIndex: Int = 0,
    val location: String = "",
    val maker: String = "",
    val model: String = "",
    val power: String = "",
    val rpm: String = "",
    val bearing: String = "",
    val nameplateRaw: String = "",
    val nameplatePhoto: String? = null,
    val spotPhoto: String? = null,
    val pinX: Float = 0.5f,
    val pinY: Float = 0.5f,
    val distanceCm: Int = 30,
    val recordingPoint: String = "",
    val conditions: List<DraftCondition> = emptyList(),
    /** 조건 추가 모드: 기존 정상 기준 id. */
    val baseBaselineId: String? = null,
) {
    val type: String get() = TYPES[typeIndex].first

    companion object {
        /** (종류 이름, 설비 id 앞글자). */
        val TYPES = listOf("공기압축기" to "AC", "원심 송풍기" to "FN", "기어 감속기" to "GB")
    }
}

data class DraftCondition(val id: String, val name: String, val description: String, val required: Int, val locked: Boolean = false)

/** 조건별 기준 계산 결과(확인 화면). */
data class VerifyRow(val condition: DraftCondition, val clips: Int, val ucl: Double?, val loo: List<Double>, val message: String?)

@Singleton
class EnrollStore @Inject constructor() {
    val draft = MutableStateFlow(EnrollDraft())
    var pendingBaseline: BaselineFile? = null
}

@HiltViewModel
class EnrollViewModel @Inject constructor(
    private val store: EnrollStore,
    private val repo: FgRepository,
    private val capture: AudioCapture,
    private val pipeline: InspectionPipeline,
    private val baselines: BaselineStore,
    private val sync: SyncScheduler,
    @ApplicationContext private val context: Context,
    savedState: SavedStateHandle,
) : ViewModel() {
    val draft: StateFlow<EnrollDraft> = store.draft.asStateFlow()
    val clips: StateFlow<List<EnrollClipEntity>> = combine(repo.allEnrollClips(), store.draft) { list, d -> list.filter { it.machineId == d.machineId } }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())
    private val _live = MutableStateFlow<AudioCapture.Live?>(null)
    val live: StateFlow<AudioCapture.Live?> = _live.asStateFlow()
    private val _recording = MutableStateFlow<String?>(null)
    /** 지금 녹음 중인 조건 id. */
    val recording: StateFlow<String?> = _recording.asStateFlow()
    private val _lastQuality = MutableStateFlow<QualityReport?>(null)
    val lastQuality: StateFlow<QualityReport?> = _lastQuality.asStateFlow()
    private val _message = MutableStateFlow<String?>(null)
    val message: StateFlow<String?> = _message.asStateFlow()
    private val _ocrBusy = MutableStateFlow(false)
    val ocrBusy: StateFlow<Boolean> = _ocrBusy.asStateFlow()
    private val _verify = MutableStateFlow<List<VerifyRow>?>(null)
    val verify: StateFlow<List<VerifyRow>?> = _verify.asStateFlow()
    private var recordJob: Job? = null

    init {
        val isNew = savedState.get<String>("new") == "true"
        val add = savedState.get<String>("add").orEmpty()
        val cont = savedState.get<String>("machine").orEmpty()
        viewModelScope.launch {
            when {
                isNew && store.draft.value.machineId.isEmpty() -> startNew()
                add.isNotEmpty() && (store.draft.value.machineId != add || !store.draft.value.addCondition) -> startAddCondition(add)
                cont.isNotEmpty() && store.draft.value.machineId != cont -> continueMachine(cont)
            }
        }
    }

    fun update(f: (EnrollDraft) -> EnrollDraft) = store.draft.update(f)

    private suspend fun suggestId(typeIndex: Int): String {
        val prefix = EnrollDraft.TYPES[typeIndex].second
        val used = repo.allMachineEntities().map { it.id }.filter { it.startsWith("$prefix-") }.mapNotNull { it.substringAfter('-').toIntOrNull() }
        return "%s-%02d".format(prefix, (used.maxOrNull() ?: 0) + 1)
    }

    suspend fun startNew() {
        store.pendingBaseline = null
        store.draft.value = EnrollDraft(
            machineId = suggestId(0),
            conditions = listOf(DraftCondition("c1", "정상 운전", "평소 운전 상태", Enrollment.MIN_CLIPS_NEW_MACHINE)),
        )
    }

    /** 종류를 바꾸면 아직 저장 전인 새 설비의 id 앞글자도 바꾼다. */
    fun setType(i: Int) = viewModelScope.launch {
        val d = store.draft.value
        val id = if (repo.machineEntity(d.machineId) == null) suggestId(i) else d.machineId
        update { it.copy(typeIndex = i, machineId = id) }
    }

    private suspend fun continueMachine(id: String) {
        val m = repo.machineEntity(id) ?: return
        val conds = repo.conditionsOf(id).map { DraftCondition(it.id, it.name, it.description, it.requiredClips) }
        store.pendingBaseline = null
        store.draft.value = EnrollDraft(
            machineId = m.id, name = m.name, typeIndex = EnrollDraft.TYPES.indexOfFirst { m.type.contains(it.first.takeLast(3)) }.coerceAtLeast(0),
            location = m.location, model = m.model, power = m.ratedSpec, nameplateRaw = m.nameplate, spotPhoto = m.spotPhotoPath,
            pinX = m.pinX, pinY = m.pinY, distanceCm = m.distanceCm, recordingPoint = m.recordingPoint, conditions = conds,
        )
    }

    private suspend fun startAddCondition(id: String) {
        val m = repo.machineEntity(id) ?: return
        val engine = m.baselineId?.let { baselines.engine(it) } ?: return
        val locked = engine.baseline.conditions.filterNot { CompressorResNet.isLegacyPreset(it.id) }
            .map { DraftCondition(it.id, it.name, it.detail, it.enrolled, locked = true) }
        val added = repo.conditionsOf(id).map { DraftCondition(it.id, it.name, it.description, it.requiredClips) }
            .filter { a -> !CompressorResNet.isLegacyPreset(a.id) && locked.none { it.id == a.id } }
        store.pendingBaseline = null
        store.draft.value = EnrollDraft(addCondition = true, machineId = m.id, name = m.name, location = m.location, conditions = locked + added,
            baseBaselineId = m.baselineId, recordingPoint = m.recordingPoint, spotPhoto = m.spotPhotoPath, pinX = m.pinX, pinY = m.pinY)
    }

    /** 명판 사진 문자 인식 → 사양 칸 채우기(빈 칸만). */
    fun recognizeNameplate(path: String) = viewModelScope.launch {
        update { it.copy(nameplatePhoto = path) }
        _ocrBusy.value = true
        try {
            val bmp = withContext(Dispatchers.IO) { Photos.load(path, 1600) } ?: error("사진을 읽지 못했습니다")
            val f = Nameplate.parse(Nameplate.recognize(bmp))
            update { d ->
                d.copy(nameplateRaw = f.raw, maker = d.maker.ifBlank { f.maker }, model = d.model.ifBlank { f.model },
                    power = d.power.ifBlank { f.power }, rpm = d.rpm.ifBlank { f.rpm }, bearing = d.bearing.ifBlank { f.bearing })
            }
            _message.value = if (f.raw.isBlank()) "문자를 찾지 못했습니다. 명판이 화면을 채우게 다시 찍어 주세요." else "명판 인식 완료 · 값을 확인해 주세요"
        } catch (e: Exception) {
            _message.value = "명판 인식 실패: ${e.message}"
        } finally {
            _ocrBusy.value = false
        }
    }

    fun addCondition(name: String, desc: String) = update { d ->
        val n = (d.conditions.mapNotNull { it.id.removePrefix("c").toIntOrNull() }.maxOrNull() ?: 0) + 1
        val required = if (d.addCondition || d.conditions.isNotEmpty()) Enrollment.MIN_CLIPS_CONDITION else Enrollment.MIN_CLIPS_NEW_MACHINE
        d.copy(conditions = d.conditions + DraftCondition("c$n", name.trim(), desc.trim(), required))
    }

    fun removeCondition(id: String) = viewModelScope.launch {
        update { d -> d.copy(conditions = d.conditions.filterNot { it.id == id && !it.locked }) }
        repo.deleteCondition(store.draft.value.machineId, id)
    }

    /** 1~3단계 입력을 저장한다(새 설비는 '등록 중' 상태로 홈에 보인다). */
    fun saveDraft(done: () -> Unit = {}) = viewModelScope.launch {
        val d = store.draft.value
        if (!d.addCondition) {
            val old = repo.machineEntity(d.machineId)
            repo.saveMachine(
                MachineEntity(
                    id = d.machineId, name = d.name.ifBlank { "${d.type} ${d.machineId}" }, type = d.type, location = d.location.ifBlank { "-" },
                    model = listOf(d.maker, d.model).filter { it.isNotBlank() }.joinToString(" "),
                    ratedSpec = listOf(d.power, d.rpm).filter { it.isNotBlank() }.joinToString(" · "),
                    recordingPoint = d.recordingPoint.ifBlank { "녹음 위치 ${d.distanceCm} cm" }, baselineId = old?.baselineId, causeModelId = null,
                    causeTypesRequired = 4, enrolling = old?.enrolling ?: true, spotPhotoPath = d.spotPhoto, pinX = d.pinX, pinY = d.pinY,
                    distanceCm = d.distanceCm, nameplate = d.nameplateRaw + if (d.bearing.isNotBlank()) "\n베어링: ${d.bearing}" else "",
                    createdAt = old?.createdAt ?: System.currentTimeMillis(), uploadState = UploadState.PENDING,
                )
            )
        }
        d.conditions.filterNot { it.locked }.forEachIndexed { i, c ->
            repo.saveCondition(ConditionEntity(d.machineId, c.id, c.name, c.description, c.required, i))
        }
        done()
    }

    // ───────────── 정상 녹음 ─────────────

    /** 등록 녹음 창 길이: 조건 추가는 기존 기준의 창, 새 설비는 녹음 전체(10초). */
    private fun windowLen(): Int = store.draft.value.baseBaselineId?.let { baselines.engine(it)?.baseline?.window_len }
        ?: (InspectionPipeline.RECORD_SECONDS * Dsp.FS).toInt()

    fun record(conditionId: String) {
        if (recordJob != null) return
        _lastQuality.value = null
        _recording.value = conditionId
        recordJob = viewModelScope.launch {
            try {
                val rec = capture.record(InspectionPipeline.RECORD_SECONDS, InspectionPipeline.PRE_ROLL_SECONDS) { _live.value = it }
                val q = pipeline.quality(rec)
                _lastQuality.value = q
                if (q.passed) saveClip(conditionId, rec, q)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _message.value = e.message ?: "녹음 실패"
            } finally {
                _recording.value = null
                _live.value = null
                recordJob = null
            }
        }
    }

    fun cancelRecord() { recordJob?.cancel(); recordJob = null; _recording.value = null; _live.value = null }

    private suspend fun saveClip(conditionId: String, rec: AudioCapture.Result, q: QualityReport) = withContext(Dispatchers.Default) {
        val d = store.draft.value
        val id = UUID.randomUUID().toString()
        val dir = File(context.filesDir, "enroll").apply { mkdirs() }
        val wav = File(dir, "$id.wav")
        Wav.write(wav, rec.signal, Dsp.FS)
        val w = windowLen()
        val feats = (0 until rec.signal.size / w).map { k -> Dsp.clipFeatures(rec.signal.copyOfRange(k * w, (k + 1) * w)).toList() }
        repo.saveEnrollClip(
            EnrollClipEntity(id, d.machineId, conditionId, System.currentTimeMillis(), wav.absolutePath, wav.length(),
                FgRepository.json.encodeToString(ListSerializer(ListSerializer(Double.serializer())), feats), q.score)
        )
        sync.enqueue()
    }

    fun deleteClip(c: EnrollClipEntity) = viewModelScope.launch {
        repo.deleteEnrollClip(c.id)
        File(c.audioPath).let { if (it.exists()) it.renameTo(File(it.parentFile, it.name + ".deleted")) } // 지운 녹음은 이름만 바꿔 둔다(복구 가능)
    }

    // ───────────── 기준 만들기 ─────────────

    fun buildBaselines() = viewModelScope.launch(Dispatchers.Default) {
        val d = store.draft.value
        val rows = mutableListOf<VerifyRow>()
        val windows = d.conditions.filterNot { it.locked }.associate { c ->
            c.id to repo.enrollClips(d.machineId, c.id).map { e ->
                FgRepository.json.decodeFromString(ListSerializer(ListSerializer(Double.serializer())), e.featuresJson).map { it.toDoubleArray() }
            }.filter { it.isNotEmpty() }
        }
        var file: BaselineFile? = null
        try {
            val newConds = d.conditions.filterNot { it.locked }
            if (d.addCondition) {
                val base = baselines.engine(d.baseBaselineId!!)!!
                var conds = base.baseline.conditions
                newConds.forEach { c ->
                    val g = windows[c.id].orEmpty()
                    if (g.size < c.required) { rows += VerifyRow(c, g.size, null, emptyList(), "정상 녹음 ${c.required - g.size}개 더 필요"); return@forEach }
                    val p = Enrollment.registerConditionGrouped(base, c.id, c.name, g)
                    conds = conds + p.condition.copy(detail = c.description.ifBlank { "휴대폰 등록" })
                    rows += VerifyRow(c, g.size, p.condition.ucl, p.looT2, null)
                }
                val newId = if (base.baseline.id.endsWith("__${d.machineId}")) base.baseline.id else "${base.baseline.id}__${d.machineId}"
                if (rows.all { it.message == null }) file = base.baseline.copy(id = newId, conditions = conds, source = base.baseline.source + " + 휴대폰 등록 조건")
            } else {
                val first = newConds.firstOrNull()
                val g0 = first?.let { windows[it.id] }.orEmpty()
                if (first == null || g0.size < first.required) {
                    if (first != null) rows += VerifyRow(first, g0.size, null, emptyList(), "정상 녹음 ${first.required - g0.size}개 더 필요")
                } else {
                    val (bf, loo) = Enrollment.buildBaseline("local_${d.machineId}", "${d.name.ifBlank { d.type }} (휴대폰 등록 임시 기준)", first.id, first.name,
                        windowLen(), g0.map { it.first() })
                    rows += VerifyRow(first, g0.size, bf.conditions.first().ucl, loo, null)
                    var f = bf.copy(conditions = listOf(bf.conditions.first().copy(detail = first.description)))
                    val engine = com.factoryguardian.sound.engine.T2Engine(f)
                    newConds.drop(1).forEach { c ->
                        val g = windows[c.id].orEmpty()
                        if (g.size < c.required) { rows += VerifyRow(c, g.size, null, emptyList(), "정상 녹음 ${c.required - g.size}개 더 필요"); return@forEach }
                        val p = Enrollment.registerConditionGrouped(engine, c.id, c.name, g)
                        f = f.copy(conditions = f.conditions + p.condition.copy(detail = c.description))
                        rows += VerifyRow(c, g.size, p.condition.ucl, p.looT2, null)
                    }
                    if (rows.all { it.message == null }) file = f
                }
            }
        } catch (e: Exception) {
            _message.value = "기준 계산 실패: ${e.message}"
        }
        store.pendingBaseline = file
        _verify.value = rows
    }

    val canFinish: Boolean get() = store.pendingBaseline != null

    fun finish(done: () -> Unit) = viewModelScope.launch {
        val file = store.pendingBaseline ?: return@launch
        val d = store.draft.value
        withContext(Dispatchers.IO) { baselines.save(file) }
        val m = repo.machineEntity(d.machineId)
        if (m != null) repo.saveMachine(m.copy(baselineId = file.id, enrolling = false, uploadState = UploadState.PENDING))
        sync.enqueue()
        store.pendingBaseline = null
        store.draft.value = EnrollDraft()
        done()
    }

    fun clearMessage() { _message.value = null }

    companion object {
        /** 등록 녹음 품질 기준은 점검과 같다. */
        val MIN_RMS = QualityChecker.MIN_RMS_DBFS
    }
}
