// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.app.Activity
import android.content.Context
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ProgressBar
import org.json.JSONObject
import tayf.cekirdek.Ayar
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.etiket
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.File
import java.io.IOException
import java.util.concurrent.Executor

// Düzenleme ekranı ile Kütüphane'nin birlikte kullandıkları.

internal fun temizAd(s: String) = s.replace(Regex("[/\\\\:*?\"<>|]"), "_")

/** Kopyalanan ayarlar ve hangilerinin seçildiği. */
internal fun Context.pano(): Pair<Ayar, List<String>>? = tercih().getString("pano", null)?.let { s ->
    val d = JSONObject(s)
    Ayar.oku(d.getJSONObject("ayar")) to d.getJSONArray("adlar").let { a -> List(a.length()) { a.getString(it) } }
}

/** Masaüstündeki renk etiketleri, sırasıyla 1'den 5'e. */
internal val ETIKETLER = listOf<Pair<() -> String, Int>>({ c("Kırmızı") } to 0xFFE5484D.toInt(), { c("Sarı") } to 0xFFE8C13A.toInt(), { c("Yeşil") } to 0xFF46A758.toInt(),
    { c("Mavi") } to 0xFF3E82F7.toInt(), { c("Mor") } to 0xFF9A5CD0.toInt())

/** Yıldız, seçildi/reddedildi ve renk etiketi. Dokundukça uygulanır; seçili olana yeniden dokunmak kaldırır. */
internal fun Activity.isaretSor(ilk: Ayar, uygula: ((Ayar) -> Ayar) -> Unit) {
    var p = ilk
    AltPencere(this, c("İşaretle")) {
        val icerik = this
        lateinit var kur: () -> Unit
        fun yap(f: (Ayar) -> Ayar) {
            p = f(p)
            uygula(f)
            kur()
        }
        val govde = dizi(true)
        kur = {
            govde.removeAllViews()
            govde.addView(dizi(false) {
                for (n in 1..5) addView(yazi("★", 34f, if (n <= p.yildiz) T.VURGU else T.KAPALI).apply {
                    gravity = Gravity.CENTER
                    contentDescription = "$n"
                    val y = if (n == p.yildiz) 0 else n
                    dugmeOl { yap { it.yildizla(y) } }
                }, yer(0, dp(56), 1f))
            }, yer(DOLU, SARMA).bosluk(alt = dp(10)))
            govde.addView(Bolmeli(icerik.context, listOf("✕ " + c("Reddet"), c("Bayrak yok"), "✓ " + c("Seç")), p.bayrak + 1) { n -> yap { it.bayrakla(n - 1) } }, yer(DOLU, SARMA).bosluk(alt = dp(16)))
            govde.addView(dizi(false) {
                ETIKETLER.forEachIndexed { i, (ad, renk) ->
                    val secili = p.etiket == i + 1
                    addView(FrameLayout(context).apply {
                        val b = dp(if (secili) 44 else 32)
                        addView(View(context).apply { background = yuvarlak(0, 22f, if (secili) T.VURGU else 0) }, FrameLayout.LayoutParams(b, b, Gravity.CENTER))
                        addView(View(context).apply { background = yuvarlak(renk, 16f) }, FrameLayout.LayoutParams(dp(32), dp(32), Gravity.CENTER))
                        contentDescription = ad()
                        isSelected = secili
                        val y = if (secili) 0 else i + 1
                        dugmeOl { yap { it.etiketle(y) } }
                    }, yer(0, dp(48), 1f))
                }
            })
        }
        kur()
        addView(govde, yer(DOLU, SARMA))
    }.ac()
}

/** Uzun işin ilerlemesi; geri tuşuyla kapanmaz, ekran açık kalır. */
internal class Ilerleme(private val a: Activity, baslik: String) {
    private val cubuk = ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal).apply {
        max = 1000
        progressTintList = ColorStateList.valueOf(T.VURGU)
    }
    private val pencere = AltPencere(a, baslik) { addView(cubuk, yer(DOLU, SARMA)) }.kapatilamaz().ac()

    init {
        a.window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    fun goster(o: Float) = a.runOnUiThread { cubuk.progress = (o * 1000).toInt() }

    fun bitti(f: () -> Unit) = a.runOnUiThread {
        a.window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        pencere.kapat()
        if (!a.isDestroyed) f()
    }
}

