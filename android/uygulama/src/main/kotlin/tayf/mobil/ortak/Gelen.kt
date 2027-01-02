// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import java.io.IOException

/** Dışarıdan gelen dosya: nereden geldiği ve hangi modülün işi olduğu. Yeni modülün dosya türü de buraya eklenir. */
object Gelen {
    enum class Tur { FOTO, PDF, TAHTA }

    /** Başka uygulamanın açtırdığı ya da paylaştığı dosya. Dosya yolu kabul edilmez: kendi özel dosyalarımızı açtırmak için kullanılabilirdi. */
    fun uri(a: Activity): Uri? {
        @Suppress("DEPRECATION")
        val u = if (a.intent.action == Intent.ACTION_SEND) a.intent.getParcelableExtra(Intent.EXTRA_STREAM) else a.intent.data
        return u?.takeIf { it.scheme == "content" && it.authority != "${a.packageName}.paylas" }
    }

    /** Dosyanın türü adından değil başından anlaşılır: gönderen uygulamalar türü ve adı yanlış verebiliyor. Arka planda çağrılır. */
    fun tur(c: Context, u: Uri): Tur {
        val bas = (c.contentResolver.openInputStream(u) ?: throw IOException(u.toString())).use { g ->
            val t = ByteArray(1024)
            var n = 0
            while (n < t.size) n += g.read(t, n, t.size - n).takeIf { it > 0 } ?: break
            t.copyOf(n)
        }
        if (pdfMi(bas)) return Tur.PDF
        val tur = c.contentResolver.getType(u) ?: ""
        return if (tur.startsWith("image/") && "svg" !in tur || resimMi(bas)) Tur.FOTO else Tur.TAHTA
    }

    /** PDF'in imzası ilk 1024 baytın içinde herhangi bir yerde olabilir. */
    fun pdfMi(bas: ByteArray) = "%PDF-" in String(bas, 0, minOf(bas.size, 1024), Charsets.ISO_8859_1)

    private fun resimMi(b: ByteArray): Boolean {
        val s = String(b, 0, minOf(b.size, 16), Charsets.ISO_8859_1)
        return s.startsWith("\u00FF\u00D8\u00FF") || s.startsWith("\u0089PNG") || s.startsWith("RIFF") && s.startsWith("WEBP", 8) || s.startsWith("ftyp", 4) && s.substring(8).take(4) in listOf("heic", "heix", "mif1", "msf1", "avif")
    }
}
