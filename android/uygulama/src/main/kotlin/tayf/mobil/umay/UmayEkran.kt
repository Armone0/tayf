// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.umay

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.content.res.ColorStateList
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.InputFilter
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONException
import tayf.cekirdek.umay.Belge
import tayf.cekirdek.umay.Katman
import tayf.cekirdek.umay.Malzeme
import tayf.cekirdek.umay.Zemin
import tayf.mobil.R
import tayf.mobil.ayzit.Ilerleme
import tayf.mobil.ortak.AltPencere
import tayf.mobil.ortak.Bolmeli
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.Saglayici
import tayf.mobil.ortak.Satir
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
import tayf.mobil.ortak.etiket
import tayf.mobil.ortak.karoMenu
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.menu
import tayf.mobil.ortak.pencereDugmeleri
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import tayf.mobil.ortak.yuvarlak
import java.io.File
import java.io.IOException
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Umay'ın düzenleyicisi: ortada sayfa, altında seçili olana göre değişen araçlar ve açılan paneli. */
class UmayEkran : Activity(), Tuval.Dinleyen {
    internal lateinit var depo: UmayDepo
    internal lateinit var id: String
    internal lateinit var tuval: Tuval
    internal lateinit var resimler: Resimler
    private lateinit var paneller: Paneller
    private lateinit var geri: ImageView
    private lateinit var ileri: ImageView
    private lateinit var baslik: TextView
    private lateinit var panel: FrameLayout
    private lateinit var araclar: LinearLayout
    private lateinit var altlar: LinearLayout
    private lateinit var hap: FrameLayout
    private lateinit var yaziSerit: LinearLayout
    private lateinit var yaziKutusu: EditText
    private val diskIs = Executors.newSingleThreadExecutor()
    private val bekle = Handler(Looper.getMainLooper())
    private val saklayici = Runnable { sakla(false) }

    private var ad = ""
    internal var hazirMi = false
        private set
    private val gecmis = ArrayList<Belge>()
    private var yer = -1
    /** Açık panelin adı, yoksa "". */
    private var acik = ""
    /** Seçicide beklenen fotoğraf nereye gidecek: "ekle", "zemin" ya da katmanın numarası. */
    private var beklenen = "ekle"

    private var yazilan = 0
    private var yaziYeni = false
    private var yaziElle = true

