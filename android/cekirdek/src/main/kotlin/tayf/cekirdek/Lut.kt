// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.floor
import kotlin.math.min

/** Üç boyutlu renk tablosu (.cube); masaüstündeki lut_oku ve lut_uygula. Kırmızı en hızlı değişir. */
class Lut private constructor(private val n: Int, private val t: FloatArray) {
    /** c: kırmızı, yeşil, mavi; 0..1. Yerine tablodaki karşılığı, guc oranında yazılır. */
    fun uygula(c: FloatArray, guc: Float) {
        val r = c[0] * (n - 1)
        val g = c[1] * (n - 1)
        val b = c[2] * (n - 1)
        val r0 = min(floor(r).toInt(), n - 2)
        val g0 = min(floor(g).toInt(), n - 2)
        val b0 = min(floor(b).toInt(), n - 2)
        val fr = r - r0
        val fg = g - g0
        val fb = b - b0
        val o = ((b0 * n + g0) * n + r0) * 3
        val dy = n * 3
        val dz = n * n * 3
        for (k in 0..2) {
            fun iki(i: Int) = t[i + k] + (t[i + 3 + k] - t[i + k]) * fr
            fun dort(i: Int) = iki(i).let { it + (iki(i + dy) - it) * fg }
            val a = dort(o)
            val y = a + (dort(o + dz) - a) * fb
            c[k] += (y - c[k]) * guc
        }
    }

    companion object {
        /** Ayarda saklanan dosya adından tablo; dosya yoksa null (fotoğraf LUT'suz görünür). Uygulama verir. */
        @Volatile var bul: (String) -> Lut? = { null }

        /** Dosya .cube değilse ya da desteklenmiyorsa null. */
        fun oku(metin: String): Lut? {
            return try {
                coz(metin)
            } catch (e: NumberFormatException) {
                null
            } catch (e: IndexOutOfBoundsException) {
                null
            }
        }

        private fun coz(metin: String): Lut? {
            var n = 0
            var uygun = true
            var v = FloatArray(0)
            var i = 0
            for (ham in metin.lineSequence()) {
                val s = ham.substringBefore('#').trim()
                if (s.isEmpty()) continue
                val p = s.split(BOSLUK)
                when {
                    p[0] == "LUT_3D_SIZE" -> {
                        n = p[1].toInt()
                        if (n !in 2..128) return null
                        v = FloatArray(n * n * n * 3)
                    }
                    p[0] == "DOMAIN_MIN" -> uygun = uygun && p.subList(1, 4).all { it.toFloat() == 0f }
                    p[0] == "DOMAIN_MAX" -> uygun = uygun && p.subList(1, 4).all { it.toFloat() == 1f }
                    p[0][0] in "+-.0123456789" -> {
                        if (p.size != 3 || i + 3 > v.size) return null
                        for (x in p) v[i++] = x.toFloat()
                    }
                }
            }
            return if (!uygun || n == 0 || i != v.size || v.any { !it.isFinite() }) null else Lut(n, v)
        }

        private val BOSLUK = Regex("\\s+")
    }
}
