// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.max
import kotlin.math.min

/** Bir kaydırıcı: masaüstündeki (anahtar, etiket, en az, en çok, adım) beşlisi. */
class Tanim(val ad: String, val etiket: String, val az: Double, val cok: Double, val adim: Double)

/**
 * Masaüstündeki Ayzıt'ın ayar adları, aralıkları ve hazır ayarları. Elle yazılmaz: testler/mobil_yap.py
 * tayf/islem.py'den okuyup tayf.json'a koyar, uygulama açılırken kur() ile verir.
 */
object Katalog {
    /** Bölümün adı -> kaydırıcıları: isik, renk, detay, hsl_t, hsl_d, hsl_p, renklendirme, diger (telefonun hesaplamadıkları) */
    lateinit var gruplar: Map<String, List<Tanim>>
        private set
    lateinit var tanimlar: Map<String, Tanim>
        private set
    /** Renk adı, ton açısı */
    lateinit var renkler: List<Pair<String, Double>>
        private set
    lateinit var hazir: List<Pair<String, JSONObject>>
        private set
    /** Açık değeri 0 iken etkisi olmayan kaydırıcı -> bağlı olduğu */
    lateinit var bagli: Map<String, String>
        private set
    /** Yalnız o fotoğrafa ait olanlar: hazır ayara girmez */
    lateinit var yerel: Set<String>
        private set

    /** Tek renk ayarının çubukları */
    lateinit var nokta: List<Tanim>
        private set
    /** Maskenin ayarları ve renk çemberleri */
    lateinit var maske: List<Tanim>
        private set
    lateinit var maskeRenk: List<Tanim>
        private set
    /** Seçerek kopyalamanın kutuları: adı, ayarları */
    lateinit var kopya: List<Pair<String, List<String>>>
        private set

    fun kur(d: JSONObject) {
        nokta = d.getJSONArray("nokta").tanimlar()
        maske = d.getJSONArray("maske").tanimlar()
        maskeRenk = d.getJSONArray("maske_renk").tanimlar()
        kopya = d.getJSONArray("kopya").diziler().map { k -> k.getString(0) to k.getJSONArray(1).let { a -> List(a.length()) { a.getString(it) } } }
        val g = d.getJSONObject("gruplar")
        gruplar = g.keys().asSequence().associateWith { k ->
            g.getJSONArray(k).tanimlar()
        }
        tanimlar = gruplar.values.flatten().associateBy { it.ad }
        renkler = d.getJSONArray("renkler").diziler().map { it.getString(0) to it.getDouble(1) }
        hazir = d.getJSONArray("hazir").diziler().map { it.getString(0) to it.getJSONObject(1) }
        val b = d.getJSONObject("bagli")
        bagli = b.keys().asSequence().associateWith { b.getString(it) }
        yerel = d.getJSONArray("yerel").let { y -> (0 until y.length()).map { y.getString(it) }.toSet() }
    }

    private fun JSONArray.tanimlar() = diziler().map { Tanim(it.getString(0), it.getString(1), it.getDouble(2), it.getDouble(3), it.getDouble(4)) }
    private fun JSONArray.diziler() = (0 until length()).map { getJSONArray(it) }
}

