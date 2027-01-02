// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Path
import android.graphics.pdf.PdfDocument
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.Excalidraw
import tayf.cekirdek.tahta.Kutu
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.Yol
import tayf.cekirdek.tahta.butun
import tayf.cekirdek.tahta.cizim
import tayf.cekirdek.tahta.resimTuru
import tayf.cekirdek.tahta.yaziRengi
import java.io.OutputStream
import java.util.Base64
import java.util.Locale
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Tahtayı PDF, SVG ve .excalidraw olarak yazar. Karşılığı masaüstündeki tahtaciz.pdf, svg ve excalidraw. */
object Aktar {
    /** alan verilirse yalnız orası görünür. */
    class Sayfa(val ogeler: List<Oge>, val alan: Kutu?)

    private fun alani(s: Sayfa) = s.alan ?: Cizer.alan(s.ogeler)

    /** Her sayfa kendi boyunda; çizgiler ve yazılar büyütünce bozulmaz. */
    fun pdf(sayfalar: List<Sayfa>, zemin: String?, c: OutputStream) {
        val d = PdfDocument()
        try {
            sayfalar.forEachIndexed { i, s ->
                val r = alani(s)
                val n = min(0.75, 14400 / max(r.x1 - r.x0, r.y1 - r.y0))  // PDF sayfası en çok 5 metre
                val p = d.startPage(PdfDocument.PageInfo.Builder(max(1, ((r.x1 - r.x0) * n).roundToInt()), max(1, ((r.y1 - r.y0) * n).roundToInt()), i + 1).create())
                val k = p.canvas
                if (zemin != null) k.drawColor(Color.parseColor(zemin))
                k.scale(n.toFloat(), n.toFloat())
                k.translate(-r.x0.toFloat(), -r.y0.toFloat())
                val cizer = Cizer(Resimler::simdi)
                for (o in s.ogeler) cizer.ciz(k, o)
                d.finishPage(p)
            }
            d.writeTo(c)
        } finally {
            d.close()
        }
    }

    private fun sayi(x: Double) = "%.2f".format(Locale.ROOT, x).trimEnd('0').trimEnd('.').let { if (it == "-0") "0" else it }

    private fun yol(y: Yol): String {
        val t = StringBuilder()
        var i = 0
        for (k in y.komut) {
            if (t.isNotEmpty()) t.append(' ')
            t.append(k)
            repeat(if (k == 'C') 6 else 2) { n -> (if (n > 0) t.append(' ') else t).append(sayi(y.sayi[i++])) }
        }
        return t.toString()
    }

    /** Yazının çevresi kısa çizgilerle; yazı tipi olmayan yerde de aynı görünür. */
    private fun yol(p: Path, t: StringBuilder = StringBuilder()): String {
        val olcu = android.graphics.PathMeasure(p, false)
        do {
            val parca = Path()
            if (olcu.length == 0f || !olcu.getSegment(0f, olcu.length, parca, true)) continue
            val n = parca.approximate(0.05f)
            for (i in n.indices step 3) t.append(if (i == 0) "M" else "L").append(sayi(n[i + 1].toDouble())).append(' ').append(sayi(n[i + 2].toDouble()))
            t.append('Z')
        } while (olcu.nextContour())
        return t.toString()
    }

