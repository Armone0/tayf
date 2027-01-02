// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import java.util.Locale
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/** Hizalama, kırpma ve arama. Karşılığı masaüstündeki tahta.py. */

const val IZGARA = 20.0  // noktalı zeminin aralığı

fun izgarada(p: N) = N(Math.rint(p.x / IZGARA) * IZGARA, Math.rint(p.y / IZGARA) * IZGARA)  // rint: Python'ın round'u gibi, buçukta çift sayıya

private fun Kutu.dizi() = doubleArrayOf(x0, y0, x1, y1)
private val YERLER = doubleArrayOf(0.0, 0.5, 1.0)

/** Kutunun i ekseninde kaç birim kayarsa hizaya geleceği; yakınında hiza yoksa null. */
private fun eksende(k: DoubleArray, kutular: List<DoubleArray>, i: Int, uclar: DoubleArray, pay: Double): Double? {
    val en = k[i + 2] - k[i]
    val j = 1 - i
    val aday = ArrayList<Double>()
    for (o in kutular) for (u in uclar) for (v in YERLER) aday += o[i] + (o[i + 2] - o[i]) * v - (k[i] + en * u)
    if (uclar.size == 3) {  // taşırken: aynı sıradaki komşularla eşit aralık
        val S = kutular.filter { it[j] < k[j + 2] && it[j + 2] > k[j] }.sortedBy { it[i] }
        for (m in 0 until S.size - 1) {
            val (a, b) = S[m] to S[m + 1]
            val ara = b[i] - a[i + 2]
            if (ara > 0) {
                aday += b[i + 2] + ara - k[i]
                aday += a[i] - ara - k[i + 2]
            }
            if (ara > en) aday += (a[i + 2] + b[i] - en) / 2 - k[i]
        }
    }
    return aday.minByOrNull { abs(it) }?.takeIf { abs(it) <= pay }
}

class Yaslanan(val dx: Double, val dy: Double, val cizgiler: List<Pair<N, N>>)

val HEPSI = YERLER
val HICBIRI = doubleArrayOf()

/** k kutusunu ötekilerin kenar ve ortalarına yaslar. x, y: hizalanacak kenarlar (0 baş, 0.5 orta, 1 son); boyutlarken yalnız çekilen kenar. */
fun yasla(kutu: Kutu, oteki: List<Kutu>, pay: Double, x: DoubleArray = HEPSI, y: DoubleArray = HEPSI): Yaslanan {
    val kutular = oteki.map { it.dizi() }
    val k = kutu.dizi()
    val uclar = listOf(x, y)
    val d = uclar.mapIndexed { i, u -> if (u.isEmpty()) null else eksende(kutu.dizi(), kutular, i, u, pay) }
    val (dx, dy) = (d[0] ?: 0.0) to (d[1] ?: 0.0)
    k[0] += dx; k[1] += dy; k[2] += dx; k[3] += dy
    val cizgiler = ArrayList<Pair<N, N>>()
    for ((i, u) in uclar.withIndex()) {
        if (d[i] == null) continue
        val j = 1 - i
        fun cizgi(yer: Double, a: Double, b: Double) { cizgiler += if (i == 0) N(yer, a) to N(yer, b) else N(a, yer) to N(b, yer) }
        val bulundu = LinkedHashMap<Double, DoubleArray>()
        val yerler = u.map { k[i] + (k[i + 2] - k[i]) * it }.distinct()
        for (o in kutular) for (yer in yerler) if (YERLER.any { abs(o[i] + (o[i + 2] - o[i]) * it - yer) < 0.01 }) {
            val z = bulundu.getOrPut(Math.rint(yer * 100) / 100) { doubleArrayOf(k[j], k[j + 2]) }
            z[0] = min(z[0], o[j])
            z[1] = max(z[1], o[j + 2])
        }
        for ((yer, z) in bulundu) cizgi(yer, z[0], z[1])
        if (bulundu.isNotEmpty()) continue
        // eşit aralık: aradaki boşluklar çizilir
        val S = (kutular.filter { it[j] < k[j + 2] && it[j + 2] > k[j] } + listOf(k)).sortedBy { it[i] }
        val n = S.indexOfFirst { it === k }
        fun bosluk(m: Int) = if (m in 0 until S.size - 1) S[m + 1][i] - S[m][i + 2] else null
        for ((a, b) in listOf(n - 1 to n, n - 2 to n - 1, n to n + 1)) {
            val p = bosluk(a) ?: continue
            val q = bosluk(b) ?: continue
            if (abs(p - q) >= 0.01) continue
            val orta = (k[j] + k[j + 2]) / 2
            for (m in listOf(a, b)) cizgiler += if (i == 0) N(S[m][i + 2], orta) to N(S[m + 1][i], orta) else N(orta, S[m][i + 2]) to N(orta, S[m + 1][i])
            break
        }
    }
    return Yaslanan(dx, dy, cizgiler)
}

