// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import org.json.JSONArray
import org.json.JSONObject
import java.lang.ref.WeakReference
import kotlin.math.PI
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/** Silinen leke: çizgisi, yarıçapı ve dokunun alındığı yerin kayması (dy, dx); hepsi uzun kenara bölünmüş. k yoksa uygun doku bulunmamıştır. */
data class Leke(val n: List<Nokta>, val r: Double, val k: Nokta? = null) {
    fun json(): JSONObject = JSONObject().put("n", JSONArray(n.map { JSONArray(listOf(it.first, it.second)) })).put("r", r)
        .put("k", k?.let { JSONArray(listOf(it.first, it.second)) } ?: JSONObject.NULL)

    companion object {
        fun oku(l: JSONArray?): List<Leke> = (0 until (l?.length() ?: 0)).mapNotNull { i ->
            val d = l!!.optJSONObject(i)
            val n = d?.optJSONArray("n")?.takeIf { it.length() > 0 } ?: return@mapNotNull null
            fun cift(v: Any?): Nokta? = (v as? JSONArray)?.takeIf { it.length() == 2 }?.let { it.optDouble(0, 0.0) to it.optDouble(1, 0.0) }?.takeIf { it.first.isFinite() && it.second.isFinite() }
            Leke(List(n.length()) { cift(n.opt(it)) ?: (0.0 to 0.0) }, d.optDouble("r", 0.012).let { if (it.isFinite()) it.coerceIn(0.001, 0.2) else 0.012 }, cift(d.opt("k")))
        }
    }
}

/**
 * Lekeleri kapatılmış kaynak. Fotoğraf kopyalanmaz: yalnız değişen parçalar tutulur, okurken üstüne konur.
 * Masaüstündeki leke_sil ile aynı yol; uygun doku bulunamayınca orada OpenCV'nin doldurması, burada çevrenin yumuşak rengi kullanılır.
 */
internal class Lekesiz private constructor(private val k: Kaynak, private val parcalar: List<Parca>) : Kaynak {
    private class Parca(val x: Int, val y: Int, val en: Int, val boy: Int, val c: IntArray)

    override val en = k.en
    override val boy = k.boy

    override fun oku(x: Int, y: Int, w: Int, h: Int, c: IntArray) {
        k.oku(x, y, w, h, c)
        for (p in parcalar) {
            val x0 = max(x, p.x)
            val x1 = min(x + w, p.x + p.en)
            if (x1 > x0) for (s in max(y, p.y) until min(y + h, p.y + p.boy)) System.arraycopy(p.c, (s - p.y) * p.en + x0 - p.x, c, (s - y) * w + x0 - x, x1 - x0)
        }
    }

