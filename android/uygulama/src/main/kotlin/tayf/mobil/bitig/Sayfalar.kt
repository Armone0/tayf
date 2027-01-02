// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.bitig

import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorMatrixColorFilter
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PointF
import android.graphics.Rect
import android.graphics.RectF
import android.os.SystemClock
import android.view.GestureDetector
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import android.widget.OverScroller
import tayf.mobil.ortak.T
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sqrt

/**
 * Alt alta sayfalar: kaydırma, yakınlaştırma, yazı seçme.
 * Yerler "düzlem" biriminde tutulur: ölçek 1 iken ekranın pikseli. Her sayfanın bir taban resmi vardır; yakınlaşınca ekranda görünen yer ayrıca net çizilir.
 */
@SuppressLint("ViewConstructor", "ClickableViewAccessibility")  // dokunma yalnız kaydırır ve seçer
internal class Sayfalar(c: Context, private val pdf: Pdf, private val is_: PdfIs, ilkBoy: Boy, private val dinleyen: Dinleyen) : View(c) {
    interface Dinleyen {
        fun dokundu()
        fun baglanti(b: Bag)
        fun sayfaDegisti(i: Int)
        fun secimDegisti(s: Secim?)
    }

    /** Ekranda görünen yerin net çizimi ve çizildiği andaki konum. */
    private class Net(val b: Bitmap, val x: Double, val y: Double, val olcek: Double)

    /** Çubukların kapladığı yer: ilk sayfa üstteki çubuğun altında başlar. */
    var ustPay = 0f
    var altPay = 0f
    var gece = false
        set(v) {
            field = v
            invalidate()
        }
    /** Arama sonuçları: sayfa -> kutular. */
    var bulunan: Map<Int, List<List<RectF>>> = emptyMap()
        set(v) {
            field = v
            invalidate()
        }
    /** Aramada üstünde durulan: sayfa ve o sayfadaki sırası. */
    var simdiki: Pair<Int, Int>? = null
        set(v) {
            field = v
            invalidate()
        }
    var secim: Secim? = null
        private set

    private val boylar = Array(pdf.sayfa) { ilkBoy }
    private val ust = DoubleArray(pdf.sayfa + 1)
    private var sayfaEn = 0.0
    private val ara = dp(8).toDouble()
    private var olcek = 1.0
    private var x = 0.0
    private var y = 0.0
    private var sayfa = -1
    /** Ekranın boyu belli olunca gidilecek yer. */
    private var bekleyen: Pair<Int, Float>? = null

    private val tabanlar = HashMap<Int, Bitmap>()
    private val istenen = HashSet<Int>()
    private val cizilemeyen = HashSet<Int>()
    private val baglar = HashMap<Int, List<Bag>>()
    @Volatile private var gereken = IntRange.EMPTY
    private var net: Net? = null
    @Volatile private var netSira = 0
    private val netle = Runnable { netIste() }

    private val resim = Paint(Paint.FILTER_BITMAP_FLAG)
    private val boya = Paint(Paint.ANTI_ALIAS_FLAG)
    private val kayan = OverScroller(c)
    private var kx = 0
    private var ky = 0
    private var canli: ValueAnimator? = null

    private val en get() = width.toDouble()
    private val gorunenBoy get() = height / olcek

    // ---------- yerleşim ----------

    private fun kat(i: Int) = sayfaEn / boylar[i].en
    private fun yuk(i: Int) = kat(i) * boylar[i].boy
    private val solu get() = (en - sayfaEn) / 2

    private fun yerles() {
        sayfaEn = min(en, dp(840f).toDouble())
        for (i in 0 until pdf.sayfa) ust[i + 1] = ust[i] + yuk(i) + ara
    }

    override fun onSizeChanged(w: Int, h: Int, ew: Int, eh: Int) {
        if (w == 0 || h == 0) return
        val k = bekleyen ?: if (ew > 0) konum() else 0 to 0f
        bekleyen = null
        if (w != ew) {
            tabanlar.clear()
            istenen.clear()
        }
        net = null
        yerles()
        git(k.first, k.second)
    }

