// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import tayf.cekirdek.Ayar
import tayf.cekirdek.Maske
import tayf.cekirdek.Nokta
import tayf.cekirdek.donusum
import tayf.mobil.ortak.T
import tayf.mobil.ortak.dp
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.sin

/** Fotoğrafın kendi yeri (uzun kenara bölünmüş) ile ekran arasında çevirir; kırpma ve döndürme hesaba katılır. */
internal class Cevirici(private val tuval: Tuval, en: Int, boy: Int, p: Ayar) {
    private val d = donusum(en, boy, p.kirp)
    private val ters = d.M.tersi()
    private val uzun = max(en, boy).toDouble()
    private val yer = tuval.fotoYeri

    fun ekrana(n: Nokta): Pair<Float, Float> {
        val (x, y) = d.M.tasi(n.first * uzun - 0.5, n.second * uzun - 0.5)
        return (yer.left + (x + 0.5) / d.en * yer.width()).toFloat() to (yer.top + (y + 0.5) / d.boy * yer.height()).toFloat()
    }

    fun fotografa(x: Float, y: Float): Nokta {
        val (a, b) = ters.tasi((x - yer.left) / yer.width() * d.en - 0.5, (y - yer.top) / yer.height() * d.boy - 0.5)
        return (a + 0.5) / uzun to (b + 0.5) / uzun
    }

    /** Ekranda 1 pikselin fotoğraftaki boyu, görünen yerin ortasında. */
    val piksel = run {
        val (x, y) = tuval.ortasi
        val a = fotografa(x - 20, y)
        val b = fotografa(x + 20, y)
        hypot(a.first - b.first, a.second - b.second) / 40
    }
}

internal fun kalem() = Paint(Paint.ANTI_ALIAS_FLAG).apply {
    style = Paint.Style.STROKE
    strokeCap = Paint.Cap.ROUND
    strokeJoin = Paint.Join.ROUND
}

/** Koyu kenarlı beyaz çizgi: açık fotoğrafta da koyu fotoğrafta da görünür. */
internal fun Canvas.iz(t: Tuval, k: Paint, yol: Path, kalin: Float = 1.5f) {
    k.style = Paint.Style.STROKE
    k.color = 0x90000000.toInt()
    k.strokeWidth = t.dp(kalin + 1.5f)
    drawPath(yol, k)
    k.color = -1
    k.strokeWidth = t.dp(kalin)
    drawPath(yol, k)
}

internal fun Canvas.tutamac(t: Tuval, k: Paint, x: Float, y: Float, secili: Boolean = false, r: Float = 7f) {
    k.style = Paint.Style.FILL
    k.color = 0x90000000.toInt()
    drawCircle(x, y, t.dp(r + 1.5f), k)
    k.color = if (secili) T.VURGU else -1
    drawCircle(x, y, t.dp(r), k)
}

internal fun yol(n: List<Pair<Float, Float>>, kapali: Boolean = false) = Path().apply {
    n.forEachIndexed { i, (x, y) -> if (i == 0) moveTo(x, y) else lineTo(x, y) }
    if (n.size == 1) lineTo(n[0].first + 0.1f, n[0].second)
    if (kapali) close()
}

/** Parmakla çizilen iz: maske fırçası ve leke silme birlikte kullanır. */
internal abstract class Boyama(protected val t: Tuval, private val cevir: () -> Cevirici) : Tuval.Arac {
    protected val kalem = kalem()
    private val ekran = ArrayList<Pair<Float, Float>>()
    private val foto = ArrayList<Nokta>()
    private var c: Cevirici? = null

    /** Parmağın ekrandaki yarıçapı. */
    abstract val yaricap: Float
    abstract val izRengi: Int
    abstract fun bitti(n: List<Nokta>, r: Double)

    protected fun cevirici() = c ?: cevir()

    override fun bas(x: Float, y: Float): Boolean {
        if (!t.fotoYeri.contains(x, y)) return false
        c = cevir()
        ekran.clear()
        foto.clear()
        ekle(x, y)
        return true
    }

    private fun ekle(x: Float, y: Float) {
        ekran += x to y
        foto += c!!.fotografa(x, y)
    }

    override fun surukle(x: Float, y: Float) {
        val (a, b) = ekran.lastOrNull() ?: return
        if (hypot(x - a, y - b) >= max(2f, yaricap * 0.15f)) ekle(x, y)
    }

    override fun birak(x: Float, y: Float, tamam: Boolean) {
        val r = yaricap * (c ?: return).piksel
        c = null
        val n = foto.toList()
        ekran.clear()
        if (tamam && n.isNotEmpty()) bitti(n, r)
    }

