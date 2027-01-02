// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.content.res.ColorStateList
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import tayf.cekirdek.Ayar
import tayf.cekirdek.Bul
import tayf.cekirdek.Katalog
import tayf.cekirdek.Maske
import tayf.cekirdek.Tanim
import tayf.cekirdek.Vurus
import tayf.mobil.R
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.T
import tayf.mobil.ortak.adSor
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.karoMenu
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak

/** Maskeler: fotoğrafın yalnız bir yerine ayar. Üstte maskeler, altında seçili maskenin yeri ve ayarları. */
internal class MaskeBolumu(private val e: AyzitEkran) {
    private var sira = 0          // seçili maske
    private var parca = 0         // içinde seçili parça
    private var sayfa = YER
    private var boy = 40.0        // fırça
    private var yumusak = 50.0
    private var siliyor = false
    private var goster = true     // kırmızı gösterim

    fun sakla(s: Bundle) = s.putIntArray("maske", intArrayOf(sira, parca, sayfa))
    fun yukle(s: Bundle) = s.getIntArray("maske")?.let { (a, b, d) ->
        sira = a
        parca = b
        sayfa = d
    }

    private val gruplar get() = Maske.gruplar(e.p.maskeler)
    private val grup get() = gruplar.let { it.getOrNull(sira.coerceIn(0, maxOf(0, it.size - 1))) }
    private val secili get() = grup?.let { it[parca.coerceIn(it.indices)] }

    /** Maskenin yeri değiştiriliyor; ayar sayfalarında fotoğraf serbesttir. */
    val yerde get() = sayfa == YER && grup != null

    /** Fotoğrafın üstünde kırmızı gösterilecek maske. */
    val gosterilen get() = grup?.takeIf { goster && sayfa == YER }

    fun arac(t: Tuval): Tuval.Arac = MaskeAraci(t, e::cevirici, { secili }, { MaskeAraci.Firca(t.dp((4 + boy * 0.6).toFloat()), siliyor) },
        { m, s -> yaz(s) { m } },
        { n, r -> yaz(false) { it.copy(vuruslar = it.vuruslar + Vurus(n, r.coerceIn(0.001, 1.0), yumusak / 100, siliyor)) } })

    // ---------- değiştirme ----------

    private fun gruplariYaz(g: List<List<Maske>>, suruyor: Boolean = false) = e.degistir(e.p.maskelerle(g.flatten()), suruyor)

    private fun grubuYaz(suruyor: Boolean = false, f: (List<Maske>) -> List<Maske>) {
        val s = sira.coerceIn(0, maxOf(0, gruplar.size - 1))
        gruplariYaz(gruplar.mapIndexed { i, g -> if (i == s) f(g) else g }, suruyor)
    }

    /** Seçili parçayı değiştirir. */
    private fun yaz(suruyor: Boolean, f: (Maske) -> Maske) = grubuYaz(suruyor) { g ->
        val n = parca.coerceIn(g.indices)
        g.mapIndexed { i, m -> if (i == n) f(m) else m }
    }

    /** Ayarlar hep asıl maskede durur. */
    private fun ayarYaz(y: Map<String, Double>, suruyor: Boolean) = grubuYaz(suruyor) { g -> listOf(g[0].copy(ayar = g[0].ayar + y)) + g.drop(1) }

    private fun yeniMaske(birles: String) = e.karoMenu(when (birles) {
        "ekle" -> c("Maskeye ekle")
        "cikar" -> c("Maskeden çıkar")
        "kesis" -> c("Yalnız kesiştiği yer")
        else -> c("Yeni maske")
    }, (if (birles.isEmpty()) YENILER else BULUNAN + TURLER).map { (tur, ad) -> Satir(ad(), simge(tur)) { ekle(tur, birles) } })

    private fun yeniGrup(g: List<Maske>) {
        sira = gruplar.size
        parca = 0
        gruplariYaz(gruplar + listOf(g))
    }

    private fun ekle(tur: String, birles: String) {
        when (tur) {
            "kisi" -> return yerSor(c("Kişi"), Bul.KISI.keys, birles)
            "manzara" -> return yerSor(c("Manzara"), Bul.MANZARA.keys - GOK, birles)
            "gokyuzu" -> return bul(GOK, birles)
        }
        if (tur == "minyatur") {
            yeniGrup(e.minyatur())
            sayfa = 3  // bulanıklığın çubuğu
            return e.panelKur()
        }
        val cev = e.cevirici()
        val t = e.tuval
        val (x, y) = t.ortasi
        val u = minOf(t.gorunenYer.height(), t.gorunenYer.width()) * 0.22f
        var m = Maske.yeni(tur, cev.fotografa(x, y)).copy(a = cev.fotografa(x, y - u), b = cev.fotografa(x, y + u), birles = birles)
        if (tur == "dairesel") m = m.copy(rx = (u * cev.piksel).coerceIn(0.005, 5.0), ry = (u * cev.piksel).coerceIn(0.005, 5.0))
        siliyor = false
        koy(m, birles)
        when (tur) {
            "firca" -> e.bildir(c("Fotoğrafta istediğin yeri boya. İki parmakla yakınlaşırsın."))
            "renk" -> renkSec()
        }
    }

