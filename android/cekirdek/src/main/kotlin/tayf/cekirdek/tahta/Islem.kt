// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/** Tahtaya yapılan işler. Karşılığı masaüstündeki tahta.py'nin "işler" bölümü. */

/** Aynı numaralı öğelerin yerine yenilerini koyar ve onlara bağlı okları düzeltir. */
fun Belge.degistir(yeniler: List<Oge>): Belge {
    val d = yeniler.associateBy { it.id }
    return copy(ogeler = ogeler.map { d[it.id] ?: it }).oturt(d.keys, ogeler.filter { it.id in d })
}

/** Ok tek başına taşınırsa taşınmayan şekillerden kopar; şekliyle birlikte taşınırsa bağlı kalır. */
fun Belge.tasi(idler: Set<Int>, dx: Double, dy: Double) = degistir(ogeler.filter { it.id in idler }.map { o ->
    val t = o.tasinmis(dx, dy)
    if (o.bas == null && o.son == null) t
    else t.copy(bas = o.bas?.takeIf { it.id in idler }, son = o.son?.takeIf { it.id in idler }).also { it.hazir = t.hazir }
})

fun Belge.sil(idler: Set<Int>) = copy(ogeler = ogeler.filter { it.id !in idler }).oturt()

/** Öğelerin kopyasını yeni numaralarla en üste koyar; aralarındaki bağlar ve gruplar korunur. */
fun Belge.ekle(yeniler: List<Oge>, dx: Double = 0.0, dy: Double = 0.0): Pair<Belge, Set<Int>> {
    val n = yeniId
    val g = (ogeler.maxOfOrNull { it.grup } ?: 0) + 1
    val yeni = yeniler.withIndex().associate { (i, o) -> o.id to n + i }
    val gruplar = yeniler.map { it.grup }.filter { it != 0 }.distinct().sorted().withIndex().associate { (i, k) -> k to g + i }
    fun bag(b: Bag?) = b?.let { x -> yeni[x.id]?.let { x.copy(id = it) } }
    fun adres(a: String) = if (a.startsWith("oge:")) a.substring(4).toIntOrNull()?.let { yeni[it] }?.let { "oge:$it" } ?: a else a
    val L = yeniler.map {
        it.copy(id = yeni.getValue(it.id), adres = adres(it.adres), x = it.x + dx, y = it.y + dy, grup = gruplar[it.grup] ?: 0, bas = bag(it.bas), son = bag(it.son), tohum = it.tohum + 1)
    }
    val idler = yeni.values.toSet()
    return copy(ogeler = ogeler + L).oturt(idler) to idler
}

/** yon: 2 en öne, 1 bir öne, -1 bir arkaya, -2 en arkaya. */
fun Belge.sirala(idler: Set<Int>, yon: Int): Belge {
    if (abs(yon) == 2) return copy(ogeler = ogeler.sortedBy { (it.id in idler) == (yon > 0) })
    val L = ogeler.toMutableList()
    for (i in if (yon > 0) L.size - 2 downTo 0 else 1 until L.size)
        if (L[i].id in idler && L[i + yon].id !in idler) L[i] = L[i + yon].also { L[i + yon] = L[i] }
    return copy(ogeler = L)
}

fun Belge.grupla(idler: Set<Int>, coz: Boolean = false): Belge {
    val g = if (coz) 0 else (ogeler.maxOfOrNull { it.grup } ?: 0) + 1
    return copy(ogeler = ogeler.map { if (it.id in idler) it.copy(grup = g) else it })
}

fun Belge.grubuyla(idler: Set<Int>): Set<Int> {
    val g = ogeler.filter { it.id in idler && it.grup != 0 }.map { it.grup }.toSet()
    return ogeler.filter { it.id in idler || it.grup in g }.map { it.id }.toSet()
}

