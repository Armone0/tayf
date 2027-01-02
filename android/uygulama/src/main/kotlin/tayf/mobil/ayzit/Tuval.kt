// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.view.GestureDetector
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import tayf.cekirdek.Kirp
import tayf.cekirdek.KirpKutusu
import tayf.mobil.ortak.T
import tayf.mobil.ortak.dp
import kotlin.math.max
import kotlin.math.min

/** Fotoğrafı gösterir: iki parmakla yakınlaşma, kaydırma, basılı tutunca öncesi; kırpma bölümünde kutunun tutamaçları. */
@SuppressLint("ViewConstructor")
class Tuval(c: Context) : View(c) {
    interface Dinleyen {
        fun gorunumDegisti()
        fun oncesi(goster: Boolean)
        fun kutuDegisti(k: List<Double>, suruyor: Boolean)
    }

    var dinleyen: Dinleyen? = null
    var kirpma = false
        set(v) {
            if (field == v) return
            field = v
            sigdir()
        }
    var kutu = Kirp.TAM
        set(v) {
            field = v
            invalidate()
        }
    var oran: Double? = null  // KirpKutusu'ndaki anlamıyla

    private var resim: Bitmap? = null
    private var net: Bitmap? = null
    private val netYer = RectF()
    private var fEn = 1f
    private var fBoy = 1f
    private var kat = 1f
    private var ox = 0f
    private var oy = 0f
    private val yer = RectF()
    private val boya = Paint(Paint.FILTER_BITMAP_FLAG)
    private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)
    private var tutulan: Pair<Int, Int>? = null
    private var sonX = 0f
    private var sonY = 0f
    private var basili = false

    /** en, boy: fotoğrafın oranı; değişince görünüm baştan sığdırılır. */
    fun goster(b: Bitmap, en: Int, boy: Int) {
        val yeniOran = kotlin.math.abs(en.toFloat() / boy - fEn / fBoy) > 0.01f || resim == null
        resim = b
        net = null
        fEn = en.toFloat()
        fBoy = boy.toFloat()
        if (yeniOran) sigdir() else invalidate()
    }

    /** Görünen yerin yüksek çözünürlüklü hâli; yer 0..1 biriminde. */
    fun netGoster(b: Bitmap, y: RectF) {
        net = b
        netYer.set(y)
        invalidate()
    }

    private fun sigdir() {
        kat = 1f
        ox = 0f
        oy = 0f
        net = null
        yerlestir()
    }

    override fun onSizeChanged(w: Int, h: Int, ew: Int, eh: Int) = yerlestir()

    private fun yerlestir() {
        val pay = dp(if (kirpma) 24f else 10f)
        val k = min((width - 2 * pay) / fEn, (height - 2 * pay) / fBoy) * kat
        val w = fEn * k
        val h = fBoy * k
        // Fotoğraf ekrandan büyükse kenarı içeri kaçmaz, küçükse ortada durur
        val mx = max(0f, (w - width) / 2 + pay)
        val my = max(0f, (h - height) / 2 + pay)
        ox = ox.coerceIn(-mx, mx)
        oy = oy.coerceIn(-my, my)
        yer.set(width / 2f + ox - w / 2, height / 2f + oy - h / 2, width / 2f + ox + w / 2, height / 2f + oy + h / 2)
        invalidate()
    }

    /** Fotoğrafın ekranda kapladığı uzun kenar, piksel. */
    val ekranUzun get() = max(yer.width(), yer.height())

    /** Ekranda görünen bölüm, 0..1. */
    fun gorunen() = RectF(
        ((0 - yer.left) / yer.width()).coerceIn(0f, 1f), ((0 - yer.top) / yer.height()).coerceIn(0f, 1f),
        ((width - yer.left) / yer.width()).coerceIn(0f, 1f), ((height - yer.top) / yer.height()).coerceIn(0f, 1f),
    )

    override fun onDraw(k: Canvas) {
        k.drawColor(T.TUVAL)
        val b = resim ?: return
        k.drawBitmap(b, null, yer, boya)
        net?.let {
            k.drawBitmap(it, null, RectF(yer.left + netYer.left * yer.width(), yer.top + netYer.top * yer.height(),
                yer.left + netYer.right * yer.width(), yer.top + netYer.bottom * yer.height()), boya)
        }
        if (kirpma) kutuCiz(k)
    }

    private fun kutuCiz(k: Canvas) {
        val x0 = yer.left + kutu[0].toFloat() * yer.width()
        val y0 = yer.top + kutu[1].toFloat() * yer.height()
        val x1 = yer.left + kutu[2].toFloat() * yer.width()
        val y1 = yer.top + kutu[3].toFloat() * yer.height()
        kalem.style = Paint.Style.FILL
        kalem.color = 0xA0000000.toInt()
        k.drawRect(yer.left, yer.top, yer.right, y0, kalem)
        k.drawRect(yer.left, y1, yer.right, yer.bottom, kalem)
        k.drawRect(yer.left, y0, x0, y1, kalem)
        k.drawRect(x1, y0, yer.right, y1, kalem)
        kalem.style = Paint.Style.STROKE
        kalem.strokeWidth = dp(1f)
        kalem.color = 0x80FFFFFF.toInt()
        for (i in 1..2) {
            k.drawLine(x0 + (x1 - x0) * i / 3, y0, x0 + (x1 - x0) * i / 3, y1, kalem)
            k.drawLine(x0, y0 + (y1 - y0) * i / 3, x1, y0 + (y1 - y0) * i / 3, kalem)
        }
        kalem.color = 0xFFFFFFFF.toInt()
        k.drawRect(x0, y0, x1, y1, kalem)
        kalem.strokeWidth = dp(3.5f)
        kalem.strokeCap = Paint.Cap.ROUND
        val u = min(dp(20f), min(x1 - x0, y1 - y0) / 3)
        for ((x, yx) in listOf(x0 to 1, x1 to -1)) for ((y, yy) in listOf(y0 to 1, y1 to -1)) {
            k.drawLine(x, y, x + u * yx, y, kalem)
            k.drawLine(x, y, x, y + u * yy, kalem)
        }
        val mx = (x0 + x1) / 2
        val my = (y0 + y1) / 2
        for (y in listOf(y0, y1)) k.drawLine(mx - u / 2, y, mx + u / 2, y, kalem)
        for (x in listOf(x0, x1)) k.drawLine(x, my - u / 2, x, my + u / 2, kalem)
    }

    // ---------- dokunma ----------

    private val parmak = GestureDetector(c, object : GestureDetector.SimpleOnGestureListener() {
        override fun onDown(e: MotionEvent) = true

        override fun onScroll(a: MotionEvent?, e: MotionEvent, dx: Float, dy: Float): Boolean {
            if (kirpma || basili) return false
            ox -= dx
            oy -= dy
            yerlestir()
            return true
        }

        override fun onDoubleTap(e: MotionEvent): Boolean {
            if (kirpma) return false
            if (kat > 1.05f) sigdir() else yaklas(3f, e.x, e.y)
            dinleyen?.gorunumDegisti()
            return true
        }

        override fun onLongPress(e: MotionEvent) {
            if (kirpma || e.pointerCount > 1) return
            basili = true
            dinleyen?.oncesi(true)
        }
    })

    private val olcek = ScaleGestureDetector(c, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScale(d: ScaleGestureDetector): Boolean {
            if (!kirpma) yaklas(d.scaleFactor, d.focusX, d.focusY)
            return true
        }
    }).apply { isQuickScaleEnabled = false }

    /** (x, y) altındaki yer parmağın altında kalır. */
    private fun yaklas(k: Float, x: Float, y: Float) {
        val yeni = (kat * k).coerceIn(1f, 12f)
        val g = yeni / kat
        ox = (x - width / 2f) + (ox - (x - width / 2f)) * g
        oy = (y - height / 2f) + (oy - (y - height / 2f)) * g
        kat = yeni
        yerlestir()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (resim == null) return false
        if (kirpma) return kutuDokun(e)
        olcek.onTouchEvent(e)
        parmak.onTouchEvent(e)
        if (e.actionMasked == MotionEvent.ACTION_UP || e.actionMasked == MotionEvent.ACTION_CANCEL) {
            if (basili) {
                basili = false
                dinleyen?.oncesi(false)
            }
            dinleyen?.gorunumDegisti()
        }
        return true
    }

    private fun kutuDokun(e: MotionEvent): Boolean {
        val x = ((e.x - yer.left) / yer.width()).toDouble()
        val y = ((e.y - yer.top) / yer.height()).toDouble()
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                tutulan = KirpKutusu.tutulan(kutu, x, y, (dp(32f) / yer.width()).toDouble(), (dp(32f) / yer.height()).toDouble())
                sonX = e.x
                sonY = e.y
                parent.requestDisallowInterceptTouchEvent(tutulan != null)
            }
            MotionEvent.ACTION_MOVE -> tutulan?.let { (a, b) ->
                kutu = KirpKutusu.surukle(kutu, a, b, ((e.x - sonX) / yer.width()).toDouble(), ((e.y - sonY) / yer.height()).toDouble(), oran)
                sonX = e.x
                sonY = e.y
                dinleyen?.kutuDegisti(kutu, true)
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> if (tutulan != null) {
                tutulan = null
                dinleyen?.kutuDegisti(kutu, false)
            }
        }
        return true
    }
}
