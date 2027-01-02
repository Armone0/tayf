// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.view.Gravity
import android.view.MotionEvent
import android.view.VelocityTracker
import android.view.View
import android.view.ViewConfiguration
import android.view.Window
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import tayf.mobil.R
import kotlin.math.abs

// Ekranın altından açılan pencereler: menüler, seçenekler, sorular. Bütün modüller bunları kullanır.

/** Menüde bir satır ya da üstteki hızlı düğmelerden biri. */
class Satir(
    val ad: String,
    val simge: Int = 0,
    /** Satırın sağında duran şimdiki değer. */
    val deger: String = "",
    /** Adın altındaki küçük açıklama. */
    val aciklama: String = "",
    /** Silen, geri alınması zor işler kırmızı durur. */
    val tehlike: Boolean = false,
    /** null değilse satırın sağında anahtar durur ve menü kapanmaz. */
    val anahtar: Boolean? = null,
    val secili: Boolean = false,
    val tik: () -> Unit,
)

/**
 * Alttan açılan, kenarları yuvarlak pencere. Aşağı çekince, dışına dokununca ya da geri tuşuyla kapanır.
 * resim: başlığın solunda duran küçük resim, altBaslik: başlığın altındaki küçük yazı.
 */
class AltPencere(private val a: Activity, baslik: String, altBaslik: String = "", resim: View? = null, kur: LinearLayout.(AltPencere) -> Unit) {
    private val d = Dialog(a, android.R.style.Theme_Material_Dialog_NoActionBar)
    private val cekmece = Cekmece(a) { if (kapanir) d.cancel() }
    private var kapanir = true

    init {
        d.requestWindowFeature(Window.FEATURE_NO_TITLE)
        val ic = a.dizi(true) {
            setPadding(dp(16), dp(4), dp(16), dp(16))
            if (baslik.isNotEmpty()) addView(a.dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(4), 0, dp(4), 0)
                if (resim != null) addView(resim, yer(dp(44), dp(44)).bosluk(sag = dp(12)))
                addView(a.dizi(true) {
                    addView(a.yazi(baslik, 18f, kalin = true).apply {
                        maxLines = 3
                        ellipsize = android.text.TextUtils.TruncateAt.END
                        if (android.os.Build.VERSION.SDK_INT >= 28) isAccessibilityHeading = true
                    })
                    if (altBaslik.isNotEmpty()) addView(a.yazi(altBaslik, 13f, T.YAZI3), yer(DOLU, SARMA).bosluk(ust = dp(2)))
                }, yer(0, SARMA, 1f))
            }, yer(DOLU, SARMA).bosluk(alt = dp(14)))
            kur(this@AltPencere)
        }
        cekmece.run {
            kutu.addView(View(a).apply { background = a.yuvarlak(T.YAZI3 and 0xFFFFFF or 0x80000000.toInt(), 2f) }, yer(dp(36), dp(4)).bosluk(ust = dp(10), alt = dp(12)).apply { gravity = Gravity.CENTER_HORIZONTAL })
            kaydir.addView(ic)
            kutu.addView(kaydir, yer(DOLU, SARMA))
            setOnApplyWindowInsetsListener { _, i ->
                @Suppress("DEPRECATION")
                setPadding(dp(8), i.systemWindowInsetTop + dp(24), dp(8), dp(8) + i.systemWindowInsetBottom)
                i
            }
        }
        d.setContentView(cekmece)
        d.window!!.run {
            setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            setGravity(Gravity.BOTTOM)
            setLayout(minOf(a.resources.displayMetrics.widthPixels, a.dp(560)), SARMA)
            setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
            setDimAmount(0.5f)
            setWindowAnimations(R.style.Pencere)
        }
    }

    fun ac() = apply { if (!a.isFinishing) d.show() }
    fun kapat() {
        if (d.isShowing && !a.isDestroyed) d.dismiss()
    }

    /** Seçmeden kapatınca: aşağı çekince, dışına dokununca ya da geri tuşuyla. */
    fun vazgecince(f: () -> Unit) = apply { d.setOnCancelListener { f() } }

    fun kapatilamaz() = apply {
        kapanir = false
        d.setCancelable(false)
    }
}

