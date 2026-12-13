package com.factoryguardian.sound.data

import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.factoryguardian.sound.FgApplication
import com.factoryguardian.sound.MainActivity
import com.factoryguardian.sound.R
import com.factoryguardian.sound.audio.AudioCapture
import com.factoryguardian.sound.data.db.InspectionEntity
import com.factoryguardian.sound.engine.CompressorResNet
import com.factoryguardian.sound.engine.Dsp
import com.factoryguardian.sound.engine.QualityChecker
import com.factoryguardian.sound.engine.QualityReport
import com.factoryguardian.sound.engine.T2Engine
import com.factoryguardian.sound.engine.Wav
import com.factoryguardian.sound.sync.SyncScheduler
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import java.io.File
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/** 점검 화면들(위치 맞추기 → 녹음 → 품질 → 분석 → 결과) 사이에서 넘기는 값. */
@Singleton
class InspectionSession @Inject constructor() {
    sealed interface Mode {
        data object Inspect : Mode
        /** 수리 후 확인 녹음: 판정 후 수리 기록에 연결한다. */
        data class AfterRepair(val repairId: String) : Mode
    }

    var machineId: String? = null
    var conditionId: String? = null
    var mode: Mode = Mode.Inspect
    var recording: AudioCapture.Result? = null
    var quality: QualityReport? = null
    var lastInspectionId: String? = null
    var error: String? = null
    /** 디버그 빌드: 녹음 대신 WAV 파일로 판정(엔진 일치 시험용). 길이 검사는 하지 않는다. */
    var fromFile: Boolean = false
    /** 디버그 빌드: 시연 시나리오용 점검 시각(없으면 지금). */
    var createdAtOverride: Long? = null

    fun start(machineId: String, conditionId: String, mode: Mode = Mode.Inspect) {
        this.machineId = machineId
        this.conditionId = conditionId
        this.mode = mode
        recording = null; quality = null; error = null; fromFile = false; createdAtOverride = null
    }
}

