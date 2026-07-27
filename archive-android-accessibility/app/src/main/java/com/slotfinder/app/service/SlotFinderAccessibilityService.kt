package com.slotfinder.app.service

import android.accessibilityservice.AccessibilityService
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.slotfinder.app.data.OnFoundAction
import com.slotfinder.app.data.RefreshStrategy
import com.slotfinder.app.data.SlotConfig
import com.slotfinder.app.engine.NodeUtils
import com.slotfinder.app.engine.SlotFinderController
import com.slotfinder.app.notify.Notifier

/**
 * Otomasyonun çalıştığı erişilebilirlik servisi. Bir periyodik döngü ile ekranı tarar,
 * filtreye uyan slotu arar ve [SlotConfig.onFound] ayarına göre davranır.
 *
 * Tasarım ilkesi: yalnızca hedef uygulama önde iken ve giriş/doğrulama ekranı
 * algılanmıyorken işlem yapar. Giriş ve yüz tanımayı kullanıcı kendisi yapar.
 */
class SlotFinderAccessibilityService : AccessibilityService() {

    private val handler = Handler(Looper.getMainLooper())
    private lateinit var notifier: Notifier

    @Volatile
    private var running = false
    private var config: SlotConfig = SlotConfig()
    private var startedAt = 0L

    private val tick = object : Runnable {
        override fun run() {
            if (!running) return
            try {
                scanOnce()
            } catch (t: Throwable) {
                SlotFinderController.log("Hata: ${t.message}")
            }
            if (running) {
                handler.postDelayed(this, config.scanIntervalMs.coerceAtLeast(400))
            }
        }
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        notifier = Notifier(this)
        SlotFinderController.onServiceConnected(this)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Aktif tarama döngüsü rootInActiveWindow'u kendisi okur; burada işe gerek yok.
    }

    override fun onInterrupt() {}

    override fun onUnbind(intent: android.content.Intent?): Boolean {
        stopEngine()
        SlotFinderController.onServiceDestroyed()
        return super.onUnbind(intent)
    }

    fun startEngine(newConfig: SlotConfig) {
        config = newConfig
        running = true
        startedAt = SystemClock.elapsedRealtime()
        SlotFinderController.setRunning(true)
        val status = "Başlatıldı — ${newConfig.targetAppLabel.ifBlank { newConfig.targetPackage }} bekleniyor"
        SlotFinderController.setStatus(status)
        SlotFinderController.log(status)
        notifier.updateOngoing(status)
        handler.removeCallbacks(tick)
        handler.post(tick)
    }

    fun stopEngine() {
        running = false
        handler.removeCallbacks(tick)
        SlotFinderController.setRunning(false)
        notifier.cancelOngoing()
    }

    private fun scanOnce() {
        // Güvenlik: süre sınırı
        val maxMs = config.maxRuntimeMinutes * 60_000L
        if (config.maxRuntimeMinutes > 0 && SystemClock.elapsedRealtime() - startedAt > maxMs) {
            updateStatus("Süre doldu (${config.maxRuntimeMinutes} dk) — durduruldu")
            stopEngine()
            return
        }

        val root = rootInActiveWindow ?: run {
            updateStatus("Ekran okunamıyor, bekleniyor…")
            return
        }

        val pkg = root.packageName?.toString().orEmpty()
        if (pkg != config.targetPackage) {
            updateStatus("Hedef uygulama önde değil (şu an: ${pkg.ifEmpty { "?" }})")
            return
        }

        // Giriş / doğrulama / CAPTCHA ekranında asla işlem yapma.
        if (NodeUtils.screenContainsAny(root, config.pauseKeywords)) {
            updateStatus("Giriş/doğrulama ekranı algılandı — bekleniyor (sen tamamla)")
            return
        }

        val match = NodeUtils.findBestMatch(root, config.keywords, config.matchMode)
        if (match != null) {
            onSlotFound(match)
        } else {
            updateStatus("Slot aranıyor…")
            performRefresh(root)
        }
    }

