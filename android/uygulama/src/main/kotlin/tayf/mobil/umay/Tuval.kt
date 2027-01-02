// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapShader
import android.graphics.BlurMaskFilter
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RectF
import android.graphics.Shader
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.Katman
import tayf.cekirdek.umay.Yasla
import tayf.mobil.ortak.T
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/** Sayfa: dokununca seçer, sürükleyince taşır, iki parmakla büyütüp döndürür. */
@SuppressLint("ViewConstructor")
class Tuval(c: Context, private val d: Dinleyen) : View(c) {
    interface Dinleyen {
        /** Parmak kalktı, belge değişti. */
        fun degisti(b: Belge)
        fun secildi(id: Int)
        /** Seçili olana yeniden dokunuldu (yazı: düzenle, boş çerçeve: fotoğraf seç). */
        fun yenidenDokunuldu(k: Katman)
        /** Fırça kalktı. */
        fun boyandi()
        /** Renge dokunma kipinde, fotoğrafın 0..1 yeri. */
        fun renkSecildi(k: Katman, x: Double, y: Double)
    }

    enum class Kip { SEC, KIRP, FIRCA, RENK }

    var b = Belge(1080, 1080)
        private set
    lateinit var resimler: Resimler
    var secili = 0
        private set
    var kip = Kip.SEC
        set(v) {
            field = v
            invalidate()
        }
    /** Fırça: silsin mi, geri mi getirsin; boyu ekranın dp'si, yumuşaklığı 0..1. */
    var siler = true
        set(v) {
            field = v
            invalidate()
        }
    var fircaBoyu = 36f
    var yumusak = 0.4f

    private var o = 1.0  // ekran pikseli / sayfa pikseli
    private var kx = 0.0
    private var ky = 0.0
    private var sigdir = true
    private val esik = ViewConfiguration.get(c).scaledTouchSlop
    private val b0 = Paint(Paint.ANTI_ALIAS_FLAG)
    private val dama: Shader by lazy {
        val n = dp(8)
        val k = Bitmap.createBitmap(n * 2, n * 2, Bitmap.Config.ARGB_8888)
        Canvas(k).run {
            drawColor(0xFFF2F2F2.toInt())
            val p = Paint().apply { color = 0xFFCFCFCF.toInt() }
            drawRect(0f, 0f, n.toFloat(), n.toFloat(), p)
            drawRect(n.toFloat(), n.toFloat(), n * 2f, n * 2f, p)
        }
        BitmapShader(k, Shader.TileMode.REPEAT, Shader.TileMode.REPEAT)
    }

    fun yaz(yeni: Belge, sec: Int = secili) {
        val boyut = yeni.en != b.en || yeni.boy != b.boy
        b = yeni
        secili = if (yeni.bul(sec)?.gizli == false) sec else 0
        if (boyut) sigdirmaya()
        invalidate()
    }

    fun sec(id: Int) {
        if (id == secili) return
        secili = id
        invalidate()
        d.secildi(id)
    }

    fun sigdirmaya() {
        sigdir = true
        yerlestir()
        invalidate()
    }

    private fun yerlestir() {
        if (width == 0 || !sigdir) return
        val pay = dp(18f)
        o = min((width - 2 * pay) / b.en, (height - 2 * pay - dp(56f)) / b.boy.toFloat()).toDouble().coerceAtLeast(0.01)
        kx = (width - b.en * o) / 2
        ky = max(pay.toDouble(), (height - dp(56f) - b.boy * o) / 2)
    }

    override fun onSizeChanged(w: Int, h: Int, ew: Int, eh: Int) = yerlestir()

    private fun sayfaX(x: Float) = (x - kx) / o
    private fun sayfaY(y: Float) = (y - ky) / o

    // ---------- çizim ----------

