// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.umay

import tayf.cekirdek.Duzlem
import tayf.cekirdek.buyut
import tayf.cekirdek.gauss
import tayf.cekirdek.kucult
import tayf.cekirdek.paralel
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

/** Umay'ın resim efektleri ve arka plan silme hesabı. Ölçüler resmin uzun kenarına göredir: önizleme ile dosya aynı görünür. */
object Efekt {
    const val BULANIK = "Bulanık"

    /** Adı ve kaydırıcının başlangıcı */
    val HEPSI = listOf(BULANIK to 40.0, "Hareket" to 40.0, "Mozaik" to 40.0, "Noktalı baskı" to 40.0, "Renk kayması" to 40.0, "Afiş" to 60.0, "Kara kalem" to 60.0, "Çizgi film" to 50.0,
        "Çift renk" to 100.0, "Neon kenar" to 70.0, "Eski ekran" to 50.0, "Ayna" to 50.0)

    /** c: ARGB, en x boy. guc 0..100 */
    fun uygula(ad: String, guc: Double, c: IntArray, en: Int, boy: Int): IntArray {
        val g = (guc / 100).coerceIn(0.0, 1.0)
        val uzun = max(en, boy).toDouble()
        if (g == 0.0) return c
        return when (ad) {
            BULANIK -> bulanik(c, en, boy, uzun * 0.03 * g + 0.5)
            "Hareket" -> hareket(c, en, boy, uzun * 0.08 * g)
            "Mozaik" -> mozaik(c, en, boy, max(2, (uzun * (0.005 + 0.045 * g)).roundToInt()))
            "Noktalı baskı" -> nokta(c, en, boy, uzun * (0.004 + 0.016 * g))
            "Renk kayması" -> kayma(c, en, boy, (uzun * 0.03 * g).roundToInt())
            "Afiş" -> noktaNokta(c) { v -> kademe(v, (10 - 7 * g).roundToInt()) }
            "Kara kalem" -> kalem(c, en, boy, uzun, g)
            "Çizgi film" -> cizgiFilm(c, en, boy, uzun, g)
            "Çift renk" -> karistir(c, ciftRenk(c), g)
            "Neon kenar" -> neon(c, en, boy, uzun, g)
            "Eski ekran" -> ekran(c, en, boy, uzun, g)
            "Ayna" -> ayna(c, en, boy, g)
            else -> c
        }
    }

    private fun r(p: Int) = p shr 16 and 255
    private fun g(p: Int) = p shr 8 and 255
    private fun b(p: Int) = p and 255
    private fun renk(r: Int, g: Int, b: Int) = 255 shl 24 or (r.coerceIn(0, 255) shl 16) or (g.coerceIn(0, 255) shl 8) or b.coerceIn(0, 255)
    private fun isik(p: Int) = (r(p) * 77 + g(p) * 150 + b(p) * 29) shr 8

    private fun satirlar(en: Int, boy: Int, f: (Int, Int) -> Int) = IntArray(en * boy).also { y ->
        paralel(boy) { a, s -> for (j in a until s) for (i in 0 until en) y[j * en + i] = f(i, j) }
    }

    private fun noktaNokta(c: IntArray, f: (Int) -> Int): IntArray {
        val t = IntArray(256, f)
        return IntArray(c.size) { renk(t[r(c[it])], t[g(c[it])], t[b(c[it])]) }
    }

    private fun kademe(v: Int, n: Int) = ((v / 255.0 * (n - 1)).roundToInt() * 255.0 / (n - 1)).roundToInt()

    private fun karistir(a: IntArray, b: IntArray, k: Double) = IntArray(a.size) { i ->
        fun o(x: Int, y: Int) = (x + (y - x) * k).roundToInt()
        renk(o(r(a[i]), r(b[i])), o(g(a[i]), g(b[i])), o(b(a[i]), b(b[i])))
    }

