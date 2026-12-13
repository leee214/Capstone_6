package com.factoryguardian.sound.sync

import android.content.Context
import android.net.ConnectivityManager
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.factoryguardian.sound.BuildConfig
import com.factoryguardian.sound.data.BandJson
import com.factoryguardian.sound.data.BaselineStore
import com.factoryguardian.sound.data.CauseJson
import com.factoryguardian.sound.data.FgRepository
import com.factoryguardian.sound.data.SettingsStore
import com.factoryguardian.sound.data.db.FgDatabase
import com.factoryguardian.sound.data.db.UploadState
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.Path
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

// ───────────── 서버 API(앱 쪽 제안 규칙, docs/team.md) ─────────────

@Serializable
data class InspectionDto(
    val id: String, val machineId: String, val createdAt: Long, val conditionId: String, val conditionName: String,
    val t2: Double, val ucl: Double, val anomaly: Boolean, val windowT2: List<Double>, val bands: List<BandJson>,
    val causes: List<CauseJson>, val qualityScore: Int, val baselineId: String, val engineVersion: Int,
    val source: String, val inspector: String, val hasAudio: Boolean,
)

@Serializable
data class RepairDto(
    val id: String, val machineId: String, val inspectionId: String?, val createdAt: Long, val cause: String,
    val action: String, val afterInspectionId: String?, val inspector: String,
)

@Serializable
data class MachineDto(
    val id: String, val name: String, val type: String, val location: String, val model: String, val ratedSpec: String,
    val recordingPoint: String, val distanceCm: Int, val nameplate: String, val baselineId: String?,
)

@Serializable
data class EnrollClipDto(val id: String, val machineId: String, val conditionId: String, val createdAt: Long, val qualityScore: Int)

interface FgApi {
    @PUT("machines/{id}")
    suspend fun putMachine(@Path("id") id: String, @Body body: MachineDto): Response<Unit>

    @POST("inspections")
    suspend fun postInspection(@Header("Idempotency-Key") key: String, @Body body: InspectionDto): Response<Unit>

    @Multipart
    @POST("inspections/{id}/audio")
    suspend fun postInspectionAudio(@Path("id") id: String, @Part audio: MultipartBody.Part): Response<Unit>

    @POST("repairs")
    suspend fun postRepair(@Header("Idempotency-Key") key: String, @Body body: RepairDto): Response<Unit>

    @Multipart
    @POST("machines/{id}/enrollment")
    suspend fun postEnrollClip(@Path("id") id: String, @Header("Idempotency-Key") key: String, @Part meta: MultipartBody.Part, @Part audio: MultipartBody.Part): Response<Unit>

    /** 설비 정상 기준 파일(fg-baseline JSON). 아직 없으면 204/404. */
    @GET("machines/{id}/model")
    suspend fun getModel(@Path("id") id: String): Response<ResponseBody>

    /** 설비별 원인 분류기(fg-random-forest JSON, id = rf_<설비>). 원인별 수리 녹음이 쌓여 서버가 학습한 뒤에만 있다. 없으면 204/404. */
    @GET("machines/{id}/cause-model")
    suspend fun getCauseModel(@Path("id") id: String): Response<ResponseBody>

    companion object {
        private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }

        fun create(baseUrl: String): FgApi {
            val url = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
            val client = OkHttpClient.Builder()
                .connectTimeout(10, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).writeTimeout(60, TimeUnit.SECONDS).build()
            return Retrofit.Builder().baseUrl(url).client(client)
                .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                .build().create(FgApi::class.java)
        }
    }
}

// ───────────── 예약 ─────────────

@Singleton
class SyncScheduler @Inject constructor(@ApplicationContext private val context: Context, private val settings: SettingsStore) {
    private val wm get() = WorkManager.getInstance(context)

