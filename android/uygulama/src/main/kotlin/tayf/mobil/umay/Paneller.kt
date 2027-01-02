// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import ai.onnxruntime.OrtException
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.RectF
import android.view.Gravity
import android.view.View
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import tayf.cekirdek.Ayar
import tayf.cekirdek.Bul
import tayf.cekirdek.Duzlem
import tayf.cekirdek.Isle
import tayf.cekirdek.Katalog
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.Efekt
import tayf.cekirdek.umay.Katman
import tayf.cekirdek.umay.Zemin
import tayf.mobil.R
import tayf.mobil.ayzit.Ilerleme
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.BitmapKaynak
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.T
import tayf.mobil.ortak.Zeka
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.karo
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Umay'ın araç panelleri: seçili katmanın ayarları, zemin, çıkartmalar ve katman listesi. */
internal class Paneller(private val e: UmayEkran) {
    private val kucukIs = Executors.newSingleThreadExecutor()
    private val renkler get() = Cizer.malzeme.renkler
    private var ogeTuru = 2  // Çıkartmalar
    private var tolerans = 30.0
    private var renkYeri = 0
    private var kenarYeri = 0

    fun kapat() {
        kucukIs.shutdownNow()
    }

    fun kur(p: String, L: LinearLayout) {
        val k = e.secili
        when (p) {
            UmayEkran.OGE -> L.ogeler()
            UmayEkran.ZEMIN -> L.zemin()
            else -> if (k != null) when (p) {
                UmayEkran.ARKA -> L.arka(k)
                UmayEkran.FILTRE -> L.filtre(k)
                UmayEkran.EFEKT -> L.efekt(k)
                UmayEkran.AYAR -> L.ayar(k)
                UmayEkran.KIRP -> L.kirp(k)
                UmayEkran.CERCEVE -> L.cerceve(k)
                UmayEkran.KENAR -> L.kenar(k)
                UmayEkran.KARISIM -> L.karisim(k)
                UmayEkran.STIL -> L.stil(k)
                UmayEkran.TIP -> L.tip(k)
                UmayEkran.RENK -> L.renk(k)
                UmayEkran.BICIM -> L.bicim(k)
            }
        }
    }

    // ---------- ortak ----------

    private fun LinearLayout.surgu(ad: String, az: Double, cok: Double, adim: Double, ilk: Double, simdi: Double, f: (Double, Boolean) -> Unit) =
        addView(Kaydirici(e, ad, az, cok, adim, ilk, degisti = f).apply { deger = simdi }, yer(DOLU, SARMA))

    /** Filtre ve ayar sürüklenirken küçük resimle hesaplanır, parmak kalkınca tamı. */
    private fun hizliDegis(suruyor: Boolean, f: (Katman) -> Katman) {
        e.resimler.hizli = suruyor
        e.degis(suruyor, f)
        e.tuval.invalidate()
    }

    /** Küçük resmi arka planda hazırlar. */
    private fun ImageView.hazirla(f: () -> Bitmap?) = try {
        kucukIs.execute {
            val b = try {
                f()
            } catch (h: OutOfMemoryError) {
                null
            }
            if (b != null) post { setImageBitmap(b) }
        }
    } catch (h: RejectedExecutionException) {
        Unit  // ekran kapanıyor
    }

    private fun LinearLayout.dugmeler(vararg d: View) = addView(e.serit {
        d.forEachIndexed { i, v -> addView(v, yer(SARMA, dp(40)).bosluk(sol = if (i > 0) dp(8) else 0)) }
    }, yer(DOLU, SARMA).bosluk(ust = dp(4), alt = dp(4)))

    private fun LinearLayout.bolmeli(adlar: List<String>, secili: Int, f: (Int) -> Unit) = addView(Bolmeli(e, adlar, secili, secildi = f), yer(DOLU, SARMA).bosluk(sol = dp(12), ust = dp(4), sag = dp(12), alt = dp(4)))

    // ---------- çıkartmalar ve zemin ----------

