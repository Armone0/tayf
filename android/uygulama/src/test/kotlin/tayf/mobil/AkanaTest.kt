// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.HardwareRenderer
import android.graphics.PixelFormat
import android.graphics.RenderNode
import android.hardware.HardwareBuffer
import android.media.ImageReader
import android.net.Uri
import android.os.Looper
import android.os.SystemClock
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.EditText
import android.widget.TextView
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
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
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.Dosya
import tayf.cekirdek.tahta.cerceveIci
import tayf.cekirdek.tahta.N
import tayf.mobil.akana.AkanaEkran
import tayf.mobil.akana.Harita
import tayf.mobil.akana.Cizer
import tayf.mobil.akana.Gorunum
import tayf.mobil.akana.TahtaDepo
import tayf.mobil.akana.Yazi
import tayf.mobil.ortak.Fotograf
import java.io.ByteArrayInputStream
import java.io.File
import kotlin.math.abs

/** Akana: parmakla çizme, seçme, yazma, saklama. Resimleri build/ekranlar'a koyar. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [35], qualifiers = "tr-rTR-w411dp-h891dp-420dpi")
class AkanaTest {
    private val c get() = RuntimeEnvironment.getApplication()
    private val klasor = File(System.getProperty("ekranlar")!!).apply { mkdirs() }

    @Before
    fun hazirla() {
        Yazi.kur(c)
        Fotograf.coz = { _, u, _ -> BitmapFactory.decodeFile(u.path) }
    }

    private fun ac(i: Intent = AkanaEkran.yeni(c)): AkanaEkran {
        val a = Robolectric.buildActivity(AkanaEkran::class.java, i).setup().get()
        bekle { bul<Gorunum>(a).width > 0 && metinler(a).any { it == "Dışa aktar" } }
        return a
    }

    private fun bekle(kosul: () -> Boolean) {
        val son = System.currentTimeMillis() + 10000
        do {
            shadowOf(Looper.getMainLooper()).idle()
            if (kosul()) return
            Thread.sleep(20)
        } while (System.currentTimeMillis() < son)
        error("zaman doldu")
    }

    private fun sure(ms: Long) {
        Thread.sleep(150)
        shadowOf(Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(ms))
    }

    private fun hepsi(v: View): List<View> = listOf(v) + if (v is ViewGroup) (0 until v.childCount).flatMap { hepsi(v.getChildAt(it)) } else emptyList()
    private inline fun <reified V : View> bul(a: Activity) = hepsi(a.window.decorView).filterIsInstance<V>().first()
    private fun metinler(a: Activity) = hepsi(a.window.decorView).filterIsInstance<TextView>().map { it.text.toString() }

    private fun tikla(a: Activity, ad: String) {
        assertTrue(ad, hepsi(a.window.decorView).last { it.isClickable && it.isShown && (it.contentDescription == ad || (it as? TextView)?.text == ad) }.performClick())
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun cek(a: Activity, ad: String) {
        val v = a.window.decorView
        val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
        v.draw(Canvas(b))
        File(klasor, "akana-$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    /** Telefondaki gibi, ekran kartı yolundan çizer: Gorunum'un katmanları yalnız orada kullanılır. */
    private inner class Kart(val g: Gorunum) {
        private val oku = ImageReader.newInstance(g.width, g.height, PixelFormat.RGBA_8888, 2, HardwareBuffer.USAGE_GPU_COLOR_OUTPUT or HardwareBuffer.USAGE_CPU_READ_OFTEN)
        private val dugum = RenderNode("deneme").apply { setPosition(0, 0, g.width, g.height) }
        private val cizen = HardwareRenderer().apply {
            setSurface(oku.surface)
            setContentRoot(dugum)
        }

        fun ciz(): Bitmap {
            g.draw(dugum.beginRecording())
            dugum.endRecording()
            cizen.createRenderRequest().setWaitForPresent(true).syncAndDraw()
            return oku.acquireNextImage().use { r ->
                val p = r.planes[0]
                Bitmap.createBitmap(p.rowStride / p.pixelStride, g.height, Bitmap.Config.ARGB_8888).apply { copyPixelsFromBuffer(p.buffer) }
            }
        }
    }

    private fun ayniMi(ad: String, kart: Kart) {
        val g = kart.g
        val k = kart.ciz()
        val y = Bitmap.createBitmap(g.width, g.height, Bitmap.Config.ARGB_8888).also { g.draw(Canvas(it)) }
        File(klasor, "akana-kart-$ad.png").outputStream().use { k.compress(Bitmap.CompressFormat.PNG, 100, it) }
        var fark = 0
        var dolu = 0
        val zemin = y.getPixel(1, 1)
        for (j in 0 until g.height step 2) for (i in 0 until g.width step 2) {
            val (p, q) = k.getPixel(i, j) to y.getPixel(i, j)
            if (q != zemin) dolu++
            if (abs((p shr 8 and 255) - (q shr 8 and 255)) > 90) fark++
        }
        assertTrue("$ad: $fark / $dolu", dolu > 500 && fark < dolu / 20)
    }

    @Test
    fun `ekran karti katmanlari`() {
        val a = ac()
        val g = Kart(bul<Gorunum>(a))
        parmak(a, 150f to 700f, 900f to 760f)
        tikla(a, "Şekil")
        parmak(a, 120f to 250f, 480f to 480f)
        tikla(a, "Ok")
        parmak(a, 300f to 360f, 800f to 1100f)
        tikla(a, "Kalem")
        ayniMi("1-durgun", g)
        parmak(a, 200f to 900f, 900f to 1300f)
        ayniMi("2-sona-eklenen", g)
        tikla(a, "Seç")
        parmak(a, 120f to 350f, 300f to 600f, kaldir = false)  // kutu sürükleniyor, oku peşinde
        ayniMi("3-suruklerken", g)
        parmak(a, 1000f to 200f, 900f to 300f, kaldir = false)  // tahta kayıyor
        ayniMi("4-kayarken", g)
        parmak(a, 1000f to 200f, 500f to 100f)
        ayniMi("5-uzaga", g)
        tikla(a, "Geri al")
        ayniMi("6-geri", g)
    }

    private fun parmak(a: Activity, vararg yol: Pair<Float, Float>, adim: Int = 8, kaldir: Boolean = true) {
        val g = bul<Gorunum>(a)
        val t = SystemClock.uptimeMillis()
        fun gonder(tur: Int, x: Float, y: Float) = MotionEvent.obtain(t, SystemClock.uptimeMillis(), tur, x, y, 0).let { g.dispatchTouchEvent(it); it.recycle() }
        gonder(MotionEvent.ACTION_DOWN, yol[0].first, yol[0].second)
        for ((p, q) in yol.toList().zipWithNext()) for (i in 1..adim) {
            SystemClock.setCurrentTimeMillis(SystemClock.uptimeMillis() + 8)
            gonder(MotionEvent.ACTION_MOVE, p.first + (q.first - p.first) * i / adim, p.second + (q.second - p.second) * i / adim)
        }
        if (kaldir) gonder(MotionEvent.ACTION_UP, yol.last().first, yol.last().second)
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun b(a: Activity) = bul<Gorunum>(a).b

    @Test
    fun `cizip tasima bastan sona`() {
        val a = ac()
        parmak(a, 150f to 1500f, 300f to 1380f, 420f to 1520f, 600f to 1400f, 800f to 1500f)
        assertEquals(listOf("kalem"), b(a).ogeler.map { it.tur })
        cek(a, "1-kalem")
        tikla(a, "Şekil")
        parmak(a, 120f to 250f, 480f to 480f)
        assertEquals("sec", bul<Gorunum>(a).arac)
        val kutu = b(a).ogeler.last()
        assertEquals("kutu", kutu.tur)
        assertEquals(setOf(kutu.id), bul<Gorunum>(a).secim)
        tikla(a, "Yazısını yaz")
        bul<EditText>(a).setText("Fikir")
        cek(a, "2-yazi")
        tikla(a, "Tamam")
        assertEquals("Fikir", b(a).ogeler.last().metin)
        tikla(a, "Görünüm")
        tikla(a, "Sarı")
        assertEquals("#6b5120", b(a).ogeler.last().dolgu)
        cek(a, "3-gorunum")
        tikla(a, "Şekil")
        tikla(a, "Elips")
        parmak(a, 600f to 700f, 950f to 950f)
        tikla(a, "Ok")
        parmak(a, 300f to 360f, 775f to 820f)
        val ok = b(a).ogeler.last()
        assertEquals("ok iki şekle bağlandı", listOf(kutu.id, b(a).ogeler[2].id), listOf(ok.bas?.id, ok.son?.id))
        // Elipsi taşı: ok peşinden gider. Kenarından tutulur, içi boştur
        val once = ok.mutlak.last()
        bul<Gorunum>(a).secimYaz(emptySet())
        parmak(a, 900f to 800f, 900f to 1100f)
        assertTrue("ok uydu", b(a).ogeler.last().mutlak.last().y > once.y + 50)
        tikla(a, "Geri al")
        assertEquals(ok, b(a).ogeler.last())
        tikla(a, "İleri al")
        tikla(a, "Not")
        parmak(a, 300f to 800f)
        bul<EditText>(a).setText("Süt ve ekmek al, sonra kütüphaneye uğra")
        tikla(a, "Tamam")
        assertTrue(b(a).ogeler.last().kagit)
        cek(a, "4-hepsi")
        // Silgi kalem izinin üstünden
        tikla(a, "Silgi")
        parmak(a, 500f to 1300f, 500f to 1600f)
        assertTrue(b(a).ogeler.none { it.tur == "kalem" })
        a.finish()
    }

    private fun pencerede(ad: String) {
        val v = org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView
        assertTrue(ad, hepsi(v).last { it.isClickable && (it.contentDescription == ad || (it as? TextView)?.text == ad) }.performClick())
        shadowOf(Looper.getMainLooper()).idle()
    }

    private fun pencereCek(ad: String) {
        val v = org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView
        v.measure(View.MeasureSpec.makeMeasureSpec(1080, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(4000, View.MeasureSpec.AT_MOST))
        v.layout(0, 0, v.measuredWidth, v.measuredHeight)
        val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
        v.draw(Canvas(b))
        File(klasor, "akana-$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun sekil(a: Activity, ad: String, bas: Pair<Float, Float>, son: Pair<Float, Float>) {
        tikla(a, "Şekil")
        tikla(a, ad)
        parmak(a, bas, son)
    }

    @Test
    fun `hizaya gelir, kilavuz kapaninca gelmez`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        sekil(a, "Kutu", 100f to 300f, 400f to 500f)
        sekil(a, "Elips", 500f to 700f, 800f to 900f)
        fun sol() = b(a).ogeler[1].x - b(a).ogeler[0].x
        g.secimYaz(emptySet())
        parmak(a, 502f to 800f, 302f + 7f - 200f to 1000f, kaldir = false)
        assertEquals("sol kenarlar aynı hizada", 0.0, sol(), 1e-6)
        cek(a, "7-kilavuz")
        g.yaz(b(a))
        tikla(a, "Geri al").also { tikla(a, "İleri al") }
        g.kilavuzlu = false
        parmak(a, 502f to 800f, 109f to 1000f)
        assertTrue("${sol()}", abs(sol()) > 1)
        g.oturtma = true
        tikla(a, "Çizgi")
        parmak(a, 333f to 1200f, 777f to 1400f)
        for (p in b(a).ogeler.last().mutlak) for (v in listOf(p.x, p.y)) assertEquals(0.0, abs(v % 20.0).let { minOf(it, 20 - it) }, 1e-6)
    }

    @Test
    fun `fosforlu kalem ve sekli duzeltme`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        tikla(a, "Fosforlu kalem")
        cek(a, "8-fosforlu")
        parmak(a, 150f to 600f, 900f to 600f)
        b(a).ogeler.last().let { assertEquals(listOf("#ffe100", 12.0, 0.4), listOf(it.cizgi, it.kalinlik, it.opaklik)) }
        tikla(a, "Fosforlu kalem")
        assertEquals(1.0, g.stil.opaklik, 0.0)
        g.duzelt = true
        parmak(a, 200f to 800f, 800f to 810f, 790f to 1200f, 210f to 1190f, 204f to 812f)
        assertEquals("kutu", b(a).ogeler.last().tur)
        tikla(a, "Geri al")
        assertEquals("kalem", b(a).ogeler.last().tur)
        g.duzelt = false
    }

    @Test
    fun `hazir sekil, pano, hizala, cevir, olcu`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        tikla(a, "Seç")
        tikla(a, "Hazır şekiller")
        pencereCek("9-hazir")
        pencerede("Veritabanı")
        assertEquals(2, b(a).ogeler.size)
        assertEquals(2, g.secim.size)
        tikla(a, "Öğe işlemleri")
        pencereCek("10-islemler")
        pencerede("Kopyala")
        parmak(a, 900f to 300f)
        a.bosaBasildi(tayf.cekirdek.tahta.N(900.0, 400.0))
        pencerede("Yapıştır")
        assertEquals(4, b(a).ogeler.size)
        g.secimYaz(b(a).ogeler.map { it.id }.toSet())
        tikla(a, "Hizala ve dağıt")
        pencereCek("11-hizala")
        pencerede("Sola hizala")
        assertEquals(b(a).ogeler[0].x, b(a).ogeler[2].x, 1e-6)
        tikla(a, "Öğe işlemleri")
        pencerede("Dikey çevir")
        g.secimYaz(setOf(b(a).ogeler[0].id))
        tikla(a, "Öğe işlemleri")
        pencerede("Yer ve ölçü...")
        pencereCek("12-olcu")
        pencerede("Uygula")
        tikla(a, "Hazır şekiller".also { g.secimYaz(emptySet()) })
        pencerede("Zihin haritası")
        assertTrue(b(a).ogeler.size > 20)
        cek(a, "13-zihin")
        tikla(a, "Diğer")
        pencereCek("15-diger")
        pencerede("Zemin ve kılavuzlar...")
        pencereCek("14-zemin")
        pencerede("Noktalı zemin")
        assertFalse(g.izgara)
        pencerede("Noktalı zemin")
        tikla(a, "Dışa aktar")
        pencereCek("16-aktar")
    }

    @Test
    fun `cerceve, sunum, secileni aktarma`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        sekil(a, "Kutu", 150f to 400f, 350f to 500f)
        g.secimYaz(emptySet())
        sekil(a, "Çerçeve", 100f to 300f, 900f to 800f)
        val f = b(a).ogeler.last()
        assertEquals(listOf("cerceve", "Çerçeve 1", "#8a9099"), listOf(f.tur, f.metin, f.cizgi))
        cek(a, "17-cerceve")
        sekil(a, "Çerçeve", 100f to 900f, 900f to 1400f)
        a.onBackPressed()
        tikla(a, "Diğer")
        pencereCek("18-diger")
        pencerede("Sunumu başlat")
        val s = a.acikSunum!!.gorunum
        s.layout(0, 0, 1080, 2100)
        val r = Bitmap.createBitmap(1080, 2100, Bitmap.Config.ARGB_8888)
        fun dokun(x: Float, sonra: Float = x) {
            val t = SystemClock.uptimeMillis()
            for ((tur, yer) in listOf(MotionEvent.ACTION_DOWN to x, MotionEvent.ACTION_MOVE to sonra, MotionEvent.ACTION_UP to sonra)) s.dispatchTouchEvent(MotionEvent.obtain(t, t, tur, yer, 900f, 0))
        }
        dokun(300f, 800f)
        assertEquals(0, s.no)
        s.draw(Canvas(r))
        File(klasor, "akana-19-sunum.png").outputStream().use { r.compress(Bitmap.CompressFormat.PNG, 100, it) }
        dokun(800f)
        assertEquals(1, s.no)
        dokun(800f)
        assertEquals("sonda kalır", 1, s.no)
        dokun(100f)
        assertEquals(0, s.no)
        val c = b(a).ogeler[1]
        val resim = Cizer.resme(b(a).cerceveIci(c), "#ffffff", 1.0, 4096, tayf.cekirdek.tahta.Kutu(c.x, c.y, c.x + c.w, c.y + c.h))
        assertEquals(c.w, resim.width.toDouble(), 1.0)
    }

    @Test
    fun `nokta nokta cizgi`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        tikla(a, "Çizgi")
        for ((x, y) in listOf(200f to 400f, 600f to 400f, 600f to 800f)) parmak(a, x to y)
        assertTrue(g.cokluMu)
        cek(a, "20-nokta")
        tikla(a, "Geri al")
        parmak(a, 700f to 900f)
        tikla(a, "Bitir")
        assertEquals(3, b(a).ogeler.single().noktalar.size)
        assertEquals("sec", g.arac)
        tikla(a, "Geri al")
        assertTrue("tek adımda geri alınır", b(a).ogeler.isEmpty())
        tikla(a, "Çizgi")
        for ((x, y) in listOf(200f to 400f, 600f to 400f, 600f to 800f, 205f to 402f)) parmak(a, x to y)
        assertFalse(g.cokluMu)
        assertTrue("başladığı yere dönen kapanır", b(a).ogeler.single().kapali)
    }

    @Test
    fun `resim kirpma`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        a.resimKoy(TahtaDepo(c).foto(Uri.fromFile(File(c.cacheDir, "k.jpg").also { File("../../tayf/ders_foto/kopek.jpg").copyTo(it, true) })))
        val o = b(a).ogeler.single()
        tikla(a, "Resmi kırp")
        cek(a, "21-kirpma")
        val k = g.ekranda(tayf.cekirdek.tahta.N(o.x + o.w, o.y + o.h / 2))
        parmak(a, k.first + 10f to k.second, k.first - 90f to k.second)
        val y = b(a).ogeler.single()
        assertTrue(y.w < o.w && y.h == o.h && y.kirp!!.x1 < 1 && y.kirp!!.x0 == 0.0)
        cek(a, "22-kirpildi")
        tikla(a, "Kırpmayı geri al")
        assertEquals(null, b(a).ogeler.single().kirp)
        tikla(a, "Bitti")
        assertEquals(null, g.kirpma)
    }

    @Test
    fun `arama, liste, baglanti, harita, renk`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        tikla(a, "Seç")
        tikla(a, "Hazır şekiller")
        pencerede("Haftalık plan")
        tikla(a, "Diğer")
        pencerede("Tahtada ara...")
        hepsi(a.window.decorView).filterIsInstance<EditText>().last().setText("pazar")
        assertEquals(1, g.secim.size)
        assertTrue(metinler(a).contains("1/2"))
        cek(a, "23-ara")
        tikla(a, "Aramayı kapat")
        tikla(a, "Diğer")
        pencerede("Öğe listesi...")
        pencereCek("24-liste")
        pencerede("Cuma")
        val no = g.secim.first()
        tikla(a, "Öğe işlemleri")
        pencerede("Bağlantı...")
        pencereCek("25-baglanti")
        val kutu = hepsi(org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView).filterIsInstance<EditText>().single()
        kutu.setText("javascript:alert(1)")
        pencerede("Kaydet")
        assertEquals("", b(a).ogeler.first { it.id == no }.adres)
        kutu.setText("ornek.com/a")
        pencerede("Kaydet")
        val o = b(a).ogeler.first { it.id == no }
        assertEquals("https://ornek.com/a", o.adres)
        a.baglantiyaGit(o)
        assertEquals("https://ornek.com/a", shadowOf(a).nextStartedActivity.dataString)
        a.baglantiyaGit(o.copy(adres = "dosya:C:\\a.exe"))
        assertNull(shadowOf(a).nextStartedActivity)
        val h = bul<Harita>(a)
        g.hepsiniSigdir()
        h.uyar()
        assertEquals(View.INVISIBLE, h.visibility)
        g.ortala(tayf.cekirdek.tahta.N(0.0, 0.0))
        h.uyar()
        assertEquals(View.VISIBLE, h.visibility)
        sure(200)
        cek(a, "26-harita")
        tikla(a, "Kalem")
        tikla(a, "Başka renk")
        pencereCek("27-renk")
        hepsi(org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView).filterIsInstance<EditText>().single().setText("#123abc")
        pencerede("Uygula")
        assertEquals("#123abc", g.stil.cizgi)
    }

    @Test
    fun `bicimler ve kendi sekillerin`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        a.resimKoy(TahtaDepo(c).foto(Uri.fromFile(File(c.cacheDir, "k.jpg").also { File("../../tayf/ders_foto/kopek.jpg").copyTo(it, true) })))
        sekil(a, "Kutu", 100f to 300f, 400f to 500f)
        a.yaz(b(a).ogeler.last(), b(a).ogeler.last().orta)
        bul<EditText>(a).setText("Ağ & çiğ <b>")
        tikla(a, "Tamam")
        sekil(a, "Ok", 400f to 400f, 900f to 300f)
        a.yaz(b(a).ogeler.last(), b(a).ogeler.last().orta)
        bul<EditText>(a).setText("evet")
        tikla(a, "Tamam")
        sekil(a, "Çerçeve", 60f to 200f, 700f to 600f)
        fun yaz(i: AkanaEkran.Aktarma) = java.io.ByteArrayOutputStream().also { a.yazdir(i, b(a), g.secim, it) }.toByteArray()
        val svg = String(yaz(AkanaEkran.Aktarma("svg")))
        File(klasor, "akana-28.svg").writeText(svg)
        val kok = javax.xml.parsers.DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(ByteArrayInputStream(svg.toByteArray())).documentElement
        assertEquals("svg", kok.tagName)
        assertTrue(kok.getElementsByTagName("path").length > 5 && kok.getElementsByTagName("image").length == 1)
        assertEquals("<rect yok: arkası saydam", 0, Regex("<rect x=").findAll(String(yaz(AkanaEkran.Aktarma("svg", secili = true, saydam = true)))).count())
        val ex = String(yaz(AkanaEkran.Aktarma("excalidraw")))
        val u = Uri.parse("content://ornek/Plan.excalidraw")
        shadowOf(c.contentResolver).registerInputStream(u, ByteArrayInputStream(ex.toByteArray()))
        val geri = TahtaDepo(c).gelen(u)
        assertEquals(0, geri.eksik)
        assertEquals(b(a).ogeler.map { it.tur to it.metin }, geri.b.ogeler.map { it.tur to it.metin })
        assertEquals(Dosya.yaz(b(a)), String(yaz(AkanaEkran.Aktarma("tht"))))
        a.cerceveSayfalari(b(a)).single().let { s ->  // PDF yazıcısı Robolectric'te yok; sayfanın kendisi telefonda denenir
            assertEquals(b(a).ogeler.last { it.tur == "cerceve" }.w, s.alan!!.x1 - s.alan!!.x0, 0.001)
            assertTrue(s.ogeler.any { it.metin == "Ağ & çiğ <b>" })
        }
        tikla(a, "Dışa aktar")
        pencerede("PDF")
        pencereCek("29-aktar")
        pencerede("Dosyaya kaydet")
        assertEquals("application/pdf", shadowOf(a).nextStartedActivity.type)
        g.secimYaz(setOf(b(a).ogeler[1].id))
        tikla(a, "Öğe işlemleri")
        pencerede("Şekillerime ekle...")
        pencerede("Kaydet")
        assertEquals("Ağ & çiğ <b>", TahtaDepo(c).sekiller().single().first)
        g.secimYaz(emptySet())
        tikla(a, "Hazır şekiller")
        pencereCek("30-sekillerim")
        pencerede("Ağ & çiğ <b>")
        assertEquals(5, b(a).ogeler.size)
        tikla(a, "Seç")
        g.secimYaz(emptySet())
        tikla(a, "Hazır şekiller")
        assertTrue(hepsi(org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView).first { it.contentDescription == "Ağ & çiğ <b>" }.performLongClick())
        pencerede("Sil")
        assertTrue(TahtaDepo(c).sekiller().isEmpty())
    }

    @Test
    fun `iki parmak yakinlastirir, yarim cizgi kalmaz`() {
        val a = ac()
        val g = bul<Gorunum>(a)
        parmak(a, 300f to 900f, 330f to 900f, kaldir = false)
        assertEquals(1, g.b.ogeler.size)
        val p = g.tahtada(500f, 900f)
        val t = SystemClock.uptimeMillis()
        val kim = Array(2) { MotionEvent.PointerProperties().apply { id = it } }
        fun gonder(tur: Int, x0: Float, x1: Float) = MotionEvent.obtain(t, t, tur, 2, kim, Array(2) { i -> MotionEvent.PointerCoords().apply { x = if (i == 0) x0 else x1; y = 900f } }, 0, 0, 1f, 1f, 0, 0, 0, 0).let { g.dispatchTouchEvent(it) }
        gonder(MotionEvent.ACTION_POINTER_DOWN or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), 400f, 600f)
        assertEquals(0, g.b.ogeler.size)
        gonder(MotionEvent.ACTION_MOVE, 300f, 700f)
        val q = g.tahtada(500f, 900f)
        assertTrue("$p $q", abs(p.x - q.x) < 0.01 && abs(p.y - q.y) < 0.01)
        assertEquals("iki kat", (p.x - g.tahtada(0f, 0f).x) * 2, (g.tahtada(1000f, 0f).x - g.tahtada(0f, 0f).x), 0.1)
        gonder(MotionEvent.ACTION_POINTER_UP or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), 300f, 700f)
        assertEquals(0, g.b.ogeler.size)
    }

    @Test
    fun `tahta saklanir ve yeniden acilir`() {
        val i = Robolectric.buildActivity(AkanaEkran::class.java, AkanaEkran.yeni(c)).setup()
        val a = i.get()
        sure(50)
        parmak(a, 300f to 900f, 600f to 1100f)
        val once = b(a)
        i.pause().stop().destroy()
        val d = TahtaDepo(c)
        bekle { d.hepsi().size == 1 && d.kucukResim(d.hepsi()[0].id).exists() }
        assertEquals("Tahta 1", d.hepsi()[0].ad)
        val y = ac(AkanaEkran.ac(c, d.hepsi()[0].id))
        bekle { b(y).ogeler.isNotEmpty() }
        assertEquals(Dosya.yaz(once), Dosya.yaz(b(y)))
        // Boş bırakılan yeni tahta listeye girmez
        Robolectric.buildActivity(AkanaEkran::class.java, AkanaEkran.yeni(c)).setup().pause().stop().destroy()
        sure(300)
        assertEquals(1, d.hepsi().size)
        val m = Robolectric.buildActivity(AnaEkran::class.java).setup().get()
        cek(m, "0-ana")
    }

    @Test
    fun `gelen dosya ve resim`() {
        val u = Uri.parse("content://ornek/Plan.tht")
        val s = """{"tur":"tayf-tahta","surum":1,"zemin":"#ffffff","ogeler":[{"id":5,"tur":"kutu","w":200,"h":100,"metin":"Masaüstü","kilitli":true},{"id":9,"tur":"ok","noktalar":[[0,0],[90,50]],"x":300,"bas":[5,0.5,0.5,false],"uc_son":"ok","dik":true}]}"""
        shadowOf(c.contentResolver).registerInputStream(u, ByteArrayInputStream(s.toByteArray()))
        val a = ac(AkanaEkran.yeni(c).setAction(Intent.ACTION_VIEW).setData(u))
        bekle { b(a).ogeler.size == 2 }
        assertEquals(Dosya.yaz(Dosya.oku(s)), Dosya.yaz(b(a)))
        bekle { TahtaDepo(c).hepsi().isNotEmpty() }
        val foto = File(c.cacheDir, "k.jpg")
        File("../../tayf/ders_foto/kopek.jpg").copyTo(foto, true)
        a.resimKoy(TahtaDepo(c).foto(Uri.fromFile(foto)))
        bekle { b(a).ogeler.size == 3 }
        cek(a, "5-acik-zemin")  // resim ilk çizimde istenir, arka planda açılır
        sure(300)
        cek(a, "5-acik-zemin")
        val r = Cizer.resme(b(a).ogeler, null, 3.0, 1000)
        assertEquals(1000, maxOf(r.width, r.height))
        assertEquals("köşesi saydam", 0, r.getPixel(0, 0) ushr 24)
    }

    @Test
    fun `yazinin olcusu masaustuyle ayni`() {
        for ((tip, en) in listOf("el" to 850.5, "duz" to 1256.6, "kitap" to 1158.5)) assertEquals(tip, en, Yazi.duzen("Merhaba dünya, çalışıyor", tip, 100.0, "sol", 0.0).w, en * 0.01)
        assertEquals(listOf("Süt ve", "ekmek al"), Yazi.duzen("Süt ve ekmek al", "el", 28.0, "sol", 90.0).satirlar)
        assertNotEquals(1, Yazi.duzen("uzunbirkelimeasdasdasd", "el", 28.0, "sol", 60.0).satirlar.size)
        assertEquals(listOf("", "a", ""), Yazi.duzen("\na\n", "el", 28.0, "sol", 60.0).satirlar)
        assertNull(Belge().bul(1))
        assertEquals(N(0.0, 0.0), N(-0.0, 0.0))
    }

    @Test
    @Config(qualifiers = "tr-rTR-w891dp-h411dp-land-420dpi")
    fun `yan tutunca`() {
        val a = ac()
        parmak(a, 500f to 300f, 900f to 420f)
        tikla(a, "Görünüm")
        cek(a, "6-yatay")
    }
}
