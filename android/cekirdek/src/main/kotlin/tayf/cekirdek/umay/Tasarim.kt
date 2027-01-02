// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.umay

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.util.Locale
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

// Telefondaki Umay'ın belgesi. Belge ve katman değişmez: her iş yenisini döndürür, geçmiş eskileri tutar.

/** Öğenin bir parçası: çizim (yol, SVG'nin M L C'si) ya da yazı. Yerleri katmanın kw x kh kutusundadır. */
data class Parca(
    val yol: String = "",
    /** "" katmanın rengi, FOTO fotoğrafın yeri, YOK boyanmaz */
    val renk: String = "",
    val metin: String = "", val x: Double = 0.0, val y: Double = 0.0, val en: Double = 0.0, val punto: Double = 0.0, val font: String = "", val kalin: Boolean = false, val harf: Double = 0.0,
) {
    companion object {
        const val FOTO = "foto"
        const val YOK = "yok"
    }
}

/** x, y katmanın ortası; en, boy döndürülmemiş kutusu. Hepsi sayfanın pikselidir. */
data class Katman(
    val id: Int, val tur: String, val x: Double, val y: Double, val en: Double, val boy: Double, val aci: Double = 0.0, val ad: String = "",
    val opaklik: Double = 1.0, val karisim: String = "", val yatay: Boolean = false, val dikey: Boolean = false, val kilit: Boolean = false, val gizli: Boolean = false, val grup: Int = 0,
    val parcalar: List<Parca> = emptyList(), val kw: Double = 100.0, val kh: Double = 100.0, val renk: String = "#111111",
    val kontur: Double = 0.0, val konturRenk: String = "#ffffff", val golge: Double = 0.0, val golgeRenk: String = "#000000",
    /** Fotoğrafın ve maskesinin dosya adı; resim boşsa yerinde örnek manzara durur. */
    val resim: String = "", val maske: String = "", val ornek: Int = 0,
    /** Fotoğraf kutuyu doldurur: fk büyütmesi, fx ve fy taşan yerin hangi yanı (-1..1). */
    val fx: Double = 0.0, val fy: Double = 0.0, val fk: Double = 1.0,
    val filtre: String = "", val filtreGuc: Double = 100.0, val efekt: String = "", val efektGuc: Double = 50.0, val ayar: Map<String, Double> = emptyMap(),
    val metin: String = "", val font: String = "Montserrat", val punto: Double = 0.0, val kalin: Boolean = false, val italik: Boolean = false, val hiza: String = "orta", val harf: Double = 0.0,
    val aralik: Double = 120.0, val kutuRenk: String = "",
    /** Genişliği elle verildi: yazı değişince daralıp genişlemez. */
    val sabit: Boolean = false,
    /** Büyük harfle gösterilir; metin yazıldığı gibi kalır. */
    val buyuk: Boolean = false,
) {
    /** Kenar ve gölge kalınlığının ölçüldüğü boy. */
    val olcu get() = if (tur == YAZI) punto else min(en, boy)

    fun gorunen(dil: Locale) = if (buyuk) metin.uppercase(dil) else metin
    fun buyukMu(dil: Locale) = buyuk || metin != metin.lowercase(dil) && metin == metin.uppercase(dil)

    /** Büyük harfi açar, kapatır. Zaten büyük yazılmış metin kapatınca yalnız satır başlarında büyük kalır. */
    fun buyukDegis(dil: Locale) = when {
        !buyukMu(dil) -> copy(buyuk = true)
        metin == metin.uppercase(dil) -> copy(buyuk = false, metin = metin.lowercase(dil).split("\n").joinToString("\n") { s -> s.replaceFirstChar { it.toString().uppercase(dil) } })
        else -> copy(buyuk = false)
    }

    fun tasi(dx: Double, dy: Double) = copy(x = x + dx, y = y + dy)

    /** (px, py) çevresinde büyütür; yazının boyu, kenarın kalınlığı da onunla büyür. */
    fun olcekle(k: Double, px: Double = x, py: Double = y) =
        copy(x = px + (x - px) * k, y = py + (y - py) * k, en = en * k, boy = boy * k, punto = punto * k, kontur = kontur * k)

    fun dondur(derece: Double, px: Double = x, py: Double = y): Katman {
        val (a, b) = don(x - px, y - py, derece)
        return copy(x = px + a, y = py + b, aci = duzAci(aci + derece))
    }

    /** Sayfadaki noktanın, ortası 0 olan dönmemiş kutudaki yeri. */
    fun icteki(px: Double, py: Double) = don(px - x, py - y, -aci)

    fun icinde(px: Double, py: Double, pay: Double = 0.0) = icteki(px, py).let { (a, b) -> abs(a) <= en / 2 + pay && abs(b) <= boy / 2 + pay }

    /** Bir kenarından ya da köşesinden çeker (sx, sy: -1, 0, 1), karşı kenar yerinde kalır. dx, dy sayfada ne kadar çekildiği. */
    fun cek(sx: Int, sy: Int, dx: Double, dy: Double): Katman {
        val (a, b) = don(dx, dy, -aci)
        val yen = if (sx == 0) en else max(EN_AZ, en + a * sx)
        val yboy = if (sy == 0) boy else max(EN_AZ, boy + b * sy)
        val (ox, oy) = don((yen - en) / 2 * sx, (yboy - boy) / 2 * sy, aci)
        return copy(x = x + ox, y = y + oy, en = yen, boy = yboy, sabit = sabit || sx != 0)
    }

    /** Sayfada kapladığı düz kutu: sol, üst, sağ, alt. */
    fun kutu(): DoubleArray {
        val k = listOf(-1 to -1, 1 to -1, 1 to 1, -1 to 1).map { (sx, sy) -> don(en / 2 * sx, boy / 2 * sy, aci) }
        return doubleArrayOf(x + k.minOf { it.first }, y + k.minOf { it.second }, x + k.maxOf { it.first }, y + k.maxOf { it.second })
    }

    /** w x h fotoğrafın kutuya yerleşimi: ölçek, sol, üst (kutunun sol üstüne göre). */
    fun yerlesim(w: Double, h: Double): Triple<Double, Double, Double> {
        val o = max(en / w, boy / h) * max(1.0, fk)
        return Triple(o, (en - w * o) / 2 * (1 - fx), (boy - h * o) / 2 * (1 - fy))
    }

    /** Fotoğrafı kutusunun içinde kaydırır ve büyütür. dx, dy kutunun kendi yönünde. */
    fun kaydir(w: Double, h: Double, dx: Double, dy: Double, k: Double = 1.0): Katman {
        val y = copy(fk = (fk * k).coerceIn(1.0, 8.0))
        val o = y.yerlesim(w, h).first
        fun yeni(f: Double, tasan: Double, d: Double) = if (tasan < 0.5) 0.0 else (f + 2 * d / tasan).coerceIn(-1.0, 1.0)
        return y.copy(fx = yeni(y.fx, w * o - en, if (yatay) -dx else dx), fy = yeni(y.fy, h * o - boy, if (dikey) -dy else dy))
    }

    /** Kutunun en/boy oranını değiştirir; alanı aşağı yukarı aynı kalır. */
    fun oranla(oran: Double): Katman = kotlin.math.sqrt(en * boy).let { copy(en = it * kotlin.math.sqrt(oran), boy = it / kotlin.math.sqrt(oran)) }

    companion object {
        const val FOTO = "foto"
        const val YAZI = "yazi"
        const val OGE = "oge"
        const val EN_AZ = 8.0

        fun don(x: Double, y: Double, derece: Double): Pair<Double, Double> {
            val r = derece * PI / 180
            return x * cos(r) - y * sin(r) to x * sin(r) + y * cos(r)
        }

        fun duzAci(a: Double) = ((a % 360) + 540) % 360 - 180
    }
}

