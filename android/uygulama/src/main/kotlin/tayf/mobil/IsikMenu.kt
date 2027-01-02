// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.BlurMaskFilter
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer

/** Ana menüdeki modül. tik yoksa telefonda daha yok: soluk durur, basılmaz. */
class Modul(val ad: String, val is_: String, val simge: Int, val tik: (() -> Unit)? = null)

/** Işığın ölçüleri (dp). Dar ekranda bir kolda iki modül alt alta, geniş ekranda yan yana durur. */
private class Olcu(val en: Float) {
    val genis = en >= 600
    private val alan = minOf(en, 960f)
    private val s = alan / 411
    private val sol = (en - alan) / 2
    val kol = 90 * s
    private val cikis = if (genis) 34f else 22f  // kolun çubuktaki eni
    val cubuk = if (genis) 220f else 150f
    val bukum = if (genis) 88f else 142f  // kolun düzleştiği yer
    val hucre = if (genis) 118f else 136f
    val modulEn = if (genis) kol / 2 else kol
    val son = if (genis) bukum + hucre + 24 else bukum + 2 * hucre + 66
    fun orta(i: Int) = sol + (54 + 101 * i) * s
    fun cikisi(i: Int) = en / 2 + (i - 1.5f) * cikis

    /** Logodaki gibi açılan kol; ust, çubuğun altı. */
    fun yol(i: Int, ust: Float, d: Float) = Path().apply {
        val l = (cikisi(i) - cikis / 2) * d
        val r = (cikisi(i) + cikis / 2) * d
        val a = (orta(i) - kol / 2) * d
        val b = (orta(i) + kol / 2) * d
        val y0 = ust + bukum * 0.48f * d
        val y1 = ust + bukum * d
        moveTo(l, ust)
        lineTo(r, ust)
        cubicTo(r, y0, b, y0, b, y1)
        lineTo(b, ust + son * d)
        lineTo(a, ust + son * d)
        lineTo(a, y1)
        cubicTo(a, y0, l, y0, l, ust)
        close()
    }
}

/** Logonun kendisi: çubuktan inen dört kolun üstünde modüller. Kolları Isik çizer, burada basılan yerler var. */
class IsikMenu(context: Context, private val kollar: List<List<Modul>>) : ViewGroup(context) {
    private val koyu = if (T.koyu) T.TUVAL else T.YAZI

    init {
        for ((i, kol) in kollar.withIndex()) for (m in kol) addView(modul(m, renkler()[i]))
    }

    private fun modul(m: Modul, renk: Int) = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(dp(2), dp(8), dp(2), 0)
        addView(ImageView(context).apply {
            background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(koyu)
            }
            setPadding(dp(16), dp(16), dp(16), dp(16))
            setImageResource(m.simge)
            imageTintList = ColorStateList.valueOf(karis(renk, Color.WHITE, 0.25f))
        }, yer(dp(60), dp(60)))
        addView(satir(m.ad, 15.5f), yer(DOLU, dp(22)).bosluk(ust = dp(4)))
        addView(satir(if (m.tik == null) c("Yakında") else m.is_, 12f), yer(DOLU, dp(17)))
        contentDescription = if (m.tik == null) "${m.ad}, ${m.is_}, ${c("Yakında")}" else "${m.ad}, ${m.is_}"
        if (m.tik == null) {
            for (n in 0 until childCount) getChildAt(n).alpha = if (n == 0) 0.5f else 0.68f
            isFocusable = true  // ekran okuyucu bunu da okusun
        } else {
            background = context.dalga(null, 14f)
            dugmeOl(m.tik)
        }
    }

    /** Dar kola ya da büyük yazıya sığmazsa küçülür. */
    private fun satir(s: String, boy: Float): TextView = context.yazi(s, boy, koyu, true).apply {
        maxLines = 1  // tek satır kipi yazıyı küçültmez, keser
        gravity = Gravity.CENTER
        includeFontPadding = false
        setAutoSizeTextTypeUniformWithConfiguration(8, maxOf(9, Math.round(boy * resources.configuration.fontScale)), 1, TypedValue.COMPLEX_UNIT_DIP)
    }

    private fun olcu(en: Int) = Olcu(en / resources.displayMetrics.density)

    override fun onMeasure(w: Int, h: Int) {
        val en = MeasureSpec.getSize(w)
        val o = olcu(en)
        for (n in 0 until childCount) getChildAt(n).measure(MeasureSpec.makeMeasureSpec(dp(o.modulEn).toInt(), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(dp(o.hucre).toInt(), MeasureSpec.EXACTLY))
        setMeasuredDimension(en, dp(UST + o.son).toInt())
    }

    override fun onLayout(d: Boolean, sol: Int, ust: Int, sag: Int, alt: Int) {
        val o = olcu(sag - sol)
        var n = 0
        for ((i, kol) in kollar.withIndex()) for (j in kol.indices) getChildAt(n++).let {
            val x = dp(o.orta(i) - o.kol / 2 + if (o.genis) j * o.modulEn else 0f).toInt()
            val y = dp(UST + o.bukum + if (o.genis) 0f else j * o.hucre).toInt()
            it.layout(x, y, x + it.measuredWidth, y + it.measuredHeight)
        }
    }

    companion object {
        const val UST = 12f  // menünün tepesinden çubuğun altına
        fun renkler() = listOf(T.DAL, T.DAL2, T.DAL3, T.DAL4)
    }
}

