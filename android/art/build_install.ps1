# 디버그 APK를 빌드하고 에뮬레이터에 설치한다. 오류가 있으면 Kotlin 오류 줄만 보여준다.
# 한글 경로에서는 AGP가 빌드를 거부하므로 ASCII 정션(C:\Users\rhksd\fg-android)에서 실행한다.
$env:JAVA_HOME = "$env:USERPROFILE\fg-tools\jdk\jdk-21.0.12.1+1"
Set-Location C:\Users\rhksd\fg-android
.\gradlew.bat :app:assembleResnetDebug --console=plain 2>&1 | ForEach-Object { "$_" } | Out-File -Encoding utf8 C:\Users\rhksd\fg-tools\build.log
$errors = Select-String -Path C:\Users\rhksd\fg-tools\build.log -Pattern "e: file", "BUILD"
$errors | ForEach-Object { $_.Line -replace '.*/factoryguardian/sound/', '' }
if (Select-String -Path C:\Users\rhksd\fg-tools\build.log -Pattern "BUILD SUCCESSFUL" -Quiet) {
    & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" install -r C:\Users\rhksd\fg-android\app\build\outputs\apk\resnet\debug\app-resnet-debug.apk
}