    private fun LinearLayout.ogeler() {
        val L = Cizer.malzeme.ogeler
        val kutu = ScrollView(e).apply { isVerticalScrollBarEnabled = false }
        fun goster(n: Int) {
            ogeTuru = n
            kutu.removeAllViews()
            kutu.scrollTo(0, 0)
            kutu.addView(e.ogeIzgarasi(L[n].second, (e.resources.configuration.screenWidthDp / 72).coerceIn(4, 12)) { e.ogeKoy(it) })
        }
        addView(Secmeli(e, L.map { c(it.first) }, ogeTuru) { goster(it) })
        addView(kutu, yer(DOLU, dp(236)))
        goster(ogeTuru)
    }

    private fun LinearLayout.zemin() {
        val z = e.b.zemin
        dugmeler(
            e.dugme(c("Fotoğraf koy"), simge = R.drawable.s_resim) { e.fotoSec("zemin") },
            e.dugme(c("Bulanık fotoğraf"), simge = R.drawable.s_noktalar) { bulanikZemin() },
        )
        addView(RenkSatiri(e, renkler, if (z.renk2.isEmpty()) z.renk else "#ffffff", c("Saydam")) {
            e.zeminYaz(Zemin(it))
            e.panelKur()
        })
        addView(e.serit(10) {
            for ((a, b) in Cizer.malzeme.gecisler) addView(e.nokta(a, z.renk == a && z.renk2 == b, b, c("Geçiş")) {
                e.zeminYaz(Zemin(a, b, z.aci))
                e.panelKur()
            })
        })
        if (z.renk2.isNotEmpty()) surgu(c("Geçişin yönü"), 0.0, 360.0, 1.0, 45.0, z.aci) { v, s -> e.zeminYaz(z.copy(aci = v), s) }
    }

    /** Sayfadaki en büyük fotoğrafın bulanık hâli arkayı doldurur. */
    private fun bulanikZemin() {
        val b = e.b
        val k = b.katmanlar.filter { it.resim.isNotEmpty() && !it.gizli }.maxByOrNull { it.en * it.boy } ?: return e.bildir(c("Önce sayfaya bir fotoğraf koy."))
        val y = Katman(0, Katman.FOTO, b.en / 2.0, b.boy / 2.0, b.en + 2.0, b.boy + 2.0, ad = "Fotoğraf", kilit = true, resim = k.resim, filtre = k.filtre, filtreGuc = k.filtreGuc, ayar = k.ayar, efekt = Efekt.BULANIK, efektGuc = 60.0)
        e.adim(b.ekle(y, 0), 0)
    }

    // ---------- arka plan silme ----------

    private fun LinearLayout.arka(k: Katman) {
        when (e.tuval.kip) {
            Tuval.Kip.FIRCA -> firca()
            Tuval.Kip.RENK -> {
                addView(e.yazi(c("Silinecek renge dokun."), 13.5f, T.YAZI2).apply { gravity = Gravity.CENTER }, yer(DOLU, SARMA).bosluk(ust = dp(6)))
                surgu(c("Hassaslık"), 2.0, 100.0, 1.0, 30.0, tolerans) { v, _ -> tolerans = v }
                bitti()
            }
            else -> addView(e.serit {
                fun is_(ad: String, simge: Int, tik: () -> Unit) = addView(e.karo(Satir(ad, simge, tik = tik)) {}, yer(dp(96), dp(84)).bosluk(sag = dp(8)))
                is_(c("Kişiyi ayır"), R.drawable.s_kisi) { kisiyiAyir(k) { m -> maskele(k.id, m) } }
                is_(c("Düz zemini sil"), R.drawable.s_degnek) { duzSil(k) }
                is_(c("Renge dokun"), R.drawable.s_damlalik) { kipeGec(Tuval.Kip.RENK) }
                is_(c("Fırçayla düzelt"), R.drawable.s_firca) { kipeGec(Tuval.Kip.FIRCA) }
                is_(c("Arkayı bulanıklaştır"), R.drawable.s_noktalar) { arkayiBulaniklastir(k) }
                if (k.maske.isNotEmpty()) {
                    is_(c("Tersine çevir"), R.drawable.s_ters) {
                        e.arkada(OLMADI) {
                            val m = e.depo.maskeOku(e.id, k.maske)
                            val ad = m?.let { d -> e.depo.maskeYaz(e.id, Duzlem(d.en, d.boy, FloatArray(d.v.size) { 1 - d.v[it] })) };
                            { if (ad != null) maskele(k.id, ad) }
                        }
                    }
                    is_(c("Arka planı geri getir"), R.drawable.s_sifirla) { maskele(k.id, "") }
                }
            }, yer(DOLU, SARMA).bosluk(ust = dp(4), alt = dp(4)))
        }
    }