    /** 저장할 때마다 부른다. 이미 예약·실행 중이면 그 작업이 대기열 전체를 처리한다. now = 사용자가 '지금 동기화'를 누름. */
    fun enqueue(now: Boolean = false) {
        val req = OneTimeWorkRequestBuilder<SyncWorker>()
            // 통합 시험 빌드는 USB adb reverse 경로를 사용한다.
            .setConstraints(Constraints.Builder().apply {
                if (BuildConfig.DEFAULT_SYNC_SERVER.isEmpty()) setRequiredNetworkType(NetworkType.CONNECTED)
            }.build())
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
            .build()
        wm.enqueueUniqueWork(WORK, if (now) ExistingWorkPolicy.REPLACE else ExistingWorkPolicy.KEEP, req)
    }

    val running: Flow<Boolean> = wm.getWorkInfosForUniqueWorkFlow(WORK).map { list -> list.any { it.state == WorkInfo.State.RUNNING } }

    companion object { const val WORK = "fg-sync" }
}

@EntryPoint
@InstallIn(SingletonComponent::class)
interface SyncEntryPoint {
    fun db(): FgDatabase
    fun settings(): SettingsStore
    fun baselines(): BaselineStore
}

/**
 * 대기열 업로드. 순서: 새 설비 → 점검 결과(JSON) → 점검 녹음(WAV) → 수리 결과 → 등록 녹음 → 정상 기준 내려받기.
 * 같은 항목을 다시 보내도 서버가 중복 저장하지 않도록 단말에서 만든 UUID를 멱등 키로 보낸다.
 * 서버 주소가 비어 있으면 아무것도 보내지 않고 성공으로 끝낸다(항목은 대기열에 남는다).
 */
