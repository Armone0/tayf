// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Shader
import android.os.Handler
import android.os.Looper
import android.util.LruCache
import tayf.cekirdek.Ayar
import tayf.cekirdek.Duzlem
import tayf.cekirdek.Isle
import tayf.cekirdek.Katalog
import tayf.cekirdek.umay.Efekt
import tayf.cekirdek.umay.Katman
import tayf.mobil.ortak.BitmapKaynak
import tayf.mobil.ortak.bitmap
import java.nio.ByteBuffer
import java.util.concurrent.Executors
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/** Çizerin fotoğrafları aldığı yer. */
interface Kaynaklar {
    /** Filtresi ve efekti uygulanmış fotoğraf; hazır değilse eldeki en yakını, o da yoksa null. */
    fun foto(k: Katman): Bitmap?

    /** ALPHA_8; 255 görünen yer. */
    fun maske(k: Katman): Bitmap?

    /** Maskenin r (maske pikseli) şişmiş, s bulanık gölgesi ve dört yanındaki pay. */
    fun siluet(k: Katman, r: Double, s: Double): Pair<Bitmap, Int>?
}

fun Duzlem.alfa(): Bitmap = Bitmap.createBitmap(en, boy, Bitmap.Config.ALPHA_8).also { b ->
    val s = b.rowBytes
    val t = ByteArray(s * boy)
    for (y in 0 until boy) for (x in 0 until en) t[y * s + x] = (v[y * en + x] * 255 + 0.5f).toInt().toByte()
    b.copyPixelsFromBuffer(ByteBuffer.wrap(t))
}

fun Bitmap.duzlem(): Duzlem = ByteArray(rowBytes * height).let { t ->
    copyPixelsToBuffer(ByteBuffer.wrap(t))
    Duzlem(width, height, FloatArray(width * height) { (t[it / width * rowBytes + it % width].toInt() and 255) / 255f })
}

/** Bir tasarımın fotoğrafları. Ağır hesap arka planda yapılır, bitince hazir() çağrılır; tam: dışa aktarma için hepsi beklenir. */
class Resimler(private val depo: UmayDepo, private val id: String, private val uzun: Int, private val tam: Boolean = false, private val hazir: () -> Unit = {}) : Kaynaklar {
    private class Onbellek<K : Any>(mb: Int) : LruCache<K, Bitmap>(mb shl 10) {
        override fun sizeOf(k: K, b: Bitmap) = b.byteCount / 1024 + 1
    }

    private val asil = Onbellek<String>(if (tam) 60 else 90)
    private val islenmis = Onbellek<String>(if (tam) 1 else 110)
    private val maskeler = Onbellek<String>(24)
    private val siluetler = HashMap<String, Pair<Bitmap, Int>>()
    private val son = HashMap<String, Bitmap>()  // katmanın son hesaplanan hâli: yenisi gelene kadar o görünür
    private val sirada = LinkedHashMap<String, Pair<String, () -> Unit>>()  // iş türü ve katman -> anahtar, iş; yenisi eskisinin yerine geçer
    private val surenler = HashSet<String>()
    private val bozuk = HashSet<String>()
    private val is_ = Executors.newSingleThreadExecutor()
    private val ekran = Handler(Looper.getMainLooper())
    @Volatile private var kapandi = false

    /** Kaydırıcı sürüklenirken küçük hesaplanır. */
    var hizli = false

    private fun asli(ad: String, boy: Int): Bitmap? {
        asil.get("$ad|$boy")?.let { return it }
        val yol = depo.dosya(id, ad).path
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(yol, o)
        if (o.outWidth <= 0) return null
        val buyuk = max(o.outWidth, o.outHeight)
        var n = 1
        while (buyuk / (n * 2) >= boy) n *= 2
        var b = BitmapFactory.decodeFile(yol, BitmapFactory.Options().apply { inSampleSize = n }) ?: return null
        val k = boy.toDouble() / max(b.width, b.height)
        if (k < 1) b = Bitmap.createScaledBitmap(b, max(1, (b.width * k).roundToInt()), max(1, (b.height * k).roundToInt()), true)
        asil.put("$ad|$boy", b)
        return b
    }

    private fun sade(k: Katman) = k.filtre.isEmpty() && k.ayar.isEmpty() && (k.efekt.isEmpty() || k.efektGuc == 0.0)
    private fun anahtar(k: Katman, boy: Int) = if (sade(k)) "${k.resim}|$boy" else "${k.resim}|$boy|${k.filtre}|${k.filtreGuc}|${k.efekt}|${k.efektGuc}|${k.ayar}"

    private fun hesapla(k: Katman, boy: Int): Bitmap? = asli(k.resim, boy)?.let { b -> if (sade(k)) b else isle(b, k) }

