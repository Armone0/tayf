// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import org.json.JSONArray
import org.json.JSONObject
import tayf.cekirdek.tahta.Bag
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.Dosya
import tayf.cekirdek.tahta.Excalidraw
import tayf.cekirdek.tahta.N
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.Resim
import tayf.cekirdek.tahta.bagBul
import tayf.cekirdek.tahta.boyla
import tayf.cekirdek.tahta.bul
import tayf.cekirdek.tahta.cevrele
import tayf.cekirdek.tahta.cevrilenler
import tayf.cekirdek.tahta.cizim
import tayf.cekirdek.tahta.degistir
import tayf.cekirdek.tahta.ekle
import tayf.cekirdek.tahta.grubuyla
import tayf.cekirdek.tahta.grupla
import tayf.cekirdek.tahta.icindekiler
import tayf.cekirdek.tahta.olcekle
import tayf.cekirdek.tahta.oturt
import tayf.cekirdek.tahta.sil
import tayf.cekirdek.tahta.sirala
import tayf.cekirdek.tahta.tasi
import tayf.cekirdek.tahta.zeminYaz
import tayf.cekirdek.tahta.Kutu
import tayf.cekirdek.tahta.Tani
import tayf.cekirdek.tahta.ara
import tayf.cekirdek.tahta.boyutla
import tayf.cekirdek.tahta.cevir
import tayf.cekirdek.tahta.dagit
import tayf.cekirdek.tahta.hizala
import tayf.cekirdek.tahta.kirp
import tayf.cekirdek.tahta.kirpikKaydir
import tayf.cekirdek.tahta.kirpmasiz
import tayf.cekirdek.tahta.yasla
import tayf.cekirdek.tahta.DOLGULAR
import tayf.cekirdek.tahta.KOYULAR
import tayf.cekirdek.tahta.sekliHazirla
import tayf.cekirdek.tahta.tahtaKur
import java.io.File
import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

/** Akana'nın hesabı masaüstündeki tahta.py ile aynı mı? Örnekler: python testler/mobil_yap.py ornek */
class TahtaTest {
    private fun ayni(yer: String, a: Any?, b: Any?) {
        when {
            a is JSONObject && b is JSONObject -> {
                assertEquals(a.keySet(), b.keySet(), yer)
                for (k in a.keySet()) ayni("$yer.$k", a[k], b[k])
            }
            a is JSONArray && b is JSONArray -> {
                assertEquals(a.length(), b.length(), "$yer uzunluğu\n$a\n$b")
                for (i in 0 until a.length()) ayni("$yer[$i]", a[i], b[i])
            }
            a is Number && b is Number -> assertTrue(abs(a.toDouble() - b.toDouble()) < 1e-3, "$yer: $a, $b")
            else -> assertEquals(a, b, yer)
        }
    }

