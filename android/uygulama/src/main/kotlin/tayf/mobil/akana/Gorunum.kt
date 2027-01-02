// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.RenderNode
import android.os.Handler
import android.os.Looper
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import tayf.cekirdek.tahta.Bag
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.DOLGULAR
import tayf.cekirdek.tahta.EN_COK_NOKTA
import tayf.cekirdek.tahta.KOYU
import tayf.cekirdek.tahta.Kutu
import tayf.cekirdek.tahta.N
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.SEKILLER
import tayf.cekirdek.tahta.bagBul
import tayf.cekirdek.tahta.boyla
import tayf.cekirdek.tahta.bul
import tayf.cekirdek.tahta.cevre
import tayf.cekirdek.tahta.cevrele
import tayf.cekirdek.tahta.cevrilenler
import tayf.cekirdek.tahta.degdi
import tayf.cekirdek.tahta.degistir
import tayf.cekirdek.tahta.dondur
import tayf.cekirdek.tahta.grubuyla
import tayf.cekirdek.tahta.icindekiler
import tayf.cekirdek.tahta.kapsam
import tayf.cekirdek.tahta.kutusu
import tayf.cekirdek.tahta.olcekle
import tayf.cekirdek.tahta.ornekle
import tayf.cekirdek.tahta.oturt
import tayf.cekirdek.tahta.sil
import tayf.cekirdek.tahta.tasi
import tayf.cekirdek.tahta.uyan
import tayf.cekirdek.tahta.uzaklik
import tayf.cekirdek.tahta.yerel
import tayf.cekirdek.tahta.yasla
import tayf.cekirdek.tahta.koyuMu
import tayf.cekirdek.tahta.izgarada
import tayf.cekirdek.tahta.Tani
import tayf.cekirdek.tahta.IZGARA
import tayf.cekirdek.tahta.HICBIRI
import tayf.cekirdek.tahta.HEPSI
import tayf.cekirdek.tahta.cerceveYap
import tayf.cekirdek.tahta.kirp
import tayf.cekirdek.tahta.kirpikKaydir
import tayf.cekirdek.tahta.kirpmasiz
import tayf.mobil.R
import tayf.mobil.ortak.T
import tayf.mobil.ortak.dp
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.floor
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.random.Random

/** Tahta: çizer, parmağı dinler. Bir parmak seçili aracı kullanır, iki parmak her zaman kaydırır ve yakınlaştırır. */
@SuppressLint("ViewConstructor")
class Gorunum(c: Context, private val d: Dinleyen) : View(c) {
    interface Dinleyen {
        /** Parmak kalktı, tahta değişti. */
        fun degisti(b: Belge)
        fun secimDegisti()
        /** Şekil ya da ok kondu; Seç aracına dönüldüyse true. */
        fun aracBitti(): Boolean
        /** Boş yere uzun basıldı. */
        fun bosaBasildi(p: N)
        /** oge null ise p noktasında yeni yazı. */
        fun yaz(oge: Oge?, p: N)
        /** Bağlantı simgesine dokunuldu. */
        fun baglantiyaGit(o: Oge)
        /** Yeni çerçevenin adı. */
        fun cerceveAdi(n: Int): String
    }

    var b = Belge()
        private set
    var secim: Set<Int> = emptySet()
        private set
    var arac = "sec"
        set(v) {
            cokluBitir()
            field = v
            kement = false
            fosforSec(false)
            secimYaz(emptySet())
        }
    var kement = false
    var stil = Oge(0, "", ucSon = "ok")  // yeni öğenin görünüşü
    var notRengi = DOLGULAR[1]

    /** Kalem fosforlu mu; iki kalem de kendi rengini, kalınlığını ve opaklığını hatırlar. */
    var fosfor = false
        private set
    var oburKalem = Oge(0, "", cizgi = FOSFORLAR[0], opaklik = 0.4)

    fun fosforSec(v: Boolean) {
        if (v == fosfor) return
        fosfor = v
        val eski = stil
        stil = stil.copy(cizgi = oburKalem.cizgi, kalinlik = oburKalem.kalinlik, opaklik = oburKalem.opaklik)
        oburKalem = eski
    }

    var izgara = true  // noktalı zemin; dışa aktarılan resme girmez
        set(v) {
            field = v
            invalidate()
        }
    var oturtma = false  // ızgaraya oturt
    var kilavuzlu = true  // hizalama kılavuzları
    var duzelt = false  // kalemle çizilen iz düzgün şekle dönsün
    private var kilavuz = emptyList<Pair<N, N>>()
        set(v) {
            if (field.isEmpty() && v.isNotEmpty()) performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
            field = v
        }

    /** Üstteki çubukların örttüğü yer; sığdırırken hesaba katılır. */
    var altPay = 0

    /** Kırpılan resmin numarası. */
    var kirpma: Int? = null
        private set

    fun kirpmayaBasla(no: Int) {
        secimYaz(setOf(no))
        kirpma = no
        d.secimDegisti()
        invalidate()
    }

    fun kirpmayiBitir() {
        if (kirpma == null) return
        kirpma = null
        d.secimDegisti()
        invalidate()
    }

    /** Her çizimden sonra çağrılır; küçük harita buna bakar. */
    var cizildi: (() -> Unit)? = null
    val mesgul get() = is_ != null || kistirma
    val gorunen get() = Kutu(kay.x, kay.y, kay.x + width / n, kay.y + (height - altPay) / n)

    /** p noktasını ekranın ortasına getirir. */
    fun ortala(p: N) {
        kay = N(p.x - width / n / 2, p.y - (height - altPay) / n / 2)
        invalidate()
    }

    private var n = dp(0.8f).toDouble()  // bir birimin pikseli
    private var kay = N(-40.0, -60.0)  // sol üst köşenin tahtadaki yeri
    private var sigacak = false
    private var is_: Surukle? = null
    private var hedef: Bag? = null
    private val cizer = Cizer { r -> Resimler.al(r) { tazele() } }
    private val firca = Paint(Paint.ANTI_ALIAS_FLAG)
    private val esik = ViewConfiguration.get(c).scaledTouchSlop
    private val bekle = Handler(Looper.getMainLooper())

