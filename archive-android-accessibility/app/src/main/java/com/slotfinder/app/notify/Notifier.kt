package com.slotfinder.app.notify

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.RingtoneManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.slotfinder.app.R
import com.slotfinder.app.service.StopReceiver
import com.slotfinder.app.ui.MainActivity

/** Çalışma durumu ve "slot bulundu" bildirimlerini yönetir. */
class Notifier(private val context: Context) {

    private val manager =
        context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

    init {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            manager.createNotificationChannel(
                NotificationChannel(
                    CHANNEL_RUNNING,
                    "Çalışma durumu",
                    NotificationManager.IMPORTANCE_LOW,
                ).apply { description = "Otomasyon çalışırken gösterilen kalıcı bildirim" }
            )
            manager.createNotificationChannel(
                NotificationChannel(
                    CHANNEL_FOUND,
                    "Slot bulundu",
                    NotificationManager.IMPORTANCE_HIGH,
                ).apply {
                    description = "Uygun bir slot bulunduğunda yüksek öncelikli uyarı"
                    enableVibration(true)
                    vibrationPattern = longArrayOf(0, 400, 200, 400)
                }
            )
        }
    }

    /** Otomasyon çalışırken gösterilen, durdurma butonlu kalıcı bildirim. */
    fun ongoing(status: String): android.app.Notification {
        val openIntent = PendingIntent.getActivity(
            context, 0,
            Intent(context, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            pendingFlags(),
        )
        val stopIntent = PendingIntent.getBroadcast(
            context, 1,
            Intent(context, StopReceiver::class.java),
            pendingFlags(),
        )
        return NotificationCompat.Builder(context, CHANNEL_RUNNING)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .setContentTitle("Slot Finder çalışıyor")
            .setContentText(status)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setContentIntent(openIntent)
            .addAction(0, "Durdur", stopIntent)
            .build()
    }

    fun updateOngoing(status: String) {
        if (NotificationManagerCompat.from(context).areNotificationsEnabled()) {
            manager.notify(ID_ONGOING, ongoing(status))
        }
    }

    fun showFound(title: String, text: String) {
        val openIntent = PendingIntent.getActivity(
            context, 2,
            Intent(context, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            pendingFlags(),
        )
        val sound = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        val notif = NotificationCompat.Builder(context, CHANNEL_FOUND)
            .setSmallIcon(R.drawable.ic_stat_notify)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setVibrate(longArrayOf(0, 400, 200, 400))
            .setSound(sound)
            .setAutoCancel(true)
            .setContentIntent(openIntent)
            .build()
        if (NotificationManagerCompat.from(context).areNotificationsEnabled()) {
            manager.notify(ID_FOUND, notif)
        }
    }

    fun cancelOngoing() = manager.cancel(ID_ONGOING)

    private fun pendingFlags(): Int =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        } else {
            PendingIntent.FLAG_UPDATE_CURRENT
        }

    companion object {
        const val CHANNEL_RUNNING = "running"
        const val CHANNEL_FOUND = "found"
        const val ID_ONGOING = 1
        const val ID_FOUND = 2
    }
}
