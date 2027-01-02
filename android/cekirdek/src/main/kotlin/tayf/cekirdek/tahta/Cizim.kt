// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import kotlin.math.PI
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/** Elle çizilmiş görünüm. Karşılığı masaüstündeki tahta.py'de aynı adlı bölüm: aynı tohum iki tarafta da aynı çizgiyi verir. */

/** Yol: her komut bir harf (M, L, C) ve noktaları. */
class Yol {
    val komut = StringBuilder()
    val sayi = ArrayList<Double>()
    val bos get() = komut.isEmpty()
    val sonX get() = sayi[sayi.size - 2]
    val sonY get() = sayi[sayi.size - 1]

    fun git(x: Double, y: Double) = koy('M', x, y)
    fun duz(x: Double, y: Double) = koy('L', x, y)
    fun egri(vararg s: Double) = koy('C', *s)
    fun duz(p: N) = duz(p.x, p.y)

    /** Köşesi k'de olan ikinci dereceden eğri. */
    fun kivril(kx: Double, ky: Double, x: Double, y: Double): Yol {
        val a = sonX
        val b = sonY
        return egri(a + (kx - a) * 2 / 3, b + (ky - b) * 2 / 3, x + (kx - x) * 2 / 3, y + (ky - y) * 2 / 3, x, y)
    }

    private fun koy(k: Char, vararg s: Double) = apply {
        komut.append(k)
        for (x in s) sayi += x
    }

    fun kat(o: Yol, ilksiz: Boolean = false) = apply {
        komut.append(o.komut, if (ilksiz) 1 else 0, o.komut.length)
        sayi.addAll(if (ilksiz) o.sayi.subList(2, o.sayi.size) else o.sayi)
    }

    companion object {
        fun cokgen(L: List<N>, kapat: Boolean = false) = Yol().apply {
            git(L[0].x, L[0].y)
            for (i in 1 until L.size) duz(L[i])
            if (kapat) duz(L[0])
        }

        fun yumusak(L: List<N>) = Yol().apply {
            git(L[0].x, L[0].y)
            for (e in egri(L)) egri(*e)
        }
    }
}

/** Çizilecek tek parça; kalinlik 0 ise içi doldurulur. kesik: çizgi kalınlığının katı olarak dolu, boş. */
class Vurus(val yol: Yol, val renk: String, val kalinlik: Double = 0.0, val kesik: DoubleArray? = null)

private fun elCizgisi(r: Rastgele, a: N, b: N, guc: Double): Yol {
    val uz = uzaklik(a, b)
    val g = guc * (min(1.0, uz / 40) * (if (uz < 250) 1.0 else max(0.5, 250 / uz)))
    fun j(k: Double = 1.0) = r.arasi(-g, g) * k
    val nx = (b.y - a.y) / yada1(uz)
    val ny = (a.x - b.x) / yada1(uz)
    val bukum = r.arasi(-1.0, 1.0) * min(uz * 0.012, 5.0) * min(g, 1.5)
    val t = r.arasi(0.3, 0.45)
    val x1 = a.x + (b.x - a.x) * t + nx * bukum + j(0.5)
    val y1 = a.y + (b.y - a.y) * t + ny * bukum + j(0.5)
    val x2 = a.x + (b.x - a.x) * (t + 0.3) + nx * bukum + j(0.5)
    val y2 = a.y + (b.y - a.y) * (t + 0.3) + ny * bukum + j(0.5)
    return Yol().git(a.x + j(), a.y + j()).egri(x1, y1, x2, y2, b.x + j(), b.y + j())
}

