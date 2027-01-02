// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.os.Bundle
import android.text.TextPaint
import android.text.TextUtils
import android.view.GestureDetector
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.accessibility.AccessibilityNodeInfo
import tayf.mobil.R
import java.util.Locale
import kotlin.math.abs
import kotlin.math.min

/**
 * Masaüstündeki gibi tek satır: adı, çubuğu, değeri, sıfırlama oku. Parmak çubuğun neresine konursa konsun değer oradan sürüklenir, dokunmak onu zıplatmaz;
 * iki kez dokunmak ya da sağdaki ok sıfırlar. Dikey kaydırmaya karışmaz.
 */
@SuppressLint("ViewConstructor")
class Kaydirici(
    c: Context, private val ad: String, private val az: Double, private val cok: Double, private val adim: Double, private val ilk: Double = 0.0,
    private val renkler: IntArray? = null, private val degisti: (deger: Double, suruyor: Boolean) -> Unit,
) : View(c) {
    var deger = ilk
        set(v) {
            if (field == v) return
            field = v
            invalidate()
        }
    private val yazi = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 13.5f * resources.displayMetrics.scaledDensity }
    private val cizgi = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND }
    private val esik = ViewConfiguration.get(c).scaledTouchSlop
    private var basX = 0f
    private var basY = 0f
    private var sonX = 0f
    private var ham = 0.0
    private var suruyor = false
    private val cift = GestureDetector(c, object : GestureDetector.SimpleOnGestureListener() {
        override fun onDown(e: MotionEvent) = true
        override fun onDoubleTap(e: MotionEvent): Boolean {
            sifirla()
            return true
        }
    })
    private val ok = c.getDrawable(R.drawable.s_sola)!!.mutate()
    private var okta = false

    private fun sifirla() {
        if (!degisik) return
        performHapticFeedback(HapticFeedbackConstants.CONTEXT_CLICK)
        deger = ilk
        degisti(deger, false)
    }

    init {
        isFocusable = true
        contentDescription = ad
    }

    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(MeasureSpec.getSize(w), dp(42))

    private val pay get() = dp(16f)
    private val sol get() = pay + min(width * 0.33f, dp(132f))
    private val sag get() = width - dp(86f)
    private val okSol get() = width - dp(40f)
    private fun yeri(v: Double) = sol + ((v - az) / (cok - az)).toFloat() * (sag - sol)
    private val degisik get() = abs(deger - ilk) >= adim / 2

    private fun metin() = if (adim < 1) String.format(Locale.getDefault(), "%.2f", deger).let { if (abs(deger) < adim / 2) "0" else it } else Math.round(deger).toString()

    override fun onDraw(k: Canvas) {
        val cy = height / 2f
        val taban = cy - (yazi.ascent() + yazi.descent()) / 2
        yazi.textAlign = Paint.Align.LEFT
        yazi.color = if (degisik) T.YAZI else T.YAZI2
        k.drawText(TextUtils.ellipsize(ad, yazi, sol - pay - dp(10f), TextUtils.TruncateAt.END).toString(), pay, taban, yazi)
        yazi.textAlign = Paint.Align.RIGHT
        yazi.color = if (degisik || suruyor) T.VURGU else T.YAZI3
        k.drawText(metin(), okSol - dp(2f), taban, yazi)
        if (degisik) ok.run {
            setTint(T.YAZI2)
            val n = dp(16)
            val x = (okSol + dp(10f)).toInt()
            setBounds(x, (cy - n / 2).toInt(), x + n, (cy + n / 2).toInt())
            draw(k)
        }

        cizgi.strokeWidth = dp(3.5f)
        val s = yeri(ilk.coerceIn(az, cok))
        if (renkler != null) {
            cizgi.shader = android.graphics.LinearGradient(sol, 0f, sag, 0f, renkler, null, android.graphics.Shader.TileMode.CLAMP)
            k.drawLine(sol, cy, sag, cy, cizgi)
            cizgi.shader = null
        } else {
            cizgi.color = T.RAY
            k.drawLine(sol, cy, sag, cy, cizgi)
            if (degisik) {
                cizgi.color = T.VURGU
                k.drawLine(s, cy, yeri(deger), cy, cizgi)
            }
        }
        if (az < 0 && degisik) {
            cizgi.color = T.VURGU
            cizgi.strokeWidth = dp(1.5f)
            k.drawLine(s, cy - dp(6f), s, cy + dp(6f), cizgi)
        }
        val x = yeri(deger)
        val en = dp(if (suruyor) 5.5f else 4.5f)
        val boy = dp(if (suruyor) 12f else 10f)
        cizgi.color = T.PANEL  // tutamacın çevresindeki boşluk
        k.drawRoundRect(x - en - dp(2f), cy - boy, x + en + dp(2f), cy + boy, dp(4f), dp(4f), cizgi)
        cizgi.color = if (suruyor) T.VURGU else T.TUTAMAC
        k.drawRoundRect(x - en, cy - boy, x + en, cy + boy, dp(3.5f), dp(3.5f), cizgi)
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        cift.onTouchEvent(e)
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                okta = e.x >= okSol && degisik
                basX = e.x
                basY = e.y
                ham = deger
            }
            MotionEvent.ACTION_MOVE -> {
                if (!suruyor && abs(e.x - basX) > esik && abs(e.x - basX) > abs(e.y - basY)) {
                    suruyor = true
                    sonX = e.x
                    parent.requestDisallowInterceptTouchEvent(true)
                }
                if (suruyor) {
                    ham = (ham + (e.x - sonX) / (sag - sol) * (cok - az)).coerceIn(az, cok)
                    sonX = e.x
                    yaz(Math.rint(ham / adim) * adim, true)
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> if (suruyor) {
                suruyor = false
                invalidate()
                degisti(deger, false)
            } else if (okta && e.actionMasked == MotionEvent.ACTION_UP) sifirla()
        }
        return true
    }

    private fun yaz(v: Double, devam: Boolean) {
        val y = v.coerceIn(az, cok) + 0.0  // -0 yazmasın
        if (y == deger) return
        if (ilk != az && (y - ilk) * (deger - ilk) <= 0 && deger != ilk) performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
        deger = y
        degisti(y, devam)
    }

    override fun onInitializeAccessibilityNodeInfo(i: AccessibilityNodeInfo) {
        super.onInitializeAccessibilityNodeInfo(i)
        i.className = "android.widget.SeekBar"
        i.rangeInfo = AccessibilityNodeInfo.RangeInfo.obtain(AccessibilityNodeInfo.RangeInfo.RANGE_TYPE_FLOAT, az.toFloat(), cok.toFloat(), deger.toFloat())
        i.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_FORWARD)
        i.addAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_BACKWARD)
    }

    override fun performAccessibilityAction(a: Int, b: Bundle?): Boolean {
        val yon = when (a) {
            AccessibilityNodeInfo.ACTION_SCROLL_FORWARD -> 1
            AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD -> -1
            else -> return super.performAccessibilityAction(a, b)
        }
        yaz(Math.rint((deger + yon * (cok - az) / 20) / adim) * adim, false)
        return true
    }
}
