// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Bundle
import android.text.InputFilter
import android.text.InputType
import android.util.LruCache
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import tayf.cekirdek.umay.Malzeme
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.T
import tayf.mobil.ortak.adSor
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.onayla
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.util.concurrent.Executors

/** Umay'ın girişi: fotoğraf aç, boş sayfa seç ya da hazır bir tasarımdan başla. */
class BaslaEkran : Activity() {
    private lateinit var depo: UmayDepo
    private lateinit var benim: LinearLayout
    private lateinit var izgara: LinearLayout
    private val is_ = Executors.newSingleThreadExecutor()

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = UmayDepo(this)
        Cizer.kur(this)
        benim = dizi(true)
        izgara = dizi(true) { setPadding(dp(14), dp(6), dp(14), dp(24)) }
        val turler = Cizer.malzeme.sablonlar.map { it.tur }.distinct()
        kokKur(dizi(true) {
            addView(dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(4), dp(4), dp(10), dp(4))
                setBackgroundColor(T.CUBUK)
                addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
                addView(yazi("Umay", 17f, kalin = true), yer(0, SARMA, 1f).bosluk(sol = dp(6)))
            })
            addView(View(context).apply { setBackgroundColor(T.CIZGI) }, yer(DOLU, 1))
            addView(ScrollView(context).apply {
                isVerticalScrollBarEnabled = false
                addView(dizi(true) {
                    addView(dizi(false) {
                        addView(dugme(c("Fotoğraf aç"), true) { sec() }, yer(0, dp(52), 1f).bosluk(sag = dp(12)))
                        addView(dugme(c("Boş sayfa")) { bos(1080, 1080) }, yer(0, dp(52), 1f))
                    }, yer(DOLU, SARMA).bosluk(sol = dp(18), ust = dp(18), sag = dp(18)))
                    addView(benim)
                    baslik(c("Hazır boylar"))
                    addView(serit(14) {
                        for (b in Cizer.malzeme.boyutlar) addView(boyKarti(b.ad, b.en, b.boy) { bos(b.en, b.boy) })
                        addView(dizi(true) {
                            gravity = Gravity.CENTER
                            background = dalga(yuvarlak(T.KART, 14f, T.KART_KENAR), 14f)
                            addView(ImageView(context).apply {
                                setImageResource(R.drawable.s_olcu)
                                setColorFilter(T.YAZI)
                            }, yer(dp(26), dp(26)))
                            addView(yazi(c("Özel boy"), 12f).apply { gravity = Gravity.CENTER }, yer(DOLU, SARMA).bosluk(ust = dp(10)))
                            contentDescription = c("Özel boy")
                            dugmeOl { boySor(1080, 1080, ::bos) }
                        }, yer(dp(112), dp(128)))
                    })
                    baslik(c("Şablonlar"))
                    addView(Secmeli(context, listOf(c("Hepsi")) + turler.map(::c), 0) { n -> sablonlar(turler.getOrNull(n - 1)) })
                    addView(izgara)
                })
            }, yer(DOLU, 0, 1f))
        }, T.TUVAL)
        sablonlar(null)
    }

    private fun LinearLayout.baslik(s: String) = addView(yazi(s, 15f, kalin = true), yer(DOLU, SARMA).bosluk(sol = dp(18), ust = dp(22), alt = dp(8)))

    private fun boyKarti(ad: String, en: Int, boy: Int, tik: () -> Unit) = dizi(true) {
        gravity = Gravity.CENTER_HORIZONTAL
        setPadding(dp(8), dp(12), dp(8), dp(8))
        background = dalga(yuvarlak(T.KART, 14f, T.KART_KENAR), 14f)
        addView(OranResmi(context, en, boy), yer(DOLU, 0, 1f))
        addView(yazi(c(ad), 12f).apply {
            gravity = Gravity.CENTER
            maxLines = 2
        }, yer(DOLU, SARMA).bosluk(ust = dp(6)))
        addView(yazi("$en × $boy", 10.5f, T.YAZI3).apply { gravity = Gravity.CENTER }, yer(DOLU, SARMA).bosluk(ust = dp(1)))
        contentDescription = c(ad)
        dugmeOl(tik)
        layoutParams = yer(dp(112), dp(128)).bosluk(sag = dp(8))
    }

    // ---------- hazır tasarımlar ----------

    private fun sablonlar(tur: String?) {
        izgara.removeAllViews()
        val L = Cizer.malzeme.sablonlar.withIndex().filter { tur == null || it.value.tur == tur }
        val sutun = (resources.configuration.screenWidthDp / 170).coerceIn(2, 5)
        val en = (resources.displayMetrics.widthPixels - dp(28)) / sutun - dp(8)
        // Her resim en kısa sütunun altına
        val sutunlar = List(sutun) { dizi(true) }
        val boylar = IntArray(sutun)
        izgara.addView(dizi(false) { sutunlar.forEach { addView(it, yer(0, SARMA, 1f)) } })
        for ((n, s) in L) {
            val i = boylar.indices.minBy { boylar[it] }
            val boy = (en.toLong() * s.boy / s.en).toInt().coerceAtMost(en * 2)
            boylar[i] += boy + dp(34)
            sutunlar[i].addView(sablonKarti(n, s, boy), yer(DOLU, SARMA).bosluk(sol = dp(4), sag = dp(4), alt = dp(10)))
        }
    }

    private fun sablonKarti(n: Int, s: Malzeme.Sablon, boy: Int) = dizi(true) {
        addView(ImageView(context).apply {
            background = yuvarlak(T.KART, 12f)
            clipToOutline = true
            scaleType = ImageView.ScaleType.CENTER_CROP
            val ad = "$n|${s.ad}|${c(s.ad)}"
            resimler.get(ad)?.let(::setImageBitmap) ?: run {
                tag = ad
                is_.execute {
                    val b = sablonResmi(Cizer.sablon(s), KUCUK)
                    resimler.put(ad, b)
                    post { if (tag == ad) setImageBitmap(b) }
                }
            }
        }, yer(DOLU, boy))
        addView(yazi(c(s.ad), 12f, T.YAZI2).tekSatir(), yer(DOLU, SARMA).bosluk(sol = dp(4), ust = dp(5)))
        contentDescription = c(s.ad)
        dugmeOl { startActivity(Intent(context, UmayEkran::class.java).putExtra(UmayEkran.SABLON, n)) }
    }

    // ---------- kayıtlı olanlar ----------

    override fun onResume() {
        super.onResume()
        benimKur()
    }

    override fun onDestroy() {
        super.onDestroy()
        is_.shutdownNow()
    }

    private fun benimKur() {
        benim.removeAllViews()
        val L = depo.hepsi()
        if (L.isEmpty()) return
        benim.baslik(c("Tasarımların"))
        benim.addView(serit(14) {
            for (k in L.take(30)) addView(dizi(true) {
                addView(FrameLayout(context).apply {
                    background = yuvarlak(T.KART, 12f, T.KART_KENAR)
                    clipToOutline = true
                    addView(ImageView(context).apply {
                        scaleType = ImageView.ScaleType.CENTER_CROP
                        BitmapFactory.decodeFile(depo.kucukResim(k.id).path)?.let(::setImageBitmap)
                    }, FrameLayout.LayoutParams(DOLU, DOLU))
                }, yer(dp(112), dp(112)))
                addView(yazi(k.ad, 12f, T.YAZI2).tekSatir(), yer(dp(112), SARMA).bosluk(ust = dp(5)))
                contentDescription = k.ad
                dugmeOl { ac(k) }
                setOnLongClickListener {
                    kayitMenusu(k)
                    true
                }
            }, yer(SARMA, SARMA).bosluk(sag = dp(8)))
        })
    }

    private fun ac(k: UmayDepo.Kayit) = startActivity(UmayEkran.ac(this, k.id))

    private fun kayitMenusu(k: UmayDepo.Kayit) = menu(k.ad, listOf(
        Satir(c("Aç"), R.drawable.s_tasarim) { ac(k) },
        Satir(c("Adını değiştir..."), R.drawable.s_yazi) {
            adSor(c("Tasarımın adı"), k.ad) {
                depo.adYaz(k, it)
                benimKur()
            }
        },
        Satir(c("Tasarımı sil"), R.drawable.s_sil, tehlike = true) {
            onayla(c("Bu tasarım silinsin mi?"), c("Geri alınamaz."), c("Sil")) {
                depo.sil(k.id)
                benimKur()
            }
        },
    ))

    // ---------- başlama ----------

    private fun bos(en: Int, boy: Int) = startActivity(Intent(this, UmayEkran::class.java).putExtra(UmayEkran.EN, en).putExtra(UmayEkran.BOY, boy))

    private fun sec() = try {
        @Suppress("DEPRECATION")
        startActivityForResult(Fotograf.secici(), 1)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        // Seçicinin izni yalnız bu uygulamaya verilir ve sürer; düzenleyici fotoğrafı kopyalar
        if (sonuc == RESULT_OK) startActivity(Intent(this, UmayEkran::class.java).setData(u))
    }

    private companion object {
        const val KUCUK = 420
        val resimler = object : LruCache<String, Bitmap>(24 shl 10) {
            override fun sizeOf(k: String, b: Bitmap) = b.byteCount / 1024
        }
    }
}

