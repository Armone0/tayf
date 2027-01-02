// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.floor
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sqrt

/** Fotoğrafa bakıp ayar öneren ya da bir şeyi gösteren hesaplar; masaüstündeki adlarıyla aynı işleri yapar. */
object Oneri {
    private fun gri(c: IntArray, i: Int) = parlaklik((c[i] shr 16 and 255).toFloat(), (c[i] shr 8 and 255).toFloat(), (c[i] and 255).toFloat())

    /** 0..255 kanallar, istenirse küçültülmüş; masaüstü gibi tam sayıya yuvarlanır. */
    private fun kanallar(c: IntArray, en: Int, boy: Int, uzun: Int): List<Duzlem> {
        val k = min(1.0, uzun.toDouble() / max(en, boy))
        val w = max(1, Math.rint(en * k).toInt())
        val h = max(1, Math.rint(boy * k).toInt())
        return listOf(16, 8, 0).map { s ->
            val d = Duzlem(en, boy, FloatArray(c.size) { (c[it] shr s and 255).toFloat() })
            if (k >= 1) d else d.kucult(w, h).also { y -> for (i in y.v.indices) y.v[i] = Math.rint(y.v[i].toDouble()).toFloat() }
        }
    }

    private fun yuzdelik(sirali: FloatArray, q: Double): Double {
        val k = q / 100 * (sirali.size - 1)
        val i = k.toInt()
        return sirali[i] + (sirali[min(i + 1, sirali.size - 1)] - sirali[i]) * (k - i)
    }

