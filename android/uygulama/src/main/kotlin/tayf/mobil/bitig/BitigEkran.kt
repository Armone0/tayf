// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.bitig

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.RectF
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.print.PageRange
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintDocumentInfo
import android.print.PrintManager
import android.text.Editable
import android.text.InputFilter
import android.text.InputType
import android.text.TextWatcher
import android.util.LruCache
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.BaseAdapter
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.GridView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Gelen
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.File
import java.io.IOException
import java.util.TreeMap
import java.util.concurrent.Executors
import kotlin.math.max
import kotlin.math.roundToInt

/** PDF görüntüleyici. Başka uygulamadan "birlikte aç" ya da paylaşarak, ana menüden dosya seçerek açılır. Açılan PDF'e yazılmaz. */
class BitigEkran : Activity(), Sayfalar.Dinleyen {
    private lateinit var depo: PdfDepo
    private val is_ = PdfIs()
    private val diskIs = Executors.newSingleThreadExecutor()
    private var kayit: PdfDepo.Kayit? = null
    private var pdf: Pdf? = null
    private var sayfalar: Sayfalar? = null
    private var parolali = false
    private var gece = false
    private var tam = false

    private lateinit var alan: FrameLayout
    private lateinit var bekle: ProgressBar
    private lateinit var ust: FrameLayout
    private lateinit var baslikSerit: LinearLayout
    private lateinit var araSerit: LinearLayout
    private lateinit var baslik: TextView
    private lateinit var araKutusu: EditText
    private lateinit var araSayi: TextView
    private lateinit var alt: FrameLayout
    private lateinit var altSerit: LinearLayout
    private lateinit var secSerit: LinearLayout
    private lateinit var sayfaYazi: TextView
    private lateinit var araDugme: View
    private var kucukler: View? = null

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = PdfDepo(this)
        gece = tercih().getBoolean("bitig_gece", false)
        ekranKur()
        val id = s?.getString(ID) ?: intent.getStringExtra(ID)
        val u = Gelen.uri(this)
        diskIs.execute {
            val hata = try {
                val k = id?.let(depo::bilgi)?.takeIf { depo.dosya(it.id).exists() } ?: if (u != null) depo.gelen(u) else null
                if (k != null) {
                    runOnUiThread { if (!isDestroyed) ac(k, null) }
                    return@execute
                }
                c("Dosya açılamadı.")
            } catch (e: PdfDepo.PdfDegil) {
                c("Bu dosya PDF değil.")
            } catch (e: IOException) {
                c("PDF açılamadı. Dosya silinmiş ya da telefonda yer kalmamış olabilir.")
            } catch (e: RuntimeException) {  // gönderen uygulamanın izni bitmiş ya da kusuru var
                c("Dosya açılamadı.")
            }
            runOnUiThread { kapan(hata) }
        }
    }

    private fun kapan(hata: String) {
        if (isDestroyed) return
        bildir(hata)
        finish()
    }

    private fun ac(k: PdfDepo.Kayit, parola: String?) {
        kayit = k
        baslik.text = k.ad
        bekle.visibility = View.VISIBLE
        is_.ekle(PdfIs.EN_ON) {
            var p: Pdf? = null
            val son: () -> Unit = try {
                val acilan = Pdf.ac(depo.dosya(k.id), parola)
                p = acilan
                val boy = acilan.boy(0);
                { hazir(k, acilan, boy) }
            } catch (e: SecurityException) {
                { parolaSor(k, parola != null) }
            } catch (e: Pdf.ParolaDesteksiz) {
                { kapan(c("Bu PDF parolalı. Telefonunun sistemi parolalı PDF açamıyor.")) }
            } catch (e: Exception) {
                if (e !is IOException && e !is RuntimeException) throw e
                p?.close()
                p = null;
                {
                    depo.sil(k.id)
                    kapan(c("PDF açılamadı, dosya bozuk olabilir."))
                }
            }
            pdf = p
            runOnUiThread { if (!isDestroyed) son() }
        }
    }

    private fun hazir(k: PdfDepo.Kayit, p: Pdf, boy: Boy) {
        bekle.visibility = View.GONE
        val v = Sayfalar(this, p, is_, boy, this)
        sayfalar = v
        v.ustPay = dp(CUBUK).toFloat()
        v.altPay = dp(ALT).toFloat()
        v.gece = gece
        alan.addView(v, 0, FrameLayout.LayoutParams(DOLU, DOLU))
        v.git(k.sayfa, k.oran)
        araDugme.visibility = if (p.yazili) View.VISIBLE else View.GONE
        alt.visibility = View.VISIBLE
        sayfaDegisti(k.sayfa.coerceIn(0, p.sayfa - 1))
        diskIs.execute {
            try {
                depo.yaz(PdfDepo.Kayit(k.id, k.ad, System.currentTimeMillis(), k.sayfa, k.oran))
            } catch (e: IOException) {
                Unit  // kaldığı yer saklanmaz, okumaya engel değil
            }
        }
        for (ilk in 0 until p.sayfa step OLCU_PARCA) is_.ekle(PdfIs.OLCU) {
            val L = (ilk until minOf(ilk + OLCU_PARCA, p.sayfa)).map {
                try {
                    p.boy(it)
                } catch (e: RuntimeException) {
                    boy
                }
            }
            runOnUiThread { v.boylarGeldi(ilk, L) }
        }
        if (!parolali && !depo.kucukResim(k.id).exists()) is_.ekle(PdfIs.KUCUK) {  // parolalı belgenin resmi dışarıda görünmez
            kucuk(p, 0, 480)?.let {
                try {
                    depo.kucukResimYaz(k.id, it)
                    Depo.resimYazildi?.invoke()
                } catch (e: IOException) {
                    Unit
                }
            }
        }
    }

    private fun kucuk(p: Pdf, i: Int, en: Int): Bitmap? = try {
        val b = p.boy(i)
        val o = en.toFloat() / b.en
        Bitmap.createBitmap(en, (b.boy * o).roundToInt().coerceIn(1, en * 3), Bitmap.Config.ARGB_8888).also {
            it.eraseColor(Color.WHITE)
            p.ciz(i, it, null, Matrix().apply { setScale(o, o) })
        }
    } catch (e: RuntimeException) {
        null
    } catch (e: OutOfMemoryError) {
        null
    }

    private fun parolaSor(k: PdfDepo.Kayit, yanlis: Boolean) {
        bekle.visibility = View.GONE
        parolali = true
        depo.kucukResim(k.id).delete()
        val kutu = girdi(c("Parola")).apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            imeOptions = EditorInfo.IME_ACTION_DONE or EditorInfo.IME_FLAG_NO_EXTRACT_UI
        }
        AltPencere(this, c("Bu PDF parolalı"), if (yanlis) c("Parola yanlış, yeniden dene.") else c("Açmak için parolasını yaz. Parola saklanmaz.")) { p ->
            val tamam = {
                if (kutu.text.isNotEmpty()) {
                    p.kapat()
                    ac(k, kutu.text.toString())
                }
            }
            kutu.setOnEditorActionListener { _, _, _ -> tamam(); true }
            addView(kutu, yer(DOLU, SARMA))
            addView(pencereDugmeleri(dugme(c("Vazgeç")) {
                p.kapat()
                finish()
            }, dugme(c("Aç"), true, tik = tamam)), yer(DOLU, SARMA).bosluk(ust = dp(14)))
        }.vazgecince { finish() }.ac()
        kutu.requestFocus()
    }

    private fun girdi(ipucu: String) = EditText(this).apply {
        hint = ipucu
        setTextColor(T.YAZI)
        setHintTextColor(T.YAZI3)
        textSize = 16f
        isSingleLine = true
        background = yuvarlak(T.GIRDI, 14f, T.CIZGI)
        setPadding(dp(16), dp(14), dp(16), dp(14))
    }

    override fun onSaveInstanceState(s: Bundle) {
        super.onSaveInstanceState(s)
        kayit?.let { s.putString(ID, it.id) }
    }

    override fun onPause() {
        super.onPause()
        val k = kayit ?: return
        val (i, oran) = sayfalar?.konum() ?: return
        diskIs.execute {
            try {
                if (depo.dosya(k.id).exists()) depo.yaz(PdfDepo.Kayit(k.id, k.ad, System.currentTimeMillis(), i, oran))
            } catch (e: IOException) {
                Unit
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        araSira++
        is_.kapat { pdf?.close() }
        diskIs.shutdown()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when {
            kucukler != null -> kucukleriKapat()
            sayfalar?.secim != null -> sayfalar!!.secimiBirak()
            araSerit.visibility == View.VISIBLE -> araKapat()
            tam -> tamEkran(false)
            else -> @Suppress("DEPRECATION") super.onBackPressed()
        }
    }

    // ---------- ekran ----------

    private fun ekranKur() {
        baslik = yazi("", 17f, kalin = true).tekSatir()
        araDugme = simgeDugme(R.drawable.s_ara, c("Yazı ara")) { araAc() }.apply { visibility = View.GONE }
        baslikSerit = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(6), 0, dp(6), 0)
            addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
            addView(baslik, yer(0, SARMA, 1f).bosluk(sol = dp(4), sag = dp(4)))
            addView(araDugme)
            addView(simgeDugme(R.drawable.s_diger, c("Diğer")) { diger() })
        }
        araKutusu = girdi(c("PDF'te ara")).apply {
            background = yuvarlak(T.GIRDI, 10f, T.CIZGI)
            setPadding(dp(14), dp(9), dp(14), dp(9))
            filters = arrayOf(InputFilter.LengthFilter(200))
            imeOptions = EditorInfo.IME_ACTION_SEARCH or EditorInfo.IME_FLAG_NO_EXTRACT_UI
            setOnEditorActionListener { _, _, _ ->
                klavye(false)
                araGit(1)
                true
            }
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun afterTextChanged(s: Editable) {
                    removeCallbacks(araBaslat)
                    postDelayed(araBaslat, 300)
                }
            })
        }
        araSayi = yazi("", 12.5f, T.YAZI2).apply { gravity = Gravity.CENTER }
        araSerit = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(6), 0, dp(6), 0)
            visibility = View.GONE
            addView(simgeDugme(R.drawable.s_kapali, c("Aramayı kapat")) { araKapat() }.apply { scaleX = -1f })
            addView(araKutusu, yer(0, SARMA, 1f))
            addView(araSayi.apply { minWidth = dp(52) }, yer(SARMA, SARMA).bosluk(sol = dp(4)))
            addView(simgeDugme(R.drawable.s_yukari, c("Önceki")) { araGit(-1) }, yer(dp(38), dp(44)))
            addView(simgeDugme(R.drawable.s_asagi, c("Sonraki")) { araGit(1) }, yer(dp(38), dp(44)))
        }
        ust = FrameLayout(this).apply {
            setBackgroundColor(T.CUBUK)
            isClickable = true
            addView(baslikSerit, FrameLayout.LayoutParams(DOLU, DOLU))
            addView(araSerit, FrameLayout.LayoutParams(DOLU, DOLU))
        }
        sayfaYazi = yazi("", 14f, kalin = true).apply { gravity = Gravity.CENTER }
        altSerit = dizi(false) { gravity = Gravity.CENTER_VERTICAL }
        secSerit = dizi(false) {
            gravity = Gravity.CENTER
            visibility = View.GONE
            addView(altDugme(c("Kopyala"), R.drawable.s_kopyala) { kopyala() }, yer(0, DOLU, 1f))
            addView(altDugme(c("Sayfanın tümü"), R.drawable.s_belge) { sayfalar?.sayfayiSec() }, yer(0, DOLU, 1f))
            addView(altDugme(c("Paylaş"), R.drawable.s_aktar) { yaziPaylas() }, yer(0, DOLU, 1f))
            addView(altDugme(c("Vazgeç"), R.drawable.s_carpi) { sayfalar?.secimiBirak() }, yer(0, DOLU, 1f))
        }
        altKur()
        alt = FrameLayout(this).apply {
            setBackgroundColor(T.CUBUK)
            isClickable = true
            visibility = View.GONE
            addView(altSerit, FrameLayout.LayoutParams(DOLU, DOLU))
            addView(secSerit, FrameLayout.LayoutParams(DOLU, DOLU))
        }
        bekle = ProgressBar(this).apply { indeterminateTintList = ColorStateList.valueOf(T.VURGU) }
        alan = FrameLayout(this).apply {
            setBackgroundColor(T.TUVAL)
            addView(bekle, FrameLayout.LayoutParams(dp(44), dp(44), Gravity.CENTER))
            addView(ust, FrameLayout.LayoutParams(DOLU, dp(CUBUK), Gravity.TOP))
            addView(alt, FrameLayout.LayoutParams(DOLU, dp(ALT), Gravity.BOTTOM))
        }
        kokKur(alan, T.CUBUK)
    }

    private fun altKur() {
        altSerit.removeAllViews()
        altSerit.addView(altDugme(c("Sayfalar"), R.drawable.s_izgara) { kucukleriAc() }, yer(0, DOLU, 1f))
        altSerit.addView(altDugme(c("Gece"), R.drawable.s_ay, gece) {
            gece = !gece
            tercih().edit().putBoolean("bitig_gece", gece).apply()
            sayfalar?.gece = gece
            altKur()
        }, yer(0, DOLU, 1f))
        (sayfaYazi.parent as? ViewGroup)?.removeView(sayfaYazi)
        altSerit.addView(FrameLayout(this).apply {
            addView(sayfaYazi.apply {
                background = dalga(yuvarlak(T.DUGME, 18f, T.CIZGI), 18f)
                setPadding(dp(12), 0, dp(12), 0)
                minWidth = dp(84)
                dugmeOl { sayfaSor() }
            }, FrameLayout.LayoutParams(SARMA, dp(36), Gravity.CENTER))
        }, yer(0, DOLU, 1.5f))
        altSerit.addView(altDugme(c("Yazdır"), R.drawable.s_yazici) { yazdir() }, yer(0, DOLU, 1f))
        altSerit.addView(altDugme(c("Paylaş"), R.drawable.s_aktar) { paylas() }, yer(0, DOLU, 1f))
    }

    private fun altDugme(ad: String, simge: Int, secili: Boolean = false, tik: () -> Unit) = dizi(true) {
        val renk = if (secili) T.VURGU else T.YAZI
        gravity = Gravity.CENTER
        isSelected = secili
        background = dalga(null, 10f)
        addView(ImageView(context).apply {
            setImageResource(simge)
            imageTintList = ColorStateList.valueOf(renk)
        }, yer(dp(23), dp(23)))
        addView(yazi(ad, 11f, if (secili) T.VURGU else T.YAZI2).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(4)))
        contentDescription = ad
        dugmeOl(tik)
    }

    private fun tamEkran(t: Boolean) {
        tam = t
        ust.animate().translationY(if (t) -ust.height.toFloat() else 0f).setDuration(180).start()
        alt.animate().translationY(if (t) alt.height.toFloat() else 0f).setDuration(180).start()
    }

    override fun onConfigurationChanged(c: Configuration) {
        super.onConfigurationChanged(c)
        if (kucukler != null) {
            kucukleriKapat()
            kucukleriAc()
        }
    }

    // ---------- görüntüden gelenler ----------

    override fun dokundu() {
        if (araSerit.visibility != View.VISIBLE) tamEkran(!tam)
    }

    override fun sayfaDegisti(i: Int) {
        sayfaYazi.text = "${i + 1} / ${pdf?.sayfa ?: return}"
        sayfaYazi.contentDescription = c("Sayfaya git")
    }

    override fun secimDegisti(s: Secim?) {
        secSerit.visibility = if (s != null) View.VISIBLE else View.GONE
        altSerit.visibility = if (s != null) View.INVISIBLE else View.VISIBLE
        if (s != null && tam) tamEkran(false)
    }

    override fun baglanti(b: Bag) {
        if (b.adres == null) {
            val v = sayfalar ?: return
            if (b.sayfa in 0 until (pdf?.sayfa ?: 0)) v.git(b.sayfa, v.orani(b.sayfa, b.y))
            return
        }
        val u = b.adres.normalizeScheme()
        if (u.scheme !in listOf("http", "https", "mailto", "tel")) return
        // Gidilecek yer önce gösterilir: PDF'teki yazı başka adres söyleyebilir
        menu(c("Bağlantı açılsın mı?"), listOf(
            Satir(c("Aç"), R.drawable.s_baglanti) {
                try {
                    startActivity(Intent(when (u.scheme) {
                        "mailto" -> Intent.ACTION_SENDTO
                        "tel" -> Intent.ACTION_DIAL
                        else -> Intent.ACTION_VIEW
                    }, u))
                } catch (e: ActivityNotFoundException) {
                    bildir(c("Telefonda bunu açacak uygulama yok."))
                }
            },
            Satir(c("Adresi kopyala"), R.drawable.s_kopyala) { panoya(u.toString()) },
        ), altBaslik = u.toString().take(300))
    }

    private fun panoya(s: String) {
        try {
            (getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("", s))
        } catch (e: RuntimeException) {  // pano çok uzun yazıyı almaz
            return bildir(c("Kopyalanamadı, yazı çok uzun."))
        }
        if (Build.VERSION.SDK_INT < 33) bildir(c("Kopyalandı"))  // sonrasında sistem kendisi gösterir
    }

    private fun kopyala() {
        panoya(sayfalar?.secim?.metin ?: return)
        sayfalar?.secimiBirak()
    }

    private fun yaziPaylas() {
        val s = sayfalar?.secim?.metin ?: return
        try {
            startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, s), null))
        } catch (e: RuntimeException) {
            bildir(c("Paylaşılamadı, yazı çok uzun."))
        }
    }

    // ---------- arama ----------

    private val bulunan = TreeMap<Int, List<List<RectF>>>()
    @Volatile private var araSira = 0
    private var araSuruyor = false
    private val araBaslat = Runnable { araBasla() }

    private fun araAc() {
        tamEkran(false)
        sayfalar?.secimiBirak()
        baslikSerit.visibility = View.GONE
        araSerit.visibility = View.VISIBLE
        araKutusu.requestFocus()
        klavye(true)
        if (araKutusu.text.isNotEmpty()) araBasla()
    }

    private fun araKapat() {
        klavye(false)
        araKutusu.removeCallbacks(araBaslat)
        araSerit.visibility = View.GONE
        baslikSerit.visibility = View.VISIBLE
        araTemizle()
    }

    private fun klavye(ac: Boolean) = (getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager).run {
        if (ac) araKutusu.post { showSoftInput(araKutusu, 0) } else hideSoftInputFromWindow(araKutusu.windowToken, 0)
        Unit
    }

    private fun araTemizle() {
        araSira++
        araSuruyor = false
        bulunan.clear()
        araSayi.text = ""
        sayfalar?.run {
            bulunan = emptyMap()
            simdiki = null
        }
    }

    /** Okunan sayfadan başlayıp belgeyi dolaşır; bulunanlar geldikçe görünür. */
    private fun araBasla() {
        araTemizle()
        val p = pdf ?: return
        val v = sayfalar ?: return
        val s = araKutusu.text.toString().trim()
        if (s.isEmpty() || araSerit.visibility != View.VISIBLE) return
        val no = araSira
        val ilk = v.konum().first
        araSuruyor = true
        araGoster()
        for (n in 0 until p.sayfa) is_.ekle(PdfIs.ARA) {
            if (no != araSira) return@ekle
            val i = (ilk + n) % p.sayfa
            val L = try {
                p.ara(i, s)
            } catch (e: RuntimeException) {
                emptyList()
            }
            if (L.isNotEmpty() || n == p.sayfa - 1) runOnUiThread {
                if (no != araSira) return@runOnUiThread
                if (n == p.sayfa - 1) araSuruyor = false
                if (L.isNotEmpty()) {
                    bulunan[i] = L
                    v.bulunan = HashMap(bulunan)
                    if (v.simdiki == null) bulunanaGit(i, 0)
                }
                araGoster()
            }
        }
    }

    private fun bulunanaGit(i: Int, n: Int) {
        val v = sayfalar ?: return
        v.simdiki = i to n
        v.goster(i, bulunan.getValue(i)[n].first())
    }

    private fun araGit(yon: Int) {
        val (i, n) = sayfalar?.simdiki ?: return
        if (n + yon in bulunan.getValue(i).indices) bulunanaGit(i, n + yon) else {
            val j = if (yon > 0) bulunan.higherKey(i) ?: bulunan.firstKey() else bulunan.lowerKey(i) ?: bulunan.lastKey()
            bulunanaGit(j, if (yon > 0) 0 else bulunan.getValue(j).size - 1)
        }
        araGoster()
    }

    private fun araGoster() {
        val toplam = bulunan.values.sumOf { it.size }
        val s = sayfalar?.simdiki
        araSayi.text = if (toplam == 0) (if (araSuruyor) "…" else c("Yok")) else "${bulunan.headMap(s!!.first).values.sumOf { it.size } + s.second + 1}/$toplam" + if (araSuruyor) "…" else ""
        araSayi.contentDescription = if (toplam == 0 && !araSuruyor) c("Bulunamadı. Taranmış sayfalardaki yazı aranamaz.") else araSayi.text
        if (toplam == 0 && !araSuruyor && araKutusu.text.length > 2) bildir(c("Bulunamadı. Taranmış sayfalardaki yazı aranamaz."))
    }

    // ---------- menü ----------

    private fun diger() {
        val k = kayit ?: return
        val p = pdf ?: return
        menu(k.ad, listOfNotNull(
            Satir(c("Sayfaya git..."), R.drawable.s_hedef) { sayfaSor() },
            Satir(c("Yazı ara"), R.drawable.s_ara) { araAc() }.takeIf { p.yazili },
        ), listOf(
            Satir(c("Paylaş"), R.drawable.s_aktar) { paylas() },
            Satir(c("Yazdır"), R.drawable.s_yazici) { yazdir() },
        ), listOf(Satir(c("Başka PDF aç"), R.drawable.s_klasor) { baskaAc() }),
            altBaslik = c("%d sayfa").format(p.sayfa) + " · " + android.text.format.Formatter.formatShortFileSize(this, depo.dosya(k.id).length()))
    }

    private fun sayfaSor() {
        val p = pdf ?: return
        val v = sayfalar ?: return
        val kutu = girdi("1 - ${p.sayfa}").apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            filters = arrayOf(InputFilter.LengthFilter(6))
            imeOptions = EditorInfo.IME_ACTION_GO or EditorInfo.IME_FLAG_NO_EXTRACT_UI
        }
        AltPencere(this, c("Sayfaya git"), c("%d sayfa").format(p.sayfa)) { pen ->
            val tamam = {
                kutu.text.toString().toIntOrNull()?.let {
                    pen.kapat()
                    v.git(it - 1)
                }
                Unit
            }
            kutu.setOnEditorActionListener { _, _, _ -> tamam(); true }
            addView(kutu, yer(DOLU, SARMA))
            addView(pencereDugmeleri(dugme(c("İlk sayfa")) {
                pen.kapat()
                v.git(0)
            }, dugme(c("Son sayfa")) {
                pen.kapat()
                v.git(p.sayfa - 1)
            }, dugme(c("Git"), true, tik = tamam)), yer(DOLU, SARMA).bosluk(ust = dp(14)))
        }.ac()
        kutu.requestFocus()
    }

    private fun baskaAc() = try {
        @Suppress("DEPRECATION")
        startActivityForResult(secici(), 1)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        if (sonuc != RESULT_OK) return
        startActivity(ac(this, u))
        finish()
    }

    private fun paylas() {
        val k = kayit ?: return
        diskIs.execute {
            val f = try {
                val kl = Saglayici.klasor(this)
                kl.listFiles()?.forEach { it.delete() }
                depo.dosya(k.id).copyTo(File(kl, k.ad + ".pdf"), true)
            } catch (e: IOException) {
                null
            }
            runOnUiThread { if (!isDestroyed) if (f != null) Saglayici.paylas(this, listOf(f)) else bildir(c("Paylaşılamadı. Telefonda yer kalmamış olabilir.")) }
        }
    }

    private fun yazdir() {
        val k = kayit ?: return
        val p = pdf ?: return
        if (parolali) return bildir(c("Parolalı PDF telefondan yazdırılamıyor."))
        val sayfa = p.sayfa
        val f = depo.dosya(k.id)
        (getSystemService(PRINT_SERVICE) as PrintManager).print(k.ad, object : PrintDocumentAdapter() {
            override fun onLayout(eski: PrintAttributes?, yeni: PrintAttributes, iptal: CancellationSignal, cb: LayoutResultCallback, ek: Bundle?) =
                cb.onLayoutFinished(PrintDocumentInfo.Builder(k.ad + ".pdf").setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT).setPageCount(sayfa).build(), eski == null)

            override fun onWrite(sayfalar: Array<out PageRange>, hedef: ParcelFileDescriptor, iptal: CancellationSignal, cb: WriteResultCallback) {
                Thread {
                    try {
                        f.inputStream().use { g -> ParcelFileDescriptor.AutoCloseOutputStream(hedef).use { g.copyTo(it) } }
                        if (iptal.isCanceled) cb.onWriteCancelled() else cb.onWriteFinished(arrayOf(PageRange.ALL_PAGES))
                    } catch (e: IOException) {
                        if (iptal.isCanceled) cb.onWriteCancelled() else cb.onWriteFailed(null)
                    }
                }.start()
            }
        }, null)
    }

    // ---------- küçük sayfalar ----------

    private fun kucukleriAc() {
        val p = pdf ?: return
        val v = sayfalar ?: return
        val sutun = max(3, resources.configuration.screenWidthDp / 140)
        val simdi = v.konum().first
        val hafiza = object : LruCache<Int, Bitmap>(24 shl 20) {
            override fun sizeOf(i: Int, b: Bitmap) = b.allocationByteCount
        }
        val en = resources.displayMetrics.widthPixels / sutun * 3 / 4
        val liste = GridView(this).apply {
            numColumns = sutun
            clipToPadding = false
            setPadding(dp(10), dp(6), dp(10), dp(16))
            verticalSpacing = dp(10)
            horizontalSpacing = dp(10)
            selector = android.graphics.drawable.ColorDrawable(0)
        }
        liste.adapter = object : BaseAdapter() {
            override fun getCount() = p.sayfa
            override fun getItem(i: Int) = i
            override fun getItemId(i: Int) = i.toLong()
            override fun getView(i: Int, eski: View?, kok: ViewGroup): View {
                val h = (eski ?: dizi(true) {
                    gravity = Gravity.CENTER_HORIZONTAL
                    addView(ImageView(context).apply { scaleType = ImageView.ScaleType.FIT_CENTER }, yer(DOLU, (en * 1.45f).toInt()))
                    addView(yazi("", 12f, T.YAZI2).apply { gravity = Gravity.CENTER }, yer(DOLU, dp(24)))
                }) as LinearLayout
                val resim = h.getChildAt(0) as ImageView
                h.tag = i
                h.contentDescription = c("Sayfa %d / %d").format(i + 1, p.sayfa)
                h.isSelected = i == simdi
                h.background = yuvarlak(if (i == simdi) T.SECILI else T.KART, 12f, if (i == simdi) T.VURGU else T.KART_KENAR)
                resim.setPadding(dp(8), dp(8), dp(8), 0)
                resim.colorFilter = if (gece) Sayfalar.GECE else null
                (h.getChildAt(1) as TextView).text = "${i + 1}"
                val b = hafiza.get(i)
                resim.setImageBitmap(b)
                if (b == null) is_.ekle(PdfIs.KUCUK) {
                    if (kucukler == null || h.tag != i) return@ekle  // kaydırılıp geçildi
                    val r = kucuk(p, i, en) ?: return@ekle
                    runOnUiThread {
                        hafiza.put(i, r)
                        if (h.tag == i) resim.setImageBitmap(r)
                    }
                }
                return h
            }
        }
        liste.setOnItemClickListener { _, _, i, _ ->
            kucukleriKapat()
            v.git(i)
        }
        kucukler = dizi(true) {
            setBackgroundColor(T.TUVAL)
            isClickable = true
            addView(dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setBackgroundColor(T.CUBUK)
                setPadding(dp(6), 0, dp(6), 0)
                addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { kucukleriKapat() }.apply { scaleX = -1f })
                addView(yazi(c("Sayfalar"), 17f, kalin = true), yer(0, SARMA, 1f).bosluk(sol = dp(4)))
            }, yer(DOLU, dp(CUBUK)))
            addView(liste, yer(DOLU, 0, 1f))
        }.also { alan.addView(it, FrameLayout.LayoutParams(DOLU, DOLU)) }
        liste.setSelection(max(0, simdi - sutun))
    }

    private fun kucukleriKapat() {
        alan.removeView(kucukler ?: return)
        kucukler = null
    }

    companion object {
        const val ID = "id"
        private const val CUBUK = 54
        private const val ALT = 60
        private const val OLCU_PARCA = 40

        fun ac(c: Context, id: String): Intent = Intent(c, BitigEkran::class.java).putExtra(ID, id)
        fun ac(c: Context, u: Uri): Intent = Intent(c, BitigEkran::class.java).setData(u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        fun secici(): Intent = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/pdf")
    }
}