    /** Bir lekeyi daha kapatır; kullanılan kaymayı da verir. */
    private fun ekle(l: Leke): Pair<Lekesiz, Nokta?> {
        val L = max(en, boy).toDouble()
        val n = l.n.map { it.first * L - 0.5 to it.second * L - 0.5 }
        val r = max(1.0, l.r * L)
        val gx0 = n.minOf { it.first }
        val gx1 = n.maxOf { it.first }
        val gy0 = n.minOf { it.second }
        val gy1 = n.maxOf { it.second }
        // Aranan bütün doku adayları bu pencereye sığar
        val pay = ceil(4 * (max(gx1 - gx0, gy1 - gy0) + 2 * r) + 80).toInt()
        val px = floor(gx0 - pay).toInt().coerceIn(0, en)
        val py = floor(gy0 - pay).toInt().coerceIn(0, boy)
        val W = ceil(gx1 + pay).toInt().coerceIn(0, en) - px
        val H = ceil(gy1 + pay).toInt().coerceIn(0, boy) - py
        if (W <= 0 || H <= 0) return this to null
        val m = BooleanArray(W * H)
        var ax = W; var bx = -1; var ay = H; var by = -1
        Ciz.cizgi(n.map { it.first - px to it.second - py }, r + 0.5) { x, y, _ ->
            m[y * W + x] = true
            ax = min(ax, x); bx = max(bx, x); ay = min(ay, y); by = max(by, y)
        }.invoke(W, H)
        if (bx < 0) return this to null
        val uzun = max(bx - ax, by - ay)
        val kalin = max(3, Math.rint(uzun * 0.12).toInt())
        val ek = kalin * 2 + 2
        val x0 = max(0, ax - ek)
        val y0 = max(0, ay - ek)
        val bw = min(W, bx + ek + 1) - x0
        val bh = min(H, by + ek + 1) - y0
        val ic = Duzlem(bw, bh, FloatArray(bw * bh) { if (m[(y0 + it / bw) * W + x0 + it % bw]) 1f else 0f })
        val uzak = uzaklik(ic)
        val genis = BooleanArray(bw * bh) { uzak[it] <= kalin }
        val halka = BooleanArray(bw * bh) { genis[it] && ic.v[it] == 0f }
        val pencere = IntArray(W * H).also { oku(px, py, W, H, it) }
        fun piksel(y: Int, x: Int, i: Int) = pencere[(y + i / bw) * W + x + i % bw]

        // Büyük lekede adaylar seyrek örnekle karşılaştırılır
        val adim = ceil(max(bh, bw) / 500.0).toInt()
        val ornek = (0 until bh step adim).flatMap { s -> (0 until bw step adim).map { s * bw + it } }.toIntArray()
        fun uygun(y: Int, x: Int, hepsi: Boolean): Boolean {
            if (y < 0 || x < 0 || y + bh > H || x + bw > W) return false
            if (hepsi) for (i in genis.indices) if (genis[i] && m[(y + i / bw) * W + x + i % bw]) return false
            if (!hepsi) for (i in ornek) if (genis[i] && m[(y + i / bw) * W + x + i % bw]) return false
            return true
        }
        var kay = l.k?.let { Math.rint(it.first * L).toInt() to Math.rint(it.second * L).toInt() }?.takeIf { uygun(y0 + it.first, x0 + it.second, true) }
        if (kay == null && ornek.any { halka[it] }) {
            val adaylar = ArrayList<Triple<Double, Int, Int>>()
            val bak = ornek.filter { halka[it] }
            for (o in listOf(0.7, 1.05, 1.5, 2.2)) for (a in 0 until 16) {
                val dy = Math.rint(sin(a * PI / 8) * o * bh).toInt()
                val dx = Math.rint(cos(a * PI / 8) * o * bw).toInt()
                if (!uygun(y0 + dy, x0 + dx, false)) continue
                adaylar += Triple(bak.sumOf { i ->
                    val p = piksel(y0 + dy, x0 + dx, i)
                    val q = piksel(y0, x0, i)
                    listOf(16, 8, 0).sumOf { s -> ((p shr s and 255) - (q shr s and 255)).let { (it * it).toDouble() } }
                }, dy, dx)
            }
            kay = adaylar.sortedBy { it.first }.firstOrNull { uygun(y0 + it.second, x0 + it.third, true) }?.let { it.second to it.third }
        }
        // Kenardaki renk farkı içeri doğru yumuşakça yayılır: yama çevrenin tonuna oturur
        val s = max(2.0, uzun / 3.0)
        val kat = max(1, min((s / 8).toInt(), min(bw, bh) / 4))
        fun yay(f: (Int) -> Float): Duzlem {
            val d = Duzlem(bw, bh, FloatArray(bw * bh) { if (halka[it]) f(it) else 0f })
            return (if (kat == 1) d else d.kucult((bw + kat - 1) / kat, (bh + kat - 1) / kat)).gauss(s / kat).buyut(bw, bh)
        }
        val agir = yay { 1f }
        val yarim = max(1, kalin / 2)
        val gecis = ic.uc(yarim, true).gauss(max(0.6, yarim / 2.0))
        val sonuc = IntArray(bw * bh) { piksel(y0, x0, it) or (0xFF shl 24) }
        for (kanal in listOf(16, 8, 0)) {
            fun yama(i: Int) = if (kay == null) 0f else (piksel(y0 + kay.first, x0 + kay.second, i) shr kanal and 255).toFloat()
            val fark = yay { (piksel(y0, x0, it) shr kanal and 255) - yama(it) }
            for (i in sonuc.indices) {
                val g = max(gecis.v[i], ic.v[i])
                val h = (piksel(y0, x0, i) shr kanal and 255).toFloat()
                val v = h * (1 - g) + (yama(i) + fark.v[i] / (agir.v[i] + 1e-6f)) * g
                sonuc[i] = sonuc[i] and (255 shl kanal).inv() or ((v.coerceIn(0f, 255f) + 0.5f).toInt().coerceAtMost(255) shl kanal)
            }
        }
        return Lekesiz(k, parcalar + Parca(px + x0, py + y0, bw, bh, sonuc)) to kay?.let { it.first / L to it.second / L }
    }

    companion object {
        private class Sakli(val kaynak: WeakReference<Kaynak>, val lekeler: List<Leke>, val sonuc: Lekesiz)

        private var onbellek = listOf<Sakli>()

        fun yap(k: Kaynak, l: List<Leke>): Kaynak {
            if (l.isEmpty()) return k
            val eski = synchronized(this) { onbellek.firstOrNull { it.kaynak.get() === k } }
            if (eski?.lekeler == l) return eski.sonuc
            val n = eski?.lekeler?.size?.takeIf { it <= l.size && l.subList(0, it) == eski.lekeler } ?: 0
            var y = if (n > 0) eski!!.sonuc else Lekesiz(k, emptyList())
            for (x in l.drop(n)) y = y.ekle(x).first
            synchronized(this) { onbellek = (listOf(Sakli(WeakReference(k), l, y)) + onbellek.filter { it.kaynak.get().let { e -> e != null && e !== k } }).take(5) }
            return y
        }

        /** Dokunun nereden alınacağını bir kez, önizlemede seçer: dışa aktarılan da ekranda görülenle aynı yeri kullanır. */
        fun yeni(k: Kaynak, once: List<Leke>, n: List<Nokta>, r: Double): Leke {
            val y = yap(k, once) as? Lekesiz ?: Lekesiz(k, emptyList())
            return Leke(n, r, y.ekle(Leke(n, r)).second)
        }

        /** 1 olan en yakın piksele uzaklık (5x5 yaklaşık, OpenCV'deki gibi). */
        private fun uzaklik(d: Duzlem): FloatArray {
            val w = d.en
            val h = d.boy
            val u = FloatArray(w * h) { if (d.v[it] > 0) 0f else 1e6f }
            val adim = listOf(Triple(-1, 0, 1f), Triple(0, -1, 1f), Triple(-1, -1, 1.4f), Triple(1, -1, 1.4f), Triple(-2, -1, 2.1969f), Triple(2, -1, 2.1969f),
                Triple(-1, -2, 2.1969f), Triple(1, -2, 2.1969f))
            for (yon in listOf(1, -1)) for (a in 0 until w * h) {
                val i = if (yon > 0) a else w * h - 1 - a
                for ((dx, dy, t) in adim) {
                    val x = i % w + dx * yon
                    val y = i / w + dy * yon
                    if (x in 0 until w && y in 0 until h) u[i] = min(u[i], u[y * w + x] + t)
                }
            }
            return u
        }
    }
}