    private fun yerSor(baslik: String, yerler: Collection<String>, birles: String) = e.menu(baslik, yerler.map { ad -> Satir(c(ad), simge(if (ad in Bul.KISI) "kisi" else "manzara")) { bul(ad, birles) } })

    private fun bul(yer: String, birles: String) = e.bul(yer) { m -> koy(m.copy(birles = birles), birles) }

    private fun koy(m: Maske, birles: String) {
        sayfa = YER
        goster = true
        if (birles.isEmpty() || grup == null) {
            yeniGrup(listOf(m.copy(birles = "")))
        } else {
            parca = grup!!.size
            grubuYaz { it + m }
        }
        e.panelKur()
    }

    private fun renkSec() {
        e.damlalikAc(c("Fotoğrafta maskelemek istediğin renge dokun.")) { r ->
            yaz(false) { it.copy(renk = r) }
            e.damlalikBirak()
        }
        e.panelKur()
    }

    private fun sil() {
        val s = sira.coerceIn(0, gruplar.size - 1)
        gruplariYaz(gruplar.filterIndexed { i, _ -> i != s })
        sira = maxOf(0, s - 1)
        parca = 0
        e.panelKur()
    }

    private fun parcaSil() {
        val n = parca
        grubuYaz { it.filterIndexed { i, _ -> i != n } }
        parca = 0
        e.panelKur()
    }

    private fun menu() {
        val g = grup ?: return
        e.menu(
            ad(g, sira),
            listOf(
                Satir(c("Adını değiştir..."), R.drawable.s_yazi) {
                    e.adSor(c("Maskenin adı"), ad(g, sira)) { ad ->
                        grubuYaz { x -> listOf(x[0].copy(ad = ad)) + x.drop(1) }
                        e.panelKur()
                    }
                },
                Satir(c("Çoğalt"), R.drawable.s_kopyala) {
                    val s = sira.coerceIn(0, gruplar.size - 1)
                    gruplariYaz(gruplar.take(s + 1) + listOf(g) + gruplar.drop(s + 1))
                    sira = s + 1
                    e.panelKur()
                },
                Satir(c("Tersini ayrı maske yap"), R.drawable.s_ters) {  // dışarıda kalan yeri kaplar, ayarsız başlar
                    val t = Maske.tersi(g)
                    yeniGrup(listOf(t[0].copy(ad = c("%s tersi").format(ad(g, sira)).take(40), ayar = emptyMap(), egri = null)) + t.drop(1))
                    sayfa = YER
                    goster = true
                    e.panelKur()
                },
                Satir(if (g[0].gizli) c("Maskeyi aç") else c("Maskeyi kapat"), R.drawable.s_goz) {
                    grubuYaz { x -> listOf(x[0].copy(gizli = !x[0].gizli)) + x.drop(1) }
                    e.panelKur()
                },
            ),
            listOfNotNull(
                Satir(c("Seçili parçayı sil"), R.drawable.s_sil, tehlike = true) { parcaSil() }.takeIf { parca > 0 && g.size > 1 },
                Satir(c("Maskeyi sil"), R.drawable.s_sil, tehlike = true) { sil() },
            ),
            hizli = listOf(
                Satir(c("Ekle"), R.drawable.s_yeni) { yeniMaske("ekle") },
                Satir(c("Çıkar"), R.drawable.s_eksi) { yeniMaske("cikar") },
                Satir(c("Kesiştir"), R.drawable.s_kesistir) { yeniMaske("kesis") },
            ),
        )
    }

    // ---------- panel ----------

    private fun turAdi(m: Maske) = TURLER.firstOrNull { it.first == m.tur }?.second?.invoke() ?: m.ad?.let { c(it) } ?: c("Seçim")
    private fun ad(g: List<Maske>, i: Int) = g[0].ad?.let { c(it) } ?: "${turAdi(g[0])} ${i + 1}"