    private fun isikDuzlemi(c: IntArray, en: Int, boy: Int) = Duzlem(en, boy, FloatArray(c.size) { isik(c[it]) / 255f })

    /** Geniş bulanıklık küçük kopyada hesaplanır. */
    private fun yumusat(d: Duzlem, s: Double): Duzlem {
        val k = max(1, (s / 4).toInt())
        if (k == 1) return d.gauss(s)
        return d.kucult(max(1, d.en / k), max(1, d.boy / k)).gauss(s / k).buyut(d.en, d.boy)
    }

    private fun bulanik(c: IntArray, en: Int, boy: Int, s: Double): IntArray {
        val k = listOf(16, 8, 0).map { n -> yumusat(Duzlem(en, boy, FloatArray(c.size) { (c[it] shr n and 255).toFloat() }), s).v }
        return IntArray(c.size) { renk(k[0][it].roundToInt(), k[1][it].roundToInt(), k[2][it].roundToInt()) }
    }

    /** Yana doğru iz. */
    private fun hareket(c: IntArray, en: Int, boy: Int, uzunluk: Double): IntArray {
        val n = uzunluk.roundToInt().coerceAtLeast(1)
        val y = IntArray(c.size)
        paralel(boy) { a, s ->
            val t = IntArray((en + 1) * 3)
            for (j in a until s) {
                for (i in 0 until en) for (k in 0..2) t[(i + 1) * 3 + k] = t[i * 3 + k] + (c[j * en + i] shr (16 - 8 * k) and 255)
                for (i in 0 until en) {
                    val u = max(0, i - n)
                    val v = min(en, i + n + 1)
                    y[j * en + i] = renk((t[v * 3] - t[u * 3]) / (v - u), (t[v * 3 + 1] - t[u * 3 + 1]) / (v - u), (t[v * 3 + 2] - t[u * 3 + 2]) / (v - u))
                }
            }
        }
        return y
    }

    private fun mozaik(c: IntArray, en: Int, boy: Int, n: Int): IntArray {
        val kw = (en + n - 1) / n
        val kh = (boy + n - 1) / n
        val orta = satirlar(kw, kh) { i, j ->
            var (x, y, z) = intArrayOf(0, 0, 0)
            val sag = min(en, (i + 1) * n)
            val alt = min(boy, (j + 1) * n)
            for (q in j * n until alt) for (p in i * n until sag) {
                x += r(c[q * en + p])
                y += g(c[q * en + p])
                z += b(c[q * en + p])
            }
            val s = (sag - i * n) * (alt - j * n)
            renk(x / s, y / s, z / s)
        }
        return satirlar(en, boy) { i, j -> orta[j / n * kw + i / n] }
    }

    /** Gazete baskısı gibi: her karede rengi o yerin rengi, boyu koyuluğu kadar bir nokta, kâğıt beyaz. */
    private fun nokta(c: IntArray, en: Int, boy: Int, n: Double): IntArray {
        val kare = max(3.0, n)
        val d = (1 / sqrt(2.0))
        return satirlar(en, boy) { i, j ->
            val u = (i + j) * d / kare  // 45 derece dönmüş ızgara
            val v = (j - i) * d / kare
            val ou = Math.floor(u) + 0.5
            val ov = Math.floor(v) + 0.5
            val x = ((ou - ov) * d * kare).roundToInt().coerceIn(0, en - 1)
            val y = ((ou + ov) * d * kare).roundToInt().coerceIn(0, boy - 1)
            val p = c[y * en + x]
            val yari = sqrt(1 - isik(p) / 255.0) * 0.72
            val a = ((yari - hypot(u - ou, v - ov)) * kare + 0.5).coerceIn(0.0, 1.0)
            val k = 0.75  // nokta kâğıttan belirgin olsun
            fun o(r: Int) = (255 + (r * k - 255) * a).roundToInt()
            renk(o(r(p)), o(g(p)), o(b(p)))
        }
    }

