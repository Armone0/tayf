// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapShader
import android.graphics.BlendMode
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import org.json.JSONObject
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.Katman
import tayf.cekirdek.umay.Malzeme
import tayf.cekirdek.umay.Parca
import tayf.cekirdek.umay.Zemin
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.c
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin

/** Tasarımı çizer: ekran, küçük resim ve dışa aktarılan dosya hep buradan geçer. */
object Cizer {
    /** Adları bilgisayardaki Ülgen'le aynı. */
    val KARISIM = linkedMapOf("" to null, "Çarp (koyulaştır)" to BlendMode.MULTIPLY, "Ekran (aç)" to BlendMode.SCREEN, "Kaplama" to BlendMode.OVERLAY, "Yumuşak ışık" to BlendMode.SOFT_LIGHT,
        "Sert ışık" to BlendMode.HARD_LIGHT, "Koyu olan" to BlendMode.DARKEN, "Açık olan" to BlendMode.LIGHTEN, "Renk soldurma" to BlendMode.COLOR_DODGE, "Renk yakma" to BlendMode.COLOR_BURN,
        "Işık ekle" to BlendMode.PLUS, "Fark" to BlendMode.DIFFERENCE, "Dışlama" to BlendMode.EXCLUSION, "Renk" to BlendMode.COLOR, "Parlaklık" to BlendMode.LUMINOSITY)

    val TIPLER = listOf("Montserrat", "Poppins", "Lora", "Playfair Display", "Bebas Neue", "Oswald", "Pacifico", "Caveat")
    private val KALINSIZ = setOf("Bebas Neue", "Pacifico")
    private val tipler = HashMap<String, Typeface>()
    lateinit var malzeme: Malzeme
        private set

    /** Yazı tiplerini ve hazır malzemeyi yükler; ilk kullanımdan önce çağrılır. */
    @Synchronized fun kur(c: Context) {
        if (tipler.isNotEmpty()) return
        for (ad in TIPLER) {
            val d = ad.replace(" ", "")
            tipler[ad] = Typeface.createFromAsset(c.assets, "$d-Regular.ttf")
            if (ad !in KALINSIZ) tipler["$ad|k"] = Typeface.createFromAsset(c.assets, "$d-Bold.ttf")
        }
        tipler["Playfair Display|i"] = Typeface.createFromAsset(c.assets, "PlayfairDisplay-Italic.ttf")
        malzeme = Malzeme(JSONObject(c.assets.open("umay.json").bufferedReader().use { it.readText() }))
    }

    /** Hazır tasarımın bu dildeki belgesi. */
    fun sablon(s: Malzeme.Sablon) = malzeme.kur(s, ::c) { olc(it).boy }

    fun tip(font: String, kalin: Boolean = false, italik: Boolean = false): Typeface =
        (if (kalin) tipler["$font|k"] else if (italik) tipler["$font|i"] else null) ?: tipler[font] ?: tipler.getValue("Montserrat")

    // ---------- yazı ----------

    private fun yaziBoyasi(k: Katman) = TextPaint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply {
        typeface = tip(k.font, k.kalin, k.italik)
        textSize = max(1.0, k.punto).toFloat()
        if (k.italik && (k.kalin || tipler["${k.font}|i"] == null)) textSkewX = -0.2f
        if (k.kalin && k.font in KALINSIZ) isFakeBoldText = true
        letterSpacing = (k.harf / 100).toFloat()
        color = Color.parseColor(k.renk)
    }

    private fun duzen(k: Katman, p: TextPaint): StaticLayout = k.gorunen(Dil.yerel).let { StaticLayout.Builder.obtain(it, 0, it.length, p, max(1, ceil(k.en).toInt())) }
        .setAlignment(when (k.hiza) {
            "sol" -> Layout.Alignment.ALIGN_NORMAL
            "sag" -> Layout.Alignment.ALIGN_OPPOSITE
            else -> Layout.Alignment.ALIGN_CENTER
        }).setIncludePad(false).setLineSpacing(0f, (k.aralik / 100).toFloat()).build()