    @Test
    fun `isler ve cizim masaustuyle ayni`() {
        val hepsi = JSONArray(File(System.getProperty("ornek"), "tahta.json").readText())
        for (no in 0 until hepsi.length()) {
            val adimlar = hepsi.getJSONObject(no).getJSONArray("adim")
            var b = Dosya.oku(adimlar.getJSONArray(0).getJSONObject(1).toString())
            ayni("$no oturt", adimlar.getJSONArray(0).getJSONObject(1), JSONObject(Dosya.yaz(b.oturt())))
            for (i in 1 until adimlar.length()) {
                val a = adimlar.getJSONArray(i)
                val d = a.getJSONObject(2)
                val secim = d.getJSONArray("idler").map { it as Int }.toSet()
                val (x, y, k) = listOf("x", "y", "k").map(d::getDouble)
                fun her(f: (Oge) -> Oge) = b.degistir(b.ogeler.filter { it.id in secim }.map(f))
                b = when (val ad = a.getString(0)) {
                    "tasi" -> b.grubuyla(secim).let { b.tasi(it + b.icindekiler(it), x, y) }
                    "sil" -> b.sil(secim)
                    "ekle" -> b.ekle(b.ogeler.filter { it.id in secim }, x, y).first
                    "sirala" -> b.sirala(secim, d.getInt("yon"))
                    "grupla" -> b.grupla(secim)
                    "zemin" -> b.zeminYaz(d.getString("zemin"))
                    "boyla" -> her { boyla(it, d.getInt("sx"), d.getInt("sy"), N(x, y), d.getBoolean("oran")) }
                    "olcekle" -> her { olcekle(it, k, N(x, y)) }
                    "hizala" -> b.hizala(secim, if (d.getBoolean("oran")) 1 else 0, d.getInt("sx") / 2.0 + 0.5)
                    "dagit" -> b.dagit(secim, if (d.getBoolean("oran")) 1 else 0)
                    "cevir" -> b.cevir(secim, if (d.getBoolean("oran")) 1 else 0)
                    "boyutla" -> her { boyutla(it, k * 90, k * 70) }
                    "cevrele" -> her { cevrele(it, N(x, y), k * 50) }
                    else -> error(ad)
                }
                ayni("$no.$i ${a.getString(0)}", a.getJSONObject(1), JSONObject(Dosya.yaz(b)))
                val p = d.getJSONArray("p").let { N(it.getDouble(0), it.getDouble(1)) }
                assertEquals(d.getInt("bul"), b.bul(p, 8.0)?.id ?: -1, "$no.$i bul")
                val bag = b.bagBul(p, 14.0)
                ayni("$no.$i bag", d.optJSONArray("bag"), bag?.let { JSONArray().put(it.id).put(it.u).put(it.v).put(it.sabit) })
                val ys = d.getJSONArray("yasla")
                fun dizi(a: Any) = (a as JSONArray).map { (it as Number).toDouble() }.toDoubleArray()
                fun kutu(a: Any) = dizi(a).let { Kutu(it[0], it[1], it[2], it[3]) }
                val u = ys.getJSONArray(3)
                val s = yasla(kutu(ys[0]), ys.getJSONArray(1).map(::kutu), ys.getDouble(2), dizi(u[0]), dizi(u[1]))

                fun nokta(p: N) = JSONArray().put(p.x).put(p.y)
                val beklenen = ys.getJSONArray(4)
                ayni("$no.$i yasla", JSONArray().put(beklenen[0]).put(beklenen[1]), JSONArray().put(s.dx).put(s.dy))
                assertEquals(beklenen.getJSONArray(2).length(), s.cizgiler.size, "$no.$i kılavuz")
                val bizimki = s.cizgiler.map { JSONArray().put(nokta(it.first)).put(nokta(it.second)) }
                for (b0 in beklenen.getJSONArray(2)) assertTrue(bizimki.any { c -> runCatching { ayni("", b0, c) }.isSuccess }, "$no.$i kılavuz $b0\n$bizimki")
                assertEquals(d.getJSONArray("ara").toList(), b.ara("ÇAY"), "$no.$i ara")
                val kement = d.getJSONArray("kement").map { (it as JSONArray).let { n -> N(n.getDouble(0), n.getDouble(1)) } }
                assertEquals(d.getJSONArray("cevrilen").toList(), b.cevrilenler(kement).map { it.id }, "$no.$i kement")
            }
            val cizimler = hepsi.getJSONObject(no).getJSONArray("cizim")
            for ((i, o) in b.ogeler.withIndex()) {
                val bizim = JSONArray(cizim(o).map { v -> JSONArray().put(v.renk).put(v.kalinlik).put(JSONArray(v.kesik ?: doubleArrayOf())).put(v.yol.komut.toString()).put(JSONArray(v.yol.sayi)) })
                ayni("$no çizim $i ${o.tur}", cizimler.getJSONArray(i), bizim)
            }
        }
    }

    @Test
    fun `elle cizilen sekli tanima ve kirpma masaustuyle ayni`() {
        val d = JSONObject(File(System.getProperty("ornek"), "sekil.json").readText())
        d.getJSONArray("izler").forEachIndexed { i, x ->
            val (once, sonra) = (x as JSONArray).let { it[0] to it[1] }
            val c = Tani.cevir(Dosya.oku(once.toString()), 2)
            assertEquals(sonra == JSONObject.NULL, c == null, "iz $i $sonra")
            if (c != null) ayni("iz $i", sonra, JSONObject(Dosya.yaz(c)))
        }
        d.getJSONArray("kirpma").forEachIndexed { i, x ->
            val a = x as JSONArray
            val o = Oge(1, "resim", a.getDouble(0), a.getDouble(1), 200.0, 120.0, a.getDouble(2), resim = Resim(byteArrayOf(1)))
            val (sx, sy) = a.getInt(3) to a.getInt(4)
            val (p, q) = listOf(5, 6).map { N(a.getJSONArray(it).getDouble(0), a.getJSONArray(it).getDouble(1)) }
            val k = kirp(o, sx, sy, p)
            val s = kirpikKaydir(k, q.x, q.y)
            listOf(k, s, kirp(s, -sx, -sy, q), kirpmasiz(s)).forEachIndexed { j, y ->
                val g = y.kirp ?: Kutu(0.0, 0.0, 1.0, 1.0)
                ayni("kırpma $i.$j", a[7 + j], JSONArray(listOf(y.x, y.y, y.w, y.h, g.x0, g.y0, g.x1, g.y1)))
            }
        }
    }