internal fun karis(a: Int, b: Int, k: Float): Int = Color.rgb(
    (Color.red(a) + (Color.red(b) - Color.red(a)) * k).toInt(), (Color.green(a) + (Color.green(b) - Color.green(a)) * k).toInt(),
    (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * k).toInt(),
)

/** Ana menünün zemini: çubuk, ışığın dört kolu ve arkalarındaki yumuşak ışık. menu: kolların üstünde durduğu görünüm. */
class Isik(private val menu: View) : Drawable() {
    private val d = menu.resources.displayMetrics.density
    private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)
    private val resimKalemi = Paint(Paint.FILTER_BITMAP_FLAG or Paint.DITHER_FLAG)
    private var hale: Bitmap? = null
    private var haleYeri = ""

    override fun draw(k: Canvas) {
        val en = bounds.width()
        if (en == 0 || menu.width == 0) return
        val o = Olcu(en / d)
        val ust = menu.top + IsikMenu.UST * d
        val boy = ust + (o.son + 220) * d
        val anahtar = "$en $ust"
        if (hale == null || haleYeri != anahtar) {
            hale = haleCiz(o, ust / d, boy / d)
            haleYeri = anahtar
        }
        k.drawBitmap(hale!!, null, RectF(0f, 0f, en.toFloat(), boy), resimKalemi)
        for ((i, renk) in IsikMenu.renkler().withIndex()) {
            kalem.shader = LinearGradient(0f, ust, 0f, ust + o.son * d, intArrayOf(renk, karis(renk, T.TUVAL, 0.1f), renk and 0xFFFFFF), floatArrayOf(0f, 0.78f, 1f), Shader.TileMode.CLAMP)
            k.drawPath(o.yol(i, ust - 2 * d, d), kalem)
        }
        kalem.shader = null
        kalem.color = T.YAZI
        k.drawRoundRect((o.en - o.cubuk) / 2 * d, ust - 6 * d, (o.en + o.cubuk) / 2 * d, ust + 2 * d, 4 * d, 4 * d, kalem)
    }

    /** Bulanık ışık bir kez, küçük bir resme çizilir; büyütülünce de yumuşak kalır. */
    private fun haleCiz(o: Olcu, ust: Float, boy: Float): Bitmap {
        val b = Bitmap.createBitmap(maxOf(1, (o.en * KUCUK).toInt()), maxOf(1, (boy * KUCUK).toInt()), Bitmap.Config.ARGB_8888)
        val k = Canvas(b)
        val p = Paint(Paint.ANTI_ALIAS_FLAG)
        fun ciz(bulanik: Float, guc: Int, yol: (Int) -> Path) {
            p.maskFilter = BlurMaskFilter(bulanik * KUCUK, BlurMaskFilter.Blur.NORMAL)
            for ((i, renk) in IsikMenu.renkler().withIndex()) {
                p.color = renk
                p.alpha = guc
                k.drawPath(yol(i), p)
            }
        }
        ciz(60f, if (T.koyu) 50 else 60) { i ->
            Path().apply { addRect((o.orta(i) - o.kol / 2) * KUCUK, (ust + 20) * KUCUK, (o.orta(i) + o.kol / 2) * KUCUK, (ust + o.son + 90) * KUCUK, Path.Direction.CW) }
        }
        ciz(18f, if (T.koyu) 90 else 60) { i -> o.yol(i, ust * KUCUK, KUCUK) }
        p.maskFilter = BlurMaskFilter(13 * KUCUK, BlurMaskFilter.Blur.NORMAL)
        p.color = T.YAZI
        p.alpha = if (T.koyu) 80 else 30
        k.drawRoundRect(((o.en - o.cubuk) / 2 - 8) * KUCUK, (ust - 14) * KUCUK, ((o.en + o.cubuk) / 2 + 8) * KUCUK, (ust + 10) * KUCUK, 12 * KUCUK, 12 * KUCUK, p)
        return b
    }

    override fun setAlpha(a: Int) = Unit
    override fun setColorFilter(f: ColorFilter?) = Unit
    @Deprecated("Deprecated in Java")
    override fun getOpacity() = PixelFormat.TRANSLUCENT

    private companion object {
        const val KUCUK = 0.25f  // küçük resimde bir dp
    }
}