/** Sayfanın arkası: renk "" ise saydam; renk2 varsa aci yönünde geçiş. */
data class Zemin(val renk: String = "#ffffff", val renk2: String = "", val aci: Double = 45.0)

data class Belge(val en: Int, val boy: Int, val zemin: Zemin = Zemin(), val katmanlar: List<Katman> = emptyList()) {
    val yeniId get() = (katmanlar.maxOfOrNull { it.id } ?: 0) + 1
    private val yeniGrup get() = (katmanlar.maxOfOrNull { it.grup } ?: 0) + 1
    fun bul(id: Int) = katmanlar.firstOrNull { it.id == id }

    /** Katman ve onunla birlikte hareket edenler. */
    fun uyeler(id: Int): Set<Int> = bul(id)?.let { k -> if (k.grup == 0) setOf(id) else katmanlar.filter { it.grup == k.grup }.map { it.id }.toSet() } ?: emptySet()

    fun degistir(id: Int, f: (Katman) -> Katman) = degistir(setOf(id), f)
    fun degistir(idler: Set<Int>, f: (Katman) -> Katman) = copy(katmanlar = katmanlar.map { if (it.id in idler) f(it) else it })

    /** Katmanlara yeni numara verip en üste (ya da alta) koyar. */
    fun ekle(yeni: List<Katman>, yer: Int = katmanlar.size): Belge {
        val (n, g) = yeniId to yeniGrup - 1
        val L = yeni.mapIndexed { i, k -> k.copy(id = n + i, grup = if (k.grup == 0) 0 else g + k.grup) }
        return copy(katmanlar = katmanlar.take(yer) + L + katmanlar.drop(yer))
    }