    fun tahtada(x: Float, y: Float) = N(kay.x + x / n, kay.y + y / n)
    internal fun ekranda(p: N) = ekranX(p) to ekranY(p)
    private fun ekranX(p: N) = ((p.x - kay.x) * n).toFloat()
    private fun ekranY(p: N) = ((p.y - kay.y) * n).toFloat()
    val ortasi get() = tahtada(width / 2f, (height - altPay) / 2f)
    private val pay get() = dp(10f) / n

    fun yaz(yeni: Belge, secilen: Set<Int> = secim) {
        is_ = null
        coklu = null
        hedef = null
        kilavuz = emptyList()
        b = yeni
        secimYaz(secilen.filterTo(HashSet()) { no -> yeni.ogeler.any { it.id == no } })
        invalidate()
    }

    fun secimYaz(s: Set<Int>) {
        if (s == secim) return
        secim = s
        if (kirpma !in s) kirpma = null
        d.secimDegisti()
        invalidate()
    }

    val secililer get() = b.ogeler.filter { it.id in secim }

    // ---------- görünen yer ----------

    fun hepsiniSigdir() = sigdir(b.ogeler)

    fun sigdir(L: List<Oge>) {
        if (width == 0) {
            sigacak = true
            return
        }
        val k = kapsam(L)
        if (k == null) {
            n = dp(0.8f).toDouble()
            kay = N(-width / n / 2, -(height - altPay) / n / 2)
        } else {
            val p = dp(28f)
            n = min((width - 2 * p) / max(k.x1 - k.x0, 1.0), (height - altPay - 2 * p) / max(k.y1 - k.y0, 1.0)).coerceIn(EN_AZ, dp(1.2f).toDouble())
            kay = N(k.orta.x - width / n / 2, k.orta.y - (height - altPay) / n / 2)
        }
        tazele()
    }

    /** Öğeyi gösterir; yazısı okunamayacak kadar uzaktaysa yakınlaşır. */
    fun bul(o: Oge) {
        if (height > 0 && o.boy * n < dp(11f)) {
            n = (dp(18f) / o.boy).coerceIn(EN_AZ, EN_COK)
            ortala(o.orta)
            tazele()
        }
        goster(o)
    }

    /** Öğe görünmüyorsa (örneğin klavye açılınca) onu görünen yere kaydırır. */
    fun goster(o: Oge) {
        if (height == 0) return
        val k = kutusu(o)
        val p = dp(24f) / n
        val (en, boy) = width / n to (height - altPay) / n
        fun kaydir(bas: Double, son: Double, ilk: Double, uzun: Double) = if (son - bas + 2 * p > uzun) son + p - uzun else if (bas - p < ilk) bas - p else if (son + p > ilk + uzun) son + p - uzun else ilk
        kay = N(kaydir(k.x0, k.x1, kay.x, en), kaydir(k.y0, k.y1, kay.y, boy))
        invalidate()
    }

    var izlenen: Oge? = null  // yazısı yazılan öğe

    override fun onSizeChanged(w: Int, h: Int, ew: Int, eh: Int) {
        super.onSizeChanged(w, h, ew, eh)
        if (sigacak) {
            sigacak = false
            hepsiniSigdir()
        }
        izlenen?.let(::goster)
    }

    // ---------- çizme ----------

    /*
     * Duran öğeler ekran kartında hazır bir katmanda tutulur: kaydırırken ve yakınlaştırırken katman kayar, parmak durunca netleşir.
     * Oynayan öğe iki katmanın arasında çizilir ki altındakinin altında, üstündekinin üstünde kalsın.
     */
    private inner class Katman(ad: String) {
        val dugum = RenderNode(ad).apply { setUseCompositingLayer(true, null) }

        fun kaydet(L: List<Oge>) {
            dugum.setPosition(0, 0, width + 2 * tasma, height + 2 * tasma)
            val k = dugum.beginRecording()
            k.translate(tasma.toFloat(), tasma.toFloat())
            ogeleriCiz(k, L, tasma)
            dugum.endRecording()
        }
    }

    private val alt = Katman("alt")
    private val ust = Katman("ust")
    private val tasma get() = width / 4
    private var kayitli: Map<Int, Oge> = emptyMap()
    private var kayitN = 0.0
    private var kayitKay = kay
    private var canli = emptySet<Int>()
    private var bayat = true

    /** Katmanlar yeniden çizilsin. */
    fun tazele() {
        bayat = true
        invalidate()
    }

    /** Uygulama arkadayken sistem ekran kartındaki katmanları atabilir. */
    override fun onWindowVisibilityChanged(visibility: Int) {
        super.onWindowVisibilityChanged(visibility)
        if (visibility == VISIBLE) tazele()
    }

    private fun ogeleriCiz(k: Canvas, L: List<Oge>, pay: Int = 0) {
        k.save()
        k.scale(n.toFloat(), n.toFloat())
        k.translate(-kay.x.toFloat(), -kay.y.toFloat())
        val p = pay / n
        val gorunen = RectF((kay.x - p).toFloat(), (kay.y - p).toFloat(), (kay.x + width / n + p).toFloat(), (kay.y + height / n + p).toFloat())
        for (o in L) if (RectF.intersects(gorunen, Cizer.boyali(o))) cizer.ciz(k, o)
        k.restore()
    }

