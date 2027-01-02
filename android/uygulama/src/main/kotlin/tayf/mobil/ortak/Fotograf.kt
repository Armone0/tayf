// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorSpace
import android.graphics.ImageDecoder
import android.media.ExifInterface
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import android.provider.OpenableColumns
import org.json.JSONException
import org.json.JSONObject
import tayf.cekirdek.Ayar
import tayf.cekirdek.Bolge
import tayf.cekirdek.Duzlem
import tayf.cekirdek.Isle
import tayf.cekirdek.Kaynak
import tayf.cekirdek.Oneri
import tayf.cekirdek.donusum
import java.io.File
import java.io.IOException
import java.security.MessageDigest
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

class BitmapKaynak(val b: Bitmap) : Kaynak {
    override val en = b.width
    override val boy = b.height
    override fun oku(x: Int, y: Int, w: Int, h: Int, c: IntArray) = b.getPixels(c, 0, w, x, y, w, h)
}

/** Dosyadaki maskenin gri PNG'si, 0..1. */
fun maskeResmi(b: ByteArray): Duzlem? {
    val r = BitmapFactory.decodeByteArray(b, 0, b.size) ?: return null
    val c = IntArray(r.width * r.height).also { r.getPixels(it, 0, r.width, 0, 0, r.width, r.height) }
    return Duzlem(r.width, r.height, FloatArray(c.size) { (c[it] shr 16 and 255) / 255f })
}

fun IntArray.bitmap(en: Int, boy: Int): Bitmap = Bitmap.createBitmap(this, en, boy, Bitmap.Config.ARGB_8888).apply { setHasAlpha(false) }

/** Gönderen uygulamanın verdiği dosya adı. */
fun Context.dosyaAdi(u: Uri): String = try {
    contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
} catch (e: RuntimeException) {  // gönderenin kusuru dosyayı açmaya engel olmasın
    null
} ?: u.lastPathSegment ?: ""

/** Üzerinde çalışılan fotoğraf: nerede durduğu, adı ve ayarı. Ayar kendiliğinden saklanır, fotoğrafın kendisine hiç yazılmaz. */
class Is(val id: String, val uri: Uri, val ad: String, val zaman: Long, val ayar: Ayar)

class Depo(private val c: Context) {
    private val klasor = File(c.filesDir, "isler").apply { mkdirs() }

    private fun dosya(id: String, uzanti: String) = File(klasor, "$id.$uzanti")
    fun kucukResim(id: String) = dosya(id, "jpg")

    /** En yenisi başta; yalnız gereken kadarı okunur (dosyanın tarihi düzenlemeninkidir). */
    fun hepsi(enCok: Int = Int.MAX_VALUE): List<Is> = klasor.listFiles { f -> f.name.endsWith(".json") }.orEmpty().sortedByDescending { it.lastModified() }.take(enCok)
        .mapNotNull { oku(it.name.removeSuffix(".json")) }.sortedByDescending { it.zaman }

    fun sayi() = klasor.list { _, ad -> ad.endsWith(".json") }?.size ?: 0

    fun oku(id: String): Is? = try {
        val d = JSONObject(dosya(id, "json").readText())
        Is(id, Uri.parse(d.getString("uri")), d.getString("ad"), d.getLong("zaman"), Ayar.oku(d.getJSONObject("ayar")))
    } catch (e: IOException) {
        null
    } catch (e: JSONException) {
        null
    }

    /** Kütüphane dolunca en eski, düzenlenmemiş ve yıldızsız fotoğraflar listeden çıkar. */
    fun yerAc() {
        val l = hepsi()
        if (l.size > COK) l.reversed().filter { !it.ayar.duzenli && it.ayar.yildiz == 0 }.take(l.size - COK).forEach(::sil)
    }

    private fun kimlik(uri: Uri) = MessageDigest.getInstance("SHA-1").digest(uri.toString().toByteArray()).take(8).joinToString("") { "%02x".format(it) }

    /** Bu fotoğraf daha önce açıldıysa işi. */
    fun bilinen(uri: Uri) = oku(kimlik(uri))

