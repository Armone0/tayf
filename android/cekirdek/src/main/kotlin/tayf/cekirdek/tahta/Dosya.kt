// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.util.Base64

/** .tht dosyası; biçimi masaüstündeki tahta.yaz() ve tahta.oku() ile aynı. */
object Dosya {
    class Bozuk(val yeniSurum: Boolean) : Exception()

    private val DOKULAR = setOf("tarama", "capraz", "duz")
    private val STILLER = setOf("duz", "kesik", "nokta")
    private val UCLAR = setOf("", "ok", "ucgen", "daire", "cubuk", "baklava")
    private val TIPLER = setOf("el", "duz", "kitap")
    private val HIZALAR = setOf("sol", "orta", "sag")
    private val DIKEYLER = setOf("ust", "orta", "alt")
    private val V = Oge(0, "")

    fun yaz(b: Belge): String {
        val L = JSONArray()
        for (o in b.ogeler) L.put(JSONObject().apply {
            fun koy(ad: String, v: Any, ilk: Any) { if (v != ilk) put(ad, v) }
            put("id", o.id)
            put("tur", o.tur)
            koy("x", o.x, V.x); koy("y", o.y, V.y); koy("w", o.w, V.w); koy("h", o.h, V.h); koy("aci", o.aci, V.aci)
            koy("cizgi", o.cizgi, V.cizgi); koy("dolgu", o.dolgu, V.dolgu); koy("doku", o.doku, V.doku); koy("kalinlik", o.kalinlik, V.kalinlik)
            koy("stil", o.stil, V.stil); koy("puruz", o.puruz, V.puruz); koy("yuvarlak", o.yuvarlak, V.yuvarlak); koy("opaklik", o.opaklik, V.opaklik)
            koy("tohum", o.tohum, V.tohum)
            if (o.noktalar.isNotEmpty()) put("noktalar", JSONArray().also { n -> o.noktalar.forEach { p -> n.put(JSONArray().put(p.x).put(p.y)) } })
            for ((ad, x) in listOf("bas" to o.bas, "son" to o.son)) if (x != null) put(ad, JSONArray().put(x.id).put(x.u).put(x.v).put(x.sabit))
            koy("uc_bas", o.ucBas, V.ucBas); koy("uc_son", o.ucSon, V.ucSon); koy("metin", o.metin, V.metin); koy("tip", o.tip, V.tip); koy("boy", o.boy, V.boy)
            koy("hiza", o.hiza, V.hiza); koy("grup", o.grup, V.grup); koy("dik", o.dik, V.dik); koy("dirsek", o.dirsek, V.dirsek); koy("dikey", o.dikey, V.dikey)
            koy("sarma", o.sarma, V.sarma); koy("kilitli", o.kilitli, V.kilitli); koy("adres", o.adres, V.adres); koy("kagit", o.kagit, V.kagit)
            o.kirp?.let { put("kirp", JSONArray().put(it.x0).put(it.y0).put(it.x1).put(it.y1)) }
            o.resim?.let { put("resim", Base64.getEncoder().encodeToString(it.veri)) }
        })
        val surum = if (b.ogeler.any { it.tur == "cerceve" || it.kirp != null }) 2 else 1  // bunları eski sürüm yanlış gösterir
        return JSONObject().put("tur", "tayf-tahta").put("surum", surum).put("zemin", b.zemin).put("ogeler", L).toString()
    }

    fun oku(s: String): Belge {
        try {
            val d = JSONObject(s)
            if (d.getString("tur") != "tayf-tahta") throw Bozuk(false)
            val a = d.getJSONArray("ogeler")
            if (d.getInt("surum") > 2) throw Bozuk(true)
            val resimler = HashMap<String, Resim>()
            val L = List(minOf(a.length(), EN_COK_OGE)) { oge(a.getJSONObject(it), resimler) }
            if (L.distinctBy { it.id }.size != L.size) throw Bozuk(false)
            return Belge(L, renk(d.opt("zemin"), "#ffffff"))
        } catch (e: JSONException) {
            throw Bozuk(false)
        } catch (e: IllegalArgumentException) {
            throw Bozuk(false)
        }
    }

    private fun sayi(x: Any?, az: Double = -SINIR, cok: Double = SINIR): Double {
        val v = (x as? Number)?.toDouble() ?: throw IllegalArgumentException()
        require(v.isFinite())
        return v.coerceIn(az, cok)
    }

    private val ALTI = Regex("#[0-9a-f]{6}([0-9a-f]{2})?")
    private val UC = Regex("#[0-9a-f]{3}")

