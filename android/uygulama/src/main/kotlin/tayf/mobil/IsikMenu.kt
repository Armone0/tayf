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
import android.text.TextUtils
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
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
import tayf.mobil.ortak.yuvarlak

/** Ana menüdeki modül. tik yoksa telefonda daha yok: soluk durur, basılmaz. */
class Modul(val ad: String, val is_: String, val simge: Int, val tik: (() -> Unit)? = null)

/** Bir kolun ucunda duran son iş. sayi: o koldaki bütün işler; resim yoksa simge görünür. */
class Uc(val ad: String, val sayi: Int, val resim: Bitmap?, val simge: Int, val aciklama: String, val tik: () -> Unit)

/**
 * Işığın ölçüleri (dp). Dar ekranda bir kolda iki modül alt alta, geniş ekranda yan yana durur.
 * gorunen: çubuğun altında kaydırmadan görünen boy; kolun ucundaki resim ona sığacak kadar küçülür.
 */
private class Olcu(val en: Float, gorunen: Float) {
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
    private val modulSon = bukum + if (genis) hucre else 2 * hucre
    val ucUst = modulSon + if (genis) 12 else 24
    val ucResim = (gorunen - ucUst - UC_EK).coerceIn(84f, if (genis) 190f else 138f)
    val ucBoy = ucResim + UC_EK
    val dolu = ucUst + ucBoy  // ucunda iş olan kolun bittiği yer
    val bos = ucUst + 116  // yanında dolu kol varken boş kolun söndüğü yer

    /** Boş kol modüllerin arkasında sönmeye başlamaz. */
    fun sonme(boy: Float) = maxOf(0.6f, (modulSon - 30) / boy).coerceAtMost(0.95f)
    fun orta(i: Int) = sol + (54 + 101 * i) * s
    fun cikisi(i: Int) = en / 2 + (i - 1.5f) * cikis

    /** Logodaki gibi açılan kol; ust, çubuğun altı, son bittiği yer. yuvarlak: ucu köşeli kalmaz. */
    fun yol(i: Int, ust: Float, d: Float, son: Float, yuvarlak: Boolean) = Path().apply {
        val k = if (yuvarlak) 16 * d else 0f
        val l = (cikisi(i) - cikis / 2) * d
        val r = (cikisi(i) + cikis / 2) * d
        val a = (orta(i) - kol / 2) * d
        val b = (orta(i) + kol / 2) * d
        val y0 = ust + bukum * 0.48f * d
        val y1 = ust + bukum * d
        moveTo(l, ust)
        lineTo(r, ust)
        cubicTo(r, y0, b, y0, b, y1)
        lineTo(b, ust + son * d - k)
        quadTo(b, ust + son * d, b - k, ust + son * d)
        lineTo(a + k, ust + son * d)
        quadTo(a, ust + son * d, a, ust + son * d - k)
        lineTo(a, y1)
        cubicTo(a, y0, l, y0, l, ust)
        close()
    }

    companion object {
        const val YIGIN = 10f  // resmin arkasından görünen öbür işler
        const val UC_EK = YIGIN + 50  // resmin altında adı ve sayısı
    }
}

/** Logonun kendisi: çubuktan inen dört kolun üstünde modüller. Kolları Isik çizer, burada basılan yerler var. */
class IsikMenu(context: Context, private val kollar: List<List<Modul>>) : ViewGroup(context) {
    private val koyu = if (T.koyu) T.TUVAL else T.YAZI
    private val moduller = kollar.flatMapIndexed { i, kol -> kol.map { modul(it, renkler()[i]) } }
    private var ucGorunum = listOf<View?>()

    /** Kolların ucundaki işler; işi olmayan kol null. */
    var uclar = listOf<Uc?>()
        set(l) {
            field = l
            ucGorunum.forEach { if (it != null) removeView(it) }
            ucGorunum = l.map { u -> u?.let(::uc)?.also(::addView) }
            (parent as? View)?.invalidate()  // ışığı arkadaki zemin çizer
        }

    /** Ekranda menüye kalan boy (piksel). Menü en az bu kadar olur, ışık ekranın altında kesilmez. */
    var kalan = 0
        set(v) {
            if (field != v) requestLayout()
            field = v
        }

    init {
        moduller.forEach(::addView)
    }

