package com.factoryguardian.sound.data

import com.factoryguardian.sound.data.db.ConditionEntity
import com.factoryguardian.sound.data.db.EnrollClipEntity
import com.factoryguardian.sound.data.db.FgDatabase
import com.factoryguardian.sound.data.db.InspectionEntity
import com.factoryguardian.sound.data.db.MachineEntity
import com.factoryguardian.sound.data.db.RepairEntity
import com.factoryguardian.sound.data.db.UploadState
import com.factoryguardian.sound.engine.Dsp
import com.factoryguardian.sound.engine.Enrollment
import com.factoryguardian.sound.engine.CompressorResNet
import com.factoryguardian.sound.engine.T2Engine
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale
import javax.inject.Inject
import javax.inject.Singleton

@Serializable data class BandJson(val label: String, val loHz: Double, val hiHz: Double, val diffDb: Double, val flagged: Boolean)
@Serializable data class CauseJson(val id: String, val name: String, val p: Double, val model: String? = null)
@Serializable data class QualityJson(val key: String, val name: String, val value: String, val passed: Boolean, val guide: String)

/** 화면이 쓰는 데이터 창구. 로컬 DB(Room)와 설비 기준 파일을 합쳐 화면 모델을 만든다. 서버 연동은 sync 패키지가 맡는다. */
@Singleton
class FgRepository @Inject constructor(
    private val db: FgDatabase,
    private val baselines: BaselineStore,
    private val settings: SettingsStore,
) {
    private val seedLock = Mutex()
    private var seeded = false

    val user: Flow<UserProfile> = settings.settings.map { UserProfile(it.inspector, it.company, it.site, "설비 보전팀") }

    // ───────────── 설비 ─────────────

    fun machines(): Flow<List<Machine>> = combine(
        db.machines().all(), db.machines().conditions(), db.inspections().all(), db.repairs().all(), db.enrollClips().all(),
    ) { ms, conds, insps, repairs, clips ->
        ms.map { toMachine(it, conds, insps, repairs, clips) }.sortedWith(compareBy({ it.status.order }, { it.id }))
    }.onStart { ensureSeeded() }

    fun machine(id: String): Flow<Machine?> = machines().map { list -> list.firstOrNull { it.id == id } }

    private fun toMachine(
        e: MachineEntity, conds: List<ConditionEntity>, insps: List<InspectionEntity>, repairs: List<RepairEntity>, clips: List<EnrollClipEntity>,
    ): Machine {
        val engine = e.baselineId?.let { runCatching { baselines.engine(it) }.getOrNull() }
        val history = insps.filter { it.machineId == e.id }.map { it.toRecord() }
        val conditions = if (engine != null && !e.enrolling) {
            engine.baseline.conditions.filterNot { CompressorResNet.isLegacyPreset(it.id) }.map {
                OperatingCondition(it.id, it.name, it.detail.ifBlank { engine.baseline.title }, it.enrolled, it.enrolled, it.ucl)
            }
        } else {
            conds.filter { it.machineId == e.id }.map { c ->
                OperatingCondition(c.id, c.name, c.description, clips.count { it.machineId == e.id && it.conditionId == c.id }, c.requiredClips)
            }
        }
        val last = history.lastOrNull()
        val status = when {
            e.enrolling -> MachineStatus.ENROLLING
            last == null -> MachineStatus.UNCHECKED
            last.isAnomaly -> MachineStatus.ANOMALY
            last.t2 > last.ucl * CAUTION_RATIO -> MachineStatus.CAUTION
            else -> MachineStatus.NORMAL
        }
        val forest = e.causeModelId?.let { runCatching { baselines.forest(it) }.getOrNull() }
        val collected = forest?.file?.classes?.count { it != forest.file.normal_class }
            ?: repairs.filter { it.machineId == e.id }.map { it.cause }.distinct().size
        return Machine(
            id = e.id, name = e.name, type = e.type, location = e.location, model = e.model, ratedSpec = e.ratedSpec,
            recordingPoint = e.recordingPoint, status = status,
            stage = if (forest != null) ServiceStage.CAUSE_MODEL else ServiceStage.BASELINE,
            lastInspected = when {
                e.enrolling -> "등록 진행 중"
                last == null -> "점검 기록 없음"
                else -> last.dateLabel
            },
            conditions = conditions, history = history,
            causeTypesCollected = minOf(collected, e.causeTypesRequired), causeTypesRequired = e.causeTypesRequired,
            baselineId = e.baselineId, baselineTitle = engine?.baseline?.title, causeModelId = e.causeModelId,
            spotPhotoPath = e.spotPhotoPath, pinX = e.pinX, pinY = e.pinY, distanceCm = e.distanceCm,
        )
    }

    private fun InspectionEntity.toRecord() = InspectionRecord(
        id = id, createdAt = createdAt, dateLabel = dateLabel(createdAt), conditionId = conditionId, conditionName = conditionName,
        t2 = t2.toFloat(), ucl = ucl.toFloat(), inspector = inspector, synced = uploadState == UploadState.DONE, demo = demo,
    )

    suspend fun machineEntity(id: String): MachineEntity? { ensureSeeded(); return db.machines().byId(id) }
    suspend fun allMachineEntities(): List<MachineEntity> { ensureSeeded(); return db.machines().allOnce() }

    // ───────────── 판정 결과 ─────────────

    fun latestResult(machineId: String): Flow<InspectionResult?> = combine(machine(machineId), db.inspections().latestOf(machineId)) { m, e ->
        if (m == null || e == null) null else toResult(m, e)
    }

    fun result(machineId: String, inspectionId: String): Flow<InspectionResult?> = combine(machine(machineId), db.inspections().observe(inspectionId)) { m, e ->
        if (m == null || e == null) null else toResult(m, e)
    }

    private fun toResult(m: Machine, e: InspectionEntity): InspectionResult {
        val engine = runCatching { baselines.engine(e.baselineId) }.getOrNull()
        val bands = json.decodeFromString(ListSerializer(BandJson.serializer()), e.bandsJson)
        val causes = json.decodeFromString(ListSerializer(CauseJson.serializer()), e.causesJson)
        val mel = json.decodeFromString(ListSerializer(Double.serializer()), e.meanMelJson)
        val cond = m.conditions.firstOrNull { it.id == e.conditionId }?.copy(name = e.conditionName)
            ?: OperatingCondition(e.conditionId, e.conditionName, "", 0, 0, e.ucl)
        val baseMel = engine?.let { en ->
            val c = en.condition(e.conditionId)
            List(Dsp.N_MELS) { en.baseline.feature_mean[it] + c.center[it] * en.baseline.feature_scale[it] }
        }
        val (bs, cs) = spectra(baseMel ?: mel, mel)
        val top = bands.filter { it.flagged }.maxByOrNull { kotlin.math.abs(it.diffDb) }
        val anomaly = e.t2 > e.ucl
        val first = causes.firstOrNull()?.takeIf {
            it.model in setOf("compressor-initial-a-rf300", CompressorResNet.MODEL_ID) &&
                (e.conditionId == "default" || e.conditionId == CompressorResNet.AMBIENT_ID)
        }
        // The supplemental reference can only be reached after a default T² alarm.
        val originalAlarm = anomaly || e.baselineId == CompressorResNet.AMBIENT_ID
        return InspectionResult(
            id = e.id, machine = m, condition = cond, createdLabel = dateLabel(e.createdAt), createdAt = e.createdAt,
            t2 = e.t2.toFloat(), ucl = e.ucl.toFloat(),
            windowT2 = json.decodeFromString(ListSerializer(Double.serializer()), e.windowT2Json).map { it.toFloat() },
            bands = bands.map { BandDiff(it.label, it.diffDb.toFloat(), it.flagged) },
            causes = causes.filter { it.id != NORMAL_CLASS }.take(3).map { CauseCandidate(it.name, it.p.toFloat(), checkItems(it.id), it.id) },
            normalProbability = e.normalProbability?.toFloat(),
            comparisonTop = first?.name,
            comparisonGated = first?.let {
                when {
                    !originalAlarm -> "정상"
                    it.id == NORMAL_CLASS -> "원인 확인 중"
                    else -> it.name
                }
            },
            baseChecklist = baseChecklist(anomaly, bands),
            qualityScore = e.qualityScore, analyzedOnDeviceMs = e.analyzedMs.toInt(),
            baselineSpectrum = bs, currentSpectrum = cs,
            flaggedRange = top?.let { (it.loHz / 8000.0).toFloat()..(minOf(it.hiHz, 8000.0) / 8000.0).toFloat() },
            synced = e.uploadState == UploadState.DONE, sourceLabel = e.sourceLabel, demo = e.demo,
        )
    }

    /** 멜 대역 값을 0~8 kHz 선형 축 64점으로 옮기고 두 곡선을 함께 0~1로 정규화한다. */
    private fun spectra(base: List<Double>, cur: List<Double>): Pair<List<Float>, List<Float>> {
        val centers = DoubleArray(Dsp.N_MELS) { Dsp.melEdges[it + 1] }
        fun interp(v: List<Double>) = List(64) { k ->
            val f = 8000.0 * k / 63
            when {
                f <= centers.first() -> v.first()
                f >= centers.last() -> v.last()
                else -> {
                    val i = centers.indexOfFirst { it >= f }
                    val t = (f - centers[i - 1]) / (centers[i] - centers[i - 1])
                    v[i - 1] + (v[i] - v[i - 1]) * t
                }
            }
        }
        val b = interp(base)
        val c = interp(cur)
        val lo = minOf(b.min(), c.min())
        val hi = maxOf(b.max(), c.max())
        val span = if (hi - lo < 1e-9) 1.0 else hi - lo
        fun norm(v: List<Double>) = v.map { (0.05 + 0.9 * (it - lo) / span).toFloat() }
        return norm(b) to norm(c)
    }

    private fun baseChecklist(anomaly: Boolean, bands: List<BandJson>): List<String> {
        if (!anomaly) return listOf("정기 점검 주기에 맞춰 같은 위치·조건으로 다시 녹음")
        val out = bands.filter { it.flagged }.sortedByDescending { kotlin.math.abs(it.diffDb) }.map {
            val dir = if (it.diffDb > 0) "커짐" else "작아짐"
            "${it.label} 대역 소리가 %.1f dB %s: 관련될 수 있는 부분(%s) 확인".format(kotlin.math.abs(it.diffDb), dir, bandHint(it.loHz))
        }.toMutableList()
        out += "녹음 위치·운전 조건이 등록 때와 같은지 확인하고 다시 녹음"
        out += "볼트 체결·진동·이상 발열 확인"
        return out
    }

    private fun bandHint(loHz: Double) = when {
        loHz < 1000 -> "회전체 불균형·체결 풀림·벨트"
        loHz < 2000 -> "베어링·기어 맞물림"
        loHz < 4000 -> "밸브 누설·마찰"
        else -> "고속 마찰·공기 누설"
    }

    // ───────────── 저장 ─────────────

    suspend fun saveInspection(e: InspectionEntity) = db.inspections().insert(e)
    suspend fun inspection(id: String) = db.inspections().byId(id)

    suspend fun saveRepair(e: RepairEntity) = db.repairs().insert(e)
    suspend fun linkRepairAfter(repairId: String, inspectionId: String) = db.repairs().linkAfter(repairId, inspectionId)

    suspend fun saveEnrollClip(e: EnrollClipEntity) = db.enrollClips().insert(e)
    suspend fun deleteEnrollClip(id: String) = db.enrollClips().delete(id)
    suspend fun enrollClips(machineId: String, conditionId: String) = db.enrollClips().of(machineId, conditionId)
    fun allEnrollClips() = db.enrollClips().all()

    suspend fun saveMachine(e: MachineEntity) = db.machines().upsert(e)
    suspend fun saveCondition(c: ConditionEntity) = db.machines().upsertCondition(c)
    suspend fun deleteCondition(machineId: String, id: String) = db.machines().deleteCondition(machineId, id)
    suspend fun conditionsOf(machineId: String) = db.machines().conditionsOf(machineId)

    fun causeOptions(m: Machine?): List<String> {
        val forest = m?.causeModelId?.let { runCatching { baselines.forest(it) }.getOrNull() }
        val base = forest?.file?.let { f -> f.class_names.filterIndexed { i, _ -> f.classes[i] != f.normal_class } }
            ?: when {
                m?.type?.contains("송풍기") == true || m?.type?.contains("팬") == true -> listOf("베어링 손상", "임펠러 불균형·오염", "벨트 이상", "모터 이상")
                m?.type?.contains("기어") == true -> listOf("기어 치면 손상", "베어링 손상", "윤활 부족", "축 정렬 불량")
                else -> listOf("베어링 손상", "체결 풀림", "윤활 부족")
            }
        return base + "이상 없음(오경보)" + "기타(직접 입력)"
    }

    // ───────────── 동기화 대기열 ─────────────

    fun pendingUploads(): Flow<List<PendingUpload>> = combine(
        db.machines().all(), db.inspections().all(), db.repairs().all(), db.enrollClips().all(),
    ) { ms, insps, repairs, clips ->
        val name = ms.associate { it.id to it.name }
        val out = mutableListOf<PendingUpload>()
        ms.filter { it.uploadState != UploadState.DONE }.forEach {
            out += PendingUpload("M-${it.id}", it.name, "새 설비 등록 정보", dateLabel(it.createdAt), "")
        }
        insps.filter { it.uploadState != UploadState.DONE && !it.demo }.forEach {
            out += PendingUpload(it.id, name[it.machineId] ?: it.machineId,
                if (it.uploadState == UploadState.META_DONE) "점검 녹음(판정은 전송됨)" else "점검 녹음 · 판정",
                dateLabel(it.createdAt), sizeLabel(it.audioBytes), it.lastError)
        }
        repairs.filter { it.uploadState != UploadState.DONE }.forEach {
            out += PendingUpload(it.id, name[it.machineId] ?: it.machineId, "수리 결과 · ${it.cause}", dateLabel(it.createdAt), "", it.lastError)
        }
        clips.filter { it.uploadState != UploadState.DONE }.groupBy { it.machineId }.forEach { (mid, list) ->
            out += PendingUpload("E-$mid", name[mid] ?: mid, "등록 녹음 ${list.size}건", dateLabel(list.last().createdAt),
                sizeLabel(list.sumOf { it.audioBytes }), list.firstNotNullOfOrNull { it.lastError })
        }
        out
    }

    fun demoCount() = db.inspections().demoCount()
    suspend fun deleteDemo() = db.inspections().deleteDemo()

    /** 화면 시연용 예시 점검 기록(실제 판정이 아님, 화면에 '예시'로 표시). AC-01의 지난 점검 추세를 보여 줄 때 쓴다. */
    suspend fun insertDemoHistory() {
        val engine = baselines.engine("compressor_iit") ?: return
        val ucl = engine.condition("default").ucl
        val values = listOf(92.0, 101.0, 96.0, 108.0, 99.0, 112.0, 118.0, 109.0, 131.0, 147.0, 158.0)
        val day = 24L * 3600 * 1000
        val now = System.currentTimeMillis()
        val mel = List(Dsp.N_MELS) { engine.baseline.feature_mean[it] }
        values.forEachIndexed { i, v ->
            db.inspections().insert(
                InspectionEntity(
                    id = "demo-$i", machineId = "AC-01", createdAt = now - (values.size - i) * 7 * day, conditionId = "default",
                    conditionName = "단일 운전 조건", t2 = v, ucl = ucl, windowT2Json = "[$v]", bandsJson = "[]", causesJson = "[]",
                    normalProbability = null, meanMelJson = json.encodeToString(ListSerializer(Double.serializer()), mel), qualityScore = 100,
                    qualityJson = "[]", analyzedMs = 0, audioPath = null, audioBytes = 0, inspector = "예시", baselineId = "compressor_iit",
                    engineVersion = T2Engine.ENGINE_VERSION, sourceLabel = "예시 기록", demo = true, uploadState = UploadState.DONE,
                )
            )
        }
    }

    // ───────────── 초기 설비 ─────────────

    /** 첫 실행 때 서비스 계약 설비(서버 연동 전 기본값)를 넣는다. 정상 기준은 assets/engine의 실측 기준 파일. */
    suspend fun ensureSeeded() = seedLock.withLock {
        if (seeded) return@withLock
        if (db.machines().count() == 0) {
            val t = System.currentTimeMillis()
            SEED.forEachIndexed { i, m -> db.machines().upsert(m.copy(createdAt = t + i)) }
            listOf(
                ConditionEntity("FN-14", "high", "고속", "인버터 60 Hz", Enrollment.MIN_CLIPS_NEW_MACHINE, 0),
                ConditionEntity("FN-14", "mid", "중속", "인버터 45 Hz", Enrollment.MIN_CLIPS_CONDITION, 1),
            ).forEach { db.machines().upsertCondition(it) }
        }
        seeded = true
    }

    companion object {
        const val CAUTION_RATIO = 0.85f
        const val NORMAL_CLASS = "Healthy"
        val json = T2Engine.json

        private val SEED = listOf(
            MachineEntity("AC-01", "공기압축기 1호기", "공기압축기", "1공장 A동 · 압축기실", "1단 왕복동 · 5 HP", "1,440 rpm · 0~35 kg/cm²",
                "흡입 밸브 커버 위 30 cm", "compressor_iit", "rf_compressor", 7, false, createdAt = 0),
            MachineEntity("FN-12", "배기 송풍기 FN-12", "원심 송풍기", "2공장 · 도장 부스 배기", "터보형 원심 · 7.5 kW", "1,780 rpm · 160 m³/min",
                "흡입구 보호망 정면 50 cm", "fan_dcase", null, 5, false, distanceCm = 50, createdAt = 0),
            MachineEntity("AC-02", "공기압축기 2호기", "공기압축기", "1공장 A동 · 압축기실", "1단 왕복동 · 5 HP", "1,440 rpm · 0~35 kg/cm²",
                "흡입 밸브 커버 정면 30 cm", "compressor_iit", "rf_compressor", 7, false, createdAt = 0),
            MachineEntity("GB-07", "컨베이어 기어박스 GB-07", "기어 감속기", "2공장 · 포장 라인", "헬리컬 2단 · 감속비 1:20", "입력 1,800 rpm",
                "상부 하우징 앞면 20 cm", "gearbox_dcase", null, 4, false, distanceCm = 20, createdAt = 0),
            MachineEntity("FN-14", "급기 송풍기 FN-14", "원심 송풍기", "2공장 · 도장 부스 급기", "터보형 원심 · 7.5 kW", "1,780 rpm",
                "흡입구 보호망 정면 50 cm", null, null, 4, true, distanceCm = 50, createdAt = 0),
        )

        fun checkItems(classId: String): List<String> = when (classId) {
            "LIV" -> listOf("흡입 밸브 시트·스프링 마모 확인", "밸브 커버 가스켓 누설 확인")
            "LOV" -> listOf("토출 밸브 시트 이물질·마모 확인", "토출 측 압력 저하 확인")
            "NRV" -> listOf("역지 밸브 작동·역류 확인")
            "Piston" -> listOf("크랭크실 블로바이·오일 소모 확인", "피스톤 링 마모 확인")
            "Bearing" -> listOf("베어링 온도·윤활 상태 확인", "축 유격 확인")
            "Flywheel" -> listOf("플라이휠 체결·균열 확인")
            "Riderbelt" -> listOf("벨트 장력·마모·정렬 확인")
            else -> emptyList()
        }

        private val timeFmt = SimpleDateFormat("HH:mm", Locale.KOREA)
        private val dayFmt = SimpleDateFormat("M/d HH:mm", Locale.KOREA)

        fun dateLabel(t: Long): String {
            val c = Calendar.getInstance().apply { timeInMillis = t }
            val now = Calendar.getInstance()
            val sameYear = c.get(Calendar.YEAR) == now.get(Calendar.YEAR)
            val d = now.get(Calendar.DAY_OF_YEAR) - c.get(Calendar.DAY_OF_YEAR)
            return when {
                sameYear && d == 0 -> "오늘 ${timeFmt.format(t)}"
                sameYear && d == 1 -> "어제 ${timeFmt.format(t)}"
                else -> dayFmt.format(t)
            }
        }

        fun sizeLabel(bytes: Long) = when {
            bytes <= 0 -> ""
            bytes < 1024 * 1024 -> "${bytes / 1024} KB"
            else -> "%.1f MB".format(bytes / 1024.0 / 1024.0)
        }
    }
}
