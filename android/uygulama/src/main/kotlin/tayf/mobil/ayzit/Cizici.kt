// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.content.Context
import android.graphics.Bitmap
import android.graphics.RectF
import android.net.Uri
import android.os.Handler
import android.os.Looper
import tayf.cekirdek.Ayar
import tayf.cekirdek.Bolge
import tayf.cekirdek.Bul
import tayf.cekirdek.Duzelt
import tayf.cekirdek.Isle
import tayf.cekirdek.Kaynak
import tayf.cekirdek.Kirp
import tayf.cekirdek.Leke
import tayf.cekirdek.Maske
import tayf.cekirdek.Nokta
import tayf.cekirdek.Oneri
import tayf.cekirdek.donusum
import tayf.mobil.ortak.BitmapKaynak
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Zeka
import tayf.mobil.ortak.bitmap
import java.io.IOException
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.ceil
import kotlin.math.max

/** Önizlemeyi arka planda çizer. Yetişemezse aradaki istekleri atlar: kaydırıcı hep son değeri gösterir. */
class Cizici(private val c: Context, private val uri: Uri) {
    private val is_ = Executors.newSingleThreadExecutor()
    private val yanIs = Executors.newSingleThreadExecutor()
    private val ekran = Handler(Looper.getMainLooper())
    private val sira = AtomicReference<(() -> Unit)?>()
    private val yanSira = AtomicReference<(() -> Unit)?>()
    private lateinit var kucuk: BitmapKaynak   // 1600: olağan görünüm
    private lateinit var hizli: BitmapKaynak   // kaydırıcı sürüklenirken
    private lateinit var minik: BitmapKaynak   // hazır ayarların küçük resimleri
    private var net: Pair<Int, BitmapKaynak>? = null  // yakınlaşınca
    @Volatile private var kapandi = false
    @Volatile private var surum = 0

    /** Kırpılmamış fotoğrafın boyu (1600'lük kopyada). */
    val en get() = kucuk.en
    val boy get() = kucuk.boy
    val kaynak: Kaynak get() = kucuk

    fun yukle(bitti: () -> Unit, hata: (Throwable) -> Unit) {
        is_.execute {
            try {
                val b = Fotograf.oku(c, uri, Isle.TUVAL)
                fun kopya(uzun: Int): BitmapKaynak {
                    val k = uzun.toFloat() / max(b.width, b.height)
                    return BitmapKaynak(if (k >= 1) b else Bitmap.createScaledBitmap(b, max(1, Math.round(b.width * k)), max(1, Math.round(b.height * k)), true))
                }
                kucuk = BitmapKaynak(b)
                hizli = kopya(800)
                minik = kopya(220)
                ekranda(bitti)
            } catch (e: IOException) {
                ekranda { hata(e) }
            } catch (e: SecurityException) {  // fotoğrafın izni geri alınmış
                ekranda { hata(e) }
            } catch (e: OutOfMemoryError) {
                ekranda { hata(e) }
            }
        }
    }

    private fun ekranda(f: () -> Unit) = ekran.post { if (!kapandi) f() }

    private fun sirala(s: AtomicReference<(() -> Unit)?>, nerede: java.util.concurrent.ExecutorService, f: () -> Unit) {
        if (!kapandi && s.getAndSet(f) == null) nerede.execute { s.getAndSet(null)?.invoke() }
    }

    val kucukKaynak: Kaynak get() = hizli

    /** Ekranda fotoğrafın yerine ya da üstünde gösterilenler; kaydedilene girmez. */
    @Volatile var patlama = false
    @Volatile var toz = false
    @Volatile var vektorskop = false

    private fun isaretle(c: IntArray, en: Int, boy: Int, k: Kaynak): IntArray {
        if (toz) return Oneri.toz(c, en, boy, max(k.en, k.boy).toDouble() / Isle.TUVAL)
        if (patlama) Oneri.patlama(c)
        return c
    }

