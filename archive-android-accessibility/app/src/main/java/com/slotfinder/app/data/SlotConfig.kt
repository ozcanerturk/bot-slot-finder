package com.slotfinder.app.data

/** Slot bulunduğunda ne yapılacağı. */
enum class OnFoundAction {
    /** Slotu seç ve tüm devam adımlarını otomatik tamamla. */
    AUTO_GRAB,

    /** Slotu seç (rezervasyon ekranını aç) ve son onayı kullanıcıya bırak. */
    NOTIFY_CONFIRM,

    /** Hiçbir şeye dokunma, sadece bildirim gönder. */
    NOTIFY_ONLY;
}

/** Anahtar kelimelerin tamamı mı yoksa herhangi biri mi eşleşmeli. */
enum class MatchMode { ALL, ANY }

/** Slot bulunamadığında listeyi tazeleme yöntemi. */
enum class RefreshStrategy {
    /** Hiçbir şey yapma, sadece tekrar tara (otomatik güncellenen listeler için). */
    NONE,

    /** Listeyi aşağı/yukarı kaydır. */
    SCROLL,

    /** Yukarıdan aşağı çekerek yenile (pull-to-refresh). */
    PULL_TO_REFRESH,

    /** Belirtilen metne sahip bir butona/sekmeye dokunarak yenile. */
    TAP_TEXT;
}

/**
 * Otomasyonun tek bir görev için tüm yapılandırması.
 * Bilinçli olarak genel tutuldu: kullanıcı hangi uygulamada, hangi metni arayacağını
 * ve neye dokunacağını kendisi belirler. Böylece herhangi bir restoran/bilet
 * uygulamasıyla çalışabilir.
 */
data class SlotConfig(
    val targetPackage: String = "",
    val targetAppLabel: String = "",
    /** Bir slotu tanımlayan metinler, ör. ["20:00", "Müsait"] veya ["15 Haziran"]. */
    val keywords: List<String> = emptyList(),
    val matchMode: MatchMode = MatchMode.ALL,
    /**
     * Slot bulununca dokunulacak butonun metni (ör. "Rezerve Et").
     * Boş bırakılırsa eşleşen satırın kendisine dokunulur.
     */
    val actionButtonText: String = "",
    /** AUTO_GRAB modunda sırayla dokunulacak ek butonlar (ör. ["Devam", "Onayla"]). */
    val followUpTexts: List<String> = emptyList(),
    val refreshStrategy: RefreshStrategy = RefreshStrategy.NONE,
    /** TAP_TEXT yöntemi için dokunulacak metin (ör. "Yenile"). */
    val refreshTapText: String = "",
    /** Her tarama arasındaki bekleme (ms). Çok düşük değerler riskli/agresiftir. */
    val scanIntervalMs: Long = 1500,
    val onFound: OnFoundAction = OnFoundAction.NOTIFY_CONFIRM,
    /** Güvenlik için en fazla bu kadar dakika çalış, sonra otomatik dur. 0 = sınırsız. */
    val maxRuntimeMinutes: Int = 30,
    /**
     * Bu metinlerden biri ekranda görünürse otomasyon hiçbir şey yapmaz ve bekler.
     * Giriş / yüz tanıma / CAPTCHA ekranlarında yanlışlıkla dokunmayı önler.
     */
    val pauseKeywords: List<String> = DEFAULT_PAUSE_KEYWORDS,
) {
    fun isValid(): Boolean = targetPackage.isNotBlank() && keywords.isNotEmpty()

    companion object {
        val DEFAULT_PAUSE_KEYWORDS = listOf(
            "doğrula", "dogrula", "verify", "captcha", "robot",
            "gülümse", "gulumse", "yüzünü", "yuzunu", "yüz tanıma",
            "şifre", "sifre", "parola", "giriş yap", "giris yap",
            "password", "sign in", "log in", "kimlik",
        )
    }
}