    private fun LinearLayout.bitti() = addView(e.dugme(c("Bitti"), true) {
        e.kipBitir()
        e.seritKur()
    }, yer(DOLU, dp(42)).bosluk(sol = dp(12), ust = dp(4), sag = dp(12), alt = dp(4)))

    private fun LinearLayout.firca() {
        val t = e.tuval
        bolmeli(listOf(c("Sil"), c("Geri getir")), if (t.siler) 0 else 1) { t.siler = it == 0 }
        surgu(c("Fırça boyu"), 8.0, 120.0, 1.0, 36.0, t.fircaBoyu.toDouble()) { v, _ -> t.fircaBoyu = v.toFloat() }
        surgu(c("Yumuşaklık"), 0.0, 100.0, 1.0, 40.0, t.yumusak * 100.0) { v, _ -> t.yumusak = (v / 100).toFloat() }
        bitti()
    }

    private fun kipeGec(k: Tuval.Kip) {
        e.tuval.kip = k
        if (k == Tuval.Kip.FIRCA) fircaKur()
        e.seritKur()
    }

    /** Fırçanın boyayacağı maske; yoksa her yeri görünen yenisi. */
    fun fircaKur() {
        val k = e.secili ?: return
        val m = if (k.maske.isNotEmpty()) e.depo.maskeOku(e.id, k.maske)?.alfa() else null
        e.resimler.boyanan = k.id to (m ?: olcu(k).let { (w, h) -> Bitmap.createBitmap(w, h, Bitmap.Config.ALPHA_8).apply { eraseColor(Color.BLACK) } })
        e.tuval.invalidate()
    }

    private fun olcu(k: Katman): Pair<Int, Int> {
        val (w, h) = resimBoyu(k)
        val o = min(1.0, ISLEM / max(w, h).toDouble())
        return max(1, (w * o).roundToInt()) to max(1, (h * o).roundToInt())
    }

    private fun resimBoyu(k: Katman): Pair<Int, Int> = android.graphics.BitmapFactory.Options().apply {
        inJustDecodeBounds = true
        android.graphics.BitmapFactory.decodeFile(e.depo.dosya(e.id, k.resim).path, this)
    }.let { max(1, it.outWidth) to max(1, it.outHeight) }

    fun boyandi() {
        val (no, m) = e.resimler.boyanan ?: return
        val d = m.duzlem()
        e.arkada(OLMADI) { e.depo.maskeYaz(e.id, d).let { ad -> { e.adim(e.b.degistir(no) { it.copy(maske = ad) }) } } }
    }

    private fun maskele(no: Int, maske: String) {
        e.adim(e.b.degistir(no) { it.copy(maske = maske) })
        e.panelKur()
    }

    private fun pikseller(k: Katman) = e.resimler.kucuk(k.resim, ISLEM)?.let { b -> Triple(IntArray(b.width * b.height).also { b.getPixels(it, 0, b.width, 0, 0, b.width, b.height) }, b.width, b.height) }

    private fun duzSil(k: Katman) = e.arkada(OLMADI) {
        val m = pikseller(k)?.let { (c, w, h) -> Efekt.duzZemin(c, w, h, tolerans) }?.let { e.depo.maskeYaz(e.id, it) };
        { if (m != null) maskele(k.id, m) else e.bildir(c("Düz renkli bir arka plan bulunamadı. Kişiyi ayırmayı ya da fırçayı dene.")) }
    }

    fun renkSil(k: Katman, x: Double, y: Double) {
        if (x !in 0.0..1.0 || y !in 0.0..1.0) return
        e.arkada(OLMADI) {
            val m = pikseller(k)?.let { (c, w, h) ->
                val eski = if (k.maske.isEmpty()) null else e.depo.maskeOku(e.id, k.maske)?.let { Efekt.boyla(it, w, h) }
                e.depo.maskeYaz(e.id, Efekt.dokunSil(c, w, h, (x * w).toInt(), (y * h).toInt(), tolerans, eski))
            };
            { if (m != null) e.adim(e.b.degistir(k.id) { it.copy(maske = m) }) }
        }
    }