    fun svg(s: Sayfa, zemin: String?): String {
        val r = alani(s)
        val boy = "width=\"${sayi(r.x1 - r.x0)}\" height=\"${sayi(r.y1 - r.y0)}\""
        val t = StringBuilder("<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" $boy viewBox=\"${sayi(r.x0)} ${sayi(r.y0)} ${sayi(r.x1 - r.x0)} ${sayi(r.y1 - r.y0)}\">\n")
        if (zemin != null) t.append("<rect x=\"${sayi(r.x0)}\" y=\"${sayi(r.y0)}\" $boy fill=\"$zemin\"/>\n")
        val cizer = Cizer { null }
        s.ogeler.forEachIndexed { i, o ->
            val don = if (o.aci != 0.0) " rotate(${sayi(o.aci)} ${sayi(o.w / 2)} ${sayi(o.h / 2)})" else ""
            t.append("<g transform=\"translate(${sayi(o.x)} ${sayi(o.y)})$don\"${if (o.opaklik < 1) " opacity=\"${sayi(o.opaklik)}\"" else ""}>\n")
            o.resim?.let { m ->
                val b = butun(o)
                if (o.kirp != null) t.append("<defs><clipPath id=\"r$i\"><rect width=\"${sayi(o.w)}\" height=\"${sayi(o.h)}\"/></clipPath></defs>")
                t.append("<g${if (o.kirp != null) " clip-path=\"url(#r$i)\"" else ""}><image x=\"${sayi(b.x0 - o.x)}\" y=\"${sayi(b.y0 - o.y)}\" width=\"${sayi(b.x1 - b.x0)}\" height=\"${sayi(b.y1 - b.y0)}\" ")
                t.append("preserveAspectRatio=\"none\" xlink:href=\"data:image/${resimTuru(m.veri)};base64,${Base64.getEncoder().encodeToString(m.veri)}\"/></g>\n")
            }
            val (yazi, yer) = cizer.yazisi(o)
            val altindan = yer != null && o.cizgiMi
            if (altindan) t.append("<defs><clipPath id=\"k$i\"><path clip-rule=\"evenodd\" d=\"M-200 -200H${sayi(o.w + 200)}V${sayi(o.h + 200)}H-200ZM${yer!!.left - 6} ${yer.top - 2}H${yer.right + 6}V${yer.bottom + 2}H${yer.left - 6}Z\"/></clipPath></defs>")
            t.append("<g${if (altindan) " clip-path=\"url(#k$i)\"" else ""}>\n")
            for (v in cizim(o)) if (v.kalinlik > 0) {
                val kesik = v.kesik?.let { k -> " stroke-dasharray=\"${k.joinToString(" ") { sayi(it * v.kalinlik) }}\"" } ?: ""
                t.append("<path d=\"${yol(v.yol)}\" fill=\"none\" stroke=\"${v.renk}\" stroke-width=\"${sayi(v.kalinlik)}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"$kesik/>\n")
            } else t.append("<path d=\"${yol(v.yol)}\" fill=\"${v.renk}\"/>\n")
            t.append("</g>\n")
            if (yazi != null && yer != null) t.append("<path transform=\"translate(${yer.left} ${yer.top}) scale(${yazi.kat})\" d=\"${yazi.yollar().joinToString("") { yol(it) }}\" fill=\"${yaziRengi(o)}\"/>\n")
            t.append("</g>\n")
        }
        return t.append("</svg>\n").toString()
    }

    fun excalidraw(ogeler: List<Oge>, zemin: String): String {
        val cizer = Cizer { null }
        return Excalidraw.yaz(Belge(ogeler, zemin), { o ->
            val (d, r) = cizer.yazisi(o)
            Excalidraw.Yazisi(r!!.left.toDouble(), r.top.toDouble(), r.width().toDouble(), r.height().toDouble(), d!!.satirlar.joinToString("\n"))
        }, { o ->
            val s = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            o.resim?.veri?.let { BitmapFactory.decodeByteArray(it, 0, it.size, s) }
            max(s.outWidth, 1) to max(s.outHeight, 1)
        })
    }

    /** Oradaki yazı tipi başka: kutu yeniden ölçülür, yazının ortası yerinde kalır. */
    fun excalidrawOku(s: String): Pair<Belge, Int> {
        val (b, eksik) = Excalidraw.oku(s)
        return b.copy(ogeler = b.ogeler.map { o -> sigdir(o).let { if (o.tur == "yazi") it.copy(y = o.y + (o.h - it.h) / 2) else it } }) to eksik
    }
}