    private fun katmanla(k: Canvas) {
        val surer = is_ != null || kistirma
        val oynayan = HashSet<Int>()
        var eksik = kayitli.size
        for (o in b.ogeler) {
            val e = kayitli[o.id]
            if (e != null) eksik--
            if (e !== o) oynayan += o.id
        }
        val kat = n / kayitN
        val sigiyor = kat in 0.5..2.0 && abs(kayitKay.x - kay.x) * n <= tasma && abs(kayitKay.y - kay.y) * n <= tasma
        val uygun = if (surer) sigiyor else kayitN == n && abs((kayitKay.x - kay.x) * n) <= tasma && abs((kayitKay.y - kay.y) * n) <= tasma
        // Sona eklenen birkaç kalem izi için her şey baştan çizilmez
        val sonda = oynayan.size <= 24 && oynayan.none { it in kayitli } && b.ogeler.takeLast(oynayan.size).all { it.id in oynayan }
        if (bayat || !alt.dugum.hasDisplayList() || !uygun || eksik > 0 || oynayan.any { it in kayitli && it !in canli } || !surer && !sonda) {
            canli = if (surer) canli + oynayan.filter { it in kayitli } else emptySet()
            val ilk = b.ogeler.indexOfFirst { it.id in canli }
            alt.kaydet(if (ilk < 0) b.ogeler else b.ogeler.subList(0, ilk))
            ust.kaydet(if (ilk < 0) emptyList() else b.ogeler.subList(ilk, b.ogeler.size).filter { it.id !in canli })
            kayitli = b.ogeler.associateBy { it.id }
            kayitN = n
            kayitKay = kay
            bayat = false
            oynayan.clear()
        }
        val cizilecek = canli + oynayan

        fun koy(d: RenderNode) {
            k.save()
            k.translate(((kayitKay.x - kay.x) * n).toFloat(), ((kayitKay.y - kay.y) * n).toFloat())
            k.scale((n / kayitN).toFloat(), (n / kayitN).toFloat())
            k.translate(-tasma.toFloat(), -tasma.toFloat())
            k.drawRenderNode(d)
            k.restore()
        }
        koy(alt.dugum)
        val eskiler = canli
        ogeleriCiz(k, b.ogeler.filter { it.id in eskiler })
        if (eskiler.isNotEmpty()) koy(ust.dugum)
        ogeleriCiz(k, b.ogeler.filter { it.id in cizilecek && it.id !in eskiler })
    }

    override fun onDraw(k: Canvas) {
        k.drawColor(Color.parseColor(b.zemin))
        if (izgara && width > 0) izgaraCiz(k)
        if (k.isHardwareAccelerated && width > 0) katmanla(k) else ogeleriCiz(k, b.ogeler)
        rozetleriCiz(k)
        kirpma?.let(b::bul)?.takeIf { it.kirp != null }?.let { o -> ogeleriCiz(k, listOf(kirpmasiz(o).let { it.copy(opaklik = it.opaklik * 0.3) })) }  // kırpılan yer soluk görünür
        hedef?.let { h -> b.bul(h.id)?.let { hedefCiz(k, it) } }
        for ((p, q) in kilavuz) k.drawLine(ekranX(p), ekranY(p), ekranX(q), ekranY(q), cizgi(KILAVUZ, 1.25f))
        secimiCiz(k)
        (is_ as? Kementle)?.ciz(k)
        coklu?.let { s ->
            firca.reset()
            firca.isAntiAlias = true
            firca.color = T.VURGU
            for (p in s.L) k.drawCircle(ekranX(p), ekranY(p), dp(4.5f), firca)
        }
        cizildi?.invoke()
    }

    /** Bağlantısı olan öğenin sağ üstündeki simgenin ortası; dışa aktarılan resme girmez. */
    private fun rozet(o: Oge) = kutusu(o).let { ekranX(N(it.x1, it.y0)) - dp(6f) to ekranY(N(it.x1, it.y0)) - dp(15f) }

    private val rozetSimgesi by lazy { context.getDrawable(R.drawable.s_baglanti)!!.mutate() }

    private fun rozetleriCiz(k: Canvas) {
        for (o in b.ogeler) if (o.adres.isNotEmpty()) {
            val (x, y) = rozet(o)
            val r = dp(12f)
            if (x < -r || y < -r || x > width + r || y > height + r) continue
            firca.reset()
            firca.isAntiAlias = true
            firca.color = T.VURGU
            k.drawCircle(x, y, r, firca)
            rozetSimgesi.setTint(Color.parseColor("#1b1b1b"))
            rozetSimgesi.setBounds((x - r * 0.62f).toInt(), (y - r * 0.62f).toInt(), (x + r * 0.62f).toInt(), (y + r * 0.62f).toInt())
            rozetSimgesi.draw(k)
        }
    }

    private fun rozetBul(x: Float, y: Float) = b.ogeler.lastOrNull { it.adres.isNotEmpty() && rozet(it).let { (a, c) -> hypot(a - x, c - y) < dp(20f) } }

    private var noktalar = FloatArray(0)

    private fun izgaraCiz(k: Canvas) {
        var ara = IZGARA
        while (ara * n < dp(14f)) ara *= 5
        val i0 = floor(kay.x / ara).toInt()
        val j0 = floor(kay.y / ara).toInt()
        val en = (width / ara / n).toInt() + 2
        val boy = (height / ara / n).toInt() + 2
        if (noktalar.size != en * boy * 2) noktalar = FloatArray(en * boy * 2)
        var m = 0
        for (i in i0 until i0 + en) {
            val x = ((i * ara - kay.x) * n).toFloat()
            for (j in j0 until j0 + boy) {
                noktalar[m++] = x
                noktalar[m++] = ((j * ara - kay.y) * n).toFloat()
            }
        }
        k.drawPoints(noktalar, cizgi(Color.parseColor(if (koyuMu(b.zemin)) "#5a606b" else "#c3c8cf"), 2f).apply { strokeCap = Paint.Cap.ROUND })
    }

    private fun cizgi(renk: Int, kalinlik: Float) = firca.apply {
        reset()
        isAntiAlias = true
        style = Paint.Style.STROKE
        color = renk
        strokeWidth = dp(kalinlik)
        strokeJoin = Paint.Join.ROUND
    }

    private fun yol(L: List<N>, kapat: Boolean) = Path().apply {
        L.forEachIndexed { i, p -> if (i == 0) moveTo(ekranX(p), ekranY(p)) else lineTo(ekranX(p), ekranY(p)) }
        if (kapat) close()
    }

