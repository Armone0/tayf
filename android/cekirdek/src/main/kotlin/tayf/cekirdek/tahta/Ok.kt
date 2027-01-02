// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import java.util.PriorityQueue
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/** Şekle bağlı oklar. Karşılığı masaüstündeki tahta.py'nin "bağlı oklar" bölümü; adım sırası da aynıdır ki iki yol eşit uzunluktayken aynısı seçilsin. */

private class Kenarda(val d: Double, val x: Double, val y: Double)

/** Şeklin çevresinde q'ya (kutunun köşesine göre) en yakın nokta. */
private fun kenarda(o: Oge, q: N): Kenarda {
    var s: Kenarda? = null
    kenarlar(cevre(o)) { a, c ->
        val dx = c.x - a.x
        val dy = c.y - a.y
        val t = (((q.x - a.x) * dx + (q.y - a.y) * dy) / yada1(dx * dx + dy * dy)).coerceIn(0.0, 1.0)
        val x = a.x + t * dx
        val y = a.y + t * dy
        val k = Kenarda(hypot(q.x - x, q.y - y), x, y)
        val e = s
        if (e == null || k.d < e.d || k.d == e.d && (k.x < e.x || k.x == e.x && k.y < e.y)) s = k
    }
    return s!!
}

/** Şeklin kenar ortaları: uçlar en kolay oraya yapışır. */
fun tutunmalar(o: Oge): List<Bag> = if (o.noktalar.isNotEmpty()) emptyList()
else listOf(N(0.5, 0.0), N(1.0, 0.5), N(0.5, 1.0), N(0.0, 0.5)).map { t -> kenarda(o, N(o.w * t.x, o.h * t.y)).let { Bag(o.id, it.x / yada1(o.w), it.y / yada1(o.h), true) } }

/** Ucun bağlanacağı öğe; yoksa null. */
fun Belge.bagBul(p: N, pay: Double, haric: Int = -1, cizgi: Boolean = false): Bag? {
    for (o in ogeler.asReversed()) {
        if (o.id == haric || o.cizgiMi || o.tur == "cerceve" || cizgi && o.tur == "yazi") continue
        val t = yerel(o, p)
        val q = N(t.x - o.x, t.y - o.y)
        if (q.x < -pay || q.x > o.w + pay || q.y < -pay || q.y > o.h + pay) continue
        val ic = icindeMi(q, cevre(o))
        val k = kenarda(o, q)
        if (k.d <= (if (ic) min(pay, 0.2 * min(o.w, o.h)) else pay)) {
            val y = tutunmalar(o).minByOrNull { uzaklik(q, N(it.u * o.w, it.v * o.h)) }
            if (y != null && uzaklik(q, N(y.u * o.w, y.v * o.h)) <= pay) return y
            return Bag(o.id, (k.x / yada1(o.w)).coerceIn(0.0, 1.0), (k.y / yada1(o.h)).coerceIn(0.0, 1.0), true)
        }
        if (ic && !cizgi) {
            val u = q.x / yada1(o.w) - 0.5
            val v = q.y / yada1(o.h) - 0.5
            return if (hypot(u, v) < 0.2) Bag(o.id) else Bag(o.id, 0.5 + u * 0.6, 0.5 + v * 0.6)
        }
    }
    return null
}

fun bagYeri(o: Oge, b: Bag): N {
    if (b.sabit) return kenarda(o, N(o.w * b.u, o.h * b.v)).let { dondur(N(o.x + it.x, o.y + it.y), o.orta, o.aci) }
    return dondur(N(o.x + o.w * b.u, o.y + o.h * b.v), o.orta, o.aci)
}