/** Kırpma ve döndürme; kutu döndürülmüş fotoğrafın 0..1 koordinatlarında [x0, y0, x1, y1]. */
data class Kirp(
    val don: Int = 0, val yatay: Boolean = false, val dikey: Boolean = false, val aci: Double = 0.0,
    val dikeyP: Double = 0.0, val yatayP: Double = 0.0, val kutu: List<Double> = TAM,
) {
    /** yon 1: saat yönü, -1: tersi. Kırpma kutusu fotoğrafla birlikte döner. */
    fun dondur(yon: Int): Kirp {
        val (x0, y0, x1, y1) = kutu
        return copy(
            kutu = if (yon > 0) listOf(1 - y1, x0, 1 - y0, x1) else listOf(y0, 1 - x1, y1, 1 - x0),
            yatayP = if (yon > 0) -dikeyP else dikeyP, dikeyP = if (yon > 0) yatayP else -yatayP,
            // Çevirme döndürmeden sonra uygulandığı için tek eksen çevriliyken yön tersine döner.
            don = Math.floorMod(don + if (yatay != dikey) -yon else yon, 4),
        )
    }

    fun cevir(yatayMi: Boolean): Kirp {
        val (x0, y0, x1, y1) = kutu
        return if (yatayMi) copy(kutu = listOf(1 - x1, y0, 1 - x0, y1), yatay = !yatay, aci = -aci, yatayP = -yatayP)
        else copy(kutu = listOf(x0, 1 - y1, x1, 1 - y0), dikey = !dikey, aci = -aci, dikeyP = -dikeyP)
    }

    companion object {
        val TAM = listOf(0.0, 0.0, 1.0, 1.0)
    }
}

/** Tek renk ayarı: [renk] (kaynaktaki hâli, 0..1) ve ona benzeyen yerlerin tonu, doygunluğu, parlaklığı. */
data class NoktaRenk(val renk: List<Double>, val ton: Double = 0.0, val doygunluk: Double = 0.0, val parlaklik: Double = 0.0, val yayilim: Double = 30.0) {
    val etkili get() = ton != 0.0 || doygunluk != 0.0 || parlaklik != 0.0

    companion object {
        const val COK = 8
    }
}

/**
 * Bir fotoğrafın ayarı; masaüstünün .duzen.json dosyasıyla aynı biçim. Değişmez: her değişiklik yeni bir Ayar verir,
 * arka planda çizilen ayar elde değişmesin. Telefonun tanımadığı alanlar (maskeler, lekeler, LUT...) [diger]'de aynen taşınır.
 */