    override fun foto(k: Katman): Bitmap? {
        if (k.resim.isEmpty()) return ornek(k.ornek, k.en >= k.boy)
        if (tam) return hesapla(k, uzun)
        val boy = if (hizli && !sade(k)) min(uzun, HIZLI) else uzun
        val a = anahtar(k, boy)
        val ad = "${k.id}|${k.resim}"
        islenmis.get(a)?.let {
            son[ad] = it
            return it
        }
        iste("f$ad", a) {
            hesapla(k, boy)?.let { b ->
                ekran.post {
                    islenmis.put(a, b)
                    son[ad] = b
                }
            }
        }
        return son[ad] ?: son.entries.firstOrNull { it.key.endsWith("|" + k.resim) }?.value
    }

    /** yer için bekleyen iş varsa yerine bunu koyar. */
    private fun iste(yer: String, anahtar: String, f: () -> Unit) {
        if (kapandi || anahtar in surenler || anahtar in bozuk || sirada[yer]?.first == anahtar) return
        sirada[yer] = anahtar to f
        is_.execute {
            var calisan: Pair<String, () -> Unit>? = null
            val bekle = java.util.concurrent.CountDownLatch(1)
            ekran.post {
                sirada.keys.firstOrNull()?.let { calisan = sirada.remove(it) }
                calisan?.let { surenler += it.first }
                bekle.countDown()
            }
            while (!bekle.await(200, java.util.concurrent.TimeUnit.MILLISECONDS)) if (kapandi) return@execute
            val (a, is_) = calisan ?: return@execute
            val olmadi = try {
                is_()
                false
            } catch (e: OutOfMemoryError) {
                true
            }
            ekran.post {
                surenler -= a
                if (olmadi) bozuk += a  // aynı işi durmadan denemesin
                if (!kapandi) hazir()
            }
        }
    }

    /** Hesaplanan ya da sırada bekleyen iş kaldı mı. */
    val mesgul get() = sirada.isNotEmpty() || surenler.isNotEmpty()

    /** Parmakla boyanan maske: kaydedilene kadar dosyadakinin yerine geçer. */
    var boyanan: Pair<Int, Bitmap>? = null

    override fun maske(k: Katman): Bitmap? {
        boyanan?.let { (no, b) -> if (no == k.id) return b }
        if (k.maske.isEmpty()) return null
        return maskeler.get(k.maske) ?: depo.maskeOku(id, k.maske)?.alfa()?.also { maskeler.put(k.maske, it) }
    }

    override fun siluet(k: Katman, r: Double, s: Double): Pair<Bitmap, Int>? {
        if (k.maske.isEmpty() || boyanan?.first == k.id) return null
        val r1 = Math.rint(r * 2) / 2
        val s1 = Math.rint(s * 2) / 2
        val a = "${k.maske}|$r1|$s1"
        siluetler[a]?.let { return it }
        fun yap() = depo.maskeOku(id, k.maske)?.let { m -> Efekt.siluet(m, r1, s1).let { (d, pay) -> d.alfa() to pay } }
        if (tam) return yap()
        val tur = if (s1 > 0) "g" else "k"
        iste("$tur${k.id}", a) { yap()?.let { y -> ekran.post { siluetler.keys.filter { it.startsWith(k.maske) && (it.substringAfterLast('|') == "0.0") == (s1 == 0.0) }.toList().forEach(siluetler::remove); siluetler[a] = y } } }
        return siluetler.entries.firstOrNull { it.key.startsWith(k.maske) && (it.key.substringAfterLast('|') == "0.0") == (s1 == 0.0) }?.value
    }

    /** Filtre ve efekt listesindeki küçük resim için. Arka plandan çağrılır. */
    fun kucuk(ad: String, boy: Int) = if (ad.isEmpty()) ornek(0, false) else asli(ad, boy)

    fun kapat() {
        kapandi = true
        is_.shutdownNow()
    }