/** Sayfanın enini ve boyunu piksel olarak sorar. */
internal fun Activity.boySor(en: Int, boy: Int, tamam: (Int, Int) -> Unit) {
    fun kutu(ad: String, v: Int) = EditText(this).apply {
        setText(v.toString())
        setTextColor(T.YAZI)
        textSize = 16f
        inputType = InputType.TYPE_CLASS_NUMBER
        isSingleLine = true
        filters = arrayOf(InputFilter.LengthFilter(4))
        contentDescription = ad
        background = yuvarlak(T.GIRDI, 14f, T.CIZGI)
        setPadding(dp(16), dp(14), dp(16), dp(14))
        setSelectAllOnFocus(true)
    }
    val a = kutu(c("En"), en)
    val b = kutu(c("Boy"), boy)
    AltPencere(this, c("Özel boy"), c("Piksel olarak, %d ile %d arası").format(EN_AZ_SAYFA, EN_COK_SAYFA)) { p ->
        addView(dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            addView(a, yer(0, SARMA, 1f))
            addView(yazi("×", 18f, T.YAZI3), yer(SARMA, SARMA).bosluk(sol = dp(12), sag = dp(12)))
            addView(b, yer(0, SARMA, 1f))
        })
        addView(pencereDugmeleri(dugme(c("Vazgeç")) { p.kapat() }, dugme(c("Uygula"), true) {
            val w = a.text.toString().toIntOrNull() ?: 0
            val h = b.text.toString().toIntOrNull() ?: 0
            if (w in EN_AZ_SAYFA..EN_COK_SAYFA && h in EN_AZ_SAYFA..EN_COK_SAYFA) {
                p.kapat()
                tamam(w, h)
            } else bildir(c("En ve boy %d ile %d arasında olmalı.").format(EN_AZ_SAYFA, EN_COK_SAYFA))
        }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
    }.ac()
}

private const val EN_AZ_SAYFA = 64
internal const val EN_COK_SAYFA = 4096
