package com.factoryguardian.sound.di

import com.factoryguardian.sound.data.FakeInspectionRepository
import com.factoryguardian.sound.data.InspectionRepository
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/** 데이터 구현 연결. 서버 API·로컬 DB 구현이 준비되면 이 바인딩만 바꾼다. */
@Module
@InstallIn(SingletonComponent::class)
abstract class AppModule {
    @Binds
    abstract fun bindRepository(impl: FakeInspectionRepository): InspectionRepository
}
