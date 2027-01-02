// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.util.Base64
import java.util.zip.CRC32
import java.util.zip.DeflaterOutputStream
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min

/**
 * Kişiyi ve manzaranın yerlerini bulup maske yapar; masaüstündeki arkaplan.py ile aynı modeller ve adımlar.
 * kos: modeli çalıştırır. Girdi [1, kenar, kenar, 3], çıktı düz dizi.
 */
object Bul {
    /** Adlar masaüstüyle aynı; sağdakiler modelin sınıfları. */
    val KISI = linkedMapOf("Bütün kişi" to listOf(1, 2, 3, 4, 5), "Yüz" to listOf(3), "Saç" to listOf(1), "Vücut teni" to listOf(2), "Kıyafet" to listOf(4))

    /** Masaüstü gökyüzünü modelsiz bulur; burada o da modelden. */
    val MANZARA = linkedMapOf("Gökyüzü" to listOf(3), "Yeşillik" to listOf(5, 10, 18, 30, 67, 73), "Su" to listOf(22, 27, 61, 105, 110, 114, 129), "Dağ ve kaya" to listOf(17, 35, 69),
        "Bina" to listOf(2, 26, 49, 62, 80, 85), "Yol ve toprak" to listOf(7, 12, 14, 47, 53, 55, 92, 95))
    private const val K = 256
    private const val M = 513

    /** Modelin bakacağı görüntü: ışık ve renk ayarları uygulanmamış, kırpılmamış, en çok 1024. */
    class Girdi(val k: List<Duzlem>) {
        val en get() = k[0].en
        val boy get() = k[0].boy
    }

    fun girdi(asil: Kaynak, p: Ayar): Girdi {
        val k = Lekesiz.yap(Mercek.duzelt(asil, p), p.lekeler)
        val c = IntArray(k.en * k.boy).also { k.oku(0, 0, k.en, k.boy, it) }
        val o = min(1.0, 1024.0 / max(k.en, k.boy))
        return Girdi(listOf(16, 8, 0).map { s -> boyla(Duzlem(k.en, k.boy, FloatArray(c.size) { (c[it] shr s and 255).toFloat() }), max(1, Math.rint(k.en * o).toInt()), max(1, Math.rint(k.boy * o).toInt()), true) })
    }

    private fun boyla(d: Duzlem, en: Int, boy: Int, kucult: Boolean): Duzlem {
        if (d.en == en && d.boy == boy) return d
        val y = if (kucult) d.kucult(en, boy) else d.buyut(en, boy)
        for (i in y.v.indices) y.v[i] = Math.rint(y.v[i].toDouble()).toFloat()
        return y
    }

    private fun Duzlem.kes(x0: Int, y0: Int, x1: Int, y1: Int) = Duzlem(x1 - x0, y1 - y0).also { for (y in y0 until y1) v.copyInto(it.v, (y - y0) * it.en, y * en + x0, y * en + x1) }

    /** Seçilen sınıfların olasılığı. */
    private fun olasilik(s: FloatArray, kenar: Int, siniflar: List<Int>): Duzlem {
        val n = s.size / (kenar * kenar)
        return Duzlem(kenar, kenar, FloatArray(kenar * kenar) { i ->
            var uc = Float.NEGATIVE_INFINITY
            for (j in 0 until n) uc = max(uc, s[i * n + j])
            var t = 0f
            for (j in 0 until n) t += exp(s[i * n + j] - uc)
            var y = 0f
            for (j in siniflar) y += exp(s[i * n + j] - uc)
            y / t
        })
    }

    /** Fotoğrafta yoksa null. */
    fun kisi(g: Girdi, yer: String, kos: (FloatArray) -> FloatArray): Duzlem? {
        fun bak(k: List<Duzlem>): FloatArray {
            val q = k.map { boyla(it, K, K, min(it.en, it.boy) > K) }
            return kos(FloatArray(K * K * 3) { q[it % 3].v[it / 3] / 255 })
        }
        val w = g.en
        val h = g.boy
        var s = bak(g.k)
        val arka = olasilik(s, K, listOf(0)).v
        var sol = K
        var ust = K
        var sag = -1
        var alt = -1
        var n = 0
        for (i in arka.indices) if (arka[i] < 0.5f) {
            sol = min(sol, i % K)
            sag = max(sag, i % K)
            ust = min(ust, i / K)
            alt = max(alt, i / K)
            n++
        }
        if (n < 60) return null
        // Model 256 piksele bakar: kişi kareyi doldurmuyorsa yalnız onun çevresine bir daha bakılır, kenar incelir
        val ax = sol.toDouble() / K * w
        val bx = (sag + 1.0) / K * w
        val ay = ust.toDouble() / K * h
        val by = (alt + 1.0) / K * h
        val pay = 0.15 * max(bx - ax, by - ay)
        var x0 = max(0.0, ax - pay).toInt()
        var y0 = max(0.0, ay - pay).toInt()
        var x1 = min(w.toDouble(), bx + pay).toInt()
        var y1 = min(h.toDouble(), by + pay).toInt()
        if ((x1 - x0) * (y1 - y0) < 0.8 * w * h) s = bak(g.k.map { it.kes(x0, y0, x1, y1) }) else {
            x0 = 0
            y0 = 0
            x1 = w
            y1 = h
        }
        val m = olasilik(s, K, KISI.getValue(yer))
        if (m.v.count { it > 0.5f } < 60) return null
        val b = m.buyut(x1 - x0, y1 - y0)
        val tam = Duzlem(w, h)
        for (y in y0 until y1) b.v.copyInto(tam.v, y * w + x0, (y - y0) * b.en, (y - y0 + 1) * b.en)
        return kenaraUydur(tam, g, max(x1 - x0, y1 - y0) * 5 / 256 / 2)
    }