    private fun uc(u: Uc) = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(dp(6), 0, dp(6), 0)
        background = context.dalga(null, 16f)
        addView(FrameLayout(context).apply {
            fun kat(n: Int, sayi: Int, koyuluk: Int) {
                if (u.sayi >= sayi) addView(View(context).apply { background = context.yuvarlak(koyu and 0xFFFFFF or (koyuluk shl 24), 11f) },
                    FrameLayout.LayoutParams(DOLU, DOLU).apply { setMargins(dp(5 * n), dp(Olcu.YIGIN - 5 * n).toInt(), dp(5 * n), 0) })
            }
            kat(2, 3, 0x59)
            kat(1, 2, 0x99)
            addView(ImageView(context).apply {
                background = context.yuvarlak(T.KART, 11f)
                clipToOutline = true
                if (u.resim != null) {
                    scaleType = ImageView.ScaleType.CENTER_CROP
                    setImageBitmap(u.resim)
                } else {
                    scaleType = ImageView.ScaleType.CENTER
                    setImageResource(u.simge)
                    imageTintList = ColorStateList.valueOf(T.YAZI3)
                }
            }, FrameLayout.LayoutParams(DOLU, DOLU).apply { topMargin = dp(Olcu.YIGIN).toInt() })
        }, yer(DOLU, 0, 1f))
        addView(satir(u.ad, 12.5f).apply {
            setAutoSizeTextTypeWithDefaults(TextView.AUTO_SIZE_TEXT_TYPE_NONE)  // uzun ad küçülmez, sonu kısalır
            setTextSize(TypedValue.COMPLEX_UNIT_DIP, 12.5f)
            ellipsize = TextUtils.TruncateAt.END
        }, yer(DOLU, dp(18)).bosluk(ust = dp(6)))
        addView(satir(isSayisi(u.sayi), 11.5f), yer(DOLU, dp(16)).bosluk(alt = dp(10)))
        contentDescription = "${u.aciklama}: ${u.ad}, ${isSayisi(u.sayi)}"
        dugmeOl(u.tik)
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

    private fun olcu(en: Int) = Olcu(en / resources.displayMetrics.density, kalan / resources.displayMetrics.density - UST)

    override fun onMeasure(w: Int, h: Int) {
        val en = MeasureSpec.getSize(w)
        val o = olcu(en)
        fun olc(v: View, e: Float, b: Float) = v.measure(MeasureSpec.makeMeasureSpec(dp(e).toInt(), MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(dp(b).toInt(), MeasureSpec.EXACTLY))
        for (v in moduller) olc(v, o.modulEn, o.hucre)
        for (v in ucGorunum) if (v != null) olc(v, o.kol, o.ucBoy)
        setMeasuredDimension(en, maxOf(kalan, dp(UST + if (ucGorunum.any { it != null }) o.dolu else o.bos).toInt()))
    }

    override fun onLayout(d: Boolean, sol: Int, ust: Int, sag: Int, alt: Int) {
        val o = olcu(sag - sol)
        var n = 0
        for ((i, kol) in kollar.withIndex()) for (j in kol.indices) moduller[n++].let {
            val x = dp(o.orta(i) - o.kol / 2 + if (o.genis) j * o.modulEn else 0f).toInt()
            val y = dp(UST + o.bukum + if (o.genis) 0f else j * o.hucre).toInt()
            it.layout(x, y, x + it.measuredWidth, y + it.measuredHeight)
        }
        for ((i, v) in ucGorunum.withIndex()) if (v != null) {
            val x = dp(o.orta(i) - o.kol / 2).toInt()
            val y = dp(UST + o.ucUst).toInt()
            v.layout(x, y, x + v.measuredWidth, y + v.measuredHeight)
        }
    }

    companion object {
        const val UST = 12f  // menünün tepesinden çubuğun altına
        fun renkler() = listOf(T.DAL, T.DAL2, T.DAL3, T.DAL4)
    }
}

internal fun isSayisi(n: Int) = if (n == 1) c("1 iş") else c("%d iş").format(n)

internal fun karis(a: Int, b: Int, k: Float): Int = Color.rgb(
    (Color.red(a) + (Color.red(b) - Color.red(a)) * k).toInt(), (Color.green(a) + (Color.green(b) - Color.green(a)) * k).toInt(),
    (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * k).toInt(),
)

/** Ana menünün zemini: çubuk, ışığın dört kolu ve arkalarındaki yumuşak ışık. menu: kolların üstünde durduğu görünüm. */
class Isik(private val menu: IsikMenu) : Drawable() {
    private val d = menu.resources.displayMetrics.density
    private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)
    private val resimKalemi = Paint(Paint.FILTER_BITMAP_FLAG or Paint.DITHER_FLAG)
    private var hale: Bitmap? = null
    private var haleYeri = ""