    /** bitti: resim, histogram, istendiyse vektörskop */
    fun ciz(p: Ayar, suruyor: Boolean, bitti: (Bitmap, IntArray, Bitmap?) -> Unit) {
        val n = ++surum
        sirala(sira, is_) {
            val k = if (suruyor) hizli else kucuk
            val d = donusum(k.en, k.boy, p.kirp)
            val piksel = Isle.isle(k, p)
            val dagilim = dagilim(piksel)
            val v = if (vektorskop) Bitmap.createBitmap(Oneri.vektorskop(piksel), 160, 160, Bitmap.Config.ARGB_8888) else null
            val b = isaretle(piksel, d.en, d.boy, k).bitmap(d.en, d.boy)
            // Sürüklerken geç kalan kare de gösterilir; bırakınca yalnız sonuncusu
            ekranda { if (suruyor || n == surum) bitti(b, dagilim, v) }
        }
    }

    private val ortuSira = AtomicReference<(() -> Unit)?>()

    /** Maskenin kapladığı yer, yarı saydam kırmızı. */
    fun ortu(p: Ayar, g: List<Maske>, bitti: (Bitmap) -> Unit) = sirala(ortuSira, is_) {
        val d = donusum(hizli.en, hizli.boy, p.kirp)
        val a = Isle.maskeYeri(hizli, p, g)
        // Renkler alfayla çarpılı değil: Bitmap kendisi çarpar
        val b = Bitmap.createBitmap(IntArray(a.size) { (a[it].coerceIn(0f, 1f) * 140).toInt() shl 24 or 0xE0332C }, d.en, d.boy, Bitmap.Config.ARGB_8888)
        ekranda { bitti(b) }
    }

    /** Lekenin kapanacağı dokuyu arar. */
    fun leke(p: Ayar, n: List<Nokta>, r: Double, bitti: (Leke) -> Unit) {
        if (!kapandi) is_.execute { Isle.lekeSil(kucuk, p, n, r).let { l -> ekranda { bitti(l) } } }
    }

    /** Kırmızı, yeşil ve mavinin 128 basamaklı dağılımı. */
    private fun dagilim(c: IntArray): IntArray {
        val d = IntArray(384)
        for (i in c.indices step 3) {
            d[c[i] shr 17 and 127]++
            d[128 + (c[i] shr 9 and 127)]++
            d[256 + (c[i] shr 1 and 127)]++
        }
        return d
    }

    private var onceki: Pair<tayf.cekirdek.Kirp, Bitmap>? = null

    /** Düzenlemeden önceki hâl, aynı kırpmayla. Saklanır: basılı tutunca beklemeden görünsün. */
    fun once(p: Ayar, bitti: (Bitmap) -> Unit) {
        onceki?.takeIf { it.first == p.kirp }?.let { return bitti(it.second) }
        if (kapandi) return
        is_.execute {
            val d = donusum(kucuk.en, kucuk.boy, p.kirp)
            val b = Isle.isle(kucuk, Ayar.BOS.ile(p.kirp)).bitmap(d.en, d.boy)
            ekranda {
                onceki = p.kirp to b
                bitti(b)
            }
        }
    }

    /** Görünen yerin (0..1) ekran çözünürlüğüne yakın hâli. */
    fun netCiz(p: Ayar, oncesiDe: Boolean, gorunen: RectF, ekranUzun: Float, bitti: (Bitmap, Bitmap?, RectF) -> Unit) {
        if (ekranUzun < Isle.TUVAL * 1.15f) return
        val n = surum
        sirala(sira, is_) {
            try {
                val kirpik = donusum(kucuk.en, kucuk.boy, p.kirp).let { max(it.en, it.boy) } / max(kucuk.en, kucuk.boy).toFloat()
                val duzey = if (ekranUzun / kirpik <= 2600) 2600 else 4096
                if (net?.first != duzey) {
                    net = null
                    net = duzey to BitmapKaynak(Fotograf.oku(c, uri, duzey))
                }
                val k = net!!.second
                val d = donusum(k.en, k.boy, p.kirp)
                val y = Bolge((gorunen.left * d.en).toInt(), (gorunen.top * d.boy).toInt(),
                    ceil(gorunen.right * d.en).toInt().coerceAtMost(d.en), ceil(gorunen.bottom * d.boy).toInt().coerceAtMost(d.boy))
                if (k.en > kucuk.en && y.en > 0 && y.boy > 0) {
                    val b = isaretle(Isle.isle(k, p, y), y.en, y.boy, k).bitmap(y.en, y.boy)
                    val r = RectF(y.x0.toFloat() / d.en, y.y0.toFloat() / d.boy, y.x1.toFloat() / d.en, y.y1.toFloat() / d.boy)
                    val o = if (oncesiDe) Isle.isle(k, Ayar.BOS.ile(p.kirp), y).bitmap(y.en, y.boy) else null
                    ekranda { if (n == surum) bitti(b, o, r) }
                }
            } catch (e: IOException) {
                net = null  // olağan görünüm kalır
            } catch (e: OutOfMemoryError) {
                net = null
            }
        }
    }

