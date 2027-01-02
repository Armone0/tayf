// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.graphics.Canvas
import tayf.cekirdek.Ayar
import tayf.cekirdek.Katalog
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp

/** Geçmişte bir adımın adı: a'dan b'ye ne değişti (masaüstündeki fark_adi)? */
internal fun farkAdi(a: Ayar, b: Ayar): String {
    if (a.kopyaAdlari != b.kopyaAdlari || a.kopyaSirasi != b.kopyaSirasi) return when {
        b.kopyaAdlari.size < a.kopyaAdlari.size -> c("Kopya silindi")
        b.kopyaAdlari.size > a.kopyaAdlari.size -> c("Yeni kopya") + ": " + c(b.kopyaAdlari[b.kopyaSirasi])
        else -> c("Açılan") + ": " + c(b.kopyaAdlari[b.kopyaSirasi])
    }
    val degisen = Katalog.tanimlar.keys.filter { a[it] != b[it] } + listOfNotNull(
        "egri".takeIf { a.egri != b.egri }, "renkler".takeIf { a.renkler != b.renkler }, "maskeler".takeIf { a.maskeler != b.maskeler },
        "lekeler".takeIf { a.lekeler != b.lekeler }, "kirp".takeIf { a.kirp != b.kirp }, "lut".takeIf { a.lut != b.lut },
    )
    val gruplar = Katalog.kopya.filter { (_, k) -> k.any { it in degisen } }.map { c(it.first) }
    if (gruplar.isEmpty()) return c("İşaret")
    if (gruplar.size > 1) return c("Birkaç ayar") + ": " + gruplar.take(2).joinToString() + if (gruplar.size > 2) "…" else ""
    val k = degisen.singleOrNull() ?: return gruplar[0]
    fun liste(ad: String, fark: Int) = (if (fark > 0) c("%s eklendi") else if (fark < 0) c("%s silindi") else c("%s değişti")).format(ad)
    when (k) {
        "maskeler" -> return liste(c("Maske"), b.maskeler.size - a.maskeler.size)
        "lekeler" -> return liste(c("Leke düzeltmesi"), b.lekeler.size - a.lekeler.size)
        "renkler" -> return liste(c("Tek renk"), b.renkler.size - a.renkler.size)
    }
    val t = Katalog.tanimlar[k] ?: return gruplar[0]
    val on = when {
        k.startsWith("hsl_") -> when (k[4]) {
            't' -> c("Ton")
            'd' -> c("Doygunluk")
            else -> c("Parlaklık")
        } + ", "
        k.startsWith("rb_") -> gruplar[0] + ", "
        else -> ""
    }
    val v = b[k]
    return on + c(t.etiket) + " " + if (v == 0.0) "0" else if (t.adim < 1) "%+.2f".format(v) else "%+.0f".format(v)
}

/** Fotoğrafın üstünde yukarı ya da aşağı sürükleyince basılan yerin rengini ya da tonunu değiştirir. */
internal class UstAraci(private val t: Tuval, private val basla: (Float, Float) -> Boolean, private val surukle: (Double, Boolean) -> Unit) : Tuval.Arac {
    private var x0 = 0f
    private var y0 = 0f
    private var y1 = 0f
    private var tutulu = false
    private val kalem = kalem()

    override fun bas(x: Float, y: Float): Boolean {
        x0 = x
        y0 = y
        y1 = y
        tutulu = basla(x, y)
        return true  // renksiz yere basılınca da görünüm kaymasın
    }

    override fun surukle(x: Float, y: Float) {
        y1 = y
        if (tutulu) surukle(((y0 - y) / t.dp(1f)).toDouble(), true)
    }

    override fun birak(x: Float, y: Float, tamam: Boolean) {
        if (tutulu) surukle(if (tamam) ((y0 - y) / t.dp(1f)).toDouble() else 0.0, false)
        tutulu = false
    }

    override fun ciz(k: Canvas) {
        if (!tutulu) return
        if (y1 != y0) k.iz(t, kalem, yol(listOf(x0 to y0, x0 to y1)), 1f)
        k.tutamac(t, kalem, x0, y0, false, 5f)
        k.tutamac(t, kalem, x0, y1, true)
    }
}
