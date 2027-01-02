// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.graphics.BitmapFactory
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import tayf.mobil.ayzit.AyzitEkran
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.komutlar
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.IOException

/** Açılış: fotoğraf seçme, son açılanlar, ayarlar. Telefona yeni modül gelince buraya kendi kartıyla eklenir. */
class AnaEkran : Activity() {
    private lateinit var depo: Depo
    private lateinit var liste: LinearLayout

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        liste = dizi(true)
        kokKur(ScrollView(this).apply {
            addView(dizi(true) {
                setPadding(dp(20), dp(14), dp(20), dp(24))
                addView(dizi(false) {
                    gravity = Gravity.CENTER_VERTICAL
                    addView(ImageView(context).apply {
                        setImageResource(R.drawable.logo)
                        setPadding(-dp(9), -dp(9), -dp(9), -dp(9))  // simgenin çevresindeki boşluk burada gerekmez
                        background = yuvarlak(getColor(R.color.simge_zemin), 11f)
                        clipToOutline = true
                    }, yer(dp(40), dp(40)))
                    addView(yazi("Tayf", 24f, kalin = true), yer(0, SARMA, 1f).bosluk(sol = dp(12)))
                    addView(simgeDugme(R.drawable.s_ayarlar, c("Ayarlar")) { ayarlar() })
                })
                addView(dizi(true) {
                    background = yuvarlak(T.KART, 18f, T.KART_KENAR)
                    setPadding(dp(20), dp(20), dp(20), dp(20))
                    addView(yazi("Ayzıt", 20f, kalin = true))
                    addView(yazi(c("Işık, renk, kırpma ve hazır ayarlar"), 14f, T.YAZI2), yer(SARMA, SARMA).bosluk(ust = dp(4), alt = dp(18)))
                    addView(dugme(c("Fotoğraf aç"), true) { sec() }, yer(DOLU, dp(50)))
                }, yer(DOLU, SARMA).bosluk(ust = dp(20)))
                addView(liste, yer(DOLU, SARMA).bosluk(ust = dp(24)))
            })
        }, T.TUVAL)
    }

    override fun onResume() {
        super.onResume()
        sonlar()
    }

    private fun sonlar() {
        liste.removeAllViews()
        val hepsi = depo.hepsi()
        hepsi.drop(SON_COK).forEach(depo::sil)
        if (hepsi.isEmpty()) return
        liste.addView(yazi(c("Son açılanlar"), 15f, kalin = true), yer(SARMA, SARMA).bosluk(alt = dp(10)))
        val sutun = if (resources.configuration.screenWidthDp >= 600) 5 else 3
        for (satir in hepsi.take(SON_COK).chunked(sutun)) liste.addView(dizi(false) {
            for (n in 0 until sutun) addView(satir.getOrNull(n)?.let(::kart) ?: View(context), yer(0, dp(if (sutun == 3) 112 else 130), 1f).bosluk(sag = if (n < sutun - 1) dp(8) else 0))
        }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
    }

    private fun kart(i: Is) = FrameLayout(this).apply {
        background = yuvarlak(T.KART, 12f)
        clipToOutline = true
        addView(ImageView(context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            BitmapFactory.decodeFile(depo.kucukResim(i.id).path)?.let(::setImageBitmap)
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        contentDescription = i.ad
        isClickable = true
        isFocusable = true
        setOnClickListener { startActivity(Intent(this@AnaEkran, AyzitEkran::class.java).putExtra(AyzitEkran.ID, i.id)) }
        setOnLongClickListener {
            komutlar(i.ad, listOf(c("Listeden çıkar (fotoğrafın aslı silinmez)") to {
                depo.sil(i)
                sonlar()
            }))
            true
        }
    }

    private fun sec() = try {
        @Suppress("DEPRECATION")
        startActivityForResult(Fotograf.secici(), 1)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        if (istek != 1 || sonuc != RESULT_OK) return
        try {
            startActivity(Intent(this, AyzitEkran::class.java).putExtra(AyzitEkran.ID, depo.ac(u).id))
        } catch (e: IOException) {
            bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."))
        }
    }

    private fun ayarlar() {
        val t = tercih()
        val surum = packageManager.getPackageInfo(packageName, 0).versionName
        komutlar(c("Ayarlar"), listOf(
            c("Tema") to { ->
                val s = T.secenekler
                komutlar(c("Tema"), s.map { x -> c(x.ad) to { degis("tema", x.id) } }, s.indexOfFirst { it.id == t.getString("tema", "obsidyen") })
            },
            c("Dil") to { ->
                val s = listOf("" to c("Telefonun dili"), "tr" to "Türkçe", "en" to "English")
                komutlar(c("Dil"), s.map { (k, ad) -> ad to { degis("dil", k) } }, s.indexOfFirst { it.first == t.getString("dil", "") })
            },
            c("Hakkında") to { ->
                komutlar("Tayf $surum", listOf(c("Açık kaynak, GPL-3.0. Fotoğrafların telefondan çıkmaz.") to {}))
            },
        ))
    }

    private fun degis(ad: String, deger: String) {
        tercih().edit().putString(ad, deger).apply()
        Dil.sec(this)
        T.sec(this)
        recreate()
    }

    private companion object {
        const val SON_COK = 30
    }
}
