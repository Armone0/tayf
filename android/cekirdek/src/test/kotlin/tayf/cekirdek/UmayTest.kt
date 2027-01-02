// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import org.json.JSONObject
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.Efekt
import tayf.cekirdek.umay.Katman
import tayf.cekirdek.umay.Malzeme
import tayf.cekirdek.umay.Parca
import tayf.cekirdek.umay.TasarimDosya
import tayf.cekirdek.umay.Zemin
import java.io.File
import java.util.Locale
import kotlin.math.abs
import kotlin.math.hypot
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class UmayTest {
    private fun k(x: Double = 100.0, y: Double = 100.0, en: Double = 80.0, boy: Double = 40.0, aci: Double = 0.0, grup: Int = 0) = Katman(0, Katman.OGE, x, y, en, boy, aci, grup = grup)
    private fun yakin(a: Double, b: Double, pay: Double = 1e-6) = assertTrue(abs(a - b) < pay, "$a, $b")

    @Test
    fun dosya() {
        // Her alan başlangıcından başka: biri yazılmaz ya da okunmazsa belge eşit çıkmaz
        val dolu = Katman(7, Katman.FOTO, 1.0, 2.0, 3.0, 4.0, 5.0, "ad", 0.5, "Ekran", true, true, true, true, 3, listOf(Parca("M0 0L1 1", "foto"), Parca("", "#123456", "a\nb", 1.0, 2.0, 3.0, 4.0, "Lora", true, 5.0)),
            50.0, 60.0, "#222222", 7.0, "#333333", 8.0, "#444444", "r.jpg", "m.png", 2, 0.1, 0.2, 1.5, "f", 40.0, "e", 30.0, mapOf("pozlama" to 0.5), "metin", "Lora", 20.0, true, true, "sol", 3.0, 99.0, "#555555", true, true)
        val bos = Katman(7, Katman.FOTO, 1.0, 2.0, 3.0, 4.0)
        for (f in Katman::class.java.declaredFields.filter { !java.lang.reflect.Modifier.isStatic(it.modifiers) && it.name !in listOf("id", "tur", "x", "y", "en", "boy") }) {
            f.isAccessible = true
            assertTrue(f.get(dolu) != f.get(bos), f.name)
        }
        val b = Belge(1080, 1920, Zemin("", "#ffffff", 30.0), listOf(dolu, bos))
        assertEquals(b, TasarimDosya.oku(TasarimDosya.yaz(b)))
    }

    @Test
    fun buyukHarf() {
        val tr = Locale.forLanguageTag("tr")
        val k = Katman(0, Katman.YAZI, 0.0, 0.0, 1.0, 1.0, metin = "İyi ki varsın\nAli")
        val b = k.buyukDegis(tr)
        assertEquals("İYİ Kİ VARSIN\nALİ" to true, b.gorunen(tr) to b.buyukMu(tr))
        assertEquals(k, b.buyukDegis(tr))
        // Büyük yazılmış metin de kapanır; şablonlarda böyle yazılar var
        val s = k.copy(metin = "DENEME\nİKİ")
        assertTrue(s.buyukMu(tr))
        assertEquals("Deneme\nİki", s.buyukDegis(tr).gorunen(tr))
        assertTrue(!k.copy(metin = "2027").buyukMu(tr))
    }

    @Test
    fun donusumler() {
        val o = k(aci = 30.0)
        val c = o.cek(1, 0, 20.0, 0.0)
        // Sol kenarın ortası yerinde kalır
        val (a, b) = Katman.don(-40.0, 0.0, 30.0)
        val (p, q) = Katman.don(-c.en / 2, 0.0, 30.0)
        yakin(o.x + a, c.x + p)
        yakin(o.y + b, c.y + q)
        assertTrue(c.en > o.en && c.boy == o.boy && c.sabit)
        val d = o.dondur(90.0, 0.0, 0.0)
        yakin(d.x, -100.0)
        yakin(d.y, 100.0)
        yakin(d.aci, 120.0)
        val b2 = o.olcekle(2.0, 0.0, 0.0)
        assertEquals(listOf(200.0, 200.0, 160.0, 80.0), listOf(b2.x, b2.y, b2.en, b2.boy))
        assertTrue(k(aci = 90.0).icinde(100.0, 135.0) && !k(aci = 90.0).icinde(135.0, 100.0))
    }

    @Test
    fun `fotograf kutuyu hep doldurur`() {
        var f = k(en = 100.0, boy = 100.0).copy(tur = Katman.FOTO)
        for ((dx, dy, z) in listOf(Triple(30.0, 10.0, 1.0), Triple(-500.0, 40.0, 1.5), Triple(900.0, -900.0, 1.0), Triple(3.0, 3.0, 0.2))) {
            f = f.kaydir(400.0, 200.0, dx, dy, z)
            val (o, x, y) = f.yerlesim(400.0, 200.0)
            assertTrue(x <= 1e-6 && y <= 1e-6 && x + 400 * o >= 100 - 1e-6 && y + 200 * o >= 100 - 1e-6)
        }
        val once = k(en = 100.0, boy = 100.0).yerlesim(400.0, 200.0).second
        yakin(k(en = 100.0, boy = 100.0).kaydir(400.0, 200.0, 20.0, 0.0).yerlesim(400.0, 200.0).second, once + 20)
    }

    @Test
    fun siralama() {
        var b = Belge(500, 500).ekle(k()).ekle(listOf(k(grup = 1), k(grup = 1))).ekle(k())
        fun sira() = b.katmanlar.map { it.id }
        assertEquals(listOf(1, 2, 3, 4), sira())
        assertEquals(setOf(2, 3), b.uyeler(2))
        b = b.sirala(1, 1)
        assertEquals(listOf(2, 3, 1, 4), sira())  // grubun ortasına girmez
        b = b.sirala(2, 2)
        assertEquals(listOf(1, 4, 2, 3), sira())
        b = b.sirala(3, -1)
        assertEquals(listOf(1, 2, 3, 4), sira())
        val (c, no) = b.cogalt(3)
        assertEquals(6, no)
        assertEquals(setOf(5, 6), c.uyeler(6))
        assertEquals(listOf(1, 2, 3, 5, 6, 4), c.katmanlar.map { it.id })
        assertEquals(setOf(6), c.grubuCoz(6).uyeler(6))
    }

    @Test
    fun boyutlama() {
        val b = Belge(1000, 1000).ekle(Katman(0, Katman.FOTO, 500.0, 500.0, 1000.0, 1000.0)).ekle(k(500.0, 250.0, 200.0, 100.0)).boyutla(1000, 2000)
        assertEquals(listOf(1002.0, 2002.0), b.katmanlar[0].let { listOf(it.en, it.boy) })
        assertEquals(listOf(500.0, 750.0, 200.0), b.katmanlar[1].let { listOf(it.x, it.y, it.en) })
    }

    @Test
    fun yaslama() {
        val b = Belge(1000, 1000).ekle(k(100.0, 700.0))
        val y = b.yasla(doubleArrayOf(455.0, 300.0, 555.0, 340.0), emptySet(), 10.0)
        yakin(y.dx, -5.0)
        assertEquals(500.0, y.cx)
        assertNull(y.cy)
    }

    private fun resim(f: (Int, Int) -> Int) = IntArray(160 * 120) { f(it % 160, it / 160) or (255 shl 24) }

    @Test
    fun efektler() {
        val c = resim { x, y -> (x * 255 / 159 shl 16) or (y * 255 / 119 shl 8) or if (hypot(x - 80.0, y - 60.0) < 30) 255 else 40 }
        for ((ad, guc) in Efekt.HEPSI) {
            assertContentEquals(c, Efekt.uygula(ad, 0.0, c, 160, 120), ad)
            for (g in listOf(1.0, guc, 100.0)) assertTrue(Efekt.uygula(ad, g, c, 160, 120).let { it.size == c.size && it.all { p -> p ushr 24 == 255 } }, ad)
            assertTrue(!Efekt.uygula(ad, guc, c, 160, 120).contentEquals(c), ad)
            Efekt.uygula(ad, 100.0, IntArray(3) { -1 }, 3, 1)  // incecik resim de olur
        }
    }

    @Test
    fun `duz zemin silinir`() {
        fun daire(x: Int, y: Int) = hypot(x - 80.0, y - 60.0)
        val c = resim { x, y -> if (daire(x, y) < 30) 0xC02020 else (0xE0 + x / 12).let { it shl 16 or (it shl 8) or it } }
        val m = assertNotNull(Efekt.duzZemin(c, 160, 120, 20.0))
        for (y in 0 until 120) for (x in 0 until 160) if (abs(daire(x, y) - 30) > 3) assertEquals(if (daire(x, y) < 30) 1f else 0f, m.v[y * 160 + x], "$x $y")
        // Zemini düz olmayan resimde denemez
        assertNull(Efekt.duzZemin(resim { x, y -> (x * 7919 + y * 104729) * 2654435 and 0xFFFFFF }, 160, 120, 5.0))
        val d = Efekt.dokunSil(c, 160, 120, 80, 60, 20.0, m)
        assertTrue(d.v.all { it < 0.5f })
    }

    @Test
    fun siluet() {
        val m = Duzlem(60, 40, FloatArray(60 * 40) { if (hypot(it % 60 - 30.0, it / 60 - 20.0) < 10) 1f else 0f })
        val (s, pay) = Efekt.siluet(m, 5.0, 0.0)
        for (y in 0 until s.boy) for (x in 0 until s.en) {
            val u = hypot(x - pay - 30.0, y - pay - 20.0)
            if (abs(u - 15) > 1.5) assertEquals(if (u < 15) 1f else 0f, s.v[y * s.en + x], "$x $y")
        }
        assertTrue(Efekt.siluet(m, 0.0, 4.0).first.v.max() < 1f)
    }

    @Test
    fun `hazir tasarimlar kurulur`() {
        val m = Malzeme(JSONObject(File(System.getProperty("katalog")).resolveSibling("umay.json").readText()))
        assertTrue(m.sablonlar.size > 25 && m.ogeler.sumOf { it.second.size } > 120)
        for (s in m.sablonlar) {
            val b = m.kur(s, { it }, { it.punto * 1.3 })
            assertEquals(b, TasarimDosya.oku(TasarimDosya.yaz(b)), s.ad)
            assertTrue(b.katmanlar.size >= 3 && b.katmanlar.all { it.en > 0 && it.boy > 0 }, s.ad)
        }
        for ((tur, L) in m.ogeler) for (o in L) {
            val k = m.katman(o, 50.0, 60.0, 200.0, "#ff0000") { it }
            yakin(maxOf(k.en, k.boy), 200.0)
            assertEquals(tur == "Fotoğraf çerçeveleri", k.tur == Katman.FOTO, o.ad)
        }
    }
}
