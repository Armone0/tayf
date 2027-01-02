// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/** Öğelerin yeri: kutuları, çevreleri, parmağın altındaki öğe. Karşılığı masaüstündeki tahta.py'nin "yer" bölümü. */

internal const val TAU = 2 * PI
internal fun yada1(x: Double) = if (x == 0.0) 1.0 else x

fun dondur(p: N, orta: N, derece: Double): N {
    if (derece == 0.0) return p
    val a = Math.toRadians(derece)
    val x = p.x - orta.x
    val y = p.y - orta.y
    return N(orta.x + x * cos(a) - y * sin(a), orta.y + x * sin(a) + y * cos(a))
}

/** Tahtadaki nokta -> öğenin dönmemiş hâlindeki yeri. */
fun yerel(o: Oge, p: N) = dondur(p, o.orta, -o.aci)

private fun saran(L: List<N>) = Kutu(L.minOf { it.x }, L.minOf { it.y }, L.maxOf { it.x }, L.maxOf { it.y })

/** Dönmüş öğeyi saran kutu. */
fun kutusu(o: Oge): Kutu {
    val m = o.orta
    val L = listOf(N(o.x, o.y), N(o.x + o.w, o.y), N(o.x + o.w, o.y + o.h), N(o.x, o.y + o.h)).mapTo(ArrayList()) { dondur(it, m, o.aci) }
    if ((o.tur == "cizgi" || o.tur == "ok") && o.noktalar.size > 2) ornekle(o).mapTo(L) { N(o.x + it.x, o.y + it.y) }
    return saran(L)
}

fun kapsam(ogeler: List<Oge>): Kutu? {
    if (ogeler.isEmpty()) return null
    val L = ogeler.map(::kutusu)
    return Kutu(L.minOf { it.x0 }, L.minOf { it.y0 }, L.maxOf { it.x1 }, L.maxOf { it.y1 })
}

/** Köşeli şeklin her köşesi için giriş, köşe, çıkış; köşe keskinse üçü aynı. */
internal class Kose(val a: N, val k: N, val b: N)

internal fun koseler(o: Oge): List<Kose> {
    val (w, h) = o.w to o.h
    val L: List<N>
    val r: Double
    if (o.tur == "baklava") {
        L = listOf(N(w / 2, 0.0), N(w, h / 2), N(w / 2, h), N(0.0, h / 2))
        r = min(hypot(w, h) * 0.08, 32.0)
    } else {
        L = listOf(N(0.0, 0.0), N(w, 0.0), N(w, h), N(0.0, h))
        r = min(min(w, h) * 0.25, 32.0)
    }
    if (!o.yuvarlak || o.tur !in SEKILLER || r < 1) return L.map { Kose(it, it, it) }
    return L.mapIndexed { i, p ->
        fun uc(q: N): N {
            val t = min(r / yada1(uzaklik(p, q)), 0.5)
            return N(p.x + (q.x - p.x) * t, p.y + (q.y - p.y) * t)
        }
        Kose(uc(L[(i + 3) % 4]), p, uc(L[(i + 1) % 4]))
    }
}

/** Şeklin çevresi, kutunun köşesine göre noktalar. */
fun cevre(o: Oge): List<N> {
    if (o.noktalar.isNotEmpty()) return ornekle(o).dropLast(1)
    if (o.tur == "elips") return List(60) { N(o.w / 2 * (1 + cos(it * TAU / 60)), o.h / 2 * (1 + sin(it * TAU / 60))) }
    val L = ArrayList<N>()
    for (k in koseler(o)) {
        if (k.a == k.b) L += k.a
        else for (t in doubleArrayOf(0.0, 0.2, 0.4, 0.6, 0.8, 1.0)) {
            fun n(j: Int) = (1 - t) * (1 - t) * k.a[j] + 2 * t * (1 - t) * k.k[j] + t * t * k.b[j]
            L += N(n(0), n(1))
        }
    }
    return L
}

/** Noktalardan geçen yumuşak eğrinin parçaları: her biri x1, y1, x2, y2, x, y. */
internal fun egri(L: List<N>): List<DoubleArray> {
    val tur = L.first() == L.last()  // kapalı eğri başladığı yerden de yumuşak geçer
    val n = L.size
    return List(n - 1) { i ->
        val a = if (tur && i == 0) L[n - 2] else L[max(i - 1, 0)]
        val b = L[i]
        val c = L[i + 1]
        val d = if (tur && i == n - 2) L[1] else L[min(i + 2, n - 1)]
        doubleArrayOf(b.x + (c.x - a.x) / 6, b.y + (c.y - a.y) / 6, c.x - (d.x - b.x) / 6, c.y - (d.y - b.y) / 6, c.x, c.y)
    }
}