/** Verilen çerçevelerin içinde duran öğelerin numaraları: ortası içeride olan içindedir. */
fun Belge.icindekiler(idler: Set<Int>): Set<Int> {
    val c = ogeler.filter { it.tur == "cerceve" && it.id in idler }
    if (c.isEmpty()) return emptySet()
    val ic = ogeler.filter { o ->
        val m = kutusu(o).orta
        c.any { o.id != it.id && it.x <= m.x && m.x <= it.x + it.w && it.y <= m.y && m.y <= it.y + it.h }
    }
    val hepsi = ic.map { it.id }.toSet() + idler  // dışarıdaki şekle bağlı ok taşınmaz, şekillerine uyar
    return ic.filter { o -> listOfNotNull(o.bas, o.son).all { it.id in hepsi } }.map { it.id }.toSet()
}

/** Öğeyi m noktasının çevresinde döndürür. */
fun cevrele(o: Oge, m: N, aci: Double): Oge {
    if (o.noktalar.isNotEmpty()) return o.noktali(o.mutlak.map { dondur(it, m, aci) })
    val p = dondur(o.orta, m, aci)
    return o.copy(x = p.x - o.w / 2, y = p.y - o.h / 2, aci = if (o.tur == "cerceve") 0.0 else (o.aci + aci).mod(360.0))
}

/** Sabit noktaya göre her yönde k kat. */
fun olcekle(o: Oge, k: Double, s: N) = o.copy(
    x = s.x + (o.x - s.x) * k, y = s.y + (o.y - s.y) * k, w = o.w * k, h = o.h * k, boy = o.boy * k, dirsek = o.dirsek * k, sarma = o.sarma * k,
    noktalar = o.noktalar.map { N(it.x * k, it.y * k) },
)

/** Kutunun (sx, sy) tutamacını p noktasına çeker; karşı kenar yerinde kalır. sx, sy: -1, 0 ya da 1. */
fun boyla(o: Oge, sx: Int, sy: Int, p: N, oranli: Boolean = false): Oge {
    val q = yerel(o, p)
    val k = doubleArrayOf(o.x, o.y, o.x + o.w, o.y + o.h)
    if (sx != 0) k[if (sx < 0) 0 else 2] = q.x
    if (sy != 0) k[if (sy < 0) 1 else 3] = q.y
    if (oranli && o.w != 0.0 && o.h != 0.0) {
        val w0 = k[2] - k[0]
        val h0 = k[3] - k[1]
        val kat = maxOf(if (sx != 0) abs(w0) / o.w else 0.0, if (sy != 0) abs(h0) / o.h else 0.0, 0.01)
        val w = Math.copySign(o.w * kat, w0)
        val h = Math.copySign(o.h * kat, h0)
        when {
            sx < 0 -> k[0] = k[2] - w
            sx > 0 -> k[2] = k[0] + w
            else -> { k[0] = o.x + o.w / 2 - abs(w) / 2; k[2] = o.x + o.w / 2 + abs(w) / 2 }
        }
        when {
            sy < 0 -> k[1] = k[3] - h
            sy > 0 -> k[3] = k[1] + h
            else -> { k[1] = o.y + o.h / 2 - abs(h) / 2; k[3] = o.y + o.h / 2 + abs(h) / 2 }
        }
    }
    val x0 = min(k[0], k[2])
    val y0 = min(k[1], k[3])
    val w = max(max(k[0], k[2]) - x0, 1.0)
    val h = max(max(k[1], k[3]) - y0, 1.0)
    val c = dondur(N(x0 + w / 2, y0 + h / 2), o.orta, o.aci)  // dönmüş öğe ortasında döner: yeni ortası da birlikte dönsün
    val kx = w / yada1(o.w)
    val ky = h / yada1(o.h)
    val kat = if (o.tur == "yazi" && o.h != 0.0) h / o.h else 1.0
    return o.copy(
        x = c.x - w / 2, y = c.y - h / 2, w = w, h = h, boy = o.boy * kat, sarma = o.sarma * kat,
        noktalar = o.noktalar.map { N(if (k[2] < k[0]) w - it.x * kx else it.x * kx, if (k[3] < k[1]) h - it.y * ky else it.y * ky) },
    )
}
