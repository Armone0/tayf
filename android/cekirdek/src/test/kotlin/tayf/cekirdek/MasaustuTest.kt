// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import org.json.JSONObject
import java.io.File
import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** Telefonun hesabı masaüstüyle aynı mı? Örnekleri testler/mobil_yap.py yazar. */
class MasaustuTest {
    private val klasor = File(System.getProperty("ornek"))
    private val ornek: JSONObject

    init {
        Maske.resimCoz = { b ->
            javax.imageio.ImageIO.read(b.inputStream())?.let { r -> Duzlem(r.width, r.height, FloatArray(r.width * r.height) { r.raster.getSample(it % r.width, it / r.width, 0) / 255f }) }
        }
        Katalog.kur(JSONObject(File(System.getProperty("katalog")).readText()))
        val f = File(klasor, "ornekler.json")
        assertTrue(f.exists(), "Önce: python testler/mobil_yap.py ornek $klasor")
        ornek = JSONObject(f.readText())
    }

    private fun resim(ad: String, en: Int, boy: Int): Dizi {
        val b = File(klasor, ad).readBytes()
        assertEquals(en * boy * 3, b.size, ad)
        return Dizi(en, boy, IntArray(en * boy) { (b[it * 3].toInt() and 255 shl 16) or (b[it * 3 + 1].toInt() and 255 shl 8) or (b[it * 3 + 2].toInt() and 255) })
    }

    @Test
    fun `cikti masaustuyle ayni`() {
        val liste = ornek.getJSONArray("liste")
        val kotu = mutableListOf<String>()
        for (n in 0 until liste.length()) {
            val o = liste.getJSONObject(n)
            val kaynak = resim(o.getString("kaynak"), o.getInt("en"), o.getInt("boy"))
            val beklenen = resim(o.getString("sonuc"), o.getInt("sen"), o.getInt("sboy")).piksel
            val b = o.optJSONArray("bolge")?.let { Bolge(it.getInt(0), it.getInt(1), it.getInt(2), it.getInt(3)) }
            val t = System.nanoTime()
            val c = Isle.isle(kaynak, Ayar.oku(o.getJSONObject("ayar")), b)
            val ms = (System.nanoTime() - t) / 1_000_000
            assertEquals(beklenen.size, c.size, o.getString("ad"))
            val sayac = IntArray(256)
            for (i in c.indices) for (k in listOf(16, 8, 0)) sayac[abs((c[i] shr k and 255) - (beklenen[i] shr k and 255))]++
            val ort = sayac.indices.sumOf { it.toDouble() * sayac[it] } / (3 * c.size)
            val cok = sayac.drop(4).sum().toDouble() / (3 * c.size)
            println("%-16s ortalama %.3f  3'ten büyük %.5f  en çok %d  %d ms".format(o.getString("ad"), ort, cok, sayac.indexOfLast { it > 0 }, ms))
            if (ort > 0.25 || cok > 0.001) kotu += o.getString("ad")
        }
        assertEquals(emptyList(), kotu)
    }

    @Test
    fun `karolar butunle ayni`() {
        val k = resim("kaynak1200.rgb", ornek.getJSONArray("liste").getJSONObject(0).getInt("en"), ornek.getJSONArray("liste").getJSONObject(0).getInt("boy"))
        val p = Ayar.BOS.ile(mapOf("golge" to 50.0, "netlik" to 40.0, "gren" to 40.0, "vinyet" to -30.0)).ile(Kirp(aci = 4.0))
        val d = donusum(k.en, k.boy, p.kirp)
        val tam = Isle.isle(k, p)
        Isle.karolar(d.en, d.boy, 500) { b ->
            val c = Isle.isle(k, p, b)
            for (y in 0 until b.boy) for (x in 0 until b.en) for (kanal in listOf(16, 8, 0)) {
                assertTrue(abs((c[y * b.en + x] shr kanal and 255) - (tam[(y + b.y0) * d.en + x + b.x0] shr kanal and 255)) <= 2, "$b $x $y")
            }
        }
    }

