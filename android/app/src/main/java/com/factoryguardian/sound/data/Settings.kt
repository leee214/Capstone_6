package com.factoryguardian.sound.data

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.factoryguardian.sound.BuildConfig
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

private val Context.dataStore by preferencesDataStore(name = "settings")

data class AppSettings(
    /** 서비스 서버 주소(예: https://fg.example.com/api/). 비어 있으면 업로드하지 않고 대기열에만 쌓는다. */
    val serverUrl: String = "",
    val inspector: String = "현장 담당자",
    val company: String = "OO정밀(주)",
    val site: String = "1공장",
    val wifiOnlyAudio: Boolean = false,
    val notifyAnomaly: Boolean = true,
    val lastSyncAt: Long = 0L,
    val lastSyncMessage: String = "",
)

@Singleton
class SettingsStore @Inject constructor(@ApplicationContext private val context: Context) {
    private object K {
        val server = stringPreferencesKey("server_url")
        val inspector = stringPreferencesKey("inspector")
        val company = stringPreferencesKey("company")
        val site = stringPreferencesKey("site")
        val wifi = booleanPreferencesKey("wifi_only_audio")
        val notify = booleanPreferencesKey("notify_anomaly")
        val lastSync = longPreferencesKey("last_sync_at")
        val lastMsg = stringPreferencesKey("last_sync_message")
    }

    val settings: Flow<AppSettings> = context.dataStore.data.map { p ->
        AppSettings(
            serverUrl = p[K.server] ?: BuildConfig.DEFAULT_SYNC_SERVER,
            inspector = p[K.inspector] ?: "현장 담당자",
            company = p[K.company] ?: "OO정밀(주)",
            site = p[K.site] ?: "1공장",
            wifiOnlyAudio = p[K.wifi] ?: false,
            notifyAnomaly = p[K.notify] ?: true,
            lastSyncAt = p[K.lastSync] ?: 0L,
            lastSyncMessage = p[K.lastMsg] ?: "",
        )
    }

    suspend fun current(): AppSettings = settings.first()

    suspend fun setServerUrl(v: String) = context.dataStore.edit { it[K.server] = v.trim() }
    suspend fun setInspector(v: String) = context.dataStore.edit { it[K.inspector] = v.trim() }
    suspend fun setWifiOnly(v: Boolean) = context.dataStore.edit { it[K.wifi] = v }
    suspend fun setNotify(v: Boolean) = context.dataStore.edit { it[K.notify] = v }
    suspend fun setSyncResult(at: Long, message: String) = context.dataStore.edit { it[K.lastSync] = at; it[K.lastMsg] = message }
}
