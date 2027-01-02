// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import kotlin.math.abs
import kotlin.math.hypot

/** Tahtadaki nokta. Kendi eşitliği var: 0.0 ile -0.0 aynı yerdir. */
class N(@JvmField val x: Double, @JvmField val y: Double) {
    operator fun get(i: Int) = if (i == 0) x else y
    override fun equals(other: Any?) = other is N && x == other.x && y == other.y
    override fun hashCode() = (x + 0.0).hashCode() * 31 + (y + 0.0).hashCode()
    override fun toString() = "($x, $y)"
}

fun uzaklik(a: N, b: N) = hypot(a.x - b.x, a.y - b.y)

data class Kutu(val x0: Double, val y0: Double, val x1: Double, val y1: Double) {
    operator fun get(i: Int) = when (i) { 0 -> x0; 1 -> y0; 2 -> x1; else -> y1 }
    fun icinde(p: N) = x0 < p.x && p.x < x1 && y0 < p.y && p.y < y1
    fun kesisir(k: Kutu) = x0 < k.x1 && k.x0 < x1 && y0 < k.y1 && k.y0 < y1
    val orta get() = N((x0 + x1) / 2, (y0 + y1) / 2)
}

/** Çizginin ucunun bağlı olduğu öğe; u, v öğenin kutusundaki yer. sabit: uç tam o noktada durur. */
data class Bag(val id: Int, val u: Double = 0.5, val v: Double = 0.5, val sabit: Boolean = false)

/** Resim dosyasının baytları. Kopyalanmaz; aynı resmi gösteren öğeler aynı nesneyi taşır. */
class Resim(val veri: ByteArray)

val SEKILLER = setOf("kutu", "baklava", "elips")
val CIZGILER = setOf("cizgi", "ok", "kalem")
val TURLER = SEKILLER + CIZGILER + setOf("yazi", "resim", "cerceve")
val KOYULAR = listOf("#22252b", "#c2412d", "#c77d12", "#2f7d4f", "#23767f", "#3b5fc0", "#8a4aa8")
val ACIKLAR = listOf("#f1efe9", "#f08a78", "#f0b658", "#7fcb9b", "#74c7d1", "#98b1f5", "#d09ce6")
val DOLGULAR = listOf("#f6c5b8", "#f8dd9e", "#bfe3c8", "#b5dfe3", "#c6d3f7", "#e3cdf0")
val KOYU_DOLGULAR = listOf("#7a3b30", "#6b5120", "#2f5c40", "#28575c", "#3a4a7d", "#5c3f70")
val KOYU = KOYULAR[0]
val ACIK = ACIKLAR[0]
const val SINIR = 1_000_000.0
const val EN_COK_OGE = 20_000
const val EN_COK_NOKTA = 20_000

/** Masaüstündeki tahta.Oge: alanların anlamı orada yazılı. Telefonun değiştiremediği alanlar da taşınır ki dosya bilgisayara eksiksiz dönsün. */
data class Oge(
    val id: Int, val tur: String, val x: Double = 0.0, val y: Double = 0.0, val w: Double = 0.0, val h: Double = 0.0, val aci: Double = 0.0,
    val cizgi: String = KOYU, val dolgu: String = "", val doku: String = "tarama", val kalinlik: Double = 2.0, val stil: String = "duz",
    val puruz: Int = 1, val yuvarlak: Boolean = true, val opaklik: Double = 1.0, val tohum: Long = 1, val noktalar: List<N> = emptyList(),
    val bas: Bag? = null, val son: Bag? = null, val ucBas: String = "", val ucSon: String = "", val metin: String = "", val tip: String = "el",
    val boy: Double = 28.0, val hiza: String = "orta", val grup: Int = 0, val resim: Resim? = null, val dik: Boolean = false, val dirsek: Double = 0.0,
    val dikey: String = "orta", val sarma: Double = 0.0, val kilitli: Boolean = false, val adres: String = "", val kagit: Boolean = false, val kirp: Kutu? = null,
) {
    /** Çizerin hazırladığı biçim; öğe yalnız yer değiştirince yenisi onu devralır. */
    @Transient @JvmField var hazir: Any? = null

    val kapali get() = tur == "cizgi" && noktalar.size > 3 && uzaklik(noktalar.first(), noktalar.last()) < 0.5
    val cizgiMi get() = tur in CIZGILER && !kapali
    val orta get() = N(x + w / 2, y + h / 2)
    val mutlak get() = noktalar.map { N(x + it.x, y + it.y) }

    fun tasinmis(dx: Double, dy: Double) = copy(x = x + dx, y = y + dy).also { it.hazir = hazir }

    /** Noktaları tahtadaki yerleriyle değiştirir; kutuyu yeniden hesaplar. */
    fun noktali(L: List<N>): Oge {
        val x0 = L.minOf { it.x }
        val y0 = L.minOf { it.y }
        return copy(x = x0, y = y0, w = L.maxOf { it.x } - x0, h = L.maxOf { it.y } - y0, noktalar = L.map { N(it.x - x0, it.y - y0) })
    }
}

