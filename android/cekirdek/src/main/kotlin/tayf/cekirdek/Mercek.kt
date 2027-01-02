// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import java.lang.ref.WeakReference
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sqrt

/** Objektif düzeltmesi, renk saçağı ve kamera kalibrasyonu; masaüstündeki objektif, _sacak ve _kalibre. */
internal object Mercek {
    private val AYARLAR = listOf("bozulma", "sac_k", "sac_m")
    private const val ONBELLEK = 3_500_000  // bundan küçük kaynak (önizleme) bütün olarak saklanır

    private class Sakli(val kaynak: WeakReference<Kaynak>, val anahtar: List<Double>, val sonuc: Dizi)

    private var onbellek = listOf<Sakli>()

    fun duzelt(k: Kaynak, p: Ayar): Kaynak {
        val a = AYARLAR.map { p[it] / 100 }
        if (a.all { it == 0.0 }) return k
        val d = Duzeltilmis(k, a[0] * 0.25, a[1], a[2])
        if (k.en.toLong() * k.boy > ONBELLEK) return d
        synchronized(this) { onbellek.firstOrNull { it.kaynak.get() === k && it.anahtar == a } }?.let { return it.sonuc }
        val s = Dizi(k.en, k.boy, IntArray(k.en * k.boy).also { d.oku(0, 0, k.en, k.boy, it) })
        synchronized(this) { onbellek = (listOf(Sakli(WeakReference(k), a, s)) + onbellek.filter { it.kaynak.get().let { e -> e != null && e !== k } }).take(4) }
        return s
    }

    /** Merkezden uzaklaştıkça değişen büyütme; kırmızı ve mavi ayrıca biraz büyür ya da küçülür. */
    private class Duzeltilmis(val k: Kaynak, val egim: Double, val kirmizi: Double, val mavi: Double) : Kaynak {
        override val en = k.en
        override val boy = k.boy
        private val kose = (en.toDouble() * en + boy.toDouble() * boy) / 4

        private fun buyutme(x: Double, y: Double) = (1 + egim * (x * x + y * y) / kose) / (1 + max(egim, 0.0))  // kenarda boşluk kalmaz

        override fun oku(x: Int, y: Int, w: Int, h: Int, c: IntArray) {
            val ux = doubleArrayOf(x + 0.5 - en / 2.0, x + w - 0.5 - en / 2.0)
            val uy = doubleArrayOf(y + 0.5 - boy / 2.0, y + h - 0.5 - boy / 2.0)
            val yakin = buyutme(if (ux[0] * ux[1] < 0) 0.0 else min(abs(ux[0]), abs(ux[1])), if (uy[0] * uy[1] < 0) 0.0 else min(abs(uy[0]), abs(uy[1])))
            val uzak = buyutme(max(abs(ux[0]), abs(ux[1])), max(abs(uy[0]), abs(uy[1])))
            val b = listOf(yakin, uzak).flatMap { z -> listOf(1.0, 1 + 0.004 * kirmizi, 1 + 0.004 * mavi).map { it * z } }
            fun uclar(u: DoubleArray, n: Int): Pair<Int, Int> {
                val hepsi = b.flatMap { z -> u.map { it * z + n / 2.0 - 0.5 } }
                val ilk = (floor(hepsi.min()).toInt() - 2).coerceIn(0, n - 1)
                return ilk to (ceil(hepsi.max()).toInt() + 3).coerceIn(ilk + 1, n)
            }
            val (kx, kx1) = uclar(ux, en)
            val (ky, ky1) = uclar(uy, boy)
            val kw = kx1 - kx
            val kh = ky1 - ky
            val p = IntArray(kw * kh)
            k.oku(kx, ky, kw, kh, p)
            val olcek = doubleArrayOf(1 + 0.004 * kirmizi, 1.0, 1 + 0.004 * mavi)
            val tek = kirmizi == 0.0 && mavi == 0.0
            paralel(h) { bas, son ->
                val ax = FloatArray(4)
                val ay = FloatArray(4)
                for (s in bas until son) for (i in 0 until w) {
                    val px = x + i + 0.5 - en / 2.0
                    val py = y + s + 0.5 - boy / 2.0
                    val z = buyutme(px, py)
                    var renk = 0xFF shl 24
                    for (kanal in 0..2) {
                        if (kanal > 0 && tek) break
                        val sx = px * z * olcek[kanal] + en / 2.0 - 0.5 - kx
                        val sy = py * z * olcek[kanal] + boy / 2.0 - 0.5 - ky
                        val tx = floor(sx).toInt()
                        val ty = floor(sy).toInt()
                        kubik((sx - tx).toFloat(), ax)
                        kubik((sy - ty).toFloat(), ay)
                        var r = 0f
                        var g = 0f
                        var m = 0f
                        for (j in 0..3) {
                            val o = (ty + j - 1).coerceIn(0, kh - 1) * kw
                            for (q in 0..3) {
                                val v = p[o + (tx + q - 1).coerceIn(0, kw - 1)]
                                val agir = ax[q] * ay[j]
                                r += agir * (v shr 16 and 255)
                                g += agir * (v shr 8 and 255)
                                m += agir * (v and 255)
                            }
                        }
                        fun yuvarla(v: Float) = (v + 0.5f).toInt().coerceIn(0, 255)
                        renk = if (tek) renk or (yuvarla(r) shl 16) or (yuvarla(g) shl 8) or yuvarla(m) else renk or when (kanal) {
                            0 -> yuvarla(r) shl 16
                            1 -> yuvarla(g) shl 8
                            else -> yuvarla(m)
                        }
                    }
                    c[s * w + i] = renk
                }
            }
        }
    }

