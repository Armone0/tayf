// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.InputFilter
import android.text.InputType
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import tayf.cekirdek.tahta.ACIKLAR
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.DOLGULAR
import tayf.cekirdek.tahta.Dosya
import tayf.cekirdek.tahta.KOYULAR
import tayf.cekirdek.tahta.KOYU_DOLGULAR
import tayf.cekirdek.tahta.N
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.SEKILLER
import tayf.cekirdek.tahta.degistir
import tayf.cekirdek.tahta.ekle
import tayf.cekirdek.tahta.grupla
import tayf.cekirdek.tahta.icindekiler
import tayf.cekirdek.tahta.koyuMu
import tayf.cekirdek.tahta.sil
import tayf.cekirdek.tahta.sirala
import tayf.cekirdek.tahta.uyan
import tayf.cekirdek.tahta.zeminYaz
import tayf.mobil.R
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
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
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.komutlar
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.File
import java.io.IOException
import java.util.concurrent.Executors
import kotlin.math.max
import kotlin.math.min

/** Akana: sonsuz beyaz tahta. */
class AkanaEkran : Activity(), Gorunum.Dinleyen {
    private lateinit var depo: TahtaDepo
    private lateinit var id: String
    private lateinit var gorunum: Gorunum
    private lateinit var baslik: TextView
    private lateinit var geri: View
    private lateinit var ileri: View
    private lateinit var serit: FrameLayout
    private lateinit var altlar: LinearLayout
    private lateinit var araclar: LinearLayout
    private lateinit var panel: FrameLayout
    private lateinit var yaziSerit: LinearLayout
    private lateinit var yaziKutusu: EditText
    private var ad = ""
    private var hazirMi = false
    private var panelAcik = false
    private var sekil = "kutu"
    private val gecmis = ArrayList<Belge>()
    private var konum = 0
    private val bekle = Handler(Looper.getMainLooper())
    private val diskIs = Executors.newSingleThreadExecutor()
    private val saklayici = Runnable { sakla(false) }