    override fun onDraw(t: Canvas) {
        t.save()
        t.translate(kx.toFloat(), ky.toFloat())
        t.scale(o.toFloat(), o.toFloat())
        t.clipRect(0f, 0f, b.en.toFloat(), b.boy.toFloat())
        b0.style = Paint.Style.FILL
        // Yalnız zemini değil, silinen fotoğrafın altını da gösterir
        b0.shader = dama.apply { setLocalMatrix(Matrix().apply { setScale((1 / o).toFloat(), (1 / o).toFloat()) }) }
        t.drawRect(0f, 0f, b.en.toFloat(), b.boy.toFloat(), b0)
        b0.shader = null
        val n = if (b.saydam) t.saveLayer(0f, 0f, b.en.toFloat(), b.boy.toFloat(), null) else t.save()
        Cizer.ciz(t, b, resimler)
        t.restoreToCount(n)
        val k = b.bul(secili)
        if (k != null && kip != Kip.SEC && resimler.maske(k) != null) hayalet(t, k)
        t.restore()
        if (kip == Kip.SEC || kip == Kip.KIRP) {
            cizgiler(t)
            if (k != null) secimCiz(t, k)
        }
        if (fircaX >= 0 && kip == Kip.FIRCA) {
            b0.style = Paint.Style.STROKE
            b0.strokeWidth = dp(1.5f)
            b0.color = Color.WHITE
            b0.setShadowLayer(dp(2f), 0f, 0f, Color.BLACK)
            t.drawCircle(fircaX, fircaY, dp(fircaBoyu) / 2, b0)
            b0.clearShadowLayer()
        }
    }

    /** Silinen yerler soluk görünür ki geri getirilecek yer bulunsun. */
    private fun hayalet(t: Canvas, k: Katman) {
        val bos = object : Kaynaklar by resimler {
            override fun maske(k: Katman): Bitmap? = null
        }
        Cizer.katmanCiz(t, k.copy(opaklik = if (kip == Kip.FIRCA && !siler) 0.4 else 0.18, karisim = "", kontur = 0.0, golge = 0.0), bos)
    }

    private fun cizgiler(t: Canvas) {
        val y = yasla ?: return
        b0.style = Paint.Style.STROKE
        b0.strokeWidth = dp(1f)
        b0.color = 0xFFFF4FA3.toInt()
        y.cx?.let { x -> (kx + x * o).toFloat().let { t.drawLine(it, ky.toFloat(), it, (ky + b.boy * o).toFloat(), b0) } }
        y.cy?.let { z -> (ky + z * o).toFloat().let { t.drawLine(kx.toFloat(), it, (kx + b.en * o).toFloat(), it, b0) } }
    }

    private fun yazdir(k: Katman, sx: Double, sy: Double, disari: Float = 0f): Pair<Float, Float> {
        val (a, c) = Katman.don(k.en * o / 2 * sx, k.boy * o / 2 * sy + disari, k.aci)
        return (kx + k.x * o + a).toFloat() to (ky + k.y * o + c).toFloat()
    }

    private class Tutamac(val sx: Int, val sy: Int, val x: Float, val y: Float)

    /** Köşeler büyütür, kenarlar uzatır, alttaki yuvarlak (0, 2) döndürür. */
    private fun tutamaclar(k: Katman): List<Tutamac> {
        if (k.kilit || kip == Kip.FIRCA || kip == Kip.RENK) return emptyList()
        val en = k.en * o
        val boy = k.boy * o
        val L = mutableListOf(-1 to -1, 1 to -1, 1 to 1, -1 to 1)
        if (b.uyeler(k.id).size == 1) {
            if (boy > dp(64f) || en < dp(40f)) L += listOf(-1 to 0, 1 to 0) else if (k.tur == Katman.YAZI) L += listOf(-1 to 0, 1 to 0)
            if (en > dp(64f) && k.tur != Katman.YAZI) L += listOf(0 to -1, 0 to 1)
        }
        return L.map { (sx, sy) -> yazdir(k, sx.toDouble(), sy.toDouble()).let { (x, y) -> Tutamac(sx, sy, x, y) } } +
            yazdir(k, 0.0, 1.0, dp(30f)).let { (x, y) -> if (y > height - dp(70f)) yazdir(k, 0.0, -1.0, -dp(30f)) else x to y }.let { (x, y) -> Tutamac(0, 2, x, y) }
    }

