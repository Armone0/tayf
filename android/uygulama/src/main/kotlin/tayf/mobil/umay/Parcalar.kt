// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.app.Activity
import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Shader
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.Malzeme
import tayf.mobil.R
import tayf.mobil.akana.renkSor
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import kotlin.math.max
import kotlin.math.min

// Umay'ın iki ekranının ortak parçaları: renk noktaları, küçük resim şeritleri, hazır malzemenin resimleri.

/** Yana kayan satır. */
internal fun Context.serit(pay: Int = 12, kur: LinearLayout.() -> Unit) = HorizontalScrollView(this).apply {
    isHorizontalScrollBarEnabled = false
    clipToPadding = false
    setPadding(dp(pay), 0, dp(pay), 0)
    addView(dizi(false) {
        gravity = Gravity.CENTER_VERTICAL
        kur()
    })
}

/** Renk noktası. "" saydam; renk2 varsa geçiş. */
private class Nokta(c: Context, private val renk: String, private val renk2: String, private val secili: Boolean) : View(c) {
    private val p = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(k: Canvas) {
        val x = width / 2f
        val y = height / 2f
        val r = dp(if (secili) 12f else 15f)
        if (secili) {
            p.style = Paint.Style.STROKE
            p.strokeWidth = dp(2.5f)
            p.color = T.VURGU
            k.drawCircle(x, y, dp(16f), p)
        }
        p.style = Paint.Style.FILL
        p.color = Color.WHITE
        if (renk.isNotEmpty()) {
            p.color = Color.parseColor(renk)
            if (renk2.isNotEmpty()) p.shader = LinearGradient(x - r, y - r, x + r, y + r, Color.parseColor(renk), Color.parseColor(renk2), Shader.TileMode.CLAMP)
        }
        k.drawCircle(x, y, r, p)
        p.shader = null
        p.style = Paint.Style.STROKE
        p.strokeWidth = dp(1f)
        p.color = T.YAZI and 0xFFFFFF or 0x50000000
        k.drawCircle(x, y, r, p)
        if (renk.isEmpty()) {
            p.color = 0xFFD64545.toInt()
            p.strokeWidth = dp(2f)
            k.drawLine(x - r * 0.7f, y + r * 0.7f, x + r * 0.7f, y - r * 0.7f, p)
        }
    }
}

internal fun Context.nokta(renk: String, secili: Boolean, renk2: String = "", ad: String = renk, tik: () -> Unit): View = Nokta(this, renk, renk2, secili).apply {
    contentDescription = ad
    isSelected = secili
    dugmeOl(tik)
    layoutParams = yer(dp(42), dp(44))
}

/** Renk satırı. Başta istenirse "yok", sonra özel renk ve hazır renkler durur. Seçince satır kendini yeniler. */
internal class RenkSatiri(private val a: Activity, private val renkler: List<String>, private var simdi: String, private val yok: String = "", private val secildi: (String) -> Unit) : HorizontalScrollView(a) {
    private val ic = a.dizi(false) { gravity = Gravity.CENTER_VERTICAL }

    init {
        isHorizontalScrollBarEnabled = false
        clipToPadding = false
        setPadding(dp(10), 0, dp(10), 0)
        addView(ic)
        kur()
    }

    private fun sec(r: String) {
        simdi = r
        kur()
        secildi(r)
    }

    private fun kur() {
        ic.removeAllViews()
        if (yok.isNotEmpty()) ic.addView(a.nokta("", simdi.isEmpty(), ad = yok) { sec("") })
        ic.addView(FrameLayout(a).apply {
            addView(ImageView(a).apply {
                setImageResource(R.drawable.s_palet)
                imageTintList = ColorStateList.valueOf(T.YAZI)
                background = a.yuvarlak(T.DUGME, 15f, T.CIZGI)
                setPadding(dp(6), dp(6), dp(6), dp(6))
            }, FrameLayout.LayoutParams(dp(30), dp(30), Gravity.CENTER))
            contentDescription = c("Özel renk")
            dugmeOl { a.renkSor(simdi.ifEmpty { "#ffffff" }) { sec(it) } }
        }, yer(dp(42), dp(44)))
        val hepsi = (if (simdi.isEmpty() || renkler.any { it.equals(simdi, true) }) renkler else listOf(simdi) + renkler)
        for (r in hepsi) ic.addView(a.nokta(r, r.equals(simdi, true)) { sec(r) })
    }
}

/** Altında adı yazan küçük resimli seçenekler; biri seçili durur. ciz arka planda çağrılır. */
internal class ResimSeridi(c: Context, private val adlar: List<String>, private var secili: Int, private val boy: Int, resim: (Int, ImageView) -> Unit, private val secildi: (Int) -> Unit) : HorizontalScrollView(c) {
    private val ic = c.dizi(false)

