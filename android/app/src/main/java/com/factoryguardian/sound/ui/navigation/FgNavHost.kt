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
    const val RESULT = "result/{id}?inspection={inspection}"
    const val TREND = "trend/{id}"
    const val REPAIR = "repair/{id}"
    const val ENROLL_INFO = "enroll/info?new={new}"
    const val ENROLL_PHOTO = "enroll/photo"
    const val ENROLL_CONDITION = "enroll/condition?add={add}"
    const val ENROLL_RECORD = "enroll/record?machine={machine}"
    const val ENROLL_VERIFY = "enroll/verify"

    fun machine(id: String) = "machine/$id"
    fun guide(id: String) = "guide/$id"
    fun model(id: String) = "model/$id"
    fun record(id: String) = "record/$id"
    fun quality(id: String) = "quality/$id"
    fun analyzing(id: String) = "analyzing/$id"
    fun result(id: String, inspection: String? = null) = if (inspection == null) "result/$id" else "result/$id?inspection=$inspection"
    fun trend(id: String) = "trend/$id"
    fun repair(id: String) = "repair/$id"
    const val ENROLL_NEW = "enroll/info?new=true"
    fun enrollContinue(id: String) = "enroll/record?machine=$id"
    fun enrollAddCondition(id: String) = "enroll/condition?add=$id"
}

private val idArg = listOf(navArgument("id") { type = NavType.StringType })
private fun optArg(name: String) = listOf(navArgument(name) { type = NavType.StringType; defaultValue = "" })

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
                onEnroll = { nav.navigate(Routes.ENROLL_NEW) },
                onContinueEnroll = { nav.navigate(Routes.enrollContinue(it)) },
            )
        }
        composable(Routes.SCAN) {
            ScanScreen(onBack = { nav.popBackStack() }, onFound = { nav.navigate(Routes.machine(it)) { popUpTo(Routes.HOME) } })
        }
        composable(Routes.MACHINE, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            MachineDetailScreen(
                onImported = { nav.navigate(Routes.analyzing(id)) },
                onBack = { nav.popBackStack() },
                onStart = { nav.navigate(Routes.model(id)) },
                onTrend = { nav.navigate(Routes.trend(id)) },
                onResult = { nav.navigate(Routes.result(id)) },
                onRepair = { nav.navigate(Routes.repair(id)) },
                onEnroll = { nav.navigate(Routes.enrollContinue(id)) },
                onAddCondition = { nav.navigate(Routes.enrollAddCondition(id)) },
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
            RecordScreen(
                onCancel = { nav.popBackStack() },
                onDone = { nav.navigate(Routes.analyzing(id)) { popUpTo(Routes.machine(id)) } },
                onQuality = { nav.navigate(Routes.quality(id)) { popUpTo(Routes.machine(id)) } },
            )
        }
        composable(Routes.QUALITY, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            QualityScreen(onRetry = { nav.navigate(Routes.guide(id)) { popUpTo(Routes.machine(id)) } }, onBack = { nav.popBackStack() })
        }
        composable(Routes.ANALYZING, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            AnalyzingScreen(
                onDone = { nav.navigate(Routes.result(id)) { popUpTo(Routes.machine(id)) } },
                onRetry = { nav.navigate(Routes.guide(id)) { popUpTo(Routes.machine(id)) } },
            )
        }
        composable(Routes.RESULT, idArg + optArg("inspection")) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            ResultScreen(
                onClose = { if (!nav.popBackStack()) nav.navigate(Routes.HOME) },
                onTrend = { nav.navigate(Routes.trend(id)) },
                onRepair = { nav.navigate(Routes.repair(id)) },
                onRetry = { nav.navigate(Routes.guide(id)) },
            )
        }
        composable(Routes.TREND, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            TrendScreen(onBack = { nav.popBackStack() }, onOpen = { nav.navigate(Routes.result(id, it)) })
        }
        composable(Routes.REPAIR, idArg) { e ->
            val id = e.arguments?.getString("id").orEmpty()
            RepairScreen(onBack = { nav.popBackStack() }, onDone = { nav.popBackStack(Routes.HOME, false) },
                onAfterRecord = { nav.navigate(Routes.record(id)) { popUpTo(Routes.machine(id)) } })
        }
        composable(Routes.SYNC) { SyncScreen(onBack = { nav.popBackStack() }, onSettings = { nav.navigate(Routes.SETTINGS) }) }
        composable(Routes.SETTINGS) { SettingsScreen(onBack = { nav.popBackStack() }) }
        composable(Routes.ENROLL_INFO, optArg("new")) { EnrollInfoScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate(Routes.ENROLL_PHOTO) }) }
        composable(Routes.ENROLL_PHOTO) { EnrollPhotoScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate("enroll/condition") }) }
        composable(Routes.ENROLL_CONDITION, optArg("add")) { EnrollConditionScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate("enroll/record") }) }
        composable(Routes.ENROLL_RECORD, optArg("machine")) { EnrollRecordScreen(onBack = { nav.popBackStack() }, onNext = { nav.navigate(Routes.ENROLL_VERIFY) }) }
        composable(Routes.ENROLL_VERIFY) { EnrollVerifyScreen(onBack = { nav.popBackStack() }, onDone = { nav.popBackStack(Routes.HOME, false) }) }
    }
}
