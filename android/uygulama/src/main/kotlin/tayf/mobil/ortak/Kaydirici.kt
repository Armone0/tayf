// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Typeface
import android.os.Bundle
import android.view.GestureDetector
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.accessibility.AccessibilityNodeInfo
import java.util.Locale
import kotlin.math.abs

/**
 * Adı, değeri ve çubuğu olan satır. Parmak çubuğun neresine konursa konsun değer oradan sürüklenir, dokunmak onu zıplatmaz;
 * iki kez dokunmak sıfırlar. Dikey kaydırmaya karışmaz.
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
    private val yazi = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 13.5f * resources.displayMetrics.scaledDensity }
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
            performHapticFeedback(HapticFeedbackConstants.CONTEXT_CLICK)
            deger = ilk
            degisti(deger, false)
            return true
        }
    })

    init {
        isFocusable = true
        contentDescription = ad
    }

    override fun onMeasure(w: Int, h: Int) = setMeasuredDimension(MeasureSpec.getSize(w), dp(54))

    private val pay get() = dp(20f)
    private fun yeri(v: Double) = pay + ((v - az) / (cok - az)).toFloat() * (width - 2 * pay)

    private fun metin() = if (adim < 1) String.format(Locale.getDefault(), "%+.2f", deger).let { if (abs(deger) < adim / 2) "0" else it }
    else if (az < 0) (if (Math.round(deger) > 0) "+" else "") + Math.round(deger) else Math.round(deger).toString()

    override fun onDraw(k: Canvas) {
        val degisik = abs(deger - ilk) >= adim / 2
        val y = dp(20f)
        yazi.typeface = Typeface.DEFAULT
        yazi.textAlign = Paint.Align.LEFT
        yazi.color = if (degisik) T.YAZI else T.YAZI2
        k.drawText(ad, pay, y, yazi)
        yazi.textAlign = Paint.Align.RIGHT
        yazi.color = if (suruyor) T.VURGU else if (degisik) T.YAZI else T.YAZI3
        k.drawText(metin(), width - pay, y, yazi)

        val cy = dp(37f)
        cizgi.strokeWidth = dp(3f)
        val s = yeri(ilk.coerceIn(az, cok))
        if (renkler != null) {
            cizgi.shader = android.graphics.LinearGradient(pay, 0f, width - pay, 0f, renkler, null, android.graphics.Shader.TileMode.CLAMP)
            k.drawLine(pay, cy, width - pay, cy, cizgi)
            cizgi.shader = null
        } else {
            cizgi.color = T.RAY
            k.drawLine(pay, cy, width - pay, cy, cizgi)
            if (degisik) {
                cizgi.color = T.VURGU
                k.drawLine(s, cy, yeri(deger), cy, cizgi)
            }
        }
        if (az < 0) {
            cizgi.color = T.SIFIR
            cizgi.strokeWidth = dp(1.5f)
            k.drawLine(s, cy - dp(5f), s, cy + dp(5f), cizgi)
        }
        cizgi.color = if (suruyor) T.VURGU else T.TUTAMAC
        k.drawCircle(yeri(deger), cy, dp(if (suruyor) 9f else 7.5f), cizgi)
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        cift.onTouchEvent(e)
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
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
                    ham = (ham + (e.x - sonX) / (width - 2 * pay) * (cok - az)).coerceIn(az, cok)
                    sonX = e.x
                    yaz(Math.rint(ham / adim) * adim, true)
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> if (suruyor) {
                suruyor = false
                invalidate()
                degisti(deger, false)
            }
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
