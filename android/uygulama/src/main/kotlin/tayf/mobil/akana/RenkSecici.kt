// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.graphics.drawable.GradientDrawable
import android.text.Editable
import android.text.InputFilter
import android.text.TextWatcher
import android.view.MotionEvent
import android.view.View
import android.widget.EditText
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak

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

/** Renk penceresi; seçilen "#rrggbb" döner. */
fun Activity.renkSor(ilk: String, tamam: (String) -> Unit) {
    lateinit var secici: RenkSecici
    val ornek = GradientDrawable().apply {
        cornerRadius = dp(14f)
        setColor(Color.parseColor(ilk))
    }
    var elle = true
    val kutu = EditText(this).apply {
        setText(ilk)
        setTextColor(T.YAZI)
        textSize = 16f
        isSingleLine = true
        contentDescription = c("Renk kodu")
        filters = arrayOf(InputFilter.LengthFilter(7))
        background = yuvarlak(T.GIRDI, 14f, T.CIZGI)
        setPadding(dp(14), dp(12), dp(14), dp(12))
        addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
            override fun afterTextChanged(s: Editable) {
                if (!elle || !Regex("#?[0-9a-fA-F]{6}").matches(s)) return
                secici.yaz("#" + s.toString().removePrefix("#"))
                ornek.setColor(Color.parseColor(secici.renk))
            }
        })
    }
    secici = RenkSecici(this, ilk) { r ->
        ornek.setColor(Color.parseColor(r))
        elle = false
        kutu.setText(r)
        elle = true
    }
    AltPencere(this, c("Renk")) { p ->
        addView(secici, yer(DOLU, dp(240)))
        addView(dizi(false) {
            addView(View(context).apply { background = ornek }, yer(dp(48), dp(48)).bosluk(sag = dp(10)))
            addView(kutu, yer(0, dp(48), 1f))
        }, yer(DOLU, SARMA).bosluk(ust = dp(16)))
        addView(pencereDugmeleri(dugme(c("Vazgeç")) { p.kapat() }, dugme(c("Uygula"), true) {
            p.kapat()
            tamam(secici.renk)
        }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
    }.ac()
}
