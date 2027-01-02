// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import android.os.Handler
import android.os.Looper
import android.util.LruCache
import tayf.cekirdek.tahta.Kutu
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.Resim
import tayf.cekirdek.tahta.SEKILLER
import tayf.cekirdek.tahta.Vurus
import tayf.cekirdek.tahta.cizim
import tayf.cekirdek.tahta.kapsam
import tayf.cekirdek.tahta.yaziRengi
import tayf.cekirdek.tahta.yolOrtasi
import java.util.concurrent.Executors
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Yazının satırları ve ölçüsü. Karşılığı masaüstündeki tahtaciz.py'de _satirlar ve yazi_yolu. */
object Yazi {
    private class Tip(val dosya: String, val ust: Float, val boy: Float)  // ölçüler 100 piksellik yazının, Qt'nin verdiği gibi

    private val TIPLER = mapOf("el" to Tip("Caveat-Regular.ttf", 96f, 126f), "duz" to Tip("Poppins-Regular.ttf", 105f, 140f), "kitap" to Tip("Lora-Regular.ttf", 101f, 129f))
    private val kalemler = HashMap<String, Paint>()

    fun kur(c: Context) {
        for ((ad, t) in TIPLER) kalemler.getOrPut(ad) {
            Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG or Paint.LINEAR_TEXT_FLAG).apply {
                typeface = Typeface.createFromAsset(c.assets, t.dosya)
                textSize = 100f
                hinting = Paint.HINTING_OFF
            }
        }
    }

    class Duzen(val satirlar: List<String>, val x: FloatArray, val w: Double, val h: Double, private val tip: String, private val boy: Double) {
        val kat get() = (boy / 100).toFloat()

        /** Satırların çevresi, 100 piksellik yazıyla; kat ile küçülür. */
        fun yollar(): List<Path> {
            val t = TIPLER.getValue(tip)
            return satirlar.mapIndexed { i, s -> Path().also { kalemler.getValue(tip).getTextPath(s, 0, s.length, x[i], t.ust + i * t.boy, it) } }
        }

        fun ciz(k: Canvas, renk: Int) {
            val p = Paint(kalemler.getValue(tip))
            p.color = renk
            val t = TIPLER.getValue(tip)
            k.save()
            k.scale(kat, kat)
            for ((i, s) in satirlar.withIndex()) k.drawText(s, x[i], t.ust + i * t.boy, p)
            k.restore()
        }
    }

    /** en: satırın sığacağı genişlik, 0 ise satır kendiliğinden bölünmez. */
    fun duzen(metin: String, tip: String, boy: Double, hiza: String, en: Double): Duzen {
        val p = kalemler.getValue(tip)
        val k = boy / 100
        fun olc(s: String) = p.measureText(s) * k
        val L = ArrayList<String>()
        for (s in metin.split("\n")) {
            var satir = ""
            for ((i, parca) in (if (en > 0) s.split(" ") else listOf(s)).withIndex()) {
                var kelime = parca
                var aday = if (i > 0) "$satir $kelime" else kelime
                if (en > 0 && olc(aday) > en) {
                    if (satir.isNotEmpty()) L += satir
                    while (kelime.length > 1 && olc(kelime) > en) {  // satıra sığmayan tek kelime
                        var n = max(1, p.breakText(kelime, true, (en / k).toFloat(), null))
                        if (n < kelime.length && Character.isLowSurrogate(kelime[n])) n += if (n > 1) -1 else 1
                        if (n >= kelime.length) break
                        L += kelime.substring(0, n)
                        kelime = kelime.substring(n)
                    }
                    aday = kelime
                }
                satir = aday
            }
            L += satir
        }
        val enler = L.map { p.measureText(it) }
        val w = enler.max()
        val x = FloatArray(L.size) { when (hiza) { "sol" -> 0f; "orta" -> (w - enler[it]) / 2; else -> w - enler[it] } }
        return Duzen(L, x, max(w * k, 1.0), L.size * TIPLER.getValue(tip).boy * k, tip, boy)
    }
}

private val ORAN = mapOf("kutu" to 1.0, "elips" to 0.72, "baklava" to 0.52)  // yazının sığdığı iç kutunun şekle oranı

private fun satirEni(o: Oge) = when {
    o.tur == "yazi" || o.tur == "cerceve" -> o.sarma
    o.tur in SEKILLER -> max(o.w * ORAN.getValue(o.tur) - 16, 12.0)
    o.kapali -> max(o.w * 0.75 - 16, 12.0)
    else -> 260.0
}