    init {
        isHorizontalScrollBarEnabled = false
        clipToPadding = false
        setPadding(dp(10), dp(8), dp(10), dp(2))
        addView(ic)
        adlar.forEachIndexed { i, ad ->
            ic.addView(c.dizi(true) {
                gravity = Gravity.CENTER_HORIZONTAL
                addView(FrameLayout(context).apply {
                    addView(ImageView(context).apply {
                        background = context.yuvarlak(T.KART, 12f)
                        clipToOutline = true
                        scaleType = ImageView.ScaleType.CENTER_CROP
                        resim(i, this)
                    }, FrameLayout.LayoutParams(DOLU, DOLU))
                }, yer(dp(boy), dp(boy)))
                addView(context.yazi(ad, 11f, T.YAZI2).tekSatir(), yer(SARMA, SARMA).bosluk(sol = dp(4), ust = dp(4), sag = dp(4)))
                minimumWidth = dp(boy + 6)  // uzun ad genişletir
                contentDescription = ad
                dugmeOl {
                    sec(i)
                    secildi(i)
                }
            }, yer(SARMA, SARMA).bosluk(sag = dp(4)))
        }
        sec(secili)
    }

    override fun onLayout(d: Boolean, sol: Int, ust: Int, sag: Int, alt: Int) {
        super.onLayout(d, sol, ust, sag, alt)
        if (d) ic.getChildAt(secili)?.let { if (it.right > width) scrollTo(it.right - width + dp(50), 0) }
    }

    fun sec(n: Int) {
        secili = n
        for (i in adlar.indices) (ic.getChildAt(i) as LinearLayout).run {
            isSelected = i == n
            getChildAt(0).foreground = if (i == n) context.yuvarlak(0, 12f).apply { setStroke(dp(2.5f).toInt(), T.VURGU) } else null
            (getChildAt(1) as TextView).setTextColor(if (i == n) T.VURGU else T.YAZI2)
        }
    }
}

/** Öğenin küçük resmi; renksiz parçaları temanın yazı renginde. */
internal class OgeResmi(c: Context, private val oge: Malzeme.Oge) : View(c) {
    override fun onDraw(k: Canvas) {
        val pay = dp(9f)
        val w = width - 2 * pay
        val h = height - 2 * pay
        val o = min(w / oge.kw, h / oge.kh).toFloat()
        val boy = (max(oge.kw, oge.kh) * o).toFloat()
        Cizer.ogeResmi(k, oge, RectF((width - boy) / 2, (height - boy) / 2, (width + boy) / 2, (height + boy) / 2), if (T.koyu) "#f2f2f2" else "#2b2b2b")
    }
}

/** Öğelerin ızgarası, genişliğe göre sütunlu. */
internal fun Context.ogeIzgarasi(ogeler: List<Malzeme.Oge>, sutun: Int, tik: (Malzeme.Oge) -> Unit) = dizi(true) {
    setPadding(dp(10), dp(4), dp(10), dp(12))
    for (satir in ogeler.chunked(sutun)) addView(dizi(false) {
        for (i in 0 until sutun) addView(satir.getOrNull(i)?.let { o ->
            OgeResmi(context, o).apply {
                background = context.dalga(context.yuvarlak(T.KART, 12f), 12f)
                contentDescription = c(o.ad)
                tooltipText = c(o.ad)
                dugmeOl { tik(o) }
            }
        } ?: View(context), yer(0, dp(66), 1f).bosluk(sol = dp(3), sag = dp(3)))
    }, yer(DOLU, SARMA).bosluk(alt = dp(6)))
}

/** Sayfanın oranını gösteren çerçeve. */
internal class OranResmi(c: Context, private val en: Int, private val boy: Int) : View(c) {
    private val p = Paint(Paint.ANTI_ALIAS_FLAG)
    override fun onDraw(k: Canvas) {
        val o = min((width - dp(4f)) / en, (height - dp(4f)) / boy)
        val r = RectF((width - en * o) / 2, (height - boy * o) / 2, (width + en * o) / 2, (height + boy * o) / 2)
        p.color = T.VURGU and 0xFFFFFF or 0x26000000
        k.drawRoundRect(r, dp(4f), dp(4f), p)
        p.style = Paint.Style.STROKE
        p.strokeWidth = dp(1.6f)
        p.color = T.VURGU
        k.drawRoundRect(r, dp(4f), dp(4f), p)
        p.style = Paint.Style.FILL
    }
}

/** Belgenin, kaynak istemeyen (örnek fotoğraflı) küçük resmi. */
internal fun sablonResmi(b: Belge, uzun: Int): Bitmap = Cizer.resme(b, Cizer.BOS, uzun)
