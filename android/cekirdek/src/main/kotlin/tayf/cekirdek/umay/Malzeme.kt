// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.umay

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.max

/** Bilgisayardaki Umay'dan gelen boyutlar, renkler, öğeler ve hazır tasarımlar (umay.json, testler/mobil_umay.py yazar). */
class Malzeme(d: JSONObject) {
    class Boyut(val ad: String, val tur: String, val en: Int, val boy: Int)
    class Oge(val ad: String, val kw: Double, val kh: Double, val parcalar: List<Parca>) {
        val fotolu get() = parcalar.any { it.renk == Parca.FOTO }
        /** Rengi değişebilir mi */
        val tekRenk get() = parcalar.all { it.renk.isEmpty() && it.metin.isEmpty() }
    }
    class Sablon(val ad: String, val tur: String, val en: Int, val boy: Int, internal val zemin: JSONArray, internal val katmanlar: JSONArray)

    private val yollar = d.getJSONArray("yollar").yazilar()
    val boyutlar = d.getJSONArray("boyutlar").diziler().map { Boyut(it.getString(0), it.getString(1), it.getInt(2), it.getInt(3)) }
    val renkler = d.getJSONArray("renkler").yazilar()
    val gecisler = d.getJSONArray("gecisler").diziler().map { it.getString(0) to it.getString(1) }
    val ogeler = d.getJSONArray("ogeler").diziler().map { t -> t.getString(0) to t.getJSONArray(1).diziler().map { Oge(it.getString(0), it.getDouble(1), it.getDouble(2), parcalar(it.getJSONArray(3))) } }
    val sablonlar = d.getJSONArray("sablonlar").diziler().map { Sablon(it.getString(0), it.getString(1), it.getInt(2), it.getInt(3), it.getJSONArray(4), it.getJSONArray(5)) }

    private fun JSONArray.diziler() = List(length()) { getJSONArray(it) }
    private fun JSONArray.yazilar() = List(length()) { getString(it) }

    private fun parcalar(a: JSONArray) = List(a.length()) { i ->
        when (val p = a.get(i)) {
            is JSONArray -> Parca(yollar[p.getInt(0)], p.getString(1))
            else -> (p as JSONObject).let { Parca("", it.getString("renk"), it.getString("metin"), it.getDouble("x"), it.getDouble("y"), it.getDouble("en"), it.getDouble("boy"), it.getString("font"), it.optBoolean("kalin"), it.optDouble("harf", 0.0)) }
        }
    }

    /** Öğe katman olarak: ortası (x, y), uzun kenarı boy. cevir: yazının o anki dildeki karşılığı. */
    fun katman(o: Oge, x: Double, y: Double, boy: Double, renk: String, cevir: (String) -> String): Katman {
        val k = boy / max(o.kw, o.kh)
        return Katman(0, if (o.fotolu) Katman.FOTO else Katman.OGE, x, y, o.kw * k, o.kh * k, ad = o.ad, parcalar = o.parcalar.cevrili(cevir), kw = o.kw, kh = o.kh, renk = renk)
    }

    private fun List<Parca>.cevrili(cevir: (String) -> String) = map { if (it.metin.isEmpty()) it else it.copy(metin = cevir(it.metin)) }

    /** Hazır tasarımın belgesi. olc: yazının yüksekliği, telefonun yazı düzeninden. */
    fun kur(s: Sablon, cevir: (String) -> String, olc: (Katman) -> Double): Belge {
        val z = s.zemin
        val zemin = if (z.length() > 1) Zemin(z.getString(0), z.getString(1), z.getDouble(2)) else Zemin(z.getString(0))
        return Belge(s.en, s.boy, zemin, List(s.katmanlar.length()) { i ->
            val d = s.katmanlar.getJSONObject(i)
            val en = d.getDouble("en")
            val x = d.getDouble("x") + en / 2
            val y = d.getDouble("y")
            if (d.getString("t") == "yazi") {
                val k = Katman(i + 1, Katman.YAZI, x, y, en, 0.0, grup = d.optInt("grup"), renk = d.getString("renk"), metin = cevir(d.getString("metin")), font = d.getString("font"), punto = d.getDouble("punto"),
                    kalin = d.optBoolean("kalin"), italik = d.optBoolean("italik"), hiza = d.getString("hiza"), harf = d.optDouble("harf", 0.0), aralik = d.optDouble("aralik", 120.0),
                    kontur = d.optDouble("kenar", 0.0), konturRenk = d.optString("kenar_renk", "#ffffff"), aci = d.optDouble("aci", 0.0), opaklik = d.optDouble("op", 1.0), sabit = true)
                val boy = olc(k)
                k.copy(boy = boy, y = if (d.optBoolean("orta")) y else y + boy / 2)
            } else {
                val q = d.getJSONArray("k")
                val cizgi = d.optJSONArray("cizgi")
                Katman(i + 1, if (d.getString("t") == "foto") Katman.FOTO else Katman.OGE, x, y + d.getDouble("boy") / 2, en, d.getDouble("boy"), d.optDouble("aci", 0.0), d.getString("ad"), d.optDouble("op", 1.0),
                    grup = d.optInt("grup"), kilit = d.getString("t") == "desen", parcalar = parcalar(q.getJSONArray(2)).cevrili(cevir), kw = q.getDouble(0), kh = q.getDouble(1), ornek = d.optInt("no"),
                    kontur = cizgi?.getDouble(1) ?: 0.0, konturRenk = cizgi?.getString(0) ?: "#ffffff").tekRenk()
            }
        })
    }

    /** Tek renkli şeklin rengi katmana geçer ki sonradan değiştirilebilsin. */
    private fun Katman.tekRenk() = parcalar.singleOrNull()?.takeIf { tur == Katman.OGE && it.metin.isEmpty() && it.renk.startsWith("#") }?.let { copy(renk = it.renk, parcalar = listOf(it.copy(renk = ""))) } ?: this
}