    override fun draw(k: Canvas) {
        val en = bounds.width()
        if (en == 0 || menu.width == 0) return
        val ust = menu.top + IsikMenu.UST * d
        val o = Olcu(en / d, (menu.kalan / d) - IsikMenu.UST)
        val dolu = List(4) { menu.uclar.getOrNull(it) != null }
        val alt = (bounds.height() - ust) / d  // ekranın altına kadar
        val sonlar = dolu.map { if (it) o.dolu else if (dolu.any { d -> d }) o.bos else alt }
        val anahtar = "$en $ust $alt $sonlar"
        if (hale == null || haleYeri != anahtar) {
            hale = haleCiz(o, ust / d, bounds.height() / d, sonlar, dolu)
            haleYeri = anahtar
        }
        k.drawBitmap(hale!!, null, RectF(0f, 0f, en.toFloat(), bounds.height().toFloat()), resimKalemi)
        for ((i, renk) in IsikMenu.renkler().withIndex()) {
            val koyuca = karis(renk, T.TUVAL, 0.1f)
            val y = ust + sonlar[i] * d
            kalem.shader = if (dolu[i]) LinearGradient(0f, ust, 0f, y, renk, koyuca, Shader.TileMode.CLAMP)
            else LinearGradient(0f, ust, 0f, y, intArrayOf(renk, koyuca, renk and 0xFFFFFF), floatArrayOf(0f, o.sonme(sonlar[i]), 1f), Shader.TileMode.CLAMP)
            k.drawPath(o.yol(i, ust - 2 * d, d, sonlar[i] + 2, dolu[i]), kalem)
        }
        kalem.shader = null
        kalem.color = T.YAZI
        k.drawRoundRect((o.en - o.cubuk) / 2 * d, ust - 6 * d, (o.en + o.cubuk) / 2 * d, ust + 2 * d, 4 * d, 4 * d, kalem)
    }

    /** Bulanık ışık bir kez, küçük bir resme çizilir; büyütülünce de yumuşak kalır. */
    private fun haleCiz(o: Olcu, ust: Float, boy: Float, sonlar: List<Float>, dolu: List<Boolean>): Bitmap {
        val b = Bitmap.createBitmap(maxOf(1, (o.en * KUCUK).toInt()), maxOf(1, (boy * KUCUK).toInt()), Bitmap.Config.ARGB_8888)
        val k = Canvas(b)
        val p = Paint(Paint.ANTI_ALIAS_FLAG)
        fun ciz(bulanik: Float, guc: Int, yol: (Int) -> Path) {
            p.maskFilter = BlurMaskFilter(bulanik * KUCUK, BlurMaskFilter.Blur.NORMAL)
            for ((i, renk) in IsikMenu.renkler().withIndex()) {
                p.color = renk
                p.alpha = guc
                p.shader = if (dolu[i]) null else LinearGradient(0f, ust * KUCUK, 0f, (ust + sonlar[i]) * KUCUK, intArrayOf(renk, renk, renk and 0xFFFFFF), floatArrayOf(0f, o.sonme(sonlar[i]), 1f), Shader.TileMode.CLAMP)  // kolla birlikte söner
                k.drawPath(yol(i), p)
            }
        }
        ciz(60f, if (T.koyu) 50 else 60) { i ->
            Path().apply { addRect((o.orta(i) - o.kol / 2) * KUCUK, (ust + 20) * KUCUK, (o.orta(i) + o.kol / 2) * KUCUK, (ust + sonlar[i]) * KUCUK, Path.Direction.CW) }
        }
        ciz(18f, if (T.koyu) 90 else 60) { i -> o.yol(i, ust * KUCUK, KUCUK, sonlar[i], dolu[i]) }
        p.shader = null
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
