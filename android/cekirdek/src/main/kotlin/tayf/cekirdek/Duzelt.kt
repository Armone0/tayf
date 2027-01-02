// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.round
import kotlin.math.sin
import kotlin.math.sqrt

/** Eğik ufku ve devrilen dik çizgileri düzelten kırpma; masaüstündeki islem.duzelt ile aynı arama. Çizgileri OpenCV yerine [cizgiler] bulur. */
object Duzelt {
    /** Yalnız ufuk, yalnız dik çizgiler ya da ikisi birden. */
    enum class Tur { UFUK, DIKEY, TAM }

    internal class Cizgi(val x0: Double, val y0: Double, val x1: Double, val y1: Double) {
        val boy get() = hypot(x1 - x0, y1 - y0)
    }

    private class Aci(val aci: Double, val dikey: Double, val yatay: Double) {
        operator fun get(i: Int) = if (i == 0) aci else if (i == 1) dikey else yatay
        fun kay(i: Int, d: Double) = Aci(aci + if (i == 0) d else 0.0, dikey + if (i == 1) d else 0.0, yatay + if (i == 2) d else 0.0)
    }

    /** Güvenilir çizgi yoksa null. k: küçük bir kopya yeter. */
    fun bul(k: Kaynak, p: Ayar, tur: Tur): Kirp? {
        val s = cizgiler(Mercek.duzelt(k, p))
        if (s.isEmpty()) return null
        val kirp = p.kirp.copy(kutu = Kirp.TAM)
        val uzun = max(k.en, k.boy).toDouble()
        val sinir = if (tur == Tur.UFUK) 15.0 else 25.0

        /** Çizgilerin en yakın eksene derece olarak uzaklığı; dik olanlarda ikincisi true. */
        fun sapma(v: Aci, c: List<Cizgi>): List<Pair<Double, Boolean>> {
            val M = donusum(k.en, k.boy, kirp.copy(aci = v.aci, dikeyP = v.dikey, yatayP = v.yatay)).M
            return c.map {
                val (x0, y0) = M.tasi(it.x0, it.y0)
                val (x1, y1) = M.tasi(it.x1, it.y1)
                val a = (Math.toDegrees(atan2(y1 - y0, x1 - x0)) + 360) % 180
                if (abs(a - 90) < 45) a - 90 to true else (a + 90) % 180 - 90 to false
            }
        }

        // Hangi çizginin yatay ya da dik olması gerektiği baştan seçilir; merdiven, çatı gibi eğikler dışarıda kalır
        val ilk = sapma(Aci(0.0, 0.0, 0.0), s)
        val yakin = s.indices.filter { abs(ilk[it].first) < sinir }

        fun ara(sec: List<Int>, adaylar: List<Aci>, serbest: List<Int>): Aci? {
            if (sec.isEmpty()) return null
            val c = sec.map { s[it] }
            val g = sec.map { s[it].boy / uzun }
            fun puan(v: Aci, genis: Double): Double {
                if (abs(v.aci) > sinir || max(abs(v.dikey), abs(v.yatay)) > 80) return -1e9
                var t = 0.0
                sapma(v, c).forEachIndexed { i, (a, dik) -> if (dik == ilk[sec[i]].second) t += g[i] * exp(-(a / genis) * (a / genis)) }
                return t - 1e-3 * abs(v.aci) - 2e-4 * (abs(v.dikey) + abs(v.yatay))
            }
            var v = adaylar.maxBy { puan(it, 1.5) }
            val adim = doubleArrayOf(1.0, 6.0, 6.0)
            var genis = 1.5
            while (adim[0] > 0.02) {
                var en = puan(v, genis)
                val eski = v
                for (i in serbest) for (yon in listOf(-1, 1)) {
                    val q = v.kay(i, yon * adim[i])
                    val n = puan(q, genis)
                    if (n > en) {
                        v = q
                        en = n
                    }
                }
                if (v === eski) {
                    for (i in adim.indices) adim[i] /= 2.0
                    genis = max(0.4, genis * 0.8)
                }
            }
            val son = sapma(v, c)
            val uyan = son.indices.filter { abs(son[it].first) < 0.6 }
            return v.takeIf { uyan.sumOf { g[it] } >= max(0.35, 0.25 * g.sum()) && uyan.size >= if (tur == Tur.UFUK) 1 else 3 }
        }

        val acilar = List((2 * sinir).toInt() + 1) { it - sinir }
        val perspektif = List(21) { it * 6.0 - 60 }
        val v = if (tur == Tur.UFUK) ara(yakin, acilar.map { Aci(it, 0.0, 0.0) }, listOf(0))
        else {  // dik çizgiler açıyı ve dikey perspektifi, yatay çizgiler yatay perspektifi belirler
            val dik = ara(yakin.filter { ilk[it].second }, acilar.flatMap { a -> perspektif.map { Aci(a, it, 0.0) } }, listOf(0, 1))
            if (dik == null || tur == Tur.DIKEY) dik
            else ara(yakin.filter { !ilk[it].second }, perspektif.map { Aci(dik.aci, dik.dikey, it) }, listOf(2))?.let { ara(yakin, listOf(it), listOf(0, 1, 2)) } ?: dik
        } ?: return null
        return kirp.copy(aci = round(v.aci * 10) / 10, dikeyP = round(v.dikey), yatayP = round(v.yatay))
    }