    private fun kisiyiAyir(k: Katman, bitti: (String) -> Unit) {
        val ilerleme = Ilerleme(e, c("Kişi aranıyor"), true)
        e.arkada(OLMADI, { ilerleme.bitti {} }) {
            var hata = c("Bu fotoğrafta kişi bulunamadı.")
            val m = try {
                e.resimler.kucuk(k.resim, ISLEM)?.let { b -> Zeka.kullan(e, "kisi.onnx") { kos -> Bul.kisi(Bul.girdi(BitmapKaynak(b), Ayar.BOS), "Bütün kişi", kos) } }?.let { e.depo.maskeYaz(e.id, it) }
            } catch (h: OrtException) {
                hata = c("Kişi aranamadı.")
                null
            } catch (h: LinkageError) {  // telefonun işlemcisi desteklenmiyor
                hata = c("Bu telefonun işlemcisi kişi ayırmayı desteklemiyor.")
                null
            };
            { ilerleme.bitti { if (m != null) bitti(m) else e.bildir(hata) } }
        }
    }

    /** Altına fotoğrafın bulanık kopyası konur, kişi üstte net kalır. */
    private fun arkayiBulaniklastir(k: Katman) {
        fun yap(m: String) {
            val b = e.b
            val i = b.katmanlar.indexOfFirst { it.id == k.id }
            if (i < 0) return
            val g = if (k.grup == 0) (b.katmanlar.maxOf { it.grup } + 1) else k.grup
            val alt = k.copy(maske = "", efekt = Efekt.BULANIK, efektGuc = 45.0, kontur = 0.0, golge = 0.0)
            val y = b.ekle(alt.copy(grup = 0), i)
            e.adim(y.degistir(setOf(k.id)) { it.copy(maske = m, grup = g) }.degistir(b.yeniId) { it.copy(grup = g) }, k.id)
            e.seritKur()
        }
        if (k.maske.isNotEmpty()) yap(k.maske) else kisiyiAyir(k, ::yap)
    }

    // ---------- filtre, efekt, ayar ----------

    private fun LinearLayout.filtre(k: Katman) = secenekler(k, listOf("") + Resimler.filtreler.map { it.first }, k.filtre, { ad -> k.copy(filtre = ad, filtreGuc = 100.0, efekt = "", ayar = emptyMap()) }, { ad ->
        e.degis { it.copy(filtre = ad, filtreGuc = 100.0) }
    }) {
        surgu(c("Güç"), 0.0, 100.0, 1.0, 100.0, e.secili?.filtreGuc ?: 100.0) { v, s -> hizliDegis(s) { it.copy(filtreGuc = v) } }
    }

    private fun LinearLayout.efekt(k: Katman) = secenekler(k, listOf("") + Efekt.HEPSI.map { it.first }, k.efekt, { ad -> k.copy(filtre = "", ayar = emptyMap(), efekt = ad, efektGuc = ilkGuc(ad)) }, { ad ->
        e.degis { it.copy(efekt = ad, efektGuc = ilkGuc(ad)) }
    }) {
        surgu(c("Güç"), 0.0, 100.0, 1.0, ilkGuc(e.secili?.efekt ?: ""), e.secili?.efektGuc ?: 50.0) { v, s -> hizliDegis(s) { it.copy(efektGuc = v) } }
    }

    private fun ilkGuc(ad: String) = Efekt.HEPSI.firstOrNull { it.first == ad }?.second ?: 50.0

    /** Fotoğrafın kendisiyle gösterilen seçenekler; biri seçilince altında gücü çıkar. */
    private fun LinearLayout.secenekler(k: Katman, adlar: List<String>, simdi: String, ornek: (String) -> Katman, sec: (String) -> Unit, guc: LinearLayout.() -> Unit) {
        val alt = e.dizi(true)
        fun altKur(ad: String) {
            alt.removeAllViews()
            if (ad.isNotEmpty()) alt.guc()
        }
        addView(ResimSeridi(e, adlar.map { if (it.isEmpty()) c("Yok") else c(it) }, max(0, adlar.indexOf(simdi)), 66, { i, v ->
            v.hazirla { e.resimler.kucuk(k.resim, 170)?.let { b -> if (i == 0) b else Resimler.isle(b, ornek(adlar[i])) } }
        }) {
            sec(adlar[it])
            altKur(adlar[it])
        })
        addView(alt)
        altKur(simdi)
    }

