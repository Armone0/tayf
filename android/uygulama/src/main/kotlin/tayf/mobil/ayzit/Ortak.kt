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
/** belirsiz: ne kadar süreceği bilinmez, çubuk gidip gelir. */
internal class Ilerleme(private val a: Activity, baslik: String, belirsiz: Boolean = false) {
    private val cubuk = ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal).apply {
        max = 1000
        progressTintList = ColorStateList.valueOf(T.VURGU)
        indeterminateTintList = ColorStateList.valueOf(T.VURGU)
        isIndeterminate = belirsiz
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
