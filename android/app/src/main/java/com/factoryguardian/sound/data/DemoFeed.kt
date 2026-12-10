package com.factoryguardian.sound.data

/**
 * 디버그 빌드 전용 시연 입력(발표용 화면 캡처). MainActivity가 adb 인자로 정한다. 출시 빌드에서는 항상 비어 있다.
 *  - cameraImage: 카메라 미리보기 대신 보여 줄 그림(drawable id). 에뮬레이터 가상 카메라에는 설비가 없기 때문
 *  - qrCode: QR 화면에서 인식된 것으로 처리할 값(예: FG:AC-01)
 *  - align: 위치 맞추기 일치도(0~1)
 *  - micWav: 마이크 대신 실시간 속도로 흘려 넣을 WAV(16 kHz 모노, 앱 전용 저장소 경로). 에뮬레이터 마이크는 무음이기 때문
 */
object DemoFeed {
    @Volatile var cameraImage: Int = 0
    @Volatile var qrCode: String? = null
    @Volatile var align: Float? = null
    @Volatile var micWav: String? = null
}
