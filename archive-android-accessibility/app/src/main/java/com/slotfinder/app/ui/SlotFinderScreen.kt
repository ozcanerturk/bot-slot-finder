package com.slotfinder.app.ui

import android.content.Intent
import android.content.pm.PackageManager
import android.provider.Settings
import android.widget.Toast
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.DisposableEffect
import com.slotfinder.app.data.MatchMode
import com.slotfinder.app.data.OnFoundAction
import com.slotfinder.app.data.RefreshStrategy
import com.slotfinder.app.data.SettingsRepository
import com.slotfinder.app.data.SlotConfig
import com.slotfinder.app.engine.SlotFinderController
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

data class AppItem(val label: String, val pkg: String)

@Composable
fun SlotFinderScreen() {
    val context = LocalContext.current
    val repo = remember { SettingsRepository(context) }
    val initial = remember { repo.load() }

    var pkg by remember { mutableStateOf(initial.targetPackage) }
    var label by remember { mutableStateOf(initial.targetAppLabel) }
    var keywords by remember { mutableStateOf(initial.keywords.joinToString("\n")) }
    var matchMode by remember { mutableStateOf(initial.matchMode) }
    var actionText by remember { mutableStateOf(initial.actionButtonText) }
    var followUps by remember { mutableStateOf(initial.followUpTexts.joinToString("\n")) }
    var refresh by remember { mutableStateOf(initial.refreshStrategy) }
    var refreshText by remember { mutableStateOf(initial.refreshTapText) }
    var interval by remember { mutableStateOf(initial.scanIntervalMs.toString()) }
    var onFound by remember { mutableStateOf(initial.onFound) }
    var maxRuntime by remember { mutableStateOf(initial.maxRuntimeMinutes.toString()) }
    var showPicker by remember { mutableStateOf(false) }

    val running by SlotFinderController.isRunning.collectAsStateWithLifecycle()
    val status by SlotFinderController.status.collectAsStateWithLifecycle()
    val connected by SlotFinderController.serviceConnected.collectAsStateWithLifecycle()
    val logs by SlotFinderController.logs.collectAsStateWithLifecycle()

    var a11yEnabled by remember { mutableStateOf(SlotFinderController.isAccessibilityEnabled(context)) }
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val obs = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                a11yEnabled = SlotFinderController.isAccessibilityEnabled(context)
            }
        }
        lifecycleOwner.lifecycle.addObserver(obs)
        onDispose { lifecycleOwner.lifecycle.removeObserver(obs) }
    }

    fun buildConfig() = SlotConfig(
        targetPackage = pkg.trim(),
        targetAppLabel = label.trim(),
        keywords = keywords.splitTerms(),
        matchMode = matchMode,
        actionButtonText = actionText.trim(),
        followUpTexts = followUps.splitTerms(),
        refreshStrategy = refresh,
        refreshTapText = refreshText.trim(),
        scanIntervalMs = interval.toLongOrNull()?.coerceAtLeast(400L) ?: 1500L,
        onFound = onFound,
        maxRuntimeMinutes = maxRuntime.toIntOrNull() ?: 30,
    )

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Slot Finder", style = MaterialTheme.typography.headlineSmall)
        Text(
            "Senin yerine seçtiğin uygulamada slot arar ve ayarına göre alır. " +
                "Girişi ve yüz tanımayı sen yap; sonra Başlat'a bas ve hedef uygulamaya geç.",
            style = MaterialTheme.typography.bodySmall,
        )

        // --- Durum ---
        SectionCard("Durum") {
            StatusRow("Erişilebilirlik servisi (sistemde etkin)", a11yEnabled)
            StatusRow("Servise bağlı", connected)
            StatusRow("Çalışıyor", running)
            Text(status, style = MaterialTheme.typography.bodyMedium)
            if (!a11yEnabled) {
                OutlinedButton(
                    onClick = { context.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) },
                    modifier = Modifier.fillMaxWidth(),
                ) { Text("Erişilebilirlik ayarlarını aç") }
            }
        }

        // --- Hedef uygulama ---
        SectionCard("Hedef uygulama") {
            Text(
                if (pkg.isBlank()) "Henüz seçilmedi"
                else "${label.ifBlank { "(isim yok)" }}\n$pkg",
                style = MaterialTheme.typography.bodyMedium,
            )
            OutlinedButton(onClick = { showPicker = true }, modifier = Modifier.fillMaxWidth()) {
                Text("Yüklü uygulamalardan seç")
            }
        }

        // --- Slot filtresi ---
        SectionCard("Slot filtresi") {
            OutlinedTextField(
                value = keywords,
                onValueChange = { keywords = it },
                label = { Text("Anahtar kelimeler (her satıra bir tane)") },
                placeholder = { Text("ör.\n20:00\nMüsait") },
                modifier = Modifier.fillMaxWidth(),
            )
            RadioGroup(
                title = "Eşleşme türü",
                options = listOf(
                    MatchMode.ALL to "Tüm kelimeler aynı slotta olsun",
                    MatchMode.ANY to "Herhangi biri yeterli",
                ),
                selected = matchMode,
                onSelect = { matchMode = it },
            )
        }

        // --- Bulununca ne yapsın ---
        SectionCard("Slot bulununca") {
            RadioGroup(
                title = "Davranış",
                options = listOf(
                    OnFoundAction.AUTO_GRAB to "Otomatik al ve tüm adımları tamamla",
                    OnFoundAction.NOTIFY_CONFIRM to "Slotu seç, son onayı bana bırak",
                    OnFoundAction.NOTIFY_ONLY to "Hiçbir şeye dokunma, sadece bildir",
                ),
                selected = onFound,
                onSelect = { onFound = it },
            )
            if (onFound != OnFoundAction.NOTIFY_ONLY) {
                OutlinedTextField(
                    value = actionText,
                    onValueChange = { actionText = it },
                    label = { Text("Dokunulacak buton metni (boşsa slot satırına dokunur)") },
                    placeholder = { Text("ör. Rezerve Et") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            if (onFound == OnFoundAction.AUTO_GRAB) {
                OutlinedTextField(
                    value = followUps,
                    onValueChange = { followUps = it },
                    label = { Text("Devam butonları (sırayla, her satıra bir tane)") },
                    placeholder = { Text("ör.\nDevam\nOnayla") },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }

        // --- Tazeleme ---
        SectionCard("Slot yoksa tazeleme") {
            RadioGroup(
                title = "Yöntem",
                options = listOf(
                    RefreshStrategy.NONE to "Tazeleme yok (liste kendi güncelleniyor)",
                    RefreshStrategy.SCROLL to "Listeyi kaydır",
                    RefreshStrategy.PULL_TO_REFRESH to "Aşağı çekerek yenile",
                    RefreshStrategy.TAP_TEXT to "Bir metne dokunarak yenile",
                ),
                selected = refresh,
                onSelect = { refresh = it },
            )
            if (refresh == RefreshStrategy.TAP_TEXT) {
                OutlinedTextField(
                    value = refreshText,
                    onValueChange = { refreshText = it },
                    label = { Text("Yenileme için dokunulacak metin") },
                    placeholder = { Text("ör. Yenile") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }

        // --- Zamanlama ---
        SectionCard("Zamanlama ve güvenlik") {
            OutlinedTextField(
                value = interval,
                onValueChange = { interval = it.filter { c -> c.isDigit() } },
                label = { Text("Tarama aralığı (ms)") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Next),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = maxRuntime,
                onValueChange = { maxRuntime = it.filter { c -> c.isDigit() } },
                label = { Text("En fazla çalışma süresi (dk, 0 = sınırsız)") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Done),
                modifier = Modifier.fillMaxWidth(),
            )
        }

        // --- Eylemler ---
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            OutlinedButton(
                onClick = {
                    repo.save(buildConfig())
                    Toast.makeText(context, "Ayarlar kaydedildi", Toast.LENGTH_SHORT).show()
                },
                modifier = Modifier.width(120.dp),
            ) { Text("Kaydet") }

            if (running) {
                Button(
                    onClick = { SlotFinderController.stop() },
                    modifier = Modifier.fillMaxWidth(),
                ) { Text("Durdur") }
            } else {
                Button(
                    onClick = {
                        val cfg = buildConfig()
                        repo.save(cfg)
                        if (!SlotFinderController.start(cfg)) {
                            Toast.makeText(context, SlotFinderController.status.value, Toast.LENGTH_LONG).show()
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) { Text("Başlat") }
            }
        }

        // --- Günlük ---
        SectionCard("Günlük") {
            if (logs.isEmpty()) {
                Text("Henüz kayıt yok.", style = MaterialTheme.typography.bodySmall)
            } else {
                logs.asReversed().forEach { line ->
                    Text(line, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }

    if (showPicker) {
        AppPickerDialog(
            onDismiss = { showPicker = false },
            onPick = { app ->
                pkg = app.pkg
                label = app.label
                showPicker = false
            },
        )
    }
}

private fun String.splitTerms(): List<String> =
    split("\n", ",").map { it.trim() }.filter { it.isNotEmpty() }

@Composable
private fun SectionCard(title: String, content: @Composable ColumnScope.() -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp).fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            content()
        }
    }
}

@Composable
private fun StatusRow(label: String, ok: Boolean) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(if (ok) "✓ " else "✗ ")
        Text(label, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun <T> RadioGroup(
    title: String,
    options: List<Pair<T, String>>,
    selected: T,
    onSelect: (T) -> Unit,
) {
    Column {
        Text(title, style = MaterialTheme.typography.labelLarge)
        options.forEach { (value, text) ->
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onSelect(value) }
                    .padding(vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                RadioButton(selected = selected == value, onClick = { onSelect(value) })
                Spacer(Modifier.width(8.dp))
                Text(text, style = MaterialTheme.typography.bodyMedium)
            }
        }
    }
}

@Composable
private fun AppPickerDialog(onDismiss: () -> Unit, onPick: (AppItem) -> Unit) {
    val context = LocalContext.current
    var query by remember { mutableStateOf("") }

    val apps by produceState(initialValue = emptyList<AppItem>()) {
        value = withContext(Dispatchers.IO) { loadInstalledApps(context.packageManager) }
    }
    val filtered = remember(query, apps) {
        if (query.isBlank()) apps
        else apps.filter { it.label.contains(query, true) || it.pkg.contains(query, true) }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = { TextButton(onClick = onDismiss) { Text("Kapat") } },
        title = { Text("Uygulama seç") },
        text = {
            Column {
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    label = { Text("Ara") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Spacer(Modifier.width(8.dp))
                if (apps.isEmpty()) {
                    Text("Yükleniyor…", modifier = Modifier.padding(top = 12.dp))
                } else {
                    LazyColumn(modifier = Modifier.heightIn(max = 360.dp).padding(top = 8.dp)) {
                        items(filtered) { app ->
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { onPick(app) }
                                    .padding(vertical = 8.dp),
                            ) {
                                Text(app.label, style = MaterialTheme.typography.titleSmall)
                                Text(app.pkg, style = MaterialTheme.typography.bodySmall)
                            }
                            HorizontalDivider()
                        }
                    }
                }
            }
        },
    )
}

private fun loadInstalledApps(pm: PackageManager): List<AppItem> {
    val intent = Intent(Intent.ACTION_MAIN, null).addCategory(Intent.CATEGORY_LAUNCHER)
    return pm.queryIntentActivities(intent, 0)
        .mapNotNull { ri ->
            val ai = ri.activityInfo ?: return@mapNotNull null
            AppItem(ri.loadLabel(pm).toString(), ai.packageName)
        }
        .distinctBy { it.pkg }
        .sortedBy { it.label.lowercase() }
}
