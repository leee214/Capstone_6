package com.factoryguardian.sound.ui.screens

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.factoryguardian.sound.data.InspectionRepository
import com.factoryguardian.sound.data.Machine
import com.factoryguardian.sound.data.PendingUpload
import com.factoryguardian.sound.data.UserProfile
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import javax.inject.Inject

@HiltViewModel
class HomeViewModel @Inject constructor(private val repo: InspectionRepository) : ViewModel() {
    val user: UserProfile = repo.user
    val machines: StateFlow<List<Machine>> = repo.machines().stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
    val pending: StateFlow<List<PendingUpload>> = repo.pendingUploads().stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
}

/** 설비 한 대에 딸린 화면들(상세·안내·녹음·결과·추세·수리)이 함께 쓴다. 경로 인자 id로 설비를 찾는다. */
@HiltViewModel
class MachineViewModel @Inject constructor(
    private val repo: InspectionRepository,
    savedState: SavedStateHandle,
) : ViewModel() {
    private val id: String = savedState.get<String>("id") ?: "AC-01"
    val machine: Machine? = repo.machine(id)
    val result = repo.result(id)
    val causeOptions = repo.causeOptions(id)
    fun quality(failed: Boolean) = repo.qualityChecks(failed)
}

@HiltViewModel
class SyncViewModel @Inject constructor(repo: InspectionRepository) : ViewModel() {
    val user = repo.user
    val pending: StateFlow<List<PendingUpload>> = repo.pendingUploads().stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
}
