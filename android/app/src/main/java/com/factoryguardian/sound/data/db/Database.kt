package com.factoryguardian.sound.data.db

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

/** 업로드 상태. 결과(JSON)를 먼저 올리고 녹음(WAV)을 나중에 올린다. */
object UploadState {
    const val PENDING = 0
    const val META_DONE = 1
    const val DONE = 2
}

/** 고객 설비. 서버 연동 전에는 앱이 기본 설비를 넣고, 등록 모드에서 새 설비를 추가한다. */
@Entity(tableName = "machines")
data class MachineEntity(
    @PrimaryKey val id: String,
    val name: String,
    val type: String,
    val location: String,
    val model: String,
    val ratedSpec: String,
    val recordingPoint: String,
    /** 정상 기준 파일 id(assets/engine 또는 휴대폰 저장소). 없으면 등록 중. */
    val baselineId: String?,
    val causeModelId: String?,
    val causeTypesRequired: Int,
    val enrolling: Boolean,
    val spotPhotoPath: String? = null,
    val pinX: Float = 0.5f,
    val pinY: Float = 0.5f,
    val distanceCm: Int = 30,
    val nameplate: String = "",
    val createdAt: Long,
    val uploadState: Int = UploadState.DONE,
)

/** 등록 중인 설비의 운전 조건(기준이 생기면 조건은 기준 파일에서 읽는다). */
@Entity(tableName = "conditions", primaryKeys = ["machineId", "id"])
data class ConditionEntity(
    val machineId: String,
    val id: String,
    val name: String,
    val description: String,
    val requiredClips: Int,
    val sortOrder: Int,
)

@Entity(tableName = "inspections")
data class InspectionEntity(
    @PrimaryKey val id: String,
    val machineId: String,
    val createdAt: Long,
    val conditionId: String,
    val conditionName: String,
    val t2: Double,
    val ucl: Double,
    val windowT2Json: String,
    val bandsJson: String,
    val causesJson: String,
    val normalProbability: Double?,
    val meanMelJson: String,
    val qualityScore: Int,
    val qualityJson: String,
    val analyzedMs: Long,
    val audioPath: String?,
    val audioBytes: Long,
    val inspector: String,
    val baselineId: String,
    val engineVersion: Int,
    val sourceLabel: String,
    val demo: Boolean = false,
    val uploadState: Int = UploadState.PENDING,
    val attempts: Int = 0,
    val lastError: String? = null,
)

@Entity(tableName = "repairs")
data class RepairEntity(
    @PrimaryKey val id: String,
    val machineId: String,
    val inspectionId: String?,
    val createdAt: Long,
    val cause: String,
    val action: String,
    val photoPath: String?,
    val afterInspectionId: String?,
    val inspector: String,
    val uploadState: Int = UploadState.PENDING,
    val attempts: Int = 0,
    val lastError: String? = null,
)

/** 등록(정상 기준용) 녹음. 특징은 판정 창별 129차원을 JSON으로 저장한다. */
@Entity(tableName = "enroll_clips")
data class EnrollClipEntity(
    @PrimaryKey val id: String,
    val machineId: String,
    val conditionId: String,
    val createdAt: Long,
    val audioPath: String,
    val audioBytes: Long,
    val featuresJson: String,
    val qualityScore: Int,
    val uploadState: Int = UploadState.PENDING,
    val attempts: Int = 0,
    val lastError: String? = null,
)

@Dao
interface MachineDao {
    @Query("SELECT * FROM machines ORDER BY createdAt")
    fun all(): Flow<List<MachineEntity>>

    @Query("SELECT * FROM machines ORDER BY createdAt")
    suspend fun allOnce(): List<MachineEntity>

    @Query("SELECT * FROM machines WHERE id = :id")
    suspend fun byId(id: String): MachineEntity?

    @Query("SELECT COUNT(*) FROM machines")
    suspend fun count(): Int

    @Upsert
    suspend fun upsert(m: MachineEntity)

    @Query("SELECT * FROM machines WHERE uploadState != 2")
    suspend fun pendingUpload(): List<MachineEntity>

