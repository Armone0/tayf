// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/** Elle çizilen izi düzgün şekle çevirir. Karşılığı masaüstündeki tahtatani.py. */
object Tani {
    private const val EN_KISA = 60.0  // bundan kısa iz noktadır, harftir; şekil aranmaz

    /** yer: çizgi ve okta iki uç, üçgende üç köşe. Ötekilerde kutu ve açı. */
    class Sonuc(val tur: String, val yer: List<N>, val orta: N = N(0.0, 0.0), val w: Double = 0.0, val h: Double = 0.0, val aci: Double = 0.0)

    private fun uzunluk(L: List<N>) = (1 until L.size).sumOf { uzaklik(L[it - 1], L[it]) }

    /** Yol boyunca eşit aralıklı n + 1 nokta. */
    private fun sirala(L: List<N>, n: Int): List<N> {
        val adim = uzunluk(L) / n
        val S = arrayListOf(L[0])
        var a = L[0]
        var kalan = 0.0
        for (b in L.drop(1)) {
            var d = uzaklik(a, b)
            while (d != 0.0 && kalan + d >= adim && S.size < n) {
                val t = (adim - kalan) / d
                a = N(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t)
                S += a
                d = uzaklik(a, b)
                kalan = 0.0
            }
            kalan += d
            a = b
        }
        return S + L.last()
    }

    /** p'nin a'dan b'ye giden doğrunun soluna ya da sağına işaretli uzaklığı. */
    private fun yan(p: N, a: N, b: N) = ((b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)) / yada1(uzaklik(a, b))

    /** Yol uçlarının arasında düz gidiyor mu; ileri geri giden iz düz değildir. */
    private fun duz(L: List<N>, pay: Double): Boolean {
        val uz = uzaklik(L.first(), L.last())
        return uz > 0 && L.maxOf { abs(yan(it, L.first(), L.last())) } <= pay * uz && uzunluk(L) <= uz * 1.15
    }

    /** Az eğik çizilen çizginin ucunu yatay ya da dikey getirir. */
    private fun dogrult(a: N, b: N): N {
        val x = abs(b.x - a.x)
        val y = abs(b.y - a.y)
        return if (y < 0.06 * x) N(b.x, a.y) else if (x < 0.06 * y) N(a.x, b.y) else b
    }

    private fun acik(L: List<N>): Sonuc? {
        if (duz(L, 0.07)) return Sonuc("cizgi", listOf(L.first(), L.last()))
        val D = L.map { uzaklik(L[0], it) }
        var uc = D.indexOfFirst { it >= 0.92 * D.max() }
        while (uc + 1 < D.size && D[uc + 1] > D[uc]) uc++  // başı çizerken uca yeniden dönülür: ilk varış aranır
        val govde = L.subList(0, uc + 1)
        val bas = L.subList(uc, L.size)
        val uz = D[uc]
        if (govde.size > 4 && bas.size > 3 && duz(govde, 0.09) && bas.maxOf { uzaklik(it, L[uc]) } < 0.5 * uz) {
            val Y = bas.map { yan(it, L[0], L[uc]) }
            if (Y.max() > 0.04 * uz && Y.min() < -0.04 * uz) return Sonuc("ok", listOf(L[0], L[uc]))  // iki kanadı da çizilmiş
        }
        return null
    }

    private fun kapali(L: List<N>): Sonuc? {
        val sifir = N(0.0, 0.0)
        val aday = ArrayList<Pair<Double, Sonuc>>()
        for (derece in -40..40 step 5) {
            val P = L.map { dondur(it, sifir, -derece.toDouble()) }
            val x0 = P.minOf { it.x }
            val y0 = P.minOf { it.y }
            val x1 = P.maxOf { it.x }
            val y1 = P.maxOf { it.y }
            val w = x1 - x0
            val h = y1 - y0
            if (min(w, h) < 0.12 * max(w, h)) continue
            fun ort(f: (Double, Double) -> Double) = P.sumOf { abs(f(abs(2 * (it.x - x0) / w - 1), abs(2 * (it.y - y0) / h - 1)) - 1) } / P.size
            val eksi = if (derece != 0) 0.035 else 0.0  // biraz eğik çizilen düz sayılır
            val m = dondur(N((x0 + x1) / 2, (y0 + y1) / 2), sifir, derece.toDouble())
            aday += ort { x, y -> hypot(x, y) } + eksi to Sonuc("elips", emptyList(), m, w, h, derece.toDouble())
            aday += ort { x, y -> max(x, y) } + eksi to Sonuc("kutu", emptyList(), m, w, h, derece.toDouble())
            if (derece == 0) aday += ort { x, y -> x + y } / 1.2 to Sonuc("baklava", emptyList(), m, w, h)
        }
        val Y = L.filterIndexed { i, _ -> i % 2 == 0 }
        var U = listOf(Y[0], Y[1], Y[2])
        var enBuyuk = -1.0
        for (i in Y.indices) for (j in i + 1 until Y.size) for (k in j + 1 until Y.size) {
            val alan = abs(yan(Y[k], Y[i], Y[j])) * uzaklik(Y[i], Y[j])
            if (alan > enBuyuk) {
                enBuyuk = alan
                U = listOf(Y[i], Y[j], Y[k])
            }
        }
        val kosegen = hypot(L.maxOf { it.x } - L.minOf { it.x }, L.maxOf { it.y } - L.minOf { it.y })
        aday += L.sumOf { p -> (0..2).minOf { parcaya(p, U[it], U[(it + 1) % 3]) } } / L.size / (kosegen / 3.2) + 0.01 to Sonuc("ucgen", U)
        val (hata, s) = aday.minBy { it.first }
        if (hata > 0.12) return null
        if (s.tur != "ucgen" && abs(s.w - s.h) < 0.15 * max(s.w, s.h)) {  // daireye, kareye benzeyen öyledir
            val k = (s.w + s.h) / 2
            return Sonuc(s.tur, s.yer, s.orta, k, k, if (s.tur == "elips") 0.0 else s.aci)
        }
        return s
    }