class Birim(val idler: Set<Int>, val kutu: Kutu)

/** Seçimin birlikte duran parçaları: her grup ve gruptaki olmayan her öğe. Şekle bağlı ok hizaya girmez, şekline uyar. */
fun Belge.birimler(idler: Set<Int>): List<Birim> {
    val ic = icindekiler(idler)
    return ogeler.filter { it.id in idler && it.id !in ic }.groupBy { if (it.grup != 0) "g${it.grup}" else "o${it.id}" }.values.mapNotNull { G ->
        val S = G.filter { it.bas == null && it.son == null }
        val n = G.map { it.id }.toSet()
        kapsam(S)?.let { Birim(if (ic.isEmpty()) n else n + icindekiler(n), it) }
    }
}

/** Taşımadan farkı: oklar bağını korur. */
private fun Belge.kaydir(L: List<Triple<Set<Int>, Double, Double>>): Belge {
    val yer = HashMap<Int, N>()
    for ((n, dx, dy) in L) if (dx != 0.0 || dy != 0.0) for (no in n) yer[no] = N(dx, dy)
    return if (yer.isEmpty()) this else degistir(ogeler.mapNotNull { o -> yer[o.id]?.let { o.tasinmis(it.x, it.y) } })
}

/** i: 0 yatay, 1 dikey. oran: 0 baş, 0.5 orta, 1 son; hepsini saran kutuya göre. */
fun Belge.hizala(idler: Set<Int>, i: Int, oran: Double): Belge {
    val B = birimler(idler)
    if (B.size < 2) return this
    val bas = B.minOf { it.kutu[i] }
    val son = B.maxOf { it.kutu[i + 2] }
    return kaydir(B.map {
        val f = (bas - it.kutu[i]) * (1 - oran) + (son - it.kutu[i + 2]) * oran
        Triple(it.idler, if (i == 0) f else 0.0, if (i == 0) 0.0 else f)
    })
}

/** Uçtakiler yerinde kalır, aradaki boşluklar eşitlenir. */
fun Belge.dagit(idler: Set<Int>, i: Int): Belge {
    val B = birimler(idler).sortedBy { it.kutu[i] + it.kutu[i + 2] }
    if (B.size < 3) return this
    var yer = B.minOf { it.kutu[i] }
    val ara = (B.maxOf { it.kutu[i + 2] } - yer - B.sumOf { it.kutu[i + 2] - it.kutu[i] }) / (B.size - 1)
    return kaydir(B.map {
        val f = yer - it.kutu[i]
        yer += it.kutu[i + 2] - it.kutu[i] + ara
        Triple(it.idler, if (i == 0) f else 0.0, if (i == 0) 0.0 else f)
    })
}

/** Seçimi ortasından yatay (i 0) ya da dikey (i 1) çevirir; yazılar okunur kalır, resmin içi çevrilmez. */
fun Belge.cevir(idler: Set<Int>, i: Int): Belge {
    val S = ogeler.filter { it.id in idler }
    val k = kapsam(S) ?: return this
    val t = k[i] + k[i + 2]
    fun ters(b: Bag?) = b?.let { if (it.id !in idler) it else if (i == 0) it.copy(u = 1 - it.u) else it.copy(v = 1 - it.v) }
    return copy(ogeler = ogeler.map { o0 ->
        var o = o0
        if (o.id in idler) {
            if (o.noktalar.isNotEmpty()) {
                val L = o.mutlak
                val yatay = L.size == 4 && abs(L[1].x - L[2].x) < 1e-6
                o = o.noktali(L.map { if (i == 0) N(t - it.x, it.y) else N(it.x, t - it.y) }).copy(dirsek = if (yatay == (i == 0)) 0.0 - o.dirsek else o.dirsek)
            } else {
                val q = o.kirp?.let { if (i == 0) Kutu(1 - it.x1, it.y0, 1 - it.x0, it.y1) else Kutu(it.x0, 1 - it.y1, it.x1, 1 - it.y0) }
                o = o.copy(aci = (360 - o.aci).mod(360.0), kirp = q, x = if (i == 0) t - o.x - o.w else o.x, y = if (i == 0) o.y else t - o.y - o.h)
            }
        }
        o.copy(bas = ters(o.bas), son = ters(o.son))
    }).oturt(idler, S)
}

/** Sol üst köşesi yerinde kalarak yeni en ve boy. */
fun boyutla(o: Oge, w: Double, h: Double): Oge {
    val kx = if (o.w != 0.0) w / o.w else 1.0
    val ky = if (o.h != 0.0) h / o.h else 1.0
    return o.copy(w = if (o.w != 0.0) w else 0.0, h = if (o.h != 0.0) h else 0.0, noktalar = o.noktalar.map { N(it.x * kx, it.y * ky) })
}