    private fun LinearLayout.ayar(k: Katman) {
        addView(ScrollView(e).apply {
            isVerticalScrollBarEnabled = false
            addView(e.dizi(true) {
                dugmeler(e.dugme(c("Otomatik"), simge = R.drawable.s_otomatik) { otomatik(k) }, e.dugme(c("Sıfırla"), simge = R.drawable.s_sifirla) {
                    e.degis { it.copy(ayar = emptyMap()) }
                    e.panelKur()
                })
                for (ad in AYARLAR) Katalog.tanimlar[ad]?.let { t ->
                    surgu(c(t.etiket), t.az, t.cok, t.adim, 0.0, k.ayar[ad] ?: 0.0) { v, s -> hizliDegis(s) { it.copy(ayar = if (abs(v) < t.adim / 2) it.ayar - ad else it.ayar + (ad to v)) } }
                }
            })
        }, yer(DOLU, dp(226)))
    }

    private fun otomatik(k: Katman) = e.arkada(OLMADI) {
        val a = e.resimler.kucuk(k.resim, 900)?.let { Isle.otomatikIsik(BitmapKaynak(it), Ayar.BOS.kirp) }.orEmpty().filterKeys { it in AYARLAR };
        {
            e.degis { it.copy(ayar = it.ayar + a) }
            e.panelKur()
        }
    }

    // ---------- kırpma, çerçeve ----------

    /** Sayfanın kendisi olan fotoğraf kırpılınca sayfa kırpılır. */
    private fun LinearLayout.kirp(k: Katman) {
        e.tuval.kip = Tuval.Kip.KIRP
        val sayfa = k.kilit && k.aci == 0.0 && e.b.kaplar(k)
        val (w, h) = resimBoyu(k)
        val simdi = if (sayfa) e.b.en.toDouble() / e.b.boy else k.en / k.boy
        val oranlar = listOf(c("Fotoğrafınki") to w.toDouble() / h) + ORANLAR
        addView(Secmeli(e, oranlar.map { it.first }, oranlar.indexOfFirst { abs(it.second / simdi - 1) < 0.01 }) { n ->
            val o = oranlar[n].second
            if (sayfa) {
                val buyuk = max(e.b.en, e.b.boy).toDouble().coerceAtLeast(min(EN_COK_SAYFA, max(w, h)).toDouble())
                val en = if (o >= 1) buyuk else buyuk * o
                e.adim(e.b.boyutla(max(1, en.roundToInt()), max(1, (en / o).roundToInt())))
            } else e.degis { it.oranla(o) }
        })
        addView(e.yazi(c("Parmağınla kaydır, iki parmakla yakınlaştır."), 12.5f, T.YAZI3).apply { gravity = Gravity.CENTER }, yer(DOLU, SARMA).bosluk(ust = dp(2)))
        surgu(c("Yakınlaştır"), 1.0, 8.0, 0.05, 1.0, k.fk) { v, s -> e.degis(s) { it.copy(fk = v) } }
        addView(e.dugme(c("Bitti"), true) { e.panelAc("") }, yer(DOLU, dp(42)).bosluk(sol = dp(12), ust = dp(4), sag = dp(12), alt = dp(4)))
    }

    private fun LinearLayout.cerceve(k: Katman) {
        val L = Cizer.malzeme.ogeler[1].second
        addView(ResimSeridi(e, listOf(c("Yok")) + L.map { c(it.ad).removeSuffix(c("çerçeve")).trim() }, if (k.parcalar.isEmpty()) 0 else L.indexOfFirst { it.ad == k.ad || it.parcalar == k.parcalar } + 1, 66, { i, v ->
            if (i > 0) v.hazirla {
                Bitmap.createBitmap(160, 160, Bitmap.Config.ARGB_8888).also { b -> Cizer.ogeResmi(Canvas(b), L[i - 1], RectF(10f, 10f, 150f, 150f), "#888888") }
            }
        }) { n ->
            val o = L.getOrNull(n - 1)
            e.degis { if (o == null) it.copy(parcalar = emptyList(), ad = "Fotoğraf") else it.copy(parcalar = o.parcalar, kw = o.kw, kh = o.kh, ad = o.ad).oranla(o.kw / o.kh) }
        })
    }