data class Belge(val ogeler: List<Oge> = emptyList(), val zemin: String = "#ffffff") {
    fun bul(id: Int) = ogeler.firstOrNull { it.id == id }
    val yeniId get() = (ogeler.maxOfOrNull { it.id } ?: 0) + 1
}

fun koyuMu(renk: String): Boolean {
    val (r, g, b) = listOf(1, 3, 5).map { renk.substring(it, it + 2).toInt(16) }
    return 0.299 * r + 0.587 * g + 0.114 * b < 110
}

/** Hazır rengin o zemindeki karşılığı; başka renk olduğu gibi kalır. */
fun uyan(r: String, zemin: String): String {
    val acikta = KOYULAR + DOLGULAR
    val koyuda = ACIKLAR + KOYU_DOLGULAR
    val (eski, yeni) = if (koyuMu(zemin)) acikta to koyuda else koyuda to acikta
    val i = eski.indexOf(r)
    return if (i >= 0) yeni[i] else r
}

fun Belge.zeminYaz(renk: String) = Belge(ogeler.map { it.copy(cizgi = uyan(it.cizgi, renk), dolgu = uyan(it.dolgu, renk)) }, renk)

fun yaziRengi(o: Oge) = if (!o.cizgiMi && o.dolgu.isNotEmpty() && o.doku == "duz" && koyuMu(o.dolgu) == koyuMu(o.cizgi)) (if (koyuMu(o.dolgu)) ACIK else KOYU) else o.cizgi

/** Python'un random.Random'ı (MT19937): elle çizilmiş titreme iki tarafta da aynı çıksın. */
class Rastgele(tohum: Long) {
    private val mt = IntArray(624)
    private var i = 624

    init {
        val anahtar = abs(tohum).let { if (it ushr 32 == 0L) intArrayOf(it.toInt()) else intArrayOf(it.toInt(), (it ushr 32).toInt()) }
        mt[0] = 19650218
        for (n in 1 until 624) mt[n] = 1812433253 * (mt[n - 1] xor (mt[n - 1] ushr 30)) + n
        var a = 1
        var j = 0
        repeat(624) {
            mt[a] = (mt[a] xor ((mt[a - 1] xor (mt[a - 1] ushr 30)) * 1664525)) + anahtar[j] + j
            if (++a >= 624) { mt[0] = mt[623]; a = 1 }
            if (++j >= anahtar.size) j = 0
        }
        repeat(623) {
            mt[a] = (mt[a] xor ((mt[a - 1] xor (mt[a - 1] ushr 30)) * 1566083941)) - a
            if (++a >= 624) { mt[0] = mt[623]; a = 1 }
        }
        mt[0] = Int.MIN_VALUE
    }

    private fun sonraki(): Int {
        if (i >= 624) {
            for (k in 0 until 624) {
                val y = (mt[k] and Int.MIN_VALUE) or (mt[(k + 1) % 624] and Int.MAX_VALUE)
                mt[k] = mt[(k + 397) % 624] xor (y ushr 1) xor (if (y and 1 != 0) 0x9908b0df.toInt() else 0)
            }
            i = 0
        }
        var y = mt[i++]
        y = y xor (y ushr 11)
        y = y xor (y shl 7 and 0x9d2c5680.toInt())
        y = y xor (y shl 15 and 0xefc60000.toInt())
        return y xor (y ushr 18)
    }

    fun arasi(a: Double, b: Double): Double {
        val x = (sonraki() ushr 5).toLong()
        val y = (sonraki() ushr 6).toLong()
        return a + (b - a) * ((x * 67108864.0 + y) * (1.0 / 9007199254740992.0))
    }
}
