package com.factoryguardian.sound.di

import android.content.Context
import androidx.room.Room
import com.factoryguardian.sound.data.db.FgDatabase
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

/** 데이터 구현 연결. 로컬 DB는 휴대폰 저장소(앱 전용)에 둔다. */
@Module
@InstallIn(SingletonComponent::class)
object AppModule {
    @Provides
    @Singleton
    fun database(@ApplicationContext context: Context): FgDatabase =
        Room.databaseBuilder(context, FgDatabase::class.java, "factory-guardian.db").build()
}
