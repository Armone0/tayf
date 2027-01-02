// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import org.json.JSONArray
import org.json.JSONObject
import java.util.Base64
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

typealias Nokta = Pair<Double, Double>

/** Fırçanın tek vuruşu. Konumlar ve r, fotoğrafın uzun kenarına bölünmüştür. */
data class Vurus(val n: List<Nokta>, val r: Double, val yumusak: Double, val sil: Boolean)

/**
 * Masaüstündeki maskeyle aynı alanlar (islem.yeni_maske); değişmez. Konumlar kaynak fotoğrafın uzun kenarına bölünmüştür.
 * birles doluysa kendinden önceki asıl maskenin parçasıdır: ekle, cikar, kesis.
 */
data class Maske(
    val tur: String, val ad: String? = null, val ters: Boolean = false, val birles: String = "", val gizli: Boolean = false, val guc: Double = 1.0,
    val ayar: Map<String, Double> = emptyMap(), val egri: Map<String, List<Nokta>>? = null,
    val vuruslar: List<Vurus> = emptyList(), val renk: List<Double>? = null, val tolerans: Double = 0.3,
    val alt: Double? = null, val ust: Double = 1.0, val yumusak: Double = 0.6,
    val a: Nokta = 0.5 to 0.23, val b: Nokta = 0.5 to 0.47, val m: Nokta = 0.5 to 0.35, val rx: Double = 0.18, val ry: Double = 0.18,
    val png: String? = null, val noktalar: String? = null,  // tıklanan nesnenin noktaları, olduğu gibi taşınır
) {
    /** Daha çizilmemiş parça maskeyi silmesin. */
    val bos get() = tur == "firca" && vuruslar.isEmpty() || tur == "renk" && renk == null

    fun json() = JSONObject().also { d ->
        fun cift(n: Nokta) = JSONArray(listOf(n.first, n.second))
        d.put("tur", tur).put("ters", ters).put("birles", birles).put("gizli", gizli).put("guc", guc)
        ad?.let { d.put("ad", it) }
        d.put("ayar", JSONObject().also { o -> for (t in Katalog.maske + Katalog.maskeRenk) o.put(t.ad, ayar[t.ad] ?: 0.0) })
        d.put("egri", egri?.let { egriJson(it) } ?: JSONObject.NULL)
        when (tur) {
            "firca" -> d.put("vuruslar", JSONArray(vuruslar.map { v -> JSONObject().put("n", JSONArray(v.n.map(::cift))).put("r", v.r).put("y", v.yumusak).put("sil", v.sil) }))
            "renk" -> d.put("tolerans", tolerans).put("renk", renk?.let { JSONArray(it) } ?: JSONObject.NULL)
            "dogrusal" -> d.put("a", cift(a)).put("b", cift(b))
            "dairesel" -> d.put("m", cift(m)).put("rx", rx).put("ry", ry).put("yumusak", yumusak)
            "resim" -> {
                d.put("png", png)
                noktalar?.let { d.put("noktalar", JSONArray(it)) }
            }
        }
        if (alt != null) d.put("alt", alt).put("ust", ust).put("yumusak", yumusak)
    }

    companion object {
        /** PNG'yi 0..1 griye çevirir; uygulama Android'in, testler Java'nın çözücüsünü verir. */
        @Volatile var resimCoz: (ByteArray) -> Duzlem? = { null }

        fun yeni(tur: String, merkez: Nokta = 0.5 to 0.35): Maske {
            val (x, y) = merkez
            return when (tur) {
                "parlaklik" -> Maske(tur, alt = 0.6, yumusak = 0.4)
                else -> Maske(tur, a = x to y - 0.12, b = x to y + 0.12, m = merkez)
            }
        }

        private fun nokta(v: Any?, yedek: Nokta): Nokta {
            val d = v as? JSONArray ?: return yedek
            return if (d.length() == 2) sayi(d.opt(0), -10.0, 10.0) to sayi(d.opt(1), -10.0, 10.0) else yedek
        }

        private fun sayi(v: Any?, az: Double, cok: Double, yedek: Double = 0.0): Double {
            val x = (v as? Number)?.toDouble() ?: return yedek
            return if (x.isFinite()) x.coerceIn(az, cok) else yedek
        }

        fun egriJson(e: Map<String, List<Nokta>>) = JSONObject().also { d ->
            for (k in Ayar.KANALLAR) d.put(k, JSONArray(e.getValue(k).map { JSONArray(listOf(it.first, it.second)) }))
        }

        /** Masaüstündeki temizle'nin maske bölümü: okunamayan maske parçalarıyla birlikte atlanır. */
        fun oku(liste: JSONArray?): List<Maske> {
            val y = mutableListOf<Maske>()
            var atla = true
            for (i in 0 until (liste?.length() ?: 0)) {
                val d = liste!!.optJSONObject(i) ?: continue
                val parca = d.opt("birles") in listOf("ekle", "cikar", "kesis")
                if (parca && atla) continue
                atla = atla || !parca
                val tur = d.optString("tur")
                if (tur !in listOf("firca", "dogrusal", "dairesel", "renk", "parlaklik", "resim")) continue
                val png = d.opt("png") as? String
                if (tur == "resim" && (png == null || Ciz.resim(png) == null)) continue
                val ayar = d.optJSONObject("ayar") ?: JSONObject()
                val egri = Ayar.egriOku(d.optJSONObject("egri"))
                val ilk = yeni(tur)
                val alt = if (tur == "parlaklik") sayi(d.opt("alt"), 0.0, 1.0, 0.6) else if (tur == "resim" && d.has("alt")) sayi(d.opt("alt"), 0.0, 1.0) else null
                y += Maske(
                    tur, (d.opt("ad") as? String)?.take(40), d.opt("ters") == true, if (parca) d.getString("birles") else "", d.opt("gizli") == true,
                    sayi(d.opt("guc"), 0.0, 1.0, 1.0),
                    (Katalog.maske + Katalog.maskeRenk).associate { it.ad to sayi(ayar.opt(it.ad), it.az, it.cok) }.filterValues { it != 0.0 },
                    egri.takeIf { e -> !e.values.all(Ayar::duzMu) },
                    vuruslar = d.optJSONArray("vuruslar")?.let { v ->
                        (0 until v.length()).mapNotNull { n ->
                            val o = v.optJSONObject(n)
                            val q = o?.optJSONArray("n")?.takeIf { it.length() > 0 } ?: return@mapNotNull null
                            Vurus(List(q.length()) { nokta(q.opt(it), 0.0 to 0.0) }, sayi(o.opt("r"), 0.001, 1.0, 0.03), sayi(o.opt("y"), 0.0, 1.0, 0.5), o.opt("sil") == true)
                        }
                    } ?: emptyList(),
                    renk = d.optJSONArray("renk")?.takeIf { it.length() == 3 }?.let { r -> List(3) { sayi(r.opt(it), 0.0, 1.0) } },
                    tolerans = sayi(d.opt("tolerans"), 0.0, 1.0, 0.3),
                    alt = alt, ust = max(alt ?: 0.0, sayi(d.opt("ust"), 0.0, 1.0, 1.0)),
                    yumusak = sayi(d.opt("yumusak"), 0.0, 1.0, if (tur == "parlaklik") 0.4 else if (tur == "resim") 0.2 else 0.6),
                    a = nokta(d.opt("a"), ilk.a), b = nokta(d.opt("b"), ilk.b), m = nokta(d.opt("m"), ilk.m),
                    rx = sayi(d.opt("rx"), 0.005, 5.0, 0.18), ry = sayi(d.opt("ry"), 0.005, 5.0, 0.18),
                    png = png, noktalar = d.optJSONArray("noktalar")?.toString(),
                )
                atla = false
            }
            return y
        }

        /** [[asıl maske, parçaları...], ...] */
        fun gruplar(l: List<Maske>): List<List<Maske>> {
            val g = mutableListOf<MutableList<Maske>>()
            for (m in l) if (m.birles.isNotEmpty() && g.isNotEmpty()) g.last() += m else g += mutableListOf(m)
            return g
        }

        /** Grubun kapladığı yerin tam tersini kaplayan grup (De Morgan). */
        fun tersi(g: List<Maske>) = g.mapIndexed { i, m ->
            if (i == 0) m.copy(ters = !m.ters)
            else m.copy(ters = if (m.birles == "kesis") !m.ters else m.ters, birles = if (m.birles == "ekle") "cikar" else "ekle")
        }
    }
}

