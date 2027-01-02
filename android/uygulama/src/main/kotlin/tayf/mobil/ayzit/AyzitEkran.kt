// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.annotation.SuppressLint
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.RectF
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import org.json.JSONException
import org.json.JSONObject
import tayf.cekirdek.Ayar
import tayf.cekirdek.Isle
import tayf.cekirdek.Katalog
import tayf.cekirdek.Kirp
import tayf.cekirdek.KirpKutusu
import tayf.cekirdek.Tanim
import tayf.cekirdek.donusum
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.T
import tayf.mobil.ortak.adSor
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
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

/** Ayzıt: bir fotoğrafın ışığı, rengi, ayrıntısı ve kırpması. */
class AyzitEkran : Activity(), Tuval.Dinleyen {
    private lateinit var depo: Depo
    private lateinit var is_: Is
    private lateinit var cizici: Cizici
    private lateinit var tuval: Tuval
    private lateinit var panel: FrameLayout
    private lateinit var sekmeler: LinearLayout
    private var geri: View? = null
    private var ileri: View? = null
    private var hazirMi = false

    private var p = Ayar.BOS
    private val gecmis = ArrayList<Ayar>()
    private var konum = 0
    private var sekme = ISIK
    private var renkBolumu = 0
    private var renkSirasi = 0
    private var bolgeSirasi = 0
    private var oranSirasi = 0
    private var sonHazir: Pair<Ayar, Double>? = null  // gücü değiştirilebilen hazır ayar
    private var oncesi = false
    private val cubuklar = HashMap<String, Kaydirici>()
    private val bekle = Handler(Looper.getMainLooper())
    private val diskIs = Executors.newSingleThreadExecutor()

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        ekranKur()
        val id = s?.getString(ID) ?: intent.getStringExtra(ID)
        val uri = if (id != null) null else gelenUri()
        sekme = s?.getInt("sekme") ?: ISIK
        diskIs.execute {  // büyük fotoğrafın kopyası sürebilir
            val i = try {
                if (id != null) depo.oku(id) else uri?.let { depo.ac(it) }
            } catch (e: IOException) {
                null
            } catch (e: SecurityException) {
                null
            }
            runOnUiThread { if (!isDestroyed) if (i == null) acilamadi() else ac(i) }
        }
    }

    /** Başka uygulamadan gelen fotoğraf. Dosya yolu kabul edilmez: kendi özel dosyalarımızı açtırmak için kullanılabilirdi. */
    private fun gelenUri(): Uri? {
        @Suppress("DEPRECATION")
        val u = if (intent.action == Intent.ACTION_SEND) intent.getParcelableExtra(Intent.EXTRA_STREAM) else intent.data
        return u?.takeIf { it.scheme == "content" && it.authority != "$packageName.paylas" }
    }

    private fun acilamadi() {
        bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."))
        finish()
    }

    private fun ac(i: Is) {
        is_ = i
        p = i.ayar
        gecmis += p
        cizici = Cizici(this, i.uri)
        cizici.yukle({
            hazirMi = true
            tuval.dinleyen = this
            sekmeSec(sekme)
            val eksik = p.gosterilmeyen()
            if (eksik.isNotEmpty()) bildir(c("Bu düzenlemede telefonun gösteremediği ayarlar var, bilgisayarda yerinde durur: %s").format(eksik.joinToString { e -> c(e) }))
        }, { acilamadi() })
    }

    override fun onSaveInstanceState(s: Bundle) {
        super.onSaveInstanceState(s)
        if (::is_.isInitialized) s.putString(ID, is_.id)
        s.putInt("sekme", sekme)
    }

    override fun onPause() {
        super.onPause()
        if (hazirMi) kaydet(true)
    }

    override fun onDestroy() {
        super.onDestroy()
        bekle.removeCallbacksAndMessages(null)
        if (::cizici.isInitialized) cizici.kapat()
        diskIs.shutdown()
    }

    /** Ayar her değişiklikten sonra saklanır; küçük resim yalnız ekrandan çıkarken. */
    private fun kaydet(kucukResim: Boolean) {
        val i = Is(is_.id, is_.uri, is_.ad, 0, p)
        diskIs.execute {
            try {
                depo.yaz(i)
                if (kucukResim) depo.kucukResim(i.id).outputStream().use { cizici.kucukResim(i.ayar).compress(Bitmap.CompressFormat.JPEG, 88, it) }
            } catch (e: IOException) {
                runOnUiThread { bildir(c("Düzenleme saklanamadı. Telefonda yer kalmamış olabilir.")) }
            }
        }
    }

    // ---------- ekran ----------

    override fun onConfigurationChanged(y: Configuration) {
        super.onConfigurationChanged(y)
        ekranKur()
        if (hazirMi) {
            tuval.dinleyen = this
            sekmeSec(sekme)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun ekranKur() {
        val yatik = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
        tuval = Tuval(this)
        panel = FrameLayout(this)
        sekmeler = dizi(false) { setBackgroundColor(T.CUBUK) }
        for ((i, x) in SEKMELER.withIndex()) sekmeler.addView(sekmeDugmesi(i, x.first, x.second()), yer(0, dp(58), 1f))
        val ust = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(4), dp(4), dp(10), dp(4))
            setBackgroundColor(T.CUBUK)
            addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
            addView(View(context), yer(0, 1, 1f))
            geri = simgeDugme(R.drawable.s_geri, c("Geri al")) { gec(-1) }.also(::addView)
            ileri = simgeDugme(R.drawable.s_ileri, c("İleri al")) { gec(1) }.also(::addView)
            addView(simgeDugme(R.drawable.s_oncesi, c("Basılı tut: öncesi")) {}.apply {
                setOnTouchListener { _, e ->
                    if (e.actionMasked == MotionEvent.ACTION_DOWN) oncesi(true)
                    if (e.actionMasked == MotionEvent.ACTION_UP || e.actionMasked == MotionEvent.ACTION_CANCEL) oncesi(false)
                    false
                }
            })
            addView(simgeDugme(R.drawable.s_diger, c("Diğer")) { if (hazirMi) digerMenu() })
            addView(dugme(c("Kaydet"), true) { if (hazirMi) kaydetPenceresi() }, yer(SARMA, dp(40)).bosluk(sol = dp(6)))
        }
        val alt = dizi(true) {
            setBackgroundColor(T.PANEL)
            addView(panel, yer(DOLU, if (yatik) 0 else dp(236), if (yatik) 1f else 0f))
            addView(sekmeler, yer(DOLU, SARMA))
        }
        kokKur(dizi(true) {
            addView(ust, yer(DOLU, SARMA))
            addView(dizi(!yatik) {
                addView(tuval, if (yatik) yer(0, DOLU, 1f) else yer(DOLU, 0, 1f))
                addView(alt, if (yatik) yer(dp(340), DOLU) else yer(DOLU, SARMA))
            }, yer(DOLU, 0, 1f))
        }, T.CUBUK)
        gecmisGoster()
    }

    private fun sekmeDugmesi(i: Int, simge: Int, ad: String) = dizi(true) {
        gravity = Gravity.CENTER
        addView(ImageView(context).apply { setImageResource(simge) }, yer(dp(22), dp(22)))
        addView(yazi(ad, 11f).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(3)))
        contentDescription = ad
        isClickable = true
        isFocusable = true
        setOnClickListener { if (hazirMi) sekmeSec(i) }
    }

    private fun sekmeSec(i: Int) {
        sekme = i
        for (n in SEKMELER.indices) (sekmeler.getChildAt(n) as LinearLayout).run {
            val renk = if (n == i) T.VURGU else T.YAZI2
            isSelected = n == i
            (getChildAt(0) as ImageView).imageTintList = ColorStateList.valueOf(renk)
            (getChildAt(1) as android.widget.TextView).setTextColor(renk)
        }
        tuval.kirpma = i == KIRP
        if (i == KIRP) tuval.kutu = p.kirp.kutu
        panelKur()
        ciz(false)
    }

    private fun panelKur() {
        cubuklar.clear()
        panel.removeAllViews()
        panel.addView(when (sekme) {
            HAZIR -> hazirPanel()
            ISIK -> isikPanel()
            RENK -> renkPanel()
            DETAY -> kaydirmali { Katalog.gruplar.getValue("detay").forEach { cubuk(it) } }
            else -> kirpPanel()
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        degerleriGoster()
    }

    private fun kaydirmali(kur: LinearLayout.() -> Unit) = ScrollView(this).apply {
        isVerticalFadingEdgeEnabled = true
        setFadingEdgeLength(dp(20))
        addView(dizi(true) {
            setPadding(0, dp(6), 0, dp(10))
            kur()
        })
    }

    private fun LinearLayout.cubuk(t: Tanim, renkler: IntArray? = null, ad: String = c(t.etiket)) {
        addView(Kaydirici(context, ad, t.az, t.cok, t.adim, 0.0, renkler) { v, s -> degistir(p.ile(t.ad, v), s) }.also {
            it.deger = p[t.ad]
            cubuklar[t.ad] = it
        }, yer(DOLU, SARMA))
    }

    private fun degerleriGoster() {
        for ((ad, k) in cubuklar) {
            k.deger = p[ad]
            k.visibility = if (Katalog.bagli[ad]?.let { p[it] == 0.0 } == true) View.GONE else View.VISIBLE  // ötekisi 0 iken etkisiz
        }
    }

    // ---------- ayar ve geçmiş ----------

    private fun degistir(yeni: Ayar, suruyor: Boolean, hazir: Pair<Ayar, Double>? = null) {
        p = yeni
        if (!suruyor) {
            sonHazir = hazir
            if (yeni != gecmis[konum]) {
                while (gecmis.size > konum + 1) gecmis.removeAt(gecmis.size - 1)
                gecmis += yeni
                if (gecmis.size > 100) gecmis.removeAt(0)
                konum = gecmis.size - 1
                kaydet(false)
            }
            gecmisGoster()
            degerleriGoster()
        }
        ciz(suruyor)
    }

    private fun gec(yon: Int) {
        if (!hazirMi || konum + yon !in gecmis.indices) return
        konum += yon
        p = gecmis[konum]
        sonHazir = null
        tuval.kutu = p.kirp.kutu
        gecmisGoster()
        panelKur()
        kaydet(false)
        ciz(false)
    }

    private fun gecmisGoster() {
        geri?.isEnabled = konum > 0
        ileri?.isEnabled = konum < gecmis.size - 1
    }

    /** Ekranda görünecek ayar: kırparken kutunun dışı da görünür, öncesinde yalnız kırpma kalır. */
    private fun gorunen(): Ayar {
        val q = if (oncesi) Ayar.BOS.ile(p.kirp) else p
        return if (sekme == KIRP) q.ile(p.kirp.copy(kutu = Kirp.TAM)) else q
    }

    private fun ciz(suruyor: Boolean) {
        if (!hazirMi) return
        bekle.removeCallbacksAndMessages(null)
        val q = gorunen()
        val d = donusum(cizici.en, cizici.boy, q.kirp)
        cizici.ciz(q, suruyor) {
            tuval.goster(it, d.en, d.boy)
            if (!suruyor) netlestir()
        }
    }

    private fun netlestir() {
        bekle.removeCallbacksAndMessages(null)
        bekle.postDelayed({ cizici.netCiz(gorunen(), tuval.gorunen(), tuval.ekranUzun) { b: Bitmap, r: RectF -> tuval.netGoster(b, r) } }, 180)
    }

    override fun gorunumDegisti() = netlestir()

    override fun oncesi(goster: Boolean) {
        if (oncesi == goster) return
        oncesi = goster
        ciz(false)
    }

    override fun kutuDegisti(k: List<Double>, suruyor: Boolean) {
        p = p.ile(p.kirp.copy(kutu = k))
        if (!suruyor) degistir(p, false)
    }

    // ---------- bölümler ----------

    private fun isikPanel() = kaydirmali {
        addView(dizi(false) {
            setPadding(dp(16), dp(4), dp(16), dp(4))
            addView(dugme(c("Otomatik")) { degistir(p.ile(Isle.otomatikIsik(cizici.kaynak, p.kirp)), false) })
        })
        Katalog.gruplar.getValue("isik").forEach { cubuk(it) }
    }

    private fun renkPanel(): View = dizi(true) {
        addView(Secmeli(context, listOf(c("Temel"), c("Renk karışımı"), c("Renklendirme")), renkBolumu) {
            renkBolumu = it
            panelKur()
        })
        addView(when (renkBolumu) {
            0 -> kaydirmali {
                Katalog.gruplar.getValue("renk").forEach {
                    cubuk(it, when (it.ad) {
                        "sicaklik" -> intArrayOf(0xFF4A7FD6.toInt(), 0xFF8A8A8A.toInt(), 0xFFE0A63C.toInt())
                        "ton" -> intArrayOf(0xFF4FA85A.toInt(), 0xFF8A8A8A.toInt(), 0xFFC05AB0.toInt())
                        else -> null
                    })
                }
            }
            1 -> kaydirmali {
                val aci = Katalog.renkler.map { it.second.toFloat() }
                addView(renkSecici(aci, renkSirasi) {
                    renkSirasi = it
                    panelKur()
                })
                val a = aci[renkSirasi]
                for ((tur, ad) in listOf("t" to c("Ton"), "d" to c("Doygunluk"), "p" to c("Parlaklık"))) {
                    cubuk(Katalog.gruplar.getValue("hsl_$tur")[renkSirasi], when (tur) {
                        "t" -> IntArray(5) { ton(a + (it - 2) * 15f) }
                        "d" -> intArrayOf(ton(a, 0f), ton(a, 0.45f), ton(a))
                        else -> intArrayOf(ton(a, 0.8f, 0.25f), ton(a), ton(a, 0.35f, 1f))
                    }, "${c(Katalog.renkler[renkSirasi].first)}: $ad")
                }
            }
            else -> kaydirmali {
                val t = Katalog.gruplar.getValue("renklendirme")
                addView(Secmeli(context, listOf(c("Gölgeler"), c("Orta tonlar"), c("Parlak alanlar"), c("Genel")), bolgeSirasi) {
                    bolgeSirasi = it
                    panelKur()
                })
                for (k in t.subList(bolgeSirasi * 3, bolgeSirasi * 3 + 3)) cubuk(k, if (k.ad.endsWith("_t")) IntArray(13) { ton(it * 30f) } else null)
                cubuk(t.last())
            }
        }, yer(DOLU, 0, 1f))
    }

    private fun ton(aci: Float, doygunluk: Float = 0.75f, parlaklik: Float = 0.85f) = Color.HSVToColor(floatArrayOf((aci + 360) % 360, doygunluk, parlaklik))

    private fun renkSecici(acilar: List<Float>, secili: Int, secildi: (Int) -> Unit) = dizi(false) {
        setPadding(dp(10), dp(4), dp(10), dp(4))
        acilar.forEachIndexed { i, a ->
            addView(FrameLayout(context).apply {
                val n = dp(if (i == secili) 30 else 24)
                addView(View(context).apply { background = yuvarlak(ton(a), 20f, if (i == secili) T.YAZI else null) }, FrameLayout.LayoutParams(n, n, Gravity.CENTER))
                contentDescription = c(Katalog.renkler[i].first)
                isSelected = i == secili
                isClickable = true
                isFocusable = true
                setOnClickListener { secildi(i) }
            }, yer(0, dp(44), 1f))
        }
    }

    private fun hazirPanel() = dizi(true) {
        val kendi = depo.hazirlar()
        val liste = listOf(c("Ayarsız") to Ayar.BOS) + Katalog.hazir.map { c(it.first) to Ayar.oku(it.second) } + kendi
        val resimler = ArrayList<ImageView>()
        addView(HorizontalScrollView(context).apply {
            isHorizontalScrollBarEnabled = false
            clipToPadding = false
            setPadding(dp(12), dp(14), dp(12), dp(4))
            addView(dizi(false) {
                liste.forEachIndexed { i, (ad, h) ->
                    addView(dizi(true) {
                        addView(ImageView(context).apply {
                            scaleType = ImageView.ScaleType.CENTER_CROP
                            background = yuvarlak(T.KART, 10f)
                            clipToOutline = true
                            resimler += this
                        }, yer(dp(88), dp(104)))
                        addView(yazi(ad, 11.5f, T.YAZI2).tekSatir().apply { gravity = Gravity.CENTER }, yer(dp(88), SARMA).bosluk(ust = dp(5)))
                        contentDescription = ad
                        isClickable = true
                        isFocusable = true
                        setOnClickListener { hazirUygula(h, 1.0) }
                        val n = i - (liste.size - kendi.size)
                        if (n >= 0) setOnLongClickListener {
                            komutlar(ad, listOf(c("Sil") to {
                                hazirSakla(kendi.filterIndexed { k, _ -> k != n })
                                panelKur()
                            }))
                            true
                        }
                    }, yer(SARMA, SARMA).bosluk(sag = dp(8)))
                }
                addView(simgeDugme(R.drawable.s_yeni, c("Şu anki ayarları kaydet...")) { hazirKaydet() }.apply {
                    background = yuvarlak(T.DUGME, 10f)
                }, yer(dp(64), dp(104)))
            })
        })
        cizici.kucukResimler(liste.map { p.hazirUygula(it.second) }) { i, b -> resimler[i].setImageBitmap(b) }
        sonHazir?.takeIf { it.first != Ayar.BOS }?.let { (h, guc) ->
            addView(Kaydirici(context, c("Gücü"), 0.0, 100.0, 1.0, 100.0) { v, s -> hazirUygula(h, v / 100, s) }.apply { deger = guc * 100 }, yer(DOLU, SARMA))
        }
    }

    private fun hazirUygula(h: Ayar, guc: Double, suruyor: Boolean = false) {
        val yeniden = sonHazir?.first != h
        degistir(p.hazirUygula(h, guc), suruyor, h to guc)
        if (yeniden && sekme == HAZIR) {  // gücü çubuğu gelsin, şeridin yeri kaymasın
            val x = ((panel.getChildAt(0) as LinearLayout).getChildAt(0) as HorizontalScrollView).scrollX
            panelKur()
            ((panel.getChildAt(0) as LinearLayout).getChildAt(0) as HorizontalScrollView).run { post { scrollTo(x, 0) } }
        }
    }

    private fun hazirSakla(liste: List<Pair<String, Ayar>>) = try {
        depo.hazirYaz(liste)
    } catch (e: IOException) {
        bildir(c("Düzenleme saklanamadı. Telefonda yer kalmamış olabilir."))
    }

    private fun hazirEkle(ad: String, a: Ayar): String {
        val var_ = depo.hazirlar()
        val alinmis = var_.map { it.first } + Katalog.hazir.map { it.first }
        val y = generateSequence(1) { it + 1 }.map { if (it == 1) ad else "$ad ($it)" }.first { it !in alinmis }
        hazirSakla(var_ + (y to a))
        if (sekme == HAZIR) panelKur()
        return y
    }

    private fun hazirKaydet() = adSor(c("Hazır ayar kaydet"), "") { hazirEkle(it, p) }

    private fun kirpPanel() = kaydirmali {
        val d = donusum(cizici.en, cizici.boy, p.kirp.copy(kutu = Kirp.TAM))
        addView(Secmeli(context, listOf(c("Serbest"), c("Asıl oran")) + ORANLAR.map { it.first }, oranSirasi) {
            oranSirasi = it
            val piksel = when (it) {
                0 -> null
                1 -> d.en.toDouble() / d.boy
                else -> ORANLAR[it - 2].second
            }
            tuval.oran = piksel?.let { o -> o * d.boy / d.en }
            tuval.oran?.let { o -> kirp(p.kirp.copy(kutu = KirpKutusu.oranla(p.kirp.kutu, o))) }
        })
        addView(dizi(false) {
            setPadding(dp(8), 0, dp(8), 0)
            addView(simgeDugme(R.drawable.s_sola, c("Sola döndür")) { dondur(-1) })
            addView(simgeDugme(R.drawable.s_saga, c("Sağa döndür")) { dondur(1) })
            addView(simgeDugme(R.drawable.s_cevir, c("Yatay çevir")) { kirp(p.kirp.cevir(true)) })
            addView(simgeDugme(R.drawable.s_cevir, c("Dikey çevir")) { kirp(p.kirp.cevir(false)) }.apply { rotation = 90f })
            addView(View(context), yer(0, 1, 1f))
            addView(dugme(c("Sıfırla")) {
                oranSirasi = 0
                tuval.oran = null
                kirp(Kirp())
                panelKur()
            }, yer(SARMA, dp(40)))
        })
        fun cubuk(ad: String, az: Double, adim: Double, deger: Double, yaz: (Double) -> Kirp) =
            addView(Kaydirici(context, ad, az, -az, adim) { v, s -> degistir(p.ile(yaz(v)), s) }.apply { this.deger = deger }, yer(DOLU, SARMA))
        cubuk(c("Eğiklik"), -45.0, 0.1, p.kirp.aci) { p.kirp.copy(aci = it) }
        cubuk(c("Dikey perspektif"), -100.0, 1.0, p.kirp.dikeyP) { p.kirp.copy(dikeyP = it) }
        cubuk(c("Yatay perspektif"), -100.0, 1.0, p.kirp.yatayP) { p.kirp.copy(yatayP = it) }
    }

    private fun kirp(k: Kirp) {
        degistir(p.ile(k), false)
        tuval.kutu = k.kutu
    }

    private fun dondur(yon: Int) {
        oranSirasi = 0
        tuval.oran = null
        kirp(p.kirp.dondur(yon))
        panelKur()
    }

    // ---------- menü, dosya, kaydetme ----------

    private fun digerMenu() = komutlar("", listOf(
        c("Bütün ayarları sıfırla") to {
            degistir(p.hazirUygula(Ayar.BOS).ile(Kirp()), false)
            tuval.kutu = Kirp.TAM
            panelKur()
        },
        c("Hazır ayar olarak kaydet...") to { hazirKaydet() },
        c("Ayarları dosya olarak paylaş...") to {
            adSor(c("Tarifin adı"), c("Tarifim")) { ad -> paylas(temizAd(ad) + ".tayf") { it.writeText(tarif(ad)) } }
        },
        c("Dosyadan ayar al...") to {
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 1)
            } catch (e: ActivityNotFoundException) {
                bildir(c("Telefonda dosya seçici yok."))
            }
        },
        c("Bilgisayarda sürdür...") to { bilgisayaraGonder() },
    ))

    private fun temizAd(s: String) = s.replace(Regex("[/\\\\:*?\"<>|]"), "_")

    /** Masaüstündeki "Paylaşmak için dosyaya kaydet" ile aynı biçim. LUT telefonda olmadığı için girmez. */
    private fun tarif(ad: String) = JSONObject().put("tayf_tarifi", 1).put("ad", ad).put("ayar", p.tarif().put("lut", JSONObject.NULL)).toString()

    private fun paylas(ad: String, yaz: (File) -> Unit) {
        val k = Saglayici.klasor(this)
        k.listFiles()?.forEach { it.delete() }
        val f = File(k, ad)
        try {
            yaz(f)
        } catch (e: IOException) {
            return bildir(c("Dosya hazırlanamadı."))
        }
        Saglayici.paylas(this, listOf(f))
    }

    /** Fotoğrafın aslı ile yanında duran .duzen.json: ikisi bilgisayarda aynı klasöre konunca Ayzıt kaldığı yerden açar. */
    private fun bilgisayaraGonder() = AltPencere(this, c("Bilgisayarda sürdür")) { pencere ->
        addView(yazi(c("Fotoğrafın aslı ve düzenlemesi iki dosya olarak gider. İkisini bilgisayarda aynı klasöre koy, fotoğrafı Tayf'ta aç: düzenleme kaldığı yerden gelir."), 14f, T.YAZI2))
        addView(dugme(c("Gönder"), true) {
            pencere.kapat()
            val ayar = p.json().toString()
            diskIs.execute {
                try {
                    val k = Saglayici.klasor(this@AyzitEkran)
                    k.listFiles()?.forEach { it.delete() }
                    val f = File(k, is_.ad)
                    val g = if (is_.uri.scheme == "file") File(is_.uri.path!!).inputStream() else contentResolver.openInputStream(is_.uri) ?: throw IOException(is_.ad)
                    g.use { a -> f.outputStream().use { a.copyTo(it) } }
                    val j = File(k, is_.ad + ".duzen.json")
                    j.writeText(ayar)
                    runOnUiThread { if (!isDestroyed) Saglayici.paylas(this@AyzitEkran, listOf(f, j)) }
                } catch (e: IOException) {
                    runOnUiThread { bildir(c("Dosya hazırlanamadı.")) }
                }
            }
        }, yer(DOLU, SARMA).bosluk(ust = dp(16)))
    }.ac()

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        if (istek != 1 || sonuc != RESULT_OK || !hazirMi) return
        try {
            val s = contentResolver.openInputStream(u)?.use { it.readNBytesUyumlu(20_000_000) } ?: throw IOException(u.toString())
            dosyadanAl(JSONObject(String(s)))
        } catch (e: IOException) {
            bildir(c("Bu dosya Tayf'ın ayar dosyası değil."))
        } catch (e: JSONException) {
            bildir(c("Bu dosya Tayf'ın ayar dosyası değil."))
        }
    }

    private fun java.io.InputStream.readNBytesUyumlu(enCok: Int): ByteArray {
        val o = java.io.ByteArrayOutputStream()
        val t = ByteArray(65536)
        while (true) {
            val n = read(t)
            if (n < 0) return o.toByteArray()
            if (o.size() + n > enCok) throw IOException("büyük")
            o.write(t, 0, n)
        }
    }

    /** .tayf tarifi hazır ayarlara eklenir ve uygulanır; .duzen.json bütün düzenlemenin yerine geçer. */
    private fun dosyadanAl(d: JSONObject) {
        val tarif = d.optJSONObject("ayar")
        if (tarif != null) {
            val a = Ayar.oku(tarif)
            val ad = hazirEkle(d.optString("ad").trim().take(40).ifEmpty { c("Tarif") }, a)
            hazirUygula(a, 1.0)
            return bildir(c("%s hazır ayarlara eklendi ve uygulandı.").format(ad))
        }
        if (!d.has("pozlama")) throw JSONException("ayar yok")
        degistir(Ayar.oku(d), false)
        tuval.kutu = p.kirp.kutu
        panelKur()
        val eksik = p.gosterilmeyen()
        if (eksik.isNotEmpty()) bildir(c("Bu düzenlemede telefonun gösteremediği ayarlar var, bilgisayarda yerinde durur: %s").format(eksik.joinToString { c(it) }))
    }

    private fun kaydetPenceresi() {
        val boylar = listOf(0, 2048, 1080)
        var boy = getSharedPreferences("ayar", Context.MODE_PRIVATE).getInt("boy", 0).coerceIn(boylar.indices)
        AltPencere(this, c("Fotoğrafı kaydet")) { pencere ->
            addView(yazi(c("Fotoğrafının aslı değişmez, yeni bir kopya oluşur."), 13f, T.YAZI3))
            addView(Secmeli(context, listOf(c("Tam boy"), "2048 px", "1080 px"), boy) {
                boy = it
                getSharedPreferences("ayar", Context.MODE_PRIVATE).edit().putInt("boy", it).apply()
            }.apply { setPadding(0, dp(12), 0, dp(12)) })
            addView(dizi(false) {
                addView(dugme(c("Paylaş")) {
                    pencere.kapat()
                    disaAktar(boylar[boy], true)
                }, yer(0, SARMA, 1f))
                addView(dugme(c("Galeriye kaydet"), true) {
                    pencere.kapat()
                    disaAktar(boylar[boy], false)
                }, yer(0, SARMA, 1f).bosluk(sol = dp(10)))
            })
        }.ac()
    }

    private fun disaAktar(uzun: Int, paylas: Boolean) {
        val cubuk = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progressTintList = ColorStateList.valueOf(T.VURGU)
        }
        val pencere = AltPencere(this, c("Kaydediliyor...")) { addView(cubuk, yer(DOLU, SARMA)) }.kapatilamaz().ac()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val i = Is(is_.id, is_.uri, is_.ad, 0, p)
        val ad = temizAd(i.ad.substringBeforeLast('.')) + "-tayf.jpg"
        fun bitti(f: () -> Unit) = runOnUiThread {
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            pencere.kapat()
            if (!isDestroyed) f()
        }
        val uyg = applicationContext
        diskIs.execute {
            try {
                val k = Saglayici.klasor(uyg)
                k.listFiles()?.forEach { it.delete() }
                val f = File(k, ad)
                Fotograf.disaAktar(uyg, i, uzun, f) { o -> runOnUiThread { cubuk.progress = (o * 100).toInt() } }
                if (!paylas) {
                    Fotograf.galeriye(uyg, f, ad)
                    f.delete()
                }
                bitti { if (paylas) Saglayici.paylas(this, listOf(f)) else bildir(c("Galeriye kaydedildi: Pictures/Tayf")) }
            } catch (e: IOException) {
                bitti { bildir(c("Fotoğraf kaydedilemedi. Telefonda yer kalmamış olabilir.")) }
            } catch (e: SecurityException) {
                bitti { bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir.")) }
            } catch (e: OutOfMemoryError) {
                bitti { bildir(c("Bu fotoğraf tam boyda belleğe sığmadı. 2048 px seçip yeniden dene.")) }
            }
        }
    }

    companion object {
        const val ID = "is"
        private const val HAZIR = 0
        private const val ISIK = 1
        private const val RENK = 2
        private const val DETAY = 3
        private const val KIRP = 4
        private val SEKMELER = listOf<Pair<Int, () -> String>>(
            R.drawable.s_filtre to { c("Hazır ayar") }, R.drawable.s_parlaklik to { c("Işık") }, R.drawable.s_damlalik to { c("Renk") },
            R.drawable.s_ayarlar to { c("Detay") }, R.drawable.s_kirp to { c("Kırp") },
        )
        private val ORANLAR = listOf("1:1" to 1.0, "4:5" to 0.8, "5:4" to 1.25, "3:4" to 0.75, "4:3" to 4 / 3.0, "2:3" to 2 / 3.0, "3:2" to 1.5, "9:16" to 9 / 16.0, "16:9" to 16 / 9.0)
    }
}