    @Query("UPDATE machines SET uploadState = :state WHERE id = :id")
    suspend fun setUpload(id: String, state: Int)

    @Query("SELECT * FROM conditions ORDER BY sortOrder")
    fun conditions(): Flow<List<ConditionEntity>>

    @Query("SELECT * FROM conditions WHERE machineId = :machineId ORDER BY sortOrder")
    suspend fun conditionsOf(machineId: String): List<ConditionEntity>

    @Upsert
    suspend fun upsertCondition(c: ConditionEntity)

    @Query("DELETE FROM conditions WHERE machineId = :machineId AND id = :id")
    suspend fun deleteCondition(machineId: String, id: String)
}

@Dao
interface InspectionDao {
    @Query("SELECT * FROM inspections ORDER BY createdAt")
    fun all(): Flow<List<InspectionEntity>>

    @Query("SELECT * FROM inspections WHERE id = :id")
    suspend fun byId(id: String): InspectionEntity?

    @Query("SELECT * FROM inspections WHERE id = :id")
    fun observe(id: String): Flow<InspectionEntity?>

    @Query("SELECT * FROM inspections WHERE machineId = :machineId ORDER BY createdAt DESC LIMIT 1")
    fun latestOf(machineId: String): Flow<InspectionEntity?>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(e: InspectionEntity)

    @Query("SELECT * FROM inspections WHERE uploadState != 2 AND demo = 0 ORDER BY createdAt")
    suspend fun pendingUpload(): List<InspectionEntity>

    @Query("UPDATE inspections SET uploadState = :state, attempts = attempts + 1, lastError = :error WHERE id = :id")
    suspend fun setUpload(id: String, state: Int, error: String?)

    @Query("DELETE FROM inspections WHERE demo = 1")
    suspend fun deleteDemo()

    @Query("SELECT COUNT(*) FROM inspections WHERE demo = 1")
    fun demoCount(): Flow<Int>
}

@Dao
interface RepairDao {
    @Query("SELECT * FROM repairs ORDER BY createdAt")
    fun all(): Flow<List<RepairEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(e: RepairEntity)

    @Query("SELECT * FROM repairs WHERE uploadState != 2 ORDER BY createdAt")
    suspend fun pendingUpload(): List<RepairEntity>

    @Query("UPDATE repairs SET uploadState = :state, attempts = attempts + 1, lastError = :error WHERE id = :id")
    suspend fun setUpload(id: String, state: Int, error: String?)

    @Query("UPDATE repairs SET afterInspectionId = :inspectionId WHERE id = :id")
    suspend fun linkAfter(id: String, inspectionId: String)
}

@Dao
interface EnrollClipDao {
    @Query("SELECT * FROM enroll_clips ORDER BY createdAt")
    fun all(): Flow<List<EnrollClipEntity>>

    @Query("SELECT * FROM enroll_clips WHERE machineId = :machineId AND conditionId = :conditionId ORDER BY createdAt")
    suspend fun of(machineId: String, conditionId: String): List<EnrollClipEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(e: EnrollClipEntity)

    @Query("DELETE FROM enroll_clips WHERE id = :id")
    suspend fun delete(id: String)

    @Query("SELECT * FROM enroll_clips WHERE uploadState != 2 ORDER BY createdAt")
    suspend fun pendingUpload(): List<EnrollClipEntity>

    @Query("UPDATE enroll_clips SET uploadState = :state, attempts = attempts + 1, lastError = :error WHERE id = :id")
    suspend fun setUpload(id: String, state: Int, error: String?)
}

@Database(
    entities = [MachineEntity::class, ConditionEntity::class, InspectionEntity::class, RepairEntity::class, EnrollClipEntity::class],
    version = 1,
    exportSchema = false,
)
abstract class FgDatabase : RoomDatabase() {
    abstract fun machines(): MachineDao
    abstract fun inspections(): InspectionDao
    abstract fun repairs(): RepairDao
    abstract fun enrollClips(): EnrollClipDao
}