/** Maskelerin kapladığı yer, çıktının bir bölgesinde 0..1. */
internal object Ciz {
    private var resimler = listOf<Pair<String, Duzlem?>>()

    fun resim(png: String): Duzlem? {
        synchronized(this) { resimler.firstOrNull { it.first == png } }?.let { return it.second }
        val d = try {
            Maske.resimCoz(Base64.getDecoder().decode(png))
        } catch (e: IllegalArgumentException) {
            null
        }
        synchronized(this) { resimler = (listOf(png to d) + resimler).take(6) }
        return d
    }

    /** c: aynı bölgenin görüntüsü, renge ve parlaklığa bakan maskeler için. M: kaynak -> bölge. */
    fun grup(g: List<Maske>, M: Matris, en: Int, boy: Int, ken: Int, kboy: Int, c: Renk): FloatArray {
        val s = tek(g[0], M, en, boy, ken, kboy, c)
        for (m in g.drop(1)) {
            if (m.gizli || m.bos) continue
            val t = tek(m, M, en, boy, ken, kboy, c)
            paralel(boy) { a, b ->
                for (i in a * en until b * en) s[i] = when (m.birles) {
                    "ekle" -> s[i] + t[i] - s[i] * t[i]
                    "cikar" -> s[i] * (1 - t[i])
                    else -> s[i] * t[i]
                }
            }
        }
        return s
    }