    protected fun izCiz(k: Canvas) {
        if (ekran.isEmpty()) return
        kalem.style = Paint.Style.STROKE
        kalem.color = izRengi
        kalem.strokeWidth = yaricap * 2
        k.drawPath(yol(ekran), kalem)
    }
}

/** Seçili maske parçasının fotoğraf üstündeki tutamaçları ve fırçası. */
internal class MaskeAraci(
    t: Tuval, private val cevir: () -> Cevirici, private val maske: () -> Maske?, private val firca: () -> Firca,
    private val yaz: (Maske, Boolean) -> Unit, private val vurus: (List<Nokta>, Double) -> Unit,
) : Boyama(t, cevir) {
    class Firca(val yaricap: Float, val sil: Boolean)

    private var tutulan: String? = null
    private var ilk: Maske? = null
    private var bas: Nokta = 0.0 to 0.0

    override val yaricap get() = firca().yaricap
    override val izRengi get() = if (firca().sil) 0x70FFFFFF else 0x80E0433C.toInt()
    override fun bitti(n: List<Nokta>, r: Double) = vurus(n, r)

    private fun tutamaclar(m: Maske): List<Pair<String, Nokta>> = when (m.tur) {
        "dogrusal" -> listOf("a" to m.a, "b" to m.b, "orta" to ((m.a.first + m.b.first) / 2 to (m.a.second + m.b.second) / 2))
        "dairesel" -> listOf("rx" to (m.m.first + m.rx to m.m.second), "rx" to (m.m.first - m.rx to m.m.second), "ry" to (m.m.first to m.m.second + m.ry), "ry" to (m.m.first to m.m.second - m.ry), "orta" to m.m)
        else -> emptyList()
    }

    override fun bas(x: Float, y: Float): Boolean {
        val m = maske() ?: return false
        if (m.tur == "firca") return super.bas(x, y)
        val c = cevir()
        val (ad, uzak) = tutamaclar(m).map { (ad, n) -> ad to c.ekrana(n).let { hypot(it.first - x, it.second - y) } }.minByOrNull { it.second } ?: return false
        bas = c.fotografa(x, y)
        val icinde = m.tur == "dairesel" && hypot((bas.first - m.m.first) / m.rx, (bas.second - m.m.second) / m.ry) < 1
        if (uzak > t.dp(30f) && !icinde) return false
        tutulan = if (uzak > t.dp(30f)) "orta" else ad
        ilk = m
        return true
    }

    override fun surukle(x: Float, y: Float) {
        if (tutulan == null) return super.surukle(x, y)
        yaz(yeni(x, y) ?: return, true)
    }

    private fun yeni(x: Float, y: Float): Maske? {
        val m = ilk ?: return null
        val n = cevir().fotografa(x, y)
        val dx = n.first - bas.first
        val dy = n.second - bas.second
        fun kay(a: Nokta) = a.first + dx to a.second + dy
        return when (tutulan) {
            "a" -> m.copy(a = kay(m.a))
            "b" -> m.copy(b = kay(m.b))
            "rx" -> m.copy(rx = kotlin.math.abs(n.first - m.m.first).coerceIn(0.005, 5.0))
            "ry" -> m.copy(ry = kotlin.math.abs(n.second - m.m.second).coerceIn(0.005, 5.0))
            else -> m.copy(a = kay(m.a), b = kay(m.b), m = kay(m.m))
        }
    }

    override fun birak(x: Float, y: Float, tamam: Boolean) {
        if (tutulan == null) return super.birak(x, y, tamam)
        (if (tamam) yeni(x, y) else ilk)?.let { yaz(it, false) }
        tutulan = null
        ilk = null
    }

    override fun ciz(k: Canvas) {
        val m = maske() ?: return
        val c = cevir()
        when (m.tur) {
            "firca" -> izCiz(k)
            "dogrusal" -> {
                val dx = m.a.first - m.b.first
                val dy = m.a.second - m.b.second
                val u = max(hypot(dx, dy), 1e-6)
                for ((ad, n) in tutamaclar(m)) {
                    val (x0, y0) = c.ekrana(n.first - dy / u * 0.3 to n.second + dx / u * 0.3)
                    val (x1, y1) = c.ekrana(n.first + dy / u * 0.3 to n.second - dx / u * 0.3)
                    k.iz(t, kalem, yol(listOf(x0 to y0, x1 to y1)), if (ad == "orta") 2f else 1.2f)
                }
            }
            "dairesel" -> k.iz(t, kalem, yol(List(64) { c.ekrana(m.m.first + m.rx * cos(it * PI / 32) to m.m.second + m.ry * sin(it * PI / 32)) }, true))
        }
        for ((ad, n) in tutamaclar(m)) c.ekrana(n).let { (x, y) -> k.tutamac(t, kalem, x, y, ad == "orta") }
    }
}