    internal val b get() = tuval.b
    internal val secili get() = b.bul(tuval.secili)

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = UmayDepo(this)
        Cizer.kur(this)
        id = s?.getString(ID) ?: intent.getStringExtra(ID) ?: UmayDepo.yeniId()
        beklenen = s?.getString("beklenen") ?: "ekle"
        val uzun = resources.displayMetrics.run { max(widthPixels, heightPixels) }.coerceIn(1000, 1600)
        resimler = Resimler(depo, id, uzun) { tuval.invalidate() }
        tuval = Tuval(this, this).also { it.resimler = resimler }
        paneller = Paneller(this)
        ekranKur()
        val kayit = depo.bilgi(id)
        val u = if (kayit == null) gelen() else null
        when {
            kayit != null -> arkada(c("Bu tasarım açılamadı. Dosyası bozuk olabilir."), { finish() }) {
                val b = depo.oku(id);
                { basla(kayit.ad, b) }
            }
            u != null -> fotoOku(u, { finish() }) { f -> basla(yeniAd(), fotoSayfasi(f), sec = 1, yeni = true) }
            intent.hasExtra(SABLON) -> Cizer.malzeme.sablonlar.getOrNull(intent.getIntExtra(SABLON, 0))?.let { basla(c(it.ad), Cizer.sablon(it), yeni = true) } ?: finish()
            else -> basla(yeniAd(), Belge(intent.getIntExtra(EN, 1080).coerceIn(1, EN_COK_SAYFA), intent.getIntExtra(BOY, 1080).coerceIn(1, EN_COK_SAYFA)))
        }
    }

    private fun yeniAd() = c("Tasarım %d").format(depo.hepsi().size + 1)

    @Suppress("DEPRECATION")
    private fun gelen(): Uri? = intent.data ?: if (intent.action == Intent.ACTION_SEND) intent.getParcelableExtra(Intent.EXTRA_STREAM) else null

    /** Sayfa fotoğrafın boyunda, fotoğraf kilitli olarak en altta. Zemin saydam: arkası silinince PNG olarak çıkar. */
    private fun fotoSayfasi(f: UmayDepo.Foto): Belge {
        val o = max(1.0, 1080.0 / max(f.en, f.boy))
        val w = max(1, (f.en * o).roundToInt())
        val h = max(1, (f.boy * o).roundToInt())
        return Belge(w, h, Zemin(""), listOf(kaplayan(1, f, w, h)))
    }

    private fun kaplayan(no: Int, f: UmayDepo.Foto, w: Int, h: Int) = Katman(no, Katman.FOTO, w / 2.0, h / 2.0, w + 2.0, h + 2.0, ad = "Fotoğraf", kilit = true, resim = f.resim, maske = f.maske)

    private fun basla(ad: String, b: Belge, sec: Int = 0, yeni: Boolean = false) {
        this.ad = ad
        gecmis += b
        yer = 0
        hazirMi = true
        baslik.text = ad
        tuval.yaz(b, sec)
        gecmisGoster()
        seritKur()
        if (yeni) bekle.postDelayed(saklayici, 800)
    }

    override fun onSaveInstanceState(s: Bundle) {
        super.onSaveInstanceState(s)
        s.putString(ID, id)
        s.putString("beklenen", beklenen)
    }

    override fun onPause() {
        super.onPause()
        yaziBitir()
        bekle.removeCallbacks(saklayici)
        // Dokunulmamış boş sayfa listede yer kaplamasın
        if (hazirMi && (b.katmanlar.isNotEmpty() || depo.bilgi(id) != null)) sakla(true)
    }

    override fun onDestroy() {
        super.onDestroy()
        bekle.removeCallbacksAndMessages(null)
        if (isFinishing && hazirMi) gecmis[yer].dosyalar.let { kalan -> diskIs.execute { depo.temizle(id, kalan) } }
        diskIs.shutdown()
        resimler.kapat()
        paneller.kapat()
    }

    private fun sakla(kapak: Boolean) {
        val b = gecmis[yer]
        val ad = ad
        diskIs.execute {
            try {
                depo.yaz(id, ad, b)
                if (kapak) {
                    val r = Resimler(depo, id, KAPAK, true)
                    try {
                        depo.kucukResimYaz(id, Cizer.resme(b, r, KAPAK))
                    } finally {
                        r.kapat()
                    }
                    Depo.resimYazildi?.invoke()
                }
            } catch (e: IOException) {
                runOnUiThread { bildir(c("Tasarım saklanamadı. Telefonda yer kalmamış olabilir.")) }
            } catch (e: OutOfMemoryError) {
                Unit  // belge yazıldı, yalnız küçük resmi eski kalır
            }
        }
    }

    /** Diskte yapar, dönen işi ekranda çalıştırır; olmazsa hatayı söyler. */
    internal fun arkada(hata: String, olmadi: () -> Unit = {}, is_: () -> (() -> Unit)) = try {
        diskIs.execute {
            val son = try {
                is_()
            } catch (e: Exception) {
                if (e !is IOException && e !is SecurityException && e !is JSONException && e !is IllegalArgumentException) throw e;
                {
                    bildir(hata)
                    olmadi()
                }
            } catch (e: OutOfMemoryError) {
                {
                    bildir(hata)
                    olmadi()
                }
            }
            runOnUiThread { if (!isDestroyed) son() }
        }
    } catch (e: RejectedExecutionException) {
        Unit  // ekran kapanıyor
    }

    // ---------- geçmiş ----------

    /** Yeni adım: geri alınabilir ve saklanır. */
    internal fun adim(yeni: Belge, sec: Int = tuval.secili) {
        if (yeni != gecmis[yer]) {
            while (gecmis.size > yer + 1) gecmis.removeAt(gecmis.size - 1)
            gecmis += yeni
            if (gecmis.size > ADIM) gecmis.removeAt(0)
            yer = gecmis.size - 1
            bekle.removeCallbacks(saklayici)
            bekle.postDelayed(saklayici, 800)
        }
        val eski = tuval.secili
        tuval.yaz(yeni, sec)
        gecmisGoster()
        if (tuval.secili != eski) secimDegisti()
    }

    /** Seçili katmanı değiştirir. Kaydırıcı sürerken yalnız ekranda, bırakınca adım olarak. */
    internal fun degis(suruyor: Boolean = false, f: (Katman) -> Katman) {
        val k = secili ?: return
        val y = b.degistir(k.id, f)
        if (suruyor) tuval.yaz(y) else adim(y)
    }

    private fun git(n: Int) {
        if (yazilan != 0) return yaziBitir()
        if (yer + n !in gecmis.indices) return
        yer += n
        val eski = tuval.secili
        tuval.yaz(gecmis[yer])
        if (tuval.kip == Tuval.Kip.FIRCA) paneller.fircaKur()
        bekle.removeCallbacks(saklayici)
        bekle.postDelayed(saklayici, 800)
        gecmisGoster()
        if (tuval.secili != eski) secimDegisti() else seritKur()
    }

    private fun gecmisGoster() {
        geri.isEnabled = yer > 0
        ileri.isEnabled = yer < gecmis.size - 1
    }

    // ---------- tuvalden gelenler ----------

    override fun degisti(b: Belge) {
        adim(b)
        if (acik == KIRP) panelKur()
    }

    override fun secildi(id: Int) = secimDegisti()

    override fun yenidenDokunuldu(k: Katman) = when {
        k.tur == Katman.YAZI && !k.kilit -> yaz(k)
        k.tur == Katman.FOTO && k.resim.isEmpty() -> fotoSec(k.id.toString())
        else -> Unit
    }

    override fun boyandi() = paneller.boyandi()
    override fun renkSecildi(k: Katman, x: Double, y: Double) = paneller.renkSil(k, x, y)

    private fun secimDegisti() {
        kipBitir()
        // Yeni seçilende de olan panel açık kalır
        if (araclariSec().none { it.panel == acik }) acik = ""
        seritKur()
    }

    internal fun kipBitir() {
        tuval.kip = Tuval.Kip.SEC
        resimler.boyanan = null
    }

    // ---------- ekran ----------

    override fun onConfigurationChanged(y: Configuration) {
        super.onConfigurationChanged(y)
        seritKur()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        when {
            yazilan != 0 -> yaziBitir()
            acik.isNotEmpty() -> panelAc("")
            hazirMi && tuval.secili != 0 -> tuval.sec(0)
            else -> @Suppress("DEPRECATION") super.onBackPressed()
        }
    }

    private fun ayrac() = View(this).apply { setBackgroundColor(T.CIZGI) }

    private fun ekranKur() {
        val ust = dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(4), dp(4), dp(10), dp(4))
            setBackgroundColor(T.CUBUK)
            addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
            geri = simgeDugme(R.drawable.s_geri, c("Geri al")) { git(-1) }.also(::addView)
            ileri = simgeDugme(R.drawable.s_ileri, c("İleri al")) { git(1) }.also(::addView)
            baslik = yazi("", 15f, kalin = true).tekSatir().apply {
                gravity = Gravity.CENTER
                minHeight = dp(44)
                dugmeOl {
                    if (hazirMi) adSor(c("Tasarımın adı"), ad) {
                        ad = it
                        text = it
                        sakla(false)
                    }
                }
            }.also { addView(it, yer(0, SARMA, 1f)) }
            addView(dugme(c("Dışa aktar"), true, R.drawable.s_aktar) { if (hazirMi) aktarPenceresi() }, yer(SARMA, dp(38)).bosluk(sol = dp(6)))
        }
        panel = FrameLayout(this).apply { setBackgroundColor(T.PANEL) }
        araclar = dizi(false) {
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(6), dp(5), dp(6), dp(5))
        }
        altlar = dizi(true) {
            addView(ayrac(), yer(DOLU, 1))
            addView(panel, yer(DOLU, SARMA))
            addView(HorizontalScrollView(context).apply {
                isHorizontalScrollBarEnabled = false
                isHorizontalFadingEdgeEnabled = true
                setFadingEdgeLength(dp(28))
                setBackgroundColor(T.CUBUK)
                isFillViewport = true
                addView(araclar)
            }, yer(DOLU, SARMA))
        }
        hap = FrameLayout(this)
        yaziKutusu = EditText(this).apply {
            setTextColor(T.YAZI)
            setHintTextColor(T.YAZI3)
            hint = c("Yazını yaz")
            textSize = 16f
            maxLines = 4
            filters = arrayOf(InputFilter.LengthFilter(2000))
            imeOptions = EditorInfo.IME_FLAG_NO_EXTRACT_UI or EditorInfo.IME_FLAG_NO_FULLSCREEN
            background = yuvarlak(T.GIRDI, 10f, T.CIZGI)
            setPadding(dp(14), dp(10), dp(14), dp(10))
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) = Unit
                override fun afterTextChanged(s: Editable) {
                    if (yazilan != 0 && yaziElle) tuval.yaz(tuval.b.degistir(yazilan) { yaziOlc(it.copy(metin = s.toString())) })
                }
            })
        }
        yaziSerit = dizi(false) {
            visibility = View.GONE
            gravity = Gravity.BOTTOM
            setBackgroundColor(T.PANEL)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            addView(yaziKutusu, yer(0, SARMA, 1f))
            addView(dugme(c("Tamam"), true) { yaziBitir() }, yer(SARMA, dp(42)).bosluk(sol = dp(10)))
        }
        kokKur(dizi(true) {
            addView(ust, yer(DOLU, SARMA))
            addView(ayrac(), yer(DOLU, 1))
            addView(FrameLayout(context).apply {
                setBackgroundColor(T.TUVAL)
                addView(tuval, FrameLayout.LayoutParams(DOLU, DOLU))
                addView(hap, FrameLayout.LayoutParams(SARMA, SARMA, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply { setMargins(dp(10), 0, dp(10), dp(8)) })
            }, yer(DOLU, 0, 1f))
            addView(altlar, yer(DOLU, SARMA))
            addView(yaziSerit, yer(DOLU, SARMA))
        }, T.CUBUK)
        gecmisGoster()
    }

    /** panel doluysa dokununca o panel açılır, kapanır; değilse tik çalışır. */
    private class Arac(val ad: String, val simge: Int, val panel: String = "", val tik: () -> Unit = {})

    private fun araclariSec(): List<Arac> {
        val k = secili ?: return listOf(
            Arac(c("Fotoğraf"), R.drawable.s_resim) { fotoSec("ekle") },
            Arac(c("Yazı"), R.drawable.s_yazi) { yaziEkle() },
            Arac(c("Çıkartma"), R.drawable.s_cikartma, OGE),
            Arac(c("Zemin"), R.drawable.s_palet, ZEMIN),
            Arac(c("Boyut"), R.drawable.s_olcu) { boyutPenceresi() },
            Arac(c("Katmanlar"), R.drawable.s_katmanlar) { paneller.katmanlar() },
        )
        val ekle = Arac(c("Ekle"), R.drawable.s_yeni) { tuval.sec(0) }
        return listOf(ekle) + when (k.tur) {
            Katman.FOTO -> if (k.resim.isEmpty()) listOf(
                Arac(c("Fotoğraf seç"), R.drawable.s_resim) { fotoSec(k.id.toString()) }, Arac(c("Çerçeve"), R.drawable.s_cerceve, CERCEVE), Arac(c("Kenar ve gölge"), R.drawable.s_kutu, KENAR), Arac(c("Karışım"), R.drawable.s_gecis, KARISIM),
            ) else listOf(
                Arac(c("Arka plan"), R.drawable.s_kisi, ARKA), Arac(c("Filtre"), R.drawable.s_filtre, FILTRE), Arac(c("Efekt"), R.drawable.s_degnek, EFEKT), Arac(c("Ayarla"), R.drawable.s_faderler, AYAR),
                Arac(c("Kırp"), R.drawable.s_kirp, KIRP), Arac(c("Çerçeve"), R.drawable.s_cerceve, CERCEVE), Arac(c("Kenar ve gölge"), R.drawable.s_kutu, KENAR), Arac(c("Karışım"), R.drawable.s_gecis, KARISIM),
                Arac(c("Değiştir"), R.drawable.s_resim) { fotoSec(k.id.toString()) },
            )
            Katman.YAZI -> listOf(
                Arac(c("Düzenle"), R.drawable.s_kalem) { yaz(k) }, Arac(c("Stil"), R.drawable.s_degnek, STIL), Arac(c("Yazı tipi"), R.drawable.s_yazi, TIP), Arac(c("Renk"), R.drawable.s_palet, RENK),
                Arac(c("Biçim"), R.drawable.s_hiza_orta, BICIM), Arac(c("Kenar ve gölge"), R.drawable.s_kutu, KENAR), Arac(c("Karışım"), R.drawable.s_gecis, KARISIM),
            )
            else -> listOfNotNull(
                Arac(c("Renk"), R.drawable.s_palet, RENK).takeIf { k.parcalar.any { p -> p.renk.isEmpty() } }, Arac(c("Kenar ve gölge"), R.drawable.s_kutu, KENAR), Arac(c("Karışım"), R.drawable.s_gecis, KARISIM),
            )
        }
    }

    internal fun panelAc(p: String) {
        kipBitir()
        acik = p
        seritKur()
    }

    /** Alttaki araçları, paneli ve seçim düğmelerini yeniden kurar. */
    internal fun seritKur() {
        if (!hazirMi) return
        altlar.visibility = if (yazilan != 0) View.GONE else View.VISIBLE
        yaziSerit.visibility = if (yazilan != 0) View.VISIBLE else View.GONE
        araclar.removeAllViews()
        val L = araclariSec()
        val en = ((resources.displayMetrics.widthPixels - dp(12)) / min(L.size.toFloat(), 5.6f)).roundToInt().coerceAtMost(dp(96))  // yarım görünen düğme, devamı olduğunu söyler
        for (a in L) araclar.addView(aracDugmesi(a).apply { minimumWidth = en }, yer(SARMA, dp(58)))  // uzun adın düğmesi genişler
        (araclar.parent as HorizontalScrollView).run {
            post {  // açık bölümün düğmesi yarım kalmasın
                val v = (0 until araclar.childCount).map(araclar::getChildAt).firstOrNull { it.isSelected } ?: return@post
                if (v.left < scrollX || v.right > scrollX + width) smoothScrollTo(v.left - (width - v.width) / 2, 0)
            }
        }
        hapKur()
        panelKur()
    }

    private fun aracDugmesi(a: Arac) = dizi(true) {
        val secili = a.panel.isNotEmpty() && a.panel == acik
        val renk = if (secili) T.VURGU else T.YAZI
        gravity = Gravity.CENTER
        setPadding(dp(8), 0, dp(8), 0)
        isSelected = secili
        background = dalga(if (secili) yuvarlak(T.SECILI, 10f) else null, 10f)
        addView(ImageView(context).apply {
            setImageResource(a.simge)
            imageTintList = ColorStateList.valueOf(renk)
        }, yer(dp(23), dp(23)))
        addView(yazi(a.ad, 11f, if (secili) T.VURGU else T.YAZI2).tekSatir(), yer(SARMA, SARMA).bosluk(ust = dp(4)))
        contentDescription = a.ad
        dugmeOl { if (a.panel.isEmpty()) a.tik() else panelAc(if (acik == a.panel) "" else a.panel) }
    }

    internal fun panelKur() {
        panel.removeAllViews()
        if (acik.isNotEmpty()) panel.addView(dizi(true) {
            setPadding(0, dp(6), 0, dp(6))
            paneller.kur(acik, this)
        }, FrameLayout.LayoutParams(DOLU, SARMA))
    }

    /** Seçili olanın üstündeki hızlı düğmeler. */
    private fun hapKur() {
        hap.removeAllViews()
        val k = secili ?: return
        if (yazilan != 0 || acik == KIRP || tuval.kip != Tuval.Kip.SEC) return
        hap.addView(dizi(false) {
            background = yuvarlak(T.PANEL, 24f, T.CIZGI)
            elevation = dp(4f)
            setPadding(dp(6), dp(1), dp(6), dp(1))
            if (k.kilit) addView(simgeDugme(R.drawable.s_kilit, c("Kilidi aç")) { kilitle(false) }.apply { imageTintList = ColorStateList.valueOf(T.VURGU) })
            addView(simgeDugme(R.drawable.s_kopyala, c("Çoğalt")) { b.cogalt(k.id).let { (y, n) -> adim(y, n) } })
            addView(simgeDugme(R.drawable.s_yukari, c("Öne al")) { adim(b.sirala(k.id, 1)) })
            addView(simgeDugme(R.drawable.s_asagi, c("Arkaya al")) { adim(b.sirala(k.id, -1)) })
            addView(simgeDugme(R.drawable.s_diger, c("Diğer")) { katmanMenusu() })
            addView(simgeDugme(R.drawable.s_sil, c("Sil")) { adim(b.sil(b.uyeler(k.id)), 0) })
        })
    }

    private fun kilitle(v: Boolean) {
        val k = secili ?: return
        adim(b.degistir(b.uyeler(k.id)) { it.copy(kilit = v) })
        seritKur()
    }

    private fun katmanMenusu() {
        val k = secili ?: return
        val u = b.uyeler(k.id)
        karoMenu(c("Seçili olan"), listOfNotNull(
            Satir(c("En öne"), R.drawable.s_en_on) { adim(b.sirala(k.id, 2)) },
            Satir(c("En arkaya"), R.drawable.s_en_arka) { adim(b.sirala(k.id, -2)) },
            Satir(if (k.kilit) c("Kilidi aç") else c("Kilitle"), R.drawable.s_kilit) { kilitle(!k.kilit) },
            Satir(c("Yatay çevir"), R.drawable.s_ayna_x) { degis { it.copy(yatay = !it.yatay) } },
            Satir(c("Dikey çevir"), R.drawable.s_ayna_y) { degis { it.copy(dikey = !it.dikey) } },
            Satir(c("Düzelt"), R.drawable.s_sifirla) { adim(b.degistir(u) { it.dondur(-k.aci, k.x, k.y) }) }.takeIf { k.aci != 0.0 },
            Satir(c("Yatay ortala"), R.drawable.s_hiza_orta) { adim(b.degistir(u) { it.tasi(b.en / 2.0 - k.x, 0.0) }) },
            Satir(c("Dikey ortala"), R.drawable.s_hiza_dikey) { adim(b.degistir(u) { it.tasi(0.0, b.boy / 2.0 - k.y) }) },
            Satir(c("Sayfaya yay"), R.drawable.s_sigdir) { degis { it.copy(x = b.en / 2.0, y = b.boy / 2.0, en = b.en + 2.0, boy = b.boy + 2.0, aci = 0.0) } }.takeIf { k.tur == Katman.FOTO && u.size == 1 },
            Satir(c("Grubu çöz"), R.drawable.s_grup) { adim(b.grubuCoz(k.id)) }.takeIf { u.size > 1 },
        ))
    }

    // ---------- yazı ----------

    /** Kutuyu metne uydurur; yazının hizalandığı kenar ve üstü yerinde kalır. */
    internal fun yaziOlc(k: Katman): Katman {
        val y = Cizer.olc(k, b.en * 0.9)
        val kay = when (k.hiza) {
            "sol" -> (y.en - k.en) / 2
            "sag" -> (k.en - y.en) / 2
            else -> 0.0
        }
        val (dx, dy) = Katman.don(kay, if (k.boy > 0) (y.boy - k.boy) / 2 else 0.0, k.aci)
        return y.tasi(dx, dy)
    }

    private fun yaziEkle() {
        val (x, y) = tuval.ortadaki()
        val alt = b.katmanlar.lastOrNull { !it.gizli && it.icinde(x, y) }
        val acikZemin = b.zemin.renk.isEmpty() || Color.luminance(Color.parseColor(b.zemin.renk)) > 0.4f
        val fotoda = alt?.tur == Katman.FOTO
        val k = Katman(0, Katman.YAZI, x, y, 10.0, 0.0, punto = min(b.en, b.boy) * 0.1, kalin = true, renk = if (fotoda || !acikZemin) "#ffffff" else "#111111", golge = if (fotoda) 35.0 else 0.0)
        val no = b.yeniId
        tuval.yaz(b.ekle(Cizer.olc(k)), no)
        acik = ""
        yazmayaBasla(no, true)
    }

    private fun yaz(k: Katman) {
        kipBitir()
        yazmayaBasla(k.id, false)
    }

    private fun yazmayaBasla(no: Int, yeni: Boolean) {
        yazilan = no
        yaziYeni = yeni
        yaziElle = false
        yaziKutusu.setText(b.bul(no)!!.metin)
        yaziElle = true
        yaziKutusu.setSelection(yaziKutusu.text.length)
        seritKur()
        yaziKutusu.requestFocus()
        yaziKutusu.post { getSystemService(InputMethodManager::class.java).showSoftInput(yaziKutusu, 0) }
    }

    internal fun yaziBitir() {
        val no = yazilan
        if (no == 0) return
        yazilan = 0
        getSystemService(InputMethodManager::class.java).hideSoftInputFromWindow(yaziKutusu.windowToken, 0)
        yaziKutusu.clearFocus()
        val bos = b.bul(no)?.metin.isNullOrBlank()
        if (bos && yaziYeni) tuval.yaz(gecmis[yer], 0) else adim(if (bos) b.sil(setOf(no)) else b, if (bos) 0 else no)
        if (yaziYeni && !bos) acik = STIL  // yeni yazının ilk sorusu nasıl görüneceği
        seritKur()
    }

    // ---------- fotoğraf ----------

    internal fun fotoSec(yer: String) {
        beklenen = yer
        try {
            @Suppress("DEPRECATION")
            startActivityForResult(Fotograf.secici(), FOTO)
        } catch (e: ActivityNotFoundException) {
            bildir(c("Telefonda dosya seçici yok."))
        }
    }

    private fun fotoOku(u: Uri, olmadi: () -> Unit = {}, bitti: (UmayDepo.Foto) -> Unit) =
        arkada(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."), olmadi) { depo.fotoAl(id, u).let { f -> { bitti(f) } } }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(istek: Int, sonuc: Int, d: Intent?) {
        val u = d?.data ?: return
        if (istek == FOTO && sonuc == RESULT_OK) fotoOku(u) { f -> if (hazirMi) fotoKoy(f) }
    }

    internal fun fotoKoy(f: UmayDepo.Foto) = when (beklenen) {
        "ekle" -> {
            val o = min(b.en * 0.6 / f.en, b.boy * 0.6 / f.boy)
            val (x, y) = tuval.ortadaki()
            adim(b.ekle(Katman(0, Katman.FOTO, x, y, f.en * o, f.boy * o, ad = "Fotoğraf", resim = f.resim, maske = f.maske)), b.yeniId)
        }
        "zemin" -> adim(b.ekle(kaplayan(0, f, b.en, b.boy), 0), b.yeniId)
        else -> {
            val no = beklenen.toIntOrNull() ?: 0
            adim(b.degistir(no) { it.copy(resim = f.resim, maske = f.maske, fx = 0.0, fy = 0.0, fk = 1.0) }, no)
            seritKur()
        }
    }

    internal fun ogeKoy(o: Malzeme.Oge) {
        val (x, y) = tuval.ortadaki()
        val acikZemin = b.zemin.renk.isEmpty() || Color.luminance(Color.parseColor(b.zemin.renk)) > 0.4f
        val k = Cizer.malzeme.katman(o, x, y, min(b.en, b.boy) * 0.42, if (acikZemin) "#111111" else "#ffffff", ::c)
        adim(b.ekle(k), b.yeniId)
    }

    // ---------- boyut ve dışa aktarma ----------

    private fun boyutPenceresi() = menu(c("Sayfanın boyu"), Cizer.malzeme.boyutlar.map { s ->
        Satir(c(s.ad), deger = "${s.en} × ${s.boy}", secili = s.en == b.en && s.boy == b.boy) { adim(b.boyutla(s.en, s.boy)) }
    } + Satir(c("Özel boy..."), deger = "${b.en} × ${b.boy}") { boySor(b.en, b.boy) { w, h -> adim(b.boyutla(w, h)) } },
        altBaslik = c("Tasarımın yeni boya göre ölçeklenir."))

    private fun aktarPenceresi() {
        yaziBitir()
        tuval.sec(0)
        val boylar = listOf(1.0, 1.5, 2.0).filter { max(b.en, b.boy) * it <= EN_COK_SAYFA }.ifEmpty { listOf(1.0) }
        var png = b.saydam
        var oran = 0
        AltPencere(this, c("Dışa aktar")) { p ->
            addView(etiket(c("Biçim")))
            addView(Bolmeli(context, listOf("JPG", "PNG"), if (png) 1 else 0) { png = it == 1 }, yer(DOLU, SARMA))
            addView(yazi(if (b.saydam) c("Zemin saydam: PNG saydamlığı korur, JPG beyaz yapar.") else c("JPG küçük dosya, PNG kayıpsız."), 12.5f, T.YAZI3), yer(DOLU, SARMA).bosluk(sol = dp(4), ust = dp(6), alt = dp(16)))
            if (boylar.size > 1) {
                addView(etiket(c("Boyut")))
                addView(Bolmeli(context, boylar.map { "${(b.en * it).roundToInt()} × ${(b.boy * it).roundToInt()}" }, 0) { oran = it }, yer(DOLU, SARMA).bosluk(alt = dp(18)))
            }
            addView(pencereDugmeleri(dugme(c("Paylaş")) {
                p.kapat()
                aktar(png, boylar[oran], true)
            }, dugme(c("Galeriye kaydet"), true) {
                p.kapat()
                aktar(png, boylar[oran], false)
            }), yer(DOLU, SARMA))
        }.ac()
    }

    internal fun aktar(png: Boolean, oran: Double, paylas: Boolean) {
        val b = gecmis[yer]
        val adi = ad.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), " ").trim().ifEmpty { "Umay" } + if (png) ".png" else ".jpg"
        val ilerleme = Ilerleme(this, c("Hazırlanıyor"), true)
        arkada(c("Dosya hazırlanamadı. Telefonda yer ya da bellek kalmamış olabilir."), { ilerleme.bitti {} }) {
            val k = Saglayici.klasor(this)
            k.listFiles()?.forEach { it.delete() }
            val f = File(k, adi)
            dosyaya(b, png, (max(b.en, b.boy) * oran).roundToInt(), f)
            if (!paylas) {
                Fotograf.galeriye(this, f, adi, if (png) "image/png" else "image/jpeg")
                f.delete()
            };
            { ilerleme.bitti { if (paylas) Saglayici.paylas(this, listOf(f)) else bildir(c("Galeriye kaydedildi: Pictures/Tayf")) } }
        }
    }

    private fun dosyaya(b: Belge, png: Boolean, uzun: Int, f: File) {
        val r = Resimler(depo, id, UmayDepo.EN_COK, true)
        try {
            var s = Cizer.resme(b, r, uzun)
            if (!png && b.saydam) s = Bitmap.createBitmap(s.width, s.height, Bitmap.Config.ARGB_8888).also {
                Canvas(it).run {
                    drawColor(Color.WHITE)
                    drawBitmap(s, 0f, 0f, null)
                }
            }
            f.outputStream().buffered().use { if (!s.compress(if (png) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, 95, it)) throw IOException("sıkıştırma") }
        } finally {
            r.kapat()
        }
    }

    /** Sayfanın arkası; paneldeki renk ve geçişlerden. */
    internal fun zeminYaz(z: Zemin, suruyor: Boolean = false) = b.copy(zemin = z).let { if (suruyor) tuval.yaz(it) else adim(it) }

    companion object {
        const val ID = "tasarim"
        const val SABLON = "sablon"
        const val EN = "en"
        const val BOY = "boy"
        private const val FOTO = 1
        private const val ADIM = 80
        private const val KAPAK = 480

        // Paneller
        const val OGE = "oge"
        const val ZEMIN = "zemin"
        const val ARKA = "arka"
        const val FILTRE = "filtre"
        const val EFEKT = "efekt"
        const val AYAR = "ayar"
        const val KIRP = "kirp"
        const val CERCEVE = "cerceve"
        const val KENAR = "kenar"
        const val KARISIM = "karisim"
        const val STIL = "stil"
        const val TIP = "tip"
        const val RENK = "renk"
        const val BICIM = "bicim"

        fun ac(c: Context, id: String): Intent = Intent(c, UmayEkran::class.java).putExtra(ID, id)
    }
}