/** Yazı öğesinin kutusunu yazısına eşitler; şekli, yazısı taşıyorsa aşağı uzatır. */
fun sigdir(o: Oge): Oge {
    if (o.tur == "yazi") {
        val d = Yazi.duzen(o.metin, o.tip, o.boy, o.hiza, o.sarma)
        val w = if (o.sarma > 0) o.sarma else d.w
        return o.copy(x = when (o.hiza) { "sol" -> o.x; "orta" -> o.x + (o.w - w) / 2; else -> o.x + o.w - w }, w = w, h = d.h)
    }
    if (o.metin.isEmpty() || o.tur !in SEKILLER) return o
    return o.copy(h = max(o.h, Yazi.duzen(o.metin, o.tip, o.boy, o.hiza, satirEni(o)).h / ORAN.getValue(o.tur) + 16))
}

/** Tahtadaki resimler, açılmış. Ekranda arka planda açılır, hazir() ekranı yeniler. */
object Resimler {
    private val acik = object : LruCache<Resim, Bitmap>(192 * 1024) {
        override fun sizeOf(r: Resim, b: Bitmap) = b.byteCount / 1024
    }
    private val bekleyen = HashSet<Resim>()
    private val is_ = Executors.newSingleThreadExecutor { Thread(it).apply { isDaemon = true } }
    private val ekran = Handler(Looper.getMainLooper())

    fun simdi(r: Resim): Bitmap? = acik[r] ?: ac(r)?.also { acik.put(r, it) }

    fun al(r: Resim, hazir: () -> Unit): Bitmap? {
        acik[r]?.let { return it }
        if (bekleyen.add(r)) is_.execute {
            val b = ac(r)
            ekran.post {
                if (b != null) {  // açılamayan resim hep gri kalır, yeniden denenmez
                    acik.put(r, b)
                    bekleyen -= r
                }
                hazir()
            }
        }
        return null
    }

    private fun ac(r: Resim): Bitmap? {
        val s = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(r.veri, 0, r.veri.size, s)
        if (s.outWidth <= 0) return null
        s.inJustDecodeBounds = false
        s.inSampleSize = 1
        while (max(s.outWidth, s.outHeight) / s.inSampleSize > 4096) s.inSampleSize *= 2
        return BitmapFactory.decodeByteArray(r.veri, 0, r.veri.size, s)
    }
}

