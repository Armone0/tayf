// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.animation.ValueAnimator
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
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import org.json.JSONException
import org.json.JSONObject
import tayf.cekirdek.Ayar
import tayf.cekirdek.Duzelt
import tayf.cekirdek.Isle
import tayf.cekirdek.Katalog
import tayf.cekirdek.Kirp
import tayf.cekirdek.KirpKutusu
import tayf.cekirdek.Maske
import tayf.cekirdek.NoktaRenk
import tayf.cekirdek.Oneri
import tayf.cekirdek.Tanim
import tayf.cekirdek.donusum
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.BitmapKaynak
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.Lutlar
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
import tayf.mobil.ortak.dosyaAdi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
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
import java.io.File
import java.io.IOException
import java.util.concurrent.Executors

/** Ayzıt: bir fotoğrafın ışığı, rengi, ayrıntısı ve kırpması. */
class AyzitEkran : Activity(), Tuval.Dinleyen {
    private lateinit var depo: Depo
    private lateinit var is_: Is
    private lateinit var cizici: Cizici
    internal lateinit var tuval: Tuval
        private set
    private lateinit var panel: FrameLayout
    private lateinit var sekmeler: LinearLayout
    private lateinit var kutu: LinearLayout      // açılıp kapanan alt menü: başlık ve bölümün içi
    private lateinit var baslik: android.widget.TextView
    private lateinit var sifirla: View
    private lateinit var yanYana: ImageView
    private var geri: View? = null
    private var ileri: View? = null
    private var hazirMi = false
    private var ilkCizim = true