    private fun secimCiz(t: Canvas, k: Katman) {
        b0.style = Paint.Style.STROKE
        b0.strokeWidth = dp(1.6f)
        b0.color = T.VURGU
        for (u in b.uyeler(k.id)) {
            val q = b.bul(u)!!
            b0.alpha = if (u == k.id) 255 else 110
            val n = listOf(-1.0 to -1.0, 1.0 to -1.0, 1.0 to 1.0, -1.0 to 1.0).map { (sx, sy) -> yazdir(q, sx, sy) }
            for (i in 0..3) t.drawLine(n[i].first, n[i].second, n[(i + 1) % 4].first, n[(i + 1) % 4].second, b0)
        }
        b0.alpha = 255
        for (h in tutamaclar(k)) {
            b0.style = Paint.Style.FILL
            b0.color = if (h.sy == 2) T.VURGU else Color.WHITE
            val uzun = h.sx == 0 || h.sy == 0
            fun sekil(pay: Float) = if (uzun && h.sy != 2) {
                t.save()
                t.rotate(k.aci.toFloat() + if (h.sx == 0) 90f else 0f, h.x, h.y)
                t.drawRoundRect(RectF(h.x - dp(3.5f) - pay, h.y - dp(9f) - pay, h.x + dp(3.5f) + pay, h.y + dp(9f) + pay), dp(6f), dp(6f), b0)
                t.restore()
            } else t.drawCircle(h.x, h.y, dp(7f) + pay, b0)
            val ic = b0.color
            b0.color = if (h.sy == 2) Color.WHITE else T.VURGU
            sekil(dp(1.6f))
            b0.color = ic
            sekil(0f)
        }
    }

    // ---------- dokunma ----------

    private var bas = b
    private var ilk: Katman? = null
    private var tutulan: Tutamac? = null
    private var x0 = 0f
    private var y0 = 0f
    private var oynadi = false
    private var iptal = false
    private var basSecili = 0
    private var yasla: Yasla? = null
    private var fircaX = -1f
    private var fircaY = 0f
    private var ikili: FloatArray? = null  // iki parmağın ilk yeri: orta x, y, uzaklık, açı
    private var gorunum = doubleArrayOf(1.0, 0.0, 0.0)

    private fun ikiParmak(e: MotionEvent): FloatArray {
        val dx = e.getX(1) - e.getX(0)
        val dy = e.getY(1) - e.getY(0)
        return floatArrayOf((e.getX(0) + e.getX(1)) / 2, (e.getY(0) + e.getY(1)) / 2, max(1f, hypot(dx, dy)), Math.toDegrees(atan2(dy, dx).toDouble()).toFloat())
    }

    /** Dokunulan yerdeki en üst katman; küçük olanlara parmak payı verilir. */
    private fun bul(x: Float, y: Float): Katman? {
        val pay = dp(8f) / o
        return b.katmanlar.lastOrNull { !it.gizli && it.icinde(sayfaX(x), sayfaY(y), if (min(it.en, it.boy) * o < dp(44f)) pay else 0.0) }
    }