/** Öğeyi çizer; ekran, küçük resim ve PNG aynı yoldan geçer. Karşılığı masaüstündeki tahtaciz.oge_ciz. */
class Cizer(private val resim: (Resim) -> Bitmap?) {
    private class Parca(val yol: Path, v: Vurus) {
        val kalem = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.parseColor(v.renk)
            if (v.kalinlik > 0) {
                style = Paint.Style.STROKE
                strokeWidth = v.kalinlik.toFloat()
                strokeCap = Paint.Cap.ROUND
                strokeJoin = Paint.Join.ROUND
                v.kesik?.let { k -> pathEffect = DashPathEffect(FloatArray(2) { (k[it] * v.kalinlik).toFloat() }, 0f) }
            }
        }
    }

    private class Hazir(val parcalar: List<Parca>, val yazi: Yazi.Duzen?, val yaziYeri: RectF?)

    private fun hazirla(o: Oge): Hazir {
        (o.hazir as? Hazir)?.let { return it }
        val parcalar = cizim(o).map { v -> Parca(yol(v), v) }
        var d: Yazi.Duzen? = null
        var yer: RectF? = null
        if (o.metin.isNotEmpty() && o.tur != "resim") {
            val en = satirEni(o)
            d = Yazi.duzen(o.metin, o.tip, o.boy, o.hiza, en)
            val (w, h) = d.w to d.h
            val (x, y) = when {
                o.tur == "yazi" -> (if (o.sarma <= 0 || o.hiza == "sol") 0.0 else if (o.hiza == "orta") (o.w - w) / 2 else o.w - w) to 0.0
                o.tur == "cerceve" -> 2.0 to -h - 2
                o.cizgiMi -> yolOrtasi(o).let { it.x - w / 2 to it.y - h / 2 }
                else -> {
                    val pay = max(0.0, (o.h * (ORAN[o.tur] ?: 0.75) - 16 - h) / 2)
                    when (o.hiza) { "sol" -> (o.w - en) / 2; "orta" -> (o.w - w) / 2; else -> (o.w + en) / 2 - w } to
                        (o.h - h) / 2 + when (o.dikey) { "ust" -> -pay; "alt" -> pay; else -> 0.0 }
                }
            }
            yer = RectF(x.toFloat(), y.toFloat(), (x + w).toFloat(), (y + h).toFloat())
        }
        return Hazir(parcalar, d, yer).also { o.hazir = it }
    }

    /** Öğenin yazısı ve öğenin köşesine göre yeri. */
    fun yazisi(o: Oge) = hazirla(o).let { it.yazi to it.yaziYeri }

    private fun yol(v: Vurus) = Path().apply {
        val s = v.yol.sayi
        var i = 0
        fun n() = s[i++].toFloat()
        for (k in v.yol.komut) when (k) {
            'M' -> moveTo(n(), n())
            'L' -> lineTo(n(), n())
            else -> cubicTo(n(), n(), n(), n(), n(), n())
        }
    }

    private fun saydam(renk: Int, opaklik: Double) = (renk and 0xFFFFFF) or ((Color.alpha(renk) * opaklik).roundToInt() shl 24)

    fun ciz(k: Canvas, o: Oge) {
        val h = hazirla(o)
        k.save()
        k.translate((o.x + o.w / 2).toFloat(), (o.y + o.h / 2).toFloat())
        if (o.aci != 0.0) k.rotate(o.aci.toFloat())
        k.translate(-(o.w / 2).toFloat(), -(o.h / 2).toFloat())
        if (o.tur == "resim") {
            val hedef = RectF(0f, 0f, o.w.toFloat(), o.h.toFloat())
            val b = o.resim?.let(resim)
            val p = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
            if (b == null) {
                p.color = saydam(0xFFC9C9C9.toInt(), o.opaklik)
                k.drawRect(hedef, p)
            } else {
                p.alpha = (255 * o.opaklik).roundToInt()
                k.drawBitmap(b, o.kirp?.let { Rect((it.x0 * b.width).roundToInt(), (it.y0 * b.height).roundToInt(), (it.x1 * b.width).roundToInt(), (it.y1 * b.height).roundToInt()) }, hedef, p)
            }
        }
        val altindan = h.yazi != null && o.cizgiMi
        if (altindan) {  // çizgi, yazısının altından geçmez
            k.save()
            h.yaziYeri!!.let { k.clipOutRect(it.left - 6, it.top - 2, it.right + 6, it.bottom + 2) }
        }
        for (p in h.parcalar) {
            val renk = p.kalem.color
            p.kalem.color = saydam(renk, o.opaklik)
            k.drawPath(p.yol, p.kalem)
            p.kalem.color = renk
        }
        if (altindan) k.restore()
        if (h.yazi != null) {
            k.translate(h.yaziYeri!!.left, h.yaziYeri.top)
            h.yazi.ciz(k, saydam(Color.parseColor(yaziRengi(o)), o.opaklik))
        }
        k.restore()
    }

    companion object {
        private const val KENAR = 24.0  // kaydedilen resimde çizimin çevresindeki boşluk

        /** Öğelerin ekranda kapladığı en geniş alan; görünmeyeni çizmemek için. */
        fun boyali(o: Oge): RectF {
            val k = tayf.cekirdek.tahta.kutusu(o)
            val p = (30 + o.kalinlik + (if (o.metin.isNotEmpty() && o.cizgiMi) 260 else 0) + (if (o.tur == "cerceve") o.boy * 2 else 0.0)).toFloat()
            return RectF(k.x0.toFloat() - p, k.y0.toFloat() - p, k.x1.toFloat() + p, k.y1.toFloat() + p)
        }

        /** Öğelerin dışa aktarılan alanı, çevresindeki boşlukla. */
        fun alan(ogeler: List<Oge>): Kutu {
            val s = kapsam(ogeler)!!
            val p = KENAR + ogeler.maxOf { it.kalinlik } + (ogeler.filter { it.tur == "cerceve" }.maxOfOrNull { it.boy * 1.4 } ?: 0.0)
            return Kutu(s.x0 - p, s.y0 - p, s.x1 + p, s.y1 + p)
        }

        /** Tek resim olarak. kat: bir birimin piksel karşılığı; uzun kenar enCok'u geçecekse küçülür. zemin null ise arkası saydam. alan verilirse yalnız orası. */
        fun resme(ogeler: List<Oge>, zemin: String?, kat: Double, enCok: Int, alan: Kutu? = null): Bitmap {
            val s = alan ?: alan(ogeler)
            val w = s.x1 - s.x0
            val h = s.y1 - s.y0
            val n = min(kat, enCok / max(w, h))
            val b = Bitmap.createBitmap(max(1, (w * n).roundToInt()), max(1, (h * n).roundToInt()), Bitmap.Config.ARGB_8888)
            val k = Canvas(b)
            if (zemin != null) k.drawColor(Color.parseColor(zemin))
            k.scale(n.toFloat(), n.toFloat())
            k.translate(-s.x0.toFloat(), -s.y0.toFloat())
            val c = Cizer(Resimler::simdi)
            for (o in ogeler) c.ciz(k, o)
            return b
        }
    }
}
