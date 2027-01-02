// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Rect
import android.widget.ImageView
import tayf.cekirdek.Oneri
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Cikti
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
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.File
import java.io.IOException
import java.util.concurrent.Executor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

private val SAYFALAR = listOf<Pair<() -> String, Pair<Int, Int>>>({ c("Kare") } to (3000 to 3000), { c("4:5 dikey") } to (2400 to 3000), { c("3:2 yatay") } to (3000 to 2000),
    { c("16:9 yatay") } to (3200 to 1800), { c("9:16 hikâye") } to (1688 to 3000), { c("A4 dikey") } to (2480 to 3508))

/** oranlar: en/boy, sırayla. al(i, w, h): i. fotoğrafın en az w x h'yi kaplayan resmi. */
private fun kolajCiz(oranlar: List<Double>, W: Int, H: Int, bosluk: Int, renk: Int, al: (Int, Int, Int) -> Bitmap): Bitmap {
    val s = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888).apply { setHasAlpha(false) }
    val k = Canvas(s)
    k.drawColor(renk)
    val boya = Paint(Paint.FILTER_BITMAP_FLAG)
    Oneri.kolaj(oranlar, W, H, bosluk).forEachIndexed { i, (x0, y0, x1, y1) ->
        val w = x1 - x0
        val h = y1 - y0
        val b = al(i, w, h)
        val o = max(w.toDouble() / b.width, h.toDouble() / b.height)
        val kw = min(b.width, max(1, (w / o).roundToInt()))
        val kh = min(b.height, max(1, (h / o).roundToInt()))
        val x = (b.width - kw) / 2
        val y = (b.height - kh) / 2
        k.drawBitmap(b, Rect(x, y, x + kw, y + kh), Rect(x0, y0, x1, y1), boya)
    }
    return s
}

/** Seçilen fotoğraflardan tek sayfa; düzen fotoğrafların oranına göre kendisi bulunur. */
internal fun Activity.kolajPenceresi(nerede: Executor, isler: List<Is>) {
    val uyg = applicationContext
    val ilerle = Ilerleme(this, c("Hazırlanıyor..."))
    nerede.execute {
        val hepsi = isler.mapIndexedNotNull { n, i ->
            ilerle.goster((n + 1f) / isler.size)
            try {
                i to Fotograf.isle(uyg, i, { _, _ -> 500 })
            } catch (e: IOException) {
                null
            } catch (e: SecurityException) {
                null
            }
        }
        ilerle.bitti { if (hepsi.size < 2) bildir(c("%d fotoğraf açılamadı.").format(isler.size - hepsi.size)) else kolajSor(nerede, hepsi) }
    }
}

private fun Activity.kolajSor(nerede: Executor, ilk: List<Pair<Is, Bitmap>>) {
    val t = tercih()
    var sira = ilk
    var sayfa = t.getInt("kolaj_sayfa", 0).coerceIn(SAYFALAR.indices)
    var bosluk = t.getInt("kolaj_bosluk", 1).coerceIn(0, 10)
    var renk = t.getInt("kolaj_renk", -1)
    fun ciz(uzun: Int, al: (Int, Int, Int) -> Bitmap): Bitmap {
        val (w, h) = SAYFALAR[sayfa].second
        val k = if (uzun > 0) uzun.toDouble() / max(w, h) else 1.0
        val W = (w * k).roundToInt()
        val H = (h * k).roundToInt()
        return kolajCiz(sira.map { it.second.width.toDouble() / it.second.height }, W, H, (bosluk / 100.0 * max(W, H)).roundToInt(), renk, al)
    }
    AltPencere(this, c("Kolaj"), c("%d fotoğraf").format(ilk.size)) { pencere ->
        val onizleme = ImageView(context).apply {
            background = yuvarlak(T.CUKUR, 14f)
            setPadding(dp(10), dp(10), dp(10), dp(10))
        }
        fun goster() = onizleme.setImageBitmap(ciz(900) { i, _, _ -> sira[i].second })
        goster()
        addView(onizleme, yer(DOLU, dp(300)))
        addView(Secmeli(context, SAYFALAR.map { it.first() }, sayfa) {
            sayfa = it
            goster()
        }, yer(DOLU, SARMA).bosluk(sol = -dp(12), sag = -dp(12), ust = dp(8)))
        yaslanmis(Kaydirici(context, c("Boşluk"), 0.0, 10.0, 1.0, 1.0) { v, _ ->
            bosluk = v.toInt()
            goster()
        }.apply { deger = bosluk.toDouble() })
        addView(dizi(false) {
            gravity = android.view.Gravity.CENTER_VERTICAL
            addView(renkler(renk) {
                renk = it
                goster()
            }, yer(0, SARMA, 1f))
            addView(dugme(c("Karıştır"), simge = R.drawable.s_cevir) {
                sira = sira.shuffled()
                goster()
            }, yer(SARMA, dp(40)))
        })
        fun kaydet(paylas: Boolean) {
            pencere.kapat()
            t.edit().putInt("kolaj_sayfa", sayfa).putInt("kolaj_bosluk", bosluk).putInt("kolaj_renk", renk).apply()
            val uyg = applicationContext
            val ilerle = Ilerleme(this@kolajSor, c("Kaydediliyor..."))
            nerede.execute {
                var hata: String? = null
                val k = Saglayici.klasor(uyg)
                k.listFiles()?.forEach { it.delete() }
                val f = File(k, "kolaj-tayf.jpg")
                try {
                    val b = ciz(0) { i, w, h ->
                        ilerle.goster(i.toFloat() / sira.size)
                        Fotograf.isle(uyg, sira[i].first, { en, boy -> (max(w.toDouble() / en, h.toDouble() / boy) * max(en, boy)).roundToInt() + 1 })
                    }
                    f.writeBytes(Cikti().sikistir(b))
                    if (!paylas) Fotograf.galeriye(uyg, f, f.name)
                } catch (e: IOException) {
                    hata = c("Fotoğraf kaydedilemedi. Telefonda yer kalmamış olabilir.")
                } catch (e: SecurityException) {
                    hata = c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir.")
                }
                ilerle.bitti { if (hata != null) bildir(hata) else if (paylas) Saglayici.paylas(this@kolajSor, listOf(f)) else bildir(c("Galeriye kaydedildi: Pictures/Tayf")) }
            }
        }
        addView(pencereDugmeleri(dugme(c("Paylaş")) { kaydet(true) }, dugme(c("Galeriye kaydet"), true) { kaydet(false) }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
    }.ac()
}
