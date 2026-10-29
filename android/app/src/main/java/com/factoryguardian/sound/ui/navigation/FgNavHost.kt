package com.factoryguardian.sound.ui.navigation

import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.factoryguardian.sound.ui.screens.AnalyzingScreen
import com.factoryguardian.sound.ui.screens.EnrollConditionScreen
import com.factoryguardian.sound.ui.screens.EnrollInfoScreen
import com.factoryguardian.sound.ui.screens.EnrollPhotoScreen
import com.factoryguardian.sound.ui.screens.EnrollRecordScreen
import com.factoryguardian.sound.ui.screens.EnrollVerifyScreen
import com.factoryguardian.sound.ui.screens.GuideScreen
import com.factoryguardian.sound.ui.screens.HomeScreen
import com.factoryguardian.sound.ui.screens.LoginScreen
import com.factoryguardian.sound.ui.screens.MachineDetailScreen
import com.factoryguardian.sound.ui.screens.ModelScreen
import com.factoryguardian.sound.ui.screens.QualityScreen
import com.factoryguardian.sound.ui.screens.RecordScreen
import com.factoryguardian.sound.ui.screens.RepairScreen
import com.factoryguardian.sound.ui.screens.ResultScreen
import com.factoryguardian.sound.ui.screens.ScanScreen
import com.factoryguardian.sound.ui.screens.SettingsScreen
import com.factoryguardian.sound.ui.screens.SyncScreen
import com.factoryguardian.sound.ui.screens.TrendScreen

/** 화면 경로. id = 설비 ID. */
object Routes {
    const val LOGIN = "login"
    const val HOME = "home"
    const val SCAN = "scan"
    const val SYNC = "sync"
    const val SETTINGS = "settings"
    const val MACHINE = "machine/{id}"
    const val GUIDE = "guide/{id}"
    const val MODEL = "model/{id}"
    const val RECORD = "record/{id}"
    const val QUALITY = "quality/{id}"
    const val ANALYZING = "analyzing/{id}"
    const val RESULT = "result/{id}"
    const val TREND = "trend/{id}"
    const val REPAIR = "repair/{id}"
    const val ENROLL_INFO = "enroll/info"
    const val ENROLL_PHOTO = "enroll/photo"
    const val ENROLL_CONDITION = "enroll/condition"
    const val ENROLL_RECORD = "enroll/record"
    const val ENROLL_VERIFY = "enroll/verify"

    fun machine(id: String) = "machine/$id"
    fun guide(id: String) = "guide/$id"
    fun model(id: String) = "model/$id"
    fun record(id: String) = "record/$id"
    fun quality(id: String) = "quality/$id"
    fun analyzing(id: String) = "analyzing/$id"
    fun result(id: String) = "result/$id"
    fun trend(id: String) = "trend/$id"
    fun repair(id: String) = "repair/$id"
}

private val idArg = listOf(navArgument("id") { type = NavType.StringType })

@Composable
fun FgNavHost(debugRoute: String? = null, nav: NavHostController = rememberNavController()) {
    LaunchedEffect(debugRoute) {
        if (debugRoute != null && debugRoute != Routes.LOGIN) {
            nav.navigate(Routes.HOME) { popUpTo(Routes.LOGIN) { inclusive = true } }
            if (debugRoute != Routes.HOME) nav.navigate(debugRoute)
        }
    }
    NavHost(
        navController = nav,
        startDestination = Routes.LOGIN,
        enterTransition = { slideInHorizontally(tween(280)) { it / 5 } + fadeIn(tween(280)) },
        exitTransition = { fadeOut(tween(200)) },
        popEnterTransition = { fadeIn(tween(220)) },
        popExitTransition = { slideOutHorizontally(tween(260)) { it / 5 } + fadeOut(tween(260)) },
    ) {
        composable(Routes.LOGIN, enterTransition = { EnterTransition.None }, exitTransition = { ExitTransition.None }) {
            LoginScreen(onLogin = { nav.navigate(Routes.HOME) { popUpTo(Routes.LOGIN) { inclusive = true } } })
        }
        composable(Routes.HOME) {
            HomeScreen(
                onMachine = { nav.navigate(Routes.machine(it)) },
                onScan = { nav.navigate(Routes.SCAN) },
                onSync = { nav.navigate(Routes.SYNC) },
                onSettings = { nav.navigate(Routes.SETTINGS) },
                onEnroll = { nav.navigate(Routes.ENROLL_INFO) },
            )
        }
        composable(Routes.SCAN) {
            ScanScreen(onBack = { nav.popBackStack() }, onFound = { nav.navigate(Routes.machine(it)) { popUpTo(Routes.HOME) } })
        }
        composable(Routes.MACHINE, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            MachineDetailScreen(
                onBack = { nav.popBackStack() },
                onStart = { nav.navigate(Routes.model(id)) },
                onTrend = { nav.navigate(Routes.trend(id)) },
                onRepair = { nav.navigate(Routes.repair(id)) },
            )
        }
        composable(Routes.MODEL, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            ModelScreen(onBack = { nav.popBackStack() }, onGuide = { nav.navigate(Routes.guide(id)) })
        }
        composable(Routes.GUIDE, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            GuideScreen(onBack = { nav.popBackStack() }, onReady = { nav.navigate(Routes.record(id)) })
        }
        composable(Routes.RECORD, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            RecordScreen(onCancel = { nav.popBackStack() }, onDone = { nav.navigate(Routes.analyzing(id)) { popUpTo(Routes.guide(id)) } })
        }
        composable(Routes.QUALITY, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            QualityScreen(onRetry = { nav.navigate(Routes.record(id)) { popUpTo(Routes.guide(id)) } }, onBack = { nav.popBackStack() })
        }
        composable(Routes.ANALYZING, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            AnalyzingScreen(onDone = { nav.navigate(Routes.result(id)) { popUpTo(Routes.machine(id)) } })
        }
        composable(Routes.RESULT, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            ResultScreen(
                onClose = { nav.popBackStack(Routes.HOME, inclusive = false) },
                onTrend = { nav.navigate(Routes.trend(id)) },
                onRepair = { nav.navigate(Routes.repair(id)) },
                onRetry = { nav.navigate(Routes.guide(id)) },
            )
        }
        composable(Routes.TREND, idArg) { TrendScreen(onBack = { nav.popBackStack() }) }
        composable(Routes.REPAIR, idArg) { RepairScreen(onBack = { nav.popBackStack() }, onDone = { nav.popBackStack(Routes.HOME, false) }) }
        composable(Routes.SYNC) { SyncScreen(onBack = { nav.popBackStack() }) }
        composable(Routes.SETTINGS) { SettingsScreen(onBack = { nav.popBackStack() }) }
        composable(Routes.ENROLL_INFO) { EnrollInfoScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate(Routes.ENROLL_PHOTO) }) }
        composable(Routes.ENROLL_PHOTO) { EnrollPhotoScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate(Routes.ENROLL_CONDITION) }) }
        composable(Routes.ENROLL_CONDITION) { EnrollConditionScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate(Routes.ENROLL_RECORD) }) }
        composable(Routes.ENROLL_RECORD) { EnrollRecordScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate(Routes.ENROLL_VERIFY) }) }
        composable(Routes.ENROLL_VERIFY) { EnrollVerifyScreen(onBack = { nav.popBackStack() }, onDone = { nav.popBackStack(Routes.HOME, false) }) }
    }
}