    /** Her ayarın bu fotoğraftaki küçük resmi, sırayla. */
    fun kucukResimler(liste: List<Ayar>, biri: (Int, Bitmap) -> Unit) = sirala(yanSira, yanIs) {
        for ((i, p) in liste.withIndex()) {
            if (kapandi || yanSira.get() != null) return@sirala  // yenisi istendi
            val b = kucukResim(p)
            ekranda { biri(i, b) }
        }
    }

    fun kucukResim(p: Ayar): Bitmap {
        val d = donusum(minik.en, minik.boy, p.kirp)
        return Isle.isle(minik, p).bitmap(d.en, d.boy)
    }

    /** Listelerdeki küçük resim; hazır ayarlarınkinden büyük. */
    fun kapak(p: Ayar): Bitmap {
        val k = (Depo.KAPAK.toFloat() / max(hizli.en, hizli.boy)).let { if (it >= 1) hizli else BitmapKaynak(Bitmap.createScaledBitmap(hizli.b, max(1, Math.round(hizli.en * it)), max(1, Math.round(hizli.boy * it)), true)) }
        val d = donusum(k.en, k.boy, p.kirp)
        return Isle.isle(k, p).bitmap(d.en, d.boy)
    }

    /** Eğik ufuk ve devrilen çizgiler için kırpma; bulunamazsa null. */
    fun duzelt(p: Ayar, tur: Duzelt.Tur, bitti: (Kirp?) -> Unit) {
        if (!kapandi) yanIs.execute { Duzelt.bul(kucuk, p, tur).let { ekranda { bitti(it) } } }
    }

    /** Kırpma önerileri, iyiden kötüye; oran piksel olarak en/boy. */
    fun kirpOner(k: Kirp, oran: Double?, bitti: (List<List<Double>>) -> Unit) {
        if (!kapandi) yanIs.execute {
            val d = donusum(hizli.en, hizli.boy, k)
            Oneri.kirpma(Isle.isle(hizli, Ayar.BOS.ile(k.copy(kutu = Kirp.TAM))), d.en, d.boy, oran).let { ekranda { bitti(it) } }
        }
    }

    /** Fotoğrafın bir yerini (Bul.KISI ya da Bul.MANZARA) bulup maske yapar; yoksa null. */
    fun bul(p: Ayar, yer: String, bitti: (Result<Maske?>) -> Unit) {
        if (!kapandi) yanIs.execute {
            val m = try {
                val g = Bul.girdi(kucuk, p)
                val kisi = yer in Bul.KISI
                Result.success(Zeka.kullan(c, if (kisi) "kisi.onnx" else "manzara.onnx") { kos -> if (kisi) Bul.kisi(g, yer, kos) else Bul.manzara(g, yer, kos) }?.let { Bul.maske(yer, it) })
            } catch (e: ai.onnxruntime.OrtException) {
                Result.failure(e)
            } catch (e: IOException) {
                Result.failure(e)
            } catch (e: LinkageError) {  // telefonun işlemcisi desteklenmiyor
                Result.failure(e)
            } catch (e: OutOfMemoryError) {
                Result.failure(e)
            }
            ekranda { bitti(m) }
        }
    }

    fun kapat() {
        kapandi = true
        is_.shutdown()
        yanIs.shutdown()
    }
}
