// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.bitig

import android.content.Context
import android.graphics.Bitmap
import android.net.Uri
import org.json.JSONException
import org.json.JSONObject
import tayf.mobil.ortak.Gelen
import tayf.mobil.ortak.dosyaAdi
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/**
 * Açılan PDF'lerin kopyası ve kalınan yer. Kopya gerekir: gönderen uygulamanın izni ekran kapanınca biter.
 * Kimlik dosyanın içeriğidir; aynı PDF başka yerden açılsa da kaldığı yerden sürer.
 */
class PdfDepo(private val c: Context) {
    class Kayit(val id: String, val ad: String, val zaman: Long, val sayfa: Int = 0, /** Sayfanın ne kadarı yukarıda kaldı, 0..1 */ val oran: Float = 0f)
    class PdfDegil : IOException()

    private val klasor = File(c.noBackupFilesDir, "pdf").apply { mkdirs() }  // yedeğe girmez: büyük dosyalar Ayzıt'ın yedeğini de düşürürdü
    fun dosya(id: String) = File(klasor, "$id.pdf")
    fun kucukResim(id: String) = File(klasor, "$id.jpg")
    private fun bilgiDosyasi(id: String) = File(klasor, "$id.json")

    /** En yenisi başta. */
    fun hepsi(): List<Kayit> = klasor.listFiles { f -> f.name.endsWith(".pdf") }.orEmpty().mapNotNull { bilgi(it.name.removeSuffix(".pdf")) }.sortedByDescending { it.zaman }

    fun bilgi(id: String): Kayit? = if (!id.matches(KIMLIK)) null else try {
        JSONObject(bilgiDosyasi(id).readText()).let { Kayit(id, it.getString("ad"), it.getLong("zaman"), it.optInt("sayfa"), it.optDouble("oran", 0.0).toFloat()) }
    } catch (e: IOException) {
        null
    } catch (e: JSONException) {
        null
    }

    fun yaz(k: Kayit) {
        val g = File(klasor, "${k.id}.tmp")
        g.writeText(JSONObject().put("ad", k.ad).put("zaman", k.zaman).put("sayfa", k.sayfa).put("oran", k.oran.toDouble()).toString())
        if (!g.renameTo(bilgiDosyasi(k.id))) throw IOException(k.id)
    }

    fun kucukResimYaz(id: String, b: Bitmap) = kucukResim(id).outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 88, it) }

    /** Dışarıdan gelen PDF'i kopyalar; daha önce açıldıysa kaldığı yerle döner. */
    fun gelen(u: Uri): Kayit {
        klasor.listFiles { f -> f.name.startsWith(YARIM) }?.forEach { it.delete() }  // kopyalanırken kapanmış olanlar
        val g = File.createTempFile(YARIM, null, klasor)
        try {
            val ozet = MessageDigest.getInstance("SHA-256")
            (c.contentResolver.openInputStream(u) ?: throw IOException(u.toString())).use { o ->
                g.outputStream().use { y ->
                    val t = ByteArray(1 shl 16)
                    var ilk = true
                    while (true) {
                        var n = 0
                        while (n < t.size) n += o.read(t, n, t.size - n).takeIf { it > 0 } ?: break
                        if (ilk && !Gelen.pdfMi(t.copyOf(minOf(n, 1024)))) throw PdfDegil()
                        ilk = false
                        if (n == 0) break
                        y.write(t, 0, n)
                        ozet.update(t, 0, n)
                    }
                }
            }
            val id = ozet.digest().take(16).joinToString("") { "%02x".format(it) }
            if (!g.renameTo(dosya(id))) throw IOException(id)
            val eski = bilgi(id)
            val ad = c.dosyaAdi(u).replace(Regex("[/\\\\:*?\"<>|\\x00-\\x1f]"), "_").trim('.', ' ').replace(Regex("\\.pdf$", RegexOption.IGNORE_CASE), "").take(80).ifEmpty { eski?.ad ?: "PDF" }
            return Kayit(id, ad, System.currentTimeMillis(), eski?.sayfa ?: 0, eski?.oran ?: 0f).also {
                yaz(it)
                yerAc(id)
            }
        } finally {
            g.delete()
        }
    }

    /** Eski kopyalar silinir, kalınan yerleri durur. */
    private fun yerAc(kalan: String) {
        var toplam = 0L
        hepsi().forEachIndexed { i, k ->
            toplam += dosya(k.id).length()
            if (k.id != kalan && (i >= EN_COK || toplam > EN_COK_BAYT)) {
                dosya(k.id).delete()
                kucukResim(k.id).delete()
            }
        }
    }

    fun sil(id: String) {
        dosya(id).delete()
        kucukResim(id).delete()
        bilgiDosyasi(id).delete()
    }

    private companion object {
        const val YARIM = "yarim"
        const val EN_COK = 30
        const val EN_COK_BAYT = 500L shl 20
        val KIMLIK = Regex("[0-9a-f]{32}")  // dışarıdan gelen kimlikle başka dosyaya ulaşılamasın
    }
}