    fun ekle(k: Katman, yer: Int = katmanlar.size) = ekle(listOf(k), yer)
    fun sil(idler: Set<Int>) = copy(katmanlar = katmanlar.filter { it.id !in idler })

    /** Birlikte duranları tek sıra sayıp bir basamak (-1, 1) ya da en alta, en üste (-2, 2) götürür. */
    fun sirala(id: Int, yon: Int): Belge {
        val u = uyeler(id)
        val tasinan = katmanlar.filter { it.id in u }
        val kalan = katmanlar.filter { it.id !in u }
        val ilk = katmanlar.indexOfFirst { it.id in u }
        if (ilk < 0) return this
        val simdi = katmanlar.take(ilk).count { it.id !in u }
        var yer = when (yon) {
            -2 -> 0
            2 -> kalan.size
            else -> (simdi + yon).coerceIn(0, kalan.size)
        }
        // Başka bir grubun ortasına girmesin
        while (yer in 1 until kalan.size && kalan[yer].grup != 0 && kalan[yer].grup == kalan[yer - 1].grup) yer += if (yon < 0) -1 else 1
        return copy(katmanlar = kalan.take(yer) + tasinan + kalan.drop(yer))
    }

    /** Kopyaları biraz sağ alta, aslının hemen üstüne koyar; yeni belge ile kopyanın numarası. */
    fun cogalt(id: Int): Pair<Belge, Int> {
        val u = uyeler(id)
        val L = katmanlar.filter { it.id in u }
        val kay = min(en, boy) * 0.04
        val b = ekle(L.map { it.tasi(kay, kay).copy(kilit = false, grup = if (it.grup == 0) 0 else 1) }, katmanlar.indexOfLast { it.id in u } + 1)
        return b to yeniId + L.indexOfFirst { it.id == id }
    }

    fun grubuCoz(id: Int) = degistir(uyeler(id)) { it.copy(grup = 0) }

    /** Sayfanın boyunu değiştirir. Sayfayı kaplayanlar yine kaplar, ötekiler ortaya göre ölçeklenir. */
    fun boyutla(w: Int, h: Int): Belge {
        val k = min(w.toDouble() / en, h.toDouble() / boy)
        val dolu = max(w.toDouble() / en, h.toDouble() / boy)
        return copy(en = w, boy = h, katmanlar = katmanlar.map { o ->
            val kaplar = o.tur != Katman.YAZI && kaplar(o)
            if (kaplar && o.tur == Katman.FOTO && o.aci == 0.0) o.copy(x = w / 2.0, y = h / 2.0, en = w + 2.0, boy = h + 2.0)
            else o.olcekle(if (kaplar) dolu else k, 0.0, 0.0).let { y -> y.copy(x = w / 2.0 + (o.x - en / 2.0) * (if (kaplar) dolu else k), y = h / 2.0 + (o.y - boy / 2.0) * (if (kaplar) dolu else k)) }
        })
    }

    /** Katmanın düz kutusu bütün sayfayı örtüyor mu. */
    fun kaplar(k: Katman) = k.kutu().let { q -> q[0] <= 1 && q[1] <= 1 && q[2] >= en - 1 && q[3] >= boy - 1 }