    companion object {
        const val HIZLI = 560

        /** Umay'ın kendi filtreleri; önlerinde Ayzıt'ın hazır ayarları durur. */
        private val EK = linkedMapOf(
            "Altın saat" to """{"sicaklik":38,"ton":8,"pozlama":0.15,"parlak":-25,"golge":18,"canlilik":25,"rb_golge_t":28,"rb_golge_d":18}""",
            "Pastel" to """{"pozlama":0.35,"kontrast":-28,"doygunluk":-18,"golge":30,"siyah":25,"canlilik":12}""",
            "Gece mavisi" to """{"sicaklik":-38,"pozlama":-0.3,"kontrast":18,"rb_golge_t":225,"rb_golge_d":35,"vinyet":-25}""",
            "Kahverengi" to """{"doygunluk":-100,"rb_genel_t":32,"rb_genel_d":38,"kontrast":8,"siyah":10}""",
            "Sert" to """{"kontrast":50,"netlik":45,"siyah":-25,"doygunluk":-15}""",
            "Mat" to """{"kontrast":-18,"siyah":45,"beyaz":-18,"doygunluk":-12}""",
            "Pembe rüya" to """{"ton":32,"pozlama":0.25,"parilti":45,"rb_parlak_t":330,"rb_parlak_d":24,"kontrast":-10}""",
            "Sonbahar" to """{"sicaklik":24,"canlilik":30,"hsl_t3":-60,"hsl_d3":20,"hsl_t2":-25,"golge":15}""",
            "Eski fotoğraf" to """{"doygunluk":-35,"sicaklik":22,"siyah":35,"beyaz":-25,"gren":35,"vinyet":-35,"rb_golge_t":190,"rb_golge_d":14}""",
            "Parlak" to """{"pozlama":0.3,"golge":35,"canlilik":30,"netlik":12,"beyaz":15}""",
        )
        val filtreler: List<Pair<String, Ayar>> get() = Katalog.hazir.map { it.first to Ayar.oku(it.second) } + EK.map { (ad, s) -> ad to Ayar.oku(org.json.JSONObject(s)) }

        /** Filtre, elle verilen ayarlar, sonra efekt. */
        fun isle(b: Bitmap, k: Katman): Bitmap {
            var a = Ayar.BOS
            if (k.filtre.isNotEmpty()) filtreler.firstOrNull { it.first == k.filtre }?.let { a = a.hazirUygula(it.second, k.filtreGuc / 100) }
            if (k.ayar.isNotEmpty()) a = a.ile(k.ayar.mapValues { (ad, v) -> Katalog.tanimlar[ad]?.let { (a[ad] + v).coerceIn(it.az, it.cok) } ?: 0.0 }.filterKeys { it in Katalog.tanimlar })
            var c = if (k.filtre.isEmpty() && k.ayar.isEmpty()) IntArray(b.width * b.height).also { b.getPixels(it, 0, b.width, 0, 0, b.width, b.height) } else Isle.isle(BitmapKaynak(b), a)
            if (k.efekt.isNotEmpty()) c = Efekt.uygula(k.efekt, k.efektGuc, c, b.width, b.height)
            return c.bitmap(b.width, b.height)
        }

        private val MANZARA = listOf(
            Triple(listOf("#f9c784", "#f2706b", "#7a3b69"), "#fff1cf", listOf("#a24a6f", "#6b2f5e", "#3c1d44")), Triple(listOf("#8fd3e8", "#d6f0ef", "#fdf6e3"), "#fff7d6", listOf("#7fb7a4", "#3f8577", "#1f5651")),
            Triple(listOf("#1a1c4b", "#4b3f8f", "#d67ba8"), "#fdf3ff", listOf("#4a3a80", "#2b2560", "#15153a")), Triple(listOf("#f3e3cf", "#ecc9a5", "#dba47c"), "#fff8ea", listOf("#c58a63", "#97603f", "#5e3926")),
        )
        private val ornekler = HashMap<Int, Bitmap>()

        /** Fotoğraf gelene kadar çerçevede duran, çizilmiş manzara (bilgisayardaki ornek_resim). */
        @Synchronized fun ornek(no: Int, yatay: Boolean): Bitmap = ornekler.getOrPut(no % 4 * 2 + if (yatay) 1 else 0) {
            val w = if (yatay) 640 else 480
            val h = if (yatay) 400 else 600
            val (gok, gunes, tepe) = MANZARA[no % 4]
            val b = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
            val k = Canvas(b)
            val p = Paint(Paint.ANTI_ALIAS_FLAG)
            p.shader = LinearGradient(0f, 0f, 0f, h * 0.75f, gok.map(Color::parseColor).toIntArray(), null, Shader.TileMode.CLAMP)
            k.drawPaint(p)
            val isik = Color.parseColor(gunes)
            p.shader = RadialGradient(w * 0.64f, h * 0.36f, w * 0.5f, isik and 0xFFFFFF or (130 shl 24), isik and 0xFFFFFF, Shader.TileMode.CLAMP)
            k.drawPaint(p)
            p.shader = null
            p.color = isik
            k.drawCircle(w * 0.64f, h * 0.36f, w * 0.1f, p)
            tepe.forEachIndexed { i, r ->
                val y = Path().apply { moveTo(0f, h.toFloat()) }
                for (j in 0..40) {
                    val x = j / 40.0
                    y.lineTo((x * w).toFloat(), (h * (0.56 + i * 0.13) - h * (0.055 * sin(x * (5 + 2 * i) + i * 2 + no) + 0.022 * sin(x * (13 - i) + no * 3))).toFloat())
                }
                y.lineTo(w.toFloat(), h.toFloat())
                p.color = Color.parseColor(r)
                k.drawPath(y, p)
            }
            b
        }
    }
}