/** dis noktasından hedefe giden çizginin şekle değdiği yer; pay kadar dışarıda. */
private fun kenar(o: Oge, dis: N, hedef: N, pay: Double): N {
    val a = yerel(o, dis)
    val b = yerel(o, hedef)
    val L = cevre(o).map { N(o.x + it.x, o.y + it.y) }
    if (icindeMi(a, L)) return hedef
    var ilk = 1.0
    val rx = b.x - a.x
    val ry = b.y - a.y
    kenarlar(L) { c, d ->
        val sx = d.x - c.x
        val sy = d.y - c.y
        val payda = rx * sy - ry * sx
        if (payda != 0.0) {
            val t = ((c.x - a.x) * sy - (c.y - a.y) * sx) / payda
            val u = ((c.x - a.x) * ry - (c.y - a.y) * rx) / payda
            if (0 <= t && t < ilk && 0 <= u && u <= 1) ilk = t
        }
    }
    val t = max(0.0, ilk - pay / yada1(hypot(rx, ry)))
    return dondur(N(a.x + rx * t, a.y + ry * t), o.orta, o.aci)
}

private fun ucPayi(ok: Oge, bas: Boolean, oge: Oge) = if ((if (bas) ok.ucBas else ok.ucSon).isNotEmpty()) (ok.kalinlik + oge.kalinlik) / 2 else 0.0

private fun ucYeri(oge: Oge, bag: Bag, dis: N, hedef: N, pay: Double): N {
    if (!bag.sabit) return kenar(oge, dis, hedef, pay)
    val uz = yada1(uzaklik(dis, hedef))
    return N(hedef.x + (dis.x - hedef.x) / uz * min(pay, uz), hedef.y + (dis.y - hedef.y) / uz * min(pay, uz))
}

// ---------- dik açılı ok ----------

// Yönler: 0 sağ, 1 aşağı, 2 sol, 3 yukarı
private val YX = intArrayOf(1, 0, -1, 0)
private val YY = intArrayOf(0, 1, 0, -1)
private fun ters(y: Int) = (y + 2) % 4
private const val DIRSEK = 24.0
private const val UZAK = 16.0

/** Okun şekle değdiği yer ve o yönden çıkmanın ek bedeli. */
private class Cikis(val p: N, val ek: Double)

private fun kesen(L: List<N>, kutular: List<Kutu>): List<Kutu> = kutular.filter { k ->
    (0 until L.size - 1).any { i ->
        val a = L[i]
        val b = L[i + 1]
        max(a.x, b.x) > k.x0 && min(a.x, b.x) < k.x1 && max(a.y, b.y) > k.y0 && min(a.y, b.y) < k.y1
    }
}

private fun dolasanYol(a: N, b: N, ak: Kutu?, bk: Kutu?, au: Map<Int, Cikis>?, bu: Map<Int, Cikis>?, kutular: List<Kutu>): List<N> {
    val ilk = dikYol(a, b, ak, bk, au, bu, emptyList())!!
    var L = ilk
    val engel = ArrayList<Kutu>()
    repeat(12) {  // yalnız yola çıkanlar hesaba katılır: kalabalık tahtada da hızlı
        val yeni = kesen(L, kutular).filter { k -> !listOf(a to ak, b to bk).any { (p, u) -> if (u == null) k.icinde(p) else k.kesisir(u) } && k !in engel }
        if (yeni.isEmpty()) return L
        engel += yeni
        L = dikYol(a, b, ak, bk, au, bu, engel) ?: return ilk
    }
    return ilk
}

private class Iz(val p: N, val once: Iz?)
private class Durak(val tutar: Double, val n: Int, val i: Int, val j: Int, val yon: Int, val iz: Iz)

private fun sirali(L: List<Double>) = L.map { it + 0.0 }.sorted().distinct().toDoubleArray()
private fun DoubleArray.yeri(v: Double) = indexOfFirst { it == v }