/** Parmakla aşağı çekilebilen kutu. İçindeki liste en üstteyken çekmeye başlar. */
private class Cekmece(c: Context, private val kapat: () -> Unit) : FrameLayout(c) {
    val kaydir = ScrollView(c).apply {
        isVerticalScrollBarEnabled = false
        overScrollMode = OVER_SCROLL_NEVER
    }
    val kutu = c.dizi(true) {
        background = context.yuvarlak(T.PANEL, 28f, T.KART_KENAR)
        clipToOutline = true
        isClickable = true
    }
    private val esik = ViewConfiguration.get(c).scaledTouchSlop
    private var x0 = 0f
    private var y0 = 0f
    private var hiz: VelocityTracker? = null

    init {
        addView(kutu, LayoutParams(DOLU, SARMA))
    }

    override fun onInterceptTouchEvent(e: MotionEvent): Boolean {
        if (e.actionMasked == MotionEvent.ACTION_DOWN) {
            x0 = e.rawX
            y0 = e.rawY
            hiz?.recycle()
            hiz = VelocityTracker.obtain()
        }
        izle(e)
        val dy = e.rawY - y0
        return e.actionMasked == MotionEvent.ACTION_MOVE && dy > esik && dy > abs(e.rawX - x0) * 1.5f && kaydir.scrollY == 0
    }

    @android.annotation.SuppressLint("ClickableViewAccessibility")  // dokunma yalnız kapatır; geri tuşu da aynısını yapar
    override fun onTouchEvent(e: MotionEvent): Boolean {
        izle(e)
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> if (e.y < kutu.top) kapat()
            MotionEvent.ACTION_MOVE -> kutu.translationY = maxOf(0f, e.rawY - y0)
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                hiz?.computeCurrentVelocity(1000)
                val v = hiz?.yVelocity ?: 0f
                hiz?.recycle()
                hiz = null
                if (e.actionMasked == MotionEvent.ACTION_UP && (kutu.translationY > kutu.height / 3f || v > dp(900f) && kutu.translationY > esik)) kapat()
                kutu.animate().translationY(0f).setDuration(160).start()
            }
        }
        return true
    }

    /** Kutu parmakla birlikte kaydığı için hız ekrana göre ölçülür. */
    private fun izle(e: MotionEvent) {
        val k = MotionEvent.obtain(e)
        k.offsetLocation(e.rawX - e.x, e.rawY - e.y)
        hiz?.addMovement(k)
        k.recycle()
    }
}

/** Birbirine ait satırlar tek kartta durur. */
fun Context.kart(satirlar: List<View>) = dizi(true) {
    background = yuvarlak(T.KART, 18f, T.KART_KENAR)
    clipToOutline = true
    satirlar.forEachIndexed { i, s ->
        if (i > 0) addView(View(context).apply { setBackgroundColor(T.KART_KENAR) }, yer(DOLU, maxOf(1, dp(0.5f).toInt())).bosluk(sol = dp(if (s.tag == SIMGELI) 62 else 16)))
        addView(s, yer(DOLU, SARMA))
    }
}

private const val SIMGELI = "simgeli"
private fun soluk(renk: Int) = renk and 0xFFFFFF or 0x26000000

