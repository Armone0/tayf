// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import android.util.LruCache
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.BaseAdapter
import android.widget.FrameLayout
import android.widget.GridView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import tayf.cekirdek.Ayar
import tayf.cekirdek.Katalog
import tayf.mobil.R
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Satir
import tayf.mobil.ortak.Secmeli
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dalga
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.dugmeOl
import tayf.mobil.ortak.karoMenu
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.onayla
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.IOException
import java.util.concurrent.Executors

/** Kütüphane: eklenen bütün fotoğraflar. Basılı tutunca seçilir; seçilenlere birlikte yıldız, ayar ve kaydetme. */
class KutuphaneEkran : Activity() {
    private lateinit var depo: Depo
    private lateinit var izgara: GridView
    private lateinit var baslik: TextView
    private lateinit var altCubuk: LinearLayout
    private lateinit var bos: TextView
    private val is_ = Executors.newSingleThreadExecutor()
    private val resimIs = Executors.newFixedThreadPool(2)
    private val resimler = LruCache<String, Bitmap>(80)
    private var hepsi = emptyList<Is>()
    private var gorunen = emptyList<Is>()
    private val secili = LinkedHashSet<String>()
    private var suzgec = 0
    private var okundu = false

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        suzgec = (s?.getInt("suzgec") ?: 0).coerceIn(SUZGECLER.indices)
        s?.getStringArrayList("secili")?.let(secili::addAll)
        kur()
    }

    override fun onSaveInstanceState(s: Bundle) {
        super.onSaveInstanceState(s)
        s.putInt("suzgec", suzgec)
        s.putStringArrayList("secili", ArrayList(secili))
    }

    override fun onConfigurationChanged(y: Configuration) {
        super.onConfigurationChanged(y)
        kur()
        goster()
    }

    override fun onResume() {
        super.onResume()
        Depo.resimYazildi = { runOnUiThread { if (!isDestroyed) yenile() } }
        yenile()
    }

    override fun onPause() {
        super.onPause()
        Depo.resimYazildi = null
    }

    override fun onDestroy() {
        super.onDestroy()
        is_.shutdown()
        resimIs.shutdownNow()
    }

    private fun kur() {
        izgara = GridView(this).apply {
            numColumns = if (resources.configuration.screenWidthDp >= 600) 6 else 3
            horizontalSpacing = dp(4)
            verticalSpacing = dp(4)
            setPadding(dp(8), dp(4), dp(8), dp(12))
            clipToPadding = false
            selector = android.graphics.drawable.ColorDrawable(0)
            adapter = uyarla
        }
        altCubuk = dizi(false) {
            setBackgroundColor(T.CUBUK)
            setPadding(dp(4), dp(4), dp(4), dp(4))
            for ((simge, ad, f) in listOf(
                Triple(R.drawable.s_yildiz, c("İşaretle"), ::isaretle), Triple(R.drawable.s_kopyala, c("Yapıştır"), ::yapistir), Triple(R.drawable.s_filtre, c("Hazır ayar"), ::hazirUygula),
                Triple(R.drawable.s_aktar, c("Dışa aktar"), ::disaAktar), Triple(R.drawable.s_diger, c("Diğer"), ::diger),
            )) addView(dizi(true) {
                gravity = Gravity.CENTER
                background = dalga(null, 8f)
                addView(ImageView(context).apply {
                    setImageResource(simge)
                    imageTintList = ColorStateList.valueOf(T.YAZI)
                }, yer(dp(22), dp(22)))
                addView(yazi(ad, 11f, T.YAZI2).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(4)))
                contentDescription = ad
                dugmeOl { f() }
            }, yer(0, dp(56), 1f))
        }
        bos = yazi("", 14f, T.YAZI2).apply {
            gravity = Gravity.CENTER
            setPadding(dp(32), 0, dp(32), 0)
        }
        kokKur(dizi(true) {
            addView(dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(4), dp(4), dp(10), dp(4))
                addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { @Suppress("DEPRECATION") onBackPressed() }.apply { scaleX = -1f })
                baslik = yazi("", 17f, kalin = true).tekSatir().also { addView(it, yer(0, SARMA, 1f).bosluk(sol = dp(4))) }
                addView(dugme(c("Ekle"), true, R.drawable.s_yeni) { ekle() }, yer(SARMA, dp(38)))
            })
            addView(Secmeli(context, SUZGECLER.map { it.first() }, suzgec) {
                suzgec = it
                goster()
            })
            addView(FrameLayout(context).apply {
                addView(izgara, FrameLayout.LayoutParams(DOLU, DOLU))
                addView(bos, FrameLayout.LayoutParams(DOLU, DOLU))
            }, yer(DOLU, 0, 1f))
            addView(altCubuk, yer(DOLU, SARMA))
        }, T.CUBUK)
    }

    private fun yenile() {
        if (isDestroyed) return
        is_.execute {
            val l = depo.hepsi()
            runOnUiThread {
                hepsi = l
                okundu = true
                secili.retainAll(l.map { it.id }.toSet())
                goster()
            }
        }
    }

    private fun goster() {
        gorunen = hepsi.filter { SUZGECLER[suzgec].second(it.ayar) }
        baslik.text = if (secili.isEmpty()) "${c("Kütüphane")}  ${hepsi.size}" else c("%d seçili").format(secili.size)
        altCubuk.visibility = if (secili.isEmpty()) View.GONE else View.VISIBLE
        bos.text = if (gorunen.isNotEmpty() || !okundu) "" else if (hepsi.isEmpty()) c("Daha fotoğraf yok. Ekle'ye basıp birden çok fotoğraf seçebilirsin.") else c("Bu süzgece uyan fotoğraf yok.")
        uyarla.notifyDataSetChanged()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (secili.isEmpty()) @Suppress("DEPRECATION") super.onBackPressed() else {
            secili.clear()
            goster()
        }
    }

    // ---------- ızgara ----------

    private inner class Hucre : FrameLayout(this@KutuphaneEkran) {
        val resim = ImageView(context).apply { scaleType = ImageView.ScaleType.CENTER_CROP }
        val yildiz = yazi("", 11f, -1).apply {
            setShadowLayer(dp(3f), 0f, 0f, 0xFF000000.toInt())
            setPadding(dp(6), 0, 0, dp(4))
        }
        val cerceve = View(context)
        val etiket = View(context)
        var anahtar = ""

        init {
            background = yuvarlak(T.KART, 6f)
            clipToOutline = true
            addView(resim, LayoutParams(DOLU, DOLU))
            addView(yildiz, LayoutParams(SARMA, SARMA, Gravity.BOTTOM or Gravity.START))
            addView(etiket, LayoutParams(dp(12), dp(12), Gravity.TOP or Gravity.END).apply { setMargins(0, dp(6), dp(6), 0) })
            addView(cerceve, LayoutParams(DOLU, DOLU))
        }

        override fun onMeasure(en: Int, boy: Int) = super.onMeasure(en, en)
    }

    private val uyarla = object : BaseAdapter() {
        override fun getCount() = gorunen.size
        override fun getItem(n: Int) = gorunen[n]
        override fun getItemId(n: Int) = n.toLong()

        override fun getView(n: Int, eski: View?, ust: ViewGroup): View = (eski as? Hucre ?: Hucre()).apply {
            val i = gorunen[n]
            val f = depo.kucukResim(i.id)
            val a = i.id + f.lastModified()
            anahtar = a
            resim.setImageBitmap(resimler[a])
            if (resimler[a] == null) resimIs.execute {
                val b = BitmapFactory.decodeFile(f.path) ?: return@execute
                runOnUiThread {
                    resimler.put(a, b)
                    if (anahtar == a) resim.setImageBitmap(b)
                }
            }
            yildiz.text = isaretYazisi(i.ayar)
            resim.alpha = if (i.ayar.bayrak < 0) 0.35f else 1f
            etiket.background = if (i.ayar.etiket > 0) yuvarlak(ETIKETLER[i.ayar.etiket - 1].second, 6f, 0x80000000.toInt()) else null
            val s = i.id in secili
            cerceve.background = if (s) yuvarlak(0x40000000, 6f, T.VURGU).apply { setStroke(dp(3), T.VURGU) } else null
            isSelected = s
            contentDescription = i.ad
            setOnClickListener { if (secili.isEmpty()) startActivity(Intent(context, AyzitEkran::class.java).putExtra(AyzitEkran.ID, i.id)) else sec(i) }
            setOnLongClickListener {
                sec(i)
                true
            }
        }
    }

    private fun sec(i: Is) {
        if (!secili.remove(i.id)) secili.add(i.id)
        goster()
    }

    // ---------- seçilenlere ----------

    private fun secilenler() = hepsi.filter { it.id in secili }

    /** Her birinin ayarını değiştirir, sonra küçük resimleri yeniler. */
    private fun uygula(resimle: Boolean, f: (Ayar) -> Ayar) {
        val l = secilenler()
        val ilerle = if (resimle) Ilerleme(this, c("Uygulanıyor...")) else null
        is_.execute {
            var sorunlu = 0
            l.forEachIndexed { n, x ->
                try {
                    val i = depo.oku(x.id) ?: throw IOException(x.ad)  // az önceki toplu işin yazdığı da içinde olsun
                    val y = Is(i.id, i.uri, i.ad, i.zaman, f(i.ayar))
                    depo.yaz(y, i.zaman)
                    if (resimle) depo.resimle(y)
                } catch (e: IOException) {
                    sorunlu++
                } catch (e: SecurityException) {  // fotoğrafın izni geri alınmış
                    sorunlu++
                }
                ilerle?.goster((n + 1f) / l.size)
            }
            val son = {
                yenile()
                if (sorunlu > 0) bildir(c("%d fotoğraf açılamadı.").format(sorunlu))
            }
            if (ilerle != null) ilerle.bitti(son) else runOnUiThread(son)
        }
    }

    /** Hepsinde aynı olan işaret seçili görünür. */
    private fun isaretle() {
        val l = secilenler().map { it.ayar }
        fun ayni(f: (Ayar) -> Int) = l.map(f).distinct().singleOrNull() ?: 0
        isaretSor(Ayar.BOS.yildizla(ayni { it.yildiz }).bayrakla(ayni { it.bayrak }).etiketle(ayni { it.etiket })) { f -> uygula(false, f) }
    }

    private fun yapistir() {
        val (a, adlar) = pano() ?: return bildir(c("Önce bir fotoğrafın ayarlarını kopyala."))
        uygula(true) { it.al(a, adlar) }
    }

    private fun hazirUygula() {
        val l = listOf(c("Ayarsız") to Ayar.BOS) + Katalog.hazir.map { c(it.first) to Ayar.oku(it.second) } + depo.hazirlar()
        karoMenu(c("Hazır ayarlar"), l.map { (ad, h) -> Satir(ad) { uygula(true) { it.hazirUygula(h) } } })
    }

    private fun disaAktar() = disaAktarPenceresi(is_) { secilenler().map { depo.oku(it.id) ?: it } }

    private fun diger() {
        val l = secilenler()
        menu(c("%d seçili").format(l.size), listOfNotNull(
            if (l.size != 2) null else Satir(c("Karşılaştır"), R.drawable.s_oncesi, aciklama = c("İkisi birlikte yakınlaşır.")) {
                startActivity(Intent(this, KarsilastirEkran::class.java).putExtra(KarsilastirEkran.IDLER, l.map { it.id }.toTypedArray()))
            },
            if (l.size < 2) null else Satir(c("Kolaj yap..."), R.drawable.s_izgara) { kolajPenceresi(is_, l.map { depo.oku(it.id) ?: it }) },
            Satir(c("Hepsini seç"), R.drawable.s_tik) {
                secili += gorunen.map { it.id }
                goster()
            },
        ), listOf(Satir(c("Kütüphaneden kaldır..."), R.drawable.s_sil, tehlike = true) { cikar() }))
    }

    private fun cikar() {
        val l = secilenler()
        onayla(c("%d fotoğraf kütüphaneden çıksın mı?").format(l.size), c("Düzenlemeleri silinir, asılları durur."), c("Kaldır")) {
            l.forEach(depo::sil)
            secili.clear()
            yenile()
        }
    }

    // ---------- ekleme ----------

    private fun ekle() = try {
        @Suppress("DEPRECATION")
        startActivityForResult(Fotograf.secici(true), 1)
    } catch (e: ActivityNotFoundException) {
        bildir(c("Telefonda dosya seçici yok."))
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        if (logoSonucu(istek, sonuc, d) || sonuc != RESULT_OK || d == null) return
        val u = d.clipData?.let { k -> List(k.itemCount) { k.getItemAt(it).uri } } ?: listOfNotNull(d.data)
        if (u.isNotEmpty()) ekle(u.filterNotNull().distinct())
    }

    internal fun ekle(u: List<Uri>) {
        val ilerle = Ilerleme(this, c("Ekleniyor..."))
        is_.execute {
            var sorunlu = 0
            u.asReversed().forEachIndexed { n, x ->  // ilk seçilen en başta dursun
                try {
                    val i = depo.ac(x)
                    try {
                        if (!depo.kucukResim(i.id).exists()) depo.resimle(i)
                    } catch (e: IOException) {  // bozuk ya da fotoğraf değil: listede boş kutu bırakmaz
                        if (!i.ayar.duzenli) depo.sil(i)
                        throw e
                    }
                } catch (e: IOException) {
                    sorunlu++
                } catch (e: SecurityException) {
                    sorunlu++
                }
                ilerle.goster((n + 1f) / u.size)
            }
            depo.yerAc()
            ilerle.bitti {
                yenile()
                if (sorunlu > 0) bildir(c("%d fotoğraf açılamadı.").format(sorunlu))
            }
        }
    }

    private companion object {
        val SUZGECLER = listOf<Pair<() -> String, (Ayar) -> Boolean>>(
            { c("Hepsi") } to { true }, { c("Düzenlenenler") } to { it.duzenli }, { "★ 1+" } to { it.yildiz >= 1 }, { "★ 3+" } to { it.yildiz >= 3 }, { "★ 5" } to { it.yildiz == 5 },
            { c("✓ Seçilenler") } to { it.bayrak > 0 }, { c("✕ Reddedilenler") } to { it.bayrak < 0 }, { c("Reddedilenler dışında") } to { it.bayrak >= 0 },
        ) + ETIKETLER.mapIndexed { n, (ad, _) -> { "● " + ad() } to { p: Ayar -> p.etiket == n + 1 } }
    }
}