    internal var p = Ayar.BOS
        private set
    private val maske = MaskeBolumu(this)
    private val leke = LekeBolumu(this)
    private val gecmis = ArrayList<Ayar>()
    private var konum = 0
    private var sekme = ISIK
    private var acik = true   // alt menü
    private var oynat: ValueAnimator? = null
    private var damlalik: ((List<Double>) -> Unit)? = null  // fotoğraftan renk seçiliyor
    private var kanal = 0
    private var noktaSirasi = 0
    private var renkSirasi = 0
    private var bolgeSirasi = 0
    private var oranSirasi = 0
    private var sonHazir: Pair<Ayar, Double>? = null  // gücü değiştirilebilen hazır ayar
    private var ust: String? = null     // fotoğrafın üstünde sürükleyince değişen: t, d, p ya da egri
    private var ustIlk = Ayar.BOS
    private var ustPay = emptyMap<Int, Double>()
    private var ustYer = 0.0
    private var egriGorunum: Egri? = null
    private var kirpOneri: Triple<Any, List<List<Double>>, Int>? = null
    private val cubuklar = HashMap<String, Kaydirici>()
    private val bekle = Handler(Looper.getMainLooper())
    private val diskIs = Executors.newSingleThreadExecutor()

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        ekranKur()
        val id = s?.getString(ID) ?: intent.getStringExtra(ID)
        val uri = if (id != null) null else gelenUri()
        sekme = (s?.getInt("sekme") ?: ISIK).coerceIn(BOLUMLER.indices)
        acik = s?.getBoolean("acik") ?: true
        s?.let(maske::yukle)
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
            sekmeSec(sekme, acik)
            val eksik = p.gosterilmeyen()
            if (eksik.isNotEmpty()) bildir(c("Bu düzenlemede telefonun gösteremediği ayarlar var, bilgisayarda yerinde durur: %s").format(eksik.joinToString { e -> c(e) }))
        }, { acilamadi() })
    }

    override fun onSaveInstanceState(s: Bundle) {
        super.onSaveInstanceState(s)
        if (::is_.isInitialized) s.putString(ID, is_.id)
        s.putInt("sekme", sekme)
        s.putBoolean("acik", acik)
        maske.sakla(s)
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
                if (kucukResim) {
                    depo.resimYaz(i.id, cizici.kapak(i.ayar))
                    Depo.resimYazildi?.invoke()
                }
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
            sekmeSec(sekme, acik)
        }
    }

    private val yatik get() = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE

    private fun ekranKur() {
        damlalik = null
        tuval = Tuval(this).apply { histogram = tercih().getBoolean("histogram", true) }
        panel = FrameLayout(this)
        sekmeler = dizi(false) { setPadding(dp(6), dp(5), dp(6), dp(5)) }
        for ((i, b) in BOLUMLER.withIndex()) sekmeler.addView(sekmeDugmesi(i, b).apply { minimumWidth = dp(74) }, yer(SARMA, dp(58)))  // uzun adın düğmesi genişler
        val ust = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(4), dp(4), dp(10), dp(4))
            setBackgroundColor(T.CUBUK)
            addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
            geri = simgeDugme(R.drawable.s_geri, c("Geri al")) { gec(-1) }.also(::addView)
            ileri = simgeDugme(R.drawable.s_ileri, c("İleri al")) { gec(1) }.also(::addView)
            addView(View(context), yer(0, 1, 1f))
            yanYana = simgeDugme(R.drawable.s_oncesi, c("Yan yana")) { if (hazirMi) yanYanaSec(!tuval.yanYana) }.also(::addView)
            addView(simgeDugme(R.drawable.s_diger, c("Diğer")) { if (hazirMi) digerMenu() })
            addView(dugme(c("Dışa aktar"), true, R.drawable.s_aktar) { if (hazirMi) disaAktarPenceresi(diskIs) { listOf(Is(is_.id, is_.uri, is_.ad, 0, p)) } }, yer(SARMA, dp(38)).bosluk(sol = dp(6)))
        }
        kutu = dizi(true) {
            setBackgroundColor(T.PANEL)
            addView(View(context).apply { setBackgroundColor(T.CIZGI) }, yer(DOLU, 1))
            addView(dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(16), 0, dp(4), 0)
                baslik = yazi("", 15f, kalin = true).also { addView(it, yer(0, SARMA, 1f)) }
                sifirla = simgeDugme(R.drawable.s_sola, c("Bölümü sıfırla")) { bolumuSifirla() }.also(::addView)
                addView(simgeDugme(R.drawable.s_acik, c("Menüyü kapat")) { menuAc(false) })
                asagiKaydir(this)
            }, yer(DOLU, dp(42)))
            addView(panel, yer(DOLU, 0, 1f))
        }
        val serit = HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            isHorizontalFadingEdgeEnabled = true
            setFadingEdgeLength(dp(28))
            setBackgroundColor(T.CUBUK)
            addView(sekmeler)
        }
        val fotograf = FrameLayout(this).apply { addView(tuval, FrameLayout.LayoutParams(DOLU, DOLU)) }
        kokKur(dizi(true) {
            addView(ust, yer(DOLU, SARMA))
            addView(View(context).apply { setBackgroundColor(T.CIZGI) }, yer(DOLU, 1))
            if (yatik) {
                addView(dizi(false) {
                    addView(fotograf, yer(0, DOLU, 1f))
                    addView(kutu, yer(0, DOLU))
                }, yer(DOLU, 0, 1f))
            } else {
                addView(fotograf, yer(DOLU, 0, 1f))
                addView(kutu, yer(DOLU, 0))
            }
            addView(View(context).apply { setBackgroundColor(T.CIZGI) }, yer(DOLU, 1))
            addView(serit, yer(DOLU, SARMA))
        }, T.CUBUK)
        gecmisGoster()
    }

    /** Başlık aşağı çekilince menü kapanır. */
    @SuppressLint("ClickableViewAccessibility")
    private fun asagiKaydir(v: View) {
        var bas = 0f
        v.setOnTouchListener { _, e ->
            if (e.actionMasked == MotionEvent.ACTION_DOWN) bas = e.rawY
            if (e.actionMasked == MotionEvent.ACTION_UP && e.rawY - bas > dp(24f)) menuAc(false)
            true
        }
    }

    private fun sekmeDugmesi(i: Int, b: Bolum) = FrameLayout(this).apply {
        addView(dizi(true) {
            gravity = Gravity.CENTER
            setPadding(dp(6), 0, dp(6), 0)
            addView(ImageView(context).apply { setImageResource(b.simge) }, yer(dp(22), dp(22)))
            addView(yazi(b.ad(), 11f).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(4)))
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        addView(View(context).apply { background = yuvarlak(T.VURGU, 3f) }, FrameLayout.LayoutParams(dp(28), dp(3), Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        addView(View(context).apply { background = yuvarlak(T.VURGU, 3f) }, FrameLayout.LayoutParams(dp(6), dp(6), Gravity.TOP or Gravity.END).apply { setMargins(0, dp(8), dp(16), 0) })
        contentDescription = b.ad()
        isClickable = true
        isFocusable = true
        setOnClickListener { if (hazirMi) sekmeSec(i, !(acik && sekme == i)) }
    }

    /** Bölümü seçer. ac: alt menü açık mı; açık bölüme yeniden dokunmak menüyü kapatır. */
    private fun sekmeSec(i: Int, ac: Boolean) {
        val kirpiyordu = tuval.kirpma
        if (i != sekme) {
            damlalikBirak()
            ust = null
        }
        sekme = i
        tuval.kirpma = ac && i == KIRP
        if (i == KIRP) tuval.kutu = p.kirp.kutu
        if (ac) panelKur()
        menuAc(ac)
        sekmeler.getChildAt(i).let { v -> (sekmeler.parent as HorizontalScrollView).run { post { smoothScrollTo(v.left - (width - v.width) / 2, 0) } } }
        aracKur()
        if (kirpiyordu != tuval.kirpma || tuval.once == null) ciz(false)
    }

    private fun menuAc(ac: Boolean) {
        if (!ac) damlalikBirak()
        acik = ac
        if (!ac && tuval.kirpma) {
            tuval.kirpma = false
            ciz(false)
        }
        aracKur()
        sekmeleriBoya()
        val lp = kutu.layoutParams as LinearLayout.LayoutParams
        val simdi = if (yatik) lp.width else lp.height
        val hedef = if (!ac) 0 else if (yatik) dp(350) else dp(43 + BOLUMLER[sekme].boy)
        oynat?.cancel()
        fun koy(v: Int) {
            if (yatik) lp.width = v else lp.height = v
            kutu.layoutParams = lp
            kutu.visibility = if (v == 0 && hedef == 0) View.GONE else View.VISIBLE
        }
        if (simdi == hedef || tuval.width == 0) return koy(hedef)
        oynat = ValueAnimator.ofInt(simdi, hedef).apply {
            duration = 190
            interpolator = android.view.animation.DecelerateInterpolator()
            addUpdateListener { koy(it.animatedValue as Int) }
            addListener(object : android.animation.AnimatorListenerAdapter() {
                override fun onAnimationEnd(a: android.animation.Animator) = netlestir()
            })
            start()
        }
    }

    /** Maske ve leke bölümünde fotoğrafa dokunmak o aracı kullanır. */
    private fun aracKur() {
        val var_ = when (sekme) {
            MASKE -> maske.yerde
            LEKE -> true
            EGRI, KARISIM -> ust != null
            else -> false
        }
        val tur = if (acik && hazirMi && var_) sekme else -1
        if (tur < 0) tuval.arac = null
        else if (tuval.arac == null || aracTuru != tur) tuval.arac = when (tur) {
            MASKE -> maske.arac(tuval)
            LEKE -> leke.arac(tuval)
            else -> UstAraci(tuval, ::ustBasla, ::ustSurukle)
        }
        aracTuru = tur
        ortuYenile()
        val toz = tur == LEKE && leke.toz
        if (hazirMi && cizici.toz != toz) {
            cizici.toz = toz
            ciz(false)
        }
    }

    private var aracTuru = -1

    /** Basılan yerin hangi ayarları etkilediğini bulur. */
    private fun ustBasla(x: Float, y: Float): Boolean {
        val (a, b) = cevirici().fotografa(x, y)
        ustIlk = p
        if (sekme == EGRI) {
            ustYer = Oneri.egriYeri(cizici.kucukKaynak, p, a, b) ?: return false
            return true
        }
        ustPay = Oneri.renkPaylari(cizici.kucukKaynak, p, a, b) ?: return false
        if (ustPay.isEmpty()) bildir(c("Burası renksiz. Rengi belli olan bir yere bas."))
        else renkSirasi = ustPay.maxBy { it.value }.key
        panelKur()
        return ustPay.isNotEmpty()
    }

    private fun ustSurukle(yol: Double, suruyor: Boolean) {
        if (sekme == EGRI) {
            val n = if (yol == 0.0) ustIlk.egri.getValue("rgb") else Oneri.egriSurukle(ustIlk.egri.getValue("rgb"), ustYer, yol) ?: return
            degistir(ustIlk.ile("rgb", n), suruyor)
            egriGorunum?.noktalar = n
        } else {
            degistir(ustIlk.ile(ustPay.entries.associate { (i, pay) -> "hsl_$ust$i".let { it to Math.rint(ustIlk[it] + yol * pay / 2).coerceIn(-100.0, 100.0) + 0.0 } }), suruyor)
            if (suruyor) degerleriGoster() else panelKur()
        }
    }

    /** Kişiyi ya da manzaranın bir yerini arar. tamam yalnız bulununca çağrılır. */
    internal fun bul(yer: String, tamam: (Maske) -> Unit) {
        val ilerle = Ilerleme(this, c("%s aranıyor...").format(c(yer)), belirsiz = true)
        cizici.bul(p, yer) { s ->
            ilerle.bitti {
                val m = s.getOrNull()
                if (m != null) tamam(m)
                else bildir(if (s.isFailure) c("Maske yapılamadı. Telefonun belleği yetmemiş olabilir.") else c("Bu fotoğrafta bulunamadı: %s. Fırça ya da Renk aralığı maskesini deneyebilirsin.").format(c(yer)))
            }
        }
    }

    internal fun minyatur() = Oneri.minyatur(cizici.en, cizici.boy, p.kirp, "Minyatür")

    internal fun ortuYenile() {
        val g = if (aracTuru == MASKE) maske.gosterilen else null
        if (g == null) tuval.ortu = null
        else cizici.ortu(p, g) { if (aracTuru == MASKE && maske.gosterilen != null) tuval.ortu = it }
    }

    internal fun cevirici() = Cevirici(tuval, cizici.en, cizici.boy, p)

    internal fun lekeBul(n: List<Pair<Double, Double>>, yaricap: Double, bitti: (tayf.cekirdek.Leke) -> Unit) = cizici.leke(p, n, yaricap, bitti)

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (damlalik != null) damlalikBirak() else if (acik && hazirMi) menuAc(false) else @Suppress("DEPRECATION") super.onBackPressed()
    }

    private fun sekmeleriBoya() {
        for ((n, b) in BOLUMLER.withIndex()) (sekmeler.getChildAt(n) as FrameLayout).run {
            val secili = n == sekme && acik
            val renk = if (secili) T.VURGU else T.YAZI2
            isSelected = secili
            background = dalga(if (secili) yuvarlak(T.SECILI, 8f) else null, 8f)
            (getChildAt(0) as LinearLayout).run {
                (getChildAt(0) as ImageView).imageTintList = ColorStateList.valueOf(renk)
                (getChildAt(1) as android.widget.TextView).setTextColor(renk)
            }
            getChildAt(1).visibility = if (secili) View.VISIBLE else View.GONE
            getChildAt(2).visibility = if (hazirMi && p.degisik(b.ayarlar())) View.VISIBLE else View.GONE
        }
        sifirla.visibility = if (hazirMi && p.degisik(BOLUMLER[sekme].ayarlar())) View.VISIBLE else View.INVISIBLE
    }

    private fun bolumuSifirla() {
        oranSirasi = 0
        tuval.oran = null
        degistir(p.al(Ayar.BOS, BOLUMLER[sekme].ayarlar()).let { if (sekme == LUT) it.ile("lut_guc", 0.0) else it }, false)
        tuval.kutu = p.kirp.kutu
        panelKur()
    }

    private fun yanYanaSec(ac: Boolean) {
        tuval.yanYana = ac
        yanYana.isSelected = ac
        yanYana.imageTintList = ColorStateList.valueOf(if (ac) T.VURGU else T.YAZI)
        yanYana.background = dalga(if (ac) yuvarlak(T.SECILI, 8f, T.CIZGI) else null, 8f)
        if (ac && tuval.kirpma) menuAc(false)
        netlestir()
    }

    internal fun panelKur() {
        cubuklar.clear()
        panel.removeAllViews()
        baslik.text = BOLUMLER[sekme].ad()
        panel.addView(when (sekme) {
            HAZIR -> hazirPanel()
            KIRP -> kirpPanel()
            MASKE -> maske.panel()
            LEKE -> leke.panel()
            ISIK -> isikPanel()
            EGRI -> egriPanel()
            RENK -> renkPanel()
            KARISIM -> karisimPanel()
            TEK -> tekRenkPanel()
            RENKLENDIRME -> renklendirmePanel()
            KALIBRASYON -> kalibrasyonPanel()
            LUT -> lutPanel()
            else -> kaydirmali { BOLUMLER[sekme].ayarlar().forEach { cubuk(Katalog.tanimlar.getValue(it)) } }
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        degerleriGoster()
        aracKur()
    }

    internal fun kaydirmali(kur: LinearLayout.() -> Unit) = ScrollView(this).apply {
        isVerticalFadingEdgeEnabled = true
        setFadingEdgeLength(dp(20))
        addView(dizi(true) {
            setPadding(0, dp(2), 0, dp(10))
            kur()
        })
    }

    internal fun dugmeler(vararg d: View) = HorizontalScrollView(this).apply {
        isHorizontalScrollBarEnabled = false
        clipToPadding = false
        setPadding(dp(16), dp(2), dp(8), dp(6))
        addView(dizi(false) { d.forEach { addView(it, yer(SARMA, dp(38)).bosluk(sag = dp(8))) } })
    }

    /** Açık ya da kapalı duran düğme. */
    internal fun sec(ad: String, secili: Boolean, simge: Int, tik: () -> Unit) = dugme(ad, false, simge, tik).apply {
        isSelected = secili
        minHeight = 0
        textSize = 13f
        if (secili) background = dalga(yuvarlak(T.SECILI, 8f, T.VURGU), 8f)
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

    internal fun degistir(yeni: Ayar, suruyor: Boolean, hazir: Pair<Ayar, Double>? = null) {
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
            sekmeleriBoya()
        }
        ciz(suruyor)
        ortuYenile()
    }

    private fun gec(yon: Int) = gecmiseGit(konum + yon)

    private fun gecmiseGit(n: Int) {
        if (!hazirMi || n !in gecmis.indices) return
        konum = n
        p = gecmis[konum]
        sonHazir = null
        tuval.kutu = p.kirp.kutu
        gecmisGoster()
        if (acik) panelKur()
        sekmeleriBoya()
        kaydet(false)
        ciz(false)
        ortuYenile()
    }

    private fun gecmisGoster() {
        geri?.isEnabled = konum > 0
        ileri?.isEnabled = konum < gecmis.size - 1
    }

    /** Kırparken kutunun dışı da görünür. */
    private fun gorunen(): Ayar = if (tuval.kirpma) p.ile(p.kirp.copy(kutu = Kirp.TAM)) else p

    private fun ciz(suruyor: Boolean) {
        if (!hazirMi) return
        bekle.removeCallbacksAndMessages(null)
        val q = gorunen()
        val d = donusum(cizici.en, cizici.boy, q.kirp)
        val hizli = suruyor || ilkCizim  // ağır düzenleme açılırken ekran boş kalmasın: önce küçük kopya görünür
        cizici.ciz(q, hizli) { b, dagilim, vektor ->
            tuval.dagilim = dagilim
            tuval.vektorskop = vektor
            tuval.goster(b, d.en, d.boy)
            if (ilkCizim) {
                ilkCizim = false
                if (!suruyor) ciz(false)
            }
            if (!hizli) {
                cizici.once(q) { o -> if (gorunen().kirp == q.kirp) tuval.once = o }
                netlestir()
            }
        }
    }

    private fun netlestir() {
        if (!hazirMi || !::cizici.isInitialized) return
        bekle.removeCallbacksAndMessages(null)
        bekle.postDelayed({
            cizici.netCiz(gorunen(), tuval.yanYana, tuval.gorunen(), tuval.ekranUzun) { b: Bitmap, o: Bitmap?, r: RectF -> tuval.netGoster(b, o, r) }
        }, 180)
    }

    override fun gorunumDegisti() = netlestir()

    /** Damlalık açıksa renk alınır, değilse alt menü kapanır. */
    override fun dokundu(x: Double?, y: Double?) {
        val f = damlalik ?: return if (acik && tuval.arac == null) menuAc(false) else Unit
        if (x == null || y == null) return
        val d = donusum(cizici.en, cizici.boy, p.kirp)
        val (sx, sy) = d.M.tersi().tasi(x * d.en - 0.5, y * d.boy - 0.5)
        val uzun = maxOf(cizici.en, cizici.boy)
        Isle.renkAl(cizici.kaynak, p, (sx + 0.5) / uzun, (sy + 0.5) / uzun)?.let(f)
    }

    internal val damlalikAcik get() = damlalik != null

    internal fun damlalikAc(ipucu: String, f: (List<Double>) -> Unit) {
        damlalik = f
        bildir(ipucu)
    }

    internal fun damlalikBirak() {
        if (damlalik == null) return
        damlalik = null
        if (acik) panelKur()
    }

    override fun kutuDegisti(k: List<Double>, suruyor: Boolean) {
        p = p.ile(p.kirp.copy(kutu = k))
        if (!suruyor) degistir(p, false)
    }

    // ---------- bölümler ----------

    private fun isikPanel() = kaydirmali {
        addView(dugmeler(dugme(c("Otomatik"), simge = R.drawable.s_otomatik) { degistir(p.ile(Isle.otomatikIsik(cizici.kaynak, p.kirp)), false) }))
        Katalog.gruplar.getValue("isik").forEach { cubuk(it) }
    }

    private fun egriPanel() = egriGovde(p.egri, { tuval.dagilim }) { k, n, s -> degistir(p.ile(k, n), s) }

    /** Kanal düğmeleri ve eğri; maske de kendi eğrisi için kullanır. */
    internal fun egriGovde(egri: Map<String, List<Pair<Double, Double>>>, dagilim: (() -> IntArray?)?, yaz: (String, List<Pair<Double, Double>>, Boolean) -> Unit): View = dizi(false) {
        setPadding(dp(8), 0, dp(8), dp(8))
        val renkler = listOf(T.YAZI, 0xFFE05A5A.toInt(), 0xFF4FAF63.toInt(), 0xFF5A86E0.toInt())
        val k = Ayar.KANALLAR[kanal]
        addView(dizi(true) {
            gravity = Gravity.CENTER
            renkler.forEachIndexed { i, r ->
                addView(renkDugmesi(r, i == kanal, listOf(c("Hepsi"), c("Kırmızı"), c("Yeşil"), c("Mavi"))[i]) {
                    kanal = i
                    if (i != 0) ust = null  // basılan yerin parlaklığı bütün kanalların eğrisinde aranır
                    panelKur()
                }, yer(dp(48), 0, 1f))
            }
            if (dagilim != null) addView(simgeDugme(R.drawable.s_hedef, c("Fotoğrafta sürükle")) {
                ust = if (ust == null) "egri" else null
                if (ust != null) {
                    kanal = 0
                    bildir(c("Fotoğrafta bir yere bas. Yukarı sürükleyince o parlaklıktaki yerler açılır, aşağı sürükleyince koyulaşır."))
                }
                panelKur()
            }.apply {
                isSelected = ust != null
                imageTintList = ColorStateList.valueOf(if (ust != null) T.VURGU else T.YAZI)
                background = dalga(if (ust != null) yuvarlak(T.SECILI, 8f, T.CIZGI) else null, 8f)
            }, yer(dp(44), dp(44)))
        }, yer(dp(48), DOLU))
        addView(Egri(context, renkler[kanal], dagilim ?: { null }) { n, s -> yaz(k, n, s) }.apply {
            noktalar = egri.getValue(k)
            egriGorunum = this
        }, yer(0, DOLU, 1f))
    }

    /** Maskenin renk çemberi: solda çember, sağda bölgesi. */
    internal fun tekerler(t: List<Tanim>, al: (String) -> Double, yaz: (Map<String, Double>, Boolean) -> Unit): View = dizi(false) {
        gravity = Gravity.CENTER_VERTICAL
        val (ton, miktar) = t.subList(bolgeSirasi * 2, bolgeSirasi * 2 + 2)
        addView(Teker(context) { a, m, s -> yaz(mapOf(ton.ad to a, miktar.ad to m), s) }.apply { goster(al(ton.ad), al(miktar.ad)) }, yer(dp(170), DOLU).bosluk(sol = dp(8)))
        addView(dizi(true) {
            gravity = Gravity.CENTER
            listOf(c("Gölgeler"), c("Orta tonlar"), c("Parlak alanlar"), c("Genel")).forEachIndexed { i, ad ->
                val dolu = al(t[i * 2 + 1].ad) != 0.0
                addView(dugme(if (dolu) "$ad  •" else ad) {
                    bolgeSirasi = i
                    panelKur()
                }.apply {
                    minHeight = 0
                    textSize = 13f
                    isSelected = i == bolgeSirasi
                    if (isSelected) {
                        setTextColor(T.VURGU)
                        background = dalga(yuvarlak(T.SECILI, 8f, T.VURGU), 8f)
                    }
                }, yer(DOLU, dp(34)).bosluk(alt = dp(6)))
            }
        }, yer(0, DOLU, 1f).bosluk(sol = dp(12), sag = dp(16)))
    }

    private fun renkPanel() = kaydirmali {
        addView(dugmeler(
            dugme(c("Otomatik"), simge = R.drawable.s_otomatik) { Isle.otomatikBeyaz(cizici.kucukKaynak, p)?.let { degistir(p.ile(it), false) } ?: bildir(c("Bu fotoğrafta ışığın rengi okunamadı.")) },
            dugme(c("Beyaz ayarı"), damlalik != null, R.drawable.s_damlalik) {
                if (damlalik != null) return@dugme damlalikBirak()
                damlalikAc(c("Fotoğrafta gri ya da beyaz olması gereken bir yere dokun.")) { r ->
                    val b = Isle.beyazAyari(r) ?: return@damlalikAc bildir(c("Burası çok koyu ya da çok parlak, başka bir yer dene."))
                    degistir(p.ile(b), false)
                    damlalikBirak()
                }
                panelKur()
            },
            dugme(c("Siyah beyaz"), p["doygunluk"] == -100.0) {
                degistir(p.ile("doygunluk", if (p["doygunluk"] == -100.0) 0.0 else -100.0), false)
                panelKur()
            },
        ))
        Katalog.gruplar.getValue("renk").forEach {
            cubuk(it, when (it.ad) {
                "sicaklik", "ton" -> renkSeridi(it.ad)
                else -> intArrayOf(0xFF777777.toInt(), 0xFFE04848.toInt())
            })
        }
    }

    internal fun renkSeridi(ad: String) =
        if (ad == "ton") intArrayOf(0xFF4FA85A.toInt(), 0xFF8A8A8A.toInt(), 0xFFC05AB0.toInt()) else intArrayOf(0xFF4A7FD6.toInt(), 0xFF8A8A8A.toInt(), 0xFFE0A63C.toInt())

    private fun karisimPanel() = kaydirmali {
        val aci = Katalog.renkler.map { it.second.toFloat() }
        addView(dizi(false) {
            setPadding(dp(10), 0, dp(10), dp(2))
            aci.forEachIndexed { i, a ->
                addView(renkDugmesi(ton(a), i == renkSirasi, c(Katalog.renkler[i].first), p.degisik(listOf("hsl_t$i", "hsl_d$i", "hsl_p$i"))) {
                    renkSirasi = i
                    panelKur()
                }, yer(0, dp(46), 1f))
            }
        })
        addView(dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            addView(ImageView(context).apply {
                setImageResource(R.drawable.s_hedef)
                imageTintList = ColorStateList.valueOf(T.YAZI2)
                contentDescription = c("Fotoğrafta sürükle")
            }, yer(dp(20), dp(20)).bosluk(sol = dp(16)))
            addView(dugmeler(*listOf("t" to c("Ton"), "d" to c("Doygunluk"), "p" to c("Parlaklık")).map { (t, ad) ->
                sec(ad, ust == t, 0) {
                    ust = if (ust == t) null else t
                    if (ust != null) bildir(c("Fotoğrafta bir renge bas, yukarı ya da aşağı sürükle. O renk her yerde birlikte değişir."))
                    panelKur()
                }.apply { contentDescription = c("Fotoğrafta sürükle") + ": " + ad }
            }.toTypedArray()).apply { setPadding(dp(10), dp(2), dp(8), dp(6)) }, yer(0, SARMA, 1f))
        })
        val a = aci[renkSirasi]
        for ((tur, ad) in listOf("t" to c("Ton"), "d" to c("Doygunluk"), "p" to c("Parlaklık"))) {
            cubuk(Katalog.gruplar.getValue("hsl_$tur")[renkSirasi], when (tur) {
                "t" -> IntArray(5) { ton(a + (it - 2) * 15f) }
                "d" -> intArrayOf(ton(a, 0f), ton(a, 0.45f), ton(a))
                else -> intArrayOf(ton(a, 0.8f, 0.25f), ton(a), ton(a, 0.35f, 1f))
            }, ad)
        }
    }

    /** Fotoğraftan seçilen renkler; her birinin kendi çubukları var. */
    private fun tekRenkPanel() = kaydirmali {
        val r = p.renkler
        noktaSirasi = noktaSirasi.coerceIn(0, maxOf(0, r.size - 1))
        addView(dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(10), 0, dp(10), dp(2))
            r.forEachIndexed { i, n ->
                addView(renkDugmesi(Color.rgb(n.renk[0].toFloat(), n.renk[1].toFloat(), n.renk[2].toFloat()), i == noktaSirasi, c("Renk") + " ${i + 1}") {
                    noktaSirasi = i
                    panelKur()
                }, yer(dp(40), dp(46)))
            }
            if (r.size < NoktaRenk.COK) addView(dugme(c("Renk seç"), damlalik != null, R.drawable.s_damlalik) {
                if (damlalik != null) return@dugme damlalikBirak()
                damlalikAc(c("Fotoğrafta değiştirmek istediğin renge dokun.")) { renk ->
                    noktaSirasi = p.renkler.size
                    degistir(p.renklerle(p.renkler + NoktaRenk(renk)), false)
                    damlalikBirak()
                }
                panelKur()
            }, yer(SARMA, dp(38)).bosluk(sol = dp(6)))
            addView(View(context), yer(0, 1, 1f))
            if (r.isNotEmpty()) addView(simgeDugme(R.drawable.s_sil, c("Kaldır")) {
                degistir(p.renklerle(p.renkler.filterIndexed { i, _ -> i != noktaSirasi }), false)
                panelKur()
            })
        })
        val n = r.getOrNull(noktaSirasi) ?: return@kaydirmali addView(yazi(c("Fotoğraftan bir renk seç; yalnız o renge benzeyen yerler değişir."), 13.5f, T.YAZI2), yer(DOLU, SARMA).bosluk(dp(16), dp(10), dp(16)))
        fun yaz(f: (NoktaRenk) -> NoktaRenk, s: Boolean) = degistir(p.renklerle(p.renkler.mapIndexed { i, x -> if (i == noktaSirasi) f(x) else x }), s)
        for (t in Katalog.nokta) {
            val (ilk, v) = when (t.ad) {
                "ton" -> 0.0 to n.ton
                "doygunluk" -> 0.0 to n.doygunluk
                "parlaklik" -> 0.0 to n.parlaklik
                else -> 30.0 to n.yayilim
            }
            addView(Kaydirici(context, c(t.etiket), t.az, t.cok, t.adim, ilk) { d, s ->
                yaz({ x ->
                    when (t.ad) {
                        "ton" -> x.copy(ton = d)
                        "doygunluk" -> x.copy(doygunluk = d)
                        "parlaklik" -> x.copy(parlaklik = d)
                        else -> x.copy(yayilim = d)
                    }
                }, s)
            }.apply { deger = v }, yer(DOLU, SARMA))
        }
    }

    private fun renklendirmePanel() = dizi(true) {
        val t = Katalog.gruplar.getValue("renklendirme")
        addView(Secmeli(context, listOf(c("Gölgeler"), c("Orta tonlar"), c("Parlak alanlar"), c("Genel")), bolgeSirasi) {
            bolgeSirasi = it
            panelKur()
        })
        val (ton, miktar, parlak) = t.subList(bolgeSirasi * 3, bolgeSirasi * 3 + 3)
        addView(dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            val teker = Teker(context) { a, m, s ->
                degistir(p.ile(mapOf(ton.ad to a, miktar.ad to m)), s)
                degerleriGoster()
            }.apply { goster(p[ton.ad], p[miktar.ad]) }
            addView(teker, yer(dp(150), dp(150)).bosluk(sol = dp(8)))
            addView(dizi(true) {
                for (k in listOf(ton, miktar)) addView(Kaydirici(context, c(k.etiket), k.az, k.cok, k.adim, 0.0, if (k === ton) IntArray(13) { ton(it * 30f) } else null) { v, s ->
                    degistir(p.ile(k.ad, v), s)
                    teker.goster(p[ton.ad], p[miktar.ad])
                }.also {
                    it.deger = p[k.ad]
                    cubuklar[k.ad] = it
                }, yer(DOLU, SARMA))
                cubuk(parlak)
                cubuk(t.last())
            }, yer(0, SARMA, 1f))
        }, yer(DOLU, 0, 1f))
    }

    private fun kalibrasyonPanel() = kaydirmali {
        for (t in Katalog.gruplar.getValue("kalibrasyon")) {
            val a = t.ad.last().digitToIntOrNull()?.let { it * 120f }
            cubuk(t, when {
                a == null -> intArrayOf(0xFF4FA85A.toInt(), 0xFF8A8A8A.toInt(), 0xFFC05AB0.toInt())
                t.ad.startsWith("kal_t") -> IntArray(5) { ton(a + (it - 2) * 15f) }
                else -> intArrayOf(ton(a, 0f), ton(a))
            })
        }
    }

    internal fun ton(aci: Float, doygunluk: Float = 0.75f, parlaklik: Float = 0.85f) = Color.HSVToColor(floatArrayOf((aci + 360) % 360, doygunluk, parlaklik))

    private fun renkDugmesi(renk: Int, secili: Boolean, ad: String, nokta: Boolean = false, tik: () -> Unit) = FrameLayout(this).apply {
        val n = dp(if (secili) 32 else 24)
        addView(View(context).apply {
            background = yuvarlak(T.PANEL, 20f, if (secili) T.VURGU else Color.TRANSPARENT)
        }, FrameLayout.LayoutParams(n, n, Gravity.CENTER))
        val ic = dp(24)
        addView(View(context).apply { background = yuvarlak(renk, 20f) }, FrameLayout.LayoutParams(ic, ic, Gravity.CENTER))
        if (nokta) addView(View(context).apply { background = yuvarlak(T.VURGU, 3f) }, FrameLayout.LayoutParams(dp(5), dp(5), Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL))
        contentDescription = ad
        isSelected = secili
        isClickable = true
        isFocusable = true
        setOnClickListener { tik() }
    }

    private fun hazirPanel() = dizi(true) {
        val kendi = depo.hazirlar()
        val liste = listOf(c("Ayarsız") to Ayar.BOS) + Katalog.hazir.map { c(it.first) to Ayar.oku(it.second) } + kendi
        addView(resimSeridi(liste.map { (ad, h) -> ad to p.hazirUygula(h) }, -1, c("Şu anki ayarları kaydet..."), { hazirKaydet() }, { i ->
            val n = i - (liste.size - kendi.size)
            if (n >= 0) menu(liste[i].first, listOf(Satir(c("Hazır ayarı sil"), R.drawable.s_sil, tehlike = true) {
                hazirSakla(kendi.filterIndexed { k, _ -> k != n })
                panelKur()
            }))
        }) { hazirUygula(liste[it].second, 1.0) })
        sonHazir?.takeIf { it.first != Ayar.BOS }?.let { (h, guc) ->
            addView(Kaydirici(context, c("Gücü"), 0.0, 100.0, 1.0, 100.0) { v, s -> hazirUygula(h, v / 100, s) }.apply { deger = guc * 100 }, yer(DOLU, SARMA))
        }
    }

    /** Her biri fotoğrafın o ayarla görünüşü olan yatay liste; sonunda ekleme düğmesi. */
    private fun resimSeridi(liste: List<Pair<String, Ayar>>, secili: Int, ekleAdi: String, ekle: () -> Unit, uzunBas: (Int) -> Unit, sec: (Int) -> Unit): View {
        val resimler = ArrayList<ImageView>()
        val serit = HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            clipToPadding = false
            setPadding(dp(12), dp(2), dp(12), dp(4))
            addView(dizi(false) {
                liste.forEachIndexed { i, (ad, _) ->
                    addView(dizi(true) {
                        addView(ImageView(context).apply {
                            scaleType = ImageView.ScaleType.CENTER_CROP
                            background = yuvarlak(T.KART, 10f)
                            clipToOutline = true
                            if (i == secili) foreground = yuvarlak(0, 10f).apply { setStroke(dp(2), T.VURGU) }
                            resimler += this
                        }, yer(dp(88), dp(104)))
                        addView(yazi(ad, 11.5f, T.YAZI2).tekSatir().apply { gravity = Gravity.CENTER }, yer(dp(88), SARMA).bosluk(ust = dp(5)))
                        contentDescription = ad
                        isSelected = i == secili
                        isClickable = true
                        isFocusable = true
                        setOnClickListener { sec(i) }
                        setOnLongClickListener {
                            uzunBas(i)
                            true
                        }
                    }, yer(SARMA, SARMA).bosluk(sag = dp(8)))
                }
                addView(simgeDugme(R.drawable.s_yeni, ekleAdi, ekle).apply {
                    background = yuvarlak(T.DUGME, 10f, T.CIZGI)
                }, yer(dp(64), dp(104)))
            })
        }
        cizici.kucukResimler(liste.map { it.second }) { i, b -> resimler[i].setImageBitmap(b) }
        return serit
    }

    /** Paneli yeniler, üstündeki şeridin yeri kaymaz. */
    private fun seritYenile() {
        fun serit() = (panel.getChildAt(0) as? LinearLayout)?.getChildAt(0) as? HorizontalScrollView
        val x = serit()?.scrollX ?: 0
        panelKur()
        serit()?.run { post { scrollTo(x, 0) } }
    }

    /** Film ve sinema renkleri: .cube tabloları. */
    private fun lutPanel() = dizi(true) {
        val liste = listOf<String?>(null) + Lutlar.hepsi()
        addView(resimSeridi(liste.map { ad -> (ad?.let(Lutlar::gorunen) ?: c("Yok")) to p.lutla(ad).ile("lut_guc", if (ad == null) 0.0 else 100.0) }, liste.indexOf(p.lut),
            c("Dosyadan ekle..."), { dosyaSec(LUT_SEC) }, { i ->
                val ad = liste[i]
                if (ad != null) menu(Lutlar.gorunen(ad), listOf(Satir(c("LUT'u sil"), R.drawable.s_sil, aciklama = c("Onu kullanan fotoğraflar LUT'suz görünür."), tehlike = true) {
                    Lutlar.sil(ad)
                    if (p.lut == ad) degistir(p.lutla(null).ile("lut_guc", 0.0), false) else ciz(false)
                    panelKur()
                }))
            }) { i ->
            degistir(p.lutla(liste[i]).ile("lut_guc", if (liste[i] == null) 0.0 else 100.0), false)
            seritYenile()
        })
        if (p.lut != null && p.lut in liste) cubuk(Katalog.tanimlar.getValue("lut_guc"))
        else if (p.lut != null || liste.size == 1) addView(yazi(if (p.lut != null) c("Dosyası bulunamadı, fotoğraf LUT'suz gösteriliyor.") else c("Film renkleri için hazır tablolar. İnternetten indirdiğin .cube dosyasını artıya basıp seç."),
            13f, T.YAZI2), yer(DOLU, SARMA).bosluk(dp(16), dp(2), dp(16)))
    }

    private fun hazirUygula(h: Ayar, guc: Double, suruyor: Boolean = false) {
        val yeniden = sonHazir?.first != h
        degistir(p.hazirUygula(h, guc), suruyor, h to guc)
        if (yeniden && sekme == HAZIR && acik) seritYenile()  // gücü çubuğu gelsin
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
        if (sekme == HAZIR && acik) panelKur()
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
        })
        addView(dugmeler(
            dugme(c("Öner"), simge = R.drawable.s_otomatik) { kirpOner() },
            dugme(c("Ufku düzelt")) { duzelt(Duzelt.Tur.UFUK) },
            dugme(c("Dikleri düzelt")) { duzelt(Duzelt.Tur.DIKEY) },
            dugme(c("İkisini de düzelt")) { duzelt(Duzelt.Tur.TAM) },
        ))
        fun cubuk(ad: String, az: Double, adim: Double, deger: Double, yaz: (Double) -> Kirp) =
            addView(Kaydirici(context, ad, az, -az, adim) { v, s -> degistir(p.ile(yaz(v)), s) }.apply { this.deger = deger }, yer(DOLU, SARMA))
        cubuk(c("Eğiklik"), -45.0, 0.1, p.kirp.aci) { p.kirp.copy(aci = it) }
        cubuk(c("Dikey perspektif"), -100.0, 1.0, p.kirp.dikeyP) { p.kirp.copy(dikeyP = it) }
        cubuk(c("Yatay perspektif"), -100.0, 1.0, p.kirp.yatayP) { p.kirp.copy(yatayP = it) }
    }

    private fun duzelt(tur: Duzelt.Tur) {
        val once = p
        cizici.duzelt(p, tur) { k ->
            if (k == null) return@duzelt bildir(c("Bu fotoğrafta düzeltmeye yetecek kadar belirgin çizgi bulunamadı."))
            if (p != once || sekme != KIRP) return@duzelt  // bu arada başka bir şey değişti
            if (k == p.kirp) return@duzelt bildir(c("Fotoğraf zaten düz görünüyor."))
            oranSirasi = 0
            tuval.oran = null
            kirp(k)
            panelKur()
        }
    }

    /** Bastıkça önerileri sırayla gösterir; döndürme ya da oran değişince yeniden arar. */
    private fun kirpOner() {
        val k = p.kirp.copy(kutu = Kirp.TAM)
        val anahtar = k to tuval.oran
        fun goster(l: List<List<Double>>, i: Int) {
            kirpOneri = Triple(anahtar, l, i)
            if (l.isEmpty()) return bildir(c("Bu fotoğraf böyle iyi duruyor, daha iyi bir kırpma bulunamadı."))
            kirp(k.copy(kutu = l[i]))
            bildir(c("Öneri %d / %d").format(i + 1, l.size))
        }
        kirpOneri?.takeIf { it.first == anahtar && it.second.isNotEmpty() }?.let { (_, l, i) -> return goster(l, (i + 1) % l.size) }
        val d = donusum(cizici.en, cizici.boy, k)
        cizici.kirpOner(k, tuval.oran?.let { it * d.en / d.boy }) { l -> if (sekme == KIRP && p.kirp.copy(kutu = Kirp.TAM) == k) goster(l, 0) }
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

    private fun digerMenu() {
        val resim = ImageView(this).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            background = yuvarlak(T.KART, 12f)
            clipToOutline = true
            android.graphics.BitmapFactory.decodeFile(depo.kucukResim(is_.id).path)?.let(::setImageBitmap)
        }
        menu(
            is_.ad,
            listOf(
                Satir(c("Geçmiş"), R.drawable.s_gecmis, deger = if (konum > 0) "$konum" else "") { gecmisPenceresi() },
                Satir(c("Önceki fotoğrafın ayarları"), R.drawable.s_sola) { oncekiAyar() },
                Satir(c("Başka fotoğrafın renklerini al..."), R.drawable.s_palet) { dosyaSec(RENK_AL) },
                Satir(c("Hazır ayar olarak kaydet..."), R.drawable.s_filtre) { hazirKaydet() },
            ),
            listOf(
                Satir(c("Histogram"), R.drawable.s_histogram, anahtar = tuval.histogram) {
                    tuval.histogram = !tuval.histogram
                    tercih().edit().putBoolean("histogram", tuval.histogram).apply()
                },
                Satir(c("Vektörskop"), R.drawable.s_hedef, aciklama = c("Renklerin dağılımı. Çizgi, insan teninin yönü."), anahtar = cizici.vektorskop) {
                    cizici.vektorskop = !cizici.vektorskop
                    ciz(false)
                },
                Satir(c("Patlayan yerleri göster"), R.drawable.s_goz, aciklama = c("Ayrıntısı kalmayan parlak yer kırmızı, karanlık yer mavi."), anahtar = cizici.patlama) {
                    cizici.patlama = !cizici.patlama
                    ciz(false)
                },
            ),
            listOf(
                Satir(c("Bilgisayarda sürdür..."), R.drawable.s_gonder) { bilgisayaraGonder() },
                Satir(c("Ayarları dosya olarak paylaş..."), R.drawable.s_aktar) {
                    adSor(c("Tarifin adı"), c("Tarifim")) { ad -> paylas(temizAd(ad) + ".tayf") { it.writeText(tarif(ad)) } }
                },
                Satir(c("Dosyadan ayar al..."), R.drawable.s_klasor) { dosyaSec(AYAR_AL) },
            ),
            listOf(Satir(c("Bütün ayarları sıfırla"), R.drawable.s_sifirla, tehlike = true) {
                degistir(p.hazirUygula(Ayar.BOS).ile(Kirp()).maskelerle(emptyList()).lekelerle(emptyList()), false)
                tuval.kutu = Kirp.TAM
                if (acik) panelKur()
            }),
            altBaslik = (if (p.bayrak > 0) "✓ " else if (p.bayrak < 0) "✕ " else "") + "★".repeat(p.yildiz), resim = resim,
            hizli = listOf(
                Satir(c("İşaretle"), R.drawable.s_yildiz) { isaretSor(p) { f -> degistir(f(p), false) } },
                Satir(c("Kopyalar"), R.drawable.s_katmanlar) { kopyalar() },
                Satir(c("Ayarları kopyala"), R.drawable.s_kopyala) { kopyala() },
                Satir(c("Ayarları yapıştır"), R.drawable.s_yapistir) { yapistir() },
            ),
        )
    }

    private fun dosyaSec(istek: Int) = try {
        @Suppress("DEPRECATION")
        startActivityForResult(if (istek == RENK_AL) Fotograf.secici() else Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), istek)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    /** Kutularla seçilen ayarlar saklanır; başka fotoğrafta da yapıştırılır. */
    private fun kopyala() {
        val gruplar = Katalog.kopya.filter { (_, a) -> a.all { it in Katalog.tanimlar || it in listOf("egri", "renkler", "kirp", "maskeler", "lekeler", "lut") } }
        val secili = gruplar.map { it.first !in KOPYA_KAPALI }.toBooleanArray()
        AltPencere(this, c("Ayarları kopyala")) { pencere ->
            addView(kart(gruplar.mapIndexed { i, (ad, _) -> satir(Satir(c(ad), anahtar = secili[i]) { secili[i] = !secili[i] }) {} }))
            addView(pencereDugmeleri(dugme(c("Kopyala"), true) {
                pencere.kapat()
                val adlar = gruplar.indices.filter { secili[it] }.flatMap { gruplar[it].second }
                tercih().edit().putString("pano", JSONObject().put("adlar", org.json.JSONArray(adlar)).put("ayar", p.json()).toString()).apply()
                bildir(c("Kopyalandı. Başka bir fotoğrafı açıp menüden yapıştır."))
            }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
        }.ac()
    }

    private fun yapistir() {
        val (a, adlar) = pano() ?: return bildir(c("Önce bir fotoğrafın ayarlarını kopyala."))
        yerineKoy(p.al(a, adlar))
    }

    /** Masaüstündeki "Paylaşmak için dosyaya kaydet" ile aynı biçim; LUT'un tablosu da içindedir. */
    private fun tarif(ad: String): String {
        val lut = p.lut?.let(Lutlar::dosya)?.takeIf { it.exists() }
        val d = JSONObject().put("tayf_tarifi", 1).put("ad", ad).put("ayar", p.tarif().also { if (lut == null) it.put("lut", JSONObject.NULL) })
        lut?.let { d.put("lut", it.readText()) }
        return d.toString()
    }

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
        addView(yazi(c("Fotoğrafın aslı ve düzenlemesi iki dosya olarak gider. İkisini bilgisayarda aynı klasöre koy, fotoğrafı Tayf'ta aç: düzenleme kaldığı yerden gelir."), 14f, T.YAZI2).apply { setPadding(dp(4), 0, dp(4), 0) })
        if (p.lut != null) addView(yazi(c("LUT dosyası da gider. Bilgisayarda Ayzıt'ın LUT bölümünden onu bir kez seç."), 14f, T.YAZI2).apply { setPadding(dp(4), dp(10), dp(4), 0) })
        addView(pencereDugmeleri(dugme(c("Gönder"), true) {
            pencere.kapat()
            val ayar = p.json().toString()
            val lut = p.lut?.let(Lutlar::dosya)?.takeIf { it.exists() }
            diskIs.execute {
                try {
                    val k = Saglayici.klasor(this@AyzitEkran)
                    k.listFiles()?.forEach { it.delete() }
                    val f = File(k, is_.ad)
                    val g = if (is_.uri.scheme == "file") File(is_.uri.path!!).inputStream() else contentResolver.openInputStream(is_.uri) ?: throw IOException(is_.ad)
                    g.use { a -> f.outputStream().use { a.copyTo(it) } }
                    val j = File(k, is_.ad + ".duzen.json")
                    j.writeText(ayar)
                    val l = lut?.copyTo(File(k, Lutlar.gorunen(lut.name) + ".cube"), true)
                    runOnUiThread { if (!isDestroyed) Saglayici.paylas(this@AyzitEkran, listOfNotNull(f, j, l)) }
                } catch (e: IOException) {
                    runOnUiThread { bildir(c("Dosya hazırlanamadı.")) }
                }
            }
        }), yer(DOLU, SARMA).bosluk(ust = dp(16)))
    }.ac()

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        if (logoSonucu(istek, sonuc, d)) return
        val u = d?.data ?: return
        if (sonuc != RESULT_OK || !hazirMi) return
        if (istek == RENK_AL) return renkleriAl(u)
        fun olmadi() = bildir(if (istek == LUT_SEC) c("Bu dosya kullanılabilir bir .cube LUT'u değil.") else c("Bu dosya Tayf'ın ayar dosyası değil."))
        try {
            val s = String(contentResolver.openInputStream(u)?.use { it.readNBytesUyumlu(20_000_000) } ?: throw IOException(u.toString()))
            if (istek == LUT_SEC) {
                degistir(p.lutla(lutAl(dosyaAdi(u).substringBeforeLast('.'), s)).ile("lut_guc", 100.0), false)
                if (sekme == LUT && acik) panelKur()
            } else dosyadanAl(JSONObject(s))
        } catch (e: IOException) {
            olmadi()
        } catch (e: JSONException) {
            olmadi()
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
            val o = Ayar.oku(tarif)
            val a = (d.opt("lut") as? String)?.let { o.lutla(lutAl(Lutlar.gorunen(o.lut ?: "lut-00000000.cube"), it)) } ?: o.lutla(null).ile("lut_guc", 0.0)
            val ad = hazirEkle(d.optString("ad").trim().take(40).ifEmpty { c("Tarif") }, a)
            hazirUygula(a, 1.0)
            return bildir(c("%s hazır ayarlara eklendi ve uygulandı.").format(ad))
        }
        if (!d.has("pozlama")) throw JSONException("ayar yok")
        degistir(Ayar.oku(d), false)
        tuval.kutu = p.kirp.kutu
        if (acik) panelKur()
        val eksik = p.gosterilmeyen()
        if (eksik.isNotEmpty()) bildir(c("Bu düzenlemede telefonun gösteremediği ayarlar var, bilgisayarda yerinde durur: %s").format(eksik.joinToString { c(it) }))
    }

    private fun yerineKoy(a: Ayar) {
        degistir(a, false)
        tuval.kutu = p.kirp.kutu
        if (acik) panelKur()
    }

    /** Adım adım yapılanlar, en yenisi üstte; dokunulan ana dönülür. */
    private fun gecmisPenceresi() = menu(c("Geçmiş"), gecmis.indices.reversed().map { i ->
        Satir(if (i == 0) c("Açıldığı gibi") else farkAdi(gecmis[i - 1], gecmis[i]), secili = i == konum) { gecmiseGit(i) }
    })

    /** En son düzenlenen öteki fotoğrafın ayarları; kırpma, maske ve leke gelmez. */
    private fun oncekiAyar() = diskIs.execute {
        val i = depo.hepsi().firstOrNull { it.id != is_.id && it.ayar.duzenli }
        runOnUiThread {
            if (isDestroyed) return@runOnUiThread
            if (i == null) return@runOnUiThread bildir(c("Daha önce düzenlenmiş başka fotoğraf yok."))
            yerineKoy(p.hazirUygula(i.ayar))
            bildir(c("%s fotoğrafının ayarları geldi.").format(i.ad))
        }
    }

    private fun renkleriAl(u: Uri) = diskIs.execute {
        val h = try {
            val a = depo.bilinen(u)?.ayar ?: Ayar.BOS  // Tayf'ta düzenlenmişse o hâlinin renkleri alınır
            val k = BitmapKaynak(Fotograf.oku(this, u, 500))
            val d = donusum(k.en, k.boy, a.kirp)
            Oneri.renkAktar(cizici.kucukKaynak, p.kirp, Isle.isle(k, a), d.en, d.boy)
        } catch (e: IOException) {
            null
        } catch (e: SecurityException) {
            null
        }
        runOnUiThread {
            if (isDestroyed) return@runOnUiThread
            if (h == null) return@runOnUiThread bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."))
            sekmeSec(HAZIR, true)
            hazirUygula(h, 0.7)
            bildir(c("Renkler geldi. Gücü çubuğuyla azalt ya da artır."))
        }
    }

    private fun lutAl(ad: String, metin: String): String = Lutlar.sakla(ad, metin) ?: throw JSONException("lut")

    /** Aynı fotoğrafın başka düzenlemeleri; masaüstündeki Kopyalar bölümüyle aynı. */
    private fun kopyalar(): Unit = AltPencere(this, c("Kopyalar"), c("Aynı fotoğrafın ikinci bir düzenlemesi. Fotoğraf dosyası çoğalmaz.")) { pencere ->
        if (p.kopyaAdlari.isNotEmpty()) addView(kart(p.kopyaAdlari.mapIndexed { i, ad ->
            dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                addView(satir(Satir(c(ad), secili = i == p.kopyaSirasi) { yerineKoy(p.kopyayaGec(i)) }, pencere::kapat), yer(0, SARMA, 1f))
                addView(simgeDugme(R.drawable.s_sil, c("Kopyayı sil")) {
                    pencere.kapat()
                    yerineKoy(p.kopyaSil(i))
                    if (p.kopyaAdlari.isNotEmpty()) kopyalar()
                })
            }
        }), yer(DOLU, SARMA).bosluk(alt = dp(14)))
        addView(pencereDugmeleri(dugme(c("Yeni kopya"), true) {
            pencere.kapat()
            p.yeniKopya()?.let {
                yerineKoy(it)
                bildir(c("%s açıldı. Yaptığın değişiklikler öteki kopyalara dokunmaz.").format(c(it.kopyaAdlari.last())))
            } ?: bildir(c("Kopya için yer kalmadı, önce birini sil."))
        }), yer(DOLU, SARMA))
    }.ac().let { }

    companion object {
        const val ID = "is"
        private const val HAZIR = 0
        private const val KIRP = 1
        private const val MASKE = 2
        private const val LEKE = 3
        private const val ISIK = 4
        private const val EGRI = 5
        private const val RENK = 6
        private const val KARISIM = 7
        private const val TEK = 8
        private const val RENKLENDIRME = 9
        private const val KALIBRASYON = 13
        private const val LUT = 14

        // startActivityForResult
        private const val AYAR_AL = 1
        private const val RENK_AL = 2
        private const val LUT_SEC = 3

        /** Alt şeritteki bölüm. boy: açılınca kapladığı yükseklik, dp; ayarlar: turuncu nokta ve sıfırlama bunlara bakar. */
        private class Bolum(val simge: Int, val ad: () -> String, val boy: Int, val ayarlar: () -> List<String>)

        private fun grup(ad: String): () -> List<String> = { Katalog.gruplar.getValue(ad).map { it.ad } }
        private val EFEKT = listOf("doku", "netlik", "sis", "parilti", "vinyet", "vinyet_gen", "gren", "gren_boy")
        private val BOLUMLER = listOf(
            Bolum(R.drawable.s_filtre, { c("Hazır ayarlar") }, 176) { emptyList() },
            Bolum(R.drawable.s_kirp, { c("Kırpma") }, 224) { listOf("kirp") },
            Bolum(R.drawable.s_maske, { c("Maskeler") }, 290) { listOf("maskeler") },
            Bolum(R.drawable.s_leke, { c("Leke silme") }, 160) { listOf("lekeler") },
            Bolum(R.drawable.s_parlaklik, { c("Işık") }, 222, grup("isik")),
            Bolum(R.drawable.s_egri, { c("Ton eğrisi") }, 264) { listOf("egri") },
            Bolum(R.drawable.s_palet, { c("Renk") }, 222, grup("renk")),
            Bolum(R.drawable.s_faderler, { c("Karışım") }, 230) { listOf("hsl_t", "hsl_d", "hsl_p").flatMap { grup(it)() } },
            Bolum(R.drawable.s_damlalik, { c("Tek renk") }, 226) { listOf("renkler") },
            Bolum(R.drawable.s_gecis, { c("Renklendirme") }, 222, grup("renklendirme")),
            Bolum(R.drawable.s_ogeler, { c("Efekt") }, 222) { EFEKT },
            Bolum(R.drawable.s_ayarlar, { c("Detay") }, 222) { grup("detay")() - EFEKT.toSet() },
            Bolum(R.drawable.s_objektif, { c("Objektif") }, 222, grup("objektif")),
            Bolum(R.drawable.s_kamera, { c("Kalibrasyon") }, 222, grup("kalibrasyon")),
            Bolum(R.drawable.s_lut, { c("LUT") }, 176) { listOf("lut") },
        )
        private val KOPYA_KAPALI = listOf("Kırpma ve döndürme", "Maskeler", "Leke düzeltmeleri")
        private val ORANLAR = listOf("1:1" to 1.0, "4:5" to 0.8, "5:4" to 1.25, "3:4" to 0.75, "4:3" to 4 / 3.0, "2:3" to 2 / 3.0, "3:2" to 1.5, "9:16" to 9 / 16.0, "16:9" to 16 / 9.0)
    }
}
