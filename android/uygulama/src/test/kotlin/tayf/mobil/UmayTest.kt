// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.net.Uri
import android.os.Looper
import android.os.SystemClock
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.TextView
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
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
import tayf.cekirdek.umay.Efekt
import tayf.cekirdek.umay.Katman
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Zeka
import tayf.mobil.ortak.tercih
import tayf.mobil.umay.BaslaEkran
import tayf.mobil.umay.Cizer
import tayf.mobil.umay.Resimler
import tayf.mobil.umay.Tuval
import tayf.mobil.umay.UmayDepo
import tayf.mobil.umay.UmayEkran
import tayf.mobil.umay.sablonResmi
import java.io.File

/** Umay: fotoğraf açma, arkasını silme, yazı, çıkartma, şablon, dışa aktarma. Resimleri build/ekranlar'a koyar. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "tr-rTR-w411dp-h891dp-420dpi")
class UmayTest {
    private val c get() = RuntimeEnvironment.getApplication()
    private val klasor = File(System.getProperty("ekranlar")!!).apply { mkdirs() }
    private val asilZeka = Zeka.ac

    @Before
    fun hazirla() {
        Cizer.kur(c)
        Fotograf.coz = { _, u, _ -> BitmapFactory.decodeFile(u.path) }
    }

    @After
    fun topla() {
        Zeka.ac = asilZeka
    }

    private fun bekle(kosul: () -> Boolean) {
        val son = System.currentTimeMillis() + 20000
        do {
            shadowOf(Looper.getMainLooper()).idle()
            if (kosul()) return
            Thread.sleep(20)
        } while (System.currentTimeMillis() < son)
        error("zaman doldu")
    }

    private fun hepsi(v: View): List<View> = listOf(v) + if (v is ViewGroup) (0 until v.childCount).flatMap { hepsi(v.getChildAt(it)) } else emptyList()
    private fun tuval(a: Activity) = hepsi(a.window.decorView).filterIsInstance<Tuval>().first()
    private fun pencere(a: Activity) = ShadowDialog.getLatestDialog()?.takeIf { it.isShowing }?.window?.decorView ?: a.window.decorView

    private fun tikla(a: Activity, ad: String, v: View = a.window.decorView) {
        assertTrue(ad, hepsi(v).last { it.isClickable && (it.contentDescription == ad || (it as? TextView)?.text == ad) }.performClick())
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun cek(v: View, ad: String) {
        val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
        v.draw(Canvas(b))
        File(klasor, "umay-$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    /** Resimler ve küçük resimler yerine otursun. */
    private fun otur(a: UmayEkran) {
        repeat(8) {
            Thread.sleep(60)
            shadowOf(Looper.getMainLooper()).idle()
        }
        cekilir(a)
        bekle { !a.resimler.mesgul }
    }

    private fun cekilir(a: UmayEkran) = tuval(a).draw(Canvas(Bitmap.createBitmap(tuval(a).width, tuval(a).height, Bitmap.Config.ARGB_8888)))

    private fun parmak(a: Activity, vararg n: Pair<Float, Float>) {
        val t = SystemClock.uptimeMillis()
        val v = tuval(a)
        fun yolla(tur: Int, p: Pair<Float, Float>, i: Int) = MotionEvent.obtain(t, t + i * 16, tur, p.first, p.second, 0).let { v.dispatchTouchEvent(it); it.recycle() }
        yolla(MotionEvent.ACTION_DOWN, n[0], 0)
        n.drop(1).forEachIndexed { i, p -> yolla(MotionEvent.ACTION_MOVE, p, i + 1) }
        yolla(MotionEvent.ACTION_UP, n.last(), n.size)
        shadowOf(Looper.getMainLooper()).idle()
    }

    /** Açık gri, düz arkada koyu bir insan gibi: daire baş, kutu gövde. */
    private fun fotograf(ad: String = "foto", renkli: Boolean = true): Uri {
        val b = Bitmap.createBitmap(900, 1200, Bitmap.Config.ARGB_8888)
        val k = Canvas(b)
        k.drawColor(0xFFDDE3EA.toInt())
        val p = Paint(Paint.ANTI_ALIAS_FLAG)
        p.color = if (renkli) 0xFF2F6F9F.toInt() else Color.BLACK
        k.drawRoundRect(200f, 560f, 700f, 1300f, 160f, 160f, p)
        p.color = 0xFFC98A62.toInt()
        k.drawCircle(450f, 380f, 170f, p)
        val f = File(c.cacheDir, "$ad.png")
        f.outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
        return Uri.fromFile(f)
    }

    private fun ac(kur: Intent.() -> Unit): UmayEkran {
        val a = Robolectric.buildActivity(UmayEkran::class.java, Intent(c, UmayEkran::class.java).apply(kur)).setup().get()
        bekle { a.hazirMi && tuval(a).width > 0 }
        return a
    }

    private fun piksel(a: UmayEkran, x: Double, y: Double): Int {
        val r = Resimler(a.depo, a.id, 1200, true)
        return Cizer.resme(a.b, r, 1200).let { it.getPixel((x * it.width).toInt(), (y * it.height).toInt()) }.also { r.kapat() }
    }

    @Test
    fun `fotograf acilir, arkasi silinir, firca geri getirir`() {
        val a = ac { data = fotograf() }
        assertEquals(1200 to 900, a.b.boy to a.b.en)
        assertEquals("fotoğraf seçili açılır", 1, tuval(a).secili)
        assertFalse(a.b.saydam)
        otur(a)
        cek(a.window.decorView, "1-fotograf")
        tikla(a, "Arka plan")
        cek(a.window.decorView, "2-arkaplan")
        tikla(a, "Düz zemini sil")
        bekle { a.secili!!.maske.isNotEmpty() }
        assertTrue(a.b.saydam)
        assertEquals(0, Color.alpha(piksel(a, 0.05, 0.05)))
        assertEquals(255, Color.alpha(piksel(a, 0.5, 0.33)))
        otur(a)
        cek(a.window.decorView, "3-silindi")
        // Fırçayla geri getirme: sol üst köşe
        tikla(a, "Fırçayla düzelt")
        tikla(a, "Geri getir")
        val once = a.secili!!.maske
        parmak(a, 150f to 150f, 300f to 250f, 420f to 300f)
        bekle { a.secili!!.maske != once }
        cek(a.window.decorView, "4-firca")
        tikla(a, "Bitti")
        tikla(a, "Geri al")
        assertEquals(once, a.secili!!.maske)
        tikla(a, "Geri al")
        assertEquals("", a.secili!!.maske)
        assertFalse(a.b.saydam)
    }

    @Test
    fun `kisi ayrilir, arkasi bulaniklasir`() {
        Zeka.ac = { _, _, f -> f { x -> FloatArray(x.size * 2).also { y -> for (i in 0 until x.size / 3) y[i * 6 + if (i % 256 in 60..195 && i / 256 > 50) 2 else 0] = 20f } } }
        val a = ac { data = fotograf("kisi") }
        tikla(a, "Arka plan")
        tikla(a, "Arkayı bulanıklaştır")
        bekle { a.b.katmanlar.size == 2 }
        assertEquals(Efekt.BULANIK, a.b.katmanlar[0].efekt)
        assertTrue(a.b.katmanlar[0].maske.isEmpty() && a.b.katmanlar[1].maske.isNotEmpty())
        assertEquals("birlikte taşınırlar", 2, a.b.uyeler(a.b.katmanlar[1].id).size)
        otur(a)
        cek(a.window.decorView, "5-bulanik")
    }

    @Test
    fun `filtre, efekt ve ayar`() {
        val a = ac { data = fotograf("filtre") }
        otur(a)
        tikla(a, "Filtre")
        otur(a)
        cek(a.window.decorView, "6-filtre")
        val once = piksel(a, 0.5, 0.33)
        tikla(a, "Siyah beyaz")
        assertEquals("Siyah beyaz", a.secili!!.filtre)
        piksel(a, 0.5, 0.33).let { assertTrue(Color.red(it) - Color.blue(it) in -3..3) }
        tikla(a, "Yok")
        assertEquals(once, piksel(a, 0.5, 0.33))
        tikla(a, "Efekt")
        otur(a)
        for ((ad, guc) in Efekt.HEPSI) {
            tikla(a, ad)
            assertEquals(ad to guc, a.secili!!.efekt to a.secili!!.efektGuc)
        }
        tikla(a, "Noktalı baskı")
        otur(a)
        cek(a.window.decorView, "7-efekt")
        tikla(a, "Ayarla")
        cek(a.window.decorView, "8-ayar")
        tikla(a, "Kırp")
        tikla(a, "1:1")
        assertEquals("sayfa da kırpılır", a.b.en, a.b.boy)
        otur(a)
        cek(a.window.decorView, "9-kirp")
    }

    /** Alt menüde ve seçeneklerde hiçbir ad kesilmez; yazısı büyütülmüş dar telefonda da. */
    @Test
    fun `adlar sigar`() {
        val kesik = mutableSetOf<String>()
        for ((dil, buyutme) in listOf("tr" to 1f, "en" to 1f, "tr" to 1.3f)) {
            RuntimeEnvironment.setQualifiers("w360dp-h740dp-port-420dpi")
            RuntimeEnvironment.setFontScale(buyutme)
            c.tercih().edit().putString("dil", dil).commit()
            Dil.sec(c)
            for (foto in listOf(true, false)) {
                val a = ac { if (foto) setData(fotograf()) else putExtra(UmayEkran.EN, 1080).putExtra(UmayEkran.BOY, 1350) }
                if (!foto) {
                    tikla(a, tayf.mobil.ortak.c("Yazı"))
                    hepsi(a.window.decorView).filterIsInstance<EditText>().first().setText("Deneme")
                    tikla(a, tayf.mobil.ortak.c("Tamam"))
                } else tuval(a).sec(a.b.katmanlar.last().id)
                for (panel in if (foto) listOf("Filtre", "Efekt", "Çerçeve", "Kenar ve gölge") else listOf("Stil", "Biçim", "Karışım")) {
                    tikla(a, tayf.mobil.ortak.c(panel))
                    otur(a)
                    for (v in hepsi(a.window.decorView)) if (v is TextView && v.isShown && !v.text.startsWith(tayf.mobil.ortak.c("Tasarım")) && v.layout != null && (0 until v.layout.lineCount).any { v.layout.getEllipsisCount(it) > 0 }) kesik += "$dil $buyutme: ${v.text}"
                    if (panel == "Biçim") cek(a.window.decorView, "30-sigar-$dil-$buyutme")
                }
            }
        }
        assertEquals(emptySet<String>(), kesik)
    }

    @Test
    fun `yazi eklenir, stili degisir, tasinir, saklanir`() {
        val a = ac { putExtra(UmayEkran.EN, 1080).putExtra(UmayEkran.BOY, 1350) }
        cek(a.window.decorView, "10-bos")
        tikla(a, "Yazı")
        hepsi(a.window.decorView).filterIsInstance<EditText>().first().setText("Merhaba\ndünya")
        cek(a.window.decorView, "11-yazarken")
        tikla(a, "Tamam")
        val k = a.secili!!
        assertEquals("Merhaba\ndünya", k.metin)
        assertTrue(k.en > 200 && k.boy > k.punto * 1.8)
        otur(a)
        cek(a.window.decorView, "12-stil")
        tikla(a, "Kesme kâğıt")
        assertTrue(a.secili!!.kontur > 0)
        tikla(a, "Biçim")
        val once = a.secili!!
        tikla(a, "BÜYÜK HARF")
        assertEquals("metin değişmez", "Merhaba\ndünya", a.secili!!.metin)
        assertTrue(a.secili!!.buyuk && a.secili!!.en > once.en)
        cek(a.window.decorView, "13-bicim")
        tikla(a, "BÜYÜK HARF")
        assertEquals("yeniden basınca geri döner", once, a.secili)
        tikla(a, "Renk")
        cek(a.window.decorView, "14-renk")
        tikla(a, "Yazı tipi")
        tikla(a, "Pacifico")
        assertEquals("Pacifico", a.secili!!.font)
        // Sürükleme: ortadan yukarı
        val t = tuval(a)
        val y0 = a.secili!!.y
        parmak(a, t.width / 2f to t.height * 0.46f, t.width / 2f to t.height * 0.4f, t.width / 2f to t.height * 0.25f)
        assertTrue(a.secili!!.y < y0 - 50)
        // Boş bırakılan yeni yazı iz bırakmaz
        tikla(a, "Ekle")
        val n = a.b.katmanlar.size
        tikla(a, "Yazı")
        tikla(a, "Tamam")
        assertEquals(n, a.b.katmanlar.size)
        val b = a.b
        val kayit = a.id
        org.robolectric.util.ReflectionHelpers.callInstanceMethod<Any?>(a, "onPause")
        bekle { UmayDepo(c).bilgi(kayit) != null && UmayDepo(c).kucukResim(kayit).exists() }
        assertEquals(b, UmayDepo(c).oku(kayit))
        val a2 = ac { putExtra(UmayEkran.ID, kayit) }
        assertEquals(b, a2.b)
    }

    @Test
    fun `cikartma, zemin, katmanlar, disa aktarma`() {
        val a = ac { putExtra(UmayEkran.EN, 1080).putExtra(UmayEkran.BOY, 1080) }
        tikla(a, "Çıkartma")
        otur(a)
        cek(a.window.decorView, "15-cikartma")
        tikla(a, "Gülen güneş")
        assertEquals(Katman.OGE, a.secili!!.tur)
        cek(a.window.decorView, "16-eklendi")
        tikla(a, "Çoğalt")
        assertEquals(2, a.b.katmanlar.size)
        tikla(a, "Ekle")
        tikla(a, "Zemin")
        tikla(a, "#ffd166")
        assertEquals("#ffd166", a.b.zemin.renk)
        cek(a.window.decorView, "17-zemin")
        tikla(a, "Katmanlar")
        cek(pencere(a), "18-katmanlar")
        ShadowDialog.getLatestDialog().dismiss()
        tikla(a, "Zemin")
        tikla(a, "Zemin")
        tikla(a, "Saydam")
        assertTrue(a.b.saydam)
        tikla(a, "Dışa aktar")
        cek(pencere(a), "19-aktar")
        ShadowDialog.getLatestDialog().dismiss()
        a.aktar(true, 2.0, true)
        val f = File(File(c.cacheDir, "paylas"), "Tasarım 1.png")
        bekle { shadowOf(a).peekNextStartedActivity() != null }
        val s = BitmapFactory.decodeFile(f.path)
        assertEquals(2160, s.width)
        assertEquals(0, Color.alpha(s.getPixel(3, 3)))
    }

    @Test
    fun `sablonlar cizilir, sablondan baslanir`() {
        val L = Cizer.malzeme.sablonlar
        val en = 270
        val tuvalB = Bitmap.createBitmap(en * 9, 560 * 4, Bitmap.Config.ARGB_8888)
        val k = Canvas(tuvalB).apply { drawColor(Color.DKGRAY) }
        L.forEachIndexed { i, s ->
            val b = sablonResmi(Cizer.sablon(s), if (s.boy > s.en) 540 else 260)
            k.drawBitmap(b, (i % 9 * en + 5).toFloat(), (i / 9 * 560 + 5).toFloat(), null)
        }
        File(klasor, "umay-20-sablonlar.png").outputStream().use { tuvalB.compress(Bitmap.CompressFormat.PNG, 100, it) }
        val d = Robolectric.buildActivity(BaslaEkran::class.java).setup().get()
        repeat(60) {
            Thread.sleep(50)
            shadowOf(Looper.getMainLooper()).idle()
        }
        cek(d.window.decorView, "21-basla")
        tikla(d, "Yolculuk")
        val i = shadowOf(d).nextStartedActivity
        val a = ac { putExtras(i) }
        assertEquals(1080 to 1920, a.b.en to a.b.boy)
        // Örnek manzaranın yerine fotoğraf
        val foto = a.b.katmanlar.first { it.tur == Katman.FOTO }
        tuval(a).sec(foto.id)
        otur(a)
        cek(a.window.decorView, "22-sablon")
        a.fotoSec(foto.id.toString())
        a.fotoKoy(a.depo.fotoAl(a.id, fotograf("yerine")))
        assertNotEquals("", a.b.bul(foto.id)!!.resim)
        otur(a)
        cek(a.window.decorView, "23-sablon-foto")
    }
}