class Ayar private constructor(
    private val deger: Map<String, Double>, val egri: Map<String, List<Pair<Double, Double>>>, val kirp: Kirp, private val diger: JSONObject,
) {
    operator fun get(ad: String) = deger[ad] ?: 0.0

    fun ile(ad: String, v: Double) = Ayar(deger + (ad to v), egri, kirp, diger)
    fun ile(yeni: Map<String, Double>) = Ayar(deger + yeni, egri, kirp, diger)
    fun ile(k: Kirp) = Ayar(deger, egri, k, diger)
    fun ile(kanal: String, noktalar: List<Pair<Double, Double>>) = Ayar(deger, egri + (kanal to noktalar), kirp, diger)

    fun egriyle(e: Map<String, List<Pair<Double, Double>>>) = Ayar(deger, e, kirp, diger)

    val renkler: List<NoktaRenk> by lazy {
        val r = diger.optJSONArray("renkler") ?: JSONArray()
        (0 until min(r.length(), NoktaRenk.COK)).mapNotNull { i ->
            val o = r.optJSONObject(i)
            val k = o?.optJSONArray("renk")?.takeIf { it.length() == 3 } ?: return@mapNotNull null
            NoktaRenk(List(3) { sayi(k.opt(it), 0.0, 1.0) }, sayi(o.opt("ton"), -180.0, 180.0), sayi(o.opt("doygunluk"), -100.0, 100.0),
                sayi(o.opt("parlaklik"), -100.0, 100.0), if (o.opt("yayilim") is Number) sayi(o.opt("yayilim"), 0.0, 100.0) else 30.0)
        }
    }

    fun renklerle(r: List<NoktaRenk>) = Ayar(deger, egri, kirp, JSONObject(diger.toString()).put("renkler", JSONArray(r.map {
        JSONObject().put("renk", JSONArray(it.renk)).put("ton", it.ton).put("doygunluk", it.doygunluk).put("parlaklik", it.parlaklik).put("yayilim", it.yayilim)
    })))

    val maskeler: List<Maske> by lazy { Maske.oku(diger.optJSONArray("maskeler")) }
    val lekeler: List<Leke> by lazy { Leke.oku(diger.optJSONArray("lekeler")) }

    fun maskelerle(m: List<Maske>) = Ayar(deger, egri, kirp, JSONObject(diger.toString()).put("maskeler", JSONArray(m.map { it.json() })))
    fun lekelerle(l: List<Leke>) = Ayar(deger, egri, kirp, JSONObject(diger.toString()).put("lekeler", JSONArray(l.map { it.json() })))

    // ---------- yıldız ve kopyalar ----------

    val yildiz get() = (diger.opt("yildiz") as? Number)?.toInt()?.coerceIn(0, 5) ?: 0
    fun yildizla(n: Int) = koy("yildiz", n.coerceIn(0, 5))

    /** 1 seçildi, -1 reddedildi */
    val bayrak get() = (diger.opt("bayrak") as? Number)?.toInt()?.coerceIn(-1, 1) ?: 0
    fun bayrakla(n: Int) = koy("bayrak", n.coerceIn(-1, 1))

    /** 0 yok; kırmızı, sarı, yeşil, mavi, mor */
    val etiket get() = (diger.opt("renk_etiketi") as? Number)?.toInt()?.coerceIn(0, 5) ?: 0
    fun etiketle(n: Int) = koy("renk_etiketi", n.coerceIn(0, 5))

    /** LUT dosyasının adı; masaüstündeki gibi yalnız ad, yol değil. */
    val lut: String? get() = (diger.opt("lut") as? String)?.takeIf { it.endsWith(".cube") && it.none { h -> h in "/\\:" } }
    fun lutla(ad: String?) = koy("lut", ad ?: JSONObject.NULL)

    private fun koy(ad: String, v: Any) = Ayar(deger, egri, kirp, JSONObject(diger.toString()).put(ad, v))

    /** Görüntüyü değiştiren bir ayar var mı? */
    val duzenli get() = gorunum().let { g -> Katalog.tanimlar.keys.any { this[it] != 0.0 } || degisik(listOf("egri", "renkler", "maskeler", "lekeler", "kirp")) || !g.isNull("lut") }

    /** Kopyanın sakladığı: yıldız, etiket gibi künye dışındaki her şey (masaüstündeki _gorunum). */
    private fun gorunum() = json().also { d -> KUNYE.forEach { d.remove(it) } }

    val kopyaSirasi get() = (diger.opt("kopya") as? Number)?.toInt()?.coerceIn(0, max(0, (diger.optJSONArray("kopyalar")?.length() ?: 1) - 1)) ?: 0
    val kopyaAdlari: List<String> get() = kopyalar().map { it.first }

    /** Bütün kopyalar, açık olanın güncel ayarıyla. Kopya yoksa boş. */
    private fun kopyalar(): List<Pair<String, JSONObject>> {
        val l = diger.optJSONArray("kopyalar") ?: return emptyList()
        return List(l.length()) { i ->
            val o = l.optJSONObject(i) ?: JSONObject()
            o.optString("ad", "Kopya ${i + 1}") to if (i == kopyaSirasi) gorunum() else o.optJSONObject("ayar") ?: JSONObject()
        }
    }

    private fun kopyala(l: List<Pair<String, JSONObject>>, acik: Int): Ayar {
        val d = json()
        if (l.isNotEmpty()) {
            (d.keys().asSequence().toList() - KUNYE.toSet()).forEach { d.remove(it) }
            val a = l[acik].second
            for (k in a.keys()) d.put(k, a.get(k))
        }
        d.put("kopyalar", if (l.size > 1) JSONArray(l.map { (ad, a) -> JSONObject().put("ad", ad).put("ayar", a) }) else JSONArray())
        return oku(JSONObject(d.put("kopya", if (l.size > 1) acik else 0).toString()))
    }

    /** Şimdiki hâlin kopyasını ekleyip açar; ilkinde bugünkü hâl "Asıl" olarak kalır. Yer kalmadıysa null. */
    fun yeniKopya(): Ayar? {
        val l = kopyalar().ifEmpty { listOf("Asıl" to gorunum()) }
        if (l.size >= KOPYA_COK) return null
        val ad = (1..KOPYA_COK).map { "Kopya $it" }.first { a -> l.none { it.first == a } }
        return kopyala(l + (ad to gorunum()), l.size)
    }

    fun kopyayaGec(i: Int) = kopyala(kopyalar(), i)

    /** Açık olan silinirse bir öncekine geçer; tek kopya kalınca liste boşalır. */
    fun kopyaSil(i: Int): Ayar {
        val p = if (i == kopyaSirasi) kopyayaGec(if (i > 0) i - 1 else 1) else this
        val acik = p.kopyaSirasi
        return p.kopyala(p.kopyalar().filterIndexed { n, _ -> n != i }, if (acik > i) acik - 1 else acik)
    }

    /** Yalnız verilen ayarlar [h]'den alınır; "egri", "renkler" ve "kirp" de olur. */
    fun al(h: Ayar, adlar: Collection<String>): Ayar {
        val y = Ayar(deger + adlar.filter { it in Katalog.tanimlar }.associateWith { h[it] }, if ("egri" in adlar) h.egri else egri, if ("kirp" in adlar) h.kirp else kirp, diger)
            .let { if ("lut" in adlar) it.lutla(h.lut) else it }.let { if ("renkler" in adlar) it.renklerle(h.renkler) else it }.let { if ("maskeler" in adlar) it.maskelerle(h.maskeler) else it }
        return if ("lekeler" in adlar) y.lekelerle(h.lekeler) else y
    }

    /** Verilen ayarlardan biri bile değişmiş mi? */
    fun degisik(adlar: Collection<String>) = adlar.any {
        when (it) {
            "egri" -> !egri.values.all(::duzMu)
            "renkler" -> renkler.isNotEmpty()
            "maskeler" -> maskeler.isNotEmpty()
            "lekeler" -> lekeler.isNotEmpty()
            "kirp" -> kirp != Kirp()
            "lut" -> lut != null
            else -> this[it] != 0.0
        }
    }

    override fun equals(other: Any?) = other is Ayar && deger == other.deger && egri == other.egri && kirp == other.kirp &&
        diger.toString() == other.diger.toString()

    override fun hashCode() = 31 * deger.hashCode() + kirp.hashCode()

    /** Hazır ayarı uygular: yalnız fotoğrafa ait olanlar (kırpma, maske, yıldız...) yerinde kalır. guc: 0..1 */
    fun hazirUygula(h: Ayar, guc: Double = 1.0): Ayar {
        val d = h.hafiflet(guc)
        val yeni = JSONObject(d.diger.toString())
        for (k in Katalog.yerel) {
            yeni.remove(k)
            if (diger.has(k)) yeni.put(k, diger.get(k))
        }
        return Ayar(d.deger, d.egri, kirp, yeni)
    }

    /** Renk açısı aynı kalır, yoksa renk değişirdi. */
    private fun hafiflet(g: Double): Ayar {
        if (g >= 1) return this
        val y = JSONObject(diger.toString())
        y.optJSONArray("renkler")?.let { r ->
            for (i in 0 until r.length()) for (k in listOf("ton", "doygunluk", "parlaklik")) r.optJSONObject(i)?.let { it.put(k, it.optDouble(k, 0.0) * g) }
        }
        return Ayar(
            deger.mapValues { (k, v) -> if (k.startsWith("rb_") && k.endsWith("_t")) v else v * g },
            egri.mapValues { (_, e) -> e.map { (a, b) -> a to a + (b - a) * g } }, kirp, y,
        )
    }

    /** Hazır ayar ve tarif için: yalnız fotoğrafa ait olanlar atılır. */
    fun tarif(): JSONObject = json().also { d -> Katalog.yerel.forEach { d.remove(it) } }

    /** Ekrandaki sonucu değiştirdiği hâlde telefonun gösteremediği ayarların adları. */
    fun gosterilmeyen(): List<String> = buildList {
        if (!diger.isNull("cekim_isigi")) add("Çekim ışığı")
        if (this@Ayar["lut_guc"] != 0.0 && lut?.let { Lut.bul(it) == null } == true) add("LUT")
    }

    fun json(): JSONObject {
        val d = JSONObject(diger.toString())
        for (k in Katalog.tanimlar.keys) d.put(k, this[k])
        d.put("egri", JSONObject().also { e -> for (k in KANALLAR) e.put(k, JSONArray(egri.getValue(k).map { JSONArray(listOf(it.first, it.second)) })) })
        d.put("kirp", JSONObject().put("don", kirp.don).put("yatay", kirp.yatay).put("dikey", kirp.dikey).put("aci", kirp.aci)
            .put("dikey_p", kirp.dikeyP).put("yatay_p", kirp.yatayP).put("kutu", JSONArray(kirp.kutu)))
        return d
    }

    companion object {
        val KANALLAR = listOf("rgb", "r", "g", "b")
        private val DUZ = listOf(0.0 to 0.0, 1.0 to 1.0)
        val BOS get() = oku(JSONObject())

        private fun sayi(v: Any?, az: Double, cok: Double): Double {
            val x = (v as? Number)?.toDouble() ?: return 0.0
            return if (x.isFinite()) x.coerceIn(az, cok) else 0.0
        }

        internal fun egriOku(e: JSONObject?) = KANALLAR.associateWith { k ->
            val n = e?.optJSONArray(k)
            val nokta = sortedMapOf<Double, Double>()
            for (i in 0 until (n?.length() ?: 0)) n!!.optJSONArray(i)?.takeIf { it.length() == 2 }?.let {
                nokta[Math.round(sayi(it.opt(0), 0.0, 1.0) * 1e4) / 1e4] = sayi(it.opt(1), 0.0, 1.0)
            }
            if (nokta.size >= 2) nokta.toList() else DUZ
        }

        /** Dosyadan gelen ayarı bilinen aralıklara indirger (masaüstündeki temizle). */
        fun oku(d: JSONObject): Ayar {
            val diger = JSONObject(d.toString())
            val deger = Katalog.tanimlar.mapValues { (k, t) -> sayi(diger.remove(k), t.az, t.cok) }
            val e = diger.remove("egri") as? JSONObject
            val egri = egriOku(e)
            val k = diger.remove("kirp") as? JSONObject ?: JSONObject()
            val kutu = k.optJSONArray("kutu")?.takeIf { it.length() == 4 }?.let { a -> List(4) { sayi(a.opt(it), 0.0, 1.0) } }
            val kirp = Kirp(
                sayi(k.opt("don"), 0.0, 3.0).toInt(), k.opt("yatay") == true, k.opt("dikey") == true, sayi(k.opt("aci"), -45.0, 45.0),
                sayi(k.opt("dikey_p"), -100.0, 100.0), sayi(k.opt("yatay_p"), -100.0, 100.0),
                kutu?.takeIf { it[2] - it[0] > 0.01 && it[3] - it[1] > 0.01 } ?: Kirp.TAM,
            )
            return Ayar(deger, egri, kirp, diger)
        }

        private const val KOPYA_COK = 12
        private val KUNYE = listOf("yildiz", "bayrak", "renk_etiketi", "etiket", "baslik", "not", "kopyalar", "kopya")

        fun duzMu(e: List<Pair<Double, Double>>) = e.size == 2 && e[0] == DUZ[0] && e[1] == DUZ[1]
    }
}
