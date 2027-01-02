// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.content.Context
import android.util.LruCache
import tayf.cekirdek.Lut
import java.io.File
import java.io.IOException
import java.security.MessageDigest

/** Seçilen .cube tablolarının uygulamadaki kopyaları; adları masaüstündekiyle aynı verilir (ad-özet.cube). */
object Lutlar {
    private lateinit var klasor: File
    private val acik = LruCache<String, Lut>(4)

    fun kur(c: Context) {
        klasor = File(c.filesDir, "lut").apply { mkdirs() }
        Lut.bul = { ad ->
            acik[ad] ?: try {
                Lut.oku(dosya(ad).readText())?.also { acik.put(ad, it) }
            } catch (e: IOException) {
                null
            }
        }
    }

    fun dosya(ad: String) = File(klasor, ad)

    /** Görünen ad: sonundaki özet olmadan. */
    fun gorunen(ad: String) = ad.dropLast(14).ifEmpty { "LUT" }

    fun hepsi(): List<String> = klasor.list { _, ad -> ad.endsWith(".cube") }.orEmpty().sortedBy { it.lowercase() }

    /** Dosyanın adını döndürür; metin kullanılabilir bir tablo değilse null. */
    fun sakla(ad: String, metin: String): String? {
        Lut.oku(metin) ?: return null
        val ozet = MessageDigest.getInstance("SHA-256").digest(metin.toByteArray()).take(4).joinToString("") { "%02x".format(it) }
        val y = ad.filter { it.isLetterOrDigit() || it in " -_" }.take(60).trim().ifEmpty { "lut" } + "-$ozet.cube"
        val g = File(klasor, "$y.tmp")
        g.writeText(metin)
        if (!g.renameTo(dosya(y))) throw IOException(y)
        return y
    }

    fun sil(ad: String) {
        dosya(ad).delete()
        acik.remove(ad)
    }
}