// ---------- resim kırpma ----------

private val TAMAM = Kutu(0.0, 0.0, 1.0, 1.0)

/** Kırpılmış resmin kırpılmamış hâlinin dönmemiş kutusu. */
fun butun(o: Oge): Kutu {
    val k = o.kirp ?: TAMAM
    val w = o.w / (k.x1 - k.x0)
    val h = o.h / (k.y1 - k.y0)
    return Kutu(o.x - k.x0 * w, o.y - k.y0 * h, o.x - k.x0 * w + w, o.y - k.y0 * h + h)
}

/** Resmin (sx, sy) kenarını p'ye kadar açar ya da kapatır; resmin kendisi yerinden oynamaz. */
fun kirp(o: Oge, sx: Int, sy: Int, p: N): Oge {
    val q = yerel(o, p)
    val b = butun(o)
    val k = doubleArrayOf(o.x, o.y, o.x + o.w, o.y + o.h)
    for (i in 0..1) {
        val s = if (i == 0) sx else sy
        val dar = min(8.0, b[i + 2] - b[i])
        if (s < 0) k[i] = min(max(q[i], b[i]), k[i + 2] - dar)
        else if (s > 0) k[i + 2] = max(min(q[i], b[i + 2]), k[i] + dar)
    }
    val (W, H) = b.x1 - b.x0 to b.y1 - b.y0
    val (w, h) = k[2] - k[0] to k[3] - k[1]
    val c = dondur(N(k[0] + w / 2, k[1] + h / 2), o.orta, o.aci)
    fun bir(v: Double) = v.coerceIn(0.0, 1.0)
    val y = Kutu(bir((k[0] - b.x0) / W), bir((k[1] - b.y0) / H), bir((k[2] - b.x0) / W), bir((k[3] - b.y0) / H))
    return o.copy(x = c.x - w / 2, y = c.y - h / 2, w = w, h = h, kirp = y.takeIf { maxOf(y.x0, y.y0, 1 - y.x1, 1 - y.y1) >= 1e-3 })
}

/** Çerçeve yerinde dururken resmi içinde kaydırır. */
fun kirpikKaydir(o: Oge, dx: Double, dy: Double): Oge {
    val k = o.kirp ?: return o
    val d = dondur(N(dx, dy), N(0.0, 0.0), -o.aci)
    val b = butun(o)
    val fx = min(max(-d.x / (b.x1 - b.x0), -k.x0), 1 - k.x1)
    val fy = min(max(-d.y / (b.y1 - b.y0), -k.y0), 1 - k.y1)
    return o.copy(kirp = Kutu(k.x0 + fx, k.y0 + fy, k.x1 + fx, k.y1 + fy))
}

fun kirpmasiz(o: Oge): Oge {
    val b = butun(o)
    val (w, h) = b.x1 - b.x0 to b.y1 - b.y0
    val c = dondur(b.orta, o.orta, o.aci)
    return o.copy(x = c.x - w / 2, y = c.y - h / 2, w = w, h = h, kirp = null)
}

// ---------- arama, çerçeveler ----------

private fun sade(s: String) = s.replace('İ', 'i').replace('I', 'i').replace('ı', 'i').lowercase(Locale.ROOT)

/** Yazısında söz geçen öğelerin numaraları, okunuş sırasıyla. Büyük küçük harf ve ı/i ayrılmaz. */
fun Belge.ara(soz: String): List<Int> {
    val s = sade(soz.trim())
    return if (s.isEmpty()) emptyList() else ogeler.sortedWith(compareBy({ Math.rint(it.y / 60) + 0.0 }, { it.x })).filter { s in sade(it.metin) }.map { it.id }
}

/** Çerçeveler okuma sırasıyla: yukarıdan aşağı, aynı hizadakiler soldan sağa. Masaüstündeki tahtaciz.sirali_cerceveler. */
fun Belge.siraliCerceveler(): List<Oge> {
    var kalan = ogeler.filter { it.tur == "cerceve" }.sortedBy { it.y }
    val L = ArrayList<Oge>()
    while (kalan.isNotEmpty()) {
        val ilk = kalan[0]
        val (satir, sonra) = kalan.partition { it.y < ilk.y + ilk.h / 2 || it === ilk }
        L += satir.sortedBy { it.x }
        kalan = sonra
    }
    return L
}

/** Çerçevede görünen öğeler; dışarı taşanlar da girer. */
fun Belge.cerceveIci(c: Oge) = Kutu(c.x, c.y, c.x + c.w, c.y + c.h).let { k ->
    ogeler.filter { it.id != c.id && kutusu(it).let { q -> Kutu(q.x0, q.y0, max(q.x1, q.x0 + 1), max(q.y1, q.y0 + 1)) }.kesisir(k) }
}
