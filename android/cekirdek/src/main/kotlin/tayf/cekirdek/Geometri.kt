// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin

/** 3x3 matris, satır satır. */
class Matris(val m: DoubleArray) {
    operator fun times(o: Matris) = Matris(DoubleArray(9) { i -> (0..2).sumOf { m[i / 3 * 3 + it] * o.m[it * 3 + i % 3] } })

    fun tersi(): Matris {
        val (a, b, c) = m
        val d = m[3]; val e = m[4]; val f = m[5]; val g = m[6]; val h = m[7]; val i = m[8]
        val det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
        return Matris(doubleArrayOf(e * i - f * h, c * h - b * i, b * f - c * e, f * g - d * i, a * i - c * g, c * d - a * f,
            d * h - e * g, b * g - a * h, a * e - b * d).also { s -> for (k in s.indices) s[k] /= det })
    }

    fun tasi(x: Double, y: Double): Pair<Double, Double> {
        val z = m[6] * x + m[7] * y + m[8]
        return (m[0] * x + m[1] * y + m[2]) / z to (m[3] * x + m[4] * y + m[5]) / z
    }

    companion object {
        fun of(vararg v: Double) = Matris(v)
        fun kaydir(x: Double, y: Double) = of(1.0, 0.0, x, 0.0, 1.0, y, 0.0, 0.0, 1.0)
    }
}

/** Kaynak piksel merkezi -> çıktı piksel merkezi matrisi ve çıktı boyutu (masaüstündeki donusum). */
class Donusum(val M: Matris, val en: Int, val boy: Int)

fun donusum(w: Int, h: Int, k: Kirp): Donusum {
    var a = Matris.kaydir(0.0, 0.0)
    var en = w.toDouble()
    var boy = h.toDouble()
    repeat(k.don) {
        a = Matris.of(0.0, -1.0, boy, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0) * a
        en = boy.also { boy = en }
    }
    if (k.yatay) a = Matris.of(-1.0, 0.0, en, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0) * a
    if (k.dikey) a = Matris.of(1.0, 0.0, 0.0, 0.0, -1.0, boy, 0.0, 0.0, 1.0) * a
    if (k.aci != 0.0) {
        val r = Math.toRadians(k.aci)
        val z = cos(r) + max(en / boy, boy / en) * abs(sin(r))  // köşelerde boşluk kalmayacak kadar büyüt
        val c = cos(r) * z
        val s = sin(r) * z
        val x = en / 2
        val y = boy / 2
        a = Matris.of(c, -s, x - c * x + s * y, s, c, y - s * x - c * y, 0.0, 0.0, 1.0) * a
    }
    if (k.dikeyP != 0.0 || k.yatayP != 0.0) {
        val p = 0.0035 * k.yatayP
        val q = 0.0035 * k.dikeyP
        val z = 1 + abs(p) + abs(q)  // en çok küçülen köşe tam yerinde kalır: kenarda boşluk olmaz
        val n = Matris.of(2 / en, 0.0, 0.0, 0.0, 2 / boy, 0.0, 0.0, 0.0, 1.0) * Matris.kaydir(-en / 2, -boy / 2)
        a = n.tersi() * Matris.of(z, 0.0, 0.0, 0.0, z, 0.0, p, q, 1.0) * n * a
    }
    val (x0, y0, x1, y1) = k.kutu
    a = Matris.kaydir(-Math.rint(x0 * en), -Math.rint(y0 * boy)) * a
    return Donusum(Matris.kaydir(-0.5, -0.5) * a * Matris.kaydir(0.5, 0.5),
        max(1, Math.rint((x1 - x0) * en).toInt()), max(1, Math.rint((y1 - y0) * boy).toInt()))
}