    private class Yazilan(val o: Oge, val yeni: Boolean, val b0: Belge)
    private var yazilan: Yazilan? = null

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = TahtaDepo(this)
        Yazi.kur(this)
        id = s?.getString(ID) ?: intent.getStringExtra(ID) ?: TahtaDepo.yeniId()
        ekranKur(null)
        val gelen = if (s == null) gelenUri() else null
        if (gelen == null && depo.bilgi(id) == null) {
            val n = depo.hepsi().size + 1
            return ac(c("Tahta %d").format(n), Belge(zemin = if (T.koyu) ZEMINLER[3] else ZEMINLER[0]), true)
        }
        diskIs.execute {  // resimli tahta büyük olabilir
            val (sonuc, hata) = try {
                (if (gelen != null) depo.gelen(gelen) else (depo.bilgi(id)?.ad ?: "") to depo.oku(id)) to ""
            } catch (e: Dosya.Bozuk) {
                null to if (e.yeniSurum) c("Bu tahta Tayf'ın daha yeni bir sürümünde kaydedilmiş.") else c("Dosya bozuk ya da bir Tayf tahtası değil.")
            } catch (e: IOException) {
                null to c("Dosya açılamadı.")
            } catch (e: SecurityException) {
                null to c("Dosya açılamadı.")
            } catch (e: OutOfMemoryError) {
                null to c("Dosya açılamadı.")
            }
            runOnUiThread {
                if (isDestroyed) return@runOnUiThread
                if (sonuc != null) return@runOnUiThread ac(sonuc.first.ifEmpty { c("Tahta") }, sonuc.second, false).also { if (gelen != null) sakla(true) }
                bildir(hata)
                finish()
            }
        }
    }

    /** Başka uygulamadan gelen dosya. Dosya yolu kabul edilmez: kendi özel dosyalarımızı açtırmak için kullanılabilirdi. */
    private fun gelenUri(): Uri? {
        @Suppress("DEPRECATION")
        val u = if (intent.action == Intent.ACTION_SEND) intent.getParcelableExtra(Intent.EXTRA_STREAM) else intent.data
        return u?.takeIf { it.scheme == "content" && it.authority != "$packageName.paylas" }
    }

    private fun ac(ad: String, b: Belge, yeni: Boolean) {
        this.ad = ad
        gecmis += b
        hazirMi = true
        baslik.text = ad
        gorunum.stil = gorunum.stil.copy(cizgi = if (koyuMu(b.zemin)) ACIKLAR[0] else KOYULAR[0])
        gorunum.yaz(b, emptySet())
        gorunum.hepsiniSigdir()
        aracSec(if (yeni) "kalem" else "sec")
        gecmisGoster()
    }

    override fun onSaveInstanceState(s: Bundle) {
        super.onSaveInstanceState(s)
        if (hazirMi) s.putString(ID, id)
    }

    override fun onPause() {
        super.onPause()
        yaziBitir()
        bekle.removeCallbacks(saklayici)
        // Hiç çizilmemiş yeni tahta listede yer kaplamasın
        if (hazirMi && (gorunum.b.ogeler.isNotEmpty() || depo.bilgi(id) != null)) sakla(true)
    }

    override fun onDestroy() {
        super.onDestroy()
        bekle.removeCallbacksAndMessages(null)
        diskIs.shutdown()
    }

    private fun sakla(kucukResim: Boolean) {
        val b = gorunum.b
        val ad = ad
        diskIs.execute {
            try {
                depo.yaz(id, ad, b)
                if (kucukResim) {
                    depo.kucukResimYaz(id, b)
                    Depo.resimYazildi?.invoke()
                }
            } catch (e: IOException) {
                runOnUiThread { bildir(c("Tahta saklanamadı. Telefonda yer kalmamış olabilir.")) }
            }
        }
    }

    // ---------- geçmiş ----------

    private fun adim(b: Belge, secim: Set<Int> = gorunum.secim) {
        if (b == gecmis[konum]) return gorunum.yaz(gecmis[konum], secim)
        while (gecmis.size > konum + 1) gecmis.removeAt(gecmis.size - 1)
        gecmis += b
        if (gecmis.size > 200) gecmis.removeAt(0)
        konum = gecmis.size - 1
        gorunum.yaz(b, secim)
        gecmisGoster()
        bekle.removeCallbacks(saklayici)
        bekle.postDelayed(saklayici, 800)
    }

    private fun git(yon: Int) {
        if (!hazirMi || konum + yon !in gecmis.indices) return
        yaziBitir()
        konum += yon
        gorunum.yaz(gecmis[konum])
        gecmisGoster()
        seritKur()
        bekle.removeCallbacks(saklayici)
        bekle.postDelayed(saklayici, 800)
    }

    private fun gecmisGoster() {
        geri.isEnabled = konum > 0
        ileri.isEnabled = konum < gecmis.size - 1
    }

    // ---------- Gorunum.Dinleyen ----------

    override fun degisti(b: Belge) = adim(b)
    override fun aracBitti() = aracSec("sec")
    override fun secimDegisti() {
        if (gorunum.secim.isEmpty() && gorunum.arac == "sec") panelAcik = false
        seritKur()
    }

    override fun yaz(oge: Oge?, p: N) {
        yaziBitir()
        val o = oge ?: gorunum.yaziOgesi(p)
        aracSec("sec")
        val y = Yazilan(o, oge == null, gorunum.b)
        gorunum.secimYaz(if (oge == null) emptySet() else setOf(o.id))
        yaziKutusu.setText(o.metin)
        yaziKutusu.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES or (if (o.tur == "cerceve") 0 else InputType.TYPE_TEXT_FLAG_MULTI_LINE)
        yaziKutusu.setSelection(yaziKutusu.length())
        yazilan = y
        panelAcik = false
        seritKur()
        yaziKutusu.requestFocus()
        gorunum.izlenen = o
        gorunum.goster(o)
        yaziKutusu.post { getSystemService(InputMethodManager::class.java).showSoftInput(yaziKutusu, InputMethodManager.SHOW_IMPLICIT) }
    }

    /** Yazıldıkça tahtada görünür; şekil yazıya göre büyür, okun çizgisi yazıya yer açar. */
    private fun yazili(y: Yazilan, metin: String): Belge {
        val m = if (y.o.tur == "cerceve") metin.trim().split(Regex("\\s+")).joinToString(" ") else if (metin.isBlank()) "" else metin
        return when {
            y.yeni -> if (m.isEmpty()) y.b0 else y.b0.copy(ogeler = y.b0.ogeler + sigdir(y.o.copy(metin = m)))
            m.isEmpty() && y.o.tur == "yazi" -> y.b0.sil(setOf(y.o.id))
            m == y.o.metin -> y.b0
            else -> y.b0.degistir(listOf(sigdir(y.o.copy(metin = m))))
        }
    }

    private fun yaziBitir() {
        val y = yazilan ?: return
        yazilan = null
        gorunum.izlenen = null
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(yaziKutusu.windowToken, 0)
        yaziKutusu.clearFocus()
        adim(yazili(y, yaziKutusu.text.toString()), setOf(y.o.id))
        seritKur()
    }

    // ---------- ekran ----------

    override fun onConfigurationChanged(y: Configuration) {
        super.onConfigurationChanged(y)
        yaziBitir()
        ekranKur(gorunum)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when {
            yazilan != null -> yaziBitir()
            panelAcik -> panelAc(false)
            hazirMi && gorunum.secim.isNotEmpty() -> gorunum.secimYaz(emptySet())
            else -> @Suppress("DEPRECATION") super.onBackPressed()
        }
    }

    private fun ayrac() = View(this).apply { setBackgroundColor(T.CIZGI) }

    private fun ekranKur(eski: Gorunum?) {
        gorunum = Gorunum(this, this)
        gorunum.altPay = dp(64)
        val ust = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(4), dp(4), dp(10), dp(4))
            setBackgroundColor(T.CUBUK)
            addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
            geri = simgeDugme(R.drawable.s_geri, c("Geri al")) { git(-1) }.also(::addView)
            ileri = simgeDugme(R.drawable.s_ileri, c("İleri al")) { git(1) }.also(::addView)
            baslik = yazi(ad, 15f, kalin = true).tekSatir().apply {
                gravity = Gravity.CENTER
                minHeight = dp(44)
                dugmeOl { if (hazirMi) adDegistir() }
            }.also { addView(it, yer(0, SARMA, 1f)) }
            addView(simgeDugme(R.drawable.s_diger, c("Diğer")) { if (hazirMi) digerMenu() })
            addView(dugme(c("Dışa aktar"), true, R.drawable.s_aktar) { if (hazirMi) aktarPenceresi() }, yer(SARMA, dp(38)).bosluk(sol = dp(6)))
        }
        serit = FrameLayout(this)
        panel = FrameLayout(this).apply { setBackgroundColor(T.PANEL) }
        araclar = dizi(false) { setPadding(dp(6), dp(5), dp(6), dp(5)) }
        val en = ((resources.displayMetrics.widthPixels - dp(12)) / ARACLAR.size).coerceIn(dp(44), dp(74))  // hepsi bir bakışta görünsün
        for ((k, simge, adi) in ARACLAR) araclar.addView(aracDugmesi(k, simge, adi()), yer(en, dp(58)))
        altlar = dizi(true) {
            addView(ayrac(), yer(DOLU, 1))
            addView(panel, yer(DOLU, 0))
            addView(ayrac(), yer(DOLU, 1))
            addView(HorizontalScrollView(context).apply {
                isHorizontalScrollBarEnabled = false
                isHorizontalFadingEdgeEnabled = true
                setFadingEdgeLength(dp(28))
                setBackgroundColor(T.CUBUK)
                isFillViewport = true
                addView(araclar.apply { gravity = Gravity.CENTER_HORIZONTAL })
            }, yer(DOLU, SARMA))
        }
        yaziKutusu = EditText(this).apply {
            setTextColor(T.YAZI)
            setHintTextColor(T.YAZI3)
            hint = c("Yazını yaz")
            textSize = 16f
            maxLines = 4
            filters = arrayOf(InputFilter.LengthFilter(20_000))
            imeOptions = EditorInfo.IME_FLAG_NO_EXTRACT_UI or EditorInfo.IME_FLAG_NO_FULLSCREEN
            background = yuvarlak(T.GIRDI, 10f, T.CIZGI)
            setPadding(dp(14), dp(10), dp(14), dp(10))
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun afterTextChanged(s: Editable) {
                    val y = yazilan ?: return
                    val b = yazili(y, s.toString())
                    gorunum.yaz(b)
                    b.bul(y.o.id)?.let {
                        gorunum.izlenen = it
                        gorunum.goster(it)
                    }
                }
            })
        }
        yaziSerit = dizi(false) {
            gravity = Gravity.BOTTOM
            setBackgroundColor(T.PANEL)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            addView(yaziKutusu, yer(0, SARMA, 1f))
            addView(dugme(c("Tamam"), true) { yaziBitir() }, yer(SARMA, dp(42)).bosluk(sol = dp(10)))
        }
        kokKur(dizi(true) {
            addView(ust, yer(DOLU, SARMA))
            addView(ayrac(), yer(DOLU, 1))
            addView(FrameLayout(context).apply {
                addView(gorunum, FrameLayout.LayoutParams(DOLU, DOLU))
                addView(serit, FrameLayout.LayoutParams(SARMA, SARMA, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply { setMargins(dp(10), 0, dp(10), dp(10)) })
            }, yer(DOLU, 0, 1f))
            addView(altlar, yer(DOLU, SARMA))
            addView(yaziSerit, yer(DOLU, SARMA))
        }, T.CUBUK)
        if (eski != null && hazirMi) {
            gorunum.stil = eski.stil
            gorunum.notRengi = eski.notRengi
            gorunum.arac = eski.arac
            gorunum.yaz(eski.b, eski.secim)
            gorunum.hepsiniSigdir()
        }
        gecmisGoster()
        seritKur()
    }

    private fun aracDugmesi(k: String, simge: Int, adi: String) = FrameLayout(this).apply {
        addView(dizi(true) {
            gravity = Gravity.CENTER
            addView(ImageView(context).apply { setImageResource(simge) }, yer(dp(22), dp(22)))
            addView(yazi(adi, 11f).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(4)))
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        addView(View(context).apply { background = yuvarlak(T.VURGU, 3f) }, FrameLayout.LayoutParams(dp(28), dp(3), Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        contentDescription = adi
        tag = k
        dugmeOl { if (hazirMi) if (k == "resim") resimSor() else aracSec(if (k == "sekil") sekil else k, true) }
    }

    /** elle: düğmeye basıldı; seçili araca yeniden basmak ayarlarını açar, kapatır. */
    private fun aracSec(k: String, elle: Boolean = false) {
        yaziBitir()
        if (elle && gorunum.arac == k && k !in listOf("sec", "silgi")) return panelAc(!panelAcik)
        if (k in SEKILLER) sekil = k
        gorunum.arac = k
        if (k == "sec" || k == "silgi") panelAcik = false
        seritKur()
    }

    private fun panelAc(ac: Boolean) {
        panelAcik = ac
        seritKur()
    }

    /** Alttaki her şeyi seçime ve araca göre yeniden kurar. */
    private fun seritKur() {
        if (!::yaziSerit.isInitialized) return
        val yaziyor = yazilan != null
        altlar.visibility = if (yaziyor) View.GONE else View.VISIBLE
        yaziSerit.visibility = if (yaziyor) View.VISIBLE else View.GONE
        for (i in 0 until araclar.childCount) (araclar.getChildAt(i) as FrameLayout).run {
            val secili = tag == gorunum.arac || tag == "sekil" && gorunum.arac in SEKILLER
            val renk = if (secili) T.VURGU else T.YAZI2
            isSelected = secili
            background = dalga(if (secili) yuvarlak(T.SECILI, 8f) else null, 8f)
            (getChildAt(0) as LinearLayout).run {
                (getChildAt(0) as ImageView).imageTintList = ColorStateList.valueOf(renk)
                (getChildAt(1) as TextView).setTextColor(renk)
            }
            getChildAt(1).visibility = if (secili) View.VISIBLE else View.INVISIBLE
        }
        serit.removeAllViews()
        if (!yaziyor && hazirMi) {
            val ic = dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(6), dp(3), dp(6), dp(3))
                if (gorunum.secim.isNotEmpty()) secimSeridi(this) else aracSeridi(this)
            }
            serit.addView(HorizontalScrollView(this).apply {
                isHorizontalScrollBarEnabled = false
                background = yuvarlak(T.PANEL, 16f, T.CIZGI)
                clipToOutline = true
                elevation = dp(4f)
                addView(ic)
            })
        }
        panelKur()
    }

    private fun LinearLayout.simge(s: Int, adi: String, secili: Boolean = false, tik: () -> Unit) = simgeDugme(s, adi, tik).apply {
        if (secili) {
            imageTintList = ColorStateList.valueOf(T.VURGU)
            background = dalga(yuvarlak(T.SECILI, 10f), 10f)
        }
        isSelected = secili
    }.also { addView(it, yer(dp(44), dp(44))) }

    private fun LinearLayout.bolme() = addView(ayrac(), yer(1, dp(24)).bosluk(sol = dp(5), sag = dp(5)))

    private fun aracSeridi(L: LinearLayout) = L.run {
        when (val a = gorunum.arac) {
            "sec" -> {
                simge(R.drawable.s_kement, c("Çevresini çizerek seç"), gorunum.kement) {
                    gorunum.kement = !gorunum.kement
                    seritKur()
                }
                simge(R.drawable.s_ogeler, c("Hepsini seç")) { gorunum.secimYaz(gorunum.b.ogeler.filter { !it.kilitli }.map { it.id }.toSet()) }
                simge(R.drawable.s_sigdir, c("Ekrana sığdır")) { gorunum.hepsiniSigdir() }
            }
            "silgi" -> addView(yazi(c("Silmek istediklerinin üstünden geç"), 13f, T.YAZI2).apply {
                gravity = Gravity.CENTER
                setPadding(dp(12), 0, dp(12), 0)
            }, yer(SARMA, dp(40)))
            else -> {
                if (a in SEKILLER) {
                    for ((k, s, ad) in SEKIL_SIMGELERI) simge(s, ad(), a == k) { aracSec(k) }
                    bolme()
                }
                renkler(if (a == "not") "dolgu" else "cizgi", dp(36))
                bolme()
                simge(R.drawable.s_faderler, c("Görünüm"), panelAcik) { panelAc(!panelAcik) }
            }
        }
    }

    private fun secimSeridi(L: LinearLayout) = L.run {
        val S = gorunum.secililer
        val o = S.singleOrNull()
        simge(R.drawable.s_palet, c("Görünüm"), panelAcik) { panelAc(!panelAcik) }
        if (o != null && o.tur != "resim" && o.tur != "kalem") simge(R.drawable.s_yazi, c("Yazısını yaz")) { yaz(o, o.orta) }
        bolme()
        simge(R.drawable.s_kopyala, c("Çoğalt")) { cogalt() }
        simge(R.drawable.s_yukari, c("Öne getir")) { adim(gorunum.b.sirala(gorunum.secim, 2)) }
        simge(R.drawable.s_asagi, c("Arkaya gönder")) { adim(gorunum.b.sirala(gorunum.secim, -2)) }
        if (S.size > 1) {
            val grup = S[0].grup != 0 && S.all { it.grup == S[0].grup }
            simge(R.drawable.s_grup, if (grup) c("Grubu çöz") else c("Grupla"), grup) {
                adim(gorunum.b.grupla(gorunum.secim, grup))
                seritKur()
            }
        }
        simge(R.drawable.s_kilit, c("Kilitle")) {
            val s = gorunum.secim
            adim(gorunum.b.copy(ogeler = gorunum.b.ogeler.map { if (it.id in s) it.copy(kilitli = true) else it }), emptySet())
            bildir(c("Kilitlendi. Açmak için sağ üstteki üç noktadan “Kilitleri aç”ı seç."))
        }
        bolme()
        simge(R.drawable.s_sil, c("Sil")) { adim(gorunum.b.sil(gorunum.secim), emptySet()) }
    }

    private fun cogalt() {
        val b = gorunum.b
        val hepsi = gorunum.secim + b.icindekiler(gorunum.secim)
        val (yeni, idler) = b.ekle(b.ogeler.filter { it.id in hepsi }, 24.0, 24.0)
        adim(yeni, idler)
    }

    // ---------- görünüş ayarları ----------

    /** Ayar bu öğede işe yarıyor mu; masaüstündeki tahtaciz.ilgili. */
    private fun ilgili(k: String, o: Oge): Boolean {
        val sekil = o.tur in SEKILLER
        if (o.kagit) return k in listOf("dolgu", "tip", "boy", "hiza", "cizgi", "opaklik")
        if (o.tur == "cerceve") return false
        return when (k) {
            "cizgi" -> o.tur != "resim"
            "dolgu", "doku" -> sekil || o.kapali
            "kalinlik" -> sekil || o.tur in listOf("cizgi", "ok", "kalem")
            "stil", "puruz" -> sekil || o.tur == "cizgi" || o.tur == "ok"
            "yuvarlak" -> o.tur in listOf("kutu", "baklava", "cizgi", "ok")
            "dik", "uc" -> o.tur == "ok"
            "tip", "boy", "hiza" -> o.tur == "yazi" || o.metin.isNotEmpty()
            else -> true
        }
    }

    /** Ayarı gösterilen öğeler: seçilenler ya da sıradaki aracın örneği. */
    private fun ornekler(): List<Oge> = gorunum.secililer.ifEmpty {
        when (val a = gorunum.arac) {
            "not" -> listOf(gorunum.stil.copy(tur = "kutu", kagit = true, dolgu = uyan(gorunum.notRengi, gorunum.b.zemin), metin = "A"))
            else -> listOf(gorunum.stil.copy(tur = a))
        }
    }

    /** Seçili öğelere uygular; sonra çizilecekler de öyle olur. */
    private fun ayarla(k: String, f: (Oge) -> Oge) {
        val S = gorunum.secililer
        val ornek = ornekler()
        if (k == "dolgu" && ornek.all { it.kagit }) f(ornek[0]).dolgu.let { if (it.isNotEmpty()) gorunum.notRengi = it } else gorunum.stil = f(gorunum.stil)
        if (S.isNotEmpty()) adim(gorunum.b.degistir(S.filter { ilgili(k, it) && !it.kilitli }.map { o ->
            var y = f(o)
            if (o.kagit && y.dolgu.isEmpty()) y = y.copy(dolgu = o.dolgu)
            if (y.dik != o.dik) y = y.noktali(listOf(o.mutlak.first(), o.mutlak.last())).copy(dirsek = 0.0)
            if (k in listOf("tip", "boy", "hiza")) sigdir(y) else y
        }))
        seritKur()
    }

    private class Nokta(val renk: String, val kenar: Int, val secili: Boolean, val d: Float) : GradientDrawable() {
        init {
            shape = OVAL
            if (renk.isEmpty()) {
                setColor(Color.TRANSPARENT)
                setStroke((1.5f * d).toInt(), kenar, 3 * d, 3 * d)
            } else {
                setColor(Color.parseColor(renk))
                setStroke(d.toInt(), T.YAZI and 0xFFFFFF or 0x40000000)
            }
        }
    }

    /** Renk noktaları; seçilinin çevresinde halka. */
    private fun LinearLayout.renkler(k: String, en: Int) {
        val koyu = koyuMu(gorunum.b.zemin)
        val ornek = ornekler()
        val L = if (k == "cizgi") (if (koyu) ACIKLAR else KOYULAR) else (if (ornek.all { it.kagit }) emptyList() else listOf("")) + if (koyu) KOYU_DOLGULAR else DOLGULAR
        val simdi = ornek.firstOrNull { ilgili(k, it) }?.let { if (k == "cizgi") it.cizgi else it.dolgu }
        val adlar = if (k == "cizgi") renkAdlari() else listOf("" to c("Dolgusuz")).filter { "" in L }.map { it.second } + dolguAdlari()
        L.forEachIndexed { i, r ->
            addView(View(context).apply {
                val halka = GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setStroke(dp(2), if (r == simdi) T.VURGU else Color.TRANSPARENT)
                }
                val ic: Drawable = Nokta(r, T.YAZI2, r == simdi, resources.displayMetrics.density)
                background = LayerDrawable(arrayOf(halka, ic)).apply {
                    setLayerSize(0, dp(30), dp(30))
                    setLayerSize(1, dp(21), dp(21))
                    setLayerGravity(0, Gravity.CENTER)
                    setLayerGravity(1, Gravity.CENTER)
                }
                isSelected = r == simdi
                contentDescription = adlar[i]
                dugmeOl { ayarla(k) { if (k == "cizgi") it.copy(cizgi = r) else it.copy(dolgu = r) } }
            }, yer(en, dp(42)))
        }
    }

    private fun panelKur() {
        panel.removeAllViews()
        val lp = panel.layoutParams as LinearLayout.LayoutParams
        if (!panelAcik || yazilan != null) {
            lp.height = 0
            panel.layoutParams = lp
            return
        }
        val S = ornekler()
        fun o(k: String) = S.firstOrNull { ilgili(k, it) }
        val yigin = dizi(true) { setPadding(0, dp(6), 0, dp(12)) }

        fun bolum(ad: String, v: View) {
            yigin.addView(yazi(ad, 12f, T.YAZI3), yer(SARMA, SARMA).bosluk(sol = dp(16), ust = dp(8)))
            yigin.addView(v, yer(DOLU, SARMA))
        }

        fun <A> secmeli(k: String, ad: String, L: List<Pair<A, String>>, al: (Oge) -> A, koy: (Oge, A) -> Oge) {
            val x = o(k) ?: return
            bolum(ad, Secmeli(this, L.map { it.second }, L.indexOfFirst { it.first == al(x) }) { i -> ayarla(k) { koy(it, L[i].first) } })
        }

        fun renk(k: String, ad: String) {
            if (o(k) != null) bolum(ad, HorizontalScrollView(this).apply {
                isHorizontalScrollBarEnabled = false
                addView(dizi(false) {
                    setPadding(dp(10), 0, dp(10), 0)
                    renkler(k, dp(42))
                })
            })
        }
        val araca = gorunum.secim.isEmpty()  // aracın asıl rengi üstteki şeritte durur
        if (S.any { it.kagit } && !araca) renk("dolgu", c("Notun rengi"))
        if (!araca || S[0].kagit) renk("cizgi", if (S.all { it.tur == "yazi" || it.kagit }) c("Yazı rengi") else c("Çizgi rengi"))
        if (S.none { it.kagit }) renk("dolgu", c("Dolgu"))
        if (S.any { it.dolgu.isNotEmpty() && !it.kagit }) secmeli("doku", c("Dolgunun dokusu"), listOf("tarama" to c("Tarama"), "capraz" to c("Çapraz"), "duz" to c("Düz boya")), { it.doku }, { x, v -> x.copy(doku = v) })
        secmeli("kalinlik", c("Kalınlık"), listOf(1.0 to c("İnce"), 2.0 to c("Orta"), 4.0 to c("Kalın"), 8.0 to c("Çok kalın")), { it.kalinlik }, { x, v -> x.copy(kalinlik = v) })
        secmeli("tip", c("Yazı tipi"), listOf("el" to c("El yazısı"), "duz" to c("Düz yazı"), "kitap" to c("Kitap")), { it.tip }, { x, v -> x.copy(tip = v) })
        secmeli("boy", c("Yazı boyu"), listOf(20.0 to c("Küçük"), 28.0 to c("Orta"), 40.0 to c("Büyük"), 64.0 to c("Dev")), { it.boy }, { x, v -> x.copy(boy = v) })
        secmeli("hiza", c("Hiza"), listOf("sol" to c("Sola"), "orta" to c("Ortaya"), "sag" to c("Sağa")), { it.hiza }, { x, v -> x.copy(hiza = v) })
        secmeli("dik", c("Okun yolu"), listOf(false to c("Düz ok"), true to c("Dik açılı")), { it.dik }, { x, v -> x.copy(dik = v) })
        val uclar = listOf("" to c("Yok"), "ok" to c("Ok"), "ucgen" to c("Üçgen"), "daire" to c("Daire"), "cubuk" to c("Çubuk"), "baklava" to c("Eşkenar dörtgen"))
        secmeli("uc", c("Okun başı"), uclar, { it.ucBas }, { x, v -> x.copy(ucBas = v) })
        secmeli("uc", c("Okun sonu"), uclar, { it.ucSon }, { x, v -> x.copy(ucSon = v) })
        secmeli("stil", c("Çizgi"), listOf("duz" to c("Düz çizgi"), "kesik" to c("Kesik"), "nokta" to c("Noktalı")), { it.stil }, { x, v -> x.copy(stil = v) })
        secmeli("puruz", c("El titremesi"), listOf(0 to c("Yok"), 1 to c("Az"), 2 to c("Çok")), { it.puruz }, { x, v -> x.copy(puruz = v) })
        secmeli("yuvarlak", c("Köşeler"), listOf(false to c("Keskin"), true to c("Yumuşak")), { it.yuvarlak }, { x, v -> x.copy(yuvarlak = v) })
        o("opaklik")?.let { x ->
            yigin.addView(Kaydirici(this, c("Opaklık"), 0.0, 100.0, 1.0, 100.0, null) { v, devam ->
                if (!devam) bekle.post { ayarla("opaklik") { it.copy(opaklik = v / 100) } }
            }.apply { deger = x.opaklik * 100 }, yer(DOLU, SARMA).bosluk(ust = dp(8)))
        }
        val k = ScrollView(this).apply {
            isVerticalScrollBarEnabled = false
            isVerticalFadingEdgeEnabled = true
            setFadingEdgeLength(dp(20))
            addView(yigin)
            scrollTo(0, panelYeri)
            setOnScrollChangeListener { _, _, y, _, _ -> panelYeri = y }
        }
        panel.addView(k, FrameLayout.LayoutParams(DOLU, DOLU))
        yigin.measure(View.MeasureSpec.makeMeasureSpec(resources.displayMetrics.widthPixels, View.MeasureSpec.AT_MOST), View.MeasureSpec.UNSPECIFIED)
        lp.height = min(yigin.measuredHeight, min(dp(270), resources.displayMetrics.heightPixels * 2 / 5))
        panel.layoutParams = lp
        val y = panelYeri
        k.post { k.scrollTo(0, y) }
    }

    private var panelYeri = 0

    // ---------- menüler ----------

    private fun adDegistir() {
        yaziBitir()
        adSor(c("Tahtanın adı"), ad) {
            ad = it
            baslik.text = it
            sakla(false)
        }
    }

    private fun digerMenu() {
        yaziBitir()
        val L = arrayListOf(
            c("Ekrana sığdır") to { gorunum.hepsiniSigdir() },
            c("Tahtanın rengi") to { zeminPenceresi() },
            c("Adını değiştir") to { adDegistir() },
        )
        if (gorunum.b.ogeler.any { it.kilitli }) L += c("Kilitleri aç") to { adim(gorunum.b.copy(ogeler = gorunum.b.ogeler.map { if (it.kilitli) it.copy(kilitli = false) else it })) }
        if (gorunum.b.ogeler.isNotEmpty()) L += c("Tahtayı temizle") to { adim(gorunum.b.copy(ogeler = emptyList()), emptySet()) }
        komutlar(ad, L)
    }

    private fun zeminPenceresi() {
        AltPencere(this, c("Tahtanın rengi")) { p ->
            addView(dizi(false) {
                for ((i, z) in ZEMINLER.withIndex()) addView(View(context).apply {
                    background = dalga(yuvarlak(Color.parseColor(z), 12f, if (z == gorunum.b.zemin) T.VURGU else T.CIZGI), 12f)
                    contentDescription = zeminAdlari()[i]
                    dugmeOl {
                        p.kapat()
                        gorunum.stil = gorunum.stil.copy(cizgi = uyan(gorunum.stil.cizgi, z), dolgu = uyan(gorunum.stil.dolgu, z))
                        adim(gorunum.b.zeminYaz(z))
                        seritKur()
                    }
                }, yer(0, dp(56), 1f).bosluk(sag = if (i < ZEMINLER.size - 1) dp(8) else 0))
            })
        }.ac()
    }

    private fun aktarPenceresi() {
        yaziBitir()
        if (gorunum.b.ogeler.isEmpty()) return bildir(c("Tahta boş, önce bir şey çiz."))
        var saydam = false
        AltPencere(this, c("Dışa aktar")) { p ->
            addView(yazi(c("Resim olarak"), 14f, T.YAZI2))
            addView(Secmeli(context, listOf(c("Zeminiyle"), c("Arkası saydam")), 0) { saydam = it == 1 }.apply { setPadding(0, dp(8), 0, dp(8)) })
            addView(dizi(false) {
                addView(dugme(c("Galeriye kaydet"), true) { p.kapat(); pngYap(saydam, false) }, yer(0, dp(46), 1f).bosluk(sag = dp(10)))
                addView(dugme(c("Paylaş")) { p.kapat(); pngYap(saydam, true) }, yer(0, dp(46), 1f))
            })
            addView(yazi(c("Tahta dosyası olarak"), 14f, T.YAZI2), yer(SARMA, SARMA).bosluk(ust = dp(20)))
            addView(yazi(c("Bilgisayardaki Tayf'ta Akana açar, kaldığın yerden sürdürürsün."), 13f, T.YAZI3), yer(SARMA, SARMA).bosluk(ust = dp(2), alt = dp(8)))
            addView(dizi(false) {
                addView(dugme(c("Dosyaya kaydet")) { p.kapat(); dosyayaSor() }, yer(0, dp(46), 1f).bosluk(sag = dp(10)))
                addView(dugme(c("Paylaş")) { p.kapat(); thtPaylas() }, yer(0, dp(46), 1f))
            })
        }.ac()
    }

    /** Arka planda yapar; olmazsa hatayı söyler. */
    private fun arkada(hata: String, is_: () -> (() -> Unit)) = diskIs.execute {
        val son = try {
            is_()
        } catch (e: IOException) {
            { bildir(hata) }
        } catch (e: SecurityException) {
            { bildir(hata) }
        } catch (e: OutOfMemoryError) {
            { bildir(hata) }
        }
        runOnUiThread { if (!isDestroyed) son() }
    }

    /** Paylaşılacak dosyanın yeri; eskiler silinir. */
    private fun gecici(ad: String): File {
        val k = Saglayici.klasor(this)
        k.listFiles()?.forEach { it.delete() }
        return File(k, ad)
    }

    private fun pngYap(saydam: Boolean, paylas: Boolean) {
        val b = gorunum.b
        val adi = TahtaDepo.dosyaAdi(ad) + ".png"
        arkada(c("Resim kaydedilemedi. Telefonda yer kalmamış olabilir.")) {
            val r = Cizer.resme(b.ogeler, if (saydam) null else b.zemin, 3.0, 4096)
            val f = gecici(adi)
            f.outputStream().buffered().use { if (!r.compress(Bitmap.CompressFormat.PNG, 100, it)) throw IOException("PNG") }
            r.recycle()
            if (paylas) ({ Saglayici.paylas(this, listOf(f)) }) else {
                Fotograf.galeriye(this, f, adi, "image/png")
                f.delete()
                ({ bildir(c("Galeriye kaydedildi: Pictures/Tayf")) })
            }
        }
    }

    private fun thtPaylas() {
        val b = gorunum.b
        arkada(c("Dosya hazırlanamadı.")) {
            val f = gecici(TahtaDepo.dosyaAdi(ad) + ".tht")
            f.writeText(Dosya.yaz(b));
            { Saglayici.paylas(this, listOf(f)) }
        }
    }

    @Suppress("DEPRECATION")
    private fun sor(i: Intent, istek: Int) = try {
        startActivityForResult(i, istek)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    private fun dosyayaSor() = sor(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE, TahtaDepo.dosyaAdi(ad) + ".tht"), KAYDET)

    private fun resimSor() {
        yaziBitir()
        sor(Fotograf.secici(), RESIM)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        if (sonuc != RESULT_OK || !hazirMi) return
        if (istek == RESIM) arkada(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir.")) {
            val f = depo.foto(u);
            { resimKoy(f) }
        }
        if (istek == KAYDET) {
            val b = gorunum.b
            arkada(c("Dosya kaydedilemedi.")) {
                (contentResolver.openOutputStream(u, "wt") ?: throw IOException(u.toString())).use { it.write(Dosya.yaz(b).toByteArray()) };
                { bildir(c("Kaydedildi.")) }
            }
        }
    }

    internal fun resimKoy(f: TahtaDepo.Foto) {
        val k = min(1.0, 300.0 / max(f.en, f.boy))
        val m = gorunum.ortasi
        val o = Oge(gorunum.b.yeniId, "resim", m.x - f.en * k / 2, m.y - f.boy * k / 2, f.en * k, f.boy * k, resim = f.resim)
        aracSec("sec")
        adim(gorunum.b.copy(ogeler = gorunum.b.ogeler + o), setOf(o.id))
    }

    private class Arac(val k: String, val simge: Int, val ad: () -> String) {
        operator fun component1() = k
        operator fun component2() = simge
        operator fun component3() = ad
    }

    companion object {
        const val ID = "tahta"
        private const val RESIM = 1
        private const val KAYDET = 2
        private val ZEMINLER = listOf("#ffffff", "#faf6ec", "#eef3f1", "#22252b", "#182420")
        private fun zeminAdlari() = listOf(c("Beyaz"), c("Krem"), c("Açık yeşil"), c("Koyu"), c("Koyu yeşil"))
        private fun renkAdlari() = listOf(c("Siyah"), c("Kırmızı"), c("Turuncu"), c("Yeşil"), c("Turkuaz"), c("Mavi"), c("Mor"))
        private fun dolguAdlari() = listOf(c("Kırmızı"), c("Sarı"), c("Yeşil"), c("Turkuaz"), c("Mavi"), c("Mor"))
        private val ARACLAR = listOf(
            Arac("sec", R.drawable.s_imlec) { c("Seç") }, Arac("kalem", R.drawable.s_kalem) { c("Kalem") }, Arac("silgi", R.drawable.s_silgi) { c("Silgi") },
            Arac("sekil", R.drawable.s_sekil) { c("Şekil") }, Arac("ok", R.drawable.s_ok) { c("Ok") }, Arac("cizgi", R.drawable.s_cizgi) { c("Çizgi") },
            Arac("yazi", R.drawable.s_yazi) { c("Yazı") }, Arac("not", R.drawable.s_not) { c("Not") }, Arac("resim", R.drawable.s_resim) { c("Resim") },
        )
        private val SEKIL_SIMGELERI = listOf(
            Arac("kutu", R.drawable.s_kutu) { c("Kutu") }, Arac("elips", R.drawable.s_daire) { c("Elips") }, Arac("baklava", R.drawable.s_baklava) { c("Eşkenar dörtgen") },
        )

        fun yeni(c: Context) = Intent(c, AkanaEkran::class.java)
        fun ac(c: Context, id: String) = yeni(c).putExtra(ID, id)
    }
}