private fun dikYol(a: N, b: N, ak: Kutu?, bk: Kutu?, au0: Map<Int, Cikis>?, bu0: Map<Int, Cikis>?, oteki: List<Kutu>): List<N>? {
    val ana = if (abs(b.x - a.x) >= abs(b.y - a.y)) (if (b.x >= a.x) 0 else 2) else if (b.y >= a.y) 1 else 3
    val au = au0 ?: mapOf(ana to Cikis(a, 0.0))
    val bu = bu0 ?: mapOf(ters(ana) to Cikis(b, 0.0))
    val ka = ak ?: Kutu(a.x, a.y, a.x, a.y)
    val kb = bk ?: Kutu(b.x, b.y, b.x, b.y)
    var engel = ArrayList<Kutu>()
    if (ak != null && !ka.icinde(b)) engel += ka
    if (bk != null && !kb.icinde(a)) engel += kb
    if (engel.size == 2 && ka.kesisir(kb)) engel = ArrayList()  // üst üste binen şekillerin arasından geçilecek yer yok
    val cizgi = listOf(arrayListOf(a.x, b.x), arrayListOf(a.y, b.y))
    val ortada = listOf(arrayListOf(a.x, b.x), arrayListOf(a.y, b.y))
    val dis = ArrayList<DoubleArray>()
    for ((ben, o, bagli) in listOf(Triple(ka, kb, ak != null), Triple(kb, ka, bk != null))) {
        val pay = if (bagli) DIRSEK else 0.0
        val d = DoubleArray(4) { ben[it] + if (it > 1) pay else -pay }
        for (i in 0..1) {
            if (o[i] > ben[i + 2]) {
                val m = (o[i] + ben[i + 2]) / 2
                d[i + 2] = min(d[i + 2], m)
                ortada[i] += m
            } else if (o[i + 2] < ben[i]) {
                val m = (o[i + 2] + ben[i]) / 2
                d[i] = max(d[i], m)
                ortada[i] += m
            }
            cizgi[i] += ortada[i]
        }
        for (k in oteki) for (i in 0..1) if (k[1 - i] < d[3 - i] && k[3 - i] > d[1 - i]) {
            if (k[i] >= ben[i + 2]) d[i + 2] = min(d[i + 2], (k[i] + ben[i + 2]) / 2)
            else if (k[i + 2] <= ben[i]) d[i] = max(d[i], (k[i + 2] + ben[i]) / 2)
        }
        for (i in 0..1) {
            cizgi[i] += d[i]
            cizgi[i] += d[i + 2]
        }
        dis += d
    }
    if (oteki.isNotEmpty()) {
        engel.addAll(oteki)
        val hepsi = oteki + listOfNotNull(ak, bk)
        for (i in 0..1) for (k in oteki) {
            cizgi[i] += k[i] - UZAK
            cizgi[i] += k[i + 2] + UZAK
            for (o in hepsi) {
                if (0 < o[i] - k[i + 2] && o[i] - k[i + 2] < 2 * UZAK) cizgi[i] += (k[i + 2] + o[i]) / 2
                if (0 < k[i] - o[i + 2] && k[i] - o[i + 2] < 2 * UZAK) cizgi[i] += (o[i + 2] + k[i]) / 2
            }
        }
    }
    val X = sirali(cizgi[0])
    val Y = sirali(cizgi[1])

    fun cikis(d: DoubleArray, y: Int, p: N) = if (YX[y] != 0) N(if (YX[y] > 0) d[2] else d[0], p.y) else N(p.x, if (YY[y] > 0) d[3] else d[1])

    class Varis(val tutar: Double, val p: N)
    val kuyruk = PriorityQueue<Durak> { s, t -> s.tutar.compareTo(t.tutar).let { if (it != 0) it else s.n.compareTo(t.n) } }
    val varis = HashMap<Triple<Int, Int, Int>, Varis>()
    var n = 0
    for ((yon, c) in au) {
        val q = cikis(dis[0], yon, c.p)
        if (oteki.isNotEmpty() && kesen(listOf(c.p, q), oteki).isNotEmpty()) continue
        kuyruk += Durak(uzaklik(c.p, q) + c.ek, n++, X.yeri(q.x), Y.yeri(q.y), yon, Iz(q, Iz(c.p, null)))
    }
    for ((yon, c) in bu) {
        val q = cikis(dis[1], yon, c.p)
        if (oteki.isNotEmpty() && kesen(listOf(c.p, q), oteki).isNotEmpty()) continue
        varis[Triple(X.yeri(q.x), Y.yeri(q.y), yon)] = Varis(uzaklik(c.p, q) + c.ek, c.p)
    }
    val gorulen = HashSet<Triple<Int, Int, Int>>()
    while (true) {
        val s = kuyruk.poll() ?: break
        if (s.yon < 0) return sadele(generateSequence(s.iz) { it.once }.map { it.p }.toList().reversed())
        if (!gorulen.add(Triple(s.i, s.j, s.yon))) continue
        for (bitis in 0..3) {
            val v = varis[Triple(s.i, s.j, bitis)] ?: continue
            if (bitis != s.yon) kuyruk += Durak(s.tutar + v.tutar + if (s.yon != ters(bitis)) (if (bk != null) 50 else 60) else 0, ++n, s.i, s.j, -1, Iz(v.p, s.iz))
        }
        for (yeni in 0..3) {
            val i2 = s.i + YX[yeni]
            val j2 = s.j + YY[yeni]
            if (yeni == ters(s.yon) || i2 !in X.indices || j2 !in Y.indices) continue
            val x0 = min(X[s.i], X[i2])
            val x1 = max(X[s.i], X[i2])
            val y0 = min(Y[s.j], Y[j2])
            val y1 = max(Y[s.j], Y[j2])
            if (engel.any { k -> x1 > k.x0 && x0 < k.x1 && y1 > k.y0 && y0 < k.y1 }) continue
            val kenarda = if (YX[yeni] != 0) ortada[1].none { it == Y[s.j] } else ortada[0].none { it == X[s.i] }
            val donus = if (yeni == s.yon) 0 else if (ak == null && s.iz.p == a) 60 else 50
            kuyruk += Durak(s.tutar + x1 - x0 + y1 - y0 + donus + if (kenarda) 1 else 0, ++n, i2, j2, yeni, Iz(N(X[i2], Y[j2]), s.iz))
        }
    }
    if (oteki.isNotEmpty()) return null
    val p = au.values.first().p
    val q = bu.values.first().p
    return sadele(listOf(p, N(q.x, p.y), q))
}