    /** Yeni seçilen fotoğraf; daha önce açıldıysa ayarıyla döner. */
    fun ac(uri: Uri): Is {
        val id = kimlik(uri)
        oku(id)?.let { return yaz(Is(id, it.uri, it.ad, 0, it.ayar)) }
        val ad = adi(uri)
        val kalici = try {
            c.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            uri
        } catch (e: SecurityException) {  // başka uygulamanın gönderdiği fotoğraf: izni geçici, kopyası saklanır
            val f = dosya(id, "foto")
            (c.contentResolver.openInputStream(uri) ?: throw IOException(uri.toString())).use { g -> f.outputStream().use { g.copyTo(it) } }
            Uri.fromFile(f)
        }
        return yaz(Is(id, kalici, ad, 0, Ayar.BOS))
    }

    /** zaman: listedeki yeri; toplu işte değişmez. */
    fun yaz(i: Is, zaman: Long = System.currentTimeMillis()): Is {
        val y = Is(i.id, i.uri, i.ad, zaman, i.ayar)
        tamYaz(dosya(i.id, "json"), JSONObject().put("uri", y.uri.toString()).put("ad", y.ad).put("zaman", y.zaman).put("ayar", y.ayar.json()).toString())
        dosya(i.id, "json").setLastModified(zaman)
        return y
    }

    /** Küçük resmi fotoğraftan baştan yapar; toplu işlerden ve yeni eklenenlerden sonra. */
    fun resimle(i: Is) {
        val k = BitmapKaynak(Fotograf.oku(c, i.uri, KAPAK))
        val d = donusum(k.en, k.boy, i.ayar.kirp)
        resimYaz(i.id, Isle.isle(k, i.ayar).bitmap(d.en, d.boy))
    }

    fun resimYaz(id: String, b: Bitmap) = kucukResim(id).outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 88, it) }

    fun sil(i: Is) {
        for (u in listOf("json", "jpg", "foto")) dosya(i.id, u).delete()
        try {
            c.contentResolver.releasePersistableUriPermission(i.uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        } catch (e: SecurityException) {
            // izin zaten yok
        }
    }

    private fun adi(uri: Uri): String {
        val t = c.dosyaAdi(uri).replace(Regex("[/\\\\:*?\"<>|\\x00-\\x1f]"), "_").trim('.', ' ').takeLast(80)
        return if (t.contains('.')) t else t.ifEmpty { "fotograf" } + ".jpg"
    }

    // ---------- kayıtlı hazır ayarlar ----------

    private val hazirDosya = File(c.filesDir, "hazir.json")  // masaüstündeki hazir.json ile aynı biçim: {ad: ayar}

    fun hazirlar(): List<Pair<String, Ayar>> = try {
        JSONObject(hazirDosya.readText()).let { d -> d.keys().asSequence().map { it to Ayar.oku(d.getJSONObject(it)) }.toList() }
    } catch (e: IOException) {
        emptyList()
    } catch (e: JSONException) {
        emptyList()
    }

    fun hazirYaz(liste: List<Pair<String, Ayar>>) =
        tamYaz(hazirDosya, JSONObject().also { d -> liste.forEach { (ad, a) -> d.put(ad, a.tarif()) } }.toString())

    companion object {
        const val KAPAK = 400  // küçük resmin uzun kenarı
        private const val COK = 500  // sistem bir uygulamaya bundan çok fotoğraf izni saklatmaz

        /** Küçük resim ekrandan çıktıktan sonra yazılır; görünen ana ekran yenilensin diye. Arka plandan çağrılır. */
        @Volatile var resimYazildi: (() -> Unit)? = null

        /** Yarım dosya bırakmadan yazar. */
        private fun tamYaz(f: File, s: String) {
            val g = File(f.path + ".tmp")
            g.writeText(s)
            if (!g.renameTo(f)) throw IOException(f.path)
        }
    }
}

object Fotograf {
    private fun kaynak(c: Context, u: Uri) =
        if (u.scheme == "file") ImageDecoder.createSource(File(u.path!!)) else ImageDecoder.createSource(c.contentResolver, u)

