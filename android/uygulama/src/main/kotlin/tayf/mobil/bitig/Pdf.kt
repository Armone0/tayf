// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.bitig

import android.annotation.SuppressLint
import android.graphics.Bitmap
import android.graphics.Matrix
import android.graphics.Point
import android.graphics.PointF
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.pdf.LoadParams
import android.graphics.pdf.PdfRenderer
import android.graphics.pdf.PdfRendererPreV
import android.graphics.pdf.RenderParams
import android.graphics.pdf.models.selection.SelectionBoundary
import android.net.Uri
import android.os.Build
import android.os.ParcelFileDescriptor
import android.os.ext.SdkExtensions
import java.io.Closeable
import java.io.File
import kotlin.math.roundToInt

/** Ölçüler sayfanın kendi birimiyle (punto), sol üstten. */
class Boy(val en: Int, val boy: Int)

/** Seçilen yazı. bas ve son, iki ucun yeri; tutamaçlar oraya konur ve seçim oradan uzatılır. */
class Secim(val sayfa: Int, val metin: String, val kutular: List<RectF>) {
    val bas get() = kutular.first().let { PointF(it.left, it.centerY()) }
    val son get() = kutular.last().let { PointF(it.right, it.centerY()) }
}

/** adres bir web adresidir; yoksa belgenin içinde sayfa ve oradaki yer. */
class Bag(val kutular: List<RectF>, val adres: Uri?, val sayfa: Int = -1, val y: Float = 0f)

/** Açık bir PDF. Android'in okuyucusu aynı anda tek sayfa açar; hepsi PdfIs'in tek iş parçacığında çağrılır. */
interface Pdf : Closeable {
    val sayfa: Int
    /** Yazı arama, seçme ve bağlantılar: Android 11 ve sonrası. */
    val yazili: Boolean

    fun boy(i: Int): Boy
    /** Sayfayı b'nin üstüne çizer; m punto'dan piksele. Zemini boyamaz. */
    fun ciz(i: Int, b: Bitmap, kirp: Rect?, m: Matrix)
    fun ara(i: Int, s: String): List<List<RectF>> = emptyList()
    /** İki nokta arasındaki yazı; aynı noktaysa oradaki sözcük. */
    fun sec(i: Int, a: PointF, b: PointF): Secim? = null
    fun hepsiniSec(i: Int): Secim? = null
    fun baglar(i: Int): List<Bag> = emptyList()

    /** Bu telefonun sistemi parolalı PDF açamıyor. */
    class ParolaDesteksiz : Exception()

    companion object {
        /** Denemeler telefonsuz çalışsın diye değiştirilebilir. */
        var ac: (File, String?) -> Pdf = ::sistemden

        private val yeni get() = Build.VERSION.SDK_INT >= 30 && SdkExtensions.getExtensionVersion(Build.VERSION_CODES.R) >= 13

        /** Parola gerekiyorsa ya da yanlışsa SecurityException, dosya bozuksa IOException. */
        private fun sistemden(f: File, parola: String?): Pdf {
            val d = ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY)
            try {
                if (yeni) return YeniPdf(d, parola)
                try {
                    return EskiPdf(d)
                } catch (e: SecurityException) {
                    throw ParolaDesteksiz()
                }
            } catch (e: Throwable) {
                d.close()
                throw e
            }
        }
    }
}

/** Açık tuttuğu sayfayı yeniden ister gibi yapan ortak parça. */
private class Acik<S : AutoCloseable>(private val ac: (Int) -> S) {
    private var no = -1
    private var s: S? = null

    operator fun get(i: Int): S {
        s?.takeIf { no == i }?.let { return it }
        kapat()
        return ac(i).also {
            s = it
            no = i
        }
    }

    fun kapat() {
        s?.close()
        s = null
    }
}

private class EskiPdf(d: ParcelFileDescriptor) : Pdf {
    private val r = PdfRenderer(d)
    private val acik = Acik { r.openPage(it) }
    override val sayfa = r.pageCount
    override val yazili = false
    override fun boy(i: Int) = acik[i].let { Boy(it.width, it.height) }
    override fun ciz(i: Int, b: Bitmap, kirp: Rect?, m: Matrix) = acik[i].render(b, kirp, m, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
    override fun close() {
        acik.kapat()
        r.close()
    }
}

@SuppressLint("NewApi")  // yalnız eklenti sürümü 13 ve üstüyse kurulur (Pdf.yeni)
private class YeniPdf(d: ParcelFileDescriptor, parola: String?) : Pdf {
    private val r = if (parola == null) PdfRendererPreV(d) else PdfRendererPreV(d, LoadParams.Builder().setPassword(parola).build())
    private val acik = Acik { r.openPage(it) }
    private val nasil = RenderParams.Builder(RenderParams.RENDER_MODE_FOR_DISPLAY).setRenderFlags(RenderParams.FLAG_RENDER_TEXT_ANNOTATIONS or RenderParams.FLAG_RENDER_HIGHLIGHT_ANNOTATIONS).build()
    override val sayfa = r.pageCount
    override val yazili = true
    override fun boy(i: Int) = acik[i].let { Boy(it.width, it.height) }
    override fun ciz(i: Int, b: Bitmap, kirp: Rect?, m: Matrix) = acik[i].render(b, kirp, m, nasil)

    /** Arama büyük küçük harfe bakmaz ama Türkçe'nin İ/i, I/ı çiftlerini bilmez; onlar ayrıca aranır. */
    override fun ara(i: Int, s: String) = bicimler(s).flatMap { acik[i].searchText(it) }.filter { it.bounds.isNotEmpty() }.distinctBy { it.textStartIndex }.sortedBy { it.textStartIndex }.map { it.bounds }

    override fun sec(i: Int, a: PointF, b: PointF) = secim(i, SelectionBoundary(a.nokta()), SelectionBoundary(b.nokta()))
    override fun hepsiniSec(i: Int): Secim? = acik[i].textContents.sumOf { it.text.length }.let { n -> if (n == 0) null else secim(i, SelectionBoundary(0), SelectionBoundary(n)) }

    private fun secim(i: Int, a: SelectionBoundary, b: SelectionBoundary): Secim? {
        val L = acik[i].selectContent(a, b)?.selectedTextContents ?: return null
        val kutular = L.flatMap { it.bounds }
        return if (kutular.isEmpty()) null else Secim(i, L.joinToString("") { it.text }.replace("\r\n", "\n"), kutular)
    }

    override fun baglar(i: Int) = acik[i].linkContents.map { Bag(it.bounds, it.uri) } + acik[i].gotoLinks.map { Bag(it.bounds, null, it.destination.pageNumber, it.destination.yCoordinate) }

    private fun PointF.nokta() = Point(x.roundToInt(), y.roundToInt())
    override fun close() {
        acik.kapat()
        r.close()
    }
}

internal fun bicimler(s: String): List<String> {
    if (s.none { it in "iıIİ" }) return listOf(s)
    val tr = java.util.Locale("tr")
    val k = s.lowercase(tr)
    return listOf(s, k, s.uppercase(tr), k.replaceFirstChar { it.titlecase(tr) }).distinct()
}
