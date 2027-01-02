// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.Window
import android.view.WindowManager
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

const val DOLU = ViewGroup.LayoutParams.MATCH_PARENT
const val SARMA = ViewGroup.LayoutParams.WRAP_CONTENT

fun Context.dp(v: Float) = v * resources.displayMetrics.density
fun Context.dp(v: Int) = Math.round(v * resources.displayMetrics.density)
fun View.dp(v: Float) = context.dp(v)
fun View.dp(v: Int) = context.dp(v)

fun yer(en: Int, boy: Int, agirlik: Float = 0f) = LinearLayout.LayoutParams(en, boy, agirlik)
fun LinearLayout.LayoutParams.bosluk(sol: Int = 0, ust: Int = 0, sag: Int = 0, alt: Int = 0) = apply { setMargins(sol, ust, sag, alt) }

fun Context.dizi(dikey: Boolean, kur: LinearLayout.() -> Unit = {}) = LinearLayout(this).apply {
    orientation = if (dikey) LinearLayout.VERTICAL else LinearLayout.HORIZONTAL
    kur()
}

fun Context.yazi(s: String, boy: Float = 14f, renk: Int = T.YAZI, kalin: Boolean = false) = TextView(this).apply {
    text = s
    textSize = boy
    setTextColor(renk)
    if (kalin) typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
}

fun Context.yuvarlak(renk: Int, yaricap: Float, kenar: Int? = null) = GradientDrawable().apply {
    setColor(renk)
    cornerRadius = dp(yaricap)
    if (kenar != null) setStroke(dp(1), kenar)
}

internal fun Context.dalga(ic: Drawable?, yaricap: Float): Drawable =
    RippleDrawable(ColorStateList.valueOf(T.YAZI and 0xFFFFFF or 0x30000000), ic, yuvarlak(Color.WHITE, yaricap))

/** Yazılı düğme; vurgulu olan ekranın asıl işi. Biçimi masaüstündeki düğmeler gibi. */
fun Context.dugme(s: String, vurgulu: Boolean = false, simge: Int = 0, tik: () -> Unit) =
    yazi(s, 14f, if (vurgulu) T.VURGU_YAZI else T.YAZI, vurgulu).apply {
        gravity = Gravity.CENTER
        setPadding(dp(if (simge == 0) 16 else 11), 0, dp(16), 0)
        minHeight = dp(40)
        background = dalga(yuvarlak(if (vurgulu) T.VURGU else T.DUGME, 8f, if (vurgulu) null else T.CIZGI), 8f)
        if (simge != 0) {
            setCompoundDrawablesRelative(context.getDrawable(simge)!!.mutate().apply {
                setTint(currentTextColor)
                setBounds(0, 0, dp(18), dp(18))
            }, null, null, null)
            compoundDrawablePadding = dp(6)
        }
        dugmeOl(tik)
    }

internal fun View.dugmeOl(tik: () -> Unit) {
    isClickable = true
    isFocusable = true
    accessibilityDelegate = object : View.AccessibilityDelegate() {
        override fun onInitializeAccessibilityNodeInfo(v: View, i: android.view.accessibility.AccessibilityNodeInfo) {
            super.onInitializeAccessibilityNodeInfo(v, i)
            i.className = "android.widget.Button"
        }
    }
    setOnClickListener { tik() }
}

fun Context.simgeDugme(simge: Int, aciklama: String, tik: () -> Unit) = ImageView(this).apply {
    setImageResource(simge)
    imageTintList = ColorStateList(arrayOf(intArrayOf(-android.R.attr.state_enabled), intArrayOf()), intArrayOf(T.KAPALI and 0xFFFFFF or 0x80000000.toInt(), T.YAZI))
    scaleType = ImageView.ScaleType.CENTER
    contentDescription = aciklama
    tooltipText = aciklama
    background = dalga(null, 22f)
    dugmeOl(tik)
    layoutParams = yer(dp(44), dp(44))
}

/** Yan yana, biri seçili duran küçük seçenekler. */
class Secmeli(c: Context, private val adlar: List<String>, private var secili: Int, private val secildi: (Int) -> Unit) : android.widget.HorizontalScrollView(c) {
    private val sira = c.dizi(false)

    init {
        isHorizontalScrollBarEnabled = false
        clipToPadding = false
        setPadding(dp(12), dp(6), dp(12), dp(6))
        addView(sira)
        adlar.forEachIndexed { i, s ->
            sira.addView(c.yazi(s, 13f, kalin = true).apply {
                gravity = Gravity.CENTER
                setPadding(dp(14), 0, dp(14), 0)
                dugmeOl {
                    sec(i)
                    secildi(i)
                }
            }, yer(SARMA, dp(34)).bosluk(sag = dp(6)))
        }
        sec(secili)
    }

    override fun onLayout(d: Boolean, sol: Int, ust: Int, sag: Int, alt: Int) {
        super.onLayout(d, sol, ust, sag, alt)
        if (d) sira.getChildAt(secili)?.let { if (it.right > width) scrollTo(it.right - width + dp(40), 0) }  // seçili olan görünür kalsın
    }