private val BOYLAR = listOf(0, 4096, 2048, 1080)

/** Boy, biçim ve kalite sorar; bir ya da çok fotoğrafı galeriye kaydeder ya da paylaşır. Seçimler hatırlanır. */
internal fun Activity.disaAktarPenceresi(nerede: Executor, isler: () -> List<Is>) {
    val t = tercih()
    var boy = t.getInt("uzun", 0).let { if (it in BOYLAR) it else 0 }
    var png = t.getBoolean("png", false)
    var kalite = t.getInt("kalite", 92).coerceIn(50, 100)
    AltPencere(this, c("Fotoğrafı kaydet"), c("Fotoğrafının aslı değişmez, yeni bir kopya oluşur.")) { pencere ->
        addView(etiket(c("Uzun kenar")))
        addView(Bolmeli(context, listOf(c("Tam boy")) + BOYLAR.drop(1).map { "$it" }, BOYLAR.indexOf(boy)) { boy = BOYLAR[it] }, yer(DOLU, SARMA).bosluk(alt = dp(16)))
        val cubuk = Kaydirici(context, c("Kalite"), 50.0, 100.0, 1.0, 92.0) { v, _ -> kalite = v.toInt() }.apply {
            deger = kalite.toDouble()
            visibility = if (png) View.GONE else View.VISIBLE
        }
        addView(etiket(c("Biçim")))
        addView(Bolmeli(context, listOf("JPEG", "PNG"), if (png) 1 else 0) {
            png = it == 1
            cubuk.visibility = if (png) View.GONE else View.VISIBLE
        }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
        addView(cubuk, yer(DOLU, SARMA).bosluk(sol = -dp(12), sag = -dp(12)))
        fun basla(paylas: Boolean) {
            pencere.kapat()
            t.edit().putInt("uzun", boy).putBoolean("png", png).putInt("kalite", kalite).apply()
            disaAktar(nerede, isler(), boy, if (png) 0 else kalite, paylas)
        }
        addView(pencereDugmeleri(dugme(c("Paylaş")) { basla(true) }, dugme(c("Galeriye kaydet"), true) { basla(false) }), yer(DOLU, SARMA).bosluk(ust = dp(12)))
    }.ac()
}

private fun Activity.disaAktar(nerede: Executor, isler: List<Is>, uzun: Int, kalite: Int, paylas: Boolean) {
    val ilerle = Ilerleme(this, c("Kaydediliyor..."))
    val uyg = applicationContext
    nerede.execute {
        val dosyalar = ArrayList<File>()
        var hata: String? = null
        var sorunlu = 0
        val k = Saglayici.klasor(uyg)
        k.listFiles()?.forEach { it.delete() }
        for ((n, i) in isler.withIndex()) {
            val kok = temizAd(i.ad.substringBeforeLast('.')) + "-tayf"
            val uzanti = if (kalite == 0) ".png" else ".jpg"
            val f = generateSequence(1) { it + 1 }.map { File(k, if (it == 1) kok + uzanti else "$kok ($it)$uzanti") }.first { it !in dosyalar }
            try {
                Fotograf.disaAktar(uyg, i, uzun, f, kalite) { o -> ilerle.goster((n + o) / isler.size) }
                if (!paylas) Fotograf.galeriye(uyg, f, f.name, if (kalite == 0) "image/png" else "image/jpeg")
                dosyalar += f
            } catch (e: IOException) {
                hata = c("Fotoğraf kaydedilemedi. Telefonda yer kalmamış olabilir.")
            } catch (e: SecurityException) {
                hata = c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir.")
            } catch (e: OutOfMemoryError) {
                hata = c("Bu fotoğraf tam boyda belleğe sığmadı. 2048 px seçip yeniden dene.")
            }
            if (!paylas) f.delete()
            sorunlu = n + 1 - dosyalar.size
        }
        ilerle.bitti {
            when {
                hata != null && isler.size == 1 -> bildir(hata)
                hata != null -> bildir(c("%d fotoğraf kaydedilemedi.").format(sorunlu) + " " + hata)
                !paylas -> bildir(c("Galeriye kaydedildi: Pictures/Tayf"))
            }
            if (paylas && dosyalar.isNotEmpty()) Saglayici.paylas(this, dosyalar)
        }
    }
}