    /** Fotoğrafta yoksa null. */
    fun manzara(g: Girdi, yer: String, kos: (FloatArray) -> FloatArray): Duzlem? {
        val o = M.toDouble() / max(g.en, g.boy)
        val kw = max(1, Math.rint(g.en * o).toInt())
        val kh = max(1, Math.rint(g.boy * o).toInt())
        val x = FloatArray(M * M * 3)  // artan yer gri kalır
        g.k.forEachIndexed { n, d ->
            val q = boyla(d, kw, kh, o < 1)
            for (y in 0 until kh) for (i in 0 until kw) x[(y * M + i) * 3 + n] = q.v[y * kw + i] / 127.5f - 1
        }
        val c = olasilik(kos(x), (M + 3) / 4, MANZARA.getValue(yer))
        // Çıktının her noktası girdinin dört pikselinde bir: köşeler çakışık
        val m = Duzlem(kw, kh)
        for (y in 0 until kh) for (i in 0 until kw) {
            val x0 = i / 4
            val y0 = y / 4
            val x1 = min(x0 + 1, c.en - 1)
            val y1 = min(y0 + 1, c.boy - 1)
            val fx = i % 4 / 4f
            val fy = y % 4 / 4f
            fun sira(s: Int) = c.v[s * c.en + x0] * (1 - fx) + c.v[s * c.en + x1] * fx
            m.v[y * kw + i] = sira(y0) * (1 - fy) + sira(y1) * fy
        }
        if (m.v.count { it > 0.5f } < 0.005 * m.v.size) return null
        return kenaraUydur(m.buyut(g.en, g.boy), g, max(g.en, g.boy) * 5 / 256 / 2)
    }

    /** Maskenin kenarını fotoğrafın kenarına oturtur: çatıda keskin kalır, ışık halesinde yavaşça azalır (guided filter). */
    private fun kenaraUydur(m: Duzlem, g: Girdi, r: Int): Duzlem {
        val q = Duzlem(g.en, g.boy, FloatArray(m.v.size) { kotlin.math.sqrt(Math.rint(parlaklik(g.k[0].v[it], g.k[1].v[it], g.k[2].v[it]).toDouble()).toFloat() / 255) })
        fun carpim(a: Duzlem, b: Duzlem) = Duzlem(a.en, a.boy, FloatArray(a.v.size) { a.v[it] * b.v[it] })
        val om = m.kutu(r)
        val og = q.kutu(r)
        val mg = carpim(m, q).kutu(r)
        val gg = carpim(q, q).kutu(r)
        val a = Duzlem(m.en, m.boy, FloatArray(m.v.size) { (mg.v[it] - om.v[it] * og.v[it]) / (gg.v[it] - og.v[it] * og.v[it] + 1e-4f) })
        val b = Duzlem(m.en, m.boy, FloatArray(m.v.size) { om.v[it] - a.v[it] * og.v[it] })
        val oa = a.kutu(r)
        val ob = b.kutu(r)
        return Duzlem(m.en, m.boy, FloatArray(m.v.size) { ((oa.v[it] * q.v[it] + ob.v[it] - 0.1f) / 0.8f).coerceIn(0f, 1f) })
    }

    /** Masaüstünün de okuduğu hazır çizilmiş maske. */
    fun maske(ad: String, d: Duzlem) = Maske("resim", ad = ad, png = Base64.getEncoder().encodeToString(png(d)))

    /** 8 bit gri PNG: Android'in yazdığı renkli olur, üç kat yer tutar. */
    fun png(d: Duzlem): ByteArray {
        val y = ByteArrayOutputStream()
        val o = DataOutputStream(y)
        fun parca(ad: String, b: ByteArray) {
            val t = ad.toByteArray() + b
            o.writeInt(b.size)
            o.write(t)
            o.writeInt(CRC32().apply { update(t) }.value.toInt())
        }
        o.write(byteArrayOf(0x89.toByte(), 0x50, 0x4E, 0x47, 13, 10, 26, 10))
        parca("IHDR", ByteArrayOutputStream().also { b -> DataOutputStream(b).run { writeInt(d.en); writeInt(d.boy); write(byteArrayOf(8, 0, 0, 0, 0)) } }.toByteArray())
        parca("IDAT", ByteArrayOutputStream().also { b ->
            DeflaterOutputStream(b).use { z ->
                val s = ByteArray(d.en + 1)
                s[0] = 1  // her piksel solundakinden farkıyla
                for (r in 0 until d.boy) {
                    var once = 0
                    for (x in 0 until d.en) {
                        val v = (d.v[r * d.en + x].coerceIn(0f, 1f) * 255 + 0.5f).toInt()
                        s[x + 1] = (v - once).toByte()
                        once = v
                    }
                    z.write(s)
                }
            }
        }.toByteArray())
        parca("IEND", ByteArray(0))
        return y.toByteArray()
    }
}
