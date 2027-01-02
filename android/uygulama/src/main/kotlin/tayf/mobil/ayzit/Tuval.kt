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
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp
import kotlin.math.max
import kotlin.math.min

/** Fotoğrafı gösterir: iki parmakla yakınlaşma, kaydırma, basılı tutunca öncesi, sürüklenen çizgiyle yan yana; kırpma bölümünde kutunun tutamaçları. */
@SuppressLint("ViewConstructor")
class Tuval(c: Context) : View(c) {
    interface Dinleyen {
        fun gorunumDegisti()
        /** Fotoğrafa dokunuldu; x, y görünen fotoğrafta 0..1, dışındaysa null. */
        fun dokundu(x: Double?, y: Double?)
        fun kutuDegisti(k: List<Double>, suruyor: Boolean)
    }

    /** Fotoğrafın üstünde çizen ve tek parmağı alan araç: maske, leke. İki parmak hep yakınlaştırır. */
    interface Arac {
        /** Parmağı almıyorsa false: görünüm kayar. */
        fun bas(x: Float, y: Float): Boolean
        fun surukle(x: Float, y: Float)
        /** tamam değilse yaptığından vazgeçer. */
        fun birak(x: Float, y: Float, tamam: Boolean)
        fun ciz(k: Canvas)
    }

    var dinleyen: Dinleyen? = null
    var arac: Arac? = null
        set(v) {
            if (field === v) return
            if (aracTutulu) field?.birak(0f, 0f, false)
            aracTutulu = false
            field = v
            invalidate()
        }
    private var aracTutulu = false

    /** Seçili maskenin kırmızı gösterimi. */
    var ortu: Bitmap? = null
        set(v) {
            field = v
            invalidate()
        }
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

    /** Düzenlemeden önceki hâl. */
    var once: Bitmap? = null
        set(v) {
            field = v
            invalidate()
        }
    var yanYana = false
        set(v) {
            field = v
            bolme = 0.5f
            netOnce = null
            invalidate()
        }
    private var bolme = 0.5f  // çizginin yeri, fotoğrafın ekranda görünen bölümünde
    private var bolmeTutulu = false
    var dagilim: IntArray? = null
    var histogram = true
        set(v) {
            field = v
            invalidate()
        }
    /** Doluysa histogramın yerinde durur. */
    var vektorskop: Bitmap? = null
        set(v) {
            field = v
            invalidate()
        }
    private var resim: Bitmap? = null
    private var netOnce: Bitmap? = null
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
    private var basX = 0f
    private var basY = 0f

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
    fun netGoster(b: Bitmap, oncesi: Bitmap?, y: RectF) {
        net = b
        netOnce = oncesi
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

    /** Görünen fotoğraf ekranın neresinde; yakınlaşınca ekrandan taşar. */
    internal val fotoYeri get() = RectF(yer)

    /** Fotoğrafın ekrandan taşmayan bölümü ve ortası. */
    internal val gorunenYer get() = RectF(max(0f, yer.left), max(0f, yer.top), min(width.toFloat(), yer.right), min(height.toFloat(), yer.bottom))
    internal val ortasi get() = gorunenYer.let { it.centerX() to it.centerY() }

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
        if (basili && once != null) {
            k.drawBitmap(once!!, null, yer, boya)
            return etiket(k, c("Öncesi"), width / 2f, max(yer.top, 0f) + dp(12f), 0.5f)
        }
        k.drawBitmap(b, null, yer, boya)
        netCiz(k, net)
        if (kirpma) return kutuCiz(k)
        if (arac != null) {
            ortu?.let { k.drawBitmap(it, null, yer, boya) }
            return arac!!.ciz(k)
        }
        if (yanYana) once?.let { yanYanaCiz(k, it) }
        vektorskop?.let { return vektorCiz(k, it) }
        if (histogram) dagilim?.let {
            val x = width - dp(122f)
            val y = dp(10f)
            kalem.style = Paint.Style.FILL
            kalem.color = T.CUKUR and 0xFFFFFF or 0xD0000000.toInt()
            k.drawRoundRect(x, y, x + dp(112f), y + dp(52f), dp(6f), dp(6f), kalem)
            histogramCiz(k, it, x + dp(5f), y + dp(5f), x + dp(107f), y + dp(47f), kalem, 230)
        }
    }

    /** Ortası gri, kenarı doygun renk; çizgi, insan teninin toplandığı yön. */
    private fun vektorCiz(k: Canvas, b: Bitmap) {
        val r = dp(66f)
        val x = width - dp(10f) - r
        val y = dp(10f) + r
        kalem.style = Paint.Style.FILL
        kalem.color = 0xC8101010.toInt()
        k.drawCircle(x, y, r, kalem)
        k.save()
        k.clipPath(android.graphics.Path().apply { addCircle(x, y, r, android.graphics.Path.Direction.CW) })
        val u = r * 128 / 118  // en doygun renkler merkezden 112 uzakta
        k.drawBitmap(b, null, RectF(x - u, y - u, x + u, y + u), boya)
        k.restore()
        kalem.style = Paint.Style.STROKE
        kalem.strokeWidth = dp(1f)
        kalem.color = 0x60FFFFFF
        k.drawCircle(x, y, r, kalem)
        k.drawCircle(x, y, r / 2, kalem)
        val a = Math.toRadians(123.0)
        k.drawLine(x, y, x + (kotlin.math.cos(a) * r).toFloat(), y - (kotlin.math.sin(a) * r).toFloat(), kalem)
    }

    private fun netCiz(k: Canvas, b: Bitmap?) {
        if (b != null) k.drawBitmap(b, null, RectF(yer.left + netYer.left * yer.width(), yer.top + netYer.top * yer.height(),
            yer.left + netYer.right * yer.width(), yer.top + netYer.bottom * yer.height()), boya)
    }