    // ---------- renk saçağı ----------

    /** Çok parlak bir yerin yanındaki koyu kenarda kalan mor ve yeşil şeridin rengini alır; parlaklığa dokunmaz. */
    fun sacak(c: Renk, en: Int, boy: Int, mor: Double, yesil: Double, olcek: Double) {
        val y = parlaklikDuzlemi(c, en, boy)
        val r = max(2, Math.rint(4 * olcek).toInt())
        val acik = y.uc(r, true)
        val koyu = y.uc(r, false)
        val yer = Duzlem(en, boy, FloatArray(en * boy) {
            ((acik.v[it] - 0.6f) / 0.2f).coerceIn(0f, 1f) * ((acik.v[it] - koyu.v[it] - 0.25f) / 0.2f).coerceIn(0f, 1f)
        }).gauss(max(0.5, 0.7 * olcek))
        paralel(boy) { a, b ->
            val hsv = FloatArray(3)
            for (i in a * en until b * en) {
                if (yer.v[i] == 0f) continue
                hsvYap(c.r[i].coerceIn(0f, 1f), c.g[i].coerceIn(0f, 1f), c.b[i].coerceIn(0f, 1f), hsv)
                val k = (mor.toFloat() * ((68 - abs(hsv[0] - 292)) / 15).coerceIn(0f, 1f) + yesil.toFloat() * ((60 - abs(hsv[0] - 125)) / 15).coerceIn(0f, 1f)) * yer.v[i]
                c.r[i] += (y.v[i] - c.r[i]) * k
                c.g[i] += (y.v[i] - c.g[i]) * k
                c.b[i] += (y.v[i] - c.b[i]) * k
            }
        }
    }

    // ---------- kalibrasyon ----------

    private val AC by lazy { FloatArray(65536) { val x = it / 65535.0; (if (x < 0.081) x / 4.5 else ((x + 0.099) / 1.099).pow(1 / 0.45)).toFloat() } }
    private val KAPA by lazy { FloatArray(65536) { val x = (it / 65535.0).pow(2); (if (x < 0.018) x * 4.5 else 1.099 * x.pow(0.45) - 0.099).toFloat() } }

    fun kalibre(c: Renk, en: Int, boy: Int, p: Ayar) {
        val m = matris(p)
        val golge = (p["kal_golge"] / 100 * 0.06).toFloat()
        if (m == null && golge == 0f) return
        paralel(boy) { a, b ->
            for (i in a * en until b * en) {
                var r = c.r[i].coerceIn(0f, 1f)
                var g = c.g[i].coerceIn(0f, 1f)
                var u = c.b[i].coerceIn(0f, 1f)
                if (m != null) {
                    val x = AC[(r * 65535 + 0.5f).toInt()]
                    val y = AC[(g * 65535 + 0.5f).toInt()]
                    val z = AC[(u * 65535 + 0.5f).toInt()]
                    fun kapa(o: Int) = KAPA[(sqrt((m[o] * x + m[o + 1] * y + m[o + 2] * z).coerceIn(0f, 1f)) * 65535 + 0.5f).toInt()]
                    r = kapa(0)
                    g = kapa(3)
                    u = kapa(6)
                }
                if (golge != 0f) {  // eksi yeşil, artı macenta; yalnız koyularda
                    val t = 1 - parlaklik(r, g, u).coerceIn(0f, 1f)
                    val ek = t * t * t * t * golge
                    r = (r + ek * 0.5f).coerceIn(0f, 1f)
                    g = (g - ek).coerceIn(0f, 1f)
                    u = (u + ek * 0.5f).coerceIn(0f, 1f)
                }
                c.r[i] = r
                c.g[i] = g
                c.b[i] = u
            }
        }
    }

    /** Kameranın kırmızı, yeşil ve mavisini kaydıran matris (doğrusal ışıkta); griler gri kalır. */
    private fun matris(p: Ayar): FloatArray? {
        if ((0..2).all { p["kal_t$it"] == 0.0 && p["kal_d$it"] == 0.0 }) return null
        val sutun = List(3) { i ->
            val h = FloatArray(3)
            h[0] = ((120 * i + 0.3 * p["kal_t$i"] + 360) % 360).toFloat()
            h[1] = 1f
            h[2] = 1f
            rgbYap(h)
            val v = h.map { max(it.toDouble(), 0.0).pow(2.2) }
            val l = v.average()
            v.map { l + (it - l) * (1 + p["kal_d$i"] / 250) }
        }
        return FloatArray(9) { k -> val s = k / 3; (sutun[k % 3][s] / sutun.sumOf { it[s] }).toFloat() }
    }
}
