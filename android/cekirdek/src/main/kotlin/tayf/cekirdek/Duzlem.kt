// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import java.util.concurrent.Callable
import java.util.concurrent.Executors
import kotlin.math.ceil
import kotlin.math.exp
import kotlin.math.floor
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min

/** Tek kanallı görüntü. Aşağıdaki işlemler masaüstündeki OpenCV karşılıklarıyla aynı sonucu verir. */
class Duzlem(val en: Int, val boy: Int, val v: FloatArray = FloatArray(en * boy))

private val CEKIRDEK = Runtime.getRuntime().availableProcessors().coerceIn(1, 8)
private val havuz = Executors.newFixedThreadPool(CEKIRDEK) { Thread(it, "tayf-hesap").apply { isDaemon = true } }

/** 0..n'yi şeritlere bölüp yan yana yürütür. İç içe çağrılmaz. */
internal fun paralel(n: Int, is_: (Int, Int) -> Unit) {
    val parca = min(n, CEKIRDEK * 3)
    if (parca <= 1) return is_(0, n)
    val isler = (0 until parca).map { i -> Callable { is_((n.toLong() * i / parca).toInt(), (n.toLong() * (i + 1) / parca).toInt()) } }
    try {
        havuz.invokeAll(isler).forEach { it.get() }
    } catch (e: java.util.concurrent.ExecutionException) {
        throw e.cause ?: e  // bellek yetmezse çağıran bunu bellek hatası olarak görsün
    }
}

/** Kenarın ötesi: BORDER_REFLECT_101 (kenar pikseli tekrarlanmaz). */
private fun yansit(i: Int, n: Int): Int {
    if (n == 1) return 0
    var x = i
    while (x < 0 || x >= n) x = if (x < 0) -x else 2 * (n - 1) - x
    return x
}

/** (2r+1) kenarlı kutuda ortalama. */
internal fun Duzlem.kutu(r: Int): Duzlem {
    val ara = FloatArray(en * boy)
    val y = Duzlem(en, boy)
    val pay = 1.0 / (2 * r + 1)
    paralel(boy) { a, b ->
        for (s in a until b) {
            val o = s * en
            var t = 0.0
            for (i in -r..r) t += v[o + yansit(i, en)]
            for (x in 0 until en) {
                ara[o + x] = (t * pay).toFloat()
                t += v[o + yansit(x + r + 1, en)] - v[o + yansit(x - r, en)].toDouble()
            }
        }
    }
    paralel(en) { a, b ->
        val t = DoubleArray(b - a)
        for (i in -r..r) {
            val o = yansit(i, boy) * en
            for (x in a until b) t[x - a] += ara[o + x].toDouble()
        }
        for (s in 0 until boy) {
            val gir = yansit(s + r + 1, boy) * en
            val cik = yansit(s - r, boy) * en
            val o = s * en
            for (x in a until b) {
                y.v[o + x] = (t[x - a] * pay).toFloat()
                t[x - a] += ara[gir + x] - ara[cik + x].toDouble()
            }
        }
    }
    return y
}

/** Çekirdeği iki yönde sırayla uygular; ikisi de tek uzunlukta. */
private fun Duzlem.ayrik(kx: FloatArray, ky: FloatArray): Duzlem {
    val ara = FloatArray(en * boy)
    val y = Duzlem(en, boy)
    val rx = kx.size / 2
    val ry = ky.size / 2
    paralel(boy) { a, b ->
        for (s in a until b) for (x in 0 until en) {
            val o = s * en
            var t = 0f
            if (x >= rx && x < en - rx) for (i in kx.indices) t += kx[i] * v[o + x + i - rx]
            else for (i in kx.indices) t += kx[i] * v[o + yansit(x + i - rx, en)]
            ara[o + x] = t
        }
    }
    paralel(boy) { a, b ->
        for (s in a until b) for (i in ky.indices) {
            val o = s * en
            val g = yansit(s + i - ry, boy) * en
            val k = ky[i]
            for (x in 0 until en) y.v[o + x] += k * ara[g + x]
        }
    }
    return y
}

