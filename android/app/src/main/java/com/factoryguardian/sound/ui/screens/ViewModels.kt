package com.factoryguardian.sound.ui.screens

import android.content.Context
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.factoryguardian.sound.audio.AudioCapture
import com.factoryguardian.sound.data.AppSettings
import com.factoryguardian.sound.data.BaselineStore
import com.factoryguardian.sound.data.FgRepository
import com.factoryguardian.sound.data.InspectionPipeline
import com.factoryguardian.sound.data.InspectionResult
import com.factoryguardian.sound.data.InspectionSession
import com.factoryguardian.sound.data.Machine
import com.factoryguardian.sound.data.PendingUpload
import com.factoryguardian.sound.data.SettingsStore
import com.factoryguardian.sound.data.UserProfile
import com.factoryguardian.sound.data.db.RepairEntity
import com.factoryguardian.sound.engine.QualityReport
import com.factoryguardian.sound.sync.SyncScheduler
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import java.io.File
import java.util.UUID
import javax.inject.Inject

private const val STOP_MS = 5_000L

@HiltViewModel
class HomeViewModel @Inject constructor(repo: FgRepository) : ViewModel() {
    val user: StateFlow<UserProfile> = repo.user.stateIn(viewModelScope, SharingStarted.Eagerly, UserProfile("", "", "", "설비 보전팀"))
    val machines: StateFlow<List<Machine>> = repo.machines().stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), emptyList())
    val pending: StateFlow<List<PendingUpload>> = repo.pendingUploads().stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), emptyList())
}

/** 설비 한 대에 딸린 화면들(상세·위치·결과·추세·수리)이 함께 쓴다. 경로 인자 id로 설비를 찾는다. */
@HiltViewModel
class MachineViewModel @Inject constructor(
    private val repo: FgRepository,
    private val comparisonPipeline: InspectionPipeline,
    private val session: InspectionSession,
    private val sync: SyncScheduler,
    private val settings: SettingsStore,
    savedState: SavedStateHandle,
) : ViewModel() {
    val id: String = savedState.get<String>("id") ?: "AC-01"
    val machine: StateFlow<Machine?> = repo.machine(id).stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), null)
    /** 결과 화면: 점검 id가 있으면 그 점검, 없으면 가장 최근 점검. */
    private val inspectionId: String? = savedState.get<String>("inspection")?.takeIf { it.isNotBlank() }
    val result: StateFlow<InspectionResult?> = (inspectionId?.let { repo.result(id, it) } ?: repo.latestResult(id)).stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), null)

    fun causeOptions(m: Machine?) = repo.causeOptions(m)

    /** 점검 시작: 선택한 운전 조건을 녹음 화면에 넘긴다. */
    fun startInspection(conditionId: String) = session.start(id, conditionId)

    suspend fun importComparison(context: Context, uri: android.net.Uri) {
        val rec = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
            val resolver = context.contentResolver
            val name = resolver.query(uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
                if (it.moveToFirst()) it.getString(0) else null
            } ?: "WAV"
            val wav = requireNotNull(resolver.openInputStream(uri)).use {
                com.factoryguardian.sound.engine.ComparisonWav.read(it)
            }
            val audio = if (wav.sampleRate == 16000) wav.samples else
                com.factoryguardian.sound.engine.Dsp.resamplePoly(wav.samples, 16000, wav.sampleRate)
            AudioCapture.Result(audio, DoubleArray(0), wav.sampleRate, "비교 WAV · $name · 첫 %.3f초".format(audio.size/16000.0), false)
        }
        session.start(id, "default")
        session.recording = rec
        session.fromFile = true
        session.quality = comparisonPipeline.quality(rec, checkLength = false)
    }

    /** 수리 결과를 저장한다. afterRecord = true이면 같은 조건으로 수리 후 녹음을 이어서 한다. */
    fun saveRepair(cause: String, action: String, photoPath: String?, inspectionId: String?, conditionId: String?, afterRecord: Boolean, done: (repairId: String) -> Unit) {
        viewModelScope.launch {
            val rid = UUID.randomUUID().toString()
            repo.saveRepair(
                RepairEntity(rid, id, inspectionId, System.currentTimeMillis(), cause, action.trim(), photoPath, null, settings.current().inspector)
            )
            sync.enqueue()
            if (afterRecord && conditionId != null) session.start(id, conditionId, InspectionSession.Mode.AfterRepair(rid))
            done(rid)
        }
    }
}