    /** Okun bağlanacağı şeklin çevresi parlar. */
    private fun hedefCiz(k: Canvas, o: Oge) =
        k.drawPath(yol(cevre(o).map { dondur(N(o.x + it.x, o.y + it.y), o.orta, o.aci) }, true), cizgi(T.VURGU and 0xFFFFFF or 0x99000000.toInt(), 5f))

    private fun cerceve(o: Oge, p: Double) = listOf(N(o.x - p, o.y - p), N(o.x + o.w + p, o.y - p), N(o.x + o.w + p, o.y + o.h + p), N(o.x - p, o.y + o.h + p)).map { dondur(it, o.orta, o.aci) }

    private fun secimiCiz(k: Canvas) {
        val L = secililer
        if (L.isEmpty() || is_ is Yeni || is_ is Kalemle) return
        val p = dp(5f) / n
        for (o in L) if (o.tur != "cizgi" && o.tur != "ok" || L.size > 1) k.drawPath(yol(cerceve(o, p), true), cizgi(T.VURGU, 1.5f))
        if (L.size > 1) kapsam(L)!!.let { s -> k.drawPath(yol(listOf(N(s.x0 - p, s.y0 - p), N(s.x1 + p, s.y0 - p), N(s.x1 + p, s.y1 + p), N(s.x0 - p, s.y1 + p)), true), cizgi(T.VURGU and 0xFFFFFF or 0x66000000, 1f)) }
        if (is_ is Tasi) return
        for (t in tutamaclar()) {
            val r = dp(if (t.tur == ARA) 4.5f else 7f)
            firca.reset()
            firca.isAntiAlias = true
            firca.color = if (t.tur == ARA || t.tur == DONDUR) T.VURGU else Color.WHITE
            k.drawCircle(t.x, t.y, r, firca)
            k.drawCircle(t.x, t.y, r, cizgi(if (t.tur == DONDUR) Color.WHITE else T.VURGU, 1.75f))
        }
    }

    // ---------- tutamaçlar ----------

    private class Tutamac(val tur: Int, val x: Float, val y: Float, val a: Int = 0, val b: Int = 0)

    private fun tutamaclar(): List<Tutamac> {
        val S = secililer
        if (S.isEmpty() || S.any { it.kilitli }) return emptyList()
        val L = ArrayList<Tutamac>()
        fun koy(tur: Int, p: N, a: Int = 0, b: Int = 0, kx: Float = 0f, ky: Float = 0f) { L += Tutamac(tur, ekranX(p) + kx, ekranY(p) + ky, a, b) }
        val dis = dp(9f)
        if (S.size > 1) {
            val k = kapsam(S)!!
            koy(DONDUR, N((k.x0 + k.x1) / 2, k.y0), ky = -dp(34f))
            for (sx in listOf(-1, 1)) for (sy in listOf(-1, 1)) koy(BOY, N(if (sx < 0) k.x0 else k.x1, if (sy < 0) k.y0 else k.y1), sx, sy, dis * sx, dis * sy)
            return L
        }
        val o = S[0]
        if ((o.tur == "cizgi" || o.tur == "ok") && !o.kapali) {
            val m = o.mutlak
            if (o.dik) {
                koy(NOKTA, m.first(), 0)
                koy(NOKTA, m.last(), 1)
                if (m.size == 4) koy(KOL, N((m[1].x + m[2].x) / 2, (m[1].y + m[2].y) / 2), if (abs(m[1].x - m[2].x) < 0.01) 0 else 1)
                return L
            }
            val s = ornekle(o)
            for (i in 0 until m.size - 1) {
                if (uzaklik(m[i], m[i + 1]) * n < dp(56f)) continue
                val a = if (s.size > m.size) s[i * 10 + 5] else N((m[i].x + m[i + 1].x) / 2 - o.x, (m[i].y + m[i + 1].y) / 2 - o.y)
                koy(ARA, N(o.x + a.x, o.y + a.y), i)
            }
            m.forEachIndexed { i, p -> koy(NOKTA, p, i) }
            return L
        }
        val w = o.w * n / 2 + dp(5f)
        val h = o.h * n / 2 + dp(5f)
        fun kenarda(x: Double, y: Double) = dondur(N(x, y), N(0.0, 0.0), o.aci)
        for (sx in -1..1) for (sy in -1..1) {
            val kose = sx != 0 && sy != 0
            val kenar = (sx == 0) != (sy == 0) && (o.tur in SEKILLER || o.tur in listOf("kalem", "cizgi", "cerceve") || o.id == kirpma) && (o.id == kirpma || (if (sx != 0) 2 * h else 2 * w) > dp(72f))
            if (kose || kenar || o.tur == "yazi" && sx != 0) kenarda(sx * w, sy * h).let { koy(BOY, o.orta, sx, sy, it.x.toFloat(), it.y.toFloat()) }
        }
        if (o.tur != "cizgi" && o.tur != "cerceve" && o.id != kirpma) kenarda(0.0, -h - dp(28f)).let { koy(DONDUR, o.orta, kx = it.x.toFloat(), ky = it.y.toFloat()) }
        return L
    }

    private fun tutulan(x: Float, y: Float): Tutamac? {
        val t = tutamaclar().minByOrNull { hypot(it.x - x, it.y - y) } ?: return null
        val S = secililer
        // Küçük öğenin ortasından tutunca boyu değil yeri değişsin
        val k = kapsam(S)!!
        val kucuk = S[0].noktalar.isEmpty() && min(k.x1 - k.x0, k.y1 - k.y0) * n < dp(64f) && hypot(ekranX(k.orta) - x, ekranY(k.orta) - y) < hypot(t.x - x, t.y - y)
        return t.takeIf { !kucuk && hypot(it.x - x, it.y - y) <= dp(20f) }
    }

    // ---------- parmak ----------

