package com.slotfinder.app.engine

import android.content.Context
import android.provider.Settings
import android.text.TextUtils
import com.slotfinder.app.data.SlotConfig
import com.slotfinder.app.service.SlotFinderAccessibilityService
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Arayüz ile [SlotFinderAccessibilityService] arasındaki köprü. Servis bir sistem
 * bileşeni olduğu için doğrudan örneğini referansla tutar; arayüz buradaki
 * StateFlow'ları gözlemler, komutları buradan gönderir.
 */
object SlotFinderController {

    @Volatile
    internal var service: SlotFinderAccessibilityService? = null

    private val _isRunning = MutableStateFlow(false)
    val isRunning: StateFlow<Boolean> = _isRunning.asStateFlow()

    private val _status = MutableStateFlow("Hazır")
    val status: StateFlow<String> = _status.asStateFlow()

    private val _serviceConnected = MutableStateFlow(false)
    val serviceConnected: StateFlow<Boolean> = _serviceConnected.asStateFlow()

    private val _logs = MutableStateFlow<List<String>>(emptyList())
    val logs: StateFlow<List<String>> = _logs.asStateFlow()

    private val timeFmt = SimpleDateFormat("HH:mm:ss", Locale.getDefault())

    fun onServiceConnected(svc: SlotFinderAccessibilityService) {
        service = svc
        _serviceConnected.value = true
        log("Erişilebilirlik servisi bağlandı.")
    }

    fun onServiceDestroyed() {
        service = null
        _serviceConnected.value = false
        _isRunning.value = false
        setStatus("Servis kapandı")
    }

    /** Arayüzden çağrılır. Servis aktif değilse kullanıcıyı uyarır. */
    fun start(config: SlotConfig): Boolean {
        val svc = service
        if (svc == null) {
            setStatus("Önce Erişilebilirlik servisini etkinleştir")
            return false
        }
        if (!config.isValid()) {
            setStatus("Eksik ayar: hedef uygulama ve en az bir anahtar kelime gerekli")
            return false
        }
        _logs.value = emptyList()
        _isRunning.value = true
        svc.startEngine(config)
        return true
    }

    fun stop() {
        service?.stopEngine()
        _isRunning.value = false
        setStatus("Durduruldu")
    }

    internal fun setRunning(running: Boolean) {
        _isRunning.value = running
    }

    internal fun setStatus(text: String) {
        _status.value = text
    }

    internal fun log(line: String) {
        val stamped = "${timeFmt.format(Date())}  $line"
        _logs.value = (_logs.value + stamped).takeLast(MAX_LOG_LINES)
    }

    /**
     * Erişilebilirlik servisinin sistem ayarlarında etkin olup olmadığını kontrol eder.
     * (Servis sınıfı henüz hiç bağlanmamış olabilir; bu yüzden sistem ayarına bakarız.)
     */
    fun isAccessibilityEnabled(context: Context): Boolean {
        val expected = "${context.packageName}/${SlotFinderAccessibilityService::class.java.name}"
        val enabledServices = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES,
        ) ?: return false
        val splitter = TextUtils.SimpleStringSplitter(':')
        splitter.setString(enabledServices)
        while (splitter.hasNext()) {
            if (splitter.next().equals(expected, ignoreCase = true)) return true
        }
        return false
    }

    private const val MAX_LOG_LINES = 100
}