    private fun kayma(c: IntArray, en: Int, boy: Int, n: Int) = satirlar(en, boy) { i, j ->
        renk(r(c[j * en + max(0, i - n)]), g(c[j * en + i]), b(c[j * en + min(en - 1, i + n)]))
    }

    private fun kalem(c: IntArray, en: Int, boy: Int, uzun: Double, g: Double): IntArray {
        val y = isikDuzlemi(c, en, boy)
        val s = yumusat(y, uzun * (0.002 + 0.006 * g))
        return IntArray(c.size) { i ->  // ışık, çevresine bölünür: düz yer beyaz, kenar koyu kalır
            val v = (y.v[i] / max(s.v[i], 0.02f)).coerceAtMost(1f)
            val k = (v * v * (0.82f + 0.18f * y.v[i]) * 255).roundToInt()
            renk(k, k, k)
        }
    }

    /** Aydınlıktaki sert geçişler: 0 düz, 1 kenar. */
    private fun kenar(y: Duzlem) = Duzlem(y.en, y.boy).also { s ->
        paralel(y.boy) { a, b ->
            for (j in a until b) for (i in 0 until y.en) {
                fun v(x: Int, z: Int) = y.v[z.coerceIn(0, y.boy - 1) * y.en + x.coerceIn(0, y.en - 1)]
                val gx = v(i + 1, j - 1) + 2 * v(i + 1, j) + v(i + 1, j + 1) - v(i - 1, j - 1) - 2 * v(i - 1, j) - v(i - 1, j + 1)
                val gy = v(i - 1, j + 1) + 2 * v(i, j + 1) + v(i + 1, j + 1) - v(i - 1, j - 1) - 2 * v(i, j - 1) - v(i + 1, j - 1)
                s.v[j * y.en + i] = hypot(gx, gy)
            }
        }
    }

    private fun cizgiFilm(c: IntArray, en: Int, boy: Int, uzun: Double, g: Double): IntArray {
        val s = uzun * 0.0022 + 0.3
        val d = bulanik(c, en, boy, s)
        val k = kenar(isikDuzlemi(d, en, boy))
        val n = (9 - 5 * g).roundToInt()
        val esik = 0.16f * (s / 1.5).toFloat().coerceAtLeast(0.4f).let { 1 / it } + 0.06f
        return IntArray(c.size) { i ->
            val p = d[i]
            val y = max(1, isik(p))
            val o = kademe(y, n).coerceAtLeast(18).toDouble() / y * (1 - ((k.v[i] - esik) / 0.12f).coerceIn(0f, 1f) * 0.9)
            val canli = 1.25
            fun u(v: Int) = ((y + (v - y) * canli) * o).roundToInt()
            renk(u(r(p)), u(g(p)), u(b(p)))
        }
    }

    private fun ciftRenk(c: IntArray): IntArray {
        val koyu = intArrayOf(43, 15, 94)
        val acik = intArrayOf(255, 196, 120)
        val t = IntArray(256) { v -> renk(koyu[0] + (acik[0] - koyu[0]) * v / 255, koyu[1] + (acik[1] - koyu[1]) * v / 255, koyu[2] + (acik[2] - koyu[2]) * v / 255) }
        return IntArray(c.size) { t[isik(c[it])] }
    }

    private fun neon(c: IntArray, en: Int, boy: Int, uzun: Double, g: Double): IntArray {
        val d = bulanik(c, en, boy, uzun * 0.0015 + 0.3)
        val k = kenar(isikDuzlemi(d, en, boy))
        val hale = yumusat(k, uzun * 0.006)
        return IntArray(c.size) { i ->
            val p = d[i]
            val m = max(40, max(r(p), max(g(p), b(p))))
            val o = (k.v[i] * 2.2 + hale.v[i] * 2.0).coerceAtMost(1.6) * 255 / m
            fun u(v: Int) = (v * o * g + v * (1 - g) + v * 0.12 * g).roundToInt()
            renk(u(r(p)), u(g(p)), u(b(p)))
        }
    }