/** Çizginin göründüğü yol, kutunun köşesine göre sık noktalar. */
fun ornekle(o: Oge): List<N> {
    val L = o.noktalar
    if (!o.yuvarlak || o.dik || o.tur == "kalem" || L.size < 3) return L
    val s = ArrayList<N>(L.size * 10)
    s += L[0]
    var a = L[0]
    for (e in egri(L)) {
        for (i in 1..10) {
            val t = i / 10.0
            val u = 1 - t
            val k0 = u * u * u
            val k1 = 3 * t * u * u
            val k2 = 3 * t * t * u
            val k3 = t * t * t
            s += N(k0 * a.x + k1 * e[0] + k2 * e[2] + k3 * e[4], k0 * a.y + k1 * e[1] + k2 * e[3] + k3 * e[5])
        }
        a = N(e[4], e[5])
    }
    return s
}

/** Çizginin uzunluğunun ortası; yazısı oraya gelir. */
fun yolOrtasi(o: Oge): N {
    val L = ornekle(o)
    var kalan = L.zipWithNext(::uzaklik).sum() / 2
    for ((a, b) in L.zipWithNext()) {
        val d = uzaklik(a, b)
        if (d != 0.0 && d >= kalan) return N(a.x + (b.x - a.x) * kalan / d, a.y + (b.y - a.y) * kalan / d)
        kalan -= d
    }
    return L.last()
}

internal fun parcaya(p: N, a: N, b: N): Double {
    val dx = b.x - a.x
    val dy = b.y - a.y
    val t = (((p.x - a.x) * dx + (p.y - a.y) * dy) / yada1(dx * dx + dy * dy)).coerceIn(0.0, 1.0)
    return hypot(p.x - a.x - t * dx, p.y - a.y - t * dy)
}

/** Kapalı çevrenin ardışık kenarları. */
internal inline fun kenarlar(L: List<N>, is_: (N, N) -> Unit) {
    for (i in L.indices) is_(L[i], L[if (i + 1 < L.size) i + 1 else 0])
}

internal fun icindeMi(p: N, L: List<N>): Boolean {
    var ic = false
    kenarlar(L) { a, b -> if ((a.y > p.y) != (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) ic = !ic }
    return ic
}

/** 2: çizginin ya da dolu yerin üstünde, 1: boş şeklin içinde, 0: değmiyor. */
fun degdi(o: Oge, p: N, pay: Double): Int {
    val t = yerel(o, p)
    val q = N(t.x - o.x, t.y - o.y)
    if (o.cizgiMi) {
        val L = ornekle(o)
        val d = if (L.size < 2) uzaklik(q, L[0]) else (0 until L.size - 1).minOf { parcaya(q, L[it], L[it + 1]) }
        return if (d <= pay + o.kalinlik) 2 else 0
    }
    if (o.tur == "cerceve" && o.metin.isNotEmpty() && q.x in 0.0..o.metin.length * o.boy * 0.7 && q.y in -o.boy * 1.7..0.0) return 2
    if (q.x < -pay || q.x > o.w + pay || q.y < -pay || q.y > o.h + pay) return 0
    if (o.tur == "yazi" || o.tur == "resim") return 2
    if (o.tur == "cerceve") return if (pay < q.x && q.x < o.w - pay && pay < q.y && q.y < o.h - pay) 0 else 2
    val L = cevre(o)
    kenarlar(L) { a, b -> if (parcaya(q, a, b) <= pay + o.kalinlik / 2) return 2 }
    return if (!icindeMi(q, L)) 0 else if (o.dolgu.isNotEmpty() || o.metin.isNotEmpty()) 2 else 1
}

/** Noktadaki öğe: önce üstte duran çizgi ya da dolu yer, yoksa içi boş şekillerin en küçüğü. */
fun Belge.bul(p: N, pay: Double, kilitli: Boolean = false): Oge? {
    var bos: Oge? = null
    for (o in ogeler.asReversed()) {
        if (o.kilitli && !kilitli) continue
        when (degdi(o, p, pay)) {
            2 -> return o
            1 -> if (bos == null || o.w * o.h < bos.w * bos.h) bos = o
        }
    }
    return bos
}

/** Elle çizilen kapalı eğrinin içinde en az yarısı kalan öğeler; çerçevenin tamamı içeride olmalıdır. */
fun Belge.cevrilenler(L: List<N>): List<Oge> {
    if (L.size < 3) return emptyList()
    val s = saran(L)
    return ogeler.filter { o ->
        val k = kutusu(o)
        if (o.kilitli || k.x0 > s.x1 || k.x1 < s.x0 || k.y0 > s.y1 || k.y1 < s.y0) return@filter false
        val n = ArrayList<N>()
        if (o.cizgiMi) ornekle(o).mapTo(n) { N(o.x + it.x, o.y + it.y) }
        else {
            val m = o.orta
            kenarlar(cevre(o)) { a, c -> for (i in 0..3) n += dondur(N(o.x + a.x + (c.x - a.x) * i / 4, o.y + a.y + (c.y - a.y) * i / 4), m, o.aci) }
        }
        val secilen = n.filterIndexed { i, _ -> i % max(1, n.size / 40) == 0 }
        secilen.count { icindeMi(it, L) } >= secilen.size * (if (o.tur == "cerceve") 1.0 else 0.5)
    }
}