    /**
     * En çok üç kırpma kutusu, iyiden kötüye; kırpmaya değmezse boş. c: kırpılmamış fotoğraf; oran: piksel olarak en/boy, null ise serbest.
     * İyi kırpma: ilgi çeken yer içeride kalır, kenarda kesilmez, üçte bir çizgilerine yakın durur, boş yer azdır.
     */
    fun kirpma(c: IntArray, en: Int, boy: Int, oran: Double? = null): List<List<Double>> {
        val k = kanallar(c, en, boy, 240)
        val w = k[0].en
        val h = k[0].boy
        val n = w * h
        val yumusak = k.map { it.gauss(1.5) }
        val lab = Array(3) { FloatArray(n) }
        val l = FloatArray(3)
        for (i in 0 until n) {
            lab(yumusak[0].v[i] / 255, yumusak[1].v[i] / 255, yumusak[2].v[i] / 255, l)
            for (j in 0..2) lab[j][i] = l[j]
        }
        val orta = lab.map { yuzdelik(it.copyOf().apply { sort() }, 50.0).toFloat() }
        val fark = FloatArray(n) { i -> sqrt((0..2).sumOf { j -> (lab[j][i] - orta[j]).toDouble().pow(2) }).toFloat() }  // fotoğrafın genel renginden ayrılan yer
        val Y = Duzlem(w, h, FloatArray(n) { Math.rint(parlaklik(k[0].v[it], k[1].v[it], k[2].v[it]).toDouble()).toFloat() })
        val ince = Y.gauss(3.0).let { g -> Duzlem(w, h, FloatArray(n) { abs(Y.v[it] - g.v[it]) }) }
        val inceG = ince.gauss(3.0)
        val f0 = max(fark.max(), 8f)
        val i0 = max(ince.v.max(), 20f)
        val ham = FloatArray(n) { fark[it] / f0 * 0.6f + inceG.v[it] / i0 }
        val taban = yuzdelik(ham.copyOf().apply { sort() }, 40.0)
        val ilgi = DoubleArray(n) { max(ham[it] - taban, 0.0).pow(1.5) }
        val toplam = max(ilgi.sum(), 1e-6)
        for (i in 0 until n) ilgi[i] /= toplam
        if (ilgi.sum() < 0.5) return emptyList()  // dümdüz

        val W = w + 1
        fun integral(f: (Int, Int) -> Double) = DoubleArray(W * (h + 1)).also { t ->
            for (y in 0 until h) {
                var s = 0.0
                for (x in 0 until w) {
                    s += f(x, y)
                    t[(y + 1) * W + x + 1] = t[y * W + x + 1] + s
                }
            }
        }
        val top = integral { x, y -> ilgi[y * w + x] }
        val topx = integral { x, y -> ilgi[y * w + x] * (x + 0.5) }
        val topy = integral { x, y -> ilgi[y * w + x] * (y + 0.5) }
        // Kenarda kesilen: kenar çizgisinin geçtiği yerlerin ilgisi, o çizgideki en ilginç yere göre
        val cok = ilgi.max()
        fun yan(i: Int, u: Int) = if (u == 1) 0 else if (i < 0) -i else if (i >= u) 2 * u - 2 - i else i
        val satir = DoubleArray(W * h)
        for (y in 0 until h) for (x in 0 until w) satir[y * W + x + 1] = satir[y * W + x] + (-1..1).sumOf { ilgi[yan(y + it, h) * w + x] } / 3 / cok
        val sutun = DoubleArray(w * (h + 1))
        for (y in 0 until h) for (x in 0 until w) sutun[(y + 1) * w + x] = sutun[y * w + x] + (-1..1).sumOf { ilgi[y * w + yan(x + it, w)] } / 3 / cok

        fun yerler(u: Int) = (0..12).map { Math.rint(u * it / 12.0).toInt() }.distinct()
        val aday = ArrayList<Pair<Double, List<Double>>>()
        for (b in 0..11) for (o in if (oran != null) listOf(oran * h / w) else listOf(1.0, 0.8, 1.25)) {
            val buyuk = 0.45 + 0.55 * b / 11
            val bw = Math.rint(w * buyuk * min(1.0, o)).toInt()
            val bh = Math.rint(h * buyuk * min(1.0, 1 / o)).toInt()
            if (bw < 1 || bh < 1) continue
            for (x0 in yerler(w - bw)) for (y0 in yerler(h - bh)) {
                val x1 = x0 + bw
                val y1 = y0 + bh
                fun ic(t: DoubleArray) = t[y1 * W + x1] - t[y0 * W + x1] - t[y1 * W + x0] + t[y0 * W + x0]
                val v = ic(top)
                if (v < 0.5) continue
                var kesik = 0.0
                if (y0 > 0) kesik += (satir[y0 * W + x1] - satir[y0 * W + x0]) / bw
                if (y1 < h) kesik += (satir[(y1 - 1) * W + x1] - satir[(y1 - 1) * W + x0]) / bw
                if (x0 > 0) kesik += (sutun[y1 * w + x0] - sutun[y0 * w + x0]) / bh
                if (x1 < w) kesik += (sutun[y1 * w + x1 - 1] - sutun[y0 * w + x1 - 1]) / bh
                val ux = (ic(topx) / v - x0) / bw
                val uy = (ic(topy) / v - y0) / bh
                fun ucte(u: Double) = min(abs(u - 1 / 3.0), abs(u - 2 / 3.0)).pow(2)
                val puan = v - 0.45 * bw * bh / (w * h) - 2 * kesik + 0.25 * exp(-(ucte(ux) + ucte(uy)) / 0.02)
                aday += puan to listOf(x0.toDouble() / w, y0.toDouble() / h, x1.toDouble() / w, y1.toDouble() / h)
            }
        }
        val secilen = ArrayList<List<Double>>()
        for ((_, q) in aday.sortedByDescending { it.first }) {
            if (secilen.all { ortak(q, it) < 0.7 }) secilen += q
            if (secilen.size == 3) break
        }
        return secilen.filter { (it[2] - it[0]) * (it[3] - it[1]) < 0.97 }
    }

    /** İki kutunun kesişimi, birleşimlerine oranla. */
    internal fun ortak(k: List<Double>, b: List<Double>): Double {
        val a = max(0.0, min(k[2], b[2]) - max(k[0], b[0])) * max(0.0, min(k[3], b[3]) - max(k[1], b[1]))
        return a / ((k[2] - k[0]) * (k[3] - k[1]) + (b[2] - b[0]) * (b[3] - b[1]) - a)
    }

