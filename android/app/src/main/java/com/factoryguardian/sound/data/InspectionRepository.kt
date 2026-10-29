package com.factoryguardian.sound.data

import kotlinx.coroutines.flow.Flow

/**
 * 앱이 쓰는 데이터 창구. 화면은 이 인터페이스만 알고, 실제 구현(가짜 데이터 / 서버 API + 로컬 DB)은 DI로 바꿔 끼운다.
 * 서버 API 명세는 서버 담당과 합의한 연결 규칙(docs/team.md)을 따른다.
 */
interface InspectionRepository {
    val user: UserProfile
    fun machines(): Flow<List<Machine>>
    fun machine(id: String): Machine?
    fun result(machineId: String): InspectionResult?
    fun qualityChecks(failed: Boolean): List<QualityCheck>
    fun pendingUploads(): Flow<List<PendingUpload>>
    fun causeOptions(machineId: String): List<String>
}
