// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.content.Context
import android.content.SharedPreferences
import android.graphics.Color
import org.json.JSONObject
import java.util.Locale

fun Context.tercih(): SharedPreferences = getSharedPreferences("ayar", Context.MODE_PRIVATE)

/** Arayüzün dili. Kodda yazılar Türkçe durur, c() seçili dildekini verir (masaüstündeki dil.py gibi). */
object Dil {
    private lateinit var en: JSONObject
    private var ingilizce = false

    fun kur(c: Context, d: JSONObject) {
        en = d.getJSONObject("en")
        sec(c)
    }

    fun sec(c: Context) {
        val k = c.tercih().getString("dil", "") ?: ""
        ingilizce = if (k.isEmpty()) c.resources.configuration.locales[0].language != "tr" else k == "en"
    }

    /** Büyük harfe çevirmenin dili: Türkçede i, İ olur. */
    val yerel: Locale get() = if (ingilizce) Locale.ENGLISH else Locale.forLanguageTag("tr")

    internal fun cevir(s: String) = if (ingilizce) en.optString(s, s) else s
}

fun c(s: String) = Dil.cevir(s)

/** Temanın renkleri; adları masaüstündeki tema.py ile aynı. */
object T {
    class Secenek(val id: String, val ad: String, val tuval: Int, val kart: Int, val yazi: Int, val vurgu: Int)

    private lateinit var hepsi: List<JSONObject>
    private var renk = emptyMap<String, Int>()
    var koyu = true
        private set

    val TUVAL get() = al("TUVAL")
    val PANEL get() = al("PANEL")
    val CUBUK get() = al("CUBUK")
    val KART get() = al("KART")
    val KART_KENAR get() = al("KART_KENAR")
    val CIZGI get() = al("CIZGI")
    val RAY get() = al("RAY")
    val SIFIR get() = al("SIFIR")
    val GIRDI get() = al("GIRDI")
    val DUGME get() = al("DUGME")
    val SECILI get() = al("SECILI")
    val YAZI get() = al("YAZI")
    val YAZI2 get() = al("YAZI2")
    val YAZI3 get() = al("YAZI3")
    val KAPALI get() = al("KAPALI")
    val TUTAMAC get() = al("TUTAMAC")
    val VURGU get() = al("VURGU")
    val CUKUR get() = al("CUKUR")
    val DAL get() = al("DAL")
    val DAL2 get() = al("DAL2")
    val DAL3 get() = al("DAL3")
    val DAL4 get() = al("DAL4")
    val HATA get() = al("HATA")
    val VURGU_YAZI get() = al("VURGU_YAZI")

    val secenekler get() = hepsi.map { t ->
        val r = t.getJSONObject("renkler")
        fun al(ad: String) = Color.parseColor(r.getString(ad))
        Secenek(t.getString("id"), t.getString("ad"), al("TUVAL"), al("DUGME"), al("YAZI2"), al("VURGU"))
    }

    fun kur(c: Context, d: JSONObject) {
        hepsi = d.getJSONArray("temalar").let { a -> List(a.length()) { a.getJSONObject(it) } }
        sec(c)
    }

    fun sec(c: Context) {
        val id = c.tercih().getString("tema", "obsidyen")
        val t = hepsi.firstOrNull { it.getString("id") == id } ?: hepsi[0]
        koyu = t.getBoolean("koyu")
        val r = t.getJSONObject("renkler")
        renk = r.keys().asSequence().associateWith { Color.parseColor(r.getString(it)) }
    }

    private fun al(ad: String) = renk.getValue(ad)
}