    @Test
    fun `hazir sekiller masaustuyle ayni`() {
        val d = JSONObject(File(System.getProperty("ornek"), "sekil.json").readText())
        val k = JSONObject(File("../uygulama/src/main/assets/akana.json").readText())
        fun belge(x: Any) = Dosya.oku((x as JSONArray)[1].toString()).ogeler
        val stil = Oge(0, "", cizgi = KOYULAR[2], kalinlik = 4.0, dolgu = DOLGULAR[1], doku = "capraz", tip = "duz")
        k.getJSONArray("sekiller").flatMap { (it as JSONArray).getJSONArray(1) }.forEachIndexed { i, x ->
            val z = d.getJSONArray("hazir").getJSONArray(i)
            ayni("şekil $i", z.getJSONObject(1).getJSONArray("ogeler"), JSONObject(Dosya.yaz(Belge(sekliHazirla(belge(x), stil, z.getString(0)) { it }))).getJSONArray("ogeler"))
        }
        k.getJSONArray("tahtalar").forEachIndexed { i, x ->
            ayni("tahta $i", d.getJSONArray("tahtalar").getJSONObject(i).getJSONArray("ogeler"), JSONObject(Dosya.yaz(Belge(tahtaKur(belge(x), "#22252b") { it }))).getJSONArray("ogeler"))
        }
    }

    @Test
    fun `excalidraw masaustuyle ayni`() {
        val d = JSONObject(File(System.getProperty("ornek"), "sekil.json").readText()).getJSONObject("excalidraw")
        val b = Dosya.oku(d.getJSONObject("tahta").toString())
        val s = Excalidraw.yaz(b, { Excalidraw.Yazisi(1.5, 2.0, 30.0, 40.0, it.metin.uppercase()) }, { 600 to 400 })
        ayni("yazılan", d.getJSONObject("yazilan"), JSONObject(s))
        d.getJSONArray("okunan").forEachIndexed { i, x ->
            val (c, eksik) = Excalidraw.oku((x as JSONArray).getString(0))
            ayni("okunan $i", x.getJSONObject(1), JSONObject(Dosya.yaz(c)))
            assertEquals(x.getInt(2), eksik)
        }
        for (x in listOf("", "[]", "{}", """{"type":"excalidraw"}""", """{"type":"excalidraw","elements":[5]}""")) assertFailsWith<Dosya.Bozuk>(x) { Excalidraw.oku(x) }
        for (x in d.getJSONArray("adres")) assertEquals((x as JSONArray).getString(1), Dosya.adresYazilan(x.getString(0)), x.getString(0))
    }

    @Test
    fun `dosya eksiksiz doner, bozugu soylenir`() {
        val o = Oge(3, "resim", 1.0, 2.0, 30.0, 40.0, resim = Resim(byteArrayOf(1, 2, 3)), kilitli = true, adres = "https://ornek.com/a b".substringBefore(' '), dikey = "ust", opaklik = 0.5)
        val ok = Oge(4, "ok", noktalar = listOf(N(0.0, 0.0), N(5.0, 5.0)), w = 5.0, h = 5.0, bas = Bag(3, 0.2, 0.3, true), ucSon = "ok", metin = "\"a\"\n/é😀")
        val s = Dosya.yaz(Belge(listOf(o, ok), "#22252b"))
        val b = Dosya.oku(s)
        assertEquals(s, Dosya.yaz(b))
        assertEquals(ok, b.ogeler[1])
        for (x in listOf("", "{}", "[]", """{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"kitap"}]}""", """{"tur":"tayf-tahta","surum":1,"ogeler":[{"id":1,"tur":"ok","noktalar":[[0,0]]}]}"""))
            assertEquals(false, assertFailsWith<Dosya.Bozuk>(x) { Dosya.oku(x) }.yeniSurum)
        assertTrue(assertFailsWith<Dosya.Bozuk> { Dosya.oku("""{"tur":"tayf-tahta","surum":9,"ogeler":[]}""") }.yeniSurum)
    }
}