    internal fun renk(x: Any?, yoksa: String): String {
        var r = (x as? String)?.lowercase(java.util.Locale.ROOT) ?: ""
        if (UC.matches(r)) r = "#" + r.drop(1).map { "$it$it" }.joinToString("")
        return if (ALTI.matches(r)) r.take(7) else yoksa
    }

    private val ADRES = Regex("(https?://|mailto:)[^\\s]+|dosya:.+|oge:\\d{1,9}", RegexOption.IGNORE_CASE)
    private val EPOSTA = Regex("[^\\s@:/]+@[^\\s@/]+\\.[^\\s@/]+")
    private val SITE = Regex("[^\\s:/]+\\.[^\\s:/]{2,}([:/?#]\\S*)?")

    /** Elle yazılan adres: başında https:// yoksa eklenir. Anlaşılmıyorsa boş. */
    fun adresYazilan(x: String) = x.trim().let { adres(if (EPOSTA.matches(it)) "mailto:$it" else if (SITE.matches(it)) "https://$it" else it) }

    private fun adres(x: String) = x.trim().take(2000).let { a -> if (a.none { it.isISOControl() } && ADRES.matches(a)) a else "" }

    internal fun oge(d: JSONObject, resimler: HashMap<String, Resim>): Oge {
        val tur = d.getString("tur")
        require(tur in TURLER)
        fun s(ad: String, ilk: Double, az: Double = -SINIR, cok: Double = SINIR) = if (d.has(ad)) sayi(d.get(ad), az, cok) else ilk
        fun sec(ad: String, hangisi: Set<String>, ilk: String) = (d.opt(ad) as? String)?.takeIf { it in hangisi } ?: ilk
        fun mi(ad: String, ilk: Boolean) = if (d.has(ad)) d.optBoolean(ad, d.optInt(ad) != 0) else ilk
        fun bag(ad: String): Bag? {
            val a = d.optJSONArray(ad) ?: return null
            return if (a.length() == 0 || tur != "ok" && tur != "cizgi") null else Bag(a.getInt(0), sayi(a.get(1), 0.0, 1.0), sayi(a.get(2), 0.0, 1.0), a.optBoolean(3))
        }
        val kirp = d.optJSONArray("kirp")?.takeIf { tur == "resim" && it.length() == 4 }?.let { a -> Kutu(sayi(a.get(0), 0.0, 1.0), sayi(a.get(1), 0.0, 1.0), sayi(a.get(2), 0.0, 1.0), sayi(a.get(3), 0.0, 1.0)) }
        val cerceve = tur == "cerceve"
        val metin = d.optString("metin").take(20_000)
        val o = Oge(
            d.getInt("id"), tur, s("x", 0.0), s("y", 0.0), s("w", 0.0, 0.0), s("h", 0.0, 0.0), if (cerceve) 0.0 else s("aci", 0.0).mod(360.0),
            renk(d.opt("cizgi"), KOYU), renk(d.opt("dolgu"), ""), sec("doku", DOKULAR, V.doku), s("kalinlik", V.kalinlik, 0.5, 100.0), sec("stil", STILLER, V.stil),
            s("puruz", 1.0, 0.0, 3.0).toInt(), mi("yuvarlak", true), s("opaklik", 1.0, 0.0, 1.0), s("tohum", 1.0, 0.0, 2147483648.0).toLong(), emptyList(),
            bag("bas"), bag("son"), sec("uc_bas", UCLAR, ""), sec("uc_son", UCLAR, ""), if (cerceve) metin.trim().split(Regex("\\s+")).joinToString(" ") else metin,
            sec("tip", TIPLER, V.tip), s("boy", V.boy, 1.0, 5000.0), sec("hiza", HIZALAR, V.hiza), d.optInt("grup"),
            d.optString("resim").takeIf { it.isNotEmpty() }?.let { r -> resimler.getOrPut(r) { Resim(Base64.getMimeDecoder().decode(r)) } },
            mi("dik", false) && tur == "ok", s("dirsek", 0.0), sec("dikey", DIKEYLER, V.dikey), s("sarma", 0.0, 0.0), mi("kilitli", false), adres(d.optString("adres")),
            mi("kagit", false) && tur == "kutu", kirp?.takeIf { it.x1 - it.x0 > 1e-4 && it.y1 - it.y0 > 1e-4 },
        )
        if (tur !in CIZGILER) return o.copy(w = maxOf(o.w, 1.0), h = maxOf(o.h, 1.0))
        val a = d.getJSONArray("noktalar")
        require(a.length() in (if (tur == "kalem") 1 else 2)..EN_COK_NOKTA)
        val m = o.orta
        return o.copy(aci = 0.0).noktali(List(a.length()) { i -> a.getJSONArray(i).let { dondur(N(o.x + sayi(it.get(0)), o.y + sayi(it.get(1))), m, o.aci) } })
    }
}