    /** Ölçüler arka planda okundukça gelir; okunan yer kımıldamaz. */
    fun boylarGeldi(ilk: Int, L: List<Boy>) {
        val k = if (width > 0) konum() else null
        L.forEachIndexed { n, b ->
            if (b.en != boylar[ilk + n].en || b.boy != boylar[ilk + n].boy) {
                boylar[ilk + n] = b
                tabanlar.remove(ilk + n)
                istenen.remove(ilk + n)
            }
        }
        if (k == null) return
        yerles()
        y = yeri(k)
        sinirla()
        oynadi()
    }

    /** Üst çubuğun altında kalan ilk sayfa ve ne kadarının yukarıda kaldığı. */
    fun konum(): Pair<Int, Float> {
        bekleyen?.let { return it }
        if (width == 0) return 0 to 0f
        val u = y + ustPay / olcek
        val i = sayfaYeri(u)
        return i to ((u - ust[i]) / yuk(i)).coerceIn(0.0, 1.0).toFloat()
    }

    private fun yeri(k: Pair<Int, Float>) = ust[k.first] + yuk(k.first) * k.second - ustPay / olcek

    fun git(i: Int, oran: Float = 0f) {
        val k = i.coerceIn(0, pdf.sayfa - 1) to oran
        if (width == 0) {
            bekleyen = k
            return
        }
        dur()
        y = yeri(k)
        sinirla()
        oynadi()
    }

    /** Puntoyla verilen yerin sayfadaki oranı. */
    fun orani(i: Int, p: Float) = (p / boylar[i].boy).coerceIn(0f, 1f)

    /** Sayfadaki kutu (punto) görünmüyorsa ekranın üst üçte birine gelir. */
    fun goster(i: Int, k: RectF) {
        val r = ekranda(i, k)
        if (r.top >= ustPay && r.bottom <= height - altPay && r.left >= 0 && r.right <= width) return invalidate()
        dur()
        y = ust[i] + k.top * kat(i) - gorunenBoy / 3
        if (r.left < 0 || r.right > width) x = solu + k.centerX() * kat(i) - en / olcek / 2
        sinirla()
        oynadi()
    }

    private fun sayfaYeri(d: Double): Int {
        val i = ust.binarySearch(d)
        return (if (i >= 0) i else -i - 2).coerceIn(0, pdf.sayfa - 1)
    }

    private fun gorunen() = sayfaYeri(y)..sayfaYeri(y + gorunenBoy)

    private fun sinirla() {
        x = x.coerceIn(0.0, max(0.0, en - en / olcek))
        val az = -ustPay / olcek
        val cok = ust[pdf.sayfa] - ara + altPay / olcek - gorunenBoy
        y = if (cok < az) (az + cok) / 2 else y.coerceIn(az, cok)  // ekrandan kısa belge ortada durur
    }

    private fun oynadi() {
        val i = sayfaYeri(y + gorunenBoy / 3)
        if (i != sayfa) {
            sayfa = i
            contentDescription = c("Sayfa %d / %d").format(i + 1, pdf.sayfa)
            dinleyen.sayfaDegisti(i)
        }
        iste()
        removeCallbacks(netle)
        postDelayed(netle, 120)
        invalidate()
    }

    private fun ekranda(i: Int, k: RectF): RectF {
        val o = kat(i)
        fun sx(v: Float) = ((solu + v * o - x) * olcek).toFloat()
        fun sy(v: Float) = ((ust[i] + v * o - y) * olcek).toFloat()
        return RectF(sx(k.left), sy(k.top), sx(k.right), sy(k.bottom))
    }

    /** Ekrandaki noktanın sayfası ve sayfadaki yeri (punto). */
    private fun noktasi(ex: Float, ey: Float): Pair<Int, PointF> {
        val i = sayfaYeri(y + ey / olcek)
        return i to noktasi(i, ex, ey)
    }

    private fun noktasi(i: Int, ex: Float, ey: Float) = PointF(((x + ex / olcek - solu) / kat(i)).toFloat().coerceIn(0f, boylar[i].en.toFloat()), ((y + ey / olcek - ust[i]) / kat(i)).toFloat().coerceIn(0f, boylar[i].boy.toFloat()))

