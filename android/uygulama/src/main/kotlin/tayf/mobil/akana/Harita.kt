// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.view.MotionEvent
import android.view.View
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.N
import tayf.cekirdek.tahta.kapsam
import tayf.cekirdek.tahta.kutusu
import tayf.mobil.ortak.T
import tayf.mobil.ortak.dp
import kotlin.math.max
import kotlin.math.min

/** Küçük harita: tahtanın tamamı ve ekranda görünen yeri. Dokunulan yere gider. Karşılığı masaüstündeki tahtaharita.py. */
@SuppressLint("ViewConstructor")
class Harita(c: Context, private val g: Gorunum) : View(c) {
    var acik = true
        set(v) {
            field = v
            uyar()
        }
    private var basili = false
    private var cizilen: Belge? = null
    private var resim: Bitmap? = null
    private var olcek = 1.0
    private var kose = N(0.0, 0.0)
    private val cizer = Cizer { r -> Resimler.al(r) { cizilen = null; invalidate() } }
    private val firca = Paint(Paint.ANTI_ALIAS_FLAG)
    private val yenile = Runnable {
        if (!g.mesgul && g.b !== cizilen) hazirla()
        invalidate()
    }

    init {
        visibility = INVISIBLE
        g.cizildi = ::uyar
    }

    /** Her şey zaten ekrandaysa harita yer kaplamaz. Tahta kaydıkça çerçeve hemen, öğeler iş bitince yenilenir. */
    fun uyar() {
        val k = if (acik && g.width > 0) kapsam(g.b.ogeler) else null
        val gor = g.gorunen
        val gerek = k != null && (basili || k.x0 < gor.x0 - 1 || k.y0 < gor.y0 - 1 || k.x1 > gor.x1 + 1 || k.y1 > gor.y1 + 1)
        val v = if (gerek) VISIBLE else INVISIBLE
        if (visibility != v) visibility = v
        if (!gerek) return
        invalidate()
        if (g.b !== cizilen) {
            removeCallbacks(yenile)
            postDelayed(yenile, 150)
        }
    }

    private fun hazirla() {
        val L = g.b.ogeler
        val k = kapsam(L)
        if (k == null || width == 0) return
        val p = dp(8f)
        olcek = min((width - 2 * p) / max(k.x1 - k.x0, 1.0), (height - 2 * p) / max(k.y1 - k.y0, 1.0))
        kose = N(k.orta.x - width / 2 / olcek, k.orta.y - height / 2 / olcek)
        val r = resim?.takeIf { it.width == width && it.height == height } ?: Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        r.eraseColor(Color.parseColor(g.b.zemin))
        val c = Canvas(r)
        c.scale(olcek.toFloat(), olcek.toFloat())
        c.translate(-kose.x.toFloat(), -kose.y.toFloat())
        for (o in L) if (L.size <= AYRINTI) cizer.ciz(c, o) else {
            val q = kutusu(o)
            firca.reset()
            firca.color = Color.parseColor(o.dolgu.ifEmpty { o.cizgi })
            c.drawRect(q.x0.toFloat(), q.y0.toFloat(), max(q.x1, q.x0 + 1 / olcek).toFloat(), max(q.y1, q.y0 + 1 / olcek).toFloat(), firca)
        }
        resim = r
        cizilen = g.b
    }

    override fun onDraw(k: Canvas) {
        if (resim == null) hazirla()
        k.drawBitmap(resim ?: return, 0f, 0f, null)
        val gor = g.gorunen
        fun x(v: Double) = ((v - kose.x) * olcek).toFloat().coerceIn(1f, width - 1f)
        fun y(v: Double) = ((v - kose.y) * olcek).toFloat().coerceIn(1f, height - 1f)
        val r = RectF(x(gor.x0), y(gor.y0), x(gor.x1), y(gor.y1))
        firca.reset()
        firca.color = T.VURGU and 0xFFFFFF or 0x28000000
        k.drawRect(r, firca)
        firca.style = Paint.Style.STROKE
        firca.color = T.VURGU
        firca.strokeWidth = dp(1.5f)
        k.drawRect(r, firca)
    }

    @SuppressLint("ClickableViewAccessibility")  // yalnız görünen yeri kaydırır
    override fun onTouchEvent(e: MotionEvent): Boolean {
        basili = e.actionMasked != MotionEvent.ACTION_UP && e.actionMasked != MotionEvent.ACTION_CANCEL
        g.ortala(N(kose.x + e.x / olcek, kose.y + e.y / olcek))
        return true
    }

    override fun onDetachedFromWindow() {
        super.onDetachedFromWindow()
        removeCallbacks(yenile)
    }

    private companion object {
        const val AYRINTI = 400  // bundan kalabalık tahtada öğeler düz kutu olur
    }
}