    /** Yazının kutusunu metnine uydurur. enCok: genişliği elle verilmemiş yazının en çok genişliği. */
    fun olc(k: Katman, enCok: Double = k.en): Katman {
        if (k.tur != Katman.YAZI) return k
        val p = yaziBoyasi(k)
        val en = if (k.sabit) k.en else (k.gorunen(Dil.yerel).split("\n").maxOf { Layout.getDesiredWidth(it, p).toDouble() } + k.punto * 0.15).coerceIn(k.punto * 0.5, max(k.punto, enCok))
        val y = k.copy(en = en)
        return y.copy(boy = max(k.punto * 0.5, duzen(y, p).height.toDouble()))
    }

    private fun yaziCiz(t: Canvas, k: Katman) {
        val p = yaziBoyasi(k)
        if (k.kutuRenk.isNotEmpty()) {
            val pay = (k.punto * 0.22).toFloat()
            val b = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor(k.kutuRenk) }
            golgele(b, k)
            t.drawRoundRect(-pay * 1.6f, -pay, k.en.toFloat() + pay * 1.6f, k.boy.toFloat() + pay, pay * 1.4f, pay * 1.4f, b)
        }
        val d = duzen(k, p)
        val renk = p.color
        if (k.kontur > 0 || k.golge > 0 && k.kutuRenk.isEmpty()) {
            if (k.kontur > 0) {
                p.style = Paint.Style.FILL_AND_STROKE
                p.strokeJoin = Paint.Join.ROUND
                p.strokeWidth = (k.kontur * 2).toFloat()
                p.color = Color.parseColor(k.konturRenk)
            }
            if (k.kutuRenk.isEmpty()) golgele(p, k)
            d.draw(t)
            p.clearShadowLayer()
            p.style = Paint.Style.FILL
            p.color = renk
        }
        d.draw(t)
    }

    // ---------- şekiller ----------

    private fun golgele(p: Paint, k: Katman) {
        if (k.golge <= 0) return
        val (s, y) = golgeOlcu(k)
        p.setShadowLayer(max(0.5, s).toFloat(), 0f, y.toFloat(), Color.parseColor(k.golgeRenk) and 0xFFFFFF or ((60 + 1.3 * k.golge).toInt() shl 24))
    }

    /** Gölgenin bulanıklığı ve aşağı kayması. */
    private fun golgeOlcu(k: Katman) = (k.olcu * 0.0016 * k.golge) to (k.olcu * 0.0007 * k.golge)

    private val yollar = object : LinkedHashMap<String, Path>(64, 0.75f, true) {
        override fun removeEldestEntry(e: MutableMap.MutableEntry<String, Path>?) = size > 400
    }

    /** "M1 2L3 4C..." */
    @Synchronized fun yol(s: String): Path = yollar.getOrPut(s) {
        Path().apply {
            fillType = Path.FillType.EVEN_ODD
            var i = 0
            val n = FloatArray(6)
            while (i < s.length) {
                val harf = s[i++]
                var c = 0
                while (i < s.length && s[i] !in "MLC") {
                    var j = i
                    while (j < s.length && s[j] != ' ' && s[j] !in "MLC") j++
                    if (c < 6) n[c++] = s.substring(i, j).toFloat()
                    i = if (j < s.length && s[j] == ' ') j + 1 else j
                }
                when (harf) {
                    'M' -> {
                        if (!isEmpty) close()
                        moveTo(n[0], n[1])
                    }
                    'L' -> lineTo(n[0], n[1])
                    else -> cubicTo(n[0], n[1], n[2], n[3], n[4], n[5])
                }
            }
            close()
        }
    }

    private fun Katman.parcaYolu(p: Parca) = Path().also { yol(p.yol).transform(Matrix().apply { setScale((en / kw).toFloat(), (boy / kh).toFloat()) }, it) }

    private val FOTO_PARCA = Parca(renk = Parca.FOTO)
    private fun Katman.fotoYolu(p: Parca) = if (p.yol.isEmpty()) Path().apply { addRect(0f, 0f, en.toFloat(), boy.toFloat(), Path.Direction.CW) } else parcaYolu(p)

    private fun parcaYazisi(t: Canvas, k: Katman, p: Parca) {
        val o = k.en / k.kw
        val y = Katman(0, Katman.YAZI, 0.0, 0.0, p.en, 0.0, renk = p.renk, metin = p.metin, font = p.font, punto = p.punto, kalin = p.kalin, harf = p.harf, aralik = 100.0)
        t.save()
        t.scale(o.toFloat(), (k.boy / k.kh).toFloat())
        t.translate(p.x.toFloat(), p.y.toFloat())
        duzen(y, yaziBoyasi(y)).draw(t)
        t.restore()
    }

    private fun ogeCiz(t: Canvas, k: Katman, r: Kaynaklar) {
        val foto = k.tur == Katman.FOTO
        val L = k.parcalar.ifEmpty { listOf(FOTO_PARCA) }
        val b = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        val m = if (foto) r.maske(k) else null
        // Altına kenarı ve gölgesi: maskeli fotoğrafta silueti, ötekilerde çizgileri izler
        if (m != null) maskeAlti(t, k, m, r)
        else if (k.kontur > 0 || k.golge > 0) {
            b.color = Color.parseColor(if (k.kontur > 0) k.konturRenk else k.golgeRenk)
            b.strokeJoin = Paint.Join.ROUND
            val butun = L.filter { it.metin.isEmpty() }.let { P -> P.singleOrNull()?.let { k.fotoYolu(it) } ?: Path().apply { for (p in P) addPath(k.fotoYolu(p)) } }
            if (k.kontur > 0) {
                b.style = Paint.Style.FILL_AND_STROKE
                b.strokeWidth = (k.kontur * 2).toFloat()
            }
            golgele(b, k)
            t.drawPath(butun, b)
            b.clearShadowLayer()
            b.style = Paint.Style.FILL
        }
        for (p in L) when {
            p.metin.isNotEmpty() -> parcaYazisi(t, k, p)
            p.renk == Parca.FOTO -> fotoCiz(t, k, k.fotoYolu(p), m, r)
            p.renk == Parca.YOK -> Unit
            else -> {
                b.color = Color.parseColor(p.renk.ifEmpty { k.renk })
                t.drawPath(k.parcaYolu(p), b)
            }
        }
    }

    private fun yerMatrisi(k: Katman, w: Int, h: Int) = k.yerlesim(w.toDouble(), h.toDouble()).let { (o, x, y) ->
        Matrix().apply {
            setScale(o.toFloat(), o.toFloat())
            postTranslate(x.toFloat(), y.toFloat())
        }
    }

    private fun fotoCiz(t: Canvas, k: Katman, yol: Path, m: Bitmap?, r: Kaynaklar) {
        val f = r.foto(k)
        val b = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG or Paint.DITHER_FLAG)
        if (f == null) b.color = 0x33888888 else b.shader = BitmapShader(f, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP).apply { setLocalMatrix(yerMatrisi(k, f.width, f.height)) }
        if (m == null) return t.drawPath(yol, b)
        val n = t.saveLayer(-1f, -1f, k.en.toFloat() + 1, k.boy.toFloat() + 1, null)
        t.drawPath(yol, b)
        // ALPHA_8 drawBitmap'le çizilince DST_IN'de işe yaramaz (Skia onu kapsama sayar), gölgelendirici olarak yarar
        t.drawRect(-1f, -1f, k.en.toFloat() + 1, k.boy.toFloat() + 1, Paint(Paint.FILTER_BITMAP_FLAG).apply {
            shader = BitmapShader(m, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP).apply { setLocalMatrix(yerMatrisi(k, m.width, m.height)) }
            blendMode = BlendMode.DST_IN
        })
        t.restoreToCount(n)
    }

    private fun maskeAlti(t: Canvas, k: Katman, m: Bitmap, r: Kaynaklar) {
        val o = k.yerlesim(m.width.toDouble(), m.height.toDouble()).first
        fun bas(renk: Int, kalin: Double, bulanik: Double, asagi: Double) {
            val (s, pay) = r.siluet(k, kalin / o, bulanik / o) ?: return
            t.drawBitmap(s, yerMatrisi(k, m.width, m.height).apply {
                preTranslate(-pay.toFloat(), -pay.toFloat())
                postTranslate(0f, asagi.toFloat())
            }, Paint(Paint.FILTER_BITMAP_FLAG).apply { color = renk })
        }
        if (k.golge > 0) golgeOlcu(k).let { (s, y) -> bas(Color.parseColor(k.golgeRenk) and 0xFFFFFF or ((60 + 1.3 * k.golge).toInt() shl 24), k.kontur, max(0.5 * o, s * 0.6), y) }
        if (k.kontur > 0) bas(Color.parseColor(k.konturRenk), k.kontur, 0.0, 0.0)
    }

    // ---------- sayfa ----------

    private fun zeminCiz(t: Canvas, z: Zemin, en: Float, boy: Float) {
        if (z.renk.isEmpty()) return
        val b = Paint(Paint.ANTI_ALIAS_FLAG or Paint.DITHER_FLAG)
        if (z.renk2.isEmpty()) b.color = Color.parseColor(z.renk) else {
            val a = z.aci * PI / 180
            val x = (cos(a) * (abs(cos(a)) * en + abs(sin(a)) * boy) / 2).toFloat()
            val y = (sin(a) * (abs(cos(a)) * en + abs(sin(a)) * boy) / 2).toFloat()
            b.shader = LinearGradient(en / 2 - x, boy / 2 - y, en / 2 + x, boy / 2 + y, Color.parseColor(z.renk), Color.parseColor(z.renk2), Shader.TileMode.CLAMP)
        }
        t.drawRect(0f, 0f, en, boy, b)
    }

    fun katmanCiz(t: Canvas, k: Katman, r: Kaynaklar) {
        if (k.gizli) return
        val n = t.save()
        t.translate(k.x.toFloat(), k.y.toFloat())
        t.rotate(k.aci.toFloat())
        t.scale(if (k.yatay) -1f else 1f, if (k.dikey) -1f else 1f)
        t.translate((-k.en / 2).toFloat(), (-k.boy / 2).toFloat())
        val mod = KARISIM[k.karisim]
        if (k.opaklik < 1 || mod != null) {
            val pay = (k.kontur * 2 + (if (k.golge > 0) k.olcu * 0.6 else 0.0) + k.punto + 2).toFloat()
            t.saveLayer(-pay, -pay, k.en.toFloat() + pay, k.boy.toFloat() + pay, Paint().apply {
                alpha = (k.opaklik * 255).toInt().coerceIn(0, 255)
                if (mod != null) blendMode = mod
            })
        }
        if (k.tur == Katman.YAZI) yaziCiz(t, k) else ogeCiz(t, k, r)
        t.restoreToCount(n)
    }

    /** Sayfanın kendi pikselinde çizer; karışım yalnız sayfanın içiyle olsun diye çağıran bir katman açar. */
    fun ciz(t: Canvas, b: Belge, r: Kaynaklar) {
        zeminCiz(t, b.zemin, b.en.toFloat(), b.boy.toFloat())
        for (k in b.katmanlar) katmanCiz(t, k, r)
    }

    fun resme(b: Belge, r: Kaynaklar, uzun: Int): Bitmap {
        val o = uzun.toDouble() / max(b.en, b.boy)
        val s = Bitmap.createBitmap(max(1, Math.round(b.en * o).toInt()), max(1, Math.round(b.boy * o).toInt()), Bitmap.Config.ARGB_8888)
        ciz(Canvas(s).apply { scale(s.width.toFloat() / b.en, s.height.toFloat() / b.boy) }, b, r)
        return s
    }

    /** Öğenin listedeki küçük resmi. */
    fun ogeResmi(t: Canvas, o: Malzeme.Oge, alan: RectF, renk: String) {
        val k = malzeme.katman(o, alan.centerX().toDouble(), alan.centerY().toDouble(), alan.width().toDouble(), renk, ::c)
        katmanCiz(t, k, BOS)
    }

    /** Yalnız örnek manzaraları bilir: hazır tasarımların ve öğelerin küçük resimleri. */
    val BOS = object : Kaynaklar {
        override fun foto(k: Katman) = Resimler.ornek(k.ornek, k.en >= k.boy)
        override fun maske(k: Katman): Bitmap? = null
        override fun siluet(k: Katman, r: Double, s: Double): Pair<Bitmap, Int>? = null
    }
}