/** Aynı doğru üstündeki ara noktaları atar. */
private fun sadele(L: List<N>): List<N> {
    val s = arrayListOf(L[0])
    for (p in L.drop(1)) {
        if (uzaklik(p, s.last()) < 1e-6) continue
        if (s.size > 1 && (0..1).any { abs(s[s.size - 2][it] - s.last()[it]) < 1e-6 && abs(p[it] - s.last()[it]) < 1e-6 }) s.removeAt(s.size - 1)
        s += p
    }
    return if (s.size > 1) s else listOf(L.first(), L.last())
}

private fun dikOturt(o: Oge, bas: Oge?, son: Oge?, kutular: List<Pair<Int, Kutu>>): Oge {
    class Uc(val p: N, val k: Kutu?, val u: Map<Int, Cikis>?)

    fun uc(oge: Oge?, bag: Bag?, serbest: N, basta: Boolean): Uc {
        if (oge == null) return Uc(serbest, null, null)
        val p = bagYeri(oge, bag!!)
        val pay = ucPayi(o, basta, oge)
        val k = kutusu(oge)
        if (bag.sabit) {  // tuttuğu kenardan dışarı çıkar
            val m = oge.orta
            val x = (p.x - m.x) / yada1(k.x1 - k.x0)
            val y = (p.y - m.y) / yada1(k.y1 - k.y0)
            val yon = if (abs(x) >= abs(y)) (if (x > 0) 0 else 2) else if (y > 0) 1 else 3
            return Uc(p, k, mapOf(yon to Cikis(N(p.x + YX[yon] * pay, p.y + YY[yon] * pay), 0.0)))
        }
        val u = bag.u - 0.5
        val v = bag.v - 0.5
        val istenen = if (u == 0.0 && v == 0.0) -1 else if (abs(u) >= abs(v)) (if (Math.copySign(1.0, u) > 0) 0 else 2) else if (v > 0) 1 else 3
        return Uc(p, k, (0..3).associateWith { y ->
            val q = kenar(oge, N(p.x + YX[y] * 1e5, p.y + YY[y] * 1e5), p, pay)
            Cikis(if (YX[y] != 0) N(q.x, p.y) else N(p.x, q.y), if (istenen < 0 || istenen == y) 0.0 else 120.0)
        })
    }

    val L0 = o.mutlak
    val a = uc(bas, o.bas, L0.first(), true)
    val b = uc(son, o.son, L0.last(), false)
    var L = dolasanYol(a.p, b.p, a.k, b.k, a.u, b.u, kutular.filter { it.first != bas?.id && it.first != son?.id }.map { it.second })
    if (o.dirsek != 0.0 && L.size == 4) {
        val dikeyParca = abs(L[1].x - L[2].x) < 1e-6
        L = L.mapIndexed { n, p -> if (n == 0 || n == 3) p else if (dikeyParca) N(p.x + o.dirsek, p.y) else N(p.x, p.y + o.dirsek) }
    }
    return o.noktali(L).copy(bas = if (bas != null) o.bas else null, son = if (son != null) o.son else null)
}

