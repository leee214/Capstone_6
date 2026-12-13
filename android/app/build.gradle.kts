plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.ksp)
    alias(libs.plugins.hilt)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.factoryguardian.sound"
    compileSdk = 35
    buildToolsVersion = "35.0.0"

    defaultConfig {
        applicationId = "com.factoryguardian.sound"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        buildConfigField("String", "DEFAULT_SYNC_SERVER", "\"\"")
    }

    flavorDimensions += "engine"
    productFlavors {
        create("resnet") {
            dimension = "engine"
            applicationIdSuffix = ".resnet18"
            resValue("string", "comparison_name", "압축기 점검 · ResNet-18")
        }
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".integration"
            versionNameSuffix = "-integration-auto1"
            buildConfigField("String", "DEFAULT_SYNC_SERVER", "\"http://localhost:18080/api/\"")
            ndk {
                abiFilters += listOf("arm64-v8a", "x86_64")
            }
        }
        release {
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    androidResources {
        noCompress += "glb"
    }
    testOptions {
        unitTests.all {
            // 엔진 회귀 시험은 FG_DATA_SOUND에 지정한 외부 원본 데이터 ZIP을 읽는다.
            it.systemProperty("fg.data", System.getenv("FG_DATA_SOUND") ?: "${System.getProperty("user.home")}/fg-data/sound")
            it.maxHeapSize = "2g"
        }
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.hilt.android)
    implementation(libs.androidx.hilt.navigation.compose)
    implementation(libs.sceneview)
    ksp(libs.hilt.compiler)
    implementation(libs.room.runtime)
    implementation(libs.room.ktx)
    ksp(libs.room.compiler)
    implementation(libs.work.runtime)
    implementation(libs.retrofit)
    implementation(libs.retrofit.serialization)
    implementation(libs.okhttp)
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.20.0")
    implementation(libs.serialization.json)
    implementation(libs.datastore.preferences)
    implementation(libs.camera.core)
    implementation(libs.camera.camera2)
    implementation(libs.camera.lifecycle)
    implementation(libs.camera.view)
    implementation(libs.mlkit.barcode)
    implementation(libs.mlkit.text)
    debugImplementation(libs.androidx.compose.ui.tooling)
    testImplementation(libs.junit)
}

ksp {
    arg("room.generateKotlin", "true")
}
