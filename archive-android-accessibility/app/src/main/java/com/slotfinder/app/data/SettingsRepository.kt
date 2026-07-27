package com.slotfinder.app.data

import android.content.Context
import android.content.SharedPreferences

/**
 * [SlotConfig]'i SharedPreferences üzerinde kalıcı tutar. Tek profil yeterli olduğu
 * için sade tutuldu.
 */
class SettingsRepository(context: Context) {

    private val prefs: SharedPreferences =
        context.applicationContext.getSharedPreferences("slot_finder_config", Context.MODE_PRIVATE)

    fun load(): SlotConfig = SlotConfig(
        targetPackage = prefs.getString(KEY_PACKAGE, "") ?: "",
        targetAppLabel = prefs.getString(KEY_LABEL, "") ?: "",
        keywords = prefs.getString(KEY_KEYWORDS, "").toList(),
        matchMode = prefs.getString(KEY_MATCH_MODE, MatchMode.ALL.name).toEnum(MatchMode.ALL),
        actionButtonText = prefs.getString(KEY_ACTION_TEXT, "") ?: "",
        followUpTexts = prefs.getString(KEY_FOLLOWUP, "").toList(),
        refreshStrategy = prefs.getString(KEY_REFRESH, RefreshStrategy.NONE.name)
            .toEnum(RefreshStrategy.NONE),
        refreshTapText = prefs.getString(KEY_REFRESH_TEXT, "") ?: "",
        scanIntervalMs = prefs.getLong(KEY_INTERVAL, 1500),
        onFound = prefs.getString(KEY_ON_FOUND, OnFoundAction.NOTIFY_CONFIRM.name)
            .toEnum(OnFoundAction.NOTIFY_CONFIRM),
        maxRuntimeMinutes = prefs.getInt(KEY_MAX_RUNTIME, 30),
    )

    fun save(config: SlotConfig) {
        prefs.edit().apply {
            putString(KEY_PACKAGE, config.targetPackage)
            putString(KEY_LABEL, config.targetAppLabel)
            putString(KEY_KEYWORDS, config.keywords.joinToString("\n"))
            putString(KEY_MATCH_MODE, config.matchMode.name)
            putString(KEY_ACTION_TEXT, config.actionButtonText)
            putString(KEY_FOLLOWUP, config.followUpTexts.joinToString("\n"))
            putString(KEY_REFRESH, config.refreshStrategy.name)
            putString(KEY_REFRESH_TEXT, config.refreshTapText)
            putLong(KEY_INTERVAL, config.scanIntervalMs)
            putString(KEY_ON_FOUND, config.onFound.name)
            putInt(KEY_MAX_RUNTIME, config.maxRuntimeMinutes)
        }.apply()
    }

    private fun String?.toList(): List<String> =
        this?.split("\n", ",")?.map { it.trim() }?.filter { it.isNotEmpty() } ?: emptyList()

    private inline fun <reified T : Enum<T>> String?.toEnum(default: T): T =
        try {
            if (this == null) default else enumValueOf<T>(this)
        } catch (e: IllegalArgumentException) {
            default
        }

    private companion object {
        const val KEY_PACKAGE = "package"
        const val KEY_LABEL = "label"
        const val KEY_KEYWORDS = "keywords"
        const val KEY_MATCH_MODE = "match_mode"
        const val KEY_ACTION_TEXT = "action_text"
        const val KEY_FOLLOWUP = "followup"
        const val KEY_REFRESH = "refresh"
        const val KEY_REFRESH_TEXT = "refresh_text"
        const val KEY_INTERVAL = "interval"
        const val KEY_ON_FOUND = "on_found"
        const val KEY_MAX_RUNTIME = "max_runtime"
    }
}
