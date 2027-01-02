// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.app.Activity
import android.content.Context
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.WindowManager
import android.widget.ProgressBar
import org.json.JSONObject
import tayf.cekirdek.Ayar
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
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

internal fun Activity.yildizSor(simdi: Int, sec: (Int) -> Unit) {
    AltPencere(this, c("Yıldız ver")) { pencere ->
        addView(dizi(false) {
            gravity = Gravity.CENTER
            for (n in 1..5) addView(yazi("★", 34f, if (n <= simdi) T.VURGU else T.KAPALI).apply {
                gravity = Gravity.CENTER
                contentDescription = "$n"
                dugmeOl {
                    pencere.kapat()
                    sec(if (n == simdi) 0 else n)  // aynı yıldıza yeniden dokunmak kaldırır
                }
            }, yer(0, dp(60), 1f))
        }, yer(DOLU, SARMA))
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
    AltPencere(this, c("Fotoğrafı kaydet")) { pencere ->
        addView(yazi(c("Fotoğrafının aslı değişmez, yeni bir kopya oluşur."), 13f, T.YAZI3))
        addView(Secmeli(context, listOf(c("Tam boy")) + BOYLAR.drop(1).map { "$it px" }, BOYLAR.indexOf(boy)) { boy = BOYLAR[it] }.apply { setPadding(0, dp(12), 0, dp(4)) })
        val cubuk = Kaydirici(context, c("Kalite"), 50.0, 100.0, 1.0, 92.0) { v, _ -> kalite = v.toInt() }.apply {
            deger = kalite.toDouble()
            visibility = if (png) android.view.View.GONE else android.view.View.VISIBLE
        }
        addView(Secmeli(context, listOf("JPEG", "PNG"), if (png) 1 else 0) {
            png = it == 1
            cubuk.visibility = if (png) android.view.View.GONE else android.view.View.VISIBLE
        }.apply { setPadding(0, dp(4), 0, dp(4)) })
        addView(cubuk, yer(DOLU, SARMA).bosluk(sol = -dp(16), sag = -dp(16)))
        fun basla(paylas: Boolean) {
            pencere.kapat()
            t.edit().putInt("uzun", boy).putBoolean("png", png).putInt("kalite", kalite).apply()
            disaAktar(nerede, isler(), boy, if (png) 0 else kalite, paylas)
        }
        addView(dizi(false) {
            addView(dugme(c("Paylaş")) { basla(true) }, yer(0, SARMA, 1f))
            addView(dugme(c("Galeriye kaydet"), true) { basla(false) }, yer(0, SARMA, 1f).bosluk(sol = dp(10)))
        }, yer(DOLU, SARMA).bosluk(ust = dp(12)))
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
