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
import android.view.MotionEvent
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
import tayf.mobil.ayzit.Egri
import tayf.mobil.ayzit.Teker
import tayf.mobil.ayzit.Tuval
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.T
import tayf.mobil.ortak.dp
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
            val b = BitmapFactory.decodeFile(u.path) ?: throw java.io.IOException(u.path)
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
        cek(a, "1-isik")
        tikla(a, "Ton eğrisi")
        cizilsin(a)
        dokun(bul<Egri>(a).single(), 0.3f, 0.55f)
        cizilsin(a)
        assertEquals(3, Depo(c).oku("bir")!!.ayar.egri.getValue("rgb").size)
        cek(a, "2-egri")
        tikla(a, "Renk")
        tikla(a, "Beyaz ayarı")
        bul<Tuval>(a).single().dinleyen!!.dokundu(0.5, 0.02)
        cizilsin(a)
        cek(a, "3-renk")
        tikla(a, "Karışım")
        cizilsin(a)
        cek(a, "3b-karisim")
        tikla(a, "Tek renk")
        tikla(a, "Renk seç")
        bul<Tuval>(a).single().dinleyen!!.dokundu(0.2, 0.3)
        bul<Kaydirici>(a)[0].performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_FORWARD, null)
        cizilsin(a)
        assertEquals(18.0, Depo(c).oku("bir")!!.ayar.renkler.single().ton, 0.0)
        cek(a, "3c-tek-renk")
        for ((ad, dosya) in listOf("Renklendirme" to "4-renklendirme", "Efekt" to "4b-efekt", "Hazır ayarlar" to "5-hazir", "Kırpma" to "6-kirp")) {
            tikla(a, ad)
            cizilsin(a)
            if (ad == "Renklendirme") dokun(bul<Teker>(a).single(), 0.7f, 0.6f)
            if (ad == "Hazır ayarlar") {
                tikla(a, "Sinematik")
                cizilsin(a)
                assertEquals("gücü çubuğu", 1, bul<Kaydirici>(a).size)
            }
            if (ad == "Kırpma") tikla(a, "1:1")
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
    fun `alt menu kapanir, once sonra gorunur`() {
        yeniIs("bes", Ayar.BOS.ile(mapOf("doygunluk" to -100.0)))
        val a = ac("bes")
        cizilsin(a)
        val t = bul<Tuval>(a).single()
        val boy = t.height
        tikla(a, "Işık")  // açık bölüme yeniden dokunmak
        cizilsin(a)
        assertTrue("menü kapanmadı", t.height > boy + 300)
        tikla(a, "Yan yana")
        cizilsin(a)
        cek(a, "8-yan-yana")
        val y = t.fotoYeri
        fun renkli(x: Float) = Bitmap.createBitmap(t.width, t.height, Bitmap.Config.ARGB_8888).let { b ->
            t.draw(Canvas(b))
            val p = b.getPixel(x.toInt(), (y.top + y.height() * 0.3f).toInt())
            (p shr 16 and 255) - (p and 255) > 40
        }
        assertTrue(renkli(y.left + y.width() * 0.1f) && !renkli(y.left + y.width() * 0.9f))
        // çizgi sürüklenir
        val orta = y.centerX() to y.centerY()
        olay(t, MotionEvent.ACTION_DOWN, orta.first, orta.second)
        olay(t, MotionEvent.ACTION_MOVE, y.right - 5, orta.second)
        olay(t, MotionEvent.ACTION_UP, y.right - 5, orta.second)
        assertTrue(renkli(y.left + y.width() * 0.9f))
        tikla(a, "Yan yana")
        assertTrue(!renkli(y.left + y.width() * 0.1f))
        olay(t, MotionEvent.ACTION_DOWN, orta.first, orta.second)
        shadowOf(Looper.getMainLooper()).idleFor(java.time.Duration.ofMillis(300))
        assertTrue("basılı tutunca öncesi", renkli(y.left + y.width() * 0.9f))
        olay(t, MotionEvent.ACTION_UP, orta.first, orta.second)
        assertTrue(!renkli(y.left + y.width() * 0.9f))
        @Suppress("DEPRECATION")
        tikla(a, "Detay")
        cizilsin(a)
        a.onBackPressed()
        cizilsin(a)
        assertTrue("geri önce menüyü kapatır", !a.isFinishing && t.height > boy + 300)
    }

    private fun surukle(v: View, vararg n: Pair<Float, Float>) {
        olay(v, MotionEvent.ACTION_DOWN, n[0].first, n[0].second)
        n.drop(1).forEach { (x, y) -> olay(v, MotionEvent.ACTION_MOVE, x, y) }
        olay(v, MotionEvent.ACTION_UP, n.last().first, n.last().second)
    }

    @Test
    fun `maske ve leke`() {
        yeniIs("alti")
        val a = ac("alti")
        cizilsin(a)
        val t = bul<Tuval>(a).single()
        fun ayar() = Depo(c).oku("alti")!!.ayar
        fun yer(x: Float, y: Float) = t.fotoYeri.let { it.left + it.width() * x to it.top + it.height() * y }
        tikla(a, "Maskeler")
        cizilsin(a)
        cek(a, "m0-bos")
        tikla(a, "Fırça")
        cizilsin(a)
        surukle(t, yer(0.3f, 0.3f), yer(0.5f, 0.35f), yer(0.6f, 0.5f))
        cizilsin(a)
        val v = ayar().maskeler.single().vuruslar.single()
        assertEquals(3, v.n.size)
        val asil = BitmapFactory.decodeFile(foto.path)
        assertEquals(0.3 * asil.width / maxOf(asil.width, asil.height), v.n[0].first, 0.01)
        cek(a, "m1-firca")
        // ikinci parmak gelince çizim olmaz, fotoğraf yakınlaşır
        val en = t.fotoYeri.width()
        fun iki(tur: Int, ara: Float) {
            val o = yer(0.5f, 0.5f)
            val n = Array(2) { MotionEvent.PointerCoords().apply { x = t.width / 2f + (if (it == 0) -ara else ara); y = o.second; pressure = 1f; size = 1f } }
            val k = Array(2) { MotionEvent.PointerProperties().apply { id = it; toolType = MotionEvent.TOOL_TYPE_FINGER } }
            val z = android.os.SystemClock.uptimeMillis()
            t.dispatchTouchEvent(MotionEvent.obtain(z, z, tur, 2, k, n, 0, 0, 1f, 1f, 0, 0, 0, 0))
        }
        olay(t, MotionEvent.ACTION_DOWN, t.width / 2f - 100, yer(0.5f, 0.5f).second)
        iki(MotionEvent.ACTION_POINTER_DOWN or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), 100f)
        for (i in 1..8) iki(MotionEvent.ACTION_MOVE, 100f + i * 30)
        iki(MotionEvent.ACTION_POINTER_UP or (1 shl MotionEvent.ACTION_POINTER_INDEX_SHIFT), 340f)
        olay(t, MotionEvent.ACTION_UP, t.width / 2f - 340, yer(0.5f, 0.5f).second)
        cizilsin(a)
        assertTrue("yakınlaşmadı", t.fotoYeri.width() > en * 1.3f)
        assertEquals(1, ayar().maskeler.single().vuruslar.size)
        tikla(a, "Yeni maske")
        pencerede("Dairesel")
        cizilsin(a)
        assertEquals(2, ayar().maskeler.size)
        val m = ayar().maskeler[1]
        val g = yer(0.5f, 0.5f)
        surukle(t, g, g.first + 40 to g.second + 90)
        cizilsin(a)
        assertTrue(ayar().maskeler[1].m.second > m.m.second && ayar().maskeler[1].rx == m.rx)
        tikla(a, "Ters çevir")
        cizilsin(a)
        cek(a, "m2-dairesel")
        sayfa(a, "Işık")
        bul<Kaydirici>(a)[0].let { k -> repeat(3) { k.performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD, null) } }
        cizilsin(a)
        assertTrue(ayar().maskeler[1].ayar.getValue("pozlama") < 0 && ayar().maskeler[0].ayar.values.all { it == 0.0 })
        cek(a, "m3-isik")
        for ((i, s) in listOf("Ton eğrisi", "Renklendirme").withIndex()) {
            sayfa(a, s)
            cizilsin(a)
            cek(a, "m${4 + i}")
        }
        tikla(a, "Leke silme")
        cizilsin(a)
        surukle(t, yer(0.7f, 0.2f))
        cizilsin(a)
        val l = ayar().lekeler.single()
        assertTrue("$l", l.k != null)
        cek(a, "m6-leke")
        tikla(a, "Geri getir")
        cizilsin(a)
        assertEquals(0, ayar().lekeler.size)
        tikla(a, "Geri al")
        cizilsin(a)
        assertEquals(l.k, ayar().lekeler.single().k)
    }

    @Test
    fun `masaustunun maske resmi okunur`() {
        val o = java.io.ByteArrayOutputStream()
        Bitmap.createBitmap(intArrayOf(-1, 0xFF000000.toInt()), 2, 1, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.PNG, 100, o)
        val png = java.util.Base64.getEncoder().encodeToString(o.toByteArray())
        val a = Ayar.oku(JSONObject("""{"maskeler": [{"tur": "resim", "ad": "Kişi", "png": "$png"}]}"""))
        assertEquals("resim", a.maskeler.single().tur)
    }

    @Test
    fun `kutuphane toplu is yapar`() {
        val adres = (1..4).map { n -> File(c.cacheDir, "k$n.jpg").also { foto.copyTo(it, true) }.let(Uri::fromFile) }
        val a = Robolectric.buildActivity(tayf.mobil.ayzit.KutuphaneEkran::class.java).setup().get()
        cek(a, "k0-bos")
        val d = Depo(c)
        a.ekle(adres + Uri.fromFile(File(c.cacheDir, "yok.jpg")))
        bekle(a) { d.hepsi().size == 4 && d.hepsi().all { d.kucukResim(it.id).exists() } }
        cizilsin(a)
        val izgara = bul<android.widget.GridView>(a).single()
        fun duzenle(v: View) { v.measure(View.MeasureSpec.makeMeasureSpec(v.width, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(v.height, View.MeasureSpec.EXACTLY)); v.layout(v.left, v.top, v.right, v.bottom) }
        duzenle(a.window.decorView)
        izgara.getChildAt(0).performLongClick()
        cizilsin(a)
        izgara.getChildAt(1).performClick()
        cizilsin(a)
        tikla(a, "İşaretle")
        assertTrue(hepsi(org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView).first { it.contentDescription == "4" }.performClick())
        bekle(a) { d.hepsi().count { it.ayar.yildiz == 4 } == 2 }
        tikla(a, "Hazır ayar")
        pencerede("Siyah beyaz")
        bekle(a) { d.hepsi().count { it.ayar["doygunluk"] == -100.0 } == 2 }
        cizilsin(a)
        cek(a, "k1-secili")
        tikla(a, "Dışa aktar")
        pencereCek(a, "k2-aktar")
        pencerede("PNG")
        pencerede("Paylaş")
        bekle(a) { tayf.mobil.ortak.Saglayici.klasor(c).list().orEmpty().size == 2 && shadowOf(a).peekNextStartedActivity() != null }
        assertEquals(Intent.ACTION_CHOOSER, shadowOf(a).nextStartedActivity.action)
        sayfa(a, "★ 3+")
        cizilsin(a)
        assertEquals(2, izgara.adapter.count)
    }

    @Test
    fun `duzlestirme ve kopyalar`() {
        yeniIs("yedi")
        val a = ac("yedi")
        cizilsin(a)
        tikla(a, "Kırpma")
        cizilsin(a)
        tikla(a, "Dikleri düzelt")
        cizilsin(a)
        assertTrue("${Depo(c).oku("yedi")!!.ayar.kirp}", Depo(c).oku("yedi")!!.ayar.kirp.aci != 0.0)
        cek(a, "k3-kirp")
        tikla(a, "Diğer")
        pencerede("Kopyalar")
        pencerede("Yeni kopya")
        cizilsin(a)
        assertEquals(listOf("Asıl", "Kopya 1"), Depo(c).oku("yedi")!!.ayar.kopyaAdlari)
    }

    /** Alt şeritte de aynı adda bölüm var; maskenin sayfası ondan önce gelir. */
    private fun sayfa(a: Activity, ad: String) =
        assertTrue(ad, hepsi(a.window.decorView).first { it.isClickable && (it as? android.widget.TextView)?.text == ad }.performClick())

    private fun pencere() = org.robolectric.shadows.ShadowDialog.getLatestDialog().window!!.decorView

    private fun pencerede(ad: String) =
        assertTrue(ad, hepsi(pencere()).first { it.isClickable && (it.contentDescription == ad || (it as? android.widget.TextView)?.text == ad) }.performClick())

    /** Ekranın üstünde açık duran pencereyle birlikte resmi. */
    private fun pencereCek(a: Activity, ad: String) {
        val v = a.window.decorView
        val b = Bitmap.createBitmap(v.width, v.height, Bitmap.Config.ARGB_8888)
        val t = Canvas(b)
        v.draw(t)
        t.drawColor(0x80000000.toInt())
        val p = (pencere().findViewById<ViewGroup>(android.R.id.content)).getChildAt(0)
        p.measure(View.MeasureSpec.makeMeasureSpec(v.width, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(v.height, View.MeasureSpec.AT_MOST))
        p.layout(0, 0, p.measuredWidth, p.measuredHeight)
        t.translate(0f, (v.height - p.measuredHeight).toFloat())
        p.draw(t)
        File(klasor, "$ad.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test
    fun `menuler`() {
        val i = yeniIs("sekiz", Ayar.BOS.yildizla(4))
        foto.copyTo(Depo(c).kucukResim(i.id), true)
        val a = ac("sekiz")
        cizilsin(a)
        tikla(a, "Diğer")
        pencereCek(a, "p0-menu")
        val once = bul<Tuval>(a).single().histogram
        pencerede("Histogram")
        assertEquals(!once, bul<Tuval>(a).single().histogram)
        pencerede("Kopyalar")
        pencerede("Yeni kopya")
        tikla(a, "Diğer")
        pencerede("Kopyalar")
        pencereCek(a, "p1-kopyalar")
        pencerede("Asıl")
        tikla(a, "Diğer")
        pencerede("Ayarları kopyala")
        pencereCek(a, "p2-kopyala")
        pencerede("Kopyala")
        tikla(a, "Dışa aktar")
        pencereCek(a, "p3-aktar")
        tikla(a, "Maskeler")
        tikla(a, "Dairesel")
        tikla(a, "Yeni maske")
        pencereCek(a, "p4-maske")
        val d = org.robolectric.shadows.ShadowDialog.getLatestDialog()
        val k = (pencere().findViewById<ViewGroup>(android.R.id.content)).getChildAt(0)
        olay(k, MotionEvent.ACTION_DOWN, 300f, k.height / 2f)
        for (n in 1..10) olay(k, MotionEvent.ACTION_MOVE, 300f, k.height / 2f + n * 60)
        olay(k, MotionEvent.ACTION_UP, 300f, k.height / 2f + 600)
        cizilsin(a)
        assertTrue("aşağı çekince kapanmadı", !d.isShowing)
        val b = Robolectric.buildActivity(AnaEkran::class.java).setup().get()
        tikla(b, "Ayarlar")
        pencereCek(b, "p5-ayarlar")
        hepsi(b.window.decorView).first { it.contentDescription?.startsWith("Ayzıt: ") == true }.performClick()
        hepsi(pencere()).first { it.contentDescription == "köpek.jpg" }.performLongClick()
        pencereCek(b, "p6-son")
    }

    @Test
    fun `bilgisayardaki araclar`() {
        fun ayar() = Depo(c).oku("dokuz")!!.ayar
        yeniIs("sekiz2", Ayar.BOS.ile("sicaklik", 30.0))
        yeniIs("dokuz")
        val a = ac("dokuz")
        val t = bul<Tuval>(a).single()
        cizilsin(a)
        fun surukle(yol: Float) {
            val y = t.fotoYeri
            olay(t, MotionEvent.ACTION_DOWN, y.centerX(), y.centerY())
            for (i in 1..5) olay(t, MotionEvent.ACTION_MOVE, y.centerX(), y.centerY() - t.dp(yol) * i / 5)
            cek(a, "p7-surukle")
            olay(t, MotionEvent.ACTION_UP, y.centerX(), y.centerY() - t.dp(yol))
            cizilsin(a)
        }
        tikla(a, "Karışım")
        tikla(a, "Fotoğrafta sürükle: Doygunluk")
        cizilsin(a)
        surukle(80f)
        assertTrue("sürükleme", (0..7).maxOf { ayar()["hsl_d$it"] } == 40.0)
        tikla(a, "Ton eğrisi")
        tikla(a, "Fotoğrafta sürükle")
        cizilsin(a)
        surukle(-40f)
        assertEquals(3, ayar().egri.getValue("rgb").size)
        cek(a, "p8-egri")
        // LUT: metni ters çeviren tablo
        val ad = tayf.mobil.ortak.Lutlar.sakla("Eski film", "LUT_3D_SIZE 2\n" + (0..7).joinToString("\n") { "${1 - (it and 1)} ${1 - (it shr 1 and 1)} ${1 - (it shr 2)}" })!!
        tikla(a, "LUT")
        tikla(a, "Eski film")
        cizilsin(a)
        assertEquals(ad, ayar().lut)
        cek(a, "p9-lut")
        tikla(a, "Yok")
        cizilsin(a)
        assertEquals(0.0, ayar()["lut_guc"], 0.0)
        tikla(a, "Kırpma")
        tikla(a, "Öner")
        bekle(a) { ayar().kirp.kutu != Kirp.TAM }
        cizilsin(a)
        cek(a, "pa-oner")
        tikla(a, "Maskeler")
        tikla(a, "Minyatür")
        cizilsin(a)
        assertEquals(2, ayar().maskeler.size)
        cek(a, "pb-minyatur")
        tikla(a, "Leke silme")
        tikla(a, "Tozları göster")
        cizilsin(a)
        cek(a, "pc-toz")
        tikla(a, "Işık")
        tikla(a, "Diğer")
        pencerede("Vektörskop")
        pencerede("Patlayan yerleri göster")
        tikla(a, "Diğer")
        pencereCek(a, "pd-menu")
        pencerede("Önceki fotoğrafın ayarları")
        bekle(a) { ayar()["sicaklik"] == 30.0 && t.vektorskop != null }
        cizilsin(a)
        cek(a, "pe-vektorskop")
        tikla(a, "Diğer")
        pencerede("İşaretle")
        pencerede("4")
        pencerede("✓ Seç")
        pencerede("Yeşil")
        pencereCek(a, "pf-isaret")
        cizilsin(a)
        assertEquals(listOf(4, 1, 3), ayar().let { listOf(it.yildiz, it.bayrak, it.etiket) })
        tikla(a, "Diğer")
        pencerede("Geçmiş")
        pencereCek(a, "pg-gecmis")
        pencerede("Açıldığı gibi")
        cizilsin(a)
        assertTrue(!ayar().duzenli)
        // Başka fotoğrafın renkleri
        val m = AyzitEkran::class.java.getDeclaredMethod("renkleriAl", Uri::class.java).apply { isAccessible = true }
        m.invoke(a, Uri.fromFile(File("../../tayf/ders_foto").listFiles()!!.sorted().first { it.extension == "jpg" && it.name != "kopek.jpg" }))
        bekle(a) { ayar().duzenli }
        cizilsin(a)
        cek(a, "ph-renk-al")
    }

    @Test
    fun `cerceve, filigran ve dosya ayarlari`() {
        val i = yeniIs("on")
        val f = File(c.cacheDir, "on.jpg")
        val sus = tayf.mobil.ortak.Sus("1:1", 5, 0xFF111111.toInt(), "yazi", "© Ömer", "sag alt", 40, 100)
        val k = tayf.mobil.ortak.Cikti(1200, "jpg", 95, 120_000, "ekran", true, "Ömer Çağrı", "© 2027", sus)
        k.sakla(c)
        assertEquals(k, tayf.mobil.ortak.Cikti.oku(c))
        Fotograf.disaAktar(c, i, k, f) {}
        val b = BitmapFactory.decodeFile(f.path)
        assertEquals(b.width, b.height)
        assertTrue("${b.width}", b.width in 1197..1200)
        assertEquals(0x111111, b.getPixel(600, 20) and 0xF8F8F8 or 0x010101)
        assertTrue("${f.length()}", f.length() in 20_000..120_000)
        val ham = f.readBytes().toString(Charsets.ISO_8859_1)
        for (s in listOf("Ömer Çağrı", "© 2027")) assertTrue(s, s.toByteArray().toString(Charsets.ISO_8859_1) in ham)
        assertTrue("tayf0~" !in ham)
        // Şeritli keskinleştirme bütünüyle aynı
        val p = File(c.cacheDir, "on.png")
        Fotograf.disaAktar(c, i, tayf.mobil.ortak.Cikti(0, "png"), p) {}
        val duz = BitmapFactory.decodeFile(p.path)
        Fotograf.disaAktar(c, i, tayf.mobil.ortak.Cikti(0, "png", keskin = "baski"), p) {}
        val kes = BitmapFactory.decodeFile(p.path)
        fun pik(x: Bitmap) = IntArray(x.width * x.height).also { x.getPixels(it, 0, x.width, 0, 0, x.width, x.height) }
        assertTrue(pik(kes).contentEquals(tayf.cekirdek.Oneri.keskinlestir(pik(duz), duz.width, duz.height, true)))
        foto.copyTo(Depo(c).kucukResim("on"), true)
        val a = ac("on")
        tikla(a, "Dışa aktar")
        pencereCek(a, "q0-aktar")
        pencerede("Çerçeve ve filigran...")
        pencereCek(a, "q1-cerceve")
        pencerede("Tamam")
        tikla(a, "Dışa aktar")
        pencerede("Dosya ayarları...")
        pencereCek(a, "q2-dosya")
    }

    @Test
    fun `kolaj ve karsilastirma`() {
        val d = Depo(c)
        val adres = listOf("x", "y", "z").map { n -> File(c.cacheDir, "$n.jpg").also { foto.copyTo(it, true) }.let(Uri::fromFile) }
        val a = Robolectric.buildActivity(tayf.mobil.ayzit.KutuphaneEkran::class.java).setup().get()
        a.ekle(adres)
        bekle(a) { d.hepsi().size == 3 && d.hepsi().all { d.kucukResim(it.id).exists() } }
        val l = d.hepsi()
        d.yaz(Is(l[0].id, l[0].uri, l[0].ad, l[0].zaman, l[0].ayar.bayrakla(-1).etiketle(1)))
        d.yaz(Is(l[1].id, l[1].uri, l[1].ad, l[1].zaman, l[1].ayar.ile("doygunluk", -100.0).ile(Kirp(kutu = listOf(0.3, 0.0, 0.7, 1.0))).yildizla(3).bayrakla(1)))
        val b = Robolectric.buildActivity(tayf.mobil.ayzit.KutuphaneEkran::class.java).setup().get()
        cizilsin(b)
        val izgara = bul<android.widget.GridView>(b).single()
        fun duzenle(v: View) { v.measure(View.MeasureSpec.makeMeasureSpec(v.width, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(v.height, View.MeasureSpec.EXACTLY)); v.layout(v.left, v.top, v.right, v.bottom) }
        duzenle(b.window.decorView)
        izgara.getChildAt(0).performLongClick()
        izgara.getChildAt(1).performClick()
        cizilsin(b)
        cek(b, "q3-kutuphane")
        tikla(b, "Diğer")
        pencereCek(b, "q4-diger")
        pencerede("Karşılaştır")
        val n = shadowOf(b).nextStartedActivity
        val s = Robolectric.buildActivity(tayf.mobil.ayzit.KarsilastirEkran::class.java, n).setup().get()
        cizilsin(s)
        cizilsin(s)
        tikla(s, "İşaretle 2")
        pencerede("5")
        cizilsin(s)
        assertTrue(d.hepsi().any { it.ayar.yildiz == 5 })
        cek(s, "q5-karsilastir")
        tikla(b, "Diğer")
        pencerede("Hepsini seç")
        tikla(b, "Diğer")
        pencerede("Kolaj yap...")
        bekle(b) { runCatching { pencere().let { p -> hepsi(p).any { (it as? android.widget.TextView)?.text == "Karıştır" } } }.getOrDefault(false) }
        pencereCek(b, "q6-kolaj")
        pencerede("Paylaş")
        bekle(b) { shadowOf(b).peekNextStartedActivity() != null }
        val k = BitmapFactory.decodeFile(File(tayf.mobil.ortak.Saglayici.klasor(c), "kolaj-tayf.jpg").path)
        assertEquals(3000 to 3000, k.width to k.height)
    }

    @Test
    fun `kisi ve manzara maskesi`() {
        assertEquals("izin istemez", null, c.packageManager.getPackageInfo(c.packageName, android.content.pm.PackageManager.GET_PERMISSIONS).requestedPermissions)
        assertEquals("kullanım bilgisi göndermez", null, c.packageManager.getPackageInfo(c.packageName, android.content.pm.PackageManager.GET_PROVIDERS).providers?.firstOrNull { "onnx" in it.name })
        assertTrue(c.assets.list("")!!.toList().containsAll(listOf("kisi.onnx", "manzara.onnx")))
        val eski = tayf.mobil.ortak.Zeka.ac
        try {
            // Sahte model: sol yarı istenen yer
            tayf.mobil.ortak.Zeka.ac = { _, ad, f -> f { x -> if (ad == "kisi.onnx") FloatArray(256 * 256 * 6) { if (it % 6 == (if (it / 6 % 256 < 128) 3 else 0)) 9f else 0f } else FloatArray(129 * 129 * 151) } }
            yeniIs("kisi")
            val a = ac("kisi")
            fun ayar() = Depo(c).oku("kisi")!!.ayar
            tikla(a, "Maskeler")
            cizilsin(a)
            cek(a, "r0-maske")
            tikla(a, "Kişi")
            pencereCek(a, "r1-kisi")
            pencerede("Yüz")
            bekle(a) { ayar().maskeler.size == 1 }
            val m = ayar().maskeler.single()
            assertEquals(listOf("resim", "Yüz"), listOf(m.tur, m.ad))
            val d = tayf.mobil.ortak.maskeResmi(java.util.Base64.getDecoder().decode(m.png))!!
            assertTrue(d.v[d.boy / 2 * d.en + 20] > 0.9f && d.v[d.boy / 2 * d.en + d.en - 20] < 0.1f)
            cizilsin(a)
            cek(a, "r2-bulundu")
            tikla(a, "Yeni maske")
            pencereCek(a, "r3-yeni")
            pencerede("Gökyüzü")
            bekle(a) { org.robolectric.shadows.ShadowToast.getTextOfLatestToast()?.contains("bulunamadı") == true }
            assertEquals(1, ayar().maskeler.size)
        } finally {
            tayf.mobil.ortak.Zeka.ac = eski
        }
    }

    private fun olay(v: View, tur: Int, x: Float, y: Float) {
        val t = android.os.SystemClock.uptimeMillis()
        v.dispatchTouchEvent(MotionEvent.obtain(t, t, tur, x, y, 0))
    }

    private fun dokun(v: View, x: Float, y: Float) {
        olay(v, MotionEvent.ACTION_DOWN, v.width * x, v.height * y)
        olay(v, MotionEvent.ACTION_UP, v.width * x, v.height * y)
    }

    @Test
    fun `kaydedilen dosya ayari tasir ve aslina dokunulmaz`() {
        val once = foto.readBytes()
        val i = yeniIs("iki", Ayar.BOS.ile("doygunluk", -100.0).ile(Kirp(don = 1, kutu = listOf(0.0, 0.0, 0.5, 1.0))))
        val asil = BitmapFactory.decodeFile(foto.path)
        val f = File(c.cacheDir, "s.jpg")
        for ((uzun, en, boy) in listOf(Triple(0, asil.height / 2, asil.width), Triple(600, null, 600))) {
            Fotograf.disaAktar(c, i, tayf.mobil.ortak.Cikti(uzun), f) {}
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
        cek(a, "7-ingilizce-kagit")
    }

    @Test
    @Config(qualifiers = "tr-rTR-w891dp-h411dp-land-420dpi")
    fun `yan tutunca`() {
        yeniIs("dort")
        val a = ac("dort")
        cizilsin(a)
        cek(a, "9-yatay")
    }
}