    private val solu get() = max(0f, yer.left)
    private val sagi get() = min(width.toFloat(), yer.right)
    private val bolmeX get() = solu + bolme * (sagi - solu)

    private fun yanYanaCiz(k: Canvas, o: Bitmap) {
        val x = bolmeX
        k.save()
        k.clipRect(0f, 0f, x, height.toFloat())
        k.drawBitmap(o, null, yer, boya)
        netCiz(k, netOnce)
        k.restore()
        val ust = max(0f, yer.top)
        val alt = min(height.toFloat(), yer.bottom)
        kalem.style = Paint.Style.STROKE
        kalem.color = -1
        kalem.strokeWidth = dp(1.5f)
        k.drawLine(x, ust, x, alt, kalem)
        val y = (ust + alt) / 2
        kalem.style = Paint.Style.FILL
        k.drawCircle(x, y, dp(15f), kalem)
        kalem.style = Paint.Style.STROKE
        kalem.color = 0xFF202020.toInt()
        kalem.strokeWidth = dp(1.8f)
        kalem.strokeCap = Paint.Cap.ROUND
        for (yon in listOf(-1, 1)) for (s in listOf(-1, 1)) k.drawLine(x + yon * dp(3.5f), y + s * dp(4f), x + yon * dp(7.5f), y, kalem)
        etiket(k, c("Öncesi"), x - dp(10f), alt - dp(36f), 1f)
        etiket(k, c("Sonrası"), x + dp(10f), alt - dp(36f), 0f)
    }

    /** yasla: 0 soldan, 1 sağdan, 0.5 ortadan */
    private fun etiket(k: Canvas, s: String, x: Float, y: Float, yasla: Float) {
        kalem.style = Paint.Style.FILL
        kalem.textSize = dp(12.5f)
        val en = kalem.measureText(s) + dp(18f)
        val x0 = x - en * yasla
        if (x0 < 0 || x0 + en > width) return
        kalem.color = 0xA0202020.toInt()
        k.drawRoundRect(x0, y, x0 + en, y + dp(26f), dp(5f), dp(5f), kalem)
        kalem.color = -1
        k.drawText(s, x0 + dp(9f), y + dp(17.5f), kalem)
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

        override fun onSingleTapConfirmed(e: MotionEvent): Boolean {
            val x = ((e.x - yer.left) / yer.width()).toDouble()
            val y = ((e.y - yer.top) / yer.height()).toDouble()
            val ic = x in 0.0..1.0 && y in 0.0..1.0
            if (!kirpma) dinleyen?.dokundu(x.takeIf { ic }, y.takeIf { ic })
            return true
        }

        override fun onDoubleTap(e: MotionEvent): Boolean {
            if (kirpma) return false
            if (kat > 1.05f) sigdir() else yaklas(3f, e.x, e.y)
            dinleyen?.gorunumDegisti()
            return true
        }
    }).apply { setIsLongpressEnabled(false) }

    /** Sistemin uzun basması beklenmez: önce/sonra hemen görünmeli. */
    private val basiliTut = Runnable {
        basili = true
        performHapticFeedback(android.view.HapticFeedbackConstants.CLOCK_TICK)
        invalidate()
    }
    private val esik = android.view.ViewConfiguration.get(c).scaledTouchSlop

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
        if (aracDokun(e)) return true
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                basX = e.x
                basY = e.y
                bolmeTutulu = arac == null && yanYana && once != null && kotlin.math.abs(e.x - bolmeX) < dp(26f)
                if (!bolmeTutulu) postDelayed(basiliTut, 220)
            }
            MotionEvent.ACTION_MOVE -> if (!bolmeTutulu && !basili && kotlin.math.hypot(e.x - basX, e.y - basY) > esik) removeCallbacks(basiliTut)
            else -> removeCallbacks(basiliTut)
        }
        if (bolmeTutulu) {
            bolme = ((e.x - solu) / max(1f, sagi - solu)).coerceIn(0f, 1f)
            invalidate()
            if (e.actionMasked == MotionEvent.ACTION_UP || e.actionMasked == MotionEvent.ACTION_CANCEL) bolmeTutulu = false
            return true
        }
        olcek.onTouchEvent(e)
        if (basili && e.actionMasked == MotionEvent.ACTION_UP) parmak.onTouchEvent(MotionEvent.obtain(e).apply { action = MotionEvent.ACTION_CANCEL }) else parmak.onTouchEvent(e)
        if (e.actionMasked == MotionEvent.ACTION_UP || e.actionMasked == MotionEvent.ACTION_CANCEL) {
            if (basili) {
                basili = false
                invalidate()
            }
            dinleyen?.gorunumDegisti()
        }
        return true
    }

    private fun aracDokun(e: MotionEvent): Boolean {
        val a = arac ?: return false
        if (e.actionMasked == MotionEvent.ACTION_DOWN) aracTutulu = a.bas(e.x, e.y)
        if (!aracTutulu) return false
        when (e.actionMasked) {
            MotionEvent.ACTION_MOVE -> a.surukle(e.x, e.y)
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                aracTutulu = false
                a.birak(e.x, e.y, e.actionMasked == MotionEvent.ACTION_UP)
            }
            MotionEvent.ACTION_POINTER_DOWN -> {  // ikinci parmak: çizim değil, yakınlaştırma
                aracTutulu = false
                a.birak(e.x, e.y, false)
                val ilk = MotionEvent.obtain(e.downTime, e.eventTime, MotionEvent.ACTION_DOWN, e.x, e.y, 0)
                olcek.onTouchEvent(ilk)
                parmak.onTouchEvent(ilk)
                ilk.recycle()
                invalidate()
                return false
            }
        }
        invalidate()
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