    private fun onSlotFound(match: AccessibilityNodeInfo) {
        SlotFinderController.log("Eşleşen slot bulundu.")
        when (config.onFound) {
            OnFoundAction.NOTIFY_ONLY -> {
                updateStatus("Slot bulundu — bildirim gönderildi")
                notifier.showFound(
                    "Uygun slot bulundu!",
                    "Filtrene uyan bir slot var. Uygulamayı aç ve hemen al.",
                )
                stopEngine()
            }

            OnFoundAction.NOTIFY_CONFIRM -> {
                val ok = tapSlot(match)
                updateStatus(if (ok) "Slot açıldı — onayını bekliyor" else "Slot bulundu ama açılamadı")
                notifier.showFound(
                    "Slot açıldı — onayla!",
                    "Filtrene uyan slot seçildi. Son onay adımını sen tamamla.",
                )
                stopEngine()
            }

            OnFoundAction.AUTO_GRAB -> {
                val ok = tapSlot(match)
                SlotFinderController.log(if (ok) "Slota dokunuldu." else "Slota dokunulamadı.")
                updateStatus("Slot alınıyor — adımlar tamamlanıyor")
                running = false // ana döngüyü durdur; devam adımları kendi zamanlamasıyla
                handler.removeCallbacks(tick)
                runFollowUps(0)
            }
        }
    }

    /** AUTO_GRAB: devam butonlarına sırayla, kısa gecikmelerle dokunur. */
    private fun runFollowUps(index: Int) {
        val list = config.followUpTexts
        if (index >= list.size) {
            SlotFinderController.setRunning(false)
            updateStatus("Tamamlandı — slot alındı (kontrol et)")
            notifier.showFound(
                "Slot alındı (otomatik)",
                "Devam adımları tamamlandı. Sonucu uygulamadan kontrol et.",
            )
            notifier.cancelOngoing()
            return
        }
        handler.postDelayed({
            val text = list[index]
            val ok = clickByText(text)
            SlotFinderController.log(if (ok) "Dokunuldu: $text" else "Bulunamadı: $text")
            runFollowUps(index + 1)
        }, 1000)
    }

    private fun tapSlot(match: AccessibilityNodeInfo): Boolean {
        val target = if (config.actionButtonText.isNotBlank()) {
            NodeUtils.findNodeByText(match, config.actionButtonText)
                ?: NodeUtils.findNodeByText(rootInActiveWindow, config.actionButtonText)
                ?: match
        } else {
            match
        }
        return performClick(target)
    }

    private fun clickByText(text: String): Boolean {
        val node = NodeUtils.findNodeByText(rootInActiveWindow, text) ?: return false
        return performClick(node)
    }

    private fun performClick(node: AccessibilityNodeInfo): Boolean {
        NodeUtils.clickableSelfOrAncestor(node)?.let {
            if (it.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true
        }
        val (x, y) = NodeUtils.centerOf(node)
        if (x <= 0 && y <= 0) return false
        return dispatchGesture(NodeUtils.tapGesture(x, y), null, null)
    }

    private fun performRefresh(root: AccessibilityNodeInfo) {
        when (config.refreshStrategy) {
            RefreshStrategy.NONE -> { /* otomatik güncellenen liste */ }

            RefreshStrategy.SCROLL ->
                NodeUtils.findScrollable(root)
                    ?.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD)

            RefreshStrategy.PULL_TO_REFRESH -> {
                val dm = resources.displayMetrics
                dispatchGesture(
                    NodeUtils.pullToRefreshGesture(dm.widthPixels, dm.heightPixels),
                    null, null,
                )
            }

            RefreshStrategy.TAP_TEXT ->
                if (config.refreshTapText.isNotBlank()) clickByText(config.refreshTapText)
        }
    }

    private fun updateStatus(text: String) {
        SlotFinderController.setStatus(text)
        if (running) notifier.updateOngoing(text)
    }
}