    /**
     * Fotoğrafın renklerini ve ışığını [ornek]'e benzeten hazır ayar: üç rengin eğrisi ve doygunluk. ornek: ayarları uygulanmış pikseller.
     * Eğimler sınırlıdır ki konular çok ayrıysa renkler parçalanmasın.
     */
    fun renkAktar(kaynak: Kaynak, kirp: Kirp, ornek: IntArray, oEn: Int, oBoy: Int): Ayar {
        val d = donusum(kaynak.en, kaynak.boy, kirp)
        val a = kanallar(Isle.isle(kaynak, Ayar.BOS.ile(kirp)), d.en, d.boy, 500)
        val b = kanallar(ornek, oEn, oBoy, 500)
        val yuzde = listOf(0.5, 5.0, 25.0, 50.0, 75.0, 95.0, 99.5)
        val egri = Ayar.BOS.egri.toMutableMap()
        for (i in 0..2) {
            val (x, y) = listOf(a[i], b[i]).map { z -> z.v.copyOf().apply { sort() }.let { s -> yuzde.map { q -> yuzdelik(s, q) / 255 } } }
            val n = mutableListOf(0.0 to max(0.0, y[0] - x[0]))
            for ((u, v) in x.zip(y)) if (u - n.last().first > 0.03 && 1 - u > 0.03) {
                val adim = u - n.last().first
                fun kis(z: Double) = Math.rint(z * 1e4) / 1e4
                n += kis(u) to kis(min(min(max(v, n.last().second + 0.5 * adim), n.last().second + 1.8 * adim), 1.0))
            }
            n += 1.0 to min(1.0, max(n.last().second, y.last() + 1 - x.last()))
            egri[Ayar.KANALLAR[i + 1]] = n
        }
        fun doygun(k: List<Duzlem>) = k[0].v.indices.sumOf { i -> (max(k[0].v[i], max(k[1].v[i], k[2].v[i])) - min(k[0].v[i], min(k[1].v[i], k[2].v[i]))).toDouble() } / k[0].v.size / 255
        val doy = doygun(b) / max(doygun(a), 0.01) - 1
        return Ayar.BOS.egriyle(egri).ile("doygunluk", Math.rint(doy.coerceIn(-0.6, 0.4) * 100) + 0.0)
    }

    private val ISIK_OBJEKTIF get() = listOf("sicaklik", "ton") + (Katalog.gruplar.getValue("isik") + Katalog.gruplar.getValue("objektif").filter { !it.ad.startsWith("sacak") }).map { it.ad }

    /** Kaynaktaki yerin (uzun kenara bölünmüş) yalnız ışık, beyaz ayarı ve verilen eğriyle rengi, 0..1; dışıysa null. */
    private fun araRenk(im: Kaynak, p: Ayar, x: Double, y: Double, egri: Map<String, List<Nokta>>): FloatArray? {
        val u = max(im.en, im.boy)
        val px = floor(x * u).toInt()
        val py = floor(y * u).toInt()
        if (px !in 0 until im.en || py !in 0 until im.boy) return null
        val q = Ayar.BOS.ile(ISIK_OBJEKTIF.associateWith { p[it] }).lekelerle(p.lekeler).egriyle(egri)
        val c = Isle.isle(im, q, Bolge(max(0, px - 2), max(0, py - 2), min(im.en, px + 3), min(im.boy, py + 3)))
        return FloatArray(3) { k -> c.sumOf { it shr (16 - 8 * k) and 255 } / (255f * c.size) }
    }

    /** Dokunulan yerin HSL çubuklarındaki payı {sıra: 0..1}, en çok etkileyen 1. Fotoğrafın dışıysa null, renksizse boş. */
    fun renkPaylari(im: Kaynak, p: Ayar, x: Double, y: Double): Map<Int, Double>? {
        val c = araRenk(im, p, x, y, p.egri) ?: return null
        val hsv = FloatArray(3).also { hsvYap(c[0], c[1], c[2], it) }
        if (hsv[1] < 0.06f || c.max() < 0.03f) return emptyMap()
        val aci = Katalog.renkler.map { it.second } + (Katalog.renkler[0].second + 360)
        val t = hsv[0].toDouble()
        val i = aci.indexOfLast { it <= t }.coerceIn(0, aci.size - 2)
        val f = (t - aci[i]) / (aci[i + 1] - aci[i])
        val pay = mapOf(i to 1 - f, (i + 1) % (aci.size - 1) to f)
        return pay.mapValues { it.value / pay.values.max() }.filterValues { it > 0.05 }
    }

    /** Dokunulan yerin ton eğrisindeki yatay konumu, 0..1; fotoğrafın dışıysa null. */
    fun egriYeri(im: Kaynak, p: Ayar, x: Double, y: Double): Double? = araRenk(im, p, x, y, Ayar.BOS.egri)?.let { parlaklik(it[0], it[1], it[2]).toDouble() }