    private var basX = 0f
    private var basY = 0f
    private var basAn = 0L
    private var oynadi = false
    private var kistirma = false  // iki parmak
    private var bitti = false  // iki parmaktan biri kalktı, öteki artık çizmez
    private var eskiX = 0f
    private var eskiY = 0f
    private var eskiAra = 0f
    private var sonDokunma = 0L
    private var sonX = 0f
    private var sonY = 0f
    private val uzunBas = Runnable {
        if (oynadi || is_ !is Tasi && is_ !is Kaydir || arac != "sec") return@Runnable
        val o = b.bul(tahtada(basX, basY), pay)
        performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
        if (o == null) {
            vazgec()
            bitti = true
            d.bosaBasildi(tahtada(basX, basY))
            return@Runnable
        }
        val g = b.grubuyla(setOf(o.id))
        secimYaz(if (o.id in secimOnce) secimOnce - g else secimOnce + g)
        is_ = null
        bitti = true
    }
    private var secimOnce = emptySet<Int>()

    fun bagBul(tur: String, belge: Belge, p: N, oteki: Bag?) =
        if (tur != "ok" && tur != "cizgi") null else belge.bagBul(p, dp(20f) / n, if (tur == "ok") oteki?.id ?: -1 else -1, tur == "cizgi")

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                parent.requestDisallowInterceptTouchEvent(true)
                basX = e.x
                basY = e.y
                basAn = e.eventTime
                oynadi = false
                bitti = false
                basla(e.x, e.y)
                if (arac == "sec") bekle.postDelayed(uzunBas, ViewConfiguration.getLongPressTimeout().toLong())
            }
            MotionEvent.ACTION_POINTER_DOWN -> if (e.pointerCount == 2 && !(is_ is Kalemle && e.eventTime - basAn > 350)) {  // çizerken ele değen avuç izi bozmasın
                bekle.removeCallbacks(uzunBas)
                vazgec()
                kistirma = true
                kistir(e, true)
            }
            MotionEvent.ACTION_MOVE -> when {
                kistirma -> kistir(e, false)
                bitti -> Unit
                else -> {
                    if (!oynadi && hypot(e.x - basX, e.y - basY) > (if (is_ is Kalemle) 0 else esik)) {
                        oynadi = true
                        bekle.removeCallbacks(uzunBas)
                    }
                    if (oynadi) is_?.let { s ->
                        if (s is Kalemle || s is Silgiyle || s is Kementle) for (i in 0 until e.historySize) s.git(tahtada(e.getHistoricalX(i), e.getHistoricalY(i)), e.getHistoricalX(i), e.getHistoricalY(i))
                        s.git(tahtada(e.x, e.y), e.x, e.y)
                        invalidate()
                    }
                }
            }
            MotionEvent.ACTION_POINTER_UP -> if (kistirma) {
                if (e.pointerCount == 2) {
                    kistirma = false
                    bitti = true
                    invalidate()
                } else kistir(e, true)
            }
            MotionEvent.ACTION_UP -> {
                bekle.removeCallbacks(uzunBas)
                if (!bitti) birak(e)
                bitti = false
                kistirma = false
                invalidate()
            }
            MotionEvent.ACTION_CANCEL -> {
                bekle.removeCallbacks(uzunBas)
                vazgec()
                kistirma = false
                invalidate()
            }
        }
        return true
    }

    private fun vazgec() {
        is_?.let { b = it.b0 }
        is_ = null
        hedef = null
        kilavuz = emptyList()
        invalidate()
    }

    private fun kistir(e: MotionEvent, bas: Boolean) {
        val kalkan = if (e.actionMasked == MotionEvent.ACTION_POINTER_UP) e.actionIndex else -1
        val L = (0 until e.pointerCount).filter { it != kalkan }.take(2)
        if (L.size < 2) return
        val x = (e.getX(L[0]) + e.getX(L[1])) / 2
        val y = (e.getY(L[0]) + e.getY(L[1])) / 2
        val ara = max(hypot(e.getX(L[0]) - e.getX(L[1]), e.getY(L[0]) - e.getY(L[1])), dp(24f))
        if (!bas) {
            val p = tahtada(eskiX, eskiY)
            n = (n * ara / eskiAra).coerceIn(EN_AZ, EN_COK)
            kay = N(p.x - x / n, p.y - y / n)
            invalidate()
        }
        eskiX = x
        eskiY = y
        eskiAra = ara
    }

    private fun yeniOge(tur: String, p: N): Oge {
        val s = stil
        val o = Oge(b.yeniId, tur, p.x, p.y, cizgi = s.cizgi, kalinlik = s.kalinlik, opaklik = s.opaklik, tip = s.tip, boy = s.boy, tohum = Random.nextLong(1, 1L shl 31))
        return when (tur) {
            "ok" -> o.copy(stil = s.stil, puruz = s.puruz, yuvarlak = s.yuvarlak, ucBas = s.ucBas, ucSon = s.ucSon, dik = s.dik)
            "cizgi" -> o.copy(stil = s.stil, puruz = s.puruz, yuvarlak = s.yuvarlak)
            in SEKILLER -> o.copy(stil = s.stil, puruz = s.puruz, yuvarlak = s.yuvarlak, dolgu = s.dolgu, doku = s.doku, hiza = s.hiza, dikey = s.dikey)
            "kalem" -> if (fosfor) o.copy(kalinlik = o.kalinlik * FOSFOR_KAT) else o
            else -> o.copy(kalinlik = 2.0)
        }
    }

    /** Yeni yazı öğesi; yazısı sonra yazılır. */
    fun yaziOgesi(p: N): Oge {
        val o = yeniOge("yazi", p).copy(hiza = "sol")
        return sigdir(o.copy(metin = "A", y = p.y - o.boy * 0.6)).copy(metin = "")
    }

    private fun basla(x: Float, y: Float) {
        val p = tahtada(x, y)
        is_ = when (arac) {
            "sec" -> {
                secimOnce = secim
                val t = tutulan(x, y)
                if (t != null) when (t.tur) {
                    BOY -> Boyla(t)
                    DONDUR -> Dondur(p)
                    KOL -> Kol(t.a)
                    else -> Nokta(t)
                } else if (kement) Kementle(p)
                else if (kirpma != null && b.bul(p, pay)?.id == kirpma) Kirpkay(p)
                else {
                    kirpmayiBitir()
                    val o = b.bul(p, pay)
                    if (o == null) Kaydir(x, y) else {
                        if (o.id !in secim) secimYaz(b.grubuyla(setOf(o.id)))
                        Tasi(p)
                    }
                }
            }
            "kalem" -> Kalemle(p)
            "silgi" -> Silgiyle(p)
            "yazi" -> Kaydir(x, y)
            "not" -> Yeni(p, yeniOge("kutu", p).copy(dolgu = uyan(notRengi, b.zemin), doku = "duz", stil = "duz", kalinlik = 1.0, puruz = 0, yuvarlak = false, opaklik = 1.0, kagit = true))
            "cerceve" -> (if (oturtma) izgarada(p) else p).let { Yeni(it, cerceveYap(yeniOge(arac, it), d.cerceveAdi(b.ogeler.count { o -> o.tur == "cerceve" } + 1))) }
            else -> if (coklu != null) Noktayla(p) else (if (oturtma && bagBul(arac, b, p, null) == null) izgarada(p) else p).let { Yeni(it, yeniOge(arac, it)) }
        }
        invalidate()
    }

    private fun birak(e: MotionEvent) {
        val s = is_ ?: return
        val p = tahtada(e.x, e.y)
        is_ = null
        hedef = null
        kilavuz = emptyList()
        if (!oynadi) {
            val cift = e.eventTime - sonDokunma < ViewConfiguration.getDoubleTapTimeout() && hypot(e.x - sonX, e.y - sonY) < dp(32f)
            sonDokunma = e.eventTime
            sonX = e.x
            sonY = e.y
            if (dokun(s, p, cift)) return
        }
        s.bitir()
        if (b !== s.b0 && b != s.b0 && coklu == null) d.degisti(b)
        s.sonra()
    }

    /** Sürüklemeden dokunuş; true ise iş tamamdır. */
    private fun dokun(s: Surukle, p: N, cift: Boolean): Boolean {
        when {
            arac == "yazi" -> yaziAc(p)
            arac == "sec" && s !is Kementle && !cift && rozetBul(basX, basY) != null -> {
                secimYaz(secimOnce)
                d.baglantiyaGit(rozetBul(basX, basY)!!)
            }
            arac == "sec" -> {
                val o = b.bul(p, pay)
                if (cift) {
                    sonDokunma = 0
                    yaziAc(p)
                } else secimYaz(if (o == null) emptySet() else b.grubuyla(setOf(o.id)))
            }
            else -> return false
        }
        b = s.b0
        performClick()
        return true
    }

    override fun performClick(): Boolean = super.performClick()

    private fun yaziAc(p: N) {
        val o = b.bul(p, pay)
        if (o == null) d.yaz(null, p)
        else if (o.tur == "resim") kirpmayaBasla(o.id)
        else if (o.tur != "kalem") d.yaz(o, p)
    }

    // ---------- sürüklenen işler ----------

    private abstract inner class Surukle {
        val b0 = b
        val S = secililer
        abstract fun git(p: N, x: Float, y: Float)
        open fun bitir() {}
        open fun sonra() {}

        private val kutular by lazy {  // ekranda görünen öteki öğeler
            val k = tahtada(0f, 0f).let { Kutu(it.x, it.y, it.x + width / n, it.y + height / n) }
            b0.ogeler.filter { !it.cizgiMi }.map { it.id to kutusu(it) }.filter { it.second.kesisir(k) }
        }

        /** Kutuyu öteki öğelere yaslar, kılavuzları gösterir; kayacağı kadarı döner. */
        protected fun yaslan(k: Kutu, haric: Set<Int>, x: DoubleArray = HEPSI, y: DoubleArray = HEPSI): N {
            if (!kilavuzlu) return N(0.0, 0.0)
            val s = yasla(k, kutular.filter { it.first !in haric }.map { it.second }, dp(6f) / n, x, y)
            kilavuz = s.cizgiler
            return N(s.dx, s.dy)
        }

        /** Çekilen kenarı ya da köşeyi ızgaraya ya da öteki öğelere oturtur. */
        protected fun ucaYasla(p: N, haric: Set<Int>, sx: Boolean, sy: Boolean): N {
            if (oturtma) return izgarada(p).let { N(if (sx) it.x else p.x, if (sy) it.y else p.y) }
            val d = yaslan(Kutu(p.x, p.y, p.x, p.y), haric, if (sx) BAS else HICBIRI, if (sy) BAS else HICBIRI)
            return N(p.x + d.x, p.y + d.y)
        }
    }

    private inner class Kaydir(private var x0: Float, private var y0: Float) : Surukle() {
        override fun git(p: N, x: Float, y: Float) {
            kay = N(kay.x - (x - x0) / n, kay.y - (y - y0) / n)
            x0 = x
            y0 = y
        }
    }

    private inner class Tasi(private val ilk: N) : Surukle() {
        private val hepsi = secim + b0.icindekiler(secim)
        private val k = kapsam(S.filter { it.bas == null && it.son == null }.ifEmpty { S })!!  // bağlı ok şekline uyar, hizayı o belirlemez
        override fun git(p: N, x: Float, y: Float) {
            var dx = p.x - ilk.x
            var dy = p.y - ilk.y
            if (oturtma) izgarada(N(k.x0 + dx, k.y0 + dy)).let {
                dx = it.x - k.x0
                dy = it.y - k.y0
            } else yaslan(Kutu(k.x0 + dx, k.y0 + dy, k.x1 + dx, k.y1 + dy), hepsi).let {
                dx += it.x
                dy += it.y
            }
            b = b0.tasi(hepsi, dx, dy)
        }
    }

    private inner class Boyla(private val t: Tutamac) : Surukle() {
        override fun git(p: N, x: Float, y: Float) {
            val (sx, sy) = t.a to t.b
            if (S.size > 1) {
                val k = kapsam(S)!!
                val sabit = N(if (sx < 0) k.x1 else k.x0, if (sy < 0) k.y1 else k.y0)
                val uc = N(if (sx < 0) k.x0 else k.x1, if (sy < 0) k.y0 else k.y1)
                val kat = max(uzaklik(p, sabit) / max(uzaklik(uc, sabit), 1e-6), 0.02)
                b = b0.degistir(S.map { olcekle(it, kat, sabit) })
                return
            }
            val o = S[0]
            val dis = dp(5f) / n
            val q = yerel(o, p)
            if (o.id == kirpma) {
                b = b0.degistir(listOf(kirp(o, sx, sy, dondur(N(q.x - dis * sx, q.y - dis * sy), o.orta, o.aci))))
                return
            }
            val oranli = o.tur == "resim" || o.tur == "kalem" && sx != 0 && sy != 0 || o.tur == "yazi" && sy != 0
            var uc = dondur(N(q.x - dis * sx, q.y - dis * sy), o.orta, o.aci)
            if (o.aci == 0.0 && !oranli) uc = ucaYasla(uc, setOf(o.id), sx != 0, sy != 0)
            val y = boyla(o, sx, sy, uc, oranli)
            b = b0.degistir(listOf(sigdir(if (o.tur == "yazi" && sy == 0) y.copy(sarma = max(y.w, o.boy), boy = o.boy) else y)))  // yandan çekilen yazı satırlara bölünür
        }
    }

    /** Kırpılan resmi çerçevesinin içinde kaydırır. */
    private inner class Kirpkay(private val ilk: N) : Surukle() {
        override fun git(p: N, x: Float, y: Float) { b = b0.degistir(listOf(kirpikKaydir(S[0], p.x - ilk.x, p.y - ilk.y))) }
    }

    private inner class Dondur(private val ilk: N) : Surukle() {
        private val m = kapsam(S)!!.let { k -> if (S.size == 1) S[0].orta else k.orta }
        override fun git(p: N, x: Float, y: Float) {
            var aci = Math.toDegrees(atan2(p.y - m.y, p.x - m.x) - atan2(ilk.y - m.y, ilk.x - m.x))
            val simdi = if (S.size == 1) S[0].aci else 0.0
            val dik = ((simdi + aci) / 45).roundToInt() * 45.0
            if (abs(simdi + aci - dik) < 3) aci = dik - simdi  // düz ve 45 derecede takılır
            b = b0.degistir(S.map { cevrele(it, m, aci) })
        }
    }

    private inner class Nokta(private val t: Tutamac) : Surukle() {
        private var i = t.a
        override fun git(p0: N, x: Float, y: Float) {
            var p = p0
            val o = S[0]
            val L = if (o.dik) mutableListOf(o.mutlak.first(), o.mutlak.last()) else o.mutlak.toMutableList()
            i = t.a
            if (t.tur == ARA) L.add(++i, p)
            val uc = i == 0 || i == L.size - 1
            if (o.tur == "cizgi" && L.size > 3 && uc) L[if (i == 0) L.size - 1 else 0].let { if (uzaklik(p, it) < pay * 1.5) p = it }  // iki ucu buluşan çizgi kapalı şekil olur
            if (oturtma && !(uc && bagBul(o.tur, b0, p, if (i == 0) o.son else o.bas) != null)) p = izgarada(p)
            L[i] = p
            var yeni = o
            if (uc) {
                val bag = bagBul(o.tur, b0, p, if (i == 0) o.son else o.bas)
                yeni = if (i == 0) o.copy(bas = bag) else o.copy(son = bag)
                hedef = bag
            }
            b = b0.degistir(listOf(yeni.noktali(L)))
        }

        override fun bitir() {  // komşusunun üstüne bırakılan nokta silinir
            val o = b.bul(S[0].id) ?: return
            val L = o.mutlak
            if (o.dik || L.size < 3 || i <= 0 || i >= L.size - 1 || min(uzaklik(L[i], L[i - 1]), uzaklik(L[i], L[i + 1])) * n >= dp(14f)) return
            b = b.degistir(listOf(o.noktali(L.filterIndexed { j, _ -> j != i })))
        }
    }

    private inner class Kol(private val eksen: Int) : Surukle() {
        override fun git(p: N, x: Float, y: Float) {
            val o = S[0]
            val f = o.dirsek + p[eksen] - o.mutlak[1][eksen]
            b = b0.degistir(listOf(o.copy(dirsek = if (abs(f) < pay) 0.0 else f)))
        }
    }

    private inner class Kalemle(p: N) : Surukle() {
        private val o = yeniOge("kalem", p)
        private val L = arrayListOf(p)

        init { koy() }

        private fun koy() { b = b0.copy(ogeler = b0.ogeler + o.noktali(L)) }

        override fun git(p: N, x: Float, y: Float) {
            if (uzaklik(p, L.last()) * n < dp(0.7f) || L.size >= EN_COK_NOKTA) return
            L += p
            koy()
        }

        override fun sonra() {  // ayrı adım: geri alınca elle çizilen iz döner
            if (duzelt && !fosfor) Tani.cevir(b, o.id, ::bagBul)?.let(d::degisti)
        }
    }

    private inner class Yeni(private val ilk: N, private val o: Oge) : Surukle() {
        private val cizgi = o.tur == "ok" || o.tur == "cizgi"
        private val bas = bagBul(o.tur, b0, ilk, null)

        private fun koy(y: Oge) { b = b0.copy(ogeler = b0.ogeler + y).oturt(setOf(o.id)) }

        override fun git(p: N, x: Float, y: Float) {
            if (cizgi) {
                hedef = bagBul(o.tur, b0, p, bas)
                koy(o.copy(bas = bas, son = hedef).noktali(listOf(ilk, if (oturtma && hedef == null) izgarada(p) else p)))
            } else ucaYasla(p, emptySet(), true, true).let { q -> koy(o.copy(x = min(ilk.x, q.x), y = min(ilk.y, q.y), w = max(abs(q.x - ilk.x), 1.0), h = max(abs(q.y - ilk.y), 1.0))) }
        }

        override fun bitir() {
            if (cizgi && !oynadi) coklu = Coklu(b0, o.copy(bas = bas), arrayListOf(ilk))  // dokunarak nokta nokta çizmeye başlar
            if (cizgi || oynadi) return
            val (w, h) = if (o.kagit) NOT_BOYU to NOT_BOYU else if (o.tur == "cerceve") 480.0 to 320.0 else if (o.tur == "elips") 140.0 to 140.0 else 180.0 to 110.0  // dokunulan yere hazır boyda şekil
            koy(o.copy(x = ilk.x - w / 2, y = ilk.y - h / 2, w = w, h = h))
        }

        override fun sonra() {
            if (coklu != null) return d.secimDegisti()
            val y = b.bul(o.id) ?: return
            if (!d.aracBitti()) return
            secimYaz(setOf(o.id))
            if (o.kagit) d.yaz(y, ilk)
        }
    }

    // Dokunarak çizilen çok noktalı ok ve çizgi: her dokunuş bir nokta koyar.
    private class Coklu(val b0: Belge, var o: Oge, val L: ArrayList<N>)

    private var coklu: Coklu? = null
    val cokluMu get() = coklu != null

    private fun cokluCiz(s: Coklu, L: List<N>) {
        b = if (L.size < 2) s.b0 else s.b0.copy(ogeler = s.b0.ogeler + s.o.noktali(L)).oturt(setOf(s.o.id))
    }

    /** Son konan noktada bitirir; tek noktası varsa bırakır. */
    fun cokluBitir() {
        val s = coklu ?: return
        coklu = null
        hedef = null
        if (s.L.size < 2) {
            b = s.b0
            return invalidate()
        }
        s.o = s.o.copy(son = if (s.L.size > 3 && s.L.first() == s.L.last()) null else bagBul(s.o.tur, s.b0, s.L.last(), s.o.bas))
        cokluCiz(s, s.L)
        d.degisti(b)
        if (d.aracBitti()) secimYaz(setOf(s.o.id)) else d.secimDegisti()
    }

    /** Son noktayı geri alır. */
    fun cokluGeri() {
        val s = coklu ?: return
        s.L.removeAt(s.L.size - 1)
        s.o = s.o.copy(son = null)
        if (s.L.isEmpty()) coklu = null
        cokluCiz(s, s.L)
        d.secimDegisti()
        invalidate()
    }

    private inner class Noktayla(private var p: N) : Surukle() {
        private val s = coklu!!
        private var bitsin = false

        init { git(p, 0f, 0f) }

        override fun git(p: N, x: Float, y: Float) {
            var q = p
            val bag = bagBul(s.o.tur, s.b0, p, s.o.bas)
            bitsin = false
            if (s.o.tur == "cizgi" && s.L.size > 2 && uzaklik(p, s.L[0]) * n < dp(20f)) {  // başladığı yere dönen çizgi kapalı şekil olur
                q = s.L[0]
                bitsin = true
            } else if (bag != null) bitsin = s.o.tur == "ok" else if (oturtma) q = izgarada(p)
            s.o = s.o.copy(son = if (bitsin && s.o.tur == "cizgi") null else bag)
            hedef = s.o.son
            this.p = q
            cokluCiz(s, s.L + q)
        }

        override fun bitir() {
            if (uzaklik(p, s.L.last()) * n < dp(14f)) return cokluBitir()  // son noktaya yeniden dokunmak bitirir
            s.L += p
            if (bitsin || s.o.dik || s.L.size >= EN_COK_NOKTA) cokluBitir()
        }
    }

    private inner class Silgiyle(private var q: N) : Surukle() {
        init { sil(q) }

        override fun git(p: N, x: Float, y: Float) {  // hızlı geçerken arada kalan da silinsin
            val k = max(1, (uzaklik(p, q) * n / dp(6f)).toInt())
            for (i in 1..k) sil(N(q.x + (p.x - q.x) * i / k, q.y + (p.y - q.y) * i / k))
            q = p
        }

        private fun sil(p: N) {
            val o = b.ogeler.lastOrNull { !it.kilitli && degdi(it, p, pay) == 2 } ?: return
            b = b.sil(b.grubuyla(setOf(o.id)))
            performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
        }
    }

    private inner class Kementle(p: N) : Surukle() {
        private val L = arrayListOf(p)
        override fun git(p: N, x: Float, y: Float) { if (uzaklik(p, L.last()) * n > dp(2f)) L += p }
        override fun bitir() {
            kement = false
            secimYaz(b.grubuyla(b.cevrilenler(L).map { it.id }.toSet()))
            d.secimDegisti()
        }

        fun ciz(k: Canvas) {
            val y = yol(L, true)
            firca.reset()
            firca.color = T.VURGU and 0xFFFFFF or 0x22000000
            k.drawPath(y, firca)
            k.drawPath(y, cizgi(T.VURGU, 1.5f))
        }
    }

    override fun onDetachedFromWindow() {
        super.onDetachedFromWindow()
        bekle.removeCallbacksAndMessages(null)
    }

    companion object {
        /** Masaüstündeki tahtaciz.FOSFORLAR. */
        val FOSFORLAR = listOf("#ffe100", "#5cf04a", "#ff5fa8", "#ff9a2e", "#3fd0ff", "#b98cff", "#ff5a4f")
        private const val FOSFOR_KAT = 6  // fosforlu kalemin izi, aynı kalınlıktaki kalemin bu kadar katı
        private val KILAVUZ = Color.parseColor("#e0447c")
        private val BAS = doubleArrayOf(0.0)
        private const val EN_AZ = 0.05
        private const val EN_COK = 32.0
        private const val NOT_BOYU = 200.0
        private const val BOY = 0
        private const val DONDUR = 1
        private const val NOKTA = 2
        private const val ARA = 3
        private const val KOL = 4
    }
}