    @SuppressLint("ClickableViewAccessibility")  // katmanlar listesinden de seçilir
    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> basla(e)
            MotionEvent.ACTION_POINTER_DOWN -> if (e.pointerCount == 2) {
                if (kip == Kip.FIRCA && oynadi) fircaBirak()
                ikili = ikiParmak(e)
                bas = b
                ilk = b.bul(secili)
                gorunum = doubleArrayOf(o, kx, ky)
                tutulan = null
                yasla = null
                fircaX = -1f
                oynadi = true
            }
            MotionEvent.ACTION_MOVE -> ikili?.let { if (e.pointerCount >= 2) ikiyle(e, it) } ?: birle(e)
            MotionEvent.ACTION_POINTER_UP -> iptal = true  // kalan tek parmak bir şey oynatmasın
            MotionEvent.ACTION_UP -> bitir(e)
            MotionEvent.ACTION_CANCEL -> {
                if (kip == Kip.FIRCA && oynadi && ikili == null) d.boyandi() else if (b != bas) b = bas
                sifirla()
            }
        }
        return true
    }

    private fun basla(e: MotionEvent) {
        parent.requestDisallowInterceptTouchEvent(true)
        sifirla()
        x0 = e.x
        y0 = e.y
        bas = b
        basSecili = secili
        gorunum = doubleArrayOf(o, kx, ky)
        val k = b.bul(secili)
        when (kip) {
            Kip.FIRCA -> if (k != null) {
                fircaX = e.x
                fircaY = e.y
                invalidate()
            }
            Kip.SEC -> {
                tutulan = k?.let { q -> tutamaclar(q).map { it to hypot(it.x - e.x, it.y - e.y) }.filter { it.second < dp(22f) }.minByOrNull { it.second }?.first }
                ilk = if (tutulan != null) k else if (k != null && !k.kilit && k.icinde(sayfaX(e.x), sayfaY(e.y), dp(6f) / o)) k else bul(e.x, e.y)
            }
            else -> ilk = k
        }
    }

    private fun birle(e: MotionEvent) {
        if (iptal) return
        val dx = e.x - x0
        val dy = e.y - y0
        if (!oynadi) {
            if (hypot(dx, dy) < esik) return
            oynadi = true
            val k = ilk
            if (kip == Kip.SEC && k != null && !k.kilit && k.id != secili) sec(k.id)
            if (kip == Kip.FIRCA) boya(x0, y0, x0, y0)
        }
        if (kip == Kip.FIRCA) {
            for (i in 0 until e.historySize) {
                boya(fircaX, fircaY, e.getHistoricalX(i), e.getHistoricalY(i))
            }
            return boya(fircaX, fircaY, e.x, e.y)
        }
        val k = ilk
        val h = tutulan
        when {
            kip == Kip.KIRP && k != null -> {
                val f = resimler.foto(k) ?: return
                val (a, c) = Katman.don(dx / o, dy / o, -k.aci)
                b = bas.degistir(k.id) { it.kaydir(f.width.toDouble(), f.height.toDouble(), a, c) }
            }
            kip == Kip.RENK || k == null || k.kilit && h == null -> {  // boş yer ya da kilitli: görünüm kayar
                if (!sigdir) {
                    kx = gorunum[1] + dx
                    ky = gorunum[2] + dy
                }
            }
            h == null -> tasi(k, dx / o, dy / o)
            h.sy == 2 -> dondur(k, e)
            h.sx != 0 && h.sy != 0 -> {
                // Karşı köşe yerinde kalır
                val (ax, ay) = Katman.don(-k.en / 2 * h.sx, -k.boy / 2 * h.sy, k.aci)
                val px = k.x + ax
                val py = k.y + ay
                val ilkU = hypot(k.en, k.boy)
                val (ix, iy) = Katman.don(sayfaX(e.x) - px, sayfaY(e.y) - py, -k.aci)
                val u = (ix * h.sx * k.en + iy * h.sy * k.boy) / ilkU
                val s = max(u / ilkU, 2 * Katman.EN_AZ / ilkU).coerceAtMost(40.0)
                b = bas.degistir(bas.uyeler(k.id)) { it.olcekle(s, px, py) }
            }
            else -> b = bas.degistir(k.id) { Cizer.olc(it.cek(h.sx, h.sy, dx / o, dy / o)).let { y -> if (y.tur == Katman.YAZI) y.copy(y = it.y + (y.boy - it.boy) / 2) else y } }
        }
        invalidate()
    }

    private fun tasi(k: Katman, dx: Double, dy: Double) {
        val u = bas.uyeler(k.id)
        val q = bas.bul(k.id)!!.tasi(dx, dy).kutu()
        val y = bas.yasla(q, u, dp(6f) / o)
        if ((y.cx != null && y.cx != yasla?.cx) || (y.cy != null && y.cy != yasla?.cy)) performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
        yasla = y
        b = bas.degistir(u) { it.tasi(dx + y.dx, dy + y.dy) }
    }

    private fun duzgunAci(a: Double) = Math.rint(a / 45).let { n -> if (abs(a - n * 45) < 3) n * 45 else a }

    private fun dondur(k: Katman, e: MotionEvent) {
        val mx = kx + k.x * o
        val my = ky + k.y * o
        val fark = Math.toDegrees(atan2(e.y - my, e.x - mx) - atan2(y0 - my, x0 - mx))
        val hedef = duzgunAci(Katman.duzAci(k.aci + fark))
        b = bas.degistir(bas.uyeler(k.id)) { it.dondur(hedef - k.aci, k.x, k.y) }
    }

    private fun ikiyle(e: MotionEvent, i: FloatArray) {
        if (iptal) return
        val s = ikiParmak(e)
        val k = ilk
        val buyu = (s[2] / i[2]).toDouble()
        if (kip == Kip.KIRP && k != null) {
            val f = resimler.foto(k) ?: return
            val (a, c) = Katman.don((s[0] - i[0]) / o, (s[1] - i[1]) / o, -k.aci)
            b = bas.degistir(k.id) { it.kaydir(f.width.toDouble(), f.height.toDouble(), a, c, buyu) }
        } else if (kip == Kip.SEC && k != null && !k.kilit) {
            val aci = duzgunAci(Katman.duzAci(k.aci + (s[3] - i[3]))) - k.aci
            b = bas.degistir(bas.uyeler(k.id)) { it.dondur(aci, k.x, k.y).olcekle(buyu.coerceIn(0.02, 50.0), k.x, k.y).tasi((s[0] - i[0]) / o, (s[1] - i[1]) / o) }
        } else {  // sayfayı yakınlaştır
            val yeni = (gorunum[0] * buyu).coerceIn(0.02, 12.0)
            kx = s[0] - (i[0] - gorunum[1]) * yeni / gorunum[0]
            ky = s[1] - (i[1] - gorunum[2]) * yeni / gorunum[0]
            o = yeni
            sigdir = false
        }
        invalidate()
    }

    private fun bitir(e: MotionEvent) {
        if (ikili != null) {
            // Ekrana sığandan küçültülen sayfa yerine oturur
            if (b === bas && !sigdir && b.en * o < width - dp(40f) && b.boy * o < height - dp(90f)) sigdirmaya()
        } else if (!oynadi) {
            dokunuldu(e)
        } else if (kip == Kip.FIRCA) fircaBirak()
        val yeni = b
        val degisti = yeni != bas
        sifirla()
        if (degisti) d.degisti(yeni)
        invalidate()
    }

    private fun dokunuldu(e: MotionEvent) {
        when (kip) {
            Kip.SEC -> {
                if (tutulan != null) return
                val k = bul(e.x, e.y)
                performClick()
                if (k != null && k.id == basSecili) d.yenidenDokunuldu(k) else sec(k?.id ?: 0)
            }
            Kip.FIRCA -> {
                boya(e.x, e.y, e.x, e.y)
                fircaBirak()
            }
            Kip.RENK -> b.bul(secili)?.let { k -> fotodaki(k, e.x, e.y)?.let { (x, y) -> d.renkSecildi(k, x, y) } }
            Kip.KIRP -> Unit
        }
    }

    private fun sifirla() {
        ikili = null
        tutulan = null
        ilk = null
        yasla = null
        oynadi = false
        iptal = false
        fircaX = -1f
        bas = b
    }

    // ---------- fırça ----------

    /** Ekrandaki noktanın fotoğraftaki 0..1 yeri; w, h yalnız oran için. */
    private fun fotodaki(k: Katman, x: Float, y: Float): Pair<Double, Double>? {
        val f = resimler.maske(k) ?: resimler.foto(k) ?: return null
        var (a, c) = k.icteki(sayfaX(x), sayfaY(y))
        if (k.yatay) a = -a
        if (k.dikey) c = -c
        val (s, sol, ust) = k.yerlesim(f.width.toDouble(), f.height.toDouble())
        return (a + k.en / 2 - sol) / s / f.width to (c + k.boy / 2 - ust) / s / f.height
    }

    private val fircaBoyasi = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        color = Color.BLACK
    }

    private fun boya(ax: Float, ay: Float, bx: Float, by: Float) {
        val k = b.bul(secili) ?: return
        val m = resimler.boyanan?.second ?: return
        val p = fotodaki(k, ax, ay) ?: return
        val q = fotodaki(k, bx, by) ?: return
        val kalin = (dp(fircaBoyu) / o / k.yerlesim(m.width.toDouble(), m.height.toDouble()).first).toFloat().coerceAtLeast(1f)
        fircaBoyasi.strokeWidth = kalin * (1 - yumusak * 0.5f)
        fircaBoyasi.maskFilter = if (yumusak > 0.05f && kalin > 3) BlurMaskFilter(kalin * yumusak * 0.3f, BlurMaskFilter.Blur.NORMAL) else null
        fircaBoyasi.xfermode = PorterDuffXfermode(if (siler) PorterDuff.Mode.DST_OUT else PorterDuff.Mode.SRC_OVER)
        Canvas(m).drawLine((p.first * m.width).toFloat(), (p.second * m.height).toFloat(), (q.first * m.width).toFloat() + 0.01f, (q.second * m.height).toFloat(), fircaBoyasi)
        fircaX = bx
        fircaY = by
        oynadi = true
        invalidate()
    }

    private fun fircaBirak() {
        fircaX = -1f
        d.boyandi()
    }

    override fun performClick(): Boolean {
        super.performClick()
        return true
    }

    init {
        contentDescription = c("Tasarım sayfası")
        isFocusable = true
    }

    /** Sayfada, ekranın ortasına denk gelen yer. */
    fun ortadaki() = (sayfaX(width / 2f)).coerceIn(b.en * 0.15, b.en * 0.85) to (sayfaY(height / 2f)).coerceIn(b.boy * 0.15, b.boy * 0.85)
}