    // ---------- sayfa resimleri ----------

    /** Taban resminin düzleme oranı: çok büyük sayfa belleği doldurmasın. */
    private fun tabanOrani(i: Int) = min(1.0, sqrt(EN_COK_PIKSEL / (sayfaEn * yuk(i))))

    private fun iste() {
        val g = gorunen()
        gereken = max(0, g.first - 1)..min(pdf.sayfa - 1, g.last + 2)
        tabanlar.keys.retainAll { it in gereken.first - 1..gereken.last + 1 }
        for (i in gereken) {
            if (i in tabanlar || i in cizilemeyen || !istenen.add(i)) continue
            val o = kat(i) * tabanOrani(i)
            val b = boylar[i]
            is_.ekle(if (i in g) PdfIs.SAYFA else PdfIs.KOMSU) {
                var r: Bitmap? = null
                var L: List<Bag>? = null
                val gerekli = i in gereken
                if (gerekli) try {
                    r = Bitmap.createBitmap(max(1, (b.en * o).roundToInt()), max(1, (b.boy * o).roundToInt()), Bitmap.Config.ARGB_8888)
                    r.eraseColor(Color.WHITE)
                    pdf.ciz(i, r, null, Matrix().apply { setScale(r.width.toFloat() / b.en, r.height.toFloat() / b.boy) })
                    L = pdf.baglar(i)
                } catch (e: RuntimeException) {  // bozuk sayfa: ötekiler okunsun
                    android.util.Log.w("Bitig", "sayfa $i", e)
                } catch (e: OutOfMemoryError) {
                    r = null
                }
                post {
                    istenen.remove(i)
                    L?.let { baglar[i] = it }
                    if (r != null && boylar[i] === b) tabanlar[i] = r
                    else if (gerekli && r == null) cizilemeyen += i
                    iste()
                    invalidate()
                }
            }
        }
    }

    private fun netGerek() = gorunen().any { olcek > tabanOrani(it) * 1.02 }

