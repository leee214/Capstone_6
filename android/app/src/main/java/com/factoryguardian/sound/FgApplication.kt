package com.factoryguardian.sound

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import dagger.hilt.android.HiltAndroidApp

@HiltAndroidApp
class FgApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL_ANOMALY, "이상 판정", NotificationManager.IMPORTANCE_HIGH).apply { description = "점검 녹음이 이상으로 판정되면 알립니다" }
        )
    }

    companion object { const val CHANNEL_ANOMALY = "anomaly" }
}
