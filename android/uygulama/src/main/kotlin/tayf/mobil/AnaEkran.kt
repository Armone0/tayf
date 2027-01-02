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
import tayf.mobil.akana.AkanaEkran
import tayf.mobil.akana.TahtaDepo
import tayf.mobil.ayzit.AyzitEkran
import tayf.mobil.ayzit.KutuphaneEkran
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.etiket
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.onayla
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import tayf.mobil.umay.UmayDepo
import tayf.mobil.umay.UmayEkran
import java.io.IOException

/** Açılış: modüller, son açılanlar, ayarlar. Telefona yeni modül gelince buraya kendi kartıyla eklenir. */
class AnaEkran : Activity() {
    private lateinit var depo: Depo
    private lateinit var tahtalar: TahtaDepo
    private lateinit var tasarimlar: UmayDepo
    private lateinit var liste: LinearLayout

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        tahtalar = TahtaDepo(this)
        tasarimlar = UmayDepo(this)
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
                    addView(simgeDugme(R.drawable.s_klasor, c("Tahta dosyası aç")) { dosyaSec() })
                    addView(simgeDugme(R.drawable.s_ayarlar, c("Ayarlar")) { ayarlar() })
                })
                addView(yazi(c("Ne yapmak istiyorsun?"), 21f, kalin = true).apply { gravity = Gravity.CENTER }, yer(DOLU, dp(40)).bosluk(ust = dp(18)))
                addView(dizi(false) {
                    addView(modul(R.drawable.s_ayarlar, "Ayzıt", c("Fotoğraf"), T.DAL) { sec() }, yer(0, dp(96), 1f).bosluk(sag = dp(12)))
                    addView(modul(R.drawable.s_tahta, "Akana", c("Beyaz tahta"), T.DAL2) { yeniTahta() }, yer(0, dp(96), 1f))
                }, yer(DOLU, SARMA).bosluk(ust = dp(Dal.BOY)))
                addView(dizi(false) {
                    addView(dugme(c("Fotoğraf aç"), true) { sec() }, yer(0, dp(48), 1f).bosluk(sag = dp(12)))
                    addView(dugme(c("Yeni tahta")) { yeniTahta() }, yer(0, dp(48), 1f))
                }, yer(DOLU, SARMA).bosluk(ust = dp(12)))
                addView(liste, yer(DOLU, SARMA).bosluk(ust = dp(24)))
            })
        }, T.TUVAL)
    }

    /** Masaüstündeki ana menünün kartı gibi: dalın renginde ışıklı. */
    private fun modul(simge: Int, ad: String, alt: String, dal: Int, tik: () -> Unit) = dizi(false) {
        gravity = Gravity.CENTER_VERTICAL
        setPadding(dp(14), 0, dp(8), 0)
        val zemin = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(karis(T.KART, dal, 0.34f), karis(T.KART, dal, 0.20f), T.KART)).apply {
            cornerRadius = dp(14f)
            setStroke(dp(1), karis(T.KART, dal, 0.75f))
        }
        background = dalga(zemin, 14f)
        addView(ImageView(context).apply {
            setImageResource(simge)
            imageTintList = ColorStateList.valueOf(T.YAZI)
        }, yer(dp(26), dp(26)))
        addView(dizi(true) {
            addView(yazi(ad, 18f, kalin = true))
            addView(yazi(alt, 13f, if (T.koyu) dal else T.VURGU, true), yer(SARMA, SARMA).bosluk(ust = dp(2)))
        }, yer(0, SARMA, 1f).bosluk(sol = dp(12)))
        contentDescription = ad
        isClickable = true
        isFocusable = true
        setOnClickListener { tik() }
    }

    /** Ana menünün zemini: üstteki çizgiden kartlara inen dallar ve yumuşak ışıkları. */
    private class Dal(private val b: Context) : Drawable() {
        private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)

        override fun draw(k: Canvas) {
            val en = bounds.width().toFloat()
            val ust = b.dp(10f) + b.dp(44f) + b.dp(18f) + b.dp(40f) + b.dp(8f)
            val alt = ust - b.dp(8f) + b.dp(BOY.toFloat())
            val x0 = en * 0.5f
            val kart = (en - b.dp(52f)) / 2
            val dallar = listOf(Triple(T.DAL, -b.dp(30f), b.dp(20f) + kart / 2), Triple(T.DAL2, b.dp(30f), en - b.dp(20f) - kart / 2))
            for ((renk, _, x1) in dallar) {
                kalem.shader = RadialGradient(x1, alt, en * 0.7f, renk and 0xFFFFFF or (if (T.koyu) 0x3A000000 else 0x30000000), renk and 0xFFFFFF, Shader.TileMode.CLAMP)
                k.drawRect(0f, 0f, en, alt + en, kalem)
            }
            kalem.shader = null
            kalem.style = Paint.Style.STROKE
            kalem.strokeWidth = b.dp(20f)
            for ((renk, kayma, x1) in dallar) {
                kalem.color = renk
                k.drawPath(Path().apply {
                    moveTo(x0 + kayma, ust)
                    cubicTo(x0 + kayma, ust + (alt - ust) * 0.75f, x1, ust + (alt - ust) * 0.25f, x1, alt + b.dp(2f))
                }, kalem)
            }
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

    /** Son açılanlardan biri; fotoğraf, tahta ya da tasarım. soru: silmeden önce sorulan. */
    private class Son(val ad: String, val zaman: Long, val resim: java.io.File, val simge: Int, val silme: String, val ac: () -> Unit, val sil: () -> Unit, val soru: String = "")

    private fun sonlar() {
        liste.removeAllViews()
        val isler = depo.hepsi(SON_COK)
        val hepsi = (isler.map { i ->
            Son(i.ad, i.zaman, depo.kucukResim(i.id), 0, c("Listeden çıkar"), { startActivity(Intent(this, AyzitEkran::class.java).putExtra(AyzitEkran.ID, i.id)) }, { depo.sil(i) })
        } + tahtalar.hepsi().map { i ->
            Son(i.ad, i.zaman, tahtalar.kucukResim(i.id), R.drawable.s_tahta, c("Tahtayı sil"), { startActivity(AkanaEkran.ac(this, i.id)) }, { tahtalar.sil(i.id) }, c("Bu tahta silinsin mi?"))
        } + tasarimlar.hepsi().map { i ->
            Son(i.ad, i.zaman, tasarimlar.kucukResim(i.id), R.drawable.s_tasarim, c("Tasarımı sil"), { startActivity(UmayEkran.ac(this, i.id)) }, { tasarimlar.sil(i.id) }, c("Bu tasarım silinsin mi?"))
        }).sortedByDescending { it.zaman }
        if (hepsi.isEmpty()) return
        liste.addView(dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            addView(yazi(c("Son açılanlar"), 15f, kalin = true), yer(0, SARMA, 1f))
            if (isler.isNotEmpty()) addView(dugme(c("Kütüphane"), false, R.drawable.s_resim) { startActivity(Intent(context, KutuphaneEkran::class.java)) }.apply { minHeight = 0 }, yer(SARMA, dp(36)))
        }, yer(DOLU, SARMA).bosluk(alt = dp(10)))
        val sutun = if (resources.configuration.screenWidthDp >= 600) 5 else 3
        for (satir in hepsi.chunked(sutun)) liste.addView(dizi(false) {
            for (n in 0 until sutun) addView(satir.getOrNull(n)?.let(::kart) ?: View(context), yer(0, dp(if (sutun == 3) 112 else 130), 1f).bosluk(sag = if (n < sutun - 1) dp(8) else 0))
        }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
    }

    private fun kart(i: Son) = FrameLayout(this).apply {
        background = yuvarlak(T.KART, 12f)
        clipToOutline = true
        addView(ImageView(context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            BitmapFactory.decodeFile(i.resim.path)?.let(::setImageBitmap)
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        if (i.simge != 0) addView(yazi(i.ad, 11f).tekSatir().apply {  // tahtanın, tasarımın adı; fotoğrafı resmi anlatır
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), 0, dp(8), 0)
            setBackgroundColor(T.KART and 0xFFFFFF or 0xD9000000.toInt())
        }, FrameLayout.LayoutParams(DOLU, dp(24), Gravity.BOTTOM))
        contentDescription = i.ad
        isClickable = true
        isFocusable = true
        setOnClickListener { i.ac() }
        setOnLongClickListener {
            val sil = {
                i.sil()
                sonlar()
            }
            menu(i.ad, listOf(
                Satir(c("Aç"), if (i.simge == 0) R.drawable.s_resim else i.simge, tik = i.ac),
                Satir(i.silme, R.drawable.s_sil, aciklama = if (i.simge == 0) c("Fotoğrafın aslı silinmez, düzenlemesi silinir.") else "", tehlike = true) {
                    if (i.simge == 0) sil() else onayla(i.soru, c("Geri alınamaz."), c("Sil"), sil)
                },
            ))
            true
        }
    }

    private fun yeniTahta() = startActivity(AkanaEkran.yeni(this))

    private fun dosyaSec() = try {
        @Suppress("DEPRECATION")
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), 2)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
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
        if (sonuc != RESULT_OK) return
        if (istek == 2) return startActivity(AkanaEkran.yeni(this).setData(u))
        try {
            startActivity(Intent(this, AyzitEkran::class.java).putExtra(AyzitEkran.ID, depo.ac(u).id))
        } catch (e: IOException) {
            bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."))
        }
    }

    private fun ayarlar() {
        val t = tercih()
        val surum = packageManager.getPackageInfo(packageName, 0).versionName
        AltPencere(this, c("Ayarlar")) { p ->
            addView(etiket(c("Tema")))
            addView(dizi(false) {
                val simdi = t.getString("tema", "obsidyen")
                T.secenekler.forEachIndexed { i, s ->
                    addView(temaKarti(s, s.id == simdi) {
                        p.kapat()
                        if (s.id != simdi) degis("tema", s.id)
                    }, yer(0, SARMA, 1f).bosluk(sol = if (i > 0) dp(8) else 0))
                }
            }, yer(DOLU, SARMA).bosluk(alt = dp(18)))
            addView(etiket(c("Dil")))
            val diller = listOf("", "tr", "en")
            addView(Bolmeli(context, listOf(c("Telefonun dili"), "Türkçe", "English"), diller.indexOf(t.getString("dil", ""))) {
                p.kapat()
                degis("dil", diller[it])
            }, yer(DOLU, SARMA).bosluk(alt = dp(20)))
            addView(yazi("Tayf $surum", 13f, T.YAZI2, true).apply { gravity = Gravity.CENTER })
            addView(yazi(c("Açık kaynak, GPL-3.0. Fotoğrafların telefondan çıkmaz."), 12.5f, T.YAZI3).apply { gravity = Gravity.CENTER }, yer(DOLU, SARMA).bosluk(ust = dp(2)))
        }.ac()
    }

    /** Temanın küçük önizlemesi, kendi renkleriyle. */
    private fun temaKarti(s: T.Secenek, secili: Boolean, tik: () -> Unit) = dizi(true) {
        gravity = Gravity.CENTER_HORIZONTAL
        addView(dizi(true) {
            background = yuvarlak(s.tuval, 14f, if (secili) T.VURGU else T.KART_KENAR)
            if (secili) foreground = yuvarlak(0, 14f).apply { setStroke(dp(2), T.VURGU) }
            setPadding(dp(9), dp(11), dp(9), dp(9))
            addView(View(context).apply { background = yuvarlak(s.yazi, 2f) }, yer(dp(22), dp(4)))
            addView(View(context).apply { background = yuvarlak(s.kart, 5f) }, yer(DOLU, 0, 1f).bosluk(ust = dp(7)))
            addView(View(context).apply { background = yuvarlak(s.vurgu, 4f) }, yer(DOLU, dp(9)).bosluk(ust = dp(5)))
        }, yer(DOLU, dp(76)))
        addView(yazi(c(s.ad), 11.5f, if (secili) T.VURGU else T.YAZI2, secili).apply {
            gravity = Gravity.CENTER
            maxLines = 2
        }, yer(DOLU, SARMA).bosluk(ust = dp(6)))
        contentDescription = c(s.ad)
        isSelected = secili
        dugmeOl(tik)
    }

    private fun degis(ad: String, deger: String) {
        tercih().edit().putString(ad, deger).apply()
        Dil.sec(this)
        T.sec(this)
        recreate()
    }

    private companion object {
        const val SON_COK = 12  // kalanı Kütüphane'de
    }
}
