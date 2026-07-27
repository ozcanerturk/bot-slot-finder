package com.slotfinder.app.engine

import android.graphics.Path
import android.graphics.Rect
import android.accessibilityservice.GestureDescription
import android.view.accessibility.AccessibilityNodeInfo
import com.slotfinder.app.data.MatchMode

/** Ekrandaki düğüm ağacını arama/eşleştirme yardımcıları. */
object NodeUtils {

    /** Düğümün kendi metni (text + contentDescription), küçük harfe çevrilmiş. */
    private fun ownText(node: AccessibilityNodeInfo): String {
        val t = node.text?.toString().orEmpty()
        val d = node.contentDescription?.toString().orEmpty()
        return (t + " " + d).lowercase()
    }

    private fun matches(text: String, keywords: List<String>, mode: MatchMode): Boolean {
        if (keywords.isEmpty()) return false
        val lower = keywords.map { it.lowercase() }
        return when (mode) {
            MatchMode.ALL -> lower.all { text.contains(it) }
            MatchMode.ANY -> lower.any { text.contains(it) }
        }
    }

    /** Ekranda eşleşmeye uyan herhangi bir metin var mı? (duraklatma kontrolü için) */
    fun screenContainsAny(root: AccessibilityNodeInfo?, keywords: List<String>): Boolean {
        if (root == null || keywords.isEmpty()) return false
        val lower = keywords.map { it.lowercase() }
        var found = false
        traverse(root) { node ->
            val t = ownText(node)
            if (lower.any { t.contains(it) }) found = true
            !found // found olunca dur
        }
        return found
    }

    /**
     * Filtreye uyan en uygun (en spesifik) düğümü bulur. Hem bir düğümün kendisi hem de
     * alt ağacının tüm metni dikkate alınır; eşleşen en kısa (yani en dar kapsamlı) alt
     * ağaç seçilir ki tüm liste yerine tek bir slot satırı hedeflensin.
     */
    fun findBestMatch(
        root: AccessibilityNodeInfo?,
        keywords: List<String>,
        mode: MatchMode,
    ): AccessibilityNodeInfo? {
        if (root == null) return null
        var best: AccessibilityNodeInfo? = null
        var bestLen = Int.MAX_VALUE
        subtreeText(root) { node, text ->
            if (text.length < bestLen && matches(text, keywords, mode)) {
                best = node
                bestLen = text.length
            }
        }
        return best
    }

    /**
     * Her düğüm için alt ağaç metnini hesaplar ve [visit]'e (düğüm, alt-ağaç-metni)
     * olarak verir. Döndürdüğü değer üst düğümün metnine eklenir.
     */
    private fun subtreeText(
        node: AccessibilityNodeInfo,
        visit: (AccessibilityNodeInfo, String) -> Unit,
    ): String {
        val sb = StringBuilder(ownText(node))
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            sb.append(' ').append(subtreeText(child, visit))
        }
        val text = sb.toString()
        visit(node, text)
        return text
    }

    /** Verilen düğüm tıklanabilir değilse tıklanabilir bir atasını bulur. */
    fun clickableSelfOrAncestor(node: AccessibilityNodeInfo?): AccessibilityNodeInfo? {
        var cur = node
        var hops = 0
        while (cur != null && hops < 12) {
            if (cur.isClickable && cur.isEnabled) return cur
            cur = cur.parent
            hops++
        }
        return null
    }

    /** Kendi metni [needle]'ı (küçük harf, içerir) barındıran ilk düğümü bulur. */
    fun findNodeByText(root: AccessibilityNodeInfo?, needle: String): AccessibilityNodeInfo? {
        if (root == null || needle.isBlank()) return null
        val target = needle.lowercase()
        var result: AccessibilityNodeInfo? = null
        traverse(root) { node ->
            if (ownText(node).contains(target)) {
                result = node
                false // dur
            } else {
                true // devam
            }
        }
        return result
    }

    /** İlk kaydırılabilir düğümü bulur. */
    fun findScrollable(root: AccessibilityNodeInfo?): AccessibilityNodeInfo? {
        if (root == null) return null
        var result: AccessibilityNodeInfo? = null
        traverse(root) { node ->
            if (node.isScrollable) {
                result = node
                false
            } else {
                true
            }
        }
        return result
    }

    fun centerOf(node: AccessibilityNodeInfo): Pair<Int, Int> {
        val r = Rect()
        node.getBoundsInScreen(r)
        return r.centerX() to r.centerY()
    }

    /** Belirtilen noktaya kısa bir dokunma jesti üretir. */
    fun tapGesture(x: Int, y: Int): GestureDescription {
        val path = Path().apply { moveTo(x.toFloat(), y.toFloat()) }
        return GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 60))
            .build()
    }

    /** Ekranın üst-ortasından aşağı doğru çekme (pull-to-refresh) jesti üretir. */
    fun pullToRefreshGesture(width: Int, height: Int): GestureDescription {
        val x = (width / 2).toFloat()
        val startY = (height * 0.25f)
        val endY = (height * 0.75f)
        val path = Path().apply {
            moveTo(x, startY)
            lineTo(x, endY)
        }
        return GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, 350))
            .build()
    }

    /**
     * Düğüm ağacında derinlik öncelikli dolaşır. [onNode] false döndürürse durur.
     * @return aramaya devam edilecekse true.
     */
    private fun traverse(
        node: AccessibilityNodeInfo,
        onNode: (AccessibilityNodeInfo) -> Boolean,
    ): Boolean {
        if (!onNode(node)) return false
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            if (!traverse(child, onNode)) return false
        }
        return true
    }
}