    /** İzin benzediği şekil ya da null. */
    fun tani(L: List<N>): Sonuc? {
        if (L.size < 2 || uzunluk(L) < EN_KISA) return null
        val S = sirala(L, 64)
        val kosegen = hypot(S.maxOf { it.x } - S.minOf { it.x }, S.maxOf { it.y } - S.minOf { it.y })
        return if (uzaklik(S.first(), S.last()) < 0.25 * kosegen && uzunluk(S) > 1.6 * kosegen) kapali(S) else acik(S)
    }

    /** Ayrı çizilen ok başının (iki kısa düz parça) köşesi ya da null. */
    private fun okBasi(L: List<N>): N? {
        val S = sirala(L, 32)
        val i = S.indices.maxBy { abs(yan(S[it], S.first(), S.last())) }
        if (i !in 6..26 || !duz(S.subList(0, i + 1), 0.15) || !duz(S.subList(i, S.size), 0.15)) return null
        fun aci(p: N) = atan2(p.y - S[i].y, p.x - S[i].x)
        return S[i].takeIf { abs(Math.IEEEremainder(aci(S.first()) - aci(S.last()), TAU)).let { a -> 0.4 < a && a < 2.3 } }
    }

    /**
     * Numaralı kalem izinin yerine düzgün şekil koyar; şekil bulunmazsa null. Bir çizginin ucuna çizilen baş o çizgiyi ok yapar.
     * bag(tür, belge, nokta, öteki uç): çizginin ucunun bağlanacağı şekil.
     */
    fun cevir(b: Belge, no: Int, bag: (String, Belge, N, Bag?) -> Bag? = { _, _, _, _ -> null }): Belge? {
        val i = b.ogeler.indexOfFirst { it.id == no }
        val o = b.ogeler[i]
        val L = o.mutlak
        var bulunan = tani(L)
        var atilan = -1
        val k = if (bulunan == null || bulunan.tur == "ucgen" || bulunan.tur == "baklava") okBasi(L) else null
        if (k != null) {
            val boy = max(uzaklik(k, L.first()), uzaklik(k, L.last()))
            for (x in b.ogeler.subList(max(0, i - 3), i).asReversed()) {
                if (x.tur != "kalem" && x.tur != "cizgi" || x.kilitli || x.kapali || x.noktalar.size < 2) continue
                val m = x.mutlak
                if (x.tur == "cizgi" && m.size != 2 || x.tur == "kalem" && tani(m)?.tur != "cizgi") continue
                val (bas, son) = if (uzaklik(m.last(), k) <= uzaklik(m.first(), k)) m.first() to m.last() else m.last() to m.first()
                if (uzaklik(son, k) < 0.6 * boy && uzaklik(bas, k) > boy) {
                    bulunan = Sonuc("ok", listOf(bas, k))
                    atilan = x.id
                    break
                }
            }
        }
        val s = bulunan ?: return null
        val ornek = Oge(o.id, s.tur, cizgi = o.cizgi, kalinlik = o.kalinlik, opaklik = o.opaklik, grup = o.grup, tohum = o.tohum, puruz = 0)
        val yeni = when (s.tur) {
            "cizgi", "ok" -> {
                val c = b.copy(ogeler = b.ogeler.filter { it.id != o.id && it.id != atilan })
                val bas = bag(s.tur, c, s.yer[0], null)
                val son = bag(s.tur, c, s.yer[1], bas)
                ornek.copy(bas = bas, son = son, ucSon = if (s.tur == "ok") "ok" else "").noktali(if (bas != null || son != null) s.yer else listOf(s.yer[0], dogrult(s.yer[0], s.yer[1])))
            }
            "ucgen" -> ornek.copy(tur = "cizgi", yuvarlak = false).noktali(s.yer + s.yer[0])
            else -> ornek.copy(x = s.orta.x - s.w / 2, y = s.orta.y - s.h / 2, w = s.w, h = s.h, aci = s.aci.mod(360.0), yuvarlak = false)
        }
        return b.copy(ogeler = b.ogeler.filter { it.id != atilan }.map { if (it.id == no) yeni else it }).oturt(setOf(no))
    }
}
