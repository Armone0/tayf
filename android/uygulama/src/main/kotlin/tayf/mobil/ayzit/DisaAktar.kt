// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.text.Editable
import android.text.InputFilter
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import tayf.mobil.R
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.Cikti
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.Sus
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.etiket
import tayf.mobil.ortak.kart
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.satir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.File
import java.io.IOException
import java.util.concurrent.Executor

private val BOYLAR = listOf(0, 4096, 2048, 1080)
private val BICIMLER = listOf("jpg", "webp", "png")
private val KESKINLER = listOf("", "ekran", "baski")
private val SINIRLAR = listOf(0, 500_000, 1_000_000, 2_000_000, 5_000_000)
private val ZEMINLER = listOf<Pair<() -> String, Int>>({ c("Beyaz") } to -1, { c("Krem") } to 0xFFF4EBDC.toInt(), { c("Gri") } to 0xFF8A8A8A.toInt(), { c("Siyah") } to 0xFF111111.toInt())

/** Pencerenin içindeki yaslı denetim: kaydırıcı kendi kenar boşluğunu taşır. */
internal fun LinearLayout.yaslanmis(k: Kaydirici) = addView(k, yer(DOLU, SARMA).bosluk(sol = -dp(12), sag = -dp(12)))

/** Yan yana renk yuvarlakları; ortak pencerelerde zemin rengi için. */
internal fun Context.renkler(secili: Int, sec: (Int) -> Unit): View = dizi(false) {
    fun boya(s: Int) {
        for (i in ZEMINLER.indices) (getChildAt(i) as FrameLayout).run {
            getChildAt(0).background = yuvarlak(0, 20f, if (ZEMINLER[i].second == s) T.VURGU else 0)
            isSelected = ZEMINLER[i].second == s
        }
    }
    ZEMINLER.forEach { (ad, renk) ->
        addView(FrameLayout(context).apply {
            addView(View(context), FrameLayout.LayoutParams(dp(40), dp(40), Gravity.CENTER))
            addView(View(context).apply { background = yuvarlak(renk, 15f, T.CIZGI) }, FrameLayout.LayoutParams(dp(30), dp(30), Gravity.CENTER))
            contentDescription = ad()
            dugmeOl {
                boya(renk)
                sec(renk)
            }
        }, yer(dp(52), dp(44)))
    }
    boya(secili)
}

private fun Context.kutu(ilk: String, ipucu: String, degisti: (String) -> Unit) = EditText(this).apply {
    setText(ilk)
    hint = ipucu
    setHintTextColor(T.YAZI3)
    setTextColor(T.YAZI)
    textSize = 15f
    isSingleLine = true
    filters = arrayOf(InputFilter.LengthFilter(80))
    background = yuvarlak(T.GIRDI, 12f, T.CIZGI)
    setPadding(dp(14), dp(11), dp(14), dp(11))
    addTextChangedListener(object : TextWatcher {
        override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, d: Int) = Unit
        override fun onTextChanged(s: CharSequence?, a: Int, b: Int, d: Int) = Unit
        override fun afterTextChanged(s: Editable) = degisti(s.toString())
    })
}