    /** Görünen saydam yer kalıyor mu: kalıyorsa dosya PNG olmalı. Sayfayı örten, arkası silinmemiş fotoğraf varsa kalmaz. */
    val saydam get() = zemin.renk.isEmpty() && katmanlar.none { it.tur == Katman.FOTO && !it.gizli && it.maske.isEmpty() && it.parcalar.isEmpty() && it.opaklik >= 1 && it.karisim.isEmpty() && it.aci == 0.0 && kaplar(it) }

    val dosyalar get() = katmanlar.flatMap { listOf(it.resim, it.maske) }.filter { it.isNotEmpty() }.toSet()

    /**
     * Kutuyu sayfanın ve öbür katmanların kenarına, ortasına oturtur.
     * Döner: ne kadar kayacağı (dx, dy) ve gösterilecek dikey, yatay çizgilerin yeri.
     */
    fun yasla(q: DoubleArray, haric: Set<Int>, esik: Double): Yasla {
        val digerleri = katmanlar.filter { it.id !in haric && !it.gizli }.map { it.kutu() }
        fun eksen(i: Int, boyu: Double): Pair<Double, Double?> {
            val hedef = (digerleri.map { it[i] to it[i + 2] } + (0.0 to boyu)).flatMap { (a, b) -> listOf(a, (a + b) / 2, b) }
            var iyi: Pair<Double, Double>? = null
            for (u in listOf((q[i] + q[i + 2]) / 2, q[i], q[i + 2])) for (h in hedef) if (abs(h - u) < (iyi?.let { abs(it.first) } ?: esik)) iyi = h - u to h
            return (iyi?.first ?: 0.0) to iyi?.second
        }
        val (dx, cx) = eksen(0, en.toDouble())
        val (dy, cy) = eksen(1, boy.toDouble())
        return Yasla(dx, dy, cx, cy)
    }
}

class Yasla(val dx: Double, val dy: Double, val cx: Double?, val cy: Double?)

/** Belgenin telefonda saklanan hâli. Başlangıç değerinde duran alan yazılmaz. */
object TasarimDosya {
    private val BOS = Katman(0, "", 0.0, 0.0, 0.0, 0.0)
    private val BOS_PARCA = Parca()

    private fun parca(p: Parca) = JSONObject().apply {
        fun yaz(ad: String, v: Any, ilk: Any) = if (v != ilk) put(ad, v) else this
        yaz("yol", p.yol, "").also { yaz("renk", p.renk, "") }
        if (p.metin.isNotEmpty()) put("metin", p.metin).put("x", p.x).put("y", p.y).put("en", p.en).put("boy", p.punto).put("font", p.font).put("kalin", p.kalin).put("harf", p.harf)
    }

    private fun parcaOku(d: JSONObject) = Parca(d.optString("yol"), d.optString("renk"), d.optString("metin"), d.sayi("x", 0.0), d.sayi("y", 0.0), d.sayi("en", 0.0), d.sayi("boy", 0.0),
        d.optString("font"), d.optBoolean("kalin"), d.sayi("harf", 0.0))

    private fun JSONObject.sayi(ad: String, ilk: Double) = optDouble(ad, ilk).let { if (it.isFinite()) it else ilk }

    /** Alanların adı, okuyanı ve yazanı tek yerde: biri unutulursa test yakalar. */
    private fun alanlar(k: Katman): List<Triple<String, Any, Any>> = BOS.let { b ->
        listOf(
            Triple("aci", k.aci, b.aci), Triple("ad", k.ad, b.ad), Triple("opaklik", k.opaklik, b.opaklik), Triple("karisim", k.karisim, b.karisim), Triple("yatay", k.yatay, b.yatay),
            Triple("dikey", k.dikey, b.dikey), Triple("kilit", k.kilit, b.kilit), Triple("gizli", k.gizli, b.gizli), Triple("grup", k.grup, b.grup), Triple("kw", k.kw, b.kw), Triple("kh", k.kh, b.kh),
            Triple("renk", k.renk, b.renk), Triple("kontur", k.kontur, b.kontur), Triple("kontur_renk", k.konturRenk, b.konturRenk), Triple("golge", k.golge, b.golge),
            Triple("golge_renk", k.golgeRenk, b.golgeRenk), Triple("resim", k.resim, b.resim), Triple("maske", k.maske, b.maske), Triple("ornek", k.ornek, b.ornek), Triple("fx", k.fx, b.fx),
            Triple("fy", k.fy, b.fy), Triple("fk", k.fk, b.fk), Triple("filtre", k.filtre, b.filtre), Triple("filtre_guc", k.filtreGuc, b.filtreGuc), Triple("efekt", k.efekt, b.efekt),
            Triple("efekt_guc", k.efektGuc, b.efektGuc), Triple("metin", k.metin, b.metin), Triple("font", k.font, b.font), Triple("punto", k.punto, b.punto), Triple("kalin", k.kalin, b.kalin),
            Triple("italik", k.italik, b.italik), Triple("hiza", k.hiza, b.hiza), Triple("harf", k.harf, b.harf), Triple("aralik", k.aralik, b.aralik), Triple("kutu_renk", k.kutuRenk, b.kutuRenk),
            Triple("sabit", k.sabit, b.sabit), Triple("buyuk", k.buyuk, b.buyuk),
        )
    }

