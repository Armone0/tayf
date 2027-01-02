// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PointF
import android.graphics.Rect
import android.graphics.RectF
import android.net.Uri
import android.os.Looper
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.TextView
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowDialog
import tayf.mobil.akana.AkanaEkran
import tayf.mobil.bitig.BitigEkran
import tayf.mobil.bitig.Boy
import tayf.mobil.bitig.Pdf
import tayf.mobil.bitig.PdfDepo
import tayf.mobil.bitig.Sayfalar
import tayf.mobil.bitig.Secim
import tayf.mobil.bitig.bicimler
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Gelen
import tayf.mobil.ortak.T
import tayf.mobil.ortak.tercih
import java.io.File

/** Bitig: dışarıdan gelen PDF, kaldığı yer, arama, seçme, parola. Android'in PDF okuyucusu burada olmadığı için sayfaları sahte okuyucu çizer. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "tr-rTR-w411dp-h891dp-420dpi")
class BitigTest {
    private val c get() = RuntimeEnvironment.getApplication()
    private val klasor = File(System.getProperty("ekranlar")!!).apply { mkdirs() }
    private val adres = Uri.parse("content://baska.uygulama/1")
    private val asil = Pdf.ac

    /** Satır satır yazı; 3., 7. ve 30. sayfada "Tayf" geçer. */
    private class Sahte(override val sayfa: Int = 40) : Pdf {
        var kapandi = false
        override val yazili = true
        override fun boy(i: Int) = if (i % 5 == 4) Boy(842, 595) else Boy(595, 842)
        override fun ciz(i: Int, b: Bitmap, kirp: Rect?, m: Matrix) = Canvas(b).run {
            kirp?.let { clipRect(it) }
            concat(m)
            val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 26f }
            drawText("Bölüm ${i + 1}", 60f, 90f, p)
            p.textSize = 12f
            for (n in 0 until boy(i).boy / 20 - 8) drawText("Işık önce gelir, renk onun ardından. Satır ${n + 1}", 60f, 130f + n * 20, p)
            p.color = 0xFFCC2222.toInt()
            drawRect(400f, 60f, 520f, 100f, p)
        }
        override fun ara(i: Int, s: String) = if (s == "tayf" && i in listOf(2, 6, 29)) List(if (i == 6) 2 else 1) { listOf(RectF(60f, 240f + 100 * it, 120f, 254f + 100 * it)) } else emptyList()
        override fun sec(i: Int, a: PointF, b: PointF) = Secim(i, if (a == b) "renk" else "renk onun", listOf(RectF(140f, 220f, if (a == b) 170f else 220f, 234f)))
        override fun close() {
            kapandi = true
        }
    }

    private var son: Sahte? = null

    @Before
    fun hazirla() {
        Pdf.ac = { _, _ -> Sahte().also { son = it } }
        ver("%PDF-1.7 deneme")
    }

    @After
    fun birak() {
        Pdf.ac = asil
    }

    private fun ver(icerik: String) = shadowOf(c.contentResolver).registerInputStreamSupplier(adres) { icerik.byteInputStream() }

    private fun bekle(kosul: () -> Boolean) {
        val son = System.currentTimeMillis() + 8000
        while (true) {
            shadowOf(Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(20))
            if (kosul()) return
            assertTrue("zaman doldu", System.currentTimeMillis() < son)
            Thread.sleep(10)
        }
    }

    private fun hepsi(v: View): List<View> = listOf(v) + if (v is ViewGroup) (0 until v.childCount).flatMap { hepsi(v.getChildAt(it)) } else emptyList()
    private fun yaziVar(a: Activity, s: String) = hepsi(a.window.decorView).any { it is TextView && it.text.toString() == s }
    private fun tikla(v: View, ad: String) = assertTrue(ad, hepsi(v).last { it.isClickable && it.isShown && (it.contentDescription == ad || (it as? TextView)?.text == ad) }.performClick())
    private fun sayfalar(a: Activity) = hepsi(a.window.decorView).filterIsInstance<Sayfalar>().single()
    private fun gelen() = Intent(Intent.ACTION_VIEW).setDataAndType(adres, "application/pdf").setClass(c, BitigEkran::class.java)

    private fun ac(i: Intent = gelen()) = Robolectric.buildActivity(BitigEkran::class.java, i).setup().also { k -> bekle { hepsi(k.get().window.decorView).any { it is Sayfalar && it.width > 0 } } }

    private fun cek(a: Activity, ad: String) {
        val bit = System.currentTimeMillis() + 700
        bekle { System.currentTimeMillis() > bit }
        val v = a.window.decorView
        val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
        v.draw(Canvas(b))
        File(klasor, "bitig-$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun dokun(v: View, x: Float, y: Float, ms: Long) {
        val t = android.os.SystemClock.uptimeMillis()
        v.dispatchTouchEvent(MotionEvent.obtain(t, t, MotionEvent.ACTION_DOWN, x, y, 0))
        shadowOf(Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(ms))
        v.dispatchTouchEvent(MotionEvent.obtain(t, t + ms, MotionEvent.ACTION_UP, x, y, 0))
    }

    @Test
    fun `pdf'e basinca listede Tayf-Bitig cikar`() {
        for (i in listOf(Intent(Intent.ACTION_VIEW).setDataAndType(adres, "application/pdf"), Intent(Intent.ACTION_SEND).setType("application/pdf"))) {
            val L = c.packageManager.queryIntentActivities(i, 0).filter { it.activityInfo.packageName == c.packageName }
            assertEquals(listOf("Tayf-Bitig"), L.map { it.loadLabel(c.packageManager).toString() })
            assertEquals(BitigEkran::class.java.name, L[0].activityInfo.name)
        }
    }

    @Test
    fun `acilir, kaldigi yerden surer, aslina yazilmaz`() {
        val k = ac()
        val a = k.get()
        assertTrue(yaziVar(a, "1 / 40"))
        cek(a, "1-sayfa")
        sayfalar(a).git(11, 0.4f)
        assertTrue(yaziVar(a, "12 / 40"))
        k.pause().stop().destroy()
        bekle { son!!.kapandi && PdfDepo(c).hepsi().single().sayfa == 11 }
        val (s, oran) = sayfalar(ac().get()).konum()
        assertEquals(11, s)
        assertEquals(0.4f, oran, 0.01f)
        assertEquals("aynı dosya bir kez saklanır", 1, PdfDepo(c).hepsi().size)
        bekle { PdfDepo(c).kucukResim(PdfDepo(c).hepsi()[0].id).exists() }
        val menu = Robolectric.buildActivity(AnaEkran::class.java).setup().get()
        val ad = PdfDepo(c).hepsi()[0].ad
        assertTrue(hepsi(menu.window.decorView).last { it.contentDescription == "Bitig: $ad, 1 iş" }.performClick())
        assertTrue(hepsi(org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView).first { it.contentDescription == ad }.performClick())
        assertEquals(BitigEkran::class.java.name, shadowOf(menu).nextStartedActivity.component!!.className)
    }

    @Test
    fun `arama sayfa sayfa gezer`() {
        val a = ac().get()
        tikla(a.window.decorView, "Yazı ara")
        hepsi(a.window.decorView).filterIsInstance<EditText>().single().setText("tayf")
        bekle { yaziVar(a, "1/4") }
        assertEquals(2 to 0, sayfalar(a).simdiki)
        cek(a, "2-arama")
        repeat(3) { tikla(a.window.decorView, "Sonraki") }
        assertTrue(yaziVar(a, "4/4"))
        assertEquals(29 to 0, sayfalar(a).simdiki)
        tikla(a.window.decorView, "Sonraki")
        assertEquals(2 to 0, sayfalar(a).simdiki)
        tikla(a.window.decorView, "Önceki")
        assertEquals(29 to 0, sayfalar(a).simdiki)
        @Suppress("DEPRECATION") a.onBackPressed()
        assertNull(sayfalar(a).simdiki)
        assertFalse(a.isFinishing)
        assertEquals(listOf("istanbul", "İSTANBUL", "İstanbul"), bicimler("istanbul"))
    }

    @Test
    fun `basili tutunca yazi secilir ve kopyalanir`() {
        val a = ac().get()
        val v = sayfalar(a)
        dokun(v, v.width / 2f, v.height / 2f, 700)
        bekle { v.secim != null }
        cek(a, "3-secim")
        tikla(a.window.decorView, "Kopyala")
        assertEquals("renk", c.getSystemService(android.content.ClipboardManager::class.java).primaryClip!!.getItemAt(0).text)
        assertNull(v.secim)
    }

    @Test
    fun `iki dokunusla yakinlasir, yazi netlesir`() {
        val a = ac().get()
        val v = sayfalar(a)
        val y = v.height / 3f
        dokun(v, 300f, y, 30)
        shadowOf(Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(80))
        dokun(v, 300f, y, 30)
        cek(a, "8-yakin")
        fun keskin(): Int {  // yatayda ani geçişler: net çizilen yazıda çok olur
            val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
            v.draw(Canvas(b))
            val p = IntArray(v.width * v.height)
            b.getPixels(p, 0, v.width, 0, 0, v.width, v.height)
            return (1 until p.size).count { kotlin.math.abs((p[it] and 0xFF) - (p[it - 1] and 0xFF)) > 150 }
        }
        val net = keskin()
        v.performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_FORWARD, null)
        v.performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD, null)
        assertTrue("net çizim yok: $net", net > 3000)
        assertEquals("yazı yerinden oynadı", 0, v.konum().first)
    }

    @Test
    fun `kucuk sayfalar, sayfaya git, gece`() {
        val a = ac().get()
        tikla(a.window.decorView, "Gece")
        cek(a, "4-gece")
        tikla(a.window.decorView, "Sayfalar")
        cek(a, "5-kucuk")
        @Suppress("DEPRECATION") a.onBackPressed()
        tikla(a.window.decorView, "Sayfaya git")
        val p = ShadowDialog.getLatestDialog().window!!.decorView
        hepsi(p).filterIsInstance<EditText>().single().setText("25")
        tikla(p, "Git")
        assertTrue(yaziVar(a, "25 / 40"))
        for (ad in listOf("Paylaş")) tikla(a.window.decorView, ad)
        bekle { shadowOf(a).peekNextStartedActivity() != null }
        assertTrue(File(c.cacheDir, "paylas").listFiles()!!.single().readText().startsWith("%PDF-"))
        assertTrue(c.tercih().getBoolean("bitig_gece", false))
    }

    @Test
    fun `parola sorulur`() {
        Pdf.ac = { _, p -> if (p == "gizli") Sahte() else throw SecurityException() }
        val k = Robolectric.buildActivity(BitigEkran::class.java, gelen()).setup()
        fun yaz(s: String) {
            val onceki = ShadowDialog.getLatestDialog()
            val p = onceki.window!!.decorView
            hepsi(p).filterIsInstance<EditText>().single().setText(s)
            tikla(p, "Aç")
            bekle { ShadowDialog.getLatestDialog() !== onceki || hepsi(k.get().window.decorView).any { it is Sayfalar } }
        }
        bekle { ShadowDialog.getLatestDialog() != null }
        yaz("yanlış")
        assertTrue(hepsi(ShadowDialog.getLatestDialog().window!!.decorView).any { it is TextView && it.text.toString() == "Parola yanlış, yeniden dene." })
        yaz("gizli")
        cek(k.get(), "6-parolali")
        assertFalse("parolalı belgenin resmi dışarıda görünmez", PdfDepo(c).kucukResim(PdfDepo(c).hepsi().single().id).exists())
    }

    @Test
    fun `dosya turune gore module gider`() {
        assertEquals(Gelen.Tur.PDF, Gelen.tur(c, adres))
        ver("{\"tur\": \"tahta\"}")
        assertEquals(Gelen.Tur.TAHTA, Gelen.tur(c, adres))
        val a = Robolectric.buildActivity(BitigEkran::class.java, gelen()).setup().get()
        bekle { a.isFinishing }
        assertTrue("PDF olmayan saklanmaz", PdfDepo(c).hepsi().isEmpty())
        ver("%PDF-1.4")
        val t = Robolectric.buildActivity(AkanaEkran::class.java, Intent(Intent.ACTION_VIEW).setDataAndType(adres, "application/octet-stream")).setup().get()
        bekle { t.isFinishing }
        assertEquals(BitigEkran::class.java.name, shadowOf(t).nextStartedActivity.component!!.className)
        assertNotNull(t)
        // dışarıdan verilen kimlikle başka dosyaya ulaşılamaz
        assertNull(PdfDepo(c).bilgi("../../shared_prefs/ayar"))
    }

    @Test
    fun `dar ekran ve acik tema`() {
        RuntimeEnvironment.setQualifiers("w320dp-h640dp-port-320dpi")
        c.tercih().edit().putString("tema", "kagit").putString("dil", "en").commit()
        Dil.sec(c)
        T.sec(c)
        val a = ac().get()
        for (v in hepsi(a.window.decorView).filterIsInstance<TextView>()) if (v.isShown && v.layout != null && v.text.isNotEmpty() && v !is EditText) assertEquals("${v.text} kesiliyor", 0, v.layout.getEllipsisCount(0).takeIf { v.text.toString() in listOf("Pages", "Night", "Print", "Share") } ?: 0)
        cek(a, "7-dar")
    }
}