/** Şeklin çevresinden bir geçiş; g 0 ise cetvelle çizilmiş gibi düzgün. */
private fun cevreYolu(r: Rastgele, o: Oge, g: Double): Yol {
    fun j() = if (g != 0.0) r.arasi(-g, g) else 0.0
    if (o.tur == "elips") {
        val rx = o.w / 2
        val ry = o.h / 2
        if (g == 0.0) {
            val k = 0.5523
            val y = Yol().git(2 * rx, ry)
            for ((c, s) in listOf(N(1.0, 0.0) to N(0.0, 1.0), N(0.0, 1.0) to N(-1.0, 0.0), N(-1.0, 0.0) to N(0.0, -1.0), N(0.0, -1.0) to N(1.0, 0.0)))
                y.egri(rx * (1 + c.x + k * s.x), ry * (1 + c.y + k * s.y), rx * (1 + s.x + k * c.x), ry * (1 + s.y + k * c.y), rx * (1 + s.x), ry * (1 + s.y))
            return y
        }
        val ilk = r.arasi(0.0, TAU)
        val s = min(g, min(rx, ry) * 0.12)
        return Yol.yumusak(List(12) { i ->
            val x = rx + (rx + r.arasi(-s, s)) * cos(ilk + i * TAU / 10)
            N(x, ry + (ry + r.arasi(-s, s)) * sin(ilk + i * TAU / 10))
        })
    }
    val K = koseler(o)
    if (g != 0.0 && K.all { it.a == it.b }) return Yol().apply { for (i in 0..3) kat(elCizgisi(r, K[i].k, K[(i + 1) % 4].k, g)) }
    val y = Yol().git(K[0].b.x + j(), K[0].b.y + j())
    for (i in 0..3) {
        val k = K[(i + 1) % 4]
        if (g != 0.0) y.kat(elCizgisi(r, K[i].b, k.a, g), true) else y.duz(k.a)
        if (k.a != k.b) {
            val x = k.b.x + j()
            y.kivril(k.k.x, k.k.y, x, k.b.y + j())
        }
    }
    return y
}

/** Çokgenin içini eğik çizgilerle doldurur. */
private fun tara(r: Rastgele, L: List<N>, derece: Double, aralik: Double, g: Double): Yol {
    val sifir = N(0.0, 0.0)
    val P = L.map { dondur(it, sifir, -derece) }
    val y0 = P.minOf { it.y }
    val y1 = P.maxOf { it.y }
    val ara = max(aralik, (y1 - y0) / 400)
    val yol = Yol()
    var y = y0 + ara / 2
    while (y < y1) {
        val X = ArrayList<Double>()
        kenarlar(P) { a, b -> if ((a.y > y) != (b.y > y)) X += a.x + (y - a.y) * (b.x - a.x) / (b.y - a.y) }
        X.sort()
        for (i in 0 until X.size - 1 step 2) if (X[i + 1] - X[i] > 1) yol.kat(elCizgisi(r, dondur(N(X[i], y), sifir, derece), dondur(N(X[i + 1], y), sifir, derece), g))
        y += ara
    }
    return yol
}

