package com.slotfinder.app.service

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.slotfinder.app.engine.SlotFinderController

/** Bildirimdeki "Durdur" butonu otomasyonu durdurur. */
class StopReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        SlotFinderController.stop()
    }
}