fun Context.satir(s: Satir, kapat: () -> Unit) = dizi(false) {
    val renk = if (s.tehlike) T.HATA else if (s.secili) T.VURGU else T.YAZI
    gravity = Gravity.CENTER_VERTICAL
    minimumHeight = dp(56)
    setPadding(dp(if (s.simge == 0) 16 else 12), dp(8), dp(14), dp(8))
    background = dalga(null, 0f)
    isSelected = s.secili
    if (s.simge != 0) {
        tag = SIMGELI
        addView(ImageView(context).apply {
            setImageResource(s.simge)
            imageTintList = ColorStateList.valueOf(renk)
            scaleType = ImageView.ScaleType.CENTER_INSIDE
            setPadding(dp(8), dp(8), dp(8), dp(8))
            background = yuvarlak(if (s.tehlike || s.secili) soluk(renk) else T.DUGME, 11f)
        }, yer(dp(36), dp(36)).bosluk(sag = dp(14)))
    }
    addView(dizi(true) {
        addView(yazi(s.ad.removeSuffix("..."), 15.5f, renk, s.secili))
        if (s.aciklama.isNotEmpty()) addView(yazi(s.aciklama, 12.5f, T.YAZI3), yer(DOLU, SARMA).bosluk(ust = dp(1)))
    }, yer(0, SARMA, 1f))
    if (s.deger.isNotEmpty()) addView(yazi(s.deger, 14f, T.YAZI3), yer(SARMA, SARMA).bosluk(sol = dp(10)))
    when {
        s.anahtar != null -> addView(anahtar(s.anahtar).also { k ->
            contentDescription = s.ad
            dugmeOl {
                k.toggle()
                s.tik()
            }
        }, yer(SARMA, SARMA).bosluk(sol = dp(10)))
        else -> {
            if (s.secili) addView(simge(R.drawable.s_tik, T.VURGU), yer(dp(20), dp(20)).bosluk(sol = dp(10)))
            else if (s.ad.endsWith("...")) addView(simge(R.drawable.s_ok_sag, T.YAZI3), yer(dp(16), dp(16)).bosluk(sol = dp(8)))  // üç nokta yerine ok: ardından bir pencere daha açılır
            contentDescription = s.ad
            dugmeOl {
                kapat()
                s.tik()
            }
        }
    }
}

private fun Context.simge(id: Int, renk: Int) = ImageView(this).apply {
    setImageResource(id)
    imageTintList = ColorStateList.valueOf(renk)
}

/** Dokunmayı satır alır, anahtar yalnız gösterir. */
private fun Context.anahtar(acik: Boolean) = Switch(this).apply {
    val d = arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf())
    thumbTintList = ColorStateList(d, intArrayOf(T.VURGU, T.YAZI3))
    trackTintList = ColorStateList(d, intArrayOf(T.VURGU and 0xFFFFFF or 0x66000000, T.YAZI3 and 0xFFFFFF or 0x66000000))
    isChecked = acik
    isClickable = false
    isFocusable = false
}

/** Simgesi üstte, adı altta duran düğme. */
fun Context.karo(s: Satir, kapat: () -> Unit) = dizi(true) {
    val renk = if (s.tehlike) T.HATA else if (s.secili) T.VURGU else T.YAZI
    gravity = Gravity.CENTER
    setPadding(dp(4), dp(12), dp(4), dp(10))
    background = dalga(yuvarlak(if (s.secili) soluk(T.VURGU) else T.KART, 18f, if (s.secili) T.VURGU else T.KART_KENAR), 18f)
    isSelected = s.secili
    if (s.simge != 0) addView(simge(s.simge, renk), yer(dp(24), dp(24)).bosluk(alt = dp(7)))
    addView(yazi(s.ad.removeSuffix("..."), 12.5f, renk).apply {
        gravity = Gravity.CENTER
        maxLines = 2
        ellipsize = android.text.TextUtils.TruncateAt.END
    }, yer(DOLU, SARMA))
    contentDescription = s.ad
    dugmeOl {
        kapat()
        s.tik()
    }
}

/** Karolar eşit genişlikte yan yana dizilir, sığmayan alt sıraya geçer. */
fun Context.karolar(satirlar: List<Satir>, sutun: Int, kapat: () -> Unit) = dizi(true) {
    satirlar.chunked(sutun).forEachIndexed { n, sira ->
        addView(dizi(false) {
            for (i in 0 until sutun) addView(sira.getOrNull(i)?.let { karo(it, kapat) } ?: FrameLayout(context), yer(0, DOLU, 1f).bosluk(sol = if (i > 0) dp(8) else 0))
        }, yer(DOLU, SARMA).bosluk(ust = if (n > 0) dp(8) else 0))
    }
}