/** Kalem izi: hızlı giden yerde incelen dolu şerit. */
private fun murekkep(L: List<N>, kalinlik: Double): Yol {
    val r0 = kalinlik * 1.1
    if (L.size < 3 && uzaklik(L.first(), L.last()) < 1) {
        val (x, y) = L[0].x to L[0].y
        return Yol().git(x + r0, y).apply { for (i in 1..16) duz(x + r0 * cos(i * TAU / 16), y + r0 * sin(i * TAU / 16)) }
    }
    val P = arrayListOf(L[0])
    val r = arrayListOf(r0 * 0.7)
    for (i in 1 until L.size) {  // titremeyi süz
        val s = P.last()
        val q = N(s.x + (L[i].x - s.x) * 0.6, s.y + (L[i].y - s.y) * 0.6)
        val d = uzaklik(q, s)
        if (d > 0.05) {
            P += q
            r += r.last() + (r0 * (1.15 - 0.6 * min(1.0, d / (kalinlik * 8))) - r.last()) * 0.3
        }
    }
    P += L.last()
    r += r.last() * 0.7
    val sol = ArrayList<N>()
    val sag = ArrayList<N>()
    var onceki = Double.NaN
    for ((i, p) in P.withIndex()) {
        val a = P[max(i - 1, 0)]
        val b = P[min(i + 1, P.size - 1)]
        if (uzaklik(a, b) == 0.0) continue
        val aci = atan2(b.y - a.y, b.x - a.x)
        fun koy(t: Double) {
            sol += N(p.x + r[i] * sin(t), p.y - r[i] * cos(t))
            sag += N(p.x - r[i] * sin(t), p.y + r[i] * cos(t))
        }
        val fark = Math.IEEEremainder(aci - onceki, TAU)
        if (fark > 1.2 || fark < -1.2) {  // keskin dönüşün dışı yuvarlak kalsın
            koy(onceki + fark * 0.33)
            koy(onceki + fark * 0.66)
        }
        koy(aci)
        onceki = aci
    }
    if (sol.isEmpty()) return murekkep(listOf(L[0]), kalinlik)

    fun yay(m: N, bas: Double, yari: Double) = List(5) { N(m.x + yari * cos(bas + (it + 1) * PI / 6), m.y + yari * sin(bas + (it + 1) * PI / 6)) }
    val son = atan2(sol.last().y - P.last().y, sol.last().x - P.last().x)
    val ilk = atan2(sag[0].y - P[0].y, sag[0].x - P[0].x)
    val tum = sol + yay(P.last(), son, r.last()) + sag.asReversed() + yay(P[0], ilk, r[0])
    fun ort(a: N, b: N) = N((a.x + b.x) / 2, (a.y + b.y) / 2)
    val bas = ort(tum.last(), tum[0])
    val yol = Yol().git(bas.x, bas.y)
    kenarlar(tum) { k, s -> ort(k, s).let { yol.kivril(k.x, k.y, it.x, it.y) } }
    return yol
}

private fun cizgiYolu(r: Rastgele, o: Oge, g: Double): Yol {
    val L = o.noktalar
    if (o.dik && o.yuvarlak && L.size > 2) {
        val yol = Yol()
        var once = L[0]
        for (i in 1 until L.size) {
            val p = L[i]
            val q = L.getOrNull(i + 1)
            fun yakin(x: N): N {
                val t = min(14 / yada1(uzaklik(p, x)), 0.5)
                return N(p.x + (x.x - p.x) * t, p.y + (x.y - p.y) * t)
            }
            val giris = if (q != null) yakin(L[i - 1]) else p
            yol.kat(if (g != 0.0) elCizgisi(r, once, giris, g) else Yol().git(once.x, once.y).duz(giris), !yol.bos)
            if (q != null) {
                once = yakin(q)
                yol.kivril(p.x, p.y, once.x, once.y)
            }
        }
        return yol
    }
    if (o.yuvarlak && !o.dik && L.size > 2) {
        if (g == 0.0) return Yol.yumusak(L)
        val P = L.mapTo(ArrayList()) {
            val x = it.x + r.arasi(-g, g)
            N(x, it.y + r.arasi(-g, g))
        }
        if (o.kapali) P[P.size - 1] = P[0]
        return Yol.yumusak(P)
    }
    if (g != 0.0) return Yol().apply { for (i in 1 until L.size) kat(elCizgisi(r, L[i - 1], L[i], g)) }
    return Yol.cokgen(L)
}

/** Ok ucunun köşeleri. ok, ucgen: iki kanat ve uç; cubuk: iki uç; baklava: dört köşe; daire: çevresi. */
private fun uc(o: Oge, bas: Boolean, tur: String): List<N> {
    val L = ornekle(o).let { if (bas) it else it.asReversed() }
    val u = L[0]
    val boy = min(12 + o.kalinlik * 4, L.zipWithNext(::uzaklik).sum() * 0.5)
    val geri = if (o.dik) L[1] else L.firstOrNull { uzaklik(it, u) >= boy * 0.7 } ?: L.last()
    val aci = atan2(geri.y - u.y, geri.x - u.x)
    fun yer(ileri: Double, yan: Double) = N(u.x + ileri * cos(aci) - yan * sin(aci), u.y + ileri * sin(aci) + yan * cos(aci))
    return when (tur) {
        "cubuk" -> listOf(yer(0.0, -boy * 0.45), yer(0.0, boy * 0.45))
        "baklava" -> listOf(u, yer(boy * 0.5, -boy * 0.32), yer(boy, 0.0), yer(boy * 0.5, boy * 0.32))
        "daire" -> (boy * 0.32).let { r -> List(24) { yer(r - r * cos(it * TAU / 24), r * sin(it * TAU / 24)) } }
        else -> listOf(N(u.x + boy * cos(aci - 0.42), u.y + boy * sin(aci - 0.42)), N(u.x + boy * cos(aci + 0.42), u.y + boy * sin(aci + 0.42)), u)
    }
}