    /** [yol] kadar (piksel, yukarı artı) sürüklenen ton: yakında nokta varsa o taşınır, yoksa eklenir; uçlar yerinde kalır. Değişmeyecekse null. */
    fun egriSurukle(ilk: List<Nokta>, yer: Double, yol: Double): List<Nokta>? {
        val n = ilk.toMutableList()
        val x = Math.rint(yer.coerceIn(0.02, 0.98) * 1e4) / 1e4
        var i = n.indices.minBy { abs(n[it].first - x) }
        if (abs(n[i].first - x) > 0.04 || i == 0 || i == n.size - 1) {
            val y = Isle.egriDeger(n, x)
            i = n.count { it.first < x }
            if (i == 0 || i == n.size || min(x - n[i - 1].first, n[i].first - x) < 0.01) return null
            n.add(i, x to y)
        }
        n[i] = n[i].first to (n[i].second + yol / 400).coerceIn(0.0, 1.0)
        return n
    }

    /** Tilt-shift: ortada yatay bir kuşak net kalır, üstü ve altı bulanıklaşır. Tek maskenin iki parçası. */
    fun minyatur(en: Int, boy: Int, kirp: Kirp, ad: String): List<Maske> {
        val d = donusum(en, boy, kirp)
        fun yer(y: Double) = d.M.tersi().tasi(d.en / 2.0, d.boy * y).let { (a, b) -> (a + 0.5) / max(en, boy) to (b + 0.5) / max(en, boy) }
        return listOf(
            Maske("dogrusal", ad = ad, a = yer(0.1), b = yer(0.45), ayar = mapOf("bulanik" to 60.0, "doygunluk" to 20.0)),
            Maske("dogrusal", a = yer(0.95), b = yer(0.65), birles = "ekle"),
        )
    }

    /** Toz arama görüntüsü: çevresinden hafifçe koyu ya da açık küçük yerler siyah üstünde beyaz. olcek: kaynağın uzun kenarı / 1600 */
    fun toz(c: IntArray, en: Int, boy: Int, olcek: Double): IntArray {
        val y = Duzlem(en, boy, FloatArray(c.size) { Math.rint(gri(c, it).toDouble()).toFloat() / 255 })
        val a = y.gauss(max(0.5, 1.2 * olcek))
        val b = y.gauss(10 * olcek)
        return IntArray(c.size) { ((((abs(a.v[it] - b.v[it]) - 0.006f) / 0.025f).coerceIn(0f, 1f) * 255 + 0.5f).toInt()) * 0x010101 or (0xFF shl 24) }
    }

    /** Ayrıntısı kalmamış yerler: patlayan kırmızı, kararan mavi. Dizi yerinde değişir. */
    fun patlama(c: IntArray) {
        for (i in c.indices) {
            val r = c[i] shr 16 and 255
            val g = c[i] shr 8 and 255
            val b = c[i] and 255
            if (min(r, min(g, b)) >= 254) c[i] = 0xFFEB2828.toInt() else if (max(r, max(g, b)) <= 1) c[i] = 0xFF285AFF.toInt()
        }
    }

    /** Renklerin dağılımı ([boy] x boy): ortası gri, kenara doğru doygun; yönü rengin tonu, parlaklığı ne kadar çok olduğu. */
    fun vektorskop(c: IntArray, boy: Int = 160): IntArray {
        val h = IntArray(boy * boy)
        fun sekiz(v: Float) = Math.round(v).coerceIn(0, 255)
        for (x in c) {
            val r = (x shr 16 and 255).toFloat()
            val g = (x shr 8 and 255).toFloat()
            val b = (x and 255).toFloat()
            val l = parlaklik(r, g, b)
            h[(255 - sekiz((r - l) * 0.713f + 128)) * boy / 256 * boy + sekiz((b - l) * 0.564f + 128) * boy / 256]++
        }
        return IntArray(h.size) { i ->
            if (h[i] == 0) return@IntArray 0
            val guc = (ln(1 + h[i] * 40000.0 / c.size) / ln(200.0)).coerceAtMost(1.0) * 0.75 + 0.25
            val cb = (i % boy) * 256f / boy + 128f / boy - 128
            val cr = 255 - ((i / boy) * 256f / boy + 128f / boy) - 128
            fun k(v: Float) = (v.coerceIn(0f, 255f) * guc).toInt()
            (0xFF shl 24) or (k(150 + 1.403f * cr) shl 16) or (k(150 - 0.714f * cr - 0.344f * cb) shl 8) or k(150 + 1.773f * cb)
        }
    }