/** Bağlı uçları şekillerinin kenarına getirir. */
private fun okOturt(o: Oge, ogeler: Map<Int, Oge>, kutular: List<Pair<Int, Kutu>>): Oge {
    val bas = o.bas?.let { ogeler[it.id] }
    val son = o.son?.let { ogeler[it.id] }
    if (o.dik) return dikOturt(o, bas, son, kutular)
    if (bas == null && son == null || o.kapali) return if (o.bas != null || o.son != null) o.copy(bas = null, son = null) else o
    val L = o.mutlak
    val A = bas?.let { bagYeri(it, o.bas!!) }
    val B = son?.let { bagYeri(it, o.son!!) }
    val iki = L.size == 2
    val ilk = if (bas != null) ucYeri(bas, o.bas!!, if (iki) B ?: L.last() else L[1], A!!, ucPayi(o, true, bas)) else L.first()
    val sonki = if (son != null) ucYeri(son, o.son!!, if (iki) A ?: L.first() else L[L.size - 2], B!!, ucPayi(o, false, son)) else L.last()
    return o.noktali(listOf(ilk) + L.subList(1, L.size - 1) + sonki).copy(bas = if (bas != null) o.bas else null, son = if (son != null) o.son else null)
}

private fun engelMi(o: Oge) = !o.cizgiMi && o.tur != "yazi" && o.tur != "cerceve"

/** Verilen öğelere bağlı okları (idler null ise hepsini) ve öğelerin yolunu kestiği dik açılı okları yeniden oturtur. eski: o öğelerin önceki hâlleri. */
fun Belge.oturt(idler: Set<Int>? = null, eski: List<Oge> = emptyList()): Belge {
    if (ogeler.none { it.bas != null || it.son != null || it.dik }) return this
    val d = ogeler.associateBy { it.id }
    val dikler = ogeler.any { it.dik }
    val kutular = if (dikler) ogeler.filter(::engelMi).map { it.id to kutusu(it) } else emptyList()
    val yer = if (dikler && idler != null) kutular.filter { it.first in idler }.map { it.second } + eski.filter(::engelMi).map(::kutusu) else emptyList()

    fun yakin(o: Oge): Boolean {
        val k = kapsam(listOf(o) + listOfNotNull(o.bas, o.son).mapNotNull { d[it.id] })!!
        return yer.any { k.x0 < it.x1 + DIRSEK && k.x1 > it.x0 - DIRSEK && k.y0 < it.y1 + DIRSEK && k.y1 > it.y0 - DIRSEK }
    }

    fun gerek(o: Oge) = (o.bas != null || o.son != null || o.dik) &&
        (idler == null || o.id in idler || o.bas?.id in idler || o.son?.id in idler || o.dik && yer.isNotEmpty() && yakin(o))
    return copy(ogeler = ogeler.map { if (gerek(it)) okOturt(it, d, kutular) else it })
}