internal fun Duzlem.gauss(sigma: Double): Duzlem {
    val n = Math.rint(sigma * 8 + 1).toInt() or 1
    val k = DoubleArray(n) { val d = it - n / 2; exp(-d * d / (2 * sigma * sigma)) }
    val t = k.sum()
    val f = FloatArray(n) { (k[it] / t).toFloat() }
    return ayrik(f, f)
}

/** k yarıçaplı, kenarı yumuşak dairede ortalama. Satırların içi toplam dizisinden okunur: daire büyüse de yavaşlamaz. */
internal fun Duzlem.daire(k: Double): Duzlem {
    val r = ceil(k).toInt()
    val agir = Array(2 * r + 1) { j -> FloatArray(2 * r + 1) { i -> (k + 0.5 - kotlin.math.hypot((i - r).toDouble(), (j - r).toDouble())).coerceIn(0.0, 1.0).toFloat() } }
    val bol = 1 / agir.sumOf { it.sum().toDouble() }.toFloat()
    val y = Duzlem(en, boy)
    val toplam = DoubleArray((en + 2 * r + 1) * boy)
    val gen = en + 2 * r + 1
    paralel(boy) { a, b -> for (s in a until b) for (x in 0 until en + 2 * r) toplam[s * gen + x + 1] = toplam[s * gen + x] + v[s * en + (x - r).coerceIn(0, en - 1)] }
    paralel(boy) { a, b ->
        for (s in a until b) for (j in agir.indices) {
            val w = agir[j]
            val g = (s + j - r).coerceIn(0, boy - 1)
            val ilk = w.indexOfFirst { it == 1f }
            val son = w.indexOfLast { it == 1f } + 1
            for (x in 0 until en) {
                var t = if (ilk < 0) 0.0 else toplam[g * gen + x + son] - toplam[g * gen + x + ilk]
                for (i in w.indices) if (w[i] > 0 && w[i] < 1) t += w[i] * v[g * en + (x + i - r).coerceIn(0, en - 1)]
                y.v[s * en + x] += (t * bol).toFloat()
            }
        }
    }
    return y
}

/** Kenar gücü (Sobel, 3x3). */
internal fun Duzlem.kenar(): Duzlem {
    val fark = floatArrayOf(-1f, 0f, 1f)
    val yumusak = floatArrayOf(1f, 2f, 1f)
    val dx = ayrik(fark, yumusak)
    val dy = ayrik(yumusak, fark)
    for (i in dx.v.indices) dx.v[i] = kotlin.math.sqrt(dx.v[i] * dx.v[i] + dy.v[i] * dy.v[i])
    return dx
}

/** (2r+1) kenarlı karedeki en büyük ya da en küçük değer; kenarın ötesi sayılmaz. */
internal fun Duzlem.uc(r: Int, cok: Boolean): Duzlem {
    val ara = FloatArray(en * boy)
    val y = Duzlem(en, boy)
    paralel(boy) { a, b ->
        for (s in a until b) for (x in 0 until en) {
            var t = v[s * en + x]
            for (i in max(0, x - r)..min(en - 1, x + r)) v[s * en + i].let { if ((it > t) == cok) t = it }
            ara[s * en + x] = t
        }
    }
    paralel(boy) { a, b ->
        for (s in a until b) {
            System.arraycopy(ara, s * en, y.v, s * en, en)
            for (j in max(0, s - r)..min(boy - 1, s + r)) for (x in 0 until en) ara[j * en + x].let { if ((it > y.v[s * en + x]) == cok) y.v[s * en + x] = it }
        }
    }
    return y
}