    /** Fotoğraftaki düz çizgiler, kaynak pikselinde, uzundan kısaya: aynı yöne bakan komşu kenar pikselleri birleşir, ince uzun olanlar kalır. */
    internal fun cizgiler(k: Kaynak): List<Cizgi> {
        val bol = max(1.0, max(k.en, k.boy) / 1000.0)
        val w = max(3, (k.en / bol).toInt())
        val h = max(3, (k.boy / bol).toInt())
        val c = IntArray(k.en * k.boy).also { k.oku(0, 0, k.en, k.boy, it) }
        val g = Duzlem(k.en, k.boy, FloatArray(c.size) { (0.299f * (c[it] shr 16 and 255) + 0.587f * (c[it] shr 8 and 255) + 0.114f * (c[it] and 255)) }).let { if (bol > 1) it.kucult(w, h) else it }.gauss(0.8)
        val en = g.en
        val yon = FloatArray(en * g.boy)
        val guc = FloatArray(en * g.boy)
        for (y in 0 until g.boy - 1) for (x in 0 until en - 1) {
            val i = y * en + x
            val a = g.v[i + en + 1] - g.v[i]
            val b = g.v[i + 1] - g.v[i + en]
            val dx = (a + b) / 2
            val dy = (a - b) / 2
            guc[i] = hypot(dx, dy)
            yon[i] = atan2(dy, dx)
        }
        val kalan = BooleanArray(guc.size) { guc[it] > 5.2f }
        val sira = guc.indices.filter { kalan[it] }.sortedByDescending { guc[it] }
        val esik = PI / 8
        val enAz = 0.03 * max(en, g.boy)
        val y = ArrayList<Cizgi>()
        val kuyruk = IntArray(guc.size)
        for (bas in sira) {
            if (!kalan[bas]) continue
            var n = 1
            kuyruk[0] = bas
            kalan[bas] = false
            var sx = cos(yon[bas].toDouble())
            var sy = sin(yon[bas].toDouble())
            var a = yon[bas].toDouble()
            var o = 0
            while (o < n) {
                val i = kuyruk[o++]
                for (dy in -1..1) for (dx in -1..1) {
                    val x = i % en + dx
                    val yy = i / en + dy
                    if (x < 0 || yy < 0 || x >= en || yy >= g.boy) continue
                    val j = yy * en + x
                    if (!kalan[j]) continue
                    val f = abs(Math.IEEEremainder(yon[j] - a, 2 * PI))
                    if (f > esik) continue
                    kalan[j] = false
                    kuyruk[n++] = j
                    sx += cos(yon[j].toDouble())
                    sy += sin(yon[j].toDouble())
                    a = atan2(sy, sx)
                }
            }
            if (n < enAz) continue
            // Ağırlık merkezi ve ana eksen
            var t = 0.0; var mx = 0.0; var my = 0.0
            for (q in 0 until n) { val i = kuyruk[q]; val m = guc[i].toDouble(); t += m; mx += m * (i % en); my += m * (i / en) }
            mx /= t; my /= t
            var xx = 0.0; var yy = 0.0; var xy = 0.0
            for (q in 0 until n) { val i = kuyruk[q]; val m = guc[i]; val dx = i % en - mx; val dy = i / en - my; xx += m * dx * dx; yy += m * dy * dy; xy += m * dx * dy }
            val e = atan2(2 * xy, xx - yy) / 2
            val ex = cos(e)
            val ey = sin(e)
            var u0 = 1e9; var u1 = -1e9; var v0 = 1e9; var v1 = -1e9
            for (q in 0 until n) {
                val dx = kuyruk[q] % en - mx
                val dy = kuyruk[q] / en - my
                val u = dx * ex + dy * ey
                val v = dy * ex - dx * ey
                u0 = min(u0, u); u1 = max(u1, u); v0 = min(v0, v); v1 = max(v1, v)
            }
            // Dolu ve ince değilse düz çizgi sayılmaz; kıvrılan kenar böyle elenir
            val kalin = sqrt((xx + yy - hypot(xx - yy, 2 * xy)) / 2 / t)
            if (u1 - u0 < enAz || kalin > 1.6 || n / ((u1 - u0 + 1) * (v1 - v0 + 1)) < 0.5) continue
            val ox = k.en / en.toDouble()
            val oy = k.boy / g.boy.toDouble()
            y += Cizgi((mx + u0 * ex + 1) * ox, (my + u0 * ey + 1) * oy, (mx + u1 * ex + 1) * ox, (my + u1 * ey + 1) * oy)
        }
        return y.sortedByDescending { it.boy }.take(400)
    }
}