    private fun ekran(c: IntArray, en: Int, boy: Int, uzun: Double, g: Double): IntArray {
        val k = kayma(c, en, boy, max(1, (uzun * 0.004 * g).roundToInt()))
        val cizgi = max(2.0, uzun / 220)
        return satirlar(en, boy) { i, j ->
            val p = k[j * en + i]
            val u = 2.0 * i / en - 1
            val v = 2.0 * j / boy - 1
            val o = (1 - g * 0.45 * (0.5 + 0.5 * cos(2 * PI * j / cizgi))) * (1 - g * 0.5 * (u * u * v * v + (u * u + v * v) * 0.25)) * (1 + g * 0.25)
            renk((r(p) * o).roundToInt(), (g(p) * o * 1.02).roundToInt(), (b(p) * o * 1.08).roundToInt())
        }
    }

    /** Sol yanı sağa yansıtır; güç yansımanın nereden başladığıdır. */
    private fun ayna(c: IntArray, en: Int, boy: Int, g: Double): IntArray {
        val orta = (en * g).roundToInt().coerceIn(1, en)
        return satirlar(en, boy) { i, j -> c[j * en + (if (i < orta) i else 2 * orta - 1 - i).let { if (it < 0) min(-it, en - 1) else it }] }
    }

    // ---------- arka plan ----------

    private fun uzaklik(a: Int, b: Int): Double {
        val x = r(a) - r(b)
        val y = g(a) - g(b)
        val z = b(a) - b(b)
        return sqrt((2 * x * x + 4 * y * y + 3 * z * z) / 9.0)
    }

    /**
     * Tohumlardan, rengi aranana benzeyen komşulara yayılır. 1 silinecek yer.
     * tolerans 0..100; rengi yavaş değişen zeminde (gölge, ışık) komşusuna çok benzeyen de sayılır.
     */
    private fun yay(c: IntArray, en: Int, boy: Int, tohumlar: IntArray, renk: Int, tolerans: Double): Duzlem {
        val esik = 6 + tolerans * 1.1
        val s = Duzlem(en, boy)
        val sira = IntArray(en * boy)
        var n = 0
        fun uyar(i: Int, komsu: Int) = uzaklik(c[i], renk).let { it < esik || it < esik * 1.8 && uzaklik(c[i], c[komsu]) < 2.5 }
        for (i in tohumlar) if (s.v[i] == 0f && uyar(i, i).let { it && uzaklik(c[i], renk) < esik }) {
            s.v[i] = 1f
            sira[n++] = i
        }
        var b = 0
        while (b < n) {
            val i = sira[b++]
            val x = i % en
            fun bak(k: Int) {
                if (s.v[k] == 0f && uyar(k, i)) {
                    s.v[k] = 1f
                    sira[n++] = k
                }
            }
            if (x > 0) bak(i - 1)
            if (x < en - 1) bak(i + 1)
            if (i >= en) bak(i - en)
            if (i < en * (boy - 1)) bak(i + en)
        }
        return s
    }

    /** Silinen yerin tersi, kenarı yumuşak maske: 1 kalan yer. */
    private fun kalan(silinen: Duzlem): Duzlem {
        val y = silinen.gauss(1.0)
        return Duzlem(y.en, y.boy, FloatArray(y.v.size) { ((1 - y.v[it] - 0.45f) / 0.5f).coerceIn(0f, 1f) })  // sınır yarım piksel içeri: kenarda zemin rengi kalmasın
    }

