// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import org.json.JSONException
import org.json.JSONObject
import tayf.cekirdek.Oneri
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Çerçeve ve filigran; masaüstündeki SUS ile aynı alanlar. */
data class Sus(
    val cerceve: String = "yok", val kenar: Int = 5, val renk: Int = -1, val filigran: String = "yok", val yazi: String = "", val yer: String = "sag alt",
    val boy: Int = 20, val saydam: Int = 70,
) {
    val bos get() = cerceve == "yok" && (filigran == "yok" || filigran == "yazi" && yazi.isBlank())

    /** Fotoğrafa filigran basar, çevresine çerçeve ekler. b'nin yerine geçen resmi döndürür; b kullanılmaz olabilir. */
    fun uygula(b: Bitmap, logo: Bitmap?): Bitmap {
        val (w, h) = Oneri.cerceveBoyu(b.width, b.height, cerceve, kenar)
        val s = if (w == b.width && h == b.height && b.isMutable) b else Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).apply { setHasAlpha(false) }
        val k = Canvas(s)
        val x = (w - b.width) / 2
        val y = (h - b.height) / 2
        if (s !== b) {
            k.drawColor(renk)
            k.drawBitmap(b, x.toFloat(), y.toFloat(), null)
        }
        k.translate(x.toFloat(), y.toFloat())
        filigranCiz(k, b.width, b.height, logo)
        return s
    }

    private fun filigranCiz(k: Canvas, w: Int, h: Int, logo: Bitmap?) {
        val kisa = min(w, h)
        val boya = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        val rw: Float
        val rh: Float
        val ciz: () -> Unit
        if (filigran == "yazi" && yazi.isNotBlank()) {
            val px = max(6f, Math.round(kisa * boy / 100f * 0.3f).toFloat())
            val sinir = Rect()
            boya.typeface = Typeface.DEFAULT_BOLD
            boya.textSize = px
            boya.getTextBounds(yazi, 0, yazi.length, sinir)
            val pay = px / 3 + 1
            rw = sinir.width() + 2 * pay
            rh = sinir.height() + 2 * pay
            boya.color = -1
            boya.setShadowLayer(px / 6, 0f, 0f, 0xC0000000.toInt())  // beyaz yazı açık zeminde de okunsun
            ciz = { k.drawText(yazi, pay - sinir.left, pay - sinir.top, boya) }
        } else if (filigran == "logo" && logo != null) {
            rw = kisa * boy / 100f
            rh = rw * logo.height / logo.width
            ciz = { k.drawBitmap(logo, null, RectF(0f, 0f, rw, rh), boya) }
        } else return
        val sigdir = min(1f, min(w * 0.94f / rw, h * 0.94f / rh))
        val en = rw * sigdir
        val yuk = rh * sigdir
        val bosluk = Math.round(kisa * 0.03f)
        val y = if (yer == "orta") (h - yuk) / 2 else if ("alt" in yer) h - yuk - bosluk else bosluk.toFloat()
        val x = if (yer == "orta") (w - en) / 2 else if ("sag" in yer) w - en - bosluk else bosluk.toFloat()
        val n = k.saveLayerAlpha(0f, 0f, w.toFloat(), h.toFloat(), saydam * 255 / 100)
        k.translate(max(0f, x), max(0f, y))
        k.scale(sigdir, sigdir)
        ciz()
        k.restoreToCount(n)
    }

    companion object {
        val CERCEVELER = listOf("yok", "kenar", "1:1", "4:5", "9:16")
        val YERLER = listOf("sag alt", "sol alt", "sag ust", "sol ust", "orta")

        fun logoDosyasi(c: Context) = File(c.filesDir, "logo.png")
        fun logo(c: Context): Bitmap? = logoDosyasi(c).takeIf { it.exists() }?.let { BitmapFactory.decodeFile(it.path) }
    }
}

/** Kaydedilecek dosya nasıl olsun. Seçimler hatırlanır. */
data class Cikti(
    /** Uzun kenar, çerçeve dahil; 0 ise kendi boyu. */
    val uzun: Int = 0, val bicim: String = "jpg", val kalite: Int = 92,
    /** JPEG ve WebP en çok kaç bayt olsun; 0 ise sınırsız. */
    val enCok: Int = 0,
    /** "", "ekran" ya da "baski" */
    val keskin: String = "",
    val bilgi: Boolean = true, val yazar: String = "", val telif: String = "", val sus: Sus = Sus(),
) {
    val tur get() = when (bicim) {
        "png" -> "image/png"
        "webp" -> "image/webp"
        else -> "image/jpeg"
    }

    fun sakla(c: Context) = c.tercih().edit().putString("cikti", JSONObject().put("uzun", uzun).put("bicim", bicim).put("kalite", kalite).put("en_cok", enCok).put("keskin", keskin)
        .put("bilgi", bilgi).put("yazar", yazar).put("telif", telif).put("cerceve", sus.cerceve).put("kenar", sus.kenar).put("renk", sus.renk).put("filigran", sus.filigran)
        .put("yazi", sus.yazi).put("yer", sus.yer).put("boy", sus.boy).put("saydam", sus.saydam).toString()).apply()

    /** Sıkıştırılmış dosya. Sınır varsa ona sığan en yüksek kalite; en düşüğü de sığmazsa resim küçülür. */
    fun sikistir(b: Bitmap): ByteArray {
        if (bicim == "webp" && max(b.width, b.height) > 16383) throw IOException("webp boyu")
        @Suppress("DEPRECATION")
        val f = when (bicim) {
            "png" -> Bitmap.CompressFormat.PNG
            "webp" -> Bitmap.CompressFormat.WEBP
            else -> Bitmap.CompressFormat.JPEG
        }
        var r = b
        fun yaz(k: Int) = ByteArrayOutputStream().also { if (!r.compress(f, k, it)) throw IOException("sıkıştırma") }.toByteArray()
        val sinir = if (enCok > 0 && bicim != "png") enCok - 8000 else Int.MAX_VALUE  // çekim bilgisine pay
        while (true) {
            var son: ByteArray? = yaz(kalite)
            if (son!!.size <= sinir) return son
            son = null
            var az = 40
            var cok = kalite - 1
            while (az <= cok) {
                val k = (az + cok) / 2
                val v = yaz(k)
                if (v.size <= sinir) {
                    son = v
                    az = k + 1
                } else cok = k - 1
            }
            if (son != null) return son
            if (max(r.width, r.height) < 200) throw IOException("sığmadı")
            r = Bitmap.createScaledBitmap(r, max(1, (r.width * 0.8).roundToInt()), max(1, (r.height * 0.8).roundToInt()), true)
        }
    }

    companion object {
        fun oku(c: Context): Cikti {
            val d = try {
                JSONObject(c.tercih().getString("cikti", null) ?: "{}")
            } catch (e: JSONException) {
                JSONObject()
            }
            val i = Cikti()
            val s = i.sus
            return Cikti(
                d.optInt("uzun"), d.optString("bicim", i.bicim), d.optInt("kalite", i.kalite).coerceIn(50, 100), d.optInt("en_cok"), d.optString("keskin"),
                d.optBoolean("bilgi", true), d.optString("yazar"), d.optString("telif"),
                Sus(d.optString("cerceve", s.cerceve), d.optInt("kenar", s.kenar), d.optInt("renk", s.renk), d.optString("filigran", s.filigran), d.optString("yazi"),
                    d.optString("yer", s.yer), d.optInt("boy", s.boy), d.optInt("saydam", s.saydam)),
            )
        }
    }
}