    /** Küçültmenin yumuşattığı kenarları son boyda toparlar; yalnız parlaklığa bakar, çok küçük farklar büyümez. Baskıda daha güçlüdür. */
    fun keskinlestir(c: IntArray, en: Int, boy: Int, baski: Boolean): IntArray {
        val guc = if (baski) 1.1f else 0.7f
        val y = Duzlem(en, boy, FloatArray(c.size) { gri(c, it) / 255 })
        val g = y.gauss(if (baski) 1.2 else 0.6)
        return IntArray(c.size) { i ->
            val k = y.v[i] - g.v[i]
            val f = guc * k * abs(k) / (abs(k) + 0.01f) * 255
            fun s(v: Int) = (v + f).coerceIn(0f, 255f).plus(0.5f).toInt()
            (0xFF shl 24) or (s(c[i] shr 16 and 255) shl 16) or (s(c[i] shr 8 and 255) shl 8) or s(c[i] and 255)
        }
    }

    /** Fotoğrafın çevresine çerçeve konunca çıkan boy. cerceve: yok, kenar, 1:1, 4:5, 9:16; kenar: uzun kenarın yüzdesi. */
    fun cerceveBoyu(w: Int, h: Int, cerceve: String, kenar: Int): Pair<Int, Int> {
        if (cerceve == "yok") return w to h
        val pay = 2 * Math.rint(max(w, h) * kenar / 100.0).toInt()
        var W = w + pay
        var H = h + pay
        if (":" in cerceve) {
            val (a, b) = cerceve.split(":").map { it.toInt() }
            val w0 = W
            W = max(W, Math.rint(H.toDouble() * a / b).toInt())
            H = max(H, Math.rint(w0.toDouble() * b / a).toInt())
        }
        return W to H
    }

    /** Kolajda fotoğrafların yerleri [x0, y0, x1, y1]; oranlar en/boy. Satır ve sütun düzenlerinden az kırpan seçilir. */
    fun kolaj(oran: List<Double>, W: Int, H: Int, bosluk: Int): List<IntArray> {
        val yatay = diz(oran, W, H, bosluk)
        val dikey = diz(oran.map { 1 / it }, H, W, bosluk)
        return if (yatay.first <= dikey.first) yatay.second else dikey.second.map { intArrayOf(it[1], it[0], it[3], it[2]) }
    }

    private fun diz(oran: List<Double>, W: Int, H: Int, bosluk: Int): Pair<Double, List<IntArray>> {
        val n = oran.size
        val bolmeler: Sequence<List<List<Int>>> = if (n <= 10) (0 until (1 shl n - 1)).asSequence().map { b ->  // bütün sıralı bölünmeler
            val g = mutableListOf(mutableListOf(0))
            for (i in 1 until n) if (b shr (i - 1) and 1 == 1) g += mutableListOf(i) else g.last() += i
            g
        } else {  // toplam genişlik satırlara eşit bölünür
            var t = 0.0
            val orta = oran.map { o -> (t + o / 2).also { t += o } / oran.sum() }
            (1..n).asSequence().map { k -> orta.indices.groupBy { (orta[it] * k).toInt() }.toSortedMap().values.toList() }
        }
        var ceza = Double.MAX_VALUE
        var en = emptyList<List<Int>>()
        var boylar = emptyList<Double>()
        var kat = 1.0
        for (g in bolmeler) {
            val b = g.map { s -> max(W - (s.size + 1) * bosluk, 1) / s.sumOf { oran[it] } }
            val k = max(H - (g.size + 1) * bosluk, 1) / b.sum()
            val alan = g.flatMapIndexed { i, s -> s.map { ln(oran[it] * b[i] * b[i]) } }
            val o = alan.average()
            val c = abs(ln(k)) + 0.6 * sqrt(alan.sumOf { (it - o) * (it - o) } / n)
            if (c < ceza) {
                ceza = c
                en = g
                boylar = b
                kat = k
            }
        }
        val kutular = ArrayList<IntArray>()
        fun r(v: Double) = Math.rint(v).toInt()
        var y = bosluk.toDouble()
        en.forEachIndexed { s, g ->
            var x = bosluk.toDouble()
            val yuk = boylar[s] * kat
            for (i in g) {
                kutular += intArrayOf(r(x), r(y), r(x + oran[i] * boylar[s]), r(y + yuk))
                x += oran[i] * boylar[s] + bosluk
            }
            y += yuk + bosluk
        }
        return ceza to kutular
    }
}
