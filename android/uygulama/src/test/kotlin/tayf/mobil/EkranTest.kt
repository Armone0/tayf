// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.net.Uri
import android.os.Looper
import android.view.View
import android.view.ViewGroup
import org.json.JSONObject
import org.junit.Assert.assertEquals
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
import tayf.cekirdek.Ayar
import tayf.cekirdek.Kirp
import tayf.mobil.ayzit.AyzitEkran
import tayf.mobil.ayzit.Tuval
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.T
import tayf.mobil.ortak.tercih
import java.io.File

/** Ekranlar açılıyor, düzenleme saklanıyor, kaydedilen doğru mu? Resimleri build/ekranlar'a koyar. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "tr-rTR-w411dp-h891dp-420dpi")
class EkranTest {
    private val c get() = RuntimeEnvironment.getApplication()
    private val klasor = File(System.getProperty("ekranlar")!!).apply { mkdirs() }
    private lateinit var foto: File

    @Before
    fun hazirla() {
        foto = File(c.cacheDir, "kopek.jpg")
        File("../../tayf/ders_foto/kopek.jpg").copyTo(foto, true)
        Fotograf.coz = { _, u, uzun ->
            val b = BitmapFactory.decodeFile(u.path)
            val k = uzun.toFloat() / maxOf(b.width, b.height)
            if (uzun == 0 || k >= 1) b else Bitmap.createScaledBitmap(b, Math.round(b.width * k), Math.round(b.height * k), true)
        }
    }

    private fun yeniIs(id: String, ayar: Ayar = Ayar.BOS) = Depo(c).yaz(Is(id, Uri.fromFile(foto), "köpek.jpg", 0, ayar))

    private fun ac(id: String): Activity {
        val a = Robolectric.buildActivity(AyzitEkran::class.java, Intent().putExtra(AyzitEkran.ID, id)).setup().get()
        bekle(a) { bul<Kaydirici>(a).isNotEmpty() }
        return a
    }

    /** Arka plandaki çizim bitene kadar ekranın işlerini yürütür. */
    private fun bekle(a: Activity, ms: Int = 15000, kosul: () -> Boolean) {
        val son = System.currentTimeMillis() + ms
        while (true) {
            shadowOf(Looper.getMainLooper()).idle()
            if (kosul()) break
            assertTrue("zaman doldu; kapandı mı: ${a.isFinishing}", System.currentTimeMillis() < son)
            Thread.sleep(20)
        }
    }

    private fun cizilsin(a: Activity) {
        val son = System.currentTimeMillis() + 1500
        bekle(a) { System.currentTimeMillis() > son }
    }

    private inline fun <reified V : View> bul(a: Activity): List<V> = hepsi(a.window.decorView).filterIsInstance<V>()
    private fun hepsi(v: View): List<View> = listOf(v) + if (v is ViewGroup) (0 until v.childCount).flatMap { hepsi(v.getChildAt(it)) } else emptyList()
    private fun tikla(a: Activity, ad: String) =
        assertTrue(ad, hepsi(a.window.decorView).last { it.isClickable && (it.contentDescription == ad || (it as? android.widget.TextView)?.text == ad) }.performClick())

    private fun cek(a: Activity, ad: String) {
        val v = a.window.decorView
        val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
        v.draw(Canvas(b))
        File(klasor, "$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test
    fun `duzenleme bastan sona`() {
        yeniIs("bir")
        val a = ac("bir")
        cizilsin(a)
        cek(a, "1-isik")
        val golge = bul<Kaydirici>(a)[3]
        golge.performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_FORWARD, null)
        assertEquals(10.0, golge.deger, 0.0)
        tikla(a, "Otomatik")
        cizilsin(a)
        for ((ad, dosya) in listOf("Hazır ayar" to "2-hazir", "Renk" to "3-renk", "Detay" to "4-detay", "Kırp" to "5-kirp")) {
            tikla(a, ad)
            cizilsin(a)
            if (ad == "Hazır ayar") {
                tikla(a, "Sinematik")
                cizilsin(a)
                assertEquals("gücü çubuğu", 1, bul<Kaydirici>(a).size)
            }
            if (ad == "Renk") {
                tikla(a, "Renk karışımı")
                cizilsin(a)
                cek(a, "3b-karisim")
                tikla(a, "Renklendirme")
            }
            if (ad == "Kırp") tikla(a, "1:1")
            cizilsin(a)
            cek(a, dosya)
        }
        val k = bul<Tuval>(a).single().kutu
        assertTrue("$k", k != Kirp.TAM)
        tikla(a, "Geri al")
        cizilsin(a)
        assertEquals(Kirp.TAM, Depo(c).oku("bir")!!.ayar.kirp.kutu)
        assertEquals(18.0, Depo(c).oku("bir")!!.ayar["kontrast"], 0.0)
        tikla(a, "İleri al")
        cizilsin(a)
        assertEquals(k, Depo(c).oku("bir")!!.ayar.kirp.kutu)
    }

    @Test
    fun `kaydedilen dosya ayari tasir ve aslina dokunulmaz`() {
        val once = foto.readBytes()
        val i = yeniIs("iki", Ayar.BOS.ile("doygunluk", -100.0).ile(Kirp(don = 1, kutu = listOf(0.0, 0.0, 0.5, 1.0))))
        val asil = BitmapFactory.decodeFile(foto.path)
        val f = File(c.cacheDir, "s.jpg")
        for ((uzun, en, boy) in listOf(Triple(0, asil.height / 2, asil.width), Triple(600, null, 600))) {
            Fotograf.disaAktar(c, i, uzun, f) {}
            val b = BitmapFactory.decodeFile(f.path)
            assertEquals(boy.toDouble(), b.height.toDouble(), 2.0)
            if (en != null) assertEquals(en.toDouble(), b.width.toDouble(), 1.0)
            val p = b.getPixel(b.width / 2, b.height / 2)
            assertTrue("gri değil", maxOf(p shr 16 and 255, p shr 8 and 255, p and 255) - minOf(p shr 16 and 255, p shr 8 and 255, p and 255) <= 6)
        }
        assertTrue(once.contentEquals(foto.readBytes()))
    }

    @Test
    fun `hazir ayar ve listeler saklanir`() {
        val d = Depo(c)
        d.hazirYaz(listOf("Benim" to Ayar.oku(JSONObject("""{"kontrast": 12, "yildiz": 3}"""))))
        assertEquals(12.0, d.hazirlar().single().second["kontrast"], 0.0)
        assertTrue(!d.hazirlar().single().second.tarif().has("yildiz"))
        for (n in 1..4) {
            val i = yeniIs("s$n")
            foto.copyTo(d.kucukResim(i.id), true)
        }
        val a = Robolectric.buildActivity(AnaEkran::class.java).setup().get()
        cek(a, "0-ana")
        tikla(a, "Ayarlar")
        d.hepsi().forEach(d::sil)
        assertEquals(0, d.hepsi().size)
    }

    @Test
    fun `acik tema ve ingilizce`() {
        c.tercih().edit().putString("tema", "kagit").putString("dil", "en").commit()
        Dil.sec(c)
        T.sec(c)
        yeniIs("uc", Ayar.BOS.ile("keskinlik", 40.0))
        val a = ac("uc")
        tikla(a, "Detail")
        cizilsin(a)
        assertEquals("bağlı çubuklar görünür", View.VISIBLE, bul<Kaydirici>(a).first { it.contentDescription == "Sharpening radius" }.visibility)
        cek(a, "6-ingilizce-kagit")
    }

    @Test
    @Config(qualifiers = "tr-rTR-w891dp-h411dp-land-420dpi")
    fun `yan tutunca`() {
        yeniIs("dort")
        val a = ac("dort")
        cizilsin(a)
        cek(a, "7-yatay")
    }
}