    fun sec(n: Int) {
        secili = n
        for (i in adlar.indices) (sira.getChildAt(i) as TextView).run {
            isSelected = i == n
            setTextColor(if (i == n) T.VURGU else T.YAZI2)
            background = context.dalga(context.yuvarlak(if (i == n) T.SECILI else T.DUGME, 8f, if (i == n) T.VURGU else T.CIZGI), 8f)
        }
    }
}

/** Ekranın altından açılan pencere. */
class AltPencere(private val a: Activity, baslik: String, kur: LinearLayout.(AltPencere) -> Unit) {
    private val d = Dialog(a, android.R.style.Theme_Material_Dialog_NoActionBar)

    init {
        d.requestWindowFeature(Window.FEATURE_NO_TITLE)
        val ic = a.dizi(true) {
            background = GradientDrawable().apply {
                setColor(T.PANEL)
                cornerRadii = dp(18f).let { floatArrayOf(it, it, it, it, 0f, 0f, 0f, 0f) }
            }
            setPadding(dp(20), dp(18), dp(20), dp(20))
            if (baslik.isNotEmpty()) addView(a.yazi(baslik, 17f, kalin = true), yer(DOLU, SARMA).bosluk(alt = dp(10)))
            kur(this@AltPencere)
        }
        d.setContentView(ScrollView(a).apply {
            isFillViewport = true
            addView(ic)
            setOnApplyWindowInsetsListener { _, i ->
                @Suppress("DEPRECATION")
                ic.setPadding(dp(20), dp(18), dp(20), dp(20) + i.systemWindowInsetBottom)
                i
            }
        })
        d.window!!.run {
            setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            setGravity(Gravity.BOTTOM)
            setLayout(minOf(a.resources.displayMetrics.widthPixels, a.dp(560)), SARMA)
            setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
            setWindowAnimations(android.R.style.Animation_InputMethod)
        }
    }

    fun ac() = apply { if (!a.isFinishing) d.show() }
    fun kapat() {
        if (d.isShowing && !a.isDestroyed) d.dismiss()
    }

    fun kapatilamaz() = apply { d.setCancelable(false) }
}

/** Alt pencerede satır satır komutlar. secili verilirse o satır vurgulu durur. */
fun Activity.komutlar(baslik: String, satirlar: List<Pair<String, () -> Unit>>, secili: Int = -1) {
    AltPencere(this, baslik) { p ->
        satirlar.forEachIndexed { i, (ad, is_) ->
            addView(yazi(ad, 15f, if (i == secili) T.VURGU else T.YAZI, i == secili).apply {
                gravity = Gravity.CENTER_VERTICAL
                minHeight = dp(48)
                background = dalga(null, 8f)
                isSelected = i == secili
                dugmeOl {
                    p.kapat()
                    is_()
                }
            }, yer(DOLU, SARMA))
        }
    }.ac()
}

fun Activity.adSor(baslik: String, ilk: String, tamam: (String) -> Unit) {
    val kutu = EditText(this).apply {
        setText(ilk)
        setTextColor(T.YAZI)
        textSize = 16f
        isSingleLine = true
        filters = arrayOf(android.text.InputFilter.LengthFilter(40))
        background = yuvarlak(T.GIRDI, 10f, T.CIZGI)
        setPadding(dp(14), dp(12), dp(14), dp(12))
        selectAll()
    }
    AltPencere(this, baslik) { p ->
        addView(kutu, yer(DOLU, SARMA))
        addView(dizi(false) {
            gravity = Gravity.END
            addView(dugme(c("Vazgeç")) { p.kapat() })
            addView(dugme(c("Kaydet"), true) {
                val s = kutu.text.toString().trim()
                if (s.isNotEmpty()) {
                    p.kapat()
                    tamam(s)
                }
            }, yer(SARMA, SARMA).bosluk(sol = dp(10)))
        }, yer(DOLU, SARMA).bosluk(ust = dp(16)))
    }.ac()
}

fun Context.bildir(s: String) = Toast.makeText(this, s, Toast.LENGTH_LONG).show()

/** Durum ve gezinme çubuklarının altına girmeyen kök. */
fun Activity.kokKur(v: View, zemin: Int = T.PANEL) {
    val kok = FrameLayout(this).apply {
        setBackgroundColor(zemin)
        addView(v, FrameLayout.LayoutParams(DOLU, DOLU))
        setOnApplyWindowInsetsListener { k, i ->
            @Suppress("DEPRECATION")
            k.setPadding(i.systemWindowInsetLeft, i.systemWindowInsetTop, i.systemWindowInsetRight, i.systemWindowInsetBottom)
            i
        }
        @Suppress("DEPRECATION")
        systemUiVisibility = View.SYSTEM_UI_FLAG_LAYOUT_STABLE or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION or
            if (T.koyu) 0 else View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
    }
    setContentView(kok)
}

fun TextView.tekSatir() = apply {
    isSingleLine = true
    ellipsize = TextUtils.TruncateAt.END
}