/** Alan ortalamasıyla küçültme (INTER_AREA). */
internal fun Duzlem.kucult(yen: Int, yboy: Int): Duzlem {
    class Pay(val ilk: IntArray, val agir: Array<FloatArray>)

    fun paylar(eski: Int, yeni: Int): Pay {
        val k = eski.toDouble() / yeni
        val ilk = IntArray(yeni)
        val agir = Array(yeni) { i ->
            val a = i * k
            val b = min(a + k, eski.toDouble())
            ilk[i] = floor(a + 1e-9).toInt()
            val son = min(ceil(b - 1e-9).toInt(), eski)
            FloatArray(son - ilk[i]) { j -> ((min(b, ilk[i] + j + 1.0) - max(a, (ilk[i] + j).toDouble())) / (b - a)).toFloat() }
        }
        return Pay(ilk, agir)
    }
    val px = paylar(en, yen)
    val py = paylar(boy, yboy)
    val y = Duzlem(yen, yboy)
    paralel(yboy) { a, b ->
        for (s in a until b) {
            val o = s * yen
            val ay = py.agir[s]
            for (j in ay.indices) {
                val g = (py.ilk[s] + j) * en
                for (x in 0 until yen) {
                    val ax = px.agir[x]
                    val g0 = g + px.ilk[x]
                    var t = 0f
                    for (i in ax.indices) t += ax[i] * v[g0 + i]
                    y.v[o + x] += ay[j] * t
                }
            }
        }
    }
    return y
}

/** Doğrusal büyütme (INTER_LINEAR). */
internal fun Duzlem.buyut(yen: Int, yboy: Int): Duzlem {
    if (yen == en && yboy == boy) return this
    val y = Duzlem(yen, yboy)
    val x0 = IntArray(yen)
    val x1 = IntArray(yen)
    val fx = FloatArray(yen)
    for (x in 0 until yen) {
        val g = ((x + 0.5) * en / yen - 0.5).coerceIn(0.0, en - 1.0)
        x0[x] = g.toInt()
        x1[x] = min(x0[x] + 1, en - 1)
        fx[x] = (g - x0[x]).toFloat()
    }
    paralel(yboy) { a, b ->
        for (s in a until b) {
            val g = ((s + 0.5) * boy / yboy - 0.5).coerceIn(0.0, boy - 1.0)
            val u = g.toInt()
            val o0 = u * en
            val o1 = min(u + 1, boy - 1) * en
            val fy = (g - u).toFloat()
            for (x in 0 until yen) {
                val ust = v[o0 + x0[x]] + (v[o0 + x1[x]] - v[o0 + x0[x]]) * fx[x]
                val alt = v[o1 + x0[x]] + (v[o1 + x1[x]] - v[o1 + x0[x]]) * fx[x]
                y.v[s * yen + x] = ust + (alt - ust) * fy
            }
        }
    }
    return y
}

/** 2'nin r/bol'e sığan en büyük kuvveti, 1..16: geniş yumuşatmalar küçük kopyada hesaplanır. */
internal fun kucukKat(r: Double) = min(16, 1 shl (ln(max(1.0, r)) / ln(2.0)).toInt())

/** Kenarları koruyan yumuşatma (guided filter). */
internal fun Duzlem.duzle(r: Double, eps: Double): Duzlem {
    val s = kucukKat(r / 6)
    val q = if (s == 1) this else kucult((en + s - 1) / s, (boy + s - 1) / s)
    val k = max(1, Math.rint(r / s).toInt())
    val e = eps.toFloat()
    val ort = q.kutu(k)
    val a = Duzlem(q.en, q.boy, FloatArray(q.v.size) { q.v[it] * q.v[it] }).kutu(k)
    val b = Duzlem(q.en, q.boy)
    for (i in a.v.indices) {
        val varyans = max(a.v[i] - ort.v[i] * ort.v[i], 0f)
        a.v[i] = varyans / (varyans + e)
        b.v[i] = ort.v[i] - a.v[i] * ort.v[i]
    }
    val ay = a.kutu(k).buyut(en, boy)
    val by = b.kutu(k).buyut(en, boy)
    val y = Duzlem(en, boy)
    paralel(boy) { u, w -> for (i in u * en until w * en) y.v[i] = ay.v[i] * v[i] + by.v[i] }
    return y
}

