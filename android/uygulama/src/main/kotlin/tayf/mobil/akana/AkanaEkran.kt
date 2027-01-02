// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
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
import tayf.cekirdek.tahta.grubuyla
import tayf.cekirdek.tahta.kirpmasiz
import tayf.cekirdek.tahta.siraliCerceveler
import tayf.cekirdek.tahta.cerceveIci
import tayf.cekirdek.tahta.ara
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
import tayf.cekirdek.tahta.SINIR
import tayf.cekirdek.tahta.Kutu
import tayf.cekirdek.tahta.Tani
import tayf.cekirdek.tahta.boyutla
import tayf.cekirdek.tahta.cevir
import tayf.cekirdek.tahta.dagit
import tayf.cekirdek.tahta.hizala
import tayf.cekirdek.tahta.kapsam
import tayf.cekirdek.tahta.olcekle
import tayf.cekirdek.tahta.sekliHazirla
import tayf.cekirdek.tahta.tahtaKur
import tayf.cekirdek.tahta.tasi
import tayf.cekirdek.tahta.uzaklik
import tayf.cekirdek.tahta.zeminYaz
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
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
import tayf.mobil.ortak.etiket
import tayf.mobil.ortak.karoMenu
import tayf.mobil.ortak.karolar
import tayf.mobil.ortak.onayla
import tayf.mobil.ortak.kart
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.satir
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.io.OutputStream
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
    private lateinit var araSerit: LinearLayout
    private lateinit var harita: Harita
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
        s?.getString("aktarilan")?.let { kaydedilen = Aktarma(it) }
        id = s?.getString(ID) ?: intent.getStringExtra(ID) ?: TahtaDepo.yeniId()
        ekranKur(null)
        val gelen = if (s == null) gelenUri() else null
        if (gelen == null && depo.bilgi(id) == null) {
            val n = depo.hepsi().size + 1
            return ac(c("Tahta %d").format(n), Belge(zemin = if (T.koyu) ZEMINLER[3] else ZEMINLER[0]), true)
        }
        diskIs.execute {  // resimli tahta büyük olabilir
            val (sonuc, hata) = try {
                (if (gelen != null) depo.gelen(gelen) else TahtaDepo.Gelen(depo.bilgi(id)?.ad ?: "", depo.oku(id), 0)) to ""
            } catch (e: Dosya.Bozuk) {
                null to if (e.yeniSurum) c("Bu tahta Tayf'ın daha yeni bir sürümünde kaydedilmiş.") else c("Dosya bozuk ya da bir Tayf tahtası değil.")
            } catch (e: TahtaDepo.SvgDosyasi) {
                null to c("SVG çizimleri şimdilik yalnız bilgisayarda açılıyor.")
            } catch (e: IOException) {
                null to c("Dosya açılamadı.")
            } catch (e: SecurityException) {
                null to c("Dosya açılamadı.")
            } catch (e: OutOfMemoryError) {
                null to c("Dosya açılamadı.")
            }
            runOnUiThread {
                if (isDestroyed) return@runOnUiThread
                if (sonuc != null) return@runOnUiThread ac(sonuc.ad.ifEmpty { c("Tahta") }, sonuc.b, false).also {
                    if (gelen != null) sakla(true)
                    if (sonuc.eksik > 0) bildir(c("%d öğe alınamadı: bu türü ya da resmini tanımıyoruz.").format(sonuc.eksik))
                }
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
        s.putString("aktarilan", kaydedilen.tur)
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
        if (gorunum.cokluMu) return if (yon < 0) gorunum.cokluGeri() else Unit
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

    override fun cerceveAdi(n: Int) = c("Çerçeve %d").format(n)
    override fun degisti(b: Belge) {
        adim(b)
        if (gorunum.kirpma != null) seritKur()  // "Kırpmayı geri al" çıksın
    }
    override fun aracBitti(): Boolean {
        if (!aracKalsin) aracSec("sec")
        return !aracKalsin
    }

    override fun bosaBasildi(p: N) {
        val dolu = gorunum.b.ogeler.isNotEmpty()
        karoMenu(c("Buraya ekle"), listOfNotNull(
            Satir(c("Yapıştır"), R.drawable.s_yapistir) { yapistir(p) },
            Satir(c("Hazır şekiller"), R.drawable.s_sablon) { sekilPenceresi(p) },
            if (dolu) Satir(c("Hepsini seç"), R.drawable.s_imlec) { hepsiniSec() } else null,
            Satir(c("Zemin ve kılavuzlar"), R.drawable.s_noktalar) { zeminPenceresi() },
        ), if (dolu) 4 else 3)
    }

    private fun hepsiniSec() = gorunum.secimYaz(gorunum.b.ogeler.filter { !it.kilitli }.map { it.id }.toSet())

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

    /** Yarım kalan yazıyı ya da nokta nokta çizilen çizgiyi bitirir. */
    private fun yaziBitir() {
        gorunum.cokluBitir()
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
            araAcik -> araKapat()
            yazilan != null || gorunum.cokluMu -> yaziBitir()
            gorunum.kirpma != null -> gorunum.kirpmayiBitir()
            panelAcik -> panelAc(false)
            hazirMi && gorunum.secim.isNotEmpty() -> gorunum.secimYaz(emptySet())
            else -> @Suppress("DEPRECATION") super.onBackPressed()
        }
    }

    private fun ayrac() = View(this).apply { setBackgroundColor(T.CIZGI) }

    private fun ekranKur(eski: Gorunum?) {
        gorunum = Gorunum(this, this)
        gorunum.altPay = dp(64)
        harita = Harita(this, gorunum)
        tercih().let {
            gorunum.izgara = it.getBoolean("akana_izgara", true)
            gorunum.oturtma = it.getBoolean("akana_oturt", false)
            gorunum.kilavuzlu = it.getBoolean("akana_kilavuz", true)
            gorunum.duzelt = it.getBoolean("akana_duzelt", false)
            harita.acik = it.getBoolean("akana_harita", true)
            aracKalsin = it.getBoolean("akana_kal", false)
        }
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
        araSeridiKur()
        kokKur(dizi(true) {
            addView(ust, yer(DOLU, SARMA))
            addView(ayrac(), yer(DOLU, 1))
            addView(FrameLayout(context).apply {
                addView(gorunum, FrameLayout.LayoutParams(DOLU, DOLU))
                addView(harita, FrameLayout.LayoutParams(dp(112), dp(84), Gravity.TOP or Gravity.END).apply { setMargins(0, dp(10), dp(10), 0) })
                harita.elevation = dp(3f)
                harita.outlineProvider = object : android.view.ViewOutlineProvider() {
                    override fun getOutline(v: View, o: android.graphics.Outline) = o.setRoundRect(0, 0, v.width, v.height, dp(10f))
                }
                harita.clipToOutline = true
                addView(serit, FrameLayout.LayoutParams(SARMA, SARMA, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply { setMargins(dp(10), 0, dp(10), dp(10)) })
            }, yer(DOLU, 0, 1f))
            addView(altlar, yer(DOLU, SARMA))
            addView(yaziSerit, yer(DOLU, SARMA))
            addView(araSerit, yer(DOLU, SARMA))
        }, T.CUBUK)
        if (eski != null && hazirMi) {
            gorunum.stil = eski.stil
            gorunum.notRengi = eski.notRengi
            gorunum.arac = eski.arac
            if (eski.fosfor) gorunum.fosforSec(true)
            gorunum.stil = eski.stil
            gorunum.oburKalem = eski.oburKalem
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
        if (!::araSerit.isInitialized) return
        val yaziyor = yazilan != null
        altlar.visibility = if (yaziyor || araAcik) View.GONE else View.VISIBLE
        araSerit.visibility = if (araAcik && !yaziyor) View.VISIBLE else View.GONE
        yaziSerit.visibility = if (yaziyor) View.VISIBLE else View.GONE
        for (i in 0 until araclar.childCount) (araclar.getChildAt(i) as FrameLayout).run {
            val secili = tag == gorunum.arac || tag == "sekil" && (gorunum.arac in SEKILLER || gorunum.arac == "cerceve")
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
        if (!yaziyor && !araAcik && hazirMi) {
            val ic = dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(6), dp(3), dp(6), dp(3))
                if (gorunum.cokluMu) cokluSeridi(this) else if (gorunum.kirpma != null) kirpmaSeridi(this) else if (gorunum.secim.isNotEmpty()) secimSeridi(this) else aracSeridi(this)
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
                simge(R.drawable.s_ogeler, c("Hepsini seç")) { hepsiniSec() }
                simge(R.drawable.s_sigdir, c("Ekrana sığdır")) { gorunum.hepsiniSigdir() }
                simge(R.drawable.s_sablon, c("Hazır şekiller")) { sekilPenceresi(gorunum.ortasi) }
            }
            "silgi" -> addView(yazi(c("Silmek istediklerinin üstünden geç"), 13f, T.YAZI2).apply {
                gravity = Gravity.CENTER
                setPadding(dp(12), 0, dp(12), 0)
            }, yer(SARMA, dp(40)))
            else -> {
                if (a in SEKILLER || a == "cerceve") {
                    for ((k, s, ad) in SEKIL_SIMGELERI) simge(s, ad(), a == k) { aracSec(k) }
                    simge(R.drawable.s_cerceve, c("Çerçeve"), a == "cerceve") { aracSec("cerceve") }
                    simge(R.drawable.s_sablon, c("Hazır şekiller")) { sekilPenceresi(gorunum.ortasi) }
                    bolme()
                }
                if (a == "kalem") {
                    simge(R.drawable.s_vurgu, c("Fosforlu kalem"), gorunum.fosfor) {
                        gorunum.fosforSec(!gorunum.fosfor)
                        seritKur()
                    }
                    if (!gorunum.fosfor) simge(R.drawable.s_degnek, c("Şekli düzelt"), gorunum.duzelt) {
                        gorunum.duzelt = !gorunum.duzelt
                        ayarYaz("akana_duzelt", gorunum.duzelt)
                        seritKur()
                        if (gorunum.duzelt) bildir(c("Elle çizdiğin kutu, daire, üçgen, çizgi ve ok düzgün şekle döner. Geri al, kendi çizgini getirir."))
                    }
                    bolme()
                }
                if (a != "cerceve") renkler(if (a == "not") "dolgu" else "cizgi", dp(36))
                if (a != "cerceve") bolme()
                if (a != "kalem" && a != "yazi") simge(R.drawable.s_igne, c("Aracı bırakma"), aracKalsin) {
                    aracKalsin = !aracKalsin
                    ayarYaz("akana_kal", aracKalsin)
                    seritKur()
                    bildir(if (aracKalsin) c("Arka arkaya çizersin; bitince başka araç seç.") else c("Her şekilden sonra Seç aracına döner."))
                }
                if (a != "cerceve") simge(R.drawable.s_faderler, c("Görünüm"), panelAcik) { panelAc(!panelAcik) }
            }
        }
    }

    private fun secimSeridi(L: LinearLayout) = L.run {
        val S = gorunum.secililer
        val o = S.singleOrNull()
        if (S.any { it.tur != "cerceve" }) simge(R.drawable.s_palet, c("Görünüm"), panelAcik) { panelAc(!panelAcik) }
        if (o != null && o.tur != "resim" && o.tur != "kalem") simge(R.drawable.s_yazi, if (o.tur == "cerceve") c("Adını değiştir") else c("Yazısını yaz")) { yaz(o, o.orta) }
        if (o?.tur == "resim") simge(R.drawable.s_kirp, c("Resmi kırp")) { gorunum.kirpmayaBasla(o.id) }
        if (o?.tur == "cerceve") simge(R.drawable.s_sunum, c("Sunumu buradan başlat")) { sunum() }
        bolme()
        simge(R.drawable.s_kopyala, c("Çoğalt")) { cogalt() }
        if (S.size > 1) simge(R.drawable.s_hiza_sol, c("Hizala ve dağıt")) { hizaPenceresi() }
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
        simge(R.drawable.s_diger, c("Öğe işlemleri")) { ogeMenusu() }
        bolme()
        simge(R.drawable.s_sil, c("Sil")) { adim(gorunum.b.sil(gorunum.secim), emptySet()) }
    }

    private fun cokluSeridi(L: LinearLayout) = L.run {
        addView(yazi(c("Her dokunuş bir nokta koyar"), 13f, T.YAZI2).apply {
            gravity = Gravity.CENTER
            setPadding(dp(8), 0, dp(10), 0)
        }, yer(SARMA, dp(44)))
        addView(dugme(c("Bitir"), true) { gorunum.cokluBitir() }, yer(SARMA, dp(38)))
    }

    private fun kirpmaSeridi(L: LinearLayout) = L.run {
        val o = gorunum.secililer.singleOrNull()
        addView(yazi(c("Kenarlardan çek, içinden kaydır"), 13f, T.YAZI2).apply {
            gravity = Gravity.CENTER
            setPadding(dp(8), 0, dp(6), 0)
        }, yer(SARMA, dp(44)))
        if (o?.kirp != null) simge(R.drawable.s_sifirla, c("Kırpmayı geri al")) { adim(gorunum.b.degistir(listOf(kirpmasiz(o)))); seritKur() }
        addView(dugme(c("Bitti"), true) { gorunum.kirpmayiBitir() }, yer(SARMA, dp(38)).bosluk(sol = dp(4)))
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
        if (o.kagit) return k in listOf("dolgu", "tip", "boy", "hiza", "dikey", "cizgi", "opaklik")
        if (o.tur == "cerceve") return false
        return when (k) {
            "cizgi" -> o.tur != "resim"
            "dolgu", "doku" -> sekil || o.kapali
            "kalinlik" -> sekil || o.tur in listOf("cizgi", "ok", "kalem")
            "stil", "puruz" -> sekil || o.tur == "cizgi" || o.tur == "ok"
            "yuvarlak" -> o.tur in listOf("kutu", "baklava", "cizgi", "ok")
            "dik", "uc" -> o.tur == "ok"
            "dikey" -> sekil && o.metin.isNotEmpty()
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
        val fosforlu = gorunum.fosfor && gorunum.secim.isEmpty()
        val L = if (fosforlu) Gorunum.FOSFORLAR else if (k == "cizgi") (if (koyu) ACIKLAR else KOYULAR) else (if (ornek.all { it.kagit }) emptyList() else listOf("")) + if (koyu) KOYU_DOLGULAR else DOLGULAR
        val simdi = ornek.firstOrNull { ilgili(k, it) }?.let { if (k == "cizgi") it.cizgi else it.dolgu }
        val adlar = if (fosforlu) fosforAdlari() else if (k == "cizgi") renkAdlari() else listOf("" to c("Dolgusuz")).filter { "" in L }.map { it.second } + dolguAdlari()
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
        val ozel = simdi?.takeIf { it.isNotEmpty() && it !in L }
        addView(View(context).apply {
            background = LayerDrawable(arrayOf(
                GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    setStroke(dp(2), if (ozel != null) T.VURGU else Color.TRANSPARENT)
                },
                if (ozel != null) Nokta(ozel, T.YAZI2, true, resources.displayMetrics.density) else GradientDrawable().apply {
                    shape = GradientDrawable.OVAL
                    gradientType = GradientDrawable.SWEEP_GRADIENT
                    colors = intArrayOf(Color.RED, Color.YELLOW, Color.GREEN, Color.CYAN, Color.BLUE, Color.MAGENTA, Color.RED)
                },
            )).apply {
                setLayerSize(0, dp(30), dp(30))
                setLayerSize(1, dp(21), dp(21))
                setLayerGravity(0, Gravity.CENTER)
                setLayerGravity(1, Gravity.CENTER)
            }
            isSelected = ozel != null
            contentDescription = c("Başka renk")
            dugmeOl { renkSor((simdi ?: "").ifEmpty { "#4f8fe8" }) { r -> ayarla(k) { if (k == "cizgi") it.copy(cizgi = r) else it.copy(dolgu = r) } } }
        }, yer(en, dp(42)))
    }

    private fun renkSor(ilk: String, tamam: (String) -> Unit) {
        lateinit var secici: RenkSecici
        val ornek = GradientDrawable().apply {
            cornerRadius = dp(14f)
            setColor(Color.parseColor(ilk))
        }
        var elle = true
        val kutu = EditText(this).apply {
            setText(ilk)
            setTextColor(T.YAZI)
            textSize = 16f
            isSingleLine = true
            contentDescription = c("Renk kodu")
            filters = arrayOf(InputFilter.LengthFilter(7))
            background = yuvarlak(T.GIRDI, 14f, T.CIZGI)
            setPadding(dp(14), dp(12), dp(14), dp(12))
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun afterTextChanged(s: Editable) {
                    if (!elle || !Regex("#?[0-9a-fA-F]{6}").matches(s)) return
                    secici.yaz("#" + s.toString().removePrefix("#"))
                    ornek.setColor(Color.parseColor(secici.renk))
                }
            })
        }
        secici = RenkSecici(this, ilk) { r ->
            ornek.setColor(Color.parseColor(r))
            elle = false
            kutu.setText(r)
            elle = true
        }
        AltPencere(this, c("Renk")) { p ->
            addView(secici, yer(DOLU, dp(240)))
            addView(dizi(false) {
                addView(View(context).apply { background = ornek }, yer(dp(48), dp(48)).bosluk(sag = dp(10)))
                addView(kutu, yer(0, dp(48), 1f))
            }, yer(DOLU, SARMA).bosluk(ust = dp(16)))
            addView(pencereDugmeleri(dugme(c("Vazgeç")) { p.kapat() }, dugme(c("Uygula"), true) {
                p.kapat()
                tamam(secici.renk)
            }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
        }.ac()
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
        secmeli("dikey", c("Dikey hiza"), listOf("ust" to c("Üst"), "orta" to c("Ortada"), "alt" to c("Alt")), { it.dikey }, { x, v -> x.copy(dikey = v) })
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
        val b = gorunum.b
        val cerceve = b.ogeler.count { it.tur == "cerceve" }
        menu(
            ad,
            if (b.ogeler.isEmpty()) emptyList() else listOf(
                Satir(c("Sunumu başlat"), R.drawable.s_sunum, aciklama = if (cerceve > 0) c("%d çerçeve sırayla, tam ekran").format(cerceve) else c("Tahtanın tamamı. Çerçeve koyarsan her biri bir sayfa olur.")) { sunum() },
                Satir(c("Tahtada ara") + "...", R.drawable.s_ara) { araAc() },
                Satir(c("Öğe listesi") + "...", R.drawable.s_ogeler, deger = "${b.ogeler.size}") { ogeListesi() },
            ),
            listOfNotNull(
                Satir(c("Zemin ve kılavuzlar") + "...", R.drawable.s_noktalar) { zeminPenceresi() },
                Satir(c("Adını değiştir") + "...", R.drawable.s_yazi) { adDegistir() },
                if (b.ogeler.any { it.kilitli }) Satir(c("Kilitleri aç"), R.drawable.s_kilit) { adim(b.copy(ogeler = b.ogeler.map { if (it.kilitli) it.copy(kilitli = false) else it })) } else null,
            ),
            if (b.ogeler.isEmpty()) emptyList() else listOf(Satir(c("Tahtayı temizle"), R.drawable.s_sil, tehlike = true) { adim(b.copy(ogeler = emptyList()), emptySet()) }),
            hizli = listOf(
                Satir(c("Ekrana sığdır"), R.drawable.s_sigdir) { gorunum.hepsiniSigdir() },
                Satir(c("Yapıştır"), R.drawable.s_yapistir) { yapistir(gorunum.ortasi) },
                Satir(c("Hazır şekiller"), R.drawable.s_sablon) { sekilPenceresi(gorunum.ortasi) },
            ),
        )
    }

    private fun zeminPenceresi() {
        AltPencere(this, c("Zemin ve kılavuzlar")) { p ->
            addView(etiket(c("Tahtanın rengi")))
            addView(dizi(false) {
                for ((i, z) in ZEMINLER.withIndex()) addView(View(context).apply {
                    background = dalga(yuvarlak(Color.parseColor(z), 12f, if (z == gorunum.b.zemin) T.VURGU else T.CIZGI), 12f)
                    contentDescription = zeminAdlari()[i]
                    dugmeOl {
                        p.kapat()
                        gorunum.stil = gorunum.stil.copy(cizgi = uyan(gorunum.stil.cizgi, z), dolgu = uyan(gorunum.stil.dolgu, z))
                        gorunum.oburKalem = gorunum.oburKalem.copy(cizgi = uyan(gorunum.oburKalem.cizgi, z), dolgu = uyan(gorunum.oburKalem.dolgu, z))
                        adim(gorunum.b.zeminYaz(z))
                        seritKur()
                    }
                }, yer(0, dp(56), 1f).bosluk(sag = if (i < ZEMINLER.size - 1) dp(8) else 0))
            })
            addView(kart(listOf(
                Satir(c("Noktalı zemin"), R.drawable.s_noktalar, anahtar = gorunum.izgara) {
                    gorunum.izgara = !gorunum.izgara
                    ayarYaz("akana_izgara", gorunum.izgara)
                },
                Satir(c("Hizalama kılavuzları"), R.drawable.s_hiza_orta, aciklama = c("Taşırken öbür öğelerle hizaya gelince çizgi çıkar."), anahtar = gorunum.kilavuzlu) {
                    gorunum.kilavuzlu = !gorunum.kilavuzlu
                    ayarYaz("akana_kilavuz", gorunum.kilavuzlu)
                },
                Satir(c("Noktalara oturt"), R.drawable.s_igne, aciklama = c("Çizdiğin ve taşıdığın her şey en yakın noktaya gelir."), anahtar = gorunum.oturtma) {
                    gorunum.oturtma = !gorunum.oturtma
                    ayarYaz("akana_oturt", gorunum.oturtma)
                },
                Satir(c("Küçük harita"), R.drawable.s_harita, aciklama = c("Tahta ekrana sığmayınca köşede görünür."), anahtar = harita.acik) {
                    harita.acik = !harita.acik
                    ayarYaz("akana_harita", harita.acik)
                },
            ).map { satir(it, p::kapat) }), yer(DOLU, SARMA).bosluk(ust = dp(16)))
        }.ac()
    }

    private var aracKalsin = false
    private fun ayarYaz(ad: String, v: Boolean) = tercih().edit().putBoolean(ad, v).apply()

    // ---------- öğe işleri ----------

    private fun ogeMenusu() {
        val S = gorunum.secililer
        val b = gorunum.b
        val s = gorunum.secim
        val sekilli = S.filter { it.tur in SEKILLER }
        menu(
            c("Öğe işlemleri"),
            listOfNotNull(
                Satir(c("Sırala") + "...", R.drawable.s_katmanlar) {
                    karoMenu(c("Sırala"), listOf(
                        Satir(c("En öne getir"), R.drawable.s_en_on) { adim(b.sirala(s, 2)) },
                        Satir(c("Öne getir"), R.drawable.s_yukari) { adim(b.sirala(s, 1)) },
                        Satir(c("Arkaya gönder"), R.drawable.s_asagi) { adim(b.sirala(s, -1)) },
                        Satir(c("En arkaya gönder"), R.drawable.s_en_arka) { adim(b.sirala(s, -2)) },
                    ), 4)
                },
                if (sekilli.isEmpty()) null else Satir(c("Şekli değiştir") + "...", R.drawable.s_sekil) {
                    karoMenu(c("Şekli değiştir"), SEKIL_SIMGELERI.map { (k, simge, ad) ->
                        Satir(ad(), simge, secili = sekilli.all { it.tur == k }) { adim(b.degistir(sekilli.map { sigdir(it.copy(tur = k, kagit = false)) })) }
                    })
                },
                if (S.any { it.tur == "kalem" }) Satir(c("Kalem izini şekle çevir"), R.drawable.s_degnek) { sekleCevir() } else null,
                Satir(c("Yer ve ölçü") + "...", R.drawable.s_olcu) { olcuPenceresi() },
                S.singleOrNull()?.let { o -> Satir(c("Bağlantı") + "...", R.drawable.s_baglanti, deger = if (o.adres.isEmpty()) "" else c("Var")) { baglantiPenceresi(o) } },
            ),
            listOf(
                Satir(c("Yatay çevir"), R.drawable.s_ayna_x) { cevir(0) },
                Satir(c("Dikey çevir"), R.drawable.s_ayna_y) { cevir(1) },
                Satir(c("Seçileni sığdır"), R.drawable.s_sigdir) { gorunum.sigdir(S) },
                Satir(c("Şekillerime ekle") + "...", R.drawable.s_sablon) { sekilEkle() },
            ),
            hizli = listOfNotNull(
                Satir(c("Kopyala"), R.drawable.s_kopyala) { kopyala() },
                Satir(c("Kes"), R.drawable.s_makas) {
                    kopyala()
                    adim(b.sil(s), emptySet())
                },
                Satir(c("Biçimi kopyala"), R.drawable.s_damlalik) {
                    bicim = S[0]
                    bildir(c("Biçim kopyalandı. Başka öğeleri seçip “Biçimi yapıştır”a dokun."))
                },
                bicim?.let { x -> Satir(c("Biçimi yapıştır"), R.drawable.s_firca) { adim(b.degistir(S.map { bicimle(it, x) })) } },
            ),
        )
    }

    private var bicim: Oge? = null

    private fun sunum() {
        yaziBitir()
        gorunum.kirpmayiBitir()
        if (gorunum.b.ogeler.isNotEmpty()) acikSunum = Sunum(this, gorunum.b, gorunum.secim.singleOrNull()).apply { ac() }
    }

    internal var acikSunum: Sunum? = null
        private set

    // ---------- arama, öğe listesi ----------

    private var araAcik = false
    private lateinit var araKutusu: EditText
    private lateinit var araSayi: TextView
    private var araSira = 0

    private fun araSeridiKur() {
        araSayi = yazi("", 13f, T.YAZI2).apply {
            gravity = Gravity.CENTER
            minWidth = dp(44)
        }
        araKutusu = EditText(this).apply {
            setTextColor(T.YAZI)
            setHintTextColor(T.YAZI3)
            hint = c("Tahtada ara")
            textSize = 16f
            isSingleLine = true
            imeOptions = EditorInfo.IME_ACTION_SEARCH or EditorInfo.IME_FLAG_NO_EXTRACT_UI
            filters = arrayOf(InputFilter.LengthFilter(200))
            background = yuvarlak(T.GIRDI, 10f, T.CIZGI)
            setPadding(dp(14), dp(10), dp(14), dp(10))
            setOnEditorActionListener { _, _, _ -> araGit(1); true }
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun afterTextChanged(s: Editable) {
                    araSira = 0
                    if (araAcik) araGit(0)
                }
            })
        }
        araSerit = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(T.PANEL)
            setPadding(dp(12), dp(10), dp(4), dp(10))
            addView(araKutusu, yer(0, SARMA, 1f))
            addView(araSayi)
            addView(simgeDugme(R.drawable.s_yukari, c("Önceki")) { araGit(-1) }, yer(dp(40), dp(44)))
            addView(simgeDugme(R.drawable.s_asagi, c("Sonraki")) { araGit(1) }, yer(dp(40), dp(44)))
            addView(simgeDugme(R.drawable.s_carpi, c("Aramayı kapat")) { araKapat() }, yer(dp(40), dp(44)))
        }
    }

    private fun araAc() {
        aracSec("sec")
        araAcik = true
        araKutusu.setText("")
        seritKur()
        araKutusu.requestFocus()
        araKutusu.post { getSystemService(InputMethodManager::class.java).showSoftInput(araKutusu, InputMethodManager.SHOW_IMPLICIT) }
    }

    private fun araKapat() {
        araAcik = false
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(araKutusu.windowToken, 0)
        araKutusu.clearFocus()
        seritKur()
    }

    private fun araGit(yon: Int) {
        val L = gorunum.b.ara(araKutusu.text.toString())
        araSayi.text = if (L.isEmpty()) (if (araKutusu.text.isBlank()) "" else c("Yok")) else {
            araSira = (araSira + yon).mod(L.size)
            "${araSira + 1}/${L.size}"
        }
        if (L.isEmpty()) return gorunum.secimYaz(emptySet())
        gorunum.secimYaz(setOf(L[araSira]))
        gorunum.bul(gorunum.b.bul(L[araSira])!!)
    }

    private fun yerAdi(o: Oge) = o.metin.trim().substringBefore('\n').take(40).ifEmpty { turAdi(o) }
    private fun turAdi(o: Oge) = if (o.kagit) c("Not") else when (o.tur) {
        "kutu" -> c("Kutu"); "elips" -> c("Elips"); "baklava" -> c("Eşkenar dörtgen"); "ok" -> c("Ok"); "cizgi" -> c("Çizgi")
        "kalem" -> c("Kalem"); "yazi" -> c("Yazı"); "resim" -> c("Resim"); else -> c("Çerçeve")
    }
    private fun turSimgesi(o: Oge) = if (o.kagit) R.drawable.s_not else when (o.tur) {
        "kutu" -> R.drawable.s_kutu; "elips" -> R.drawable.s_daire; "baklava" -> R.drawable.s_baklava; "ok" -> R.drawable.s_ok; "cizgi" -> R.drawable.s_cizgi
        "kalem" -> R.drawable.s_kalem; "yazi" -> R.drawable.s_yazi; "resim" -> R.drawable.s_resim; else -> R.drawable.s_cerceve
    }

    /** En üstteki başta; dokununca seçer ve gösterir. */
    private fun ogeListesi() {
        val L = gorunum.b.ogeler.reversed()
        menu(c("Öğe listesi"), L.take(LISTE_SINIRI).map { o ->
            Satir(yerAdi(o), turSimgesi(o), deger = if (o.kilitli) c("Kilitli") else "", secili = o.id in gorunum.secim) {
                aracSec("sec")
                if (!o.kilitli) gorunum.secimYaz(gorunum.b.grubuyla(setOf(o.id)))
                yereGit(o)
            }
        }, altBaslik = if (L.size > LISTE_SINIRI) c("En üstteki %d öğe gösteriliyor").format(LISTE_SINIRI) else c("En üstteki başta. Dokununca tahtada gösterir."))
    }

    private fun yereGit(o: Oge) = if (o.tur == "cerceve") gorunum.sigdir(listOf(o)) else gorunum.bul(o)

    // ---------- bağlantı ----------

    private fun baglantiPenceresi(o: Oge) {
        val kutu = EditText(this).apply {
            setText(if (o.adres.startsWith("oge:") || o.adres.startsWith("dosya:")) "" else o.adres)
            setTextColor(T.YAZI)
            setHintTextColor(T.YAZI3)
            hint = "ornek.com"
            textSize = 16f
            isSingleLine = true
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            filters = arrayOf(InputFilter.LengthFilter(2000))
            background = yuvarlak(T.GIRDI, 14f, T.CIZGI)
            setPadding(dp(16), dp(14), dp(16), dp(14))
        }
        val yerler = gorunum.b.let { b -> b.siraliCerceveler() + b.ogeler.filter { it.tur != "cerceve" && it.metin.isNotBlank() } }.filter { it.id != o.id }.take(LISTE_SINIRI)
        fun yaz(a: String) {
            if (a != o.adres) adim(gorunum.b.degistir(listOf(o.copy(adres = a))))
        }
        AltPencere(this, c("Bağlantı"), c("Öğenin köşesindeki simgeye dokununca açılır.")) { p ->
            addView(etiket(c("İnternet adresi")))
            addView(kutu, yer(DOLU, SARMA))
            val kaldir = dugme(c("Bağlantıyı kaldır")) { p.kapat(); yaz("") }
            val kaydet = dugme(c("Kaydet"), true) {
                val a = Dosya.adresYazilan(kutu.text.toString()).takeIf { !it.startsWith("dosya:") } ?: ""
                if (a.isEmpty()) bildir(c("Bu adres anlaşılmadı. Örnek: ornek.com")) else {
                    p.kapat()
                    yaz(a)
                }
            }
            addView(if (o.adres.isEmpty()) pencereDugmeleri(kaydet) else pencereDugmeleri(kaldir, kaydet), yer(DOLU, SARMA).bosluk(ust = dp(12)))
            if (yerler.isNotEmpty()) {
                addView(etiket(c("Ya da tahtada bir yer")), yer(DOLU, SARMA).bosluk(ust = dp(20)))
                addView(kart(yerler.map { y -> satir(Satir(yerAdi(y), turSimgesi(y), secili = o.adres == "oge:${y.id}") { yaz("oge:${y.id}") }, p::kapat) }), yer(DOLU, SARMA))
            }
        }.ac()
    }

    /** Yalnız internet ve e-posta adresi dışarıda açılır; Dosya.oku başkasını zaten almaz. */
    override fun baglantiyaGit(o: Oge) {
        val a = o.adres
        if (a.startsWith("oge:")) {
            val h = a.substring(4).toIntOrNull()?.let(gorunum.b::bul) ?: return bildir(c("Bağlandığı öğe silinmiş."))
            gorunum.secimYaz(setOf(h.id))
            return yereGit(h)
        }
        if (a.startsWith("dosya:", true)) return bildir(c("Bu bağlantı bilgisayardaki bir dosyaya gidiyor, telefonda açılmaz."))
        val u = Uri.parse(a).normalizeScheme()
        if (u.scheme !in listOf("http", "https", "mailto")) return
        try {
            startActivity(Intent(if (u.scheme == "mailto") Intent.ACTION_SENDTO else Intent.ACTION_VIEW, u))
        } catch (e: ActivityNotFoundException) {
            bildir(c("Telefonda bunu açacak uygulama yok."))
        }
    }

    private fun bicimle(o: Oge, x: Oge): Oge {
        fun <A> al(k: String, benim: A, onun: A) = if (ilgili(k, o) && ilgili(k, x)) onun else benim
        var y = o.copy(
            cizgi = al("cizgi", o.cizgi, x.cizgi), dolgu = al("dolgu", o.dolgu, x.dolgu).ifEmpty { if (o.kagit) o.dolgu else "" }, doku = al("doku", o.doku, x.doku),
            kalinlik = al("kalinlik", o.kalinlik, x.kalinlik), stil = al("stil", o.stil, x.stil), puruz = al("puruz", o.puruz, x.puruz), yuvarlak = al("yuvarlak", o.yuvarlak, x.yuvarlak),
            dik = al("dik", o.dik, x.dik), ucBas = al("uc", o.ucBas, x.ucBas), ucSon = al("uc", o.ucSon, x.ucSon), tip = al("tip", o.tip, x.tip), boy = al("boy", o.boy, x.boy),
            hiza = al("hiza", o.hiza, x.hiza), dikey = al("dikey", o.dikey, x.dikey), opaklik = al("opaklik", o.opaklik, x.opaklik),
        )
        if (y.dik != o.dik) y = y.noktali(listOf(o.mutlak.first(), o.mutlak.last())).copy(dirsek = 0.0)
        return if (ilgili("tip", o)) sigdir(y) else y
    }

    /** Seçili kalem izlerini benzedikleri şekle çevirir. */
    private fun sekleCevir() {
        var b = gorunum.b
        for (o in gorunum.secililer) if (o.tur == "kalem" && b.bul(o.id) != null) b = Tani.cevir(b, o.id, gorunum::bagBul) ?: b
        if (b == gorunum.b) bildir(c("Bu iz bir şekle benzemiyor.")) else adim(b)
    }

    private fun cevir(i: Int) {
        val s = gorunum.secim
        val b0 = gorunum.b
        if (gorunum.secililer.none { it.resim != null }) return adim(b0.cevir(s, i))
        arkada(c("Resim çevrilemedi.")) {
            val b = b0.cevir(s, i).let { y -> y.copy(ogeler = y.ogeler.map { if (it.id in s && it.resim != null) it.copy(resim = TahtaDepo.aynala(it.resim!!, i)) else it }) };
            { if (gorunum.b === b0) adim(b) }
        }
    }

    private fun hizaPenceresi() = AltPencere(this, c("Hizala ve dağıt")) { _ ->
        val L = HIZALAR.map { (k, simge, ad) ->
            Satir(ad(), simge) {
                val (i, oran) = k.split(" ").let { it[0].toInt() to it[1].toDoubleOrNull() }
                adim(if (oran == null) gorunum.b.dagit(gorunum.secim, i) else gorunum.b.hizala(gorunum.secim, i, oran))
            }
        }
        // pencere açık kalır: art arda iki yönde hizalanır
        addView(karolar(L.take(6), 3) {}, yer(DOLU, SARMA))
        addView(karolar(L.drop(6), 2) {}, yer(DOLU, SARMA).bosluk(ust = dp(8)))
    }.ac()

    /** Seçimin yerini, ölçüsünü ve açısını sayıyla yazmak için; masaüstündeki OlcuPenceresi. Çoklu seçim oranını koruyarak büyür. */
    private fun olcuPenceresi() {
        val S = gorunum.secililer
        val tek = S.singleOrNull()
        val k = tek?.let { Kutu(it.x, it.y, it.x + it.w, it.y + it.h) } ?: kapsam(S)!!
        val en = k.x1 - k.x0
        val boy = k.y1 - k.y0
        val alanlar = ArrayList<Pair<EditText, Double>>()
        AltPencere(this, c("Yer ve ölçü")) { p ->
            fun satir(vararg L: Triple<String, Double, Boolean>) = addView(dizi(false) {
                for ((n, x) in L.withIndex()) addView(dizi(true) {
                    val (ad, deger, acik) = x
                    addView(yazi(ad, 13f, T.YAZI3))
                    val q = EditText(context).apply {
                        setText(java.math.BigDecimal(deger).setScale(1, java.math.RoundingMode.HALF_UP).stripTrailingZeros().toPlainString())
                        setTextColor(if (acik) T.YAZI else T.YAZI3)
                        textSize = 16f
                        isSingleLine = true
                        isEnabled = acik
                        contentDescription = ad
                        inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL or InputType.TYPE_NUMBER_FLAG_SIGNED
                        filters = arrayOf(InputFilter.LengthFilter(9))
                        background = yuvarlak(T.GIRDI, 10f, T.CIZGI)
                        setPadding(dp(14), dp(10), dp(14), dp(10))
                    }
                    addView(q, yer(DOLU, SARMA).bosluk(ust = dp(4)))
                    alanlar += q to (q.text.toString().toDoubleOrNull() ?: 0.0)
                }, yer(0, SARMA, 1f).bosluk(sol = if (n > 0) dp(10) else 0, alt = dp(12)))
            }, yer(DOLU, SARMA))
            satir(Triple(c("Soldan"), k.x0, true), Triple(c("Üstten"), k.y0, true))
            satir(Triple(c("Genişlik"), en, en >= 1 && tek?.tur != "yazi"), Triple(c("Yükseklik"), boy, boy >= 1 && tek != null && tek.tur != "yazi"), Triple(c("Açı"), tek?.aci ?: 0.0, tek != null && tek.noktalar.isEmpty() && tek.tur != "cerceve"))
            addView(pencereDugmeleri(dugme(c("Uygula"), true) {
                // dokunulmayan değer yuvarlanmasın diye yalnız değişenler yazılır
                val yeni = alanlar.map { (q, ilk) -> q.text.toString().toDoubleOrNull()?.coerceIn(-SINIR, SINIR) ?: ilk }
                val fark = alanlar.mapIndexed { i, (_, ilk) -> yeni[i] - ilk }
                p.kapat()
                val L = if (tek != null) {
                    var o: Oge = tek
                    if (fark[2] != 0.0 || fark[3] != 0.0) o = boyutla(o, if (fark[2] != 0.0) max(1.0, yeni[2]) else o.w, if (fark[3] != 0.0) max(1.0, yeni[3]) else o.h)
                    listOf(sigdir(if (fark[4] != 0.0) o.copy(aci = yeni[4].mod(360.0)) else o))
                } else if (fark[2] != 0.0) S.map { olcekle(it, max(1.0, yeni[2]) / en, N(k.x0, k.y0)) } else S
                var b = gorunum.b
                if (tek?.tur == "cerceve") b = b.tasi(b.icindekiler(setOf(tek.id)) - tek.id, fark[0], fark[1])
                adim(b.degistir(L.map { it.copy(x = it.x + fark[0], y = it.y + fark[1]) }))
            }), yer(DOLU, SARMA))
        }.ac()
    }

    // ---------- pano ----------

    private fun secilenler(): List<Oge> = gorunum.b.let { b -> (gorunum.secim + b.icindekiler(gorunum.secim)).let { s -> b.ogeler.filter { it.id in s } } }

    private fun kopyala() {
        val L = secilenler()
        pano = Belge(L, gorunum.b.zemin)
        val s = L.map { it.metin }.filter { it.isNotEmpty() }.joinToString("\n").take(20_000)
        getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText(PANO, s.ifEmpty { "Tayf" }))
    }

    /** Tahtadan kopyalanan öğeler, yoksa panodaki resim ya da yazı. */
    private fun yapistir(p: N) {
        val k = getSystemService(ClipboardManager::class.java).primaryClip
        val ic = pano
        if (ic != null && (k == null || k.description.label == PANO)) return ortala(ic.ogeler.map { it.copy(cizgi = uyan(it.cizgi, gorunum.b.zemin), dolgu = uyan(it.dolgu, gorunum.b.zemin)) }, p)
        val x = if (k != null && k.itemCount > 0) k.getItemAt(0) else null
        val u = x?.uri?.takeIf { it.scheme == "content" && k!!.description.hasMimeType("image/*") }
        if (u != null) return arkada(c("Yapıştırılamadı.")) {
            val f = depo.foto(u);
            { resimKoy(f) }
        }
        val s = x?.text?.toString()?.take(20_000)?.replace("\r\n", "\n")?.replace("\t", "    ")
        if (s.isNullOrBlank() || k!!.description.label == PANO) return bildir(c("Panoda yapıştırılacak bir şey yok."))
        ortala(listOf(sigdir(gorunum.yaziOgesi(p).copy(metin = s))), p)
    }

    /** Öğeleri p noktasını ortalayarak koyar. */
    private fun ortala(L: List<Oge>, p: N) {
        val m = kapsam(L)?.orta ?: return
        val (b, idler) = gorunum.b.ekle(L.map { it.copy(kilitli = false) }, p.x - m.x, p.y - m.y)
        aracSec("sec")
        adim(b, idler)
    }

    // ---------- hazır şekiller ----------

    private fun sekilPenceresi(p: N) {
        yaziBitir()
        val k = JSONObject(assets.open("akana.json").bufferedReader().use { it.readText() })
        fun liste(a: JSONArray) = (0 until a.length()).map { a.getJSONArray(it) }.map { it.getString(0) to Dosya.oku(it.getJSONObject(1).toString()).ogeler }
        val zemin = gorunum.b.zemin
        AltPencere(this, c("Hazır şekiller")) { w ->
            fun bolum(baslik: String, L: List<Pair<String, List<Oge>>>, sutun: Int, boy: Int, basili: ((Int) -> Unit)? = null, koy: (List<Oge>) -> Unit) {
                addView(etiket(baslik), yer(DOLU, SARMA).bosluk(ust = dp(10)))
                for ((m, sira) in L.chunked(sutun).withIndex()) addView(dizi(false) {
                    for ((n, x) in sira.withIndex()) addView(dizi(true) {
                        if (basili != null) setOnLongClickListener { basili(m * sutun + n); true }
                        val (ad, S) = x
                        gravity = Gravity.CENTER_HORIZONTAL
                        background = dalga(yuvarlak(Color.parseColor(zemin), 12f, T.CIZGI), 12f)
                        contentDescription = c(ad)
                        addView(SekilOrnegi(context, S), yer(DOLU, boy))
                        dugmeOl {
                            w.kapat()
                            koy(S)
                        }
                    }.let { kart -> dizi(true) {
                        addView(kart, yer(DOLU, SARMA))
                        addView(yazi(c(x.first), 11f, T.YAZI2).apply { gravity = Gravity.CENTER; maxLines = 2 }, yer(DOLU, SARMA).bosluk(ust = dp(4)))
                    } }, yer(0, SARMA, 1f).bosluk(sol = if (n > 0) dp(8) else 0, alt = dp(10)))
                    repeat(sutun - sira.size) { addView(View(context), yer(0, 1, 1f).bosluk(sol = dp(8))) }
                }, yer(DOLU, SARMA))
            }
            val kendi = depo.sekiller()
            if (kendi.isNotEmpty()) {
                bolum(c("Şekillerim"), kendi.map { (ad, L) -> ad to L.map { it.copy(cizgi = uyan(it.cizgi, zemin), dolgu = uyan(it.dolgu, zemin)) } }, 4, dp(56), { i ->
                    onayla(c("“%s” silinsin mi?").format(kendi[i].first), c("Tahtadakiler yerinde kalır."), c("Sil")) {
                        w.kapat()
                        sekilleriYaz(kendi.filterIndexed { j, _ -> j != i })
                    }
                }) { ortala(it, bosYer(p)) }
                addView(yazi(c("Silmek için basılı tut."), 12f, T.YAZI3), yer(DOLU, SARMA).bosluk(sol = dp(4)))
            }
            bolum(c("Hazır tahtalar"), liste(k.getJSONArray("tahtalar")).map { (ad, L) -> ad to tahtaKur(L, zemin, ::c).map(::sigdir) }, 3, dp(64)) { tahtaKoy(it) }
            val s = k.getJSONArray("sekiller")
            for (i in 0 until s.length()) bolum(c(s.getJSONArray(i).getString(0)), liste(s.getJSONArray(i).getJSONArray(1)).map { (ad, L) -> ad to sekliHazirla(L, gorunum.stil, zemin, ::c) }, 4, dp(56)) { ortala(it, bosYer(p)) }
        }.ac()
    }

    private fun sekilleriYaz(L: List<Pair<String, List<Oge>>>, sonra: String = "") = try {
        depo.sekilleriYaz(L)
        if (sonra.isNotEmpty()) bildir(sonra) else Unit
    } catch (e: IOException) {
        bildir(c("Şekil saklanamadı. Telefonda yer kalmamış olabilir."))
    }

    private fun sekilEkle() {
        val S = secilenler()
        val idler = S.map { it.id }.toSet()
        adSor(c("Şeklin adı"), S.firstOrNull { it.metin.isNotBlank() }?.let(::yerAdi) ?: c("Şeklim")) { ad ->
            sekilleriYaz(listOf(ad to S.map { o -> o.copy(bas = o.bas?.takeIf { it.id in idler }, son = o.son?.takeIf { it.id in idler }) }) + depo.sekiller(), c("Şekillerine eklendi. Hazır şekillerin başında durur."))
        }
    }

    /** Art arda eklenenler üst üste binmesin. */
    private fun bosYer(p: N): N {
        var q = p
        val dolu = gorunum.b.ogeler.map { it.orta }
        while (dolu.any { uzaklik(it, q) < 15 }) q = N(q.x + 30, q.y + 30)
        return q
    }

    /** Hazır tahtayı koyar; tahta doluysa öbür öğelerin sağına. */
    private fun tahtaKoy(L: List<Oge>) {
        val dolu = kapsam(gorunum.b.ogeler)
        val yeni = kapsam(L)!!
        val (b, idler) = gorunum.b.ekle(L, if (dolu == null) 0.0 else dolu.x1 + 120 - yeni.x0, if (dolu == null) 0.0 else dolu.y0 - yeni.y0)
        aracSec("sec")
        adim(b, emptySet())
        gorunum.sigdir(b.ogeler.filter { it.id in idler })
    }

    private class SekilOrnegi(c: Context, private val L: List<Oge>) : View(c) {
        private val cizer = Cizer { null }
        override fun onDraw(k: Canvas) {
            val s = kapsam(L) ?: return
            val p = dp(8f)
            val n = min(min((width - 2 * p) / max(s.x1 - s.x0, 1.0), (height - 2 * p) / max(s.y1 - s.y0, 1.0)), dp(0.5f).toDouble())
            k.translate(width / 2f, height / 2f)
            k.scale(n.toFloat(), n.toFloat())
            k.translate(-s.orta.x.toFloat(), -s.orta.y.toFloat())
            for (o in L) cizer.ciz(k, o)
        }
    }

    private fun aktarPenceresi() {
        yaziBitir()
        gorunum.kirpmayiBitir()
        if (gorunum.b.ogeler.isEmpty()) return bildir(c("Tahta boş, önce bir şey çiz."))
        val cerceveli = gorunum.b.ogeler.any { it.tur == "cerceve" }
        var i = Aktarma("png")
        AltPencere(this, c("Dışa aktar")) { p ->
            val ic = dizi(true)
            addView(ic, yer(DOLU, SARMA))
            fun ciz(): Unit = ic.run {
                removeAllViews()
                addView(karolar(listOf(
                    Triple("png", c("Resim (PNG)"), R.drawable.s_resim), Triple("pdf", "PDF", R.drawable.s_belge), Triple("svg", "SVG", R.drawable.s_sekil),
                    Triple("tht", c("Tayf tahtası"), R.drawable.s_tahta), Triple("excalidraw", "Excalidraw", R.drawable.s_kalem),
                ).map { (tur, ad, simge) -> Satir(ad, simge, secili = i.tur == tur) { i = i.copy(tur = tur); ciz() } }, 3) {}, yer(DOLU, SARMA).bosluk(alt = dp(12)))
                when (i.tur) {
                    "tht" -> c("Bilgisayardaki Tayf'ta Akana açar, kaldığın yerden sürdürürsün.")
                    "excalidraw" -> c("Excalidraw'da açılır ve orada düzenlenir.")
                    "svg", "pdf" -> c("Ne kadar büyütsen de bozulmaz.")
                    else -> null
                }?.let { addView(yazi(it, 13f, T.YAZI3), yer(DOLU, SARMA).bosluk(sol = dp(4), alt = dp(12))) }
                if (i.tur != "tht" && gorunum.secim.isNotEmpty())
                    addView(Bolmeli(context, listOf(c("Bütün tahta"), if (gorunum.secililer.singleOrNull()?.tur == "cerceve") c("Seçili çerçeve") else c("Seçilenler")), if (i.secili) 1 else 0) { i = i.copy(secili = it == 1); ciz() }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
                if (i.tur == "pdf" && cerceveli && !i.secili)
                    addView(Bolmeli(context, listOf(c("Tek sayfa"), c("Her çerçeve bir sayfa")), if (i.sayfali) 1 else 0) { i = i.copy(sayfali = it == 1) }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
                if (i.tur in listOf("png", "svg", "pdf"))
                    addView(Bolmeli(context, listOf(c("Zeminiyle"), c("Arkası saydam")), if (i.saydam) 1 else 0) { i = i.copy(saydam = it == 1) }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
                addView(pencereDugmeleri(dugme(c("Paylaş")) { p.kapat(); aktar(i, true) }, dugme(if (i.tur == "png") c("Galeriye kaydet") else c("Dosyaya kaydet"), true) { p.kapat(); aktar(i, false) }), yer(DOLU, SARMA).bosluk(ust = dp(4)))
            }
            ciz()
        }.ac()
    }

    internal data class Aktarma(val tur: String, val secili: Boolean = false, val sayfali: Boolean = false, val saydam: Boolean = false)

    private var kaydedilen = Aktarma("tht")  // dosya seçici açıkken

    private fun cerceveSayfasi(b: Belge, o: Oge) = Aktar.Sayfa(b.cerceveIci(o), Kutu(o.x, o.y, o.x + o.w, o.y + o.h))

    internal fun cerceveSayfalari(b: Belge) = b.siraliCerceveler().map { cerceveSayfasi(b, it) }

    /** Seçilen biçimde yazar. Arka planda çağrılır; belge ve seçim o anki olsun diye dışarıdan gelir. */
    internal fun yazdir(i: Aktarma, b: Belge, secim: Set<Int>, c: OutputStream) {
        val secili = i.secili && b.ogeler.any { it.id in secim }
        val S = if (secili) (secim + b.icindekiler(secim)).let { s -> b.ogeler.filter { it.id in s } } else b.ogeler
        val cerceve = if (secili) b.ogeler.filter { it.id in secim }.singleOrNull()?.takeIf { it.tur == "cerceve" } else null
        val sayfa = if (cerceve != null) cerceveSayfasi(b, cerceve) else Aktar.Sayfa(S, null)
        val zemin = if (i.saydam) null else b.zemin
        when (i.tur) {
            "png" -> {
                val r = Cizer.resme(sayfa.ogeler, zemin, 3.0, 4096, sayfa.alan)
                if (!r.compress(Bitmap.CompressFormat.PNG, 100, c)) throw IOException("PNG")
                r.recycle()
            }
            "pdf" -> Aktar.pdf(if (i.sayfali && !secili) cerceveSayfalari(b).ifEmpty { listOf(sayfa) } else listOf(sayfa), zemin, c)
            "svg" -> c.write(Aktar.svg(sayfa, zemin).toByteArray())
            "excalidraw" -> c.write(Aktar.excalidraw(S, b.zemin).toByteArray())
            else -> c.write(Dosya.yaz(b).toByteArray())
        }
    }

    private fun aktar(i: Aktarma, paylas: Boolean) {
        val adi = TahtaDepo.dosyaAdi(ad) + "." + i.tur
        if (!paylas && i.tur != "png") {
            kaydedilen = i
            return sor(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(if (i.tur == "pdf") "application/pdf" else if (i.tur == "svg") "image/svg+xml" else "application/octet-stream").putExtra(Intent.EXTRA_TITLE, adi), KAYDET)
        }
        val b = gorunum.b
        val secim = gorunum.secim
        arkada(if (paylas) c("Dosya hazırlanamadı.") else c("Resim kaydedilemedi. Telefonda yer kalmamış olabilir.")) {
            val f = gecici(adi)
            f.outputStream().buffered().use { yazdir(i, b, secim, it) }
            if (paylas) ({ Saglayici.paylas(this, listOf(f)) }) else {
                Fotograf.galeriye(this, f, adi, "image/png")
                f.delete()
                ({ bildir(c("Galeriye kaydedildi: Pictures/Tayf")) })
            }
        }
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

    @Suppress("DEPRECATION")
    private fun sor(i: Intent, istek: Int) = try {
        startActivityForResult(i, istek)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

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
            val secim = gorunum.secim
            val i = kaydedilen
            arkada(c("Dosya kaydedilemedi.")) {
                (contentResolver.openOutputStream(u, "wt") ?: throw IOException(u.toString())).buffered().use { yazdir(i, b, secim, it) };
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
        private fun fosforAdlari() = listOf(c("Sarı"), c("Yeşil"), c("Pembe"), c("Turuncu"), c("Mavi"), c("Mor"), c("Kırmızı"))
        private fun dolguAdlari() = listOf(c("Kırmızı"), c("Sarı"), c("Yeşil"), c("Turkuaz"), c("Mavi"), c("Mor"))
        private val ARACLAR = listOf(
            Arac("sec", R.drawable.s_imlec) { c("Seç") }, Arac("kalem", R.drawable.s_kalem) { c("Kalem") }, Arac("silgi", R.drawable.s_silgi) { c("Silgi") },
            Arac("sekil", R.drawable.s_sekil) { c("Şekil") }, Arac("ok", R.drawable.s_ok) { c("Ok") }, Arac("cizgi", R.drawable.s_cizgi) { c("Çizgi") },
            Arac("yazi", R.drawable.s_yazi) { c("Yazı") }, Arac("not", R.drawable.s_not) { c("Not") }, Arac("resim", R.drawable.s_resim) { c("Resim") },
        )
        private const val LISTE_SINIRI = 200
        private const val PANO = "tayf-tahta"
        private var pano: Belge? = null  // kopyalanan öğeler; tahtadan tahtaya da taşınır
        private val HIZALAR = listOf(  // eksen ve oran; oranı olmayan aralıkları eşitler
            Arac("0 0", R.drawable.s_hiza_sol) { c("Sola hizala") }, Arac("0 0.5", R.drawable.s_hiza_orta) { c("Yatayda ortala") }, Arac("0 1", R.drawable.s_hiza_sag) { c("Sağa hizala") },
            Arac("1 0", R.drawable.s_hiza_ust) { c("Üste hizala") }, Arac("1 0.5", R.drawable.s_hiza_dikey) { c("Dikeyde ortala") }, Arac("1 1", R.drawable.s_hiza_alt) { c("Alta hizala") },
            Arac("0 -", R.drawable.s_dagit_x) { c("Yatay aralıkları eşitle") }, Arac("1 -", R.drawable.s_dagit_y) { c("Dikey aralıkları eşitle") },
        )
        private val SEKIL_SIMGELERI = listOf(
            Arac("kutu", R.drawable.s_kutu) { c("Kutu") }, Arac("elips", R.drawable.s_daire) { c("Elips") }, Arac("baklava", R.drawable.s_baklava) { c("Eşkenar dörtgen") },
        )

        fun yeni(c: Context) = Intent(c, AkanaEkran::class.java)
        fun ac(c: Context, id: String) = yeni(c).putExtra(ID, id)
    }
}