class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val ep = EntryPointAccessors.fromApplication(applicationContext, SyncEntryPoint::class.java)
        val db = ep.db()
        val settings = ep.settings()
        val s = settings.current()
        if (s.serverUrl.isBlank()) {
            settings.setSyncResult(System.currentTimeMillis(), "서버 주소가 설정되지 않아 휴대폰에 보관 중")
            return Result.success()
        }
        val api = runCatching { FgApi.create(s.serverUrl) }.getOrElse {
            settings.setSyncResult(System.currentTimeMillis(), "서버 주소 형식 오류: ${it.message}")
            return Result.success()
        }
        val metered = (applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager).isActiveNetworkMetered
        var sent = 0
        var retryable = 0
        var rejected = 0
        val json = FgRepository.json

        suspend fun send(block: suspend () -> Response<*>): Boolean? = try {
            val r = block()
            when {
                r.isSuccessful -> true
                r.code() == 408 || r.code() == 429 || r.code() >= 500 -> { retryable++; null }
                else -> { rejected++; false }
            }
        } catch (_: IOException) {
            retryable++; null
        }

        fun audioPart(file: File) = MultipartBody.Part.createFormData("audio", file.name, file.asRequestBody("audio/wav".toMediaType()))

        for (m in db.machines().pendingUpload()) {
            val ok = send { api.putMachine(m.id, MachineDto(m.id, m.name, m.type, m.location, m.model, m.ratedSpec, m.recordingPoint, m.distanceCm, m.nameplate, m.baselineId)) }
            if (ok == true) { db.machines().setUpload(m.id, UploadState.DONE); sent++ }
        }
        for (e in db.inspections().pendingUpload()) {
            var state = e.uploadState
            if (state == UploadState.PENDING) {
                val dto = InspectionDto(
                    e.id, e.machineId, e.createdAt, e.conditionId, e.conditionName, e.t2, e.ucl, e.t2 > e.ucl,
                    json.decodeFromString(ListSerializer(Double.serializer()), e.windowT2Json),
                    json.decodeFromString(ListSerializer(BandJson.serializer()), e.bandsJson),
                    json.decodeFromString(ListSerializer(CauseJson.serializer()), e.causesJson),
                    e.qualityScore, e.baselineId, e.engineVersion, e.sourceLabel, e.inspector, e.audioPath != null,
                )
                when (send { api.postInspection(e.id, dto) }) {
                    true -> { state = if (e.audioPath == null) UploadState.DONE else UploadState.META_DONE; db.inspections().setUpload(e.id, state, null); sent++ }
                    false -> db.inspections().setUpload(e.id, state, "서버가 거부함")
                    null -> db.inspections().setUpload(e.id, state, "연결 실패 · 다시 시도")
                }
            }
            if (state == UploadState.META_DONE && !(s.wifiOnlyAudio && metered)) {
                val f = e.audioPath?.let { File(it) }
                if (f == null || !f.exists()) { db.inspections().setUpload(e.id, UploadState.DONE, "녹음 파일 없음"); continue }
                when (send { api.postInspectionAudio(e.id, audioPart(f)) }) {
                    true -> { db.inspections().setUpload(e.id, UploadState.DONE, null); sent++ }
                    false -> db.inspections().setUpload(e.id, state, "녹음 업로드 거부")
                    null -> db.inspections().setUpload(e.id, state, "녹음 업로드 실패 · 다시 시도")
                }
            }
        }
        for (r in db.repairs().pendingUpload()) {
            when (send { api.postRepair(r.id, RepairDto(r.id, r.machineId, r.inspectionId, r.createdAt, r.cause, r.action, r.afterInspectionId, r.inspector)) }) {
                true -> { db.repairs().setUpload(r.id, UploadState.DONE, null); sent++ }
                false -> db.repairs().setUpload(r.id, r.uploadState, "서버가 거부함")
                null -> db.repairs().setUpload(r.id, r.uploadState, "연결 실패 · 다시 시도")
            }
        }
        if (!(s.wifiOnlyAudio && metered)) {
            for (c in db.enrollClips().pendingUpload()) {
                val f = File(c.audioPath)
                if (!f.exists()) { db.enrollClips().setUpload(c.id, UploadState.DONE, "녹음 파일 없음"); continue }
                val meta = MultipartBody.Part.createFormData("meta", null,
                    json.encodeToString(EnrollClipDto.serializer(), EnrollClipDto(c.id, c.machineId, c.conditionId, c.createdAt, c.qualityScore))
                        .toRequestBody("application/json".toMediaType()))
                when (send { api.postEnrollClip(c.machineId, c.id, meta, audioPart(f)) }) {
                    true -> { db.enrollClips().setUpload(c.id, UploadState.DONE, null); sent++ }
                    false -> db.enrollClips().setUpload(c.id, c.uploadState, "서버가 거부함")
                    null -> db.enrollClips().setUpload(c.id, c.uploadState, "연결 실패 · 다시 시도")
                }
            }
        }
        var models = 0
        var causeModels = 0
        for (m in db.machines().allOnce().filter { !it.enrolling && it.baselineId != null }) {
            try {
                val r = api.getModel(m.id)
                val body = r.body()?.string()
                if (r.isSuccessful && body != null && r.code() != 204 && ep.baselines().saveDownloaded(m.baselineId!!, body)) models++
                val cr = api.getCauseModel(m.id)
                val cBody = cr.body()?.string()
                val cId = "rf_${m.id}"
                if (cr.isSuccessful && cBody != null && cr.code() != 204 && ep.baselines().saveDownloadedForest(cId, cBody)) {
                    if (m.causeModelId != cId) db.machines().upsert(m.copy(causeModelId = cId))
                    causeModels++
                }
            } catch (_: IOException) {
                retryable++
            }
        }
        val msg = buildString {
            append("보냄 ${sent}건")
            if (models > 0) append(" · 기준 ${models}대 갱신")
            if (causeModels > 0) append(" · 원인 분류기 ${causeModels}대")
            if (retryable > 0) append(" · 연결 실패 ${retryable}건(다시 시도)")
            if (rejected > 0) append(" · 거부 ${rejected}건")
        }
        settings.setSyncResult(System.currentTimeMillis(), msg)
        return if (retryable > 0) Result.retry() else Result.success()
    }
}