    private fun yumusat(s: Float) = s.coerceIn(0f, 1f).let { it * it * (3 - 2 * it) }

    private fun tek(m: Maske, M: Matris, en: Int, boy: Int, ken: Int, kboy: Int, c: Renk): FloatArray {
        val L = max(ken, kboy).toDouble()
        val s = when (m.tur) {
            "renk" -> if (m.renk == null) FloatArray(en * boy) else renkMaskesi(c, en, boy, m.renk, m.tolerans, L / Isle.TUVAL)
            "parlaklik" -> {
                val (r, g, b) = listOf(c.r, c.g, c.b).map { k -> Duzlem(en, boy, FloatArray(en * boy) { k[it].coerceIn(0f, 1f) }).gauss(max(0.4, L / Isle.TUVAL)).v }
                aralik(FloatArray(en * boy) { parlaklik(r[it], g[it], b[it]) }, m)
            }
            "resim" -> {
                val r = resim(m.png!!)!!
                val t = M * Matris.kaydir(-0.5, -0.5) * Matris.of(ken.toDouble() / r.en, 0.0, 0.0, 0.0, kboy.toDouble() / r.boy, 0.0, 0.0, 0.0, 1.0) * Matris.kaydir(0.5, 0.5)
                val y = bukul(r, t, en, boy, true)
                if (m.alt != null) aralik(y, m) else y
            }
            "firca" -> {
                val w = max(1, Math.rint(ken * Isle.TUVAL / L).toInt())
                val h = max(1, Math.rint(kboy * Isle.TUVAL / L).toInt())
                val k = L / Isle.TUVAL
                bukul(firca(m.vuruslar, w, h), M * Matris.kaydir(-0.5, -0.5) * Matris.of(k, 0.0, 0.0, 0.0, k, 0.0, 0.0, 0.0, 1.0) * Matris.kaydir(0.5, 0.5), en, boy, false)
            }
            else -> {
                val t = M.tersi().m
                val dx = m.a.first - m.b.first
                val dy = m.a.second - m.b.second
                val uz = max(dx * dx + dy * dy, 1e-9)
                val dogrusal = m.tur == "dogrusal"
                FloatArray(en * boy).also { y ->
                    paralel(boy) { a, b ->
                        for (j in a until b) for (i in 0 until en) {
                            val z = t[6] * i + t[7] * j + t[8]
                            val kx = ((t[0] * i + t[1] * j + t[2]) / z + 0.5) / L
                            val ky = ((t[3] * i + t[4] * j + t[5]) / z + 0.5) / L
                            y[j * en + i] = yumusat((if (dogrusal) ((kx - m.b.first) * dx + (ky - m.b.second) * dy) / uz else {
                                val u = (kx - m.m.first) / m.rx
                                val v = (ky - m.m.second) / m.ry
                                (1 - sqrt(u * u + v * v)) / max(m.yumusak, 0.01)
                            }).toFloat())
                        }
                    }
                }
            }
        }
        if (m.ters) for (i in s.indices) s[i] = 1 - s[i]
        return s
    }

    private fun aralik(y: FloatArray, m: Maske): FloatArray {
        val f = max(0.5 * m.yumusak, 0.01).toFloat()
        val alt = m.alt!!.toFloat()
        val ust = m.ust.toFloat()
        return FloatArray(y.size) { yumusat(min(y[it] - alt, ust - y[it]) / f + 1) }
    }

    /** r'yi M ile taşır. kubik: kenar değeri sürer; değilse doğrusal ve dışı 0. */
    private fun bukul(r: Duzlem, M: Matris, en: Int, boy: Int, kubikMi: Boolean): FloatArray {
        val t = M.tersi().m
        val y = FloatArray(en * boy)
        paralel(boy) { a, b ->
            val ax = FloatArray(4)
            val ay = FloatArray(4)
            for (j in a until b) for (i in 0 until en) {
                val z = t[6] * i + t[7] * j + t[8]
                val sx = (t[0] * i + t[1] * j + t[2]) / z
                val sy = (t[3] * i + t[4] * j + t[5]) / z
                val ux = floor(sx).toInt()
                val uy = floor(sy).toInt()
                val fx = (sx - ux).toFloat()
                val fy = (sy - uy).toFloat()
                y[j * en + i] = if (kubikMi) {
                    kubik(fx, ax)
                    kubik(fy, ay)
                    var s = 0f
                    for (q in 0..3) for (p in 0..3) s += ax[p] * ay[q] * r.v[(uy + q - 1).coerceIn(0, r.boy - 1) * r.en + (ux + p - 1).coerceIn(0, r.en - 1)]
                    s.coerceIn(0f, 1f)
                } else {
                    fun al(x: Int, yy: Int) = if (x < 0 || yy < 0 || x >= r.en || yy >= r.boy) 0f else r.v[yy * r.en + x]
                    val ust = al(ux, uy) * (1 - fx) + al(ux + 1, uy) * fx
                    ust * (1 - fy) + (al(ux, uy + 1) * (1 - fx) + al(ux + 1, uy + 1) * fx) * fy
                }
            }
        }
        return y
    }

