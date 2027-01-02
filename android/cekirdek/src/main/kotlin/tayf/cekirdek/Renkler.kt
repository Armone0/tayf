// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.abs
import kotlin.math.cbrt
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sqrt

internal fun parlaklik(r: Float, g: Float, b: Float) = r * 0.299f + g * 0.587f + b * 0.114f

internal fun parlaklikDuzlemi(c: Renk, en: Int, boy: Int) = Duzlem(en, boy).also { y ->
    paralel(boy) { a, b -> for (i in a * en until b * en) y.v[i] = parlaklik(c.r[i], c.g[i], c.b[i]) }
}

internal fun kubik(x: Float, c: FloatArray) {
    val a = -0.75f
    c[0] = ((a * (x + 1) - 5 * a) * (x + 1) + 8 * a) * (x + 1) - 4 * a
    c[1] = ((a + 2) * x - (a + 3)) * x * x + 1
    c[2] = ((a + 2) * (1 - x) - (a + 3)) * (1 - x) * (1 - x) + 1
    c[3] = 1 - c[0] - c[1] - c[2]
}

internal fun hsvYap(r: Float, g: Float, b: Float, c: FloatArray) {
    val v = max(r, max(g, b))
    val fark = v - min(r, min(g, b))
    c[2] = v
    c[1] = if (v > 0) fark / v else 0f
    c[0] = when {
        fark <= 0f -> 0f
        v == r -> 60 * (g - b) / fark
        v == g -> 120 + 60 * (b - r) / fark
        else -> 240 + 60 * (r - g) / fark
    }.let { if (it < 0) it + 360 else it }
}

/** HSV dizisini yerinde RGB'ye çevirir. */
internal fun rgbYap(c: FloatArray) {
    val (h, s, v) = c
    val k = h / 60
    val i = floor(k).toInt()
    val f = k - i
    val p = v * (1 - s)
    val q = v * (1 - s * f)
    val t = v * (1 - s * (1 - f))
    when (i % 6) {
        0 -> { c[0] = v; c[1] = t; c[2] = p }
        1 -> { c[0] = q; c[1] = v; c[2] = p }
        2 -> { c[0] = p; c[1] = v; c[2] = t }
        3 -> { c[0] = p; c[1] = q; c[2] = v }
        4 -> { c[0] = t; c[1] = p; c[2] = v }
        else -> { c[0] = v; c[1] = p; c[2] = q }
    }
}

private val DOGRUSAL = FloatArray(4097) { val x = it / 4096.0; (if (x <= 0.04045) x / 12.92 else ((x + 0.055) / 1.055).pow(2.4)).toFloat() }
private val KOK = FloatArray(4098) { val x = it / 4096.0; (if (x > 0.008856) cbrt(x) else 7.787 * x + 16 / 116.0).toFloat() }

/** sRGB (0..1) -> Lab, OpenCV'deki gibi. */
internal fun lab(r: Float, g: Float, b: Float, c: FloatArray) {
    fun ac(v: Float): Float {
        val k = v.coerceIn(0f, 1f) * 4096
        val i = min(k.toInt(), 4095)
        return DOGRUSAL[i] + (DOGRUSAL[i + 1] - DOGRUSAL[i]) * (k - i)
    }
    fun kok(v: Float): Float {
        if (v < 0.02f) return if (v > 0.008856f) cbrt(v) else 7.787f * v + 16 / 116f
        val k = v.coerceIn(0f, 1f) * 4096
        val i = k.toInt()
        return KOK[i] + (KOK[i + 1] - KOK[i]) * (k - i)
    }
    val x = ac(r)
    val y = ac(g)
    val z = ac(b)
    val fx = kok((0.412453f * x + 0.357580f * y + 0.180423f * z) / 0.950456f)
    val Y = 0.212671f * x + 0.715160f * y + 0.072169f * z
    val fy = kok(Y)
    val fz = kok((0.019334f * x + 0.119193f * y + 0.950227f * z) / 1.088754f)
    c[0] = if (Y > 0.008856f) 116 * fy - 16 else 903.3f * Y
    c[1] = 500 * (fx - fy)
    c[2] = 200 * (fy - fz)
}

/** Seçilen renge benzerlik, 0..1. Açık/koyu farkı renk farkından az sayılır: gökyüzünün tonları birlikte seçilsin. */
internal fun renkMaskesi(c: Renk, en: Int, boy: Int, renk: List<Double>, tolerans: Double, olcek: Double): FloatArray {
    val s = max(0.4, olcek)
    val (r, g, b) = listOf(c.r, c.g, c.b).map { k -> Duzlem(en, boy, FloatArray(en * boy) { k[it].coerceIn(0f, 1f) }).gauss(s).v }
    val hedef = FloatArray(3).also { lab(renk[0].toFloat(), renk[1].toFloat(), renk[2].toFloat(), it) }
    val yari = (4 + 60 * tolerans).toFloat()
    val y = FloatArray(en * boy)
    paralel(boy) { bas, son ->
        val l = FloatArray(3)
        for (i in bas * en until son * en) {
            lab(r[i], g[i], b[i], l)
            val d0 = (l[0] - hedef[0]) * 0.35f
            val d1 = l[1] - hedef[1]
            val d2 = l[2] - hedef[2]
            val t = ((yari * 1.3f - sqrt(d0 * d0 + d1 * d1 + d2 * d2)) / (yari * 0.6f)).coerceIn(0f, 1f)
            y[i] = t * t * (3 - 2 * t)
        }
    }
    return y
}