@Singleton
class InspectionPipeline @Inject constructor(
    @ApplicationContext private val context: Context,
    private val repo: FgRepository,
    private val baselines: BaselineStore,
    private val resNet: CompressorResNet,
    private val settings: SettingsStore,
    private val session: InspectionSession,
    private val sync: SyncScheduler,
) {
    private val recordingsDir = File(context.filesDir, "recordings").apply { mkdirs() }

    fun quality(rec: AudioCapture.Result, checkLength: Boolean = true): QualityReport =
        QualityChecker.check(rec.signal, Dsp.FS, RECORD_SECONDS, rec.preRoll, rec.sourceLabel, rec.unprocessed, checkLength)

    /** 디버그: WAV 파일을 녹음처럼 넣는다(16 kHz가 아니면 resample_poly로 바꾼다). */
    fun loadFile(file: File): AudioCapture.Result {
        val a = Wav.read(file)
        val x = if (a.sampleRate == Dsp.FS) a.samples else Dsp.resamplePoly(a.samples, Dsp.FS, a.sampleRate)
        return AudioCapture.Result(x, DoubleArray(0), a.sampleRate, "파일 ${file.name} · ${a.sampleRate / 1000.0} kHz", false)
    }

    /**
     * 판정하고 저장한다. onStep(i)는 i번째 단계가 끝날 때 불린다(0 특징·T², 1 기준 비교, 2 원인·대역, 3 저장).
     * 돌려주는 값: 저장한 점검 id.
     */
    suspend fun analyze(onStep: (Int) -> Unit): String = withContext(Dispatchers.Default) {
        val machineId = checkNotNull(session.machineId) { "설비가 선택되지 않았습니다" }
        val rec = checkNotNull(session.recording) { "녹음이 없습니다" }
        val quality = session.quality ?: quality(rec, !session.fromFile)
        val m = checkNotNull(repo.machineEntity(machineId)) { "설비 $machineId 없음" }
        val baselineId = checkNotNull(m.baselineId) { "이 설비는 아직 정상 기준이 없습니다(등록 중)" }
        val engine = checkNotNull(baselines.engine(baselineId)) { "정상 기준 파일($baselineId)을 읽지 못했습니다" }
        val useResNet = CompressorResNet.appliesTo(machineId, baselineId, m.causeModelId)
        val requested = if (useResNet) CompressorResNet.operatingCondition(session.conditionId) else session.conditionId
        val cond = engine.condition(requested ?: engine.baseline.conditions.first().id)
        val started = System.nanoTime()

        val selected = engine.judge(rec.signal, cond.id)
        onStep(0)
        onStep(1)
        val forest = m.causeModelId?.let { baselines.forest(it) }
        val causes = if (useResNet) {
            val catalog = checkNotNull(forest).file
            resNet.rank(rec.signal, catalog.classes.zip(catalog.class_names).toMap())
        } else {
            forest?.rank(selected.windowFeatures).orEmpty()
        }
        val causeModel = if (useResNet) CompressorResNet.MODEL_ID else m.causeModelId
        val healthy = causes.firstOrNull { it.classId == forest?.file?.normal_class }?.probability
        val judgment = when {
            !useResNet -> selected
            cond.id == "default" -> CompressorResNet.automaticJudgment(selected, healthy) {
                baselines.engine(CompressorResNet.AMBIENT_ID)?.takeIf { it.baseline.window_len == engine.baseline.window_len }
            }
            else -> CompressorResNet.confirmReference(engine, selected, healthy)
        }
        // Keep the score, limit and condition ID of the reference that actually determined the decision.
        val referenceName = if (judgment.conditionId == cond.id || judgment.baselineId == CompressorResNet.AMBIENT_ID)
            judgment.conditionName else "${cond.name} · 재확인 기준 ${judgment.conditionName}"
        val meanMel = List(Dsp.N_MELS) { b -> judgment.windowFeatures.sumOf { it[b] } / judgment.windowFeatures.size }
        onStep(2)
        val analyzedMs = (System.nanoTime() - started) / 1_000_000

        val id = UUID.randomUUID().toString()
        val wav = File(recordingsDir, "$id.wav")
        Wav.write(wav, rec.signal, Dsp.FS)
        val json = FgRepository.json
        val entity = InspectionEntity(
            id = id, machineId = machineId, createdAt = session.createdAtOverride ?: System.currentTimeMillis(), conditionId = judgment.conditionId, conditionName = referenceName,
            t2 = judgment.t2, ucl = judgment.ucl,
            windowT2Json = json.encodeToString(ListSerializer(Double.serializer()), judgment.windowT2),
            bandsJson = json.encodeToString(ListSerializer(BandJson.serializer()), judgment.bands.map { BandJson(it.label, it.loHz, it.hiHz, it.diffDb, it.flagged) }),
            causesJson = json.encodeToString(ListSerializer(CauseJson.serializer()), causes.map { CauseJson(it.classId, it.name, it.probability, causeModel) }),
            normalProbability = healthy,
            meanMelJson = json.encodeToString(ListSerializer(Double.serializer()), meanMel),
            qualityScore = quality.score,
            qualityJson = json.encodeToString(ListSerializer(QualityJson.serializer()), quality.items.map { QualityJson(it.key, it.name, it.value, it.passed, it.guide) }),
            analyzedMs = analyzedMs, audioPath = wav.absolutePath, audioBytes = wav.length(),
            inspector = settings.current().inspector, baselineId = judgment.baselineId, engineVersion = T2Engine.ENGINE_VERSION,
            sourceLabel = rec.sourceLabel,
        )
        repo.saveInspection(entity)
        (session.mode as? InspectionSession.Mode.AfterRepair)?.let { repo.linkRepairAfter(it.repairId, id) }
        session.lastInspectionId = id
        sync.enqueue()
        if (judgment.isAnomaly && settings.current().notifyAnomaly) notifyAnomaly(m.name, judgment.t2, judgment.ucl)
        onStep(3)
        id
    }

    /** 이상 판정 알림(이 휴대폰). 알림 권한이 없으면 건너뛴다. */
    private fun notifyAnomaly(name: String, t2: Double, ucl: Double) {
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val open = PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val n = NotificationCompat.Builder(context, FgApplication.CHANNEL_ANOMALY)
            .setSmallIcon(R.drawable.ic_stat_alert).setContentTitle("이상 소리 감지 · $name")
            .setContentText("T² %.1f · 관리한계 %.1f(%.0f%%)".format(t2, ucl, t2 / ucl * 100))
            .setContentIntent(open).setAutoCancel(true).setPriority(NotificationCompat.PRIORITY_HIGH).build()
        NotificationManagerCompat.from(context).notify(name.hashCode(), n)
    }

    companion object {
        const val RECORD_SECONDS = 10.0
        const val PRE_ROLL_SECONDS = 2.0
    }
}