    // ---------- fırça ----------

    private class Cizilmis(val v: List<Vurus>, val s: Duzlem)

    private var fircalar = listOf<Cizilmis>()

    /** Bütün vuruşlar. Önbellekteki en uzun ortak baştan sürer: yalnız yeni vuruşlar çizilir. */
    private fun firca(v: List<Vurus>, w: Int, h: Int): Duzlem {
        val eski = synchronized(this) { fircalar }
        val bas = eski.filter { it.s.en == w && it.s.boy == h && it.v.size <= v.size && v.subList(0, it.v.size) == it.v }.maxByOrNull { it.v.size }
        var s = bas?.s ?: Duzlem(w, h)
        val yeni = mutableListOf<Cizilmis>()
        for (i in (bas?.v?.size ?: 0) until v.size) {
            s = vurusEkle(s, v[i])
            if (i >= v.size - 2) yeni.add(0, Cizilmis(v.subList(0, i + 1).toList(), s))  // süren vuruş her karede değişir, öncesi kalır
        }
        if (yeni.isNotEmpty()) synchronized(this) { fircalar = (yeni + eski).take(6) }
        return s
    }

    private fun vurusEkle(alt: Duzlem, v: Vurus): Duzlem {
        val r = v.r * Isle.TUVAL
        val n = v.n.map { it.first * Isle.TUVAL - 0.5 to it.second * Isle.TUVAL - 0.5 }
        val pay = r * 2.5 + 3
        val x0 = floor(n.minOf { it.first } - pay).toInt().coerceIn(0, alt.en)
        val y0 = floor(n.minOf { it.second } - pay).toInt().coerceIn(0, alt.boy)
        val x1 = ceil(n.maxOf { it.first } + pay).toInt().coerceIn(0, alt.en)
        val y1 = ceil(n.maxOf { it.second } + pay).toInt().coerceIn(0, alt.boy)
        if (x1 <= x0 || y1 <= y0) return alt
        val sert = max(1.0, r * (1 - 0.5 * v.yumusak)).let { if (n.size == 1) it else max(1.0, Math.rint(2 * it)) / 2 }
        var iz = Duzlem(x1 - x0, y1 - y0)
        cizgi(n.map { it.first - x0 to it.second - y0 }, sert + 0.5) { x, y, u -> iz.v[y * iz.en + x] = max(iz.v[y * iz.en + x], (sert + 0.5 - u).coerceIn(0.0, 1.0).toFloat()) }.invoke(iz.en, iz.boy)
        if (v.yumusak > 0) iz = iz.gauss(max(0.3, r * v.yumusak * 0.35))
        val s = Duzlem(alt.en, alt.boy, alt.v.copyOf())
        for (y in 0 until iz.boy) for (x in 0 until iz.en) {
            val i = (y + y0) * s.en + x + x0
            val k = iz.v[y * iz.en + x]
            s.v[i] = if (v.sil) s.v[i] * (1 - k) else max(s.v[i], k)
        }
        return s
    }

    /** Kırık çizgiye yari'dan yakın pikselleri uzaklığıyla gezer. */
    fun cizgi(n: List<Nokta>, yari: Double, is_: (Int, Int, Double) -> Unit): (Int, Int) -> Unit = { en, boy ->
        for (i in 0 until max(1, n.size - 1)) {
            val (ax, ay) = n[i]
            val (bx, by) = n[min(i + 1, n.size - 1)]
            val dx = bx - ax
            val dy = by - ay
            val uz = dx * dx + dy * dy
            for (y in max(0, floor(min(ay, by) - yari).toInt())..min(boy - 1, ceil(max(ay, by) + yari).toInt()))
                for (x in max(0, floor(min(ax, bx) - yari).toInt())..min(en - 1, ceil(max(ax, bx) + yari).toInt())) {
                    val t = if (uz == 0.0) 0.0 else (((x - ax) * dx + (y - ay) * dy) / uz).coerceIn(0.0, 1.0)
                    val u = hypot(x - ax - t * dx, y - ay - t * dy)
                    if (abs(u) < yari) is_(x, y, u)
                }
        }
    }
}