    fun panel(): View = e.dizi(true) {
        val hepsi = gruplar
        sira = sira.coerceIn(0, maxOf(0, hepsi.size - 1))
        parca = parca.coerceIn(0, maxOf(0, (grup?.size ?: 1) - 1))
        if (hepsi.isEmpty()) {
            addView(e.yazi(c("Maske, ayarı fotoğrafın yalnız bir yerine uygular."), 13.5f, T.YAZI2), yer(DOLU, SARMA).bosluk(dp(16), 0, dp(16), dp(8)))
            YENILER.chunked(3).forEach { l ->
                addView(e.dizi(false) {
                    setPadding(dp(12), 0, dp(4), 0)
                    for (i in 0..2) addView(l.getOrNull(i)?.let { (tur, ad) -> karo(tur, ad()) { ekle(tur, "") } } ?: View(context), yer(0, dp(74), 1f).bosluk(sag = dp(8), alt = dp(8)))
                })
            }
            return@dizi
        }
        addView(e.dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            addView(HorizontalScrollView(context).apply {
                isHorizontalScrollBarEnabled = false
                clipToPadding = false
                setPadding(dp(12), 0, dp(4), 0)
                addView(e.dizi(false) {
                    gravity = Gravity.CENTER_VERTICAL
                    hepsi.forEachIndexed { i, g ->
                        addView(cip(g, i), yer(SARMA, dp(36)).bosluk(sag = dp(6)))
                    }
                    addView(e.simgeDugme(R.drawable.s_yeni, c("Yeni maske")) { yeniMaske("") })
                })
                val s = sira
                post { ((getChildAt(0) as LinearLayout).getChildAt(s) as View?)?.let { scrollTo(it.left - dp(40), 0) } }
            }, yer(0, SARMA, 1f))
            addView(e.simgeDugme(R.drawable.s_diger, c("Maske menüsü")) { menu() })
        }, yer(DOLU, dp(44)))
        addView(Secmeli(context, SAYFALAR.map { it() }, sayfa) {
            sayfa = it
            e.panelKur()
        })
        addView(when (sayfa) {
            YER -> yerPanel()
            EGRI -> e.egriGovde((grup!![0].egri ?: Ayar.BOS.egri), null) { k, n, s ->
                grubuYaz(s) { g ->
                    val y = (g[0].egri ?: Ayar.BOS.egri) + (k to n)
                    listOf(g[0].copy(egri = y.takeIf { x -> !x.values.all(Ayar::duzMu) })) + g.drop(1)
                }
            }
            BOYA -> e.tekerler(Katalog.maskeRenk, { grup!![0].ayar[it] ?: 0.0 }, ::ayarYaz)
            else -> e.kaydirmali { AYARLAR.getValue(sayfa).forEach { ad -> cubuk(Katalog.maske.first { it.ad == ad }) } }
        }, yer(DOLU, 0, 1f))
    }

    private fun karo(tur: String, ad: String, tik: () -> Unit) = e.dizi(true) {
        gravity = Gravity.CENTER
        background = e.dalga(e.yuvarlak(T.DUGME, 10f, T.CIZGI), 10f)
        addView(ImageView(context).apply {
            setImageResource(simge(tur))
            imageTintList = ColorStateList.valueOf(T.YAZI)
        }, yer(dp(22), dp(22)))
        addView(e.yazi(ad, 12f, T.YAZI2).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(6)))
        contentDescription = ad
        dugmeOl(tik)
    }

    private fun sec(ad: String, secili: Boolean, simge: Int, tik: () -> Unit) = e.sec(ad, secili, simge, tik)

    private fun cip(g: List<Maske>, i: Int) = sec(ad(g, i), i == sira, simge(g[0].tur)) {
        sira = i
        parca = 0
        e.panelKur()
    }.apply {
        if (g[0].gizli) alpha = 0.45f
    }

    private fun LinearLayout.cubuk(t: Tanim) = addView(Kaydirici(context, c(t.etiket), t.az, t.cok, t.adim, 0.0, renkler(t.ad)) { v, s -> ayarYaz(mapOf(t.ad to v), s) }
        .apply { deger = grup!![0].ayar[t.ad] ?: 0.0 }, yer(DOLU, SARMA))

    private fun renkler(ad: String) = when (ad) {
        "sicaklik", "ton" -> e.renkSeridi(ad)
        "ton_kay" -> IntArray(13) { e.ton(it * 30f - 180) }
        else -> null
    }

    private fun yerPanel() = e.kaydirmali {
        val g = grup!!
        val m = secili!!
        if (g.size > 1) addView(Secmeli(context, g.map { ISARET.getValue(it.birles) + turAdi(it) }, parca) {
            parca = it
            e.panelKur()
        })
        val d = ArrayList<View>()
        if (m.tur == "firca") {
            d += sec(c("Boya"), !siliyor, R.drawable.s_firca) { siliyor = false; e.panelKur() }
            d += sec(c("Silgi"), siliyor, R.drawable.s_silgi) { siliyor = true; e.panelKur() }
        }
        if (m.tur == "renk") d += sec(c("Renk seç"), e.damlalikAcik, R.drawable.s_damlalik) { if (e.damlalikAcik) e.damlalikBirak() else renkSec() }
        d += sec(c("Ters çevir"), m.ters, R.drawable.s_ters) {
            yaz(false) { it.copy(ters = !it.ters) }
            e.panelKur()
        }
        d += sec(c("Göster"), goster, R.drawable.s_goz) {
            goster = !goster
            e.ortuYenile()
            e.panelKur()
        }
        addView(e.dugmeler(*d.toTypedArray()))
        fun cubuk(ad: String, v: Double, ilk: Double, az: Double = 0.0, yaz: (Double, Boolean) -> Unit) =
            addView(Kaydirici(context, ad, az, 100.0, 1.0, ilk, null, yaz).apply { deger = v }, yer(DOLU, SARMA))
        when (m.tur) {
            "firca" -> {
                cubuk(c("Boyut"), boy, 40.0, 1.0) { v, _ -> boy = v }
                cubuk(c("Yumuşaklık"), yumusak, 50.0) { v, _ -> yumusak = v }
            }
            "dairesel" -> cubuk(c("Yumuşaklık"), m.yumusak * 100, 60.0) { v, s -> yaz(s) { it.copy(yumusak = v / 100) } }
            "renk" -> cubuk(c("Yayılım"), m.tolerans * 100, 30.0) { v, s -> yaz(s) { it.copy(tolerans = v / 100) } }
        }
        if (m.alt != null) {
            cubuk(c("En az"), m.alt!! * 100, 60.0) { v, s -> yaz(s) { it.copy(alt = v / 100, ust = maxOf(it.ust, v / 100)) } }
            cubuk(c("En çok"), m.ust * 100, 100.0) { v, s -> yaz(s) { it.copy(ust = v / 100, alt = minOf(it.alt!!, v / 100)) } }
            cubuk(c("Yumuşaklık"), m.yumusak * 100, 40.0) { v, s -> yaz(s) { it.copy(yumusak = v / 100) } }
        }
        cubuk(c("Maskenin gücü"), g[0].guc * 100, 100.0) { v, s -> grubuYaz(s) { x -> listOf(x[0].copy(guc = v / 100)) + x.drop(1) } }
    }

    private companion object {
        const val YER = 0
        const val EGRI = 5
        const val BOYA = 6
        val SAYFALAR = listOf({ c("Yeri") }, { c("Işık") }, { c("Renk") }, { c("Efekt") }, { c("Detay") }, { c("Ton eğrisi") }, { c("Renklendirme") })
        val AYARLAR = mapOf(
            1 to listOf("pozlama", "kontrast", "parlak", "golge", "beyaz", "siyah"), 2 to listOf("sicaklik", "ton", "canlilik", "doygunluk", "ton_kay"),
            3 to listOf("doku", "netlik", "sis", "bulanik"), 4 to listOf("keskinlik", "gren_azalt"),
        )
        const val GOK = "Gökyüzü"
        val BULUNAN = listOf<Pair<String, () -> String>>("kisi" to { c("Kişi") }, "gokyuzu" to { c("Gökyüzü") }, "manzara" to { c("Manzara") })
        val TURLER = listOf<Pair<String, () -> String>>("firca" to { c("Fırça") }, "dogrusal" to { c("Doğrusal") }, "dairesel" to { c("Dairesel") }, "renk" to { c("Renk aralığı") }, "parlaklik" to { c("Parlaklık aralığı") })
        val YENILER = BULUNAN + TURLER + ("minyatur" to { c("Minyatür") })
        val ISARET = mapOf("" to "", "ekle" to "+ ", "cikar" to "− ", "kesis" to "∩ ")
        fun simge(tur: String) = when (tur) {
            "firca" -> R.drawable.s_firca
            "dogrusal" -> R.drawable.s_dogrusal
            "dairesel" -> R.drawable.s_elips
            "renk" -> R.drawable.s_damlalik
            "parlaklik" -> R.drawable.s_parlaklik
            "kisi" -> R.drawable.s_kisi
            "gokyuzu" -> R.drawable.s_gokyuzu
            "manzara" -> R.drawable.s_manzara
            "minyatur" -> R.drawable.s_minyatur
            else -> R.drawable.s_maske
        }
    }
}