    private fun LinearLayout.kenar(k: Katman) {
        bolmeli(listOf(c("Kenar"), c("Gölge")), kenarYeri) {
            kenarYeri = it
            e.panelKur()
        }
        if (kenarYeri == 0) {
            surgu(c("Kalınlık"), 0.0, 100.0, 1.0, 0.0, (k.kontur / k.olcu / KENAR_K).coerceIn(0.0, 100.0)) { v, s -> e.degis(s) { it.copy(kontur = v * KENAR_K * it.olcu) } }
            addView(RenkSatiri(e, renkler, k.konturRenk) { r -> e.degis { it.copy(konturRenk = r, kontur = if (it.kontur == 0.0) 20 * KENAR_K * it.olcu else it.kontur) } })
        } else {
            surgu(c("Güç"), 0.0, 100.0, 1.0, 0.0, k.golge) { v, s -> e.degis(s) { it.copy(golge = v) } }
            addView(RenkSatiri(e, renkler.reversed(), k.golgeRenk) { r -> e.degis { it.copy(golgeRenk = r, golge = if (it.golge == 0.0) 40.0 else it.golge) } })
        }
    }

    private fun LinearLayout.karisim(k: Katman) {
        surgu(c("Opaklık"), 0.0, 100.0, 1.0, 100.0, k.opaklik * 100) { v, s -> e.degis(s) { it.copy(opaklik = v / 100) } }
        val L = Cizer.KARISIM.keys.toList()
        addView(Secmeli(e, L.map { if (it.isEmpty()) c("Normal") else c(it) }, max(0, L.indexOf(k.karisim))) { n -> e.degis { it.copy(karisim = L[n]) } })
    }

    // ---------- yazı ----------

    private fun yaziDegis(suruyor: Boolean = false, f: (Katman) -> Katman) = e.degis(suruyor) { e.yaziOlc(f(it)) }

    private fun LinearLayout.stil(k: Katman) = addView(ResimSeridi(e, STILLER.map { c(it.first) }, -1, 66, { i, v ->
        v.hazirla {
            val o = Cizer.olc(STILLER[i].second(Katman(0, Katman.YAZI, 80.0, 80.0, 150.0, 0.0, punto = 62.0, metin = "Aa", kalin = true, font = k.font)))
            Bitmap.createBitmap(160, 160, Bitmap.Config.ARGB_8888).also { b ->
                Canvas(b).run {
                    drawColor(0xFF8C93A0.toInt())
                    Cizer.katmanCiz(this, o, Cizer.BOS)
                }
            }
        }
    }) { n -> yaziDegis { STILLER[n].second(it.copy(kontur = 0.0, golge = 0.0, kutuRenk = "", golgeRenk = "#000000")) } })

    private fun LinearLayout.tip(k: Katman) = addView(e.serit {
        for (ad in Cizer.TIPLER) addView(e.yazi(ad, 19f, if (ad == k.font) T.VURGU else T.YAZI).apply {
            typeface = Cizer.tip(ad)
            gravity = Gravity.CENTER
            isSelected = ad == k.font
            setPadding(dp(16), 0, dp(16), 0)
            background = e.dalga(e.yuvarlak(if (ad == k.font) T.SECILI else T.KART, 12f, if (ad == k.font) T.VURGU else T.KART_KENAR), 12f)
            dugmeOl {
                yaziDegis { it.copy(font = ad) }
                e.panelKur()
            }
        }, yer(SARMA, dp(56)).bosluk(sag = dp(8)))
    }, yer(DOLU, SARMA).bosluk(ust = dp(6), alt = dp(6)))

    private fun LinearLayout.renk(k: Katman) {
        val yazi = k.tur == Katman.YAZI
        if (yazi) bolmeli(listOf(c("Yazı"), c("Yazının arkası")), renkYeri) {
            renkYeri = it
            e.panelKur()
        }
        if (yazi && renkYeri == 1) addView(RenkSatiri(e, renkler, k.kutuRenk, c("Yok")) { r -> e.degis { it.copy(kutuRenk = r) } })
        else addView(RenkSatiri(e, renkler, k.renk) { r -> e.degis { it.copy(renk = r) } })
    }