/** Öğenin çizilecek parçaları, kutusunun köşesine göre. Aynı öğe her seferinde aynı çizilir. */
fun cizim(o: Oge): List<Vurus> {
    val s = ArrayList<Vurus>()
    when {
        o.tur == "yazi" || o.tur == "resim" -> return s
        o.tur == "kalem" -> return listOf(Vurus(murekkep(o.noktalar, o.kalinlik), o.cizgi))
        o.tur == "cerceve" -> return listOf(Vurus(Yol.cokgen(listOf(N(0.0, 0.0), N(o.w, 0.0), N(o.w, o.h), N(0.0, o.h)), true), o.cizgi, o.kalinlik))
        o.kagit -> {
            val renk = o.dolgu.ifEmpty { DOLGULAR[1] }
            val k = min(24.0, 0.2 * min(o.w, o.h))
            val koyu = "#" + listOf(1, 3, 5).joinToString("") { "%02x".format((renk.substring(it, it + 2).toInt(16) * 0.84).toInt()) }
            val a = N(o.w, o.h - k)
            val b = N(o.w - k, o.h)
            return listOf(Vurus(Yol.cokgen(listOf(N(0.0, 0.0), N(o.w, 0.0), a, b, N(0.0, o.h)), true), renk), Vurus(Yol.cokgen(listOf(a, b, N(o.w - k, o.h - k)), true), koyu))
        }
    }
    val r = Rastgele(o.tohum)
    val g = o.puruz * 1.1
    val k = o.kalinlik
    val kesik = when (o.stil) { "kesik" -> doubleArrayOf(4.0, 3.5); "nokta" -> doubleArrayOf(0.1, 2.5); else -> null }
    val kat = if (g != 0.0 && kesik == null) 2 else 1
    val sekil = o.tur in SEKILLER
    if (o.dolgu.isNotEmpty() && (sekil || o.kapali)) {
        if (o.doku == "duz") s += Vurus(if (sekil) cevreYolu(r, o, 0.0) else Yol.cokgen(cevre(o)), o.dolgu)
        else {
            val L = cevre(o)
            for (derece in if (o.doku == "capraz") listOf(-41.0, 49.0) else listOf(-41.0)) s += Vurus(tara(r, L, derece, 5 + k * 2.2, g * 0.8), o.dolgu, max(1.2, k * 0.8))
        }
    }
    repeat(kat) { s += Vurus(if (sekil) cevreYolu(r, o, g) else cizgiYolu(r, o, g), o.cizgi, k, kesik) }
    if (!sekil) for ((bas, tur) in listOf(true to o.ucBas, false to o.ucSon)) {
        if (tur.isEmpty()) continue
        val P = uc(o, bas, tur)
        when (tur) {
            "ucgen", "baklava", "daire" -> Yol.cokgen(listOf(P.last()) + P).let {
                s += Vurus(it, o.cizgi)
                s += Vurus(it, o.cizgi, k)
            }
            "cubuk" -> repeat(kat) { s += Vurus(elCizgisi(r, P[0], P[1], g * 0.6), o.cizgi, k) }
            else -> repeat(kat) { s += Vurus(elCizgisi(r, P[0], P[2], g * 0.6).kat(elCizgisi(r, P[2], P[1], g * 0.6)), o.cizgi, k) }
        }
    }
    return s.filter { !it.yol.bos }
}
