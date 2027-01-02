// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Looper
import android.view.View
import android.view.ViewGroup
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
import tayf.cekirdek.umay.Belge
import tayf.mobil.akana.AkanaEkran
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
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
    private fun moduller(a: AnaEkran) = menu(a).let { m -> (0 until m.childCount).map(m::getChildAt) }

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
        val d = UmayDepo(c)
        for (i in 1..3) {
            d.yaz("$i", "Tasarım $i", Belge(300, 300))
            d.kucukResimYaz("$i", Bitmap.createBitmap(90, 90, Bitmap.Config.ARGB_8888).apply { eraseColor(0xFF6D8BA3.toInt()) })
        }
        val klasor = File(System.getProperty("ekranlar")!!).apply { mkdirs() }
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
            val kok = a.window.decorView
            val b = Bitmap.createBitmap(kok.width, kok.height, Bitmap.Config.ARGB_8888)
            kok.draw(Canvas(b))
            File(klasor, "ana-$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }
}