    /** Kenardan başlayan düz zemini siler; düz bir zemin yoksa null. */
    fun duzZemin(c: IntArray, en: Int, boy: Int, tolerans: Double): Duzlem? {
        val kenar = ((0 until en).flatMap { listOf(it, (boy - 1) * en + it) } + (0 until boy).flatMap { listOf(it * en, it * en + en - 1) }).toIntArray()
        fun ortanca(f: (Int) -> Int) = kenar.map { f(c[it]) }.sorted()[kenar.size / 2]
        val renk = renk(ortanca(::r), ortanca(::g), ortanca(::b))
        if (kenar.count { uzaklik(c[it], renk) < 6 + tolerans * 1.1 } < kenar.size * 0.35) return null
        val s = yay(c, en, boy, kenar, renk, tolerans)
        val n = s.v.count { it > 0f }
        return if (n < s.v.size * 0.03 || n > s.v.size * 0.995) null else kalan(s)
    }

    /** Dokunulan yerin rengindeki bitişik alan silinmiş maske; eski: şimdiki maske. */
    fun dokunSil(c: IntArray, en: Int, boy: Int, x: Int, y: Int, tolerans: Double, eski: Duzlem?): Duzlem {
        val i = y.coerceIn(0, boy - 1) * en + x.coerceIn(0, en - 1)
        val k = kalan(yay(c, en, boy, intArrayOf(i), c[i], tolerans))
        return if (eski == null) k else Duzlem(en, boy, FloatArray(k.v.size) { min(k.v[it], eski.v[it]) })
    }

    fun boyla(d: Duzlem, en: Int, boy: Int) = if (d.en == en && d.boy == boy) d else if (en < d.en) d.kucult(en, boy) else d.buyut(en, boy)

    // ---------- siluet ----------

    /** Maskenin r piksel şişmiş ve s kadar bulanık hâli; dört yanında pay piksel boşluk vardır. */
    fun siluet(m: Duzlem, r: Double, s: Double): Pair<Duzlem, Int> {
        val pay = Math.ceil(r + 3 * s).toInt() + 1
        val w = m.en + 2 * pay
        val h = m.boy + 2 * pay
        val g = Duzlem(w, h)
        for (y in 0 until m.boy) m.v.copyInto(g.v, (y + pay) * w + pay, y * m.en, (y + 1) * m.en)
        val u = if (r > 0) uzaklikDonusumu(g).let { d -> Duzlem(w, h, FloatArray(d.size) { (r + 0.5 - sqrt(d[it])).coerceIn(0.0, 1.0).toFloat() }) } else g
        return (if (s > 0) yumusat(u, s) else u) to pay
    }

    /** Her noktanın, dolu (0.5 üstü) en yakın noktaya uzaklığının karesi (Felzenszwalb ve Huttenlocher). */
    private fun uzaklikDonusumu(m: Duzlem): DoubleArray {
        val sonsuz = 1e12
        val d = DoubleArray(m.v.size) { if (m.v[it] > 0.5f) 0.0 else sonsuz }
        fun tek(n: Int, al: (Int) -> Double, yaz: (Int, Double) -> Unit) {
            val f = DoubleArray(n, al)
            val v = IntArray(n)
            val z = DoubleArray(n + 1)
            var k = 0
            z[0] = -sonsuz
            z[1] = sonsuz
            for (q in 1 until n) {
                var s: Double
                while (true) {
                    val p = v[k]
                    s = ((f[q] + q.toDouble() * q) - (f[p] + p.toDouble() * p)) / (2.0 * q - 2 * p)
                    if (s > z[k] || k == 0) break
                    k--
                }
                if (s <= z[k]) s = z[k] + 1e-9
                k++
                v[k] = q
                z[k] = s
                z[k + 1] = sonsuz
            }
            k = 0
            for (q in 0 until n) {
                while (z[k + 1] < q) k++
                yaz(q, (q - v[k]).toDouble().let { it * it } + f[v[k]])
            }
        }
        paralel(m.en) { a, b -> for (x in a until b) tek(m.boy, { d[it * m.en + x] }) { y, t -> d[y * m.en + x] = t } }
        paralel(m.boy) { a, b -> for (y in a until b) tek(m.en, { d[y * m.en + it] }) { x, t -> d[y * m.en + x] = t } }
        return d
    }
}