    @Test
    fun `dondurme, otomatik ve hazir ayar gucu ayni`() {
        var k = Kirp()
        val donus = ornek.getJSONArray("donus")
        for (i in 0 until donus.length()) {
            val (is_, sonuc) = donus.getJSONArray(i).let { it.getString(0) to Ayar.oku(JSONObject().put("kirp", it.getJSONObject(1))).kirp }
            k = when (is_) {
                "sag" -> k.dondur(1)
                "sol" -> k.dondur(-1)
                else -> k.cevir(is_ == "yatay")
            }
            if (i == 0) k = k.copy(kutu = sonuc.kutu, aci = sonuc.aci, dikeyP = sonuc.dikeyP)
            assertEquals(listOf(sonuc.don, sonuc.yatay, sonuc.dikey), listOf(k.don, k.yatay, k.dikey), "$i $is_")
            (sonuc.kutu + sonuc.aci + sonuc.dikeyP + sonuc.yatayP).zip(k.kutu + k.aci + k.dikeyP + k.yatayP).forEach { (a, b) -> assertEquals(a, b, 1e-9, "$i $is_") }
        }
        val im = ornek.getJSONArray("liste").let { l -> (0 until l.length()).map { l.getJSONObject(it) } }.first { it.getString("kaynak") == "kaynak400.rgb" }
        val o = ornek.getJSONObject("otomatik")
        for ((ad, v) in Isle.otomatikIsik(resim("kaynak400.rgb", im.getInt("en"), im.getInt("boy")), Kirp())) assertEquals(o.getDouble(ad), v, if (ad == "pozlama") 0.051 else 1.0, ad)
        val kucuk = resim("kaynak400.rgb", im.getInt("en"), im.getInt("boy"))
        val beyaz = ornek.getJSONArray("beyaz")
        for ((i, v) in listOf(Isle.otomatikBeyaz(kucuk, Ayar.BOS), Isle.beyazAyari(Isle.renkAl(kucuk, Ayar.BOS, 0.3, 0.3)!!)).withIndex()) {
            assertEquals(beyaz.getJSONArray(i).getDouble(0), v!!.getValue("sicaklik"), 2.0, "beyaz $i")
            assertEquals(beyaz.getJSONArray(i).getDouble(1), v.getValue("ton"), 2.0, "beyaz $i")
        }
        val sinematik = Ayar.oku(Katalog.hazir.first { it.first == "Sinematik" }.second)
        val y = ornek.getJSONObject("yarim_sinematik")
        val h = Ayar.BOS.hazirUygula(sinematik, 0.4)
        for (ad in Katalog.tanimlar.keys) assertEquals(y.getDouble(ad), h[ad], 1e-9, ad)
    }

    @Test
    fun `duzlestirme masaustune yakin`() {
        val l = ornek.getJSONArray("duzelt")
        val kotu = ArrayList<String>()
        for (i in 0 until l.length()) for (t in Duzelt.Tur.entries) {
            val o = l.getJSONObject(i)
            val k = resim(o.getString("dosya"), o.getInt("en"), o.getInt("boy"))
            val n = System.nanoTime()
            val y = Duzelt.bul(k, Ayar.BOS, t)
            val b = o.optJSONObject(t.name.lowercase())
            val s = "$i $t masaüstü ${b?.let { listOf(it.getDouble("aci"), it.getDouble("dikey_p"), it.getDouble("yatay_p")) }} telefon ${y?.let { listOf(it.aci, it.dikeyP, it.yatayP) }}"
            println("$s ${(System.nanoTime() - n) / 1_000_000} ms")
            if ((b == null) != (y == null) || b != null && (abs(b.getDouble("aci") - y!!.aci) > 0.7 || abs(b.getDouble("dikey_p") - y.dikeyP) > 6 || abs(b.getDouble("yatay_p") - y.yatayP) > 6)) kotu += s
        }
        assertEquals(emptyList(), kotu)
    }

    @Test
    fun `kopyalar masaustuyle ayni`() {
        var p = Ayar.BOS.ile("pozlama", 1.0).yildizla(3).yeniKopya()!!.ile("pozlama", 2.0).yeniKopya()!!.ile("golge", 30.0).kopyayaGec(0)
        val beklenen = ornek.getJSONArray("kopya")
        for (i in 0..1) {
            val b = Ayar.oku(beklenen.getJSONObject(i))
            assertEquals(b.kopyaAdlari, p.kopyaAdlari)
            assertEquals(b.kopyaSirasi, p.kopyaSirasi)
            for (n in b.kopyaAdlari.indices) for (ad in listOf("pozlama", "golge")) assertEquals(b.kopyayaGec(n)[ad], p.kopyayaGec(n)[ad], "$i $n $ad")
            assertEquals(3, p.yildiz)
            p = p.kopyaSil(0)
        }
        assertTrue(Ayar.BOS.yildizla(5).let { !it.duzenli && it.yildiz == 5 } && p.duzenli)
    }

    @Test
    fun `taninmayan ayar kaybolmaz`() {
        val d = JSONObject("""{"pozlama": 9, "sicaklik": "x", "maskeler": [{"tur": "dairesel"}], "yildiz": 4, "lut": "x.cube", "lut_guc": 50, "kirp": {"kutu": [0.5, 0, 0.4, 1], "aci": 3}}""")
        val p = Ayar.oku(d)
        assertEquals(5.0, p["pozlama"])
        assertEquals(0.0, p["sicaklik"])
        assertEquals(Kirp.TAM, p.kirp.kutu)
        assertEquals("dairesel", p.maskeler.single().tur)
        val y = Ayar.oku(JSONObject(p.ile("golge", 20.0).hazirUygula(Ayar.oku(JSONObject("""{"kontrast": 10, "yildiz": 1}"""))).json().toString()))
        assertEquals(4, y.json().getInt("yildiz"))
        assertEquals(1, y.json().getJSONArray("maskeler").length())
        assertEquals(listOf("LUT"), p.gosterilmeyen())
        assertEquals(listOf(10.0, 0.0, 3.0), listOf(y["kontrast"], y["golge"], y.kirp.aci))
        assertTrue(!y.tarif().has("maskeler") && !y.tarif().has("kirp") && y.tarif().has("kontrast"))
    }
}
