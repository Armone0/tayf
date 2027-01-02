// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Looper
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowDialog
import tayf.cekirdek.Ayar
import tayf.cekirdek.umay.Belge
import tayf.mobil.akana.AkanaEkran
import tayf.mobil.akana.TahtaDepo
import tayf.mobil.ayzit.AyzitEkran
import tayf.mobil.bitig.PdfDepo
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.T
import tayf.mobil.ortak.tercih
import tayf.mobil.umay.BaslaEkran
import tayf.mobil.umay.UmayDepo
import java.io.File

/** Ana menü: modüllerin açtıkları, daha gelmeyenler, ekran boyları. Resimleri build/ekranlar'a koyar. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "tr-rTR-w411dp-h891dp-420dpi")
class AnaTest {
    private fun hepsi(v: View): List<View> = listOf(v) + if (v is ViewGroup) (0 until v.childCount).flatMap { hepsi(v.getChildAt(it)) } else emptyList()
    private fun ac() = Robolectric.buildActivity(AnaEkran::class.java).setup().get().also { shadowOf(Looper.getMainLooper()).idle() }
    private fun menu(a: AnaEkran) = hepsi(a.window.decorView).filterIsInstance<IsikMenu>().single()
    private fun moduller(a: AnaEkran) = cocuklar(a).take(8)
    private fun uclar(a: AnaEkran) = cocuklar(a).drop(8)
    private fun cocuklar(a: AnaEkran) = menu(a).let { m -> (0 until m.childCount).map(m::getChildAt) }
    private fun tasarimYaz(n: Int) = UmayDepo(RuntimeEnvironment.getApplication()).let { d ->
        d.yaz("$n", "Tasarım $n", Belge(300, 300))
        d.kucukResimYaz("$n", resim(0xFF6D8BA3.toInt()))
    }
    private fun resim(renk: Int) = Bitmap.createBitmap(90, 90, Bitmap.Config.ARGB_8888).apply { eraseColor(renk) }
    private fun fotoYaz(ad: String) = Depo(RuntimeEnvironment.getApplication()).let { d ->
        d.yaz(Is(ad, android.net.Uri.parse("content://ornek/$ad"), "$ad.jpg", 0, Ayar.BOS))
        d.kucukResim(ad).outputStream().use { resim(0xFFA35A4A.toInt()).compress(Bitmap.CompressFormat.JPEG, 88, it) }
    }
    private fun cek(kok: View, ad: String) {
        val b = Bitmap.createBitmap(kok.width, kok.height, Bitmap.Config.ARGB_8888)
        kok.draw(Canvas(b))
        File(File(System.getProperty("ekranlar")!!).apply { mkdirs() }, "ana-$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test
    fun `hic is yokken isik asagi kadar iner`() {
        for ((ad, boy) in listOf("bos" to "w411dp-h891dp-port", "bos-yatay" to "w891dp-h411dp-land", "bos-tablet" to "w800dp-h1280dp-port")) {
            RuntimeEnvironment.setQualifiers("$boy-320dpi")
            val a = ac()
            assertEquals(0, uclar(a).size)
            val m = menu(a)
            val kaydir = m.parent.parent as View
            assertTrue("$ad: ışık ekranın altına varmıyor", m.bottom >= kaydir.height)
            cek(a.window.decorView, ad)
        }
    }

    @Test
    fun `kolun ucu son isi ve listesini acar`() {
        val c = RuntimeEnvironment.getApplication()
        tasarimYaz(1)
        fotoYaz("a")
        Thread.sleep(5)
        fotoYaz("b")
        val a = ac()
        val u = uclar(a).single()
        assertEquals("Ayzıt, Umay: b.jpg, 3 iş", u.contentDescription)
        assertTrue("uç kaydırmadan görünmüyor", u.bottom + menu(a).top <= (menu(a).parent.parent as View).height)
        u.performClick()
        fun pencere() = ShadowDialog.getLatestDialog().window!!.decorView
        fun bul(ad: String) = hepsi(pencere()).firstOrNull { it.contentDescription == ad }
        fun sekme(ad: String) = hepsi(pencere()).filterIsInstance<TextView>().firstOrNull { it.text.toString() == ad }
        assertTrue(bul("a.jpg") != null && bul("b.jpg") != null && bul("Tasarım 1") == null && sekme("Kütüphane") != null)
        Thread.sleep(200)
        shadowOf(Looper.getMainLooper()).idle()
        cek(pencere(), "liste")
        sekme("Umay, 1")!!.performClick()
        assertTrue(bul("a.jpg") == null && sekme("Kütüphane") == null)
        sekme("Ayzıt, 2")!!.performClick()
        // Silince liste de uç da yenilenir
        val liste = ShadowDialog.getLatestDialog()
        bul("b.jpg")!!.performLongClick()
        bul("Listeden çıkar")!!.performClick()
        assertEquals(1, Depo(c).sayi())
        assertTrue(hepsi(liste.window!!.decorView).none { it.contentDescription == "b.jpg" })
        assertEquals("Ayzıt, Umay: a.jpg, 2 iş", uclar(a).single().contentDescription)
        hepsi(liste.window!!.decorView).first { it.contentDescription == "a.jpg" }.performClick()
        assertFalse(liste.isShowing)
        assertEquals(AyzitEkran::class.java.name, shadowOf(a).nextStartedActivity.component!!.className)
    }

    @Test
    fun `moduller acilir, gelmeyenler basilmaz`() {
        val a = ac()
        fun bas(ad: String) = moduller(a).first { it.contentDescription.startsWith(ad) }.performClick()
        assertTrue(bas("Umay"))
        assertEquals(BaslaEkran::class.java.name, shadowOf(a).nextStartedActivity.component!!.className)
        assertTrue(bas("Akana"))
        assertEquals(AkanaEkran::class.java.name, shadowOf(a).nextStartedActivity.component!!.className)
        assertTrue(bas("Ayzıt"))
        assertEquals(Fotograf.secici().action, shadowOf(a).nextStartedActivity.action)
        assertTrue(bas("Bitig"))
        assertEquals("application/pdf", shadowOf(a).nextStartedActivity.type)
        for (ad in listOf("Mergen", "Alaz", "Tepegöz", "Korkut")) assertFalse(ad, bas(ad))
        assertEquals(4, moduller(a).count { it.contentDescription.endsWith("Yakında") })
    }

    @Test
    fun `ekran boylari ve temalar`() {
        val c = RuntimeEnvironment.getApplication()
        for (i in 1..3) tasarimYaz(i)
        fun kimlik(n: Int) = "$n".repeat(32)
        TahtaDepo(c).yaz("t", "Alışveriş listesi ve ev", tayf.cekirdek.tahta.Belge())
        PdfDepo(c).run {
            for (n in 1..2) {
                dosya(kimlik(n)).writeText("%PDF-")
                yaz(PdfDepo.Kayit(kimlik(n), "Ders notu $n", n.toLong()))
            }
            kucukResimYaz(kimlik(2), resim(0xFFF2F0EA.toInt()))
        }
        for ((ad, boy, tema, dil) in listOf(
            listOf("obsidyen", "w411dp-h891dp-port", "obsidyen", "tr"), listOf("gece", "w411dp-h891dp-port", "gece", "tr"), listOf("kagit", "w411dp-h891dp-port", "kagit", "tr"),
            listOf("studyo", "w360dp-h740dp-port", "studyo", "en"), listOf("kontrast", "w411dp-h891dp-port", "kontrast", "tr"), listOf("dar", "w320dp-h640dp-port", "obsidyen", "en"),
            listOf("yatay", "w891dp-h411dp-land", "obsidyen", "tr"), listOf("tablet", "w800dp-h1280dp-port", "kagit", "tr"), listOf("tablet-yatay", "w1280dp-h800dp-land", "obsidyen", "tr"),
        )) {
            RuntimeEnvironment.setQualifiers("$boy-320dpi")
            c.tercih().edit().putString("tema", tema).putString("dil", dil).commit()
            Dil.sec(c)
            T.sec(c)
            val a = ac()
            val m = menu(a)
            val yerler = moduller(a)
            for (v in yerler) assertTrue("$ad: ${v.contentDescription} taşıyor", v.left >= 0 && v.right <= m.width && v.bottom <= m.height)
            for ((i, v) in yerler.withIndex()) for (u in yerler.drop(i + 1)) assertFalse("$ad: üst üste", v.left < u.right && u.left < v.right && v.top < u.bottom && u.top < v.bottom)
            for (v in uclar(a)) assertTrue("$ad: uç taşıyor ya da modülün üstünde", v.bottom <= m.height && yerler.all { it.bottom <= v.top })
            assertEquals(3, uclar(a).size)
            cek(a.window.decorView, ad)
        }
    }
}
