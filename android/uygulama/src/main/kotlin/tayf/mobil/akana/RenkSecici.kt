// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.view.MotionEvent
import android.view.View
import tayf.mobil.ortak.dp

/** Renk seçme: üstte doygunluk ve parlaklık alanı, altta ton şeridi. */
@SuppressLint("ViewConstructor")
class RenkSecici(c: Context, ilk: String, private val degisti: (String) -> Unit) : View(c) {
    private val hsv = FloatArray(3).also { Color.colorToHSV(Color.parseColor(ilk), it) }
    private var serit = false
    private val firca = Paint(Paint.ANTI_ALIAS_FLAG)
    private val boy get() = height - dp(48f)  // üstteki alanın boyu
    private val r get() = dp(14f)

    val renk get() = "#%06x".format(Color.HSVToColor(hsv) and 0xFFFFFF)

    fun yaz(s: String) {
        Color.colorToHSV(Color.parseColor(s), hsv)
        invalidate()
    }

    override fun onDraw(k: Canvas) {
        val w = width.toFloat()
        fun boya(s: Shader, ust: Float, alt: Float) {
            firca.reset()
            firca.isAntiAlias = true
            firca.shader = s
            k.drawRoundRect(0f, ust, w, alt, r, r, firca)
        }
        boya(LinearGradient(0f, 0f, w, 0f, Color.WHITE, Color.HSVToColor(floatArrayOf(hsv[0], 1f, 1f)), Shader.TileMode.CLAMP), 0f, boy)
        boya(LinearGradient(0f, 0f, 0f, boy, Color.TRANSPARENT, Color.BLACK, Shader.TileMode.CLAMP), 0f, boy)
        boya(LinearGradient(0f, 0f, w, 0f, IntArray(7) { Color.HSVToColor(floatArrayOf(it * 60f % 360, 1f, 1f)) }, null, Shader.TileMode.CLAMP), height - dp(32f), height.toFloat())
        fun topuz(x: Float, y: Float, renk: Int) {
            firca.reset()
            firca.isAntiAlias = true
            firca.color = Color.WHITE
            k.drawCircle(x, y, dp(13f), firca)
            firca.color = renk
            k.drawCircle(x, y, dp(10f), firca)
        }
        topuz((hsv[1] * w).coerceIn(r, w - r), ((1 - hsv[2]) * boy).coerceIn(r, boy - r), Color.HSVToColor(hsv))
        topuz((hsv[0] / 360 * w).coerceIn(r, w - r), height - dp(16f), Color.HSVToColor(floatArrayOf(hsv[0], 1f, 1f)))
    }

    @SuppressLint("ClickableViewAccessibility")  // renk, altındaki kutuya yazılarak da girilir
    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (e.actionMasked == MotionEvent.ACTION_DOWN) {
            parent.requestDisallowInterceptTouchEvent(true)
            serit = e.y > boy + dp(8f)
        }
        val x = (e.x / width).coerceIn(0f, 1f)
        if (serit) hsv[0] = minOf(x * 360, 359.9f) else {
            hsv[1] = x
            hsv[2] = 1 - (e.y / boy).coerceIn(0f, 1f)
        }
        degisti(renk)
        invalidate()
        return true
    }
}
