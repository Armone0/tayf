// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.ScrollView
import tayf.mobil.akana.AkanaEkran
import tayf.mobil.akana.TahtaDepo
import tayf.mobil.ayzit.AyzitEkran
import tayf.mobil.ayzit.KutuphaneEkran
import tayf.mobil.bitig.BitigEkran
import tayf.mobil.bitig.PdfDepo
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Gelen
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.etiket
import tayf.mobil.ortak.kart
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.onayla
import tayf.mobil.ortak.satir
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.tercih
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import tayf.mobil.umay.BaslaEkran
import tayf.mobil.umay.UmayDepo
import tayf.mobil.umay.UmayEkran
import java.io.IOException
import java.util.concurrent.Executors

/** Açılış: modüller, ışığın ucunda her kolun son işi, ayarlar. Telefona yeni modül gelince kollar() içindeki yeri açılır. */
class AnaEkran : Activity() {
    private lateinit var depo: Depo
    private lateinit var tahtalar: TahtaDepo
    private lateinit var tasarimlar: UmayDepo
    private lateinit var pdfler: PdfDepo
    private lateinit var isik: IsikMenu
    private val resimIs = Executors.newSingleThreadExecutor()

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        tahtalar = TahtaDepo(this)
        tasarimlar = UmayDepo(this)
        pdfler = PdfDepo(this)
        isik = IsikMenu(this, kollar())
        kokKur(Kaydir(this, isik).apply {
            isVerticalScrollBarEnabled = false
            addView(dizi(true) {
                background = Isik(isik)
                setPadding(0, dp(10), 0, 0)
                addView(dizi(false) {
                    gravity = Gravity.CENTER_VERTICAL
                    addView(ImageView(context).apply {
                        setImageResource(R.drawable.logo)
                        setPadding(-dp(7), -dp(7), -dp(7), -dp(7))  // simgenin çevresindeki boşluk burada gerekmez
                        background = yuvarlak(getColor(R.color.simge_zemin), 9f)
                        clipToOutline = true
                    }, yer(dp(32), dp(32)))
                    addView(yazi("Tayf", 20f, kalin = true), yer(0, SARMA, 1f).bosluk(sol = dp(10)))
                    addView(simgeDugme(R.drawable.s_klasor, c("Dosya aç")) { dosyaSec() })
                    addView(simgeDugme(R.drawable.s_ayarlar, c("Ayarlar")) { ayarlar() })
                }, yer(DOLU, SARMA).bosluk(sol = dp(20), sag = dp(20)))
                addView(yazi(c("Ne yapmak istiyorsun?"), 21f, kalin = true).apply { gravity = Gravity.CENTER }, yer(DOLU, dp(40)).bosluk(ust = dp(if (resources.configuration.screenHeightDp < 480) 0 else 18)))
                addView(isik, yer(DOLU, SARMA))
            })
        }, T.TUVAL)
    }

    /** Kollar masaüstündeki dalların sırasıyla; telefona gelen modülün tik'i yazılınca basılır olur. */
    private fun kollar() = listOf(
        listOf(Modul("Ayzıt", c("Fotoğraf"), R.drawable.s_ayarlar) { sec() }, Modul("Umay", c("Tasarım"), R.drawable.s_tasarim) { startActivity(Intent(this, BaslaEkran::class.java)) }),
        listOf(Modul("Akana", c("Beyaz tahta"), R.drawable.s_tahta) { yeniTahta() }, Modul("Mergen", c("Piksel"), R.drawable.s_pikseller)),
        listOf(Modul("Bitig", "PDF", R.drawable.s_metin_duzenle) { iste(BitigEkran.secici(), PDF) }, Modul("Alaz", c("Çevirici"), R.drawable.s_cevir)),
        listOf(Modul("Tepegöz", c("Video"), R.drawable.s_video), Modul("Korkut", c("Müzik"), R.drawable.s_nota)),
    )

    override fun onResume() {
        super.onResume()
        Depo.resimYazildi = { runOnUiThread { if (!isDestroyed) uclar() } }
        uclar()
    }

    override fun onPause() {
        super.onPause()
        Depo.resimYazildi = null
    }

    /** Bir iş. not: silme satırının altındaki açıklama, soru: silmeden önce sorulan. */
    private class Son(val ad: String, val zaman: Long, val resim: java.io.File, val simge: Int, val silme: String, val ac: () -> Unit, val sil: () -> Unit, val not: String = "", val soru: String = "")

    /** Bir modülün işleri, en yenisi başta. sayi: listeye sığmayanlarla birlikte. */
    private class Isler(val modul: String, val sayi: Int, val liste: List<Son>, val kutuphane: Boolean = false)

    private fun fotograflar(enCok: Int) = Isler("Ayzıt", depo.sayi(), depo.hepsi(enCok).map { i ->
        Son(i.ad, i.zaman, depo.kucukResim(i.id), R.drawable.s_resim, c("Listeden çıkar"), { startActivity(Intent(this, AyzitEkran::class.java).putExtra(AyzitEkran.ID, i.id)) }, { depo.sil(i) }, c("Fotoğrafın aslı silinmez, düzenlemesi silinir."))
    }, true)

    /** Koldaki modüllerin işleri, kollar() sırasıyla; işi olmayan modül yok. */
    private fun isler(kol: Int, foto: Int = FOTO_COK) = when (kol) {
        0 -> listOf(fotograflar(foto), tasarimlar.hepsi().map { i ->
            Son(i.ad, i.zaman, tasarimlar.kucukResim(i.id), R.drawable.s_tasarim, c("Tasarımı sil"), { startActivity(UmayEkran.ac(this, i.id)) }, { tasarimlar.sil(i.id) }, soru = c("Bu tasarım silinsin mi?"))
        }.let { Isler("Umay", it.size, it) })
        1 -> listOf(tahtalar.hepsi().map { i ->
            Son(i.ad, i.zaman, tahtalar.kucukResim(i.id), R.drawable.s_tahta, c("Tahtayı sil"), { startActivity(AkanaEkran.ac(this, i.id)) }, { tahtalar.sil(i.id) }, soru = c("Bu tahta silinsin mi?"))
        }.let { Isler("Akana", it.size, it) })
        2 -> listOf(pdfler.hepsi().map { i ->
            Son(i.ad, i.zaman, pdfler.kucukResim(i.id), R.drawable.s_metin_duzenle, c("Listeden çıkar"), { startActivity(BitigEkran.ac(this, i.id)) }, { pdfler.sil(i.id) }, c("PDF'in aslı silinmez, kaldığın yer unutulur."))
        }.let { Isler("Bitig", it.size, it) })
        else -> emptyList()
    }.filter { it.liste.isNotEmpty() }

    private fun uclar() {
        isik.uclar = List(4) { kol ->
            val l = isler(kol, 1)
            l.flatMap { it.liste }.maxByOrNull { it.zaman }?.let { s ->
                Uc(s.ad, l.sumOf { it.sayi }, resimOku(s.resim, dp(90)), s.simge, l.joinToString(", ") { it.modul }) { listeAc(kol) }
            }
        }
    }

    /** Kolun bütün işleri. Silince liste yerinde yenilenir, sonuncusu da gidince kapanır. */
    private fun listeAc(kol: Int) {
        val ilk = isler(kol)
        if (ilk.isEmpty()) return
        var acik = ilk.maxBy { it.liste[0].zaman }.modul
        AltPencere(this, if (ilk.size == 1) acik else "") { p ->
            val icerik = dizi(true)
            fun kur() {
                val l = isler(kol)
                if (l.isEmpty()) return p.kapat()
                val m = l.firstOrNull { it.modul == acik } ?: l[0]
                acik = m.modul
                icerik.removeAllViews()
                if (ilk.size > 1) icerik.addView(Bolmeli(context, l.map { "${it.modul}, ${it.sayi}" }, l.indexOf(m), IsikMenu.renkler()[kol]) {
                    acik = l[it].modul
                    kur()
                }, yer(DOLU, SARMA).bosluk(alt = dp(12)))
                val sutun = if (resources.configuration.screenWidthDp >= 600) 4 else 3
                for (sira in m.liste.chunked(sutun)) icerik.addView(dizi(false) {
                    for (n in 0 until sutun) addView(sira.getOrNull(n)?.let { kart(it, p::kapat, ::kur) } ?: View(context), yer(0, dp(112), 1f).bosluk(sag = if (n < sutun - 1) dp(8) else 0))
                }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
                if (m.kutuphane) icerik.addView(kart(listOf(satir(Satir(c("Kütüphane"), R.drawable.s_resim, "${m.sayi}") { startActivity(Intent(context, KutuphaneEkran::class.java)) }, p::kapat))), yer(DOLU, SARMA).bosluk(ust = dp(4)))
            }
            kur()
            addView(icerik, yer(DOLU, SARMA))
        }.ac()
    }

    private fun kart(i: Son, kapat: () -> Unit, yenile: () -> Unit) = FrameLayout(this).apply {
        val foto = i.simge == R.drawable.s_resim
        background = yuvarlak(T.KART, 12f)
        clipToOutline = true
        addView(ImageView(context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            resimIs.execute {
                val b = resimOku(i.resim, dp(110)) ?: return@execute
                runOnUiThread { setImageBitmap(b) }
            }
        }, FrameLayout.LayoutParams(DOLU, DOLU))
        if (!foto) addView(yazi(i.ad, 11f).tekSatir().apply {  // tahtanın, tasarımın, PDF'in adı; fotoğrafı resmi anlatır
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(8), 0, dp(8), 0)
            setBackgroundColor(T.KART and 0xFFFFFF or 0xD9000000.toInt())
        }, FrameLayout.LayoutParams(DOLU, dp(24), Gravity.BOTTOM))
        contentDescription = i.ad
        val ac = {
            kapat()
            i.ac()
        }
        dugmeOl(ac)
        setOnLongClickListener {
            val sil = {
                i.sil()
                yenile()
                uclar()
            }
            menu(i.ad, listOf(
                Satir(c("Aç"), i.simge, tik = ac),
                Satir(i.silme, R.drawable.s_sil, aciklama = i.not, tehlike = true) {
                    if (i.soru.isEmpty()) sil() else onayla(i.soru, c("Geri alınamaz."), c("Sil"), sil)
                },
            ))
            true
        }
    }

    /** Küçük resim, en piksel genişlikte göstermeye yetecek boyda; yoksa null. */
    private fun resimOku(f: java.io.File, en: Int): Bitmap? {
        val o = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(f.path, o)
        o.inSampleSize = maxOf(1, Integer.highestOneBit(maxOf(1, minOf(o.outWidth, o.outHeight) / en)))
        o.inJustDecodeBounds = false
        return BitmapFactory.decodeFile(f.path, o)
    }

    private fun yeniTahta() = startActivity(AkanaEkran.yeni(this))

    private fun dosyaSec() = iste(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), DOSYA)
    private fun sec() = iste(Fotograf.secici(), FOTO)

    private fun iste(i: Intent, istek: Int) = try {
        @Suppress("DEPRECATION")
        startActivityForResult(i, istek)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        if (sonuc != RESULT_OK) return
        when (istek) {
            FOTO -> fotoAc(u)
            PDF -> startActivity(BitigEkran.ac(this, u))
            DOSYA -> Thread {
                val tur = try {
                    Gelen.tur(this, u)
                } catch (e: IOException) {
                    null
                } catch (e: RuntimeException) {  // gönderen uygulamanın kusuru
                    null
                }
                runOnUiThread {
                    if (isDestroyed) return@runOnUiThread
                    when (tur) {
                        null -> bildir(c("Dosya açılamadı."))
                        Gelen.Tur.FOTO -> fotoAc(u)
                        Gelen.Tur.PDF -> startActivity(BitigEkran.ac(this, u))
                        Gelen.Tur.TAHTA -> startActivity(AkanaEkran.yeni(this).setData(u))
                    }
                }
            }.start()
        }
    }

    private fun fotoAc(u: Uri) = try {
        startActivity(Intent(this, AyzitEkran::class.java).putExtra(AyzitEkran.ID, depo.ac(u).id))
    } catch (e: IOException) {
        bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."))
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

    override fun onDestroy() {
        super.onDestroy()
        resimIs.shutdown()
    }

    /** Menüye ekranda kalan boyu söyler: ışık ekranın altına kadar iner, kolların ucu kaydırmadan görünür. */
    private class Kaydir(c: Context, private val menu: IsikMenu) : ScrollView(c) {
        override fun onMeasure(w: Int, h: Int) {
            super.onMeasure(w, h)
            val kalan = MeasureSpec.getSize(h) - (getChildAt(0).measuredHeight - menu.measuredHeight)
            if (kalan == menu.kalan) return
            menu.kalan = kalan
            super.onMeasure(w, h)
        }
    }

    private companion object {
        const val FOTO_COK = 30  // kalanı Kütüphane'de
        const val FOTO = 1
        const val DOSYA = 2
        const val PDF = 3
    }
}
