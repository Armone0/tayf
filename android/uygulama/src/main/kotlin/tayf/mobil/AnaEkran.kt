// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.RadialGradient
import android.graphics.Shader
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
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
import tayf.mobil.ortak.dalga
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
            isVerticalScrollBarEnabled = false
            addView(dizi(true) {
                background = Dal(context)
                setPadding(dp(20), dp(10), dp(20), dp(24))
                addView(dizi(false) {
                    gravity = Gravity.CENTER_VERTICAL
                    addView(ImageView(context).apply {
                        setImageResource(R.drawable.logo)
                        setPadding(-dp(7), -dp(7), -dp(7), -dp(7))  // simgenin çevresindeki boşluk burada gerekmez
                        background = yuvarlak(getColor(R.color.simge_zemin), 9f)
                        clipToOutline = true
                    }, yer(dp(32), dp(32)))
                    addView(yazi("Tayf", 20f, kalin = true), yer(0, SARMA, 1f).bosluk(sol = dp(10)))
                    addView(simgeDugme(R.drawable.s_ayarlar, c("Ayarlar")) { ayarlar() })
                })
                addView(yazi(c("Ne yapmak istiyorsun?"), 21f, kalin = true).apply { gravity = Gravity.CENTER }, yer(DOLU, dp(40)).bosluk(ust = dp(18)))
                addView(modul(R.drawable.s_ayarlar, "Ayzıt", c("Fotoğraf")), yer(DOLU, dp(104)).bosluk(ust = dp(Dal.BOY)))
                addView(dugme(c("Fotoğraf aç"), true) { sec() }, yer(DOLU, dp(48)).bosluk(ust = dp(12)))
                addView(liste, yer(DOLU, SARMA).bosluk(ust = dp(24)))
            })
        }, T.TUVAL)
    }

    /** Masaüstündeki ana menünün kartı gibi: dalın renginde ışıklı. */
    private fun modul(simge: Int, ad: String, alt: String) = dizi(false) {
        gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(24), 0, dp(20), 0)
        val zemin = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(karis(T.KART, T.DAL, 0.34f), karis(T.KART, T.DAL, 0.20f), T.KART)).apply {
            cornerRadius = dp(14f)
            setStroke(dp(1), karis(T.KART, T.DAL, 0.75f))
        }
        background = dalga(zemin, 14f)
        addView(ImageView(context).apply {
            setImageResource(simge)
            imageTintList = ColorStateList.valueOf(T.YAZI)
        }, yer(dp(34), dp(34)))
        addView(dizi(true) {
            addView(yazi(ad, 21f, kalin = true))
            addView(yazi(alt, 14f, if (T.koyu) T.DAL else T.VURGU, true), yer(SARMA, SARMA).bosluk(ust = dp(2)))
        }, yer(0, SARMA, 1f).bosluk(sol = dp(20)))
        contentDescription = ad
        isClickable = true
        isFocusable = true
        setOnClickListener { sec() }
    }

    /** Ana menünün zemini: üstteki çizgiden karta inen dal ve yumuşak ışığı. */
    private class Dal(private val b: Context) : Drawable() {
        private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)

        override fun draw(k: Canvas) {
            val en = bounds.width().toFloat()
            val ust = b.dp(10f) + b.dp(44f) + b.dp(18f) + b.dp(40f) + b.dp(8f)
            val alt = ust - b.dp(8f) + b.dp(BOY.toFloat())
            kalem.shader = RadialGradient(en * 0.5f, alt, en * 0.9f, T.DAL and 0xFFFFFF or (if (T.koyu) 0x46000000 else 0x38000000), T.DAL and 0xFFFFFF, Shader.TileMode.CLAMP)
            k.drawRect(0f, 0f, en, alt + en, kalem)
            kalem.shader = null
            val x0 = en * 0.5f
            val x1 = b.dp(20f + 41f)
            kalem.style = Paint.Style.STROKE
            kalem.strokeWidth = b.dp(22f)
            kalem.color = T.DAL
            k.drawPath(Path().apply {
                moveTo(x0, ust)
                cubicTo(x0, ust + (alt - ust) * 0.75f, x1, ust + (alt - ust) * 0.25f, x1, alt + b.dp(2f))
            }, kalem)
            kalem.style = Paint.Style.FILL
            kalem.color = T.YAZI
            k.drawRoundRect(x0 - b.dp(70f), ust - b.dp(4f), x0 + b.dp(70f), ust + b.dp(3f), b.dp(3.5f), b.dp(3.5f), kalem)
        }

        override fun setAlpha(a: Int) = Unit
        override fun setColorFilter(f: ColorFilter?) = Unit
        @Deprecated("Deprecated in Java")
        override fun getOpacity() = PixelFormat.TRANSLUCENT

        companion object {
            const val BOY = 84
        }
    }

    private fun karis(a: Int, b: Int, k: Float): Int = Color.rgb(
        (Color.red(a) + (Color.red(b) - Color.red(a)) * k).toInt(), (Color.green(a) + (Color.green(b) - Color.green(a)) * k).toInt(),
        (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * k).toInt(),
    )

    override fun onResume() {
        super.onResume()
        Depo.resimYazildi = { runOnUiThread { if (!isDestroyed) sonlar() } }
        sonlar()
    }

    override fun onPause() {
        super.onPause()
        Depo.resimYazildi = null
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