/** Menü: üstte sık kullanılan birkaç iş, altında kart kart satırlar. Boş gruplar atlanır. */
fun Activity.menu(baslik: String, vararg gruplar: List<Satir>, altBaslik: String = "", resim: View? = null, hizli: List<Satir> = emptyList()) {
    AltPencere(this, baslik, altBaslik, resim) { p ->
        if (hizli.isNotEmpty()) addView(karolar(hizli, hizli.size, p::kapat), yer(DOLU, SARMA).bosluk(alt = dp(10)))
        val dolu = gruplar.filter { it.isNotEmpty() }
        dolu.forEachIndexed { i, g -> addView(kart(g.map { satir(it, p::kapat) }), yer(DOLU, SARMA).bosluk(alt = if (i < dolu.size - 1) dp(10) else 0)) }
    }.ac()
}

/** Birkaç şeyden birini seçtirir, hepsi bir bakışta görünür. */
fun Activity.karoMenu(baslik: String, satirlar: List<Satir>, sutun: Int = 3) {
    AltPencere(this, baslik) { p -> addView(karolar(satirlar, sutun, p::kapat), yer(DOLU, SARMA)) }.ac()
}

/** Satır satır komutlar. secili verilirse o satır işaretli durur. */
fun Activity.komutlar(baslik: String, satirlar: List<Pair<String, () -> Unit>>, secili: Int = -1) =
    menu(baslik, satirlar.mapIndexed { i, (ad, is_) -> Satir(ad, secili = i == secili, tik = is_) })

/** Geri alınamayan işten önce sorar. */
fun Activity.onayla(soru: String, aciklama: String, ad: String, tamam: () -> Unit) {
    AltPencere(this, soru, aciklama) { p ->
        addView(pencereDugmeleri(dugme(c("Vazgeç")) { p.kapat() }, dugme(ad) {
            p.kapat()
            tamam()
        }.apply {
            setTextColor(Color.WHITE)
            background = dalga(yuvarlak(KIRMIZI, 14f), 14f)
        }), yer(DOLU, SARMA).bosluk(ust = dp(4)))
    }.ac()
}

private const val KIRMIZI = 0xFFC93C37.toInt()  // beyaz yazı her temada okunur

/** Pencerenin altındaki, parmağa göre büyük düğmeler; eşit genişlikte. */
fun Context.pencereDugmeleri(vararg d: TextView) = dizi(false) {
    d.forEachIndexed { i, v ->
        v.minHeight = dp(50)
        v.textSize = 15f
        (v.background as? android.graphics.drawable.RippleDrawable)?.let { r ->
            for (n in 0 until r.numberOfLayers) (r.getDrawable(n) as? android.graphics.drawable.GradientDrawable)?.cornerRadius = dp(14f)
        }
        addView(v, yer(0, SARMA, 1f).bosluk(sol = if (i > 0) dp(10) else 0))
    }
}

/** Yan yana bitişik seçenekler; biri hep seçili. renk: seçilinin zemini, verilmezse vurgu renginde yazı. */
class Bolmeli(c: Context, private val adlar: List<String>, secili: Int, private val renk: Int? = null, private val secildi: (Int) -> Unit) : LinearLayout(c) {
    init {
        background = c.yuvarlak(T.KART, 14f, T.KART_KENAR)
        setPadding(dp(4), dp(4), dp(4), dp(4))
        adlar.forEachIndexed { i, s ->
            addView(c.yazi(s, 13.5f, kalin = true).apply {
                gravity = Gravity.CENTER
                maxLines = 1
                ellipsize = android.text.TextUtils.TruncateAt.END
                dugmeOl {
                    sec(i)
                    secildi(i)
                }
            }, yer(0, dp(40), 1f))
        }
        sec(secili)
    }

    fun sec(n: Int) {
        for (i in adlar.indices) (getChildAt(i) as TextView).run {
            isSelected = i == n
            setTextColor(if (i != n) T.YAZI2 else if (renk == null) T.VURGU else if (T.koyu) T.TUVAL else T.YAZI)
            background = context.dalga(if (i == n) context.yuvarlak(renk ?: T.SECILI, 11f) else null, 11f)
        }
    }
}

/** Pencerede bir bölümün küçük başlığı. */
fun Context.etiket(s: String) = yazi(s, 13f, T.YAZI3, true).apply { setPadding(dp(4), 0, 0, dp(8)) }
