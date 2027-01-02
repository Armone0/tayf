// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.net.Uri
import org.json.JSONException
import org.json.JSONObject
import tayf.cekirdek.Bul
import tayf.cekirdek.Duzlem
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.TasarimDosya
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.maskeResmi
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.security.MessageDigest
import java.util.UUID

/** Telefondaki tasarımlar: her biri kendi klasöründe belgesi, fotoğrafları, maskeleri ve küçük resmi. */
class UmayDepo(private val c: Context) {
    class Kayit(val id: String, val ad: String, val zaman: Long)

    private val kok = File(c.filesDir, "tasarimlar").apply { mkdirs() }
    private fun klasor(id: String) = File(kok, id)
    fun dosya(id: String, ad: String) = File(klasor(id), ad)
    fun kucukResim(id: String) = dosya(id, "kapak.jpg")

    /** En yenisi başta. */
    fun hepsi(): List<Kayit> = kok.listFiles().orEmpty().mapNotNull { bilgi(it.name) }.sortedByDescending { it.zaman }

    fun bilgi(id: String): Kayit? = try {
        JSONObject(dosya(id, "bilgi.json").readText()).let { Kayit(id, it.getString("ad"), it.getLong("zaman")) }
    } catch (e: IOException) {
        null
    } catch (e: JSONException) {
        null
    }

    /** Bozuksa JSONException, yoksa IOException. */
    fun oku(id: String): Belge = TasarimDosya.oku(dosya(id, "belge.json").readText())

    fun yaz(id: String, ad: String, b: Belge) {
        klasor(id).mkdirs()
        tamYaz(dosya(id, "belge.json"), TasarimDosya.yaz(b).toByteArray())
        tamYaz(dosya(id, "bilgi.json"), JSONObject().put("ad", ad).put("zaman", System.currentTimeMillis()).toString().toByteArray())
    }

    fun kucukResimYaz(id: String, b: Bitmap) {
        // Saydam sayfanın küçük resmi siyah çıkmasın
        val y = Bitmap.createBitmap(b.width, b.height, Bitmap.Config.ARGB_8888)
        Canvas(y).run {
            drawColor(Color.WHITE)
            drawBitmap(b, 0f, 0f, null)
        }
        kucukResim(id).outputStream().use { y.compress(Bitmap.CompressFormat.JPEG, 88, it) }
    }

    /** Sırası değişmesin diye zamanı eskisi kalır. */
    fun adYaz(k: Kayit, ad: String) = tamYaz(dosya(k.id, "bilgi.json"), JSONObject().put("ad", ad).put("zaman", k.zaman).toString().toByteArray())

    fun sil(id: String) = klasor(id).deleteRecursively()

    /** Hiçbir adımda kullanılmayan fotoğraf ve maskeleri siler. */
    fun temizle(id: String, kalan: Set<String>) {
        klasor(id).listFiles { f -> (f.name.startsWith(FOTO) || f.name.startsWith(MASKE)) && f.name !in kalan }?.forEach { it.delete() }
    }

    class Foto(val resim: String, val maske: String, val en: Int, val boy: Int)

    /** Seçilen fotoğrafı küçültüp tasarımın klasörüne koyar. Arkası saydamsa saydamlığı maske olur. */
    fun fotoAl(id: String, u: Uri): Foto = fotoYaz(id, Fotograf.coz(c, u, EN_COK))

    fun fotoYaz(id: String, b: Bitmap): Foto {
        var maske = ""
        var r = b
        if (b.hasAlpha()) {
            val s = IntArray(b.width)
            val m = Duzlem(b.width, b.height)
            var saydam = false
            r = Bitmap.createBitmap(b.width, b.height, Bitmap.Config.ARGB_8888)
            for (y in 0 until b.height) {
                b.getPixels(s, 0, b.width, 0, y, b.width, 1)
                for (x in s.indices) {
                    val a = s[x] ushr 24
                    if (a < 255) saydam = true
                    m.v[y * b.width + x] = a / 255f
                    s[x] = if (a == 0) -1 else s[x] or (255 shl 24)
                }
                r.setPixels(s, 0, b.width, 0, y, b.width, 1)
            }
            r.setHasAlpha(false)
            if (saydam) maske = maskeYaz(id, m)
        }
        val t = ByteArrayOutputStream()
        if (!r.compress(Bitmap.CompressFormat.JPEG, 94, t)) throw IOException("resim")
        return Foto(veriYaz(id, FOTO, ".jpg", t.toByteArray()), maske, b.width, b.height)
    }

    /** Maske, 1 görünen yer. */
    fun maskeYaz(id: String, d: Duzlem) = veriYaz(id, MASKE, ".png", Bul.png(d))

    fun maskeOku(id: String, ad: String): Duzlem? = try {
        maskeResmi(dosya(id, ad).readBytes())
    } catch (e: IOException) {
        null
    }

    private fun veriYaz(id: String, bas: String, uzanti: String, v: ByteArray): String {
        val ad = bas + MessageDigest.getInstance("SHA-1").digest(v).take(10).joinToString("") { "%02x".format(it) } + uzanti
        klasor(id).mkdirs()
        val f = dosya(id, ad)
        if (!f.exists()) tamYaz(f, v)
        return ad
    }

    companion object {
        const val EN_COK = 2600  // saklanan fotoğrafın uzun kenarı
        private const val FOTO = "foto-"
        private const val MASKE = "maske-"

        fun yeniId() = UUID.randomUUID().toString()

        /** Yarım dosya bırakmadan yazar. */
        private fun tamYaz(f: File, v: ByteArray) {
            val g = File(f.path + ".tmp")
            g.writeBytes(v)
            if (!g.renameTo(f)) throw IOException(f.path)
        }
    }
}