    private fun netIste() {
        if (width == 0 || !netGerek()) {
            net = null
            return
        }
        if (net?.let { it.x == x && it.y == y && it.olcek == olcek } == true) return
        val no = ++netSira
        val (nx, ny, no_) = Triple(x, y, olcek)
        val w = width
        val h = height
        class Cizilecek(val i: Int, val yer: RectF, val b: Boy)
        val L = gorunen().filter { it !in cizilemeyen }.map { Cizilecek(it, ekranda(it, RectF(0f, 0f, boylar[it].en.toFloat(), boylar[it].boy.toFloat())), boylar[it]) }
        is_.ekle(PdfIs.NET) {
            if (no != netSira) return@ekle
            val r = try {
                Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).also { b ->
                    val k = Canvas(b)
                    for (s in L) {
                        val kirp = Rect(max(0, floor(s.yer.left).toInt()), max(0, floor(s.yer.top).toInt()), min(w, ceil(s.yer.right).toInt()), min(h, ceil(s.yer.bottom).toInt()))
                        if (kirp.isEmpty) continue
                        k.drawRect(s.yer, Paint().apply { color = Color.WHITE })
                        pdf.ciz(s.i, b, kirp, Matrix().apply {
                            setScale(s.yer.width() / s.b.en, s.yer.height() / s.b.boy)
                            postTranslate(s.yer.left, s.yer.top)
                        })
                    }
                }
            } catch (e: RuntimeException) {
                null
            } catch (e: OutOfMemoryError) {
                null
            }
            if (r != null) post {
                if (no == netSira) {
                    net = Net(r, nx, ny, no_)
                    invalidate()
                }
            }
        }
    }

    // ---------- çizim ----------

    override fun onDraw(k: Canvas) {
        k.drawColor(if (gece) GECE_ZEMIN else T.TUVAL)
        resim.colorFilter = if (gece) GECE else null
        val g = gorunen()
        for (i in g) {
            val r = ekranda(i, RectF(0f, 0f, boylar[i].en.toFloat(), boylar[i].boy.toFloat()))
            boya.color = if (gece) GECE_KAGIT else Color.WHITE
            k.drawRect(r, boya)
            tabanlar[i]?.let { k.drawBitmap(it, null, r, resim) }
        }
        net?.takeIf { netGerek() }?.let { n ->
            val o = olcek / n.olcek
            val l = ((n.x - x) * olcek).toFloat()
            val t = ((n.y - y) * olcek).toFloat()
            if (abs(o - 1) < 1e-6) k.drawBitmap(n.b, l, t, resim) else k.drawBitmap(n.b, null, RectF(l, t, l + (n.b.width * o).toFloat(), t + (n.b.height * o).toFloat()), resim)
        }
        for (i in g) bulunan[i]?.forEachIndexed { n, L ->
            boya.color = if (simdiki?.first == i && simdiki?.second == n) 0x99FF8A1F.toInt() else 0x66FFD52E
            for (b in L) k.drawRect(ekranda(i, b).apply { inset(-dp(1f), -dp(1f)) }, boya)
        }
        secim?.takeIf { it.sayfa in g }?.let { s ->
            boya.color = MAVI and 0xFFFFFF or 0x55000000
            for (b in s.kutular) k.drawRect(ekranda(s.sayfa, b), boya)
            boya.color = MAVI
            for ((p, bas) in listOf(tutamac(s, true) to true, tutamac(s, false) to false)) {
                k.drawCircle(p.x, p.y, dp(10f), boya)
                k.drawRect(if (bas) p.x else p.x - dp(10f), p.y - dp(10f), if (bas) p.x + dp(10f) else p.x, p.y, boya)
            }
        }
        if (hizliGorunur()) hizliCiz(k)
    }

    // ---------- kenardan hızlı kaydırma ----------

    private var hizli = false
    private var oynama = 0L
    private val sonra = Runnable { invalidate() }

    private fun kaydirilabilir() = ust[pdf.sayfa] * olcek > height * 3.0
    private fun hizliGorunur() = kaydirilabilir() && (hizli || SystemClock.uptimeMillis() - oynama < 1500)
    private val ray get() = (height - ustPay - altPay - dp(HIZLI_BOY)).coerceAtLeast(1f)
    private fun hizliUst(): Float {
        val az = -ustPay / olcek
        val cok = ust[pdf.sayfa] - ara + altPay / olcek - gorunenBoy
        return ustPay + ray * ((y - az) / (cok - az)).coerceIn(0.0, 1.0).toFloat()
    }

    private fun hizliCiz(k: Canvas) {
        val t = hizliUst()
        boya.typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.NORMAL)
        boya.textSize = dp(13f)
        val s = "${sayfa + 1}"
        val g = max(dp(44f), boya.measureText(s) + dp(26f))
        boya.color = if (hizli) T.VURGU else T.PANEL
        k.drawRoundRect(width - g, t, width + dp(20f), t + dp(HIZLI_BOY), dp(20f), dp(20f), boya)
        boya.color = if (hizli) T.VURGU_YAZI else T.YAZI
        k.drawText(s, width - g + (g - boya.measureText(s)) / 2, t + dp(HIZLI_BOY) / 2 - (boya.ascent() + boya.descent()) / 2, boya)
    }

    private fun kaydirildi() {
        oynama = SystemClock.uptimeMillis()
        removeCallbacks(sonra)
        postDelayed(sonra, 1550)
        sinirla()
        oynadi()
    }

    // ---------- seçim ----------

    private var tutulan = 0  // 1 baş, 2 son tutamaç
    private var uzunBasili = false  // basılı tutup sürükleyince seçim sözcükten uzar
    private var basilan = PointF()
    private var sabit = PointF()
    private var secSira = 0
    private var secSuruyor = false
    private var secSonraki: (() -> Unit)? = null

    private fun tutamac(s: Secim, bas: Boolean): PointF = (if (bas) s.kutular.first() else s.kutular.last()).let { ekranda(s.sayfa, it) }.let { PointF(if (bas) it.left - dp(10f) else it.right + dp(10f), it.bottom + dp(10f)) }

    fun secimiBirak() {
        secSira++
        secSonraki = null
        if (secim == null) return
        secim = null
        dinleyen.secimDegisti(null)
        invalidate()
    }

    fun sayfayiSec() = secim?.sayfa?.let { i -> sec(i) { pdf.hepsiniSec(i) } }

    /** Parmak sürüklenirken yalnız son istek beklesin. */
    private fun sec(i: Int, f: () -> Secim?) {
        if (secSuruyor) {
            secSonraki = { sec(i, f) }
            return
        }
        secSuruyor = true
        val no = ++secSira
        is_.ekle(PdfIs.EN_ON) {
            val s = try {
                f()
            } catch (e: RuntimeException) {
                null
            }
            post {
                secSuruyor = false
                if (no == secSira && s != null) {
                    if (secim == null) {
                        performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
                        sabit = s.bas
                    }
                    secim = s
                    dinleyen.secimDegisti(s)
                    invalidate()
                }
                secSonraki?.let {
                    secSonraki = null
                    it()
                }
            }
        }
    }

    private fun uzat(ex: Float, ey: Float) {
        val s = secim ?: return
        val p = noktasi(s.sayfa, ex, ey)
        val a = sabit
        sec(s.sayfa) { if (p.y < a.y - 2 || abs(p.y - a.y) <= 2 && p.x < a.x) pdf.sec(s.sayfa, p, a) else pdf.sec(s.sayfa, a, p) }
    }

    // ---------- dokunma ----------

    private val buyut = ScaleGestureDetector(c, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
        override fun onScaleBegin(d: ScaleGestureDetector): Boolean {
            dur()
            return true
        }

        override fun onScale(d: ScaleGestureDetector): Boolean {
            olcekle(olcek * d.scaleFactor, d.focusX, d.focusY)
            return true
        }
    })

    private val hareket = GestureDetector(c, object : GestureDetector.SimpleOnGestureListener() {
        override fun onDown(e: MotionEvent) = true

        override fun onScroll(a: MotionEvent?, b: MotionEvent, dx: Float, dy: Float): Boolean {
            x += dx / olcek
            y += dy / olcek
            kaydirildi()
            return true
        }

        override fun onFling(a: MotionEvent?, b: MotionEvent, vx: Float, vy: Float): Boolean {
            kx = 0
            ky = 0
            kayan.fling(0, 0, -vx.toInt(), -vy.toInt(), -UZAK, UZAK, -UZAK, UZAK)
            postInvalidateOnAnimation()
            return true
        }

        override fun onSingleTapConfirmed(e: MotionEvent): Boolean {
            if (secim != null) {
                secimiBirak()
                return true
            }
            val (i, p) = noktasi(e.x, e.y)
            val pay = (dp(6f) / olcek / kat(i)).toFloat()
            val b = baglar[i]?.firstOrNull { b -> b.kutular.any { RectF(it).apply { inset(-pay, -pay) }.contains(p.x, p.y) } }
            if (b != null) dinleyen.baglanti(b) else {
                performClick()
                dinleyen.dokundu()
            }
            return true
        }

        override fun onDoubleTap(e: MotionEvent): Boolean {
            dur()
            val bas = olcek
            val son = if (olcek > 1.05) 1.0 else 2.5
            canli = ValueAnimator.ofFloat(0f, 1f).apply {
                duration = 220
                addUpdateListener { olcekle(bas + (son - bas) * it.animatedValue as Float, e.x, e.y) }
                start()
            }
            return true
        }

        override fun onLongPress(e: MotionEvent) {
            if (!pdf.yazili || buyut.isInProgress) return
            val (i, p) = noktasi(e.x, e.y)
            secimiBirak()
            uzunBasili = true
            basilan = PointF(e.x, e.y)
            sec(i) { pdf.sec(i, p, p) }
        }
    })

    private fun olcekle(yeni: Double, fx: Float, fy: Float) {
        val o = yeni.coerceIn(1.0, EN_YAKIN)
        x += fx / olcek - fx / o
        y += fy / olcek - fy / o
        olcek = o
        sinirla()
        oynadi()
    }

    private fun dur() {
        kayan.forceFinished(true)
        canli?.cancel()
    }

    override fun computeScroll() {
        if (!kayan.computeScrollOffset()) return
        val ex = x
        val ey = y
        x += (kayan.currX - kx) / olcek
        y += (kayan.currY - ky) / olcek
        val kipirdi = kayan.currX != kx || kayan.currY != ky
        kx = kayan.currX
        ky = kayan.currY
        kaydirildi()
        if (kipirdi && x == ex && y == ey) kayan.forceFinished(true)  // kenara dayandı
        postInvalidateOnAnimation()
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                dur()
                uzunBasili = false
                secim?.let { s ->
                    for (bas in listOf(true, false)) if (tutamac(s, bas).let { hypot(it.x - e.x, it.y - e.y) } < dp(28f)) {
                        tutulan = if (bas) 1 else 2
                        sabit = if (bas) s.son else s.bas
                        return true
                    }
                }
                if (hizliGorunur() && e.x > width - dp(56f) && e.y in hizliUst() - dp(8f)..hizliUst() + dp(HIZLI_BOY + 8f)) {
                    hizli = true
                    performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
                    invalidate()
                    return true
                }
            }
            MotionEvent.ACTION_MOVE -> {
                if (tutulan != 0) {
                    uzat(e.x, e.y - dp(28f))  // parmak tutamacın üstünde, yazı onun da üstünde
                    return true
                }
                if (uzunBasili && hypot(e.x - basilan.x, e.y - basilan.y) > dp(12f)) uzat(e.x, e.y)
                if (hizli) {
                    val az = -ustPay / olcek
                    val cok = ust[pdf.sayfa] - ara + altPay / olcek - gorunenBoy
                    y = az + (cok - az) * ((e.y - ustPay - dp(HIZLI_BOY) / 2) / ray).coerceIn(0f, 1f)
                    kaydirildi()
                    return true
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> if (tutulan != 0 || hizli) {
                tutulan = 0
                hizli = false
                kaydirildi()
                return true
            }
        }
        if (tutulan != 0 || hizli) return true
        buyut.onTouchEvent(e)
        if (!buyut.isInProgress) hareket.onTouchEvent(e)
        return true
    }

    override fun canScrollVertically(yon: Int) = if (yon < 0) y > -ustPay / olcek else y + gorunenBoy < ust[pdf.sayfa] - ara + altPay / olcek

    override fun onInitializeAccessibilityNodeInfo(i: android.view.accessibility.AccessibilityNodeInfo) {
        super.onInitializeAccessibilityNodeInfo(i)
        if (canScrollVertically(1)) i.addAction(android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_FORWARD)
        if (canScrollVertically(-1)) i.addAction(android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction.ACTION_SCROLL_BACKWARD)
    }

    override fun performAccessibilityAction(is_: Int, d: android.os.Bundle?): Boolean {
        val yon = when (is_) {
            android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_FORWARD -> 1
            android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD -> -1
            else -> return super.performAccessibilityAction(is_, d)
        }
        y += yon * (height - ustPay - altPay) * 0.9 / olcek
        kaydirildi()
        return true
    }

    companion object {
        private const val EN_COK_PIKSEL = 4e6
        private const val EN_YAKIN = 8.0
        private const val UZAK = 1 shl 29
        private const val HIZLI_BOY = 40f
        private const val MAVI = 0xFF3E82F7.toInt()
        private const val GECE_ZEMIN = 0xFF0B0C0D.toInt()
        private const val GECE_KAGIT = 0xFF17181A.toInt()

        /** Açık koyu ters döner, renklerin tonu kalır: kırmızı yine kırmızıdır. Siyah beyazın tam ucu değil, göz yormasın. */
        val GECE = run {
            val m = floatArrayOf(-0.574f, 1.430f, 0.144f, 0.426f, 0.430f, 0.144f, 0.426f, 1.430f, -0.856f)
            val o = 0.80f
            val taban = floatArrayOf(23f, 24f, 26f)
            ColorMatrixColorFilter(FloatArray(20) { n ->
                val s = n % 5
                when {
                    n >= 15 -> if (s == 3) 1f else 0f
                    s < 3 -> -o * m[n / 5 * 3 + s]
                    s == 3 -> 0f
                    else -> taban[n / 5] + o * 255
                }
            })
        }
    }
}