    /** Yönü düzeltilmiş, sRGB fotoğraf; ImageDecoder bilgisayarda çalışmaz, testler yerine başkasını koyar. */
    internal var coz: (Context, Uri, Int) -> Bitmap = { c, u, uzun ->
        ImageDecoder.decodeBitmap(kaynak(c, u)) { d, bilgi, _ ->
            d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE  // piksellerini okuyacağız
            d.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB))
            val buyuk = max(bilgi.size.width, bilgi.size.height)
            if (uzun in 1 until buyuk) {
                val k = uzun.toDouble() / buyuk
                d.setTargetSize(max(1, (bilgi.size.width * k).roundToInt()), max(1, (bilgi.size.height * k).roundToInt()))
            }
        }
    }

    /** uzun: istenen uzun kenar; 0 ise kendi boyu. Büyütmez. */
    fun oku(c: Context, u: Uri, uzun: Int): Bitmap {
        val b = coz(c, u, uzun)
        if (!b.hasAlpha() && b.config == Bitmap.Config.ARGB_8888) return b
        // Saydam yer masaüstündeki gibi beyaz olur
        return Bitmap.createBitmap(b.width, b.height, Bitmap.Config.ARGB_8888).also {
            it.setHasAlpha(false)
            Canvas(it).run {
                drawColor(Color.WHITE)
                drawBitmap(b, 0f, 0f, null)
            }
            b.recycle()
        }
    }

    /** Ayarları uygulanmış fotoğraf. uzun: istenen uzun kenar, 0 ise tam boy; büyütmez. */
    fun isle(c: Context, i: Is, uzun: (en: Int, boy: Int) -> Int, ilerle: (Float) -> Unit = {}): Bitmap {
        var b = oku(c, i.uri, 0)
        val u = donusum(b.width, b.height, i.ayar.kirp).let { uzun(it.en, it.boy).toDouble() / max(it.en, it.boy) }
        if (u > 0 && u < 1) {
            val yeni = (max(b.width, b.height) * u).roundToInt()
            b.recycle()
            b = oku(c, i.uri, yeni)
        }
        val kaynak = BitmapKaynak(b)
        val d = donusum(b.width, b.height, i.ayar.kirp)
        val s = Bitmap.createBitmap(d.en, d.boy, Bitmap.Config.ARGB_8888)
        s.setHasAlpha(false)
        var biten = 0L
        Isle.karolar(d.en, d.boy, 1024) { k: Bolge ->
            s.setPixels(Isle.isle(kaynak, i.ayar, k), 0, k.en, k.x0, k.y0, k.en, k.boy)
            biten += k.en.toLong() * k.boy
            ilerle(biten.toFloat() / (d.en.toLong() * d.boy))
        }
        b.recycle()
        return s
    }

    /** Ayarları uygulayıp yazar. ilerle: 0..1 */
    fun disaAktar(c: Context, i: Is, cikti: Cikti, hedef: File, ilerle: (Float) -> Unit) {
        val s = isle(c, i, { w, h ->
            fun cerceveli(u: Int) = (u.toDouble() / max(w, h)).let { k -> Oneri.cerceveBoyu(max(1, (w * k).roundToInt()), max(1, (h * k).roundToInt()), cikti.sus.cerceve, cikti.sus.kenar) }.let { max(it.first, it.second) }
            val tam = max(w, h)
            if (cikti.uzun == 0 || cerceveli(tam) <= cikti.uzun) 0 else {
                var u = min(tam, (cikti.uzun.toDouble() * tam / cerceveli(tam)).roundToInt() + 2)  // yuvarlamalar boyu bir iki piksel kaydırır
                while (u > 1 && cerceveli(u) > cikti.uzun) u--
                u
            }
        }, ilerle)
        if (cikti.keskin.isNotEmpty()) keskinlestir(s, cikti.keskin == "baski")
        val t = if (cikti.sus.bos) s else cikti.sus.uygula(s, if (cikti.sus.filigran == "logo") Sus.logo(c) else null)
        hedef.writeBytes(cikti.sikistir(t))
        if (t !== s) t.recycle()
        s.recycle()
        if (cikti.bicim != "png") bilgiYaz(c, i.uri, hedef, cikti)
    }

    /** Şerit şerit: büyük fotoğrafın iki kopyası belleğe sığmaz. */
    private fun keskinlestir(b: Bitmap, baski: Boolean) {
        val w = b.width
        val serit = 512
        val pay = 8
        var ust = IntArray(0)  // bir önceki şeridin son satırları, değişmeden önce
        for (y in 0 until b.height step serit) {
            val u = ust.size / w
            val alt = min(b.height, y + serit + pay)
            val c = IntArray((alt - y + u) * w)
            ust.copyInto(c)
            b.getPixels(c, u * w, w, 0, y, w, alt - y)
            val son = min(b.height, y + serit)
            ust = c.copyOfRange((son - y + u - min(pay, son - y)) * w, (son - y + u) * w)
            b.setPixels(Oneri.keskinlestir(c, w, alt - y + u, baski), u * w, w, 0, y, w, son - y)
        }
    }

    // Konum bilerek yok: Android de onu izinsiz vermez
    private val BILGI = listOf(
        ExifInterface.TAG_DATETIME, ExifInterface.TAG_DATETIME_ORIGINAL, ExifInterface.TAG_DATETIME_DIGITIZED, ExifInterface.TAG_OFFSET_TIME_ORIGINAL,
        ExifInterface.TAG_MAKE, ExifInterface.TAG_MODEL, ExifInterface.TAG_EXPOSURE_TIME, ExifInterface.TAG_F_NUMBER, ExifInterface.TAG_ISO_SPEED_RATINGS,
        ExifInterface.TAG_FOCAL_LENGTH, ExifInterface.TAG_FOCAL_LENGTH_IN_35MM_FILM, ExifInterface.TAG_WHITE_BALANCE, ExifInterface.TAG_FLASH,
        ExifInterface.TAG_ARTIST, ExifInterface.TAG_COPYRIGHT,
    )

    private fun bilgiYaz(c: Context, u: Uri, hedef: File, cikti: Cikti): Unit = try {
        val eski = if (!cikti.bilgi) null else (if (u.scheme == "file") File(u.path!!).inputStream() else c.contentResolver.openInputStream(u))?.use { ExifInterface(it) }
        // Android bu yazıları ASCII'ye çevirir, Türkçe harfler "?" olurdu: yerlerine aynı boyda işaret konur, sonra baytları değiştirilir
        val yazilar = listOf(ExifInterface.TAG_ARTIST to cikti.yazar, ExifInterface.TAG_COPYRIGHT to cikti.telif).filter { it.second.isNotBlank() }
            .mapIndexed { n, (t, v) -> v.trim().toByteArray().let { Triple(t, it, "$n".repeat(max(0, 12 - it.size)) + "~tayf$n~".padEnd(it.size, '~')) } }
        ExifInterface(hedef.path).run {
            for (t in BILGI) eski?.getAttribute(t)?.let { setAttribute(t, it) }
            for ((t, _, isaret) in yazilar) setAttribute(t, isaret)
            setAttribute(ExifInterface.TAG_SOFTWARE, "Tayf")
            saveAttributes()
        }
        if (yazilar.isNotEmpty()) {
            val b = hedef.readBytes()
            for ((_, v, isaret) in yazilar) {
                val i = isaret.toByteArray()
                for (y in 0..b.size - i.size) if (i.indices.all { b[y + it] == i[it] }) for (n in i.indices) b[y + n] = v.getOrElse(n) { 32 }  // kısa yazı boşlukla tamamlanır
            }
            hedef.writeBytes(b)
        }
        Unit
    } catch (e: IOException) {
        // çekim bilgisi okunamayan ya da yazılamayan fotoğraf da kaydedilir
    }

    /** Galeride Pictures/Tayf içine koyar. */
    fun galeriye(c: Context, f: File, ad: String, tur: String = "image/jpeg"): Uri {
        val r = c.contentResolver
        val v = ContentValues().apply {
            put(MediaStore.Images.Media.DISPLAY_NAME, ad)
            put(MediaStore.Images.Media.MIME_TYPE, tur)
            put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/Tayf")
            put(MediaStore.Images.Media.IS_PENDING, 1)
        }
        val u = r.insert(MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v) ?: throw IOException("MediaStore")
        try {
            (r.openOutputStream(u) ?: throw IOException("MediaStore")).use { o -> f.inputStream().use { it.copyTo(o) } }
            r.update(u, ContentValues().apply { put(MediaStore.Images.Media.IS_PENDING, 0) }, null, null)
        } catch (e: IOException) {
            r.delete(u, null, null)
            throw e
        }
        return u
    }

    /** Sistemin fotoğraf seçicisi; izin istemez. */
    fun secici(cok: Boolean = false): Intent = if (Build.VERSION.SDK_INT >= 33) Intent(MediaStore.ACTION_PICK_IMAGES).setType("image/*").apply {
        if (cok) putExtra(MediaStore.EXTRA_PICK_IMAGES_MAX, minOf(100, MediaStore.getPickImagesMaxLimit()))
    } else Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("image/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, cok)
}