    fun yaz(b: Belge): String = JSONObject().put("surum", 1).put("en", b.en).put("boy", b.boy).put("zemin", JSONObject().put("renk", b.zemin.renk).put("renk2", b.zemin.renk2).put("aci", b.zemin.aci))
        .put("katmanlar", JSONArray(b.katmanlar.map { k ->
            JSONObject().put("id", k.id).put("tur", k.tur).put("x", k.x).put("y", k.y).put("en", k.en).put("boy", k.boy).also { d ->
                for ((ad, v, ilk) in alanlar(k)) if (v != ilk) d.put(ad, v)
                if (k.parcalar.isNotEmpty()) d.put("parcalar", JSONArray(k.parcalar.map(::parca)))
                if (k.ayar.isNotEmpty()) d.put("ayar", JSONObject(k.ayar))
            }
        })).toString()

    /** Bozuksa JSONException. */
    fun oku(s: String): Belge {
        val d = JSONObject(s)
        val z = d.getJSONObject("zemin")
        val L = d.getJSONArray("katmanlar")
        if (d.getInt("en") !in 1..10000 || d.getInt("boy") !in 1..10000) throw JSONException("sayfa boyu")
        return Belge(d.getInt("en"), d.getInt("boy"), Zemin(z.getString("renk"), z.optString("renk2"), z.sayi("aci", 45.0)), List(L.length()) { i ->
            val k = L.getJSONObject(i)
            val b = BOS
            Katman(
                k.getInt("id"), k.getString("tur"), k.getDouble("x"), k.getDouble("y"), k.getDouble("en"), k.getDouble("boy"), k.sayi("aci", b.aci), k.optString("ad"),
                k.sayi("opaklik", b.opaklik), k.optString("karisim"), k.optBoolean("yatay"), k.optBoolean("dikey"), k.optBoolean("kilit"), k.optBoolean("gizli"), k.optInt("grup"),
                k.optJSONArray("parcalar")?.let { a -> List(a.length()) { parcaOku(a.getJSONObject(it)) } } ?: emptyList(), k.sayi("kw", b.kw), k.sayi("kh", b.kh), k.optString("renk", b.renk),
                k.sayi("kontur", b.kontur), k.optString("kontur_renk", b.konturRenk), k.sayi("golge", b.golge), k.optString("golge_renk", b.golgeRenk),
                k.optString("resim"), k.optString("maske"), k.optInt("ornek"), k.sayi("fx", b.fx), k.sayi("fy", b.fy), k.sayi("fk", b.fk),
                k.optString("filtre"), k.sayi("filtre_guc", b.filtreGuc), k.optString("efekt"), k.sayi("efekt_guc", b.efektGuc),
                k.optJSONObject("ayar")?.let { a -> a.keys().asSequence().associateWith { a.sayi(it, 0.0) } } ?: emptyMap(),
                k.optString("metin"), k.optString("font", b.font), k.sayi("punto", b.punto), k.optBoolean("kalin"), k.optBoolean("italik"), k.optString("hiza", b.hiza), k.sayi("harf", b.harf),
                k.sayi("aralik", b.aralik), k.optString("kutu_renk"), k.optBoolean("sabit"), k.optBoolean("buyuk"),
            )
        })
    }
}