    private fun LinearLayout.bicim(k: Katman) {
        fun LinearLayout.simge(s: Int, ad: String, acik: Boolean, f: (Katman) -> Katman) = addView(e.simgeDugme(s, ad) {
            yaziDegis(false, f)
            e.panelKur()
        }.apply {
            isSelected = acik
            if (acik) {
                imageTintList = ColorStateList.valueOf(T.VURGU)
                background = e.dalga(e.yuvarlak(T.SECILI, 10f), 10f)
            }
        }, yer(dp(48), dp(44)).bosluk(sag = dp(4)))
        addView(e.serit {
            simge(R.drawable.s_hiza_sol, c("Sola hizala"), k.hiza == "sol") { it.copy(hiza = "sol") }
            simge(R.drawable.s_hiza_orta, c("Ortala"), k.hiza == "orta") { it.copy(hiza = "orta") }
            simge(R.drawable.s_hiza_sag, c("Sağa hizala"), k.hiza == "sag") { it.copy(hiza = "sag") }
            fun yazili(ad: String, acik: Boolean, aciklama: String = ad, f: (Katman) -> Katman) = addView(e.dugme(ad) {
                yaziDegis(false, f)
                e.panelKur()
            }.apply {
                isSelected = acik
                contentDescription = aciklama
                tooltipText = aciklama
                if (acik) {
                    setTextColor(T.VURGU)
                    background = e.dalga(e.yuvarlak(T.SECILI, 8f, T.VURGU), 8f)
                }
            }, yer(SARMA, dp(40)).bosluk(sol = dp(6)))
            yazili(c("Kalın"), k.kalin) { it.copy(kalin = !it.kalin) }
            yazili(c("İtalik"), k.italik) { it.copy(italik = !it.italik) }
            yazili("AA", k.buyukMu(Dil.yerel), c("BÜYÜK HARF")) { it.buyukDegis(Dil.yerel) }
        })
        val birim = min(e.b.en, e.b.boy) / 100.0
        surgu(c("Büyüklük"), 1.0, 60.0, 0.5, 10.0, (k.punto / birim).coerceIn(1.0, 60.0)) { v, s ->
            yaziDegis(s) { it.copy(punto = v * birim, kontur = if (it.punto > 0) it.kontur * v * birim / it.punto else 0.0) }
        }
        surgu(c("Harf aralığı"), -10.0, 50.0, 1.0, 0.0, k.harf) { v, s -> yaziDegis(s) { it.copy(harf = v) } }
        surgu(c("Satır aralığı"), 70.0, 220.0, 1.0, 120.0, k.aralik) { v, s -> yaziDegis(s) { it.copy(aralik = v) } }
    }

    // ---------- katman listesi ----------

    fun katmanlar() {
        if (e.b.katmanlar.isEmpty()) return e.bildir(c("Sayfa boş. Fotoğraf, yazı ya da çıkartma ekle."))
        AltPencere(e, c("Katmanlar"), c("En üstteki en önde durur.")) { p ->
            val ic = e.dizi(true)
            fun yenile() {
                ic.removeAllViews()
                for (k in e.b.katmanlar.reversed()) ic.addView(e.katmanSatiri(k, p, ::yenile), yer(DOLU, dp(60)).bosluk(alt = dp(6)))
            }
            yenile()
            addView(ic)
        }.ac()
    }