/** Boy, biçim, çerçeve ve ötekileri sorar; bir ya da çok fotoğrafı galeriye kaydeder ya da paylaşır. Seçimler hatırlanır. */
internal fun Activity.disaAktarPenceresi(nerede: Executor, isler: () -> List<Is>) {
    var k = Cikti.oku(this)
    AltPencere(this, c("Fotoğrafı kaydet"), c("Fotoğrafının aslı değişmez, yeni bir kopya oluşur.")) { pencere ->
        addView(etiket(c("Uzun kenar")))
        addView(Bolmeli(context, listOf(c("Tam boy")) + BOYLAR.drop(1).map { "$it" }, BOYLAR.indexOf(k.uzun).coerceAtLeast(0)) { k = k.copy(uzun = BOYLAR[it]) }, yer(DOLU, SARMA).bosluk(alt = dp(14)))
        val cubuk = Kaydirici(context, c("Kalite"), 50.0, 100.0, 1.0, 92.0) { v, _ -> k = k.copy(kalite = v.toInt()) }.apply {
            deger = k.kalite.toDouble()
            visibility = if (k.bicim == "png") View.GONE else View.VISIBLE
        }
        addView(etiket(c("Biçim")))
        addView(Bolmeli(context, listOf("JPEG", "WebP", "PNG"), BICIMLER.indexOf(k.bicim).coerceAtLeast(0)) {
            k = k.copy(bicim = BICIMLER[it])
            cubuk.visibility = if (k.bicim == "png") View.GONE else View.VISIBLE
        }, yer(DOLU, SARMA).bosluk(alt = dp(6)))
        yaslanmis(cubuk)
        addView(etiket(c("Keskinleştir")), yer(SARMA, SARMA).bosluk(ust = dp(8)))
        addView(Bolmeli(context, listOf(c("Yok"), c("Ekran için"), c("Baskı için")), KESKINLER.indexOf(k.keskin).coerceAtLeast(0)) { k = k.copy(keskin = KESKINLER[it]) }, yer(DOLU, SARMA).bosluk(alt = dp(14)))
        val ek = dizi(true)
        fun ekKur() {
            ek.removeAllViews()
            val sus = listOfNotNull(cerceveAdi(k.sus.cerceve).takeIf { k.sus.cerceve != "yok" }, c("Filigran").takeIf { !k.sus.copy(cerceve = "yok").bos }).joinToString()
            ek.addView(kart(listOf(
                satir(Satir(c("Çerçeve ve filigran") + "...", R.drawable.s_kutu, deger = sus) { susPenceresi(k.sus, isler().firstOrNull()) { k = k.copy(sus = it); ekKur() } }) {},
                satir(Satir(c("Dosya ayarları") + "...", R.drawable.s_ayarlar, deger = if (k.enCok > 0) sinirAdi(k.enCok) else "") { dosyaPenceresi(k) { k = it; ekKur() } }) {},
            )), yer(DOLU, SARMA))
        }
        ekKur()
        addView(ek, yer(DOLU, SARMA))
        fun basla(paylas: Boolean) {
            pencere.kapat()
            k.sakla(this@disaAktarPenceresi)
            disaAktar(nerede, isler(), k, paylas)
        }
        addView(pencereDugmeleri(dugme(c("Paylaş")) { basla(true) }, dugme(c("Galeriye kaydet"), true) { basla(false) }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
    }.ac()
}

private fun cerceveAdi(s: String) = when (s) {
    "yok" -> c("Yok")
    "kenar" -> c("Kenarlık")
    else -> s
}

private fun sinirAdi(n: Int) = if (n == 0) c("Sınırsız") else if (n < 1_000_000) "500 KB" else "${n / 1_000_000} MB"

private fun Activity.dosyaPenceresi(ilk: Cikti, tamam: (Cikti) -> Unit) {
    var k = ilk
    AltPencere(this, c("Dosya ayarları")) { pencere ->
        addView(etiket(c("En büyük dosya")))
        addView(Bolmeli(context, SINIRLAR.map(::sinirAdi), SINIRLAR.indexOf(k.enCok).coerceAtLeast(0)) { k = k.copy(enCok = SINIRLAR[it]) }, yer(DOLU, SARMA).bosluk(alt = dp(14)))
        addView(kart(listOf(satir(Satir(c("Çekim bilgisini ekle"), R.drawable.s_kamera, aciklama = c("Makine, lens ve tarih. Konum hiç yazılmaz."), anahtar = k.bilgi) { k = k.copy(bilgi = !k.bilgi) }) {})), yer(DOLU, SARMA).bosluk(alt = dp(14)))
        addView(etiket(c("Yazar")))
        addView(kutu(k.yazar, c("Dosyaya yazılmaz")) { k = k.copy(yazar = it) }, yer(DOLU, SARMA).bosluk(alt = dp(12)))
        addView(etiket(c("Telif")))
        addView(kutu(k.telif, c("Dosyaya yazılmaz")) { k = k.copy(telif = it) }, yer(DOLU, SARMA).bosluk(alt = dp(8)))
        addView(yazi(c("Dosyanın bilgilerine yazılır, fotoğrafın üstünde görünmez. PNG'ye yazılmaz."), 12.5f, T.YAZI3).apply { setPadding(dp(4), 0, dp(4), 0) })
        addView(pencereDugmeleri(dugme(c("Tamam"), true) {
            pencere.kapat()
            tamam(k)
        }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
    }.ac()
}

private const val LOGO_SEC = 91
private var logoGeldi: (() -> Unit)? = null

private fun Activity.susPenceresi(ilk: Sus, ornek: Is?, tamam: (Sus) -> Unit) {
    var s = ilk
    val resim = ornek?.let { BitmapFactory.decodeFile(Depo(this).kucukResim(it.id).path) } ?: Bitmap.createBitmap(400, 300, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.GRAY) }
    var logo = Sus.logo(this)
    AltPencere(this, c("Çerçeve ve filigran")) { pencere ->
        val onizleme = ImageView(context).apply {
            background = yuvarlak(T.CUKUR, 14f)
            setPadding(dp(10), dp(10), dp(10), dp(10))
        }
        val kalan = dizi(true)
        fun goster() = onizleme.setImageBitmap(s.uygula(resim.copy(Bitmap.Config.ARGB_8888, true), logo))
        fun yap(y: Sus, yenidenKur: (() -> Unit)? = null) {
            s = y
            goster()
            yenidenKur?.invoke()
        }
        lateinit var kur: () -> Unit
        fun cubuk(ad: String, az: Int, cok: Int, ilk: Int, v: Int, yaz: (Int) -> Sus) =
            kalan.yaslanmis(Kaydirici(context, ad, az.toDouble(), cok.toDouble(), 1.0, ilk.toDouble()) { d, _ -> yap(yaz(d.toInt())) }.apply { deger = v.toDouble() })
        kur = {
            kalan.removeAllViews()
            kalan.addView(etiket(c("Çerçeve")))
            kalan.addView(Bolmeli(context, Sus.CERCEVELER.map(::cerceveAdi), Sus.CERCEVELER.indexOf(s.cerceve).coerceAtLeast(0)) { yap(s.copy(cerceve = Sus.CERCEVELER[it]), kur) }, yer(DOLU, SARMA))
            if (s.cerceve != "yok") {
                cubuk(c("Kenar genişliği"), 0, 40, 5, s.kenar) { s.copy(kenar = it) }
                kalan.addView(renkler(s.renk) { yap(s.copy(renk = it)) })
            }
            kalan.addView(etiket(c("Filigran")), yer(SARMA, SARMA).bosluk(ust = dp(14)))
            val turler = listOf("yok", "yazi", "logo")
            kalan.addView(Bolmeli(context, listOf(c("Yok"), c("Yazı"), c("Logo")), turler.indexOf(s.filigran).coerceAtLeast(0)) { yap(s.copy(filigran = turler[it]), kur) }, yer(DOLU, SARMA))
            if (s.filigran == "yazi") kalan.addView(kutu(s.yazi, c("Örneğin © Adın")) { yap(s.copy(yazi = it)) }, yer(DOLU, SARMA).bosluk(ust = dp(10)))
            if (s.filigran == "logo") kalan.addView(dugme(if (logo == null) c("Logo seç...") else c("Başkasını seç..."), simge = R.drawable.s_resim) {
                logoGeldi = {
                    logo = Sus.logo(this@susPenceresi)
                    goster()
                    kur()
                }
                try {
                    @Suppress("DEPRECATION")
                    startActivityForResult(Fotograf.secici(), LOGO_SEC)
                } catch (e: ActivityNotFoundException) {
                    bildir(c("Telefonda dosya seçici yok."))
                }
            }, yer(DOLU, dp(42)).bosluk(ust = dp(10)))
            if (s.filigran != "yok") {
                kalan.addView(Secmeli(context, listOf(c("Sağ alt"), c("Sol alt"), c("Sağ üst"), c("Sol üst"), c("Orta")), Sus.YERLER.indexOf(s.yer).coerceAtLeast(0)) { yap(s.copy(yer = Sus.YERLER[it])) },
                    yer(DOLU, SARMA).bosluk(sol = -dp(12), sag = -dp(12), ust = dp(6)))
                cubuk(c("Boyut"), 5, 100, 20, s.boy) { s.copy(boy = it) }
                cubuk(c("Belirginlik"), 10, 100, 70, s.saydam) { s.copy(saydam = it) }
            }
        }
        addView(onizleme, yer(DOLU, dp(190)).bosluk(alt = dp(14)))
        addView(kalan, yer(DOLU, SARMA))
        goster()
        kur()
        addView(pencereDugmeleri(dugme(c("Tamam"), true) {
            pencere.kapat()
            tamam(s)
        }), yer(DOLU, SARMA).bosluk(ust = dp(14)))
    }.ac()
}

/** Logo seçildiyse kopyasını saklar; sonuç bu pencerenin değilse false. */
internal fun Activity.logoSonucu(istek: Int, sonuc: Int, d: Intent?): Boolean {
    if (istek != LOGO_SEC) return false
    val u = d?.data
    val sonra = logoGeldi
    logoGeldi = null
    if (sonuc != Activity.RESULT_OK || u == null) return true
    try {
        val b = Fotograf.coz(this, u, 1024)  // saydam yeri kalsın
        Sus.logoDosyasi(this).outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
        sonra?.invoke()
    } catch (e: IOException) {
        bildir(c("Dosya açılamadı."))
    } catch (e: SecurityException) {
        bildir(c("Dosya açılamadı."))
    }
    return true
}

private fun Activity.disaAktar(nerede: Executor, isler: List<Is>, cikti: Cikti, paylas: Boolean) {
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
            val uzanti = "." + cikti.bicim
            val f = generateSequence(1) { it + 1 }.map { File(k, if (it == 1) kok + uzanti else "$kok ($it)$uzanti") }.first { it !in dosyalar }
            try {
                Fotograf.disaAktar(uyg, i, cikti, f) { o -> ilerle.goster((n + o) / isler.size) }
                if (!paylas) Fotograf.galeriye(uyg, f, f.name, cikti.tur)
                dosyalar += f
            } catch (e: IOException) {
                hata = if (e.message == "webp boyu") c("WebP'nin bir kenarı en çok 16383 piksel olabilir. Uzun kenarı küçült ya da başka bir biçim seç.") else c("Fotoğraf kaydedilemedi. Telefonda yer kalmamış olabilir.")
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