/** 녹음 화면: 실제 녹음 → 품질 검사 → (통과) 분석 / (불합격) 품질 화면. */
@HiltViewModel
class RecordViewModel @Inject constructor(
    private val capture: AudioCapture,
    private val pipeline: InspectionPipeline,
    private val session: InspectionSession,
    repo: FgRepository,
) : ViewModel() {
    sealed interface Outcome {
        data object Passed : Outcome
        data object Failed : Outcome
        data class Error(val message: String) : Outcome
    }

    val machine: StateFlow<Machine?> = repo.machine(session.machineId ?: "").stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), null)
    val conditionId: String? get() = session.conditionId
    private val _live = MutableStateFlow<AudioCapture.Live?>(null)
    val live: StateFlow<AudioCapture.Live?> = _live.asStateFlow()
    private val _columns = MutableStateFlow<List<FloatArray>>(emptyList())
    val columns: StateFlow<List<FloatArray>> = _columns.asStateFlow()
    private val _outcome = MutableStateFlow<Outcome?>(null)
    val outcome: StateFlow<Outcome?> = _outcome.asStateFlow()
    val unprocessed = capture.supportsUnprocessed()
    private var job: Job? = null

    fun start() {
        if (job != null) return
        job = viewModelScope.launch {
            try {
                val rec = capture.record(InspectionPipeline.RECORD_SECONDS, InspectionPipeline.PRE_ROLL_SECONDS) { live ->
                    _live.value = live
                    live.column?.let { c -> _columns.value = (_columns.value + c).takeLast(COLUMNS) }
                }
                session.recording = rec
                session.fromFile = false
                val q = pipeline.quality(rec)
                session.quality = q
                _outcome.value = if (q.passed) Outcome.Passed else Outcome.Failed
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _outcome.value = Outcome.Error(e.message ?: "녹음 실패")
            }
        }
    }

    fun cancel() { job?.cancel(); job = null }

    companion object { const val COLUMNS = 120 }
}

@HiltViewModel
class QualityViewModel @Inject constructor(session: InspectionSession) : ViewModel() {
    val report: QualityReport? = session.quality
}

/** 분석 화면: 휴대폰 내 판정을 실제로 실행하고 단계별 진행을 보여 준다. */
@HiltViewModel
class AnalyzingViewModel @Inject constructor(
    private val pipeline: InspectionPipeline,
    private val session: InspectionSession,
    repo: FgRepository,
) : ViewModel() {
    val machine: StateFlow<Machine?> = repo.machine(session.machineId ?: "").stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), null)
    private val _done = MutableStateFlow(0)
    val done: StateFlow<Int> = _done.asStateFlow()
    private val _finished = MutableStateFlow<String?>(null)
    val finished: StateFlow<String?> = _finished.asStateFlow()
    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()
    val quality = session.quality
    val conditionId = session.conditionId

    init {
        viewModelScope.launch {
            _done.value = 1 // 품질 검사는 녹음 직후 끝났다
            try {
                val id = pipeline.analyze { step -> _done.value = step + 2 }
                _finished.value = id
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _error.value = e.message ?: "분석 실패"
            }
        }
    }
}

@HiltViewModel
class SyncViewModel @Inject constructor(
    repo: FgRepository,
    private val settingsStore: SettingsStore,
    private val scheduler: SyncScheduler,
    @ApplicationContext private val context: Context,
) : ViewModel() {
    val pending: StateFlow<List<PendingUpload>> = repo.pendingUploads().stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), emptyList())
    val settings: StateFlow<AppSettings> = settingsStore.settings.stateIn(viewModelScope, SharingStarted.Eagerly, AppSettings())
    val running: StateFlow<Boolean> = scheduler.running.stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), false)
    val machines: StateFlow<List<Machine>> = repo.machines().stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), emptyList())

    fun syncNow() = scheduler.enqueue(now = true)

    /** 앱 전용 저장소에서 녹음·기준 파일이 차지하는 크기(바이트). */
    fun storageBytes(): Long = listOf("recordings", "enroll", "engine", "photos").sumOf { d ->
        File(context.filesDir, d).walkTopDown().filter { it.isFile }.sumOf { it.length() }
    }
}

@HiltViewModel
class SettingsViewModel @Inject constructor(
    private val store: SettingsStore,
    private val repo: FgRepository,
    private val baselines: BaselineStore,
    capture: AudioCapture,
) : ViewModel() {
    val settings: StateFlow<AppSettings> = store.settings.stateIn(viewModelScope, SharingStarted.Eagerly, AppSettings())
    val demoCount: StateFlow<Int> = repo.demoCount().stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), 0)
    val machines: StateFlow<List<Machine>> = repo.machines().stateIn(viewModelScope, SharingStarted.WhileSubscribed(STOP_MS), emptyList())
    val unprocessed = capture.supportsUnprocessed()

    fun setServer(v: String) = viewModelScope.launch { store.setServerUrl(v) }
    fun setInspector(v: String) = viewModelScope.launch { store.setInspector(v) }
    fun setWifiOnly(v: Boolean) = viewModelScope.launch { store.setWifiOnly(v) }
    fun setNotify(v: Boolean) = viewModelScope.launch { store.setNotify(v) }
    fun toggleDemo(on: Boolean) = viewModelScope.launch { if (on) repo.insertDemoHistory() else repo.deleteDemo() }
    fun baselineSource(id: String?) = id?.let { if (baselines.isLocal(it)) "휴대폰 저장 기준" else "앱 기본 기준" } ?: "기준 없음"
}

@HiltViewModel
class ScanViewModel @Inject constructor(repo: FgRepository) : ViewModel() {
    val machines: StateFlow<List<Machine>> = repo.machines().stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())

    /** QR 내용 → 설비 id. 형식: "FG:<id>", "factoryguardian://machine/<id>" 또는 설비 id 그대로. */
    fun resolve(raw: String): Machine? {
        val v = raw.trim()
        val id = when {
            v.startsWith("FG:", ignoreCase = true) -> v.substring(3)
            v.contains("://machine/") -> v.substringAfter("://machine/").substringBefore('?')
            else -> v
        }.trim()
        return machines.value.firstOrNull { it.id.equals(id, ignoreCase = true) }
    }

    suspend fun awaitMachines() = machines.first { it.isNotEmpty() }
}