    private fun UmayEkran.katmanSatiri(k: Katman, p: AltPencere, yenile: () -> Unit) = dizi(false) {
        gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(8), 0, dp(4), 0)
        background = dalga(yuvarlak(T.KART, 14f, if (k.id == tuval.secili) T.VURGU else T.KART_KENAR), 14f)
        addView(ImageView(context).apply {
            background = yuvarlak(0xFF8C93A0.toInt(), 8f)
            clipToOutline = true
            setImageBitmap(katmanResmi(k))
        }, yer(dp(44), dp(44)))
        val ad = if (k.tur == Katman.YAZI) k.metin.lineSequence().firstOrNull { it.isNotBlank() } ?: c("Yazı") else c(k.ad.ifEmpty { "Fotoğraf" })
        addView(yazi(ad, 14.5f, if (k.gizli) T.YAZI3 else T.YAZI).tekSatir(), yer(0, SARMA, 1f).bosluk(sol = dp(12)))
        fun dugme(simge: Int, ad: String, acik: Boolean = false, f: (Belge) -> Belge) = addView(simgeDugme(simge, ad) {
            adim(f(b))
            seritKur()
            yenile()
        }.apply { if (acik) imageTintList = ColorStateList.valueOf(T.VURGU) }, yer(dp(40), dp(44)))
        dugme(R.drawable.s_yukari, c("Öne al")) { it.sirala(k.id, 1) }
        dugme(R.drawable.s_asagi, c("Arkaya al")) { it.sirala(k.id, -1) }
        dugme(R.drawable.s_kilit, if (k.kilit) c("Kilidi aç") else c("Kilitle"), k.kilit) { b -> b.degistir(k.id) { it.copy(kilit = !it.kilit) } }
        dugme(R.drawable.s_goz, if (k.gizli) c("Göster") else c("Gizle"), k.gizli) { b -> b.degistir(k.id) { it.copy(gizli = !it.gizli) } }
        contentDescription = ad
        dugmeOl {
            p.kapat()
            if (!k.gizli) tuval.sec(k.id)
        }
    }

    private fun katmanResmi(k: Katman): Bitmap {
        val n = e.dp(44)
        val b = Bitmap.createBitmap(n, n, Bitmap.Config.ARGB_8888)
        val o = n * 0.86 / max(max(k.en, k.boy), 1.0)
        Cizer.katmanCiz(Canvas(b), k.olcekle(o).copy(x = n / 2.0, y = n / 2.0, aci = 0.0, gizli = false, opaklik = 1.0, karisim = ""), e.resimler)
        return b
    }

    companion object {
        private const val ISLEM = 1280  // arka plan silmenin hesaplandığı uzun kenar
        private const val KENAR_K = 0.002
        private val OLMADI get() = c("Yapılamadı. Telefonda yer ya da bellek kalmamış olabilir.")
        private val AYARLAR = listOf("pozlama", "kontrast", "parlak", "golge", "beyaz", "siyah", "sicaklik", "ton", "canlilik", "doygunluk", "netlik", "sis", "keskinlik", "cilt", "parilti", "vinyet", "gren")
        private val ORANLAR = listOf("1:1" to 1.0, "4:5" to 0.8, "9:16" to 9 / 16.0, "3:4" to 0.75, "2:3" to 2 / 3.0, "16:9" to 16 / 9.0, "4:3" to 4 / 3.0, "3:2" to 1.5, "3:1" to 3.0)

        /** Hazır yazı görünüşleri; önce eski kenar, gölge ve arkası silinir. */
        val STILLER: List<Pair<String, (Katman) -> Katman>> = listOf(
            "Sade" to { k -> k },
            "Gölgeli" to { k -> k.copy(renk = "#ffffff", golge = 55.0) },
            "Konturlu" to { k -> k.copy(renk = "#ffffff", kontur = k.punto * 0.07, konturRenk = "#111111") },
            "Kesme kâğıt" to { k -> k.copy(renk = "#f25c54", kontur = k.punto * 0.11, konturRenk = "#ffffff", golge = 40.0) },
            "Etiket" to { k -> k.copy(renk = "#ffffff", kutuRenk = "#111111") },
            "Fosforlu" to { k -> k.copy(renk = "#111111", kutuRenk = "#ffd166") },
            "Neon" to { k -> k.copy(renk = "#ffffff", kontur = k.punto * 0.02, konturRenk = "#ff7be5", golge = 100.0, golgeRenk = "#ff2fd0") },
            "Altın" to { k -> k.copy(renk = "#e8c268", kontur = k.punto * 0.03, konturRenk = "#5e3926", golge = 35.0) },
            "Manşet" to { k -> k.copy(font = "Bebas Neue", renk = "#ffd166", kontur = k.punto * 0.05, konturRenk = "#14213d") },
            "El yazısı" to { k -> k.copy(font = "Caveat", kalin = true, renk = "#ffffff", golge = 30.0) },
            "Zarif" to { k -> k.copy(font = "Playfair Display", kalin = false, italik = true, renk = "#f4ede4", golge = 25.0) },
        )
    }
}
