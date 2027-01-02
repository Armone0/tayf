// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.log2
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sqrt

/** Pikselleri okunabilen fotoğraf; renkler 0xAARRGGBB, sRGB. */
interface Kaynak {
    val en: Int
    val boy: Int

    /** (x, y)'den başlayan w x h bölgeyi c'nin başına yazar. */
    fun oku(x: Int, y: Int, w: Int, h: Int, c: IntArray)
}

class Dizi(override val en: Int, override val boy: Int, val piksel: IntArray) : Kaynak {
    override fun oku(x: Int, y: Int, w: Int, h: Int, c: IntArray) {
        for (s in 0 until h) System.arraycopy(piksel, (y + s) * en + x, c, s * w, w)
    }
}

internal class Renk(val r: FloatArray, val g: FloatArray, val b: FloatArray)

/** Çıktının bir bölgesi: [x0, x1) x [y0, y1). */
data class Bolge(val x0: Int, val y0: Int, val x1: Int, val y1: Int) {
    val en get() = x1 - x0
    val boy get() = y1 - y0
}

/**
 * Masaüstündeki islem.isle(): önizleme ve kaydetme aynı yoldan geçer, sonuç masaüstüyle aynıdır
 * (CI'da masaüstünün çıktısıyla karşılaştırılır). Film greninin deseni dışında: güç ve boy aynı, tanecikler başka yerdedir.
 */
object Isle {
    /** Yarıçaplar bu uzun kenara göre tanımlı. */
    const val TUVAL = 1600
    private val BOLGELER = listOf("golge", "orta", "parlak", "genel")

    fun isle(asil: Kaynak, p: Ayar, bolge: Bolge? = null): IntArray {
        val kaynak = Lekesiz.yap(Mercek.duzelt(asil, p), p.lekeler)
        val w = kaynak.en
        val h = kaynak.boy
        val olcek = max(w, h).toDouble() / TUVAL
        val d = donusum(w, h, p.kirp)
        val (x0, y0, x1, y1) = bolge ?: Bolge(0, 0, d.en, d.boy)
        val pay = ceil(55 * olcek).toInt()  // en geniş yumuşatmanın komşuluğu
        // 16'nın katına hizalı: küçük kopyalar bölge ve tam hesapta aynı ızgaraya düşer
        val X0 = max(0, x0 - pay) / 16 * 16
        val Y0 = max(0, y0 - pay) / 16 * 16
        val en = min(d.en, (x1 + pay + 15) / 16 * 16) - X0
        val boy = min(d.boy, (y1 + pay + 15) / 16 * 16) - Y0
        val M = Matris.kaydir(-X0.toDouble(), -Y0.toDouble()) * d.M
        val c = al(kaynak, M, en, boy)

        // Gren azaltmadan önce: maskenin yeri kaynağın kendi rengine bakar, ışık ayarı değişince kaymaz
        val maskeler = Maske.gruplar(p.maskeler + p.renkler.filter { it.etkili }.map {
            Maske("renk", renk = it.renk, tolerans = it.yayilim / 100, ayar = mapOf("ton_kay" to it.ton, "doygunluk" to it.doygunluk, "pozlama" to it.parlaklik / 100 * 1.5))
        }).filter { g -> !g[0].gizli && g[0].guc != 0.0 && (g[0].egri != null || g[0].ayar.values.any { it != 0.0 }) }.map { g ->
            val a = Ciz.grup(g, M, en, boy, w, h, c)
            val k = g[0].guc.toFloat()
            if (k != 1f) for (i in a.indices) a[i] *= k
            Etki(a, g[0])
        }

        if (p["sacak_mor"] != 0.0 || p["sacak_yesil"] != 0.0) Mercek.sacak(c, en, boy, p["sacak_mor"] / 100, p["sacak_yesil"] / 100, olcek)
        if (p["gren_azalt"] != 0.0 || p["renk_gren"] != 0.0) grenAzalt(c, en, boy, p["gren_azalt"] / 100, p["renk_gren"] / 100, olcek)
        for (m in maskeler) {
            m["gren_azalt"].takeIf { it != 0.0 }?.let { g ->
                val y = Renk(c.r.copyOf(), c.g.copyOf(), c.b.copyOf())
                grenAzalt(y, en, boy, g / 100, 0.0, olcek)
                for ((a, b) in listOf(c.r to y.r, c.g to y.g, c.b to y.b)) for (i in a.indices) a[i] += (b[i] - a[i]) * m.alan[i]
            }
            m["bulanik"].takeIf { it != 0.0 }?.let { mercekBulanikligi(c, en, boy, m.alan, (it / 100).toFloat(), olcek) }
        }
        if (p["cilt"] != 0.0) cilt(c, en, boy, p["cilt"] / 100, olcek)
        if (p["parilti"] != 0.0) parilti(c, en, boy, p["parilti"] / 100, olcek)

        Mercek.kalibre(c, en, boy, p)

        fun var_(vararg ad: String) = ad.any { a -> p[a] != 0.0 || maskeler.any { it[a] != 0.0 } }
        fun deger(ad: String, genel: Boolean = true) = (if (ad == "pozlama") 1.0 else 100.0).let { bol ->
            val m = maskeler.filter { it[ad] != 0.0 }
            Deger(if (genel) (p[ad] / bol).toFloat() else 0f, Array(m.size) { m[it].alan }, FloatArray(m.size) { i -> (m[i][ad] / bol).toFloat() })
        }
        fun y100(ad: String) = (p[ad] / 100).toFloat()
        val genisLazim = var_("golge", "parlak", "netlik")
        val Y = if (genisLazim || var_("doku", "keskinlik")) parlaklikDuzlemi(c, en, boy) else null
        val genis = if (genisLazim) Y!!.duzle(25 * olcek, 0.01) else null
        val ince = if (var_("doku")) Y!!.duzle(4 * olcek, 0.003) else null
        val bulanik = if (var_("keskinlik")) Y!!.gauss(max(0.3, 0.6 * olcek * 4.0.pow(p["kes_yari"] / 100))) else null
        val kenar = if (bulanik != null && p["kes_maske"] != 0.0) kenarAgirligi(Y!!, p["kes_maske"] / 100, olcek) else null
        val sis = if (!var_("sis")) null else {
            val az = Duzlem(en, boy, FloatArray(en * boy) { min(c.r[it], min(c.g[it], c.b[it])) })
            az.duzle(25 * olcek, 0.01).also { s -> for (i in s.v.indices) s.v[i] = s.v[i].coerceIn(0f, 1f) * 0.85f }
        }

        val sisGuc = deger("sis")
        val netlik = deger("netlik")
        val doku = deger("doku")
        val keskin = deger("keskinlik")
        val pozlama = deger("pozlama")
        val golge = deger("golge")
        val parlak = deger("parlak")
        val sicaklik = deger("sicaklik")
        val renkTonu = deger("ton")
        val beyaz = deger("beyaz", false)  // genel ayarın payı ton tablosunda
        val siyah = deger("siyah", false)
        val kontrast = deger("kontrast", false)
        val tonOnce = beyaz.degisken || siyah.degisken || kontrast.degisken
        val egriler = maskeler.mapNotNull { m -> m.m.egri?.let { m.alan to tonTablolari(Ayar.BOS.egriyle(it))!! } }
        val kaymalar = maskeler.filter { it["ton_kay"] != 0.0 }.map { it.alan to it["ton_kay"].toFloat() }
        val boyalar = maskeler.mapNotNull { m -> boyaTablolari(m.m.ayar)?.let { m.alan to it } }
        val kazanc = 2.0.pow(p["pozlama"] / 2.2).toFloat()  // gama uzayında: doğrusal ışıkta 2^EV'ye denktir
        val golgeParlakVar = var_("golge", "parlak")
        val golgeParlak = if (!golgeParlakVar || golge.degisken || parlak.degisken) null else Tablo(0.0, 1.0) { t ->
            2.0.pow(0.8 * p["golge"] / 100 * (1 - t) * (1 - t) + 0.5 * p["parlak"] / 100 * t * t)
        }
        val kr = 2.0.pow(0.35 * p["sicaklik"] / 100).toFloat()
        val kb = 2.0.pow(-0.35 * p["sicaklik"] / 100).toFloat()
        val kg = 2.0.pow(-0.25 * p["ton"] / 100).toFloat()
        val ton = tonTablolari(p)
        val ht = renkTablosu(p, "t")
        val hd = renkTablosu(p, "d")
        val hp = renkTablosu(p, "p")
        val doygunluk = deger("doygunluk")
        val canlilik = deger("canlilik")
        val renkVar = ht != null || hd != null || hp != null || var_("canlilik", "doygunluk")
        val bolgeler = bolgeTablolari(p)
        val lut = if (p["lut_guc"] == 0.0) null else p.lut?.let { Lut.bul(it) }
        val lutGuc = (p["lut_guc"] / 100).toFloat()
        val vinyet = if (!var_("vinyet")) null else {
            val us = 1.5 * 4.0.pow(-p["vinyet_gen"] / 100)
            Tablo(0.0, 1.0) { r -> 2.0.pow(1.4 * p["vinyet"] / 100 * r.pow(2 * us)) }  // girdisi uzaklığın karekökü
        }
        val gren = (0.09 * p["gren"] / 100).toFloat()
        val grenAdim = (2 / olcek / 3.0.pow(p["gren_boy"] / 100)).toFloat()
        val desen = if (gren != 0f) grenDeseni else null

        val sonuc = IntArray((x1 - x0) * (y1 - y0))
        paralel(y1 - y0) { bas, son ->
            val hsv = FloatArray(3)
            val uc = FloatArray(3)
            for (s in bas until son) for (x in 0 until x1 - x0) {
                val i = (s + y0 - Y0) * en + x + x0 - X0
                var r = c.r[i]
                var g = c.g[i]
                var b = c.b[i]
                if (sis != null) {
                    val e = sis.v[i] * sisGuc[i]
                    val bol = 1 / max(1 - e, 0.15f)
                    r = (r - e) * bol
                    g = (g - e) * bol
                    b = (b - e) * bol
                }
                if (Y != null) {
                    val y = Y.v[i]
                    var ek = 0f
                    netlik[i].let { k ->
                        if (k == 0f) return@let
                        val a = genis!!.v[i].coerceIn(0f, 1f)
                        ek += k * 3.2f * (y - a) * a * (1 - a)
                    }
                    if (ince != null) ek += doku[i] * 1.2f * (y - ince.v[i])
                    if (bulanik != null) keskin[i].let { k ->  // eksi: en çok bulanık hâline iner
                        ek += (if (k > 0) 2.5f * k * (if (kenar == null) 1f else kenar.v[i]) else max(k, -1f)) * (y - bulanik.v[i])
                    }
                    r += ek
                    g += ek
                    b += ek
                }
                val kaz = if (pozlama.degisken) 2f.pow(pozlama[i] / 2.2f) else kazanc
                var k = kaz
                if (golgeParlakVar) {
                    val t = (genis!!.v[i] * kaz).coerceIn(0f, 1f)
                    k *= if (golgeParlak != null) golgeParlak[t] else 2f.pow(0.8f * golge[i] * (1 - t) * (1 - t) + 0.5f * parlak[i] * t * t)
                }
                r *= k * if (sicaklik.degisken) 2f.pow(0.35f * sicaklik[i]) else kr
                g *= k * if (renkTonu.degisken) 2f.pow(-0.25f * renkTonu[i]) else kg
                b *= k * if (sicaklik.degisken) 2f.pow(-0.35f * sicaklik[i]) else kb
                if (tonOnce) {
                    val bk = beyaz[i]
                    val sk = siyah[i]
                    val kk = kontrast[i]
                    r = bsk(r, bk, sk, kk)
                    g = bsk(g, bk, sk, kk)
                    b = bsk(b, bk, sk, kk)
                }
                if (ton != null) {
                    r = ton[0][(r * 32767.5f + 0.5f).toInt().coerceIn(0, 65535)]
                    g = ton[1][(g * 32767.5f + 0.5f).toInt().coerceIn(0, 65535)]
                    b = ton[2][(b * 32767.5f + 0.5f).toInt().coerceIn(0, 65535)]
                }
                r = r.coerceIn(0f, 1f)
                g = g.coerceIn(0f, 1f)
                b = b.coerceIn(0f, 1f)
                for ((a, t) in egriler) {
                    r += (t[0][(r * 32767.5f + 0.5f).toInt().coerceIn(0, 65535)] - r) * a[i]
                    g += (t[1][(g * 32767.5f + 0.5f).toInt().coerceIn(0, 65535)] - g) * a[i]
                    b += (t[2][(b * 32767.5f + 0.5f).toInt().coerceIn(0, 65535)] - b) * a[i]
                }
                if (renkVar) {
                    hsvYap(r, g, b, hsv)
                    val aci = hsv[0].toInt().coerceIn(0, 360)
                    val doy = hsv[1]
                    if (ht != null) {
                        hsv[0] = (hsv[0] + 30 * ht[aci] + 360) % 360
                        rgbYap(hsv)
                        r = hsv[0]
                        g = hsv[1]
                        b = hsv[2]
                    }
                    var m = max(1 + doygunluk[i], 0f) * (1 + canlilik[i] * (1 - doy))
                    if (hd != null) m *= 1 + hd[aci]
                    val l = parlaklik(r, g, b)
                    val q = if (hp == null) 1f else 2.0.pow(0.8 * hp[aci] * min(doy * 2, 1f)).toFloat()
                    r = (l + (r - l) * m) * q
                    g = (l + (g - l) * m) * q
                    b = (l + (b - l) * m) * q
                }
                for ((alan, kay) in kaymalar) {  // karışım renkte yapılır: tonu ara değerlerden geçirmek kenarda gökkuşağı bırakırdı
                    r = r.coerceIn(0f, 1f)
                    g = g.coerceIn(0f, 1f)
                    b = b.coerceIn(0f, 1f)
                    val a = alan[i]
                    if (a == 0f) continue
                    hsvYap(r, g, b, hsv)
                    hsv[0] = (hsv[0] + kay + 360) % 360
                    rgbYap(hsv)
                    r += (hsv[0] - r) * a
                    g += (hsv[1] - g) * a
                    b += (hsv[2] - b) * a
                }
                if (bolgeler != null) {
                    val l = parlaklik(r, g, b).coerceIn(0f, 1f)
                    val q = bolgeler[3][l]
                    r = r * q + bolgeler[0][l]
                    g = g * q + bolgeler[1][l]
                    b = b * q + bolgeler[2][l]
                }
                for ((alan, t) in boyalar) {
                    val l = parlaklik(r, g, b).coerceIn(0f, 1f)
                    r += t[0][l] * alan[i]
                    g += t[1][l] * alan[i]
                    b += t[2][l] * alan[i]
                }
                if (lut != null) {
                    uc[0] = r.coerceIn(0f, 1f)
                    uc[1] = g.coerceIn(0f, 1f)
                    uc[2] = b.coerceIn(0f, 1f)
                    lut.uygula(uc, lutGuc)
                    r = uc[0]
                    g = uc[1]
                    b = uc[2]
                }
                if (vinyet != null) {
                    val u = (x + x0 + 0.5f) / d.en * 2 - 1
                    val v = (s + y0 + 0.5f) / d.boy * 2 - 1
                    val q = vinyet[sqrt((u * u + v * v) / 2)]
                    r *= q
                    g *= q
                    b *= q
                }
                if (desen != null) {
                    val n = desen((x + x0 + 0.5f) * grenAdim, (s + y0 + 0.5f) * grenAdim) * gren
                    r += n
                    g += n
                    b += n
                }
                sonuc[s * (x1 - x0) + x] = (0xFF shl 24) or (sekiz(r) shl 16) or (sekiz(g) shl 8) or sekiz(b)
            }
        }
        return sonuc
    }

    private class Etki(val alan: FloatArray, val m: Maske) {
        operator fun get(ad: String) = m.ayar[ad] ?: 0.0
    }

    /** Genel ayar + o ayarı değiştiren maskeler, -1..1 ölçeğinde (pozlama EV). */
    private class Deger(private val genel: Float, private val alan: Array<FloatArray>, private val k: FloatArray) {
        val degisken = alan.isNotEmpty()

        operator fun get(i: Int): Float {
            var v = genel
            for (n in alan.indices) v += alan[n][i] * k[n]
            return v
        }
    }

    private fun bsk(v: Float, beyaz: Float, siyah: Float, kontrast: Float): Float {
        var x = v * (1 + 0.25f * beyaz * min(v, 1.5f))
        val s = (1 - x).coerceIn(0f, 1f)
        x += 0.15f * siyah * s * s * s
        val t = x.coerceIn(0f, 1f)
        return x + kontrast * 1.8f * (t - 0.5f) * t * (1 - t)
    }

    /** Çıktıyı karolara bölüp sırayla verir: büyük fotoğrafın ara dizileri belleğe sığmaz. */
    inline fun karolar(en: Int, boy: Int, kenar: Int, is_: (Bolge) -> Unit) {
        for (y in 0 until boy step kenar) for (x in 0 until en step kenar) is_(Bolge(x, y, min(x + kenar, en), min(y + kenar, boy)))
    }

    private fun sekiz(v: Float) = (v.coerceIn(0f, 1f) * 255 + 0.5f).toInt()

    /** az..cok arasını eşit aralıklı değerlerden okuyan işlev: her pikselde üs almak yavaştır. */
    private class Tablo(az: Double, cok: Double, f: (Double) -> Double) {
        private val v = FloatArray(N + 2) { f(az + (cok - az) * min(it, N) / N).toFloat() }

        operator fun get(x: Float): Float {
            val k = x * N
            val i = k.toInt().coerceIn(0, N)
            return v[i] + (v[i + 1] - v[i]) * (k - i)
        }

        private companion object {
            const val N = 4096
        }
    }

    // ---------- kaynaktan okuma ----------

    /** Kaynağı M ile taşıyıp en x boy bölgeyi 0..1 okur; dışı kenar pikseliyle dolar. */
    private fun al(k: Kaynak, M: Matris, en: Int, boy: Int): Renk {
        val c = Renk(FloatArray(en * boy), FloatArray(en * boy), FloatArray(en * boy))
        val t = M.tersi()
        // Bölgenin kaynakta kapladığı yer
        val kose = listOf(t.tasi(0.0, 0.0), t.tasi(en - 1.0, 0.0), t.tasi(0.0, boy - 1.0), t.tasi(en - 1.0, boy - 1.0))
        val kx = (floor(kose.minOf { it.first }).toInt() - 2).coerceIn(0, k.en - 1)
        val ky = (floor(kose.minOf { it.second }).toInt() - 2).coerceIn(0, k.boy - 1)
        val kw = (ceil(kose.maxOf { it.first }).toInt() + 3).coerceIn(kx + 1, k.en) - kx
        val kh = (ceil(kose.maxOf { it.second }).toInt() + 3).coerceIn(ky + 1, k.boy) - ky
        val p = IntArray(kw * kh)
        k.oku(kx, ky, kw, kh, p)
        val m = t.m
        paralel(boy) { a, b ->
            val ax = FloatArray(4)
            val ay = FloatArray(4)
            for (y in a until b) for (x in 0 until en) {
                val z = m[6] * x + m[7] * y + m[8]
                val sx = (m[0] * x + m[1] * y + m[2]) / z - kx
                val sy = (m[3] * x + m[4] * y + m[5]) / z - ky
                val i = y * en + x
                val tx = Math.rint(sx)
                val ty = Math.rint(sy)
                if (abs(sx - tx) < 1e-3 && abs(sy - ty) < 1e-3) {  // döndürme yoksa piksel aynen alınır
                    val v = p[ty.toInt().coerceIn(0, kh - 1) * kw + tx.toInt().coerceIn(0, kw - 1)]
                    c.r[i] = (v shr 16 and 255) * PAY8
                    c.g[i] = (v shr 8 and 255) * PAY8
                    c.b[i] = (v and 255) * PAY8
                    continue
                }
                val ux = floor(sx).toInt()
                val uy = floor(sy).toInt()
                kubik((sx - ux).toFloat(), ax)
                kubik((sy - uy).toFloat(), ay)
                var r = 0f
                var g = 0f
                var bl = 0f
                for (j in 0..3) {
                    val o = (uy + j - 1).coerceIn(0, kh - 1) * kw
                    for (q in 0..3) {
                        val v = p[o + (ux + q - 1).coerceIn(0, kw - 1)]
                        val w = ax[q] * ay[j]
                        r += w * (v shr 16 and 255)
                        g += w * (v shr 8 and 255)
                        bl += w * (v and 255)
                    }
                }
                c.r[i] = (r * PAY8).coerceIn(0f, 1f)
                c.g[i] = (g * PAY8).coerceIn(0f, 1f)
                c.b[i] = (bl * PAY8).coerceIn(0f, 1f)
            }
        }
        return c
    }

    private const val PAY8 = 1 / 255f

    // ---------- detay ----------

    private fun grenAzalt(c: Renk, en: Int, boy: Int, guc: Double, renk: Double, olcek: Double) {
        val y = parlaklikDuzlemi(c, en, boy)
        val eps = (0.12 * max(guc, renk)).pow(2)
        val r = (5 + 7 * renk) * olcek
        val cr = Duzlem(en, boy, FloatArray(en * boy) { (c.r[it] - y.v[it]) * 0.713f + 0.5f }).duzle(r, eps)
        val cb = Duzlem(en, boy, FloatArray(en * boy) { (c.b[it] - y.v[it]) * 0.564f + 0.5f }).duzle(r, eps)
        val y2 = if (guc != 0.0) y.duzle(2 * olcek, (0.08 * guc).pow(2)) else y
        for (i in y.v.indices) {
            val k = cr.v[i] - 0.5f
            val m = cb.v[i] - 0.5f
            c.r[i] = y2.v[i] + 1.403f * k
            c.g[i] = y2.v[i] - 0.714f * k - 0.344f * m
            c.b[i] = y2.v[i] + 1.773f * m
        }
    }

    /** Ten rengindeki yerlerin parlaklık pürüzünü giderir; göz, saç ve kenarlar kalır. */
    private fun cilt(c: Renk, en: Int, boy: Int, guc: Double, olcek: Double) {
        val y = parlaklikDuzlemi(c, en, boy)
        val ten = Duzlem(en, boy, FloatArray(en * boy) {
            val kr = ((c.r[it] - y.v[it]) * 0.713f + 0.5f - 0.60f) / 0.06f
            val kb = ((c.b[it] - y.v[it]) * 0.564f + 0.5f - 0.42f) / 0.06f
            (1.6f - sqrt(kr * kr + kb * kb)).coerceIn(0f, 1f) * (y.v[it] * 6 - 0.6f).coerceIn(0f, 1f)
        }).gauss(max(0.5, 2 * olcek))
        val duz = y.duzle(7 * olcek, 0.004)
        val k = (0.85 * guc).toFloat()
        for (i in y.v.indices) {
            val f = ten.v[i] * (duz.v[i] - y.v[i]) * k
            c.r[i] = (c.r[i] + f).coerceIn(0f, 1f)
            c.g[i] = (c.g[i] + f).coerceIn(0f, 1f)
            c.b[i] = (c.b[i] + f).coerceIn(0f, 1f)
        }
    }

    /** Parlak yerlerin ışığı çevresine yumuşakça taşar. */
    private fun parilti(c: Renk, en: Int, boy: Int, guc: Double, olcek: Double) {
        val y = parlaklikDuzlemi(c, en, boy)
        val s = kucukKat(4 * olcek)
        val k = (0.8 * guc).toFloat()
        for (kanal in listOf(c.r, c.g, c.b)) {
            val hale = Duzlem(en, boy, FloatArray(en * boy) { kanal[it] * (y.v[it] * 2 - 0.8f).coerceIn(0f, 1f) })
                .kucult((en + s - 1) / s, (boy + s - 1) / s).gauss(max(0.3, 18 * olcek / s)).buyut(en, boy)
            for (i in kanal.indices) kanal[i] = 1 - (1 - kanal[i].coerceIn(0f, 1f)) * (1 - k * hale.v[i].coerceIn(0f, 1f))
        }
    }

    /** Keskinleştirme düz yerdeki greni büyütmesin: kenarda 1, düz yerde 0. */
    private fun kenarAgirligi(y: Duzlem, guc: Double, olcek: Double): Duzlem {
        val e = y.gauss(max(0.5, olcek)).kenar()
        val yarim = (0.015 * guc).toFloat()
        val k = (olcek / 8).toFloat()
        for (i in e.v.indices) {
            val s = ((e.v[i] * k - yarim) / yarim).coerceIn(0f, 1f)
            e.v[i] = s * s * (3 - 2 * s)
        }
        return e
    }

    /** Netlik dışı bulanıklık: ışık noktaları yuvarlak büyür. Net yerin rengi bulanığa taşmaz. */
    private fun mercekBulanikligi(c: Renk, en: Int, boy: Int, alan: FloatArray, guc: Float, olcek: Double) {
        val t = FloatArray(alan.size) { alan[it] * guc * 3 }
        val cok = t.max()
        val isik = listOf(c.r, c.g, c.b).map { k -> FloatArray(k.size).also { y -> paralel(boy) { a, b -> for (i in a * en until b * en) y[i] = k[i].coerceIn(0f, 1f).pow(2.2f) } } }
        for ((i, r) in listOf(6, 12, 24).withIndex()) {  // üç yarıçap, aradakiler karışım
            if (cok <= i) break
            val s = kucukKat(r * olcek / 6)
            val g = FloatArray(t.size) { max((t[it] - i).coerceIn(0f, 1f), 0.004f) }
            val k = max(1.0, r * olcek / s)
            fun yay(v: FloatArray) = Duzlem(en, boy, v).let { if (s == 1) it else it.kucult((en + s - 1) / s, (boy + s - 1) / s) }.daire(k).buyut(en, boy).v
            val agir = yay(g)
            for ((kanal, hedef) in listOf(c.r, c.g, c.b).withIndex()) {
                val y = yay(FloatArray(g.size) { isik[kanal][it] * g[it] })
                paralel(boy) { a, b ->
                    for (j in a * en until b * en) {
                        val u = (t[j] - i).coerceIn(0f, 1f)
                        if (u > 0) hedef[j] += ((max(y[j], 0f) / max(agir[j], 1e-3f)).pow(1 / 2.2f) - hedef[j]) * u
                    }
                }
            }
        }
    }

    // ---------- ton ve renk ----------

    /** Noktalardan geçen, aralarda taşma yapmayan kübik eğri (monoton Hermite). */
    fun egriDeger(n: List<Pair<Double, Double>>, x: Double): Double {
        val t0 = x.coerceIn(n.first().first, n.last().first)
        val i = (n.indexOfLast { it.first <= t0 }).coerceIn(0, n.size - 2)
        fun egim(j: Int) = (n[j + 1].second - n[j].second) / (n[j + 1].first - n[j].first)
        fun turev(j: Int): Double {
            if (j == 0) return egim(0)
            if (j == n.size - 1) return egim(n.size - 2)
            val a = egim(j - 1)
            val b = egim(j)
            return if (a * b > 0) 2 * a * b / (a + b) else 0.0  // yön değişen noktada eğim 0: tepe noktayı aşmaz
        }
        val h = n[i + 1].first - n[i].first
        val t = (t0 - n[i].first) / h
        return n[i].second * (1 + 2 * t) * (1 - t) * (1 - t) + h * turev(i) * t * (1 - t) * (1 - t) +
            n[i + 1].second * t * t * (3 - 2 * t) + h * turev(i + 1) * t * t * (t - 1)
    }

    private var tonOnbellek: Pair<List<Any>, Array<FloatArray>>? = null

    /** 0..2 aralığını 0..1'e eşleyen kırmızı, yeşil ve mavi tabloları; hiçbir şey değişmiyorsa null. */
    private fun tonTablolari(p: Ayar): Array<FloatArray>? {
        val beyaz = p["beyaz"] / 100
        val siyah = p["siyah"] / 100
        val kontrast = p["kontrast"] / 100
        if (beyaz == 0.0 && siyah == 0.0 && kontrast == 0.0 && p.egri.values.all(Ayar::duzMu)) return null
        val anahtar = listOf(beyaz, siyah, kontrast, p.egri)
        synchronized(this) { tonOnbellek?.let { if (it.first == anahtar) return it.second } }
        val ortak = DoubleArray(65536) {
            var x = it * 2.0 / 65535
            x *= 1 + 0.25 * beyaz * min(x, 1.5)
            x += 0.15 * siyah * (1 - x).coerceIn(0.0, 1.0).pow(3)
            val t = x.coerceIn(0.0, 1.0)
            x = (x + kontrast * 1.8 * (t - 0.5) * t * (1 - t)).coerceIn(0.0, 1.0)
            egriUygula(p.egri.getValue("rgb"), x)
        }
        val tablolar = Array(3) { k ->
            val e = p.egri.getValue(Ayar.KANALLAR[k + 1])
            FloatArray(65536) { egriUygula(e, ortak[it]).toFloat() }
        }
        synchronized(this) { tonOnbellek = anahtar to tablolar }
        return tablolar
    }

    private fun egriUygula(e: List<Pair<Double, Double>>, x: Double) = if (Ayar.duzMu(e)) x else egriDeger(e, x).coerceIn(0.0, 1.0)

    /** Renk tonuna göre 0..360 arası HSL miktarı; nötrse null. */
    private fun renkTablosu(p: Ayar, tur: String): FloatArray? {
        val v = Katalog.renkler.indices.map { p["hsl_$tur$it"] / 100 }
        if (v.all { it == 0.0 }) return null
        val aci = Katalog.renkler.map { it.second } + 360.0
        return FloatArray(361) { a ->
            val i = (aci.indexOfLast { it <= a }).coerceAtMost(v.size - 1)
            (v[i] + (v[(i + 1) % v.size] - v[i]) * (a - aci[i]) / (aci[i + 1] - aci[i])).toFloat()
        }
    }

    /** Maskedeki renk çemberleri: parlaklığa göre eklenecek kırmızı, yeşil, mavi. */
    private fun boyaTablolari(ayar: Map<String, Double>): Array<Tablo>? {
        if (BOLGELER.none { (ayar["rb_${it}_d"] ?: 0.0) != 0.0 }) return null
        return bolgeTablolari(Ayar.BOS.ile(ayar.filterKeys { it.startsWith("rb_") }))
    }

    /** Renklendirme yalnız parlaklığa bağlıdır: [eklenecek kırmızı, yeşil, mavi, çarpan]. */
    private fun bolgeTablolari(p: Ayar): Array<Tablo>? {
        if (BOLGELER.none { p["rb_${it}_d"] != 0.0 || p["rb_${it}_p"] != 0.0 }) return null
        val us = 2.0.pow(-p["rb_denge"] / 100)  // artı: daha çok yer parlak sayılır
        fun agirlik(l0: Double) = l0.pow(us).let { l -> doubleArrayOf((1 - l) * (1 - l), 4 * l * (1 - l), l * l, 1.0) }
        val renkler = BOLGELER.map { b ->
            val c = floatArrayOf(p["rb_${b}_t"].toFloat() % 360, 1f, 1f)
            rgbYap(c)
            val l = parlaklik(c[0], c[1], c[2])
            DoubleArray(3) { (c[it] - l) * 0.3 * p["rb_${b}_d"] / 100 }
        }
        val isik = BOLGELER.map { p["rb_${it}_p"] / 100 * if (it == "orta") 0.33 else 0.6 }
        return Array(4) { k ->
            Tablo(0.0, 1.0) { l ->
                val a = agirlik(l)
                if (k == 3) 2.0.pow(a.indices.sumOf { a[it] * isik[it] }) else a.indices.sumOf { a[it] * renkler[it][k] }
            }
        }
    }

    // ---------- gren ----------

    private class Desen {
        private val v = java.util.Random(1).let { r -> FloatArray(N * N) { r.nextGaussian().toFloat() } }

        operator fun invoke(x: Float, y: Float): Float {
            val ux = floor(x)
            val uy = floor(y)
            val fx = x - ux
            val fy = y - uy
            val x0 = ux.toInt() and N - 1
            val y0 = (uy.toInt() and N - 1) * N
            val x1 = x0 + 1 and N - 1
            val y1 = y0 + N and N * N - 1
            val a = v[y0 + x0] + (v[y0 + x1] - v[y0 + x0]) * fx
            return a + (v[y1 + x0] + (v[y1 + x1] - v[y1 + x0]) * fx - a) * fy
        }

        private companion object {
            const val N = 1024
        }
    }

    private val grenDeseni by lazy { Desen() }

    // ---------- otomatik ----------

    /** Parlaklık dağılımına göre Işık ayarları. Yalnız kaynağa bakar: art arda basınca aynı sonucu verir. */
    fun otomatikIsik(kaynak: Kaynak, kirp: Kirp): Map<String, Double> {
        val c = isle(kaynak, Ayar.BOS.ile(kirp))
        val y = FloatArray(c.size) { parlaklik((c[it] shr 16 and 255) * PAY8, (c[it] shr 8 and 255) * PAY8, (c[it] and 255) * PAY8) }
        y.sort()
        fun yuzde(q: Double): Double {
            val k = q / 100 * (y.size - 1)
            val i = k.toInt()
            return y[i] + (y[min(i + 1, y.size - 1)] - y[i]) * (k - i)
        }
        var (koyu, p10, orta, p90, acik) = listOf(0.5, 10.0, 50.0, 90.0, 99.5).map(::yuzde)
        if (acik - koyu < 0.02) return Katalog.gruplar.getValue("isik").associate { it.ad to 0.0 }  // düz renk
        var ev = (0.6 * 2.2 * log2(0.46 / max(orta, 0.05))).coerceIn(-1.5, 2.0)  // tam düzeltme gece fotoğrafını gündüze çevirirdi
        if (ev > 0) ev = min(ev, max(0.0, 2.2 * log2(1.12 / max(acik, 0.05))))  // parlak yerler patlamasın
        val kat = 2.0.pow(ev / 2.2)
        koyu *= kat
        p10 *= kat
        p90 *= kat
        acik *= kat
        fun sinirla(v: Double, az: Double, cok: Double) = Math.rint(v.coerceIn(az, cok)) + 0.0
        return mapOf(
            "pozlama" to Math.rint(ev / 0.05) * 0.05, "kontrast" to sinirla((0.55 - (p90 - p10)) * 60, 0.0, 25.0),
            "parlak" to sinirla((0.8 - p90) * 250, -60.0, 0.0), "golge" to sinirla((0.2 - p10) * 250, 0.0, 50.0),
            "beyaz" to sinirla((0.97 / acik - 1) * 400, -20.0, 40.0), "siyah" to sinirla((0.02 - koyu) / 0.15 * 100, -50.0, 0.0),
        )
    }

    /** Parmağın çizdiği yeri kapatan yeni leke; dokunun yeri önizlemede bir kez seçilir. */
    fun lekeSil(asil: Kaynak, p: Ayar, n: List<Nokta>, r: Double) = Lekesiz.yeni(Mercek.duzelt(asil, p), p.lekeler, n, r)

    /** Maske grubunun yeri, bütün çıktıda 0..1. Ekrandaki kırmızı gösterim için. */
    fun maskeYeri(asil: Kaynak, p: Ayar, g: List<Maske>): FloatArray {
        val k = Lekesiz.yap(Mercek.duzelt(asil, p), p.lekeler)
        val d = donusum(k.en, k.boy, p.kirp)
        return Ciz.grup(g, d.M, d.en, d.boy, k.en, k.boy, al(k, d.M, d.en, d.boy))
    }

    // ---------- beyaz ayarı ----------

    /** Kaynaktaki bir yerin (x, y; uzun kenara bölünmüş) ortalama rengi, 0..1; fotoğrafın dışıysa null. */
    fun renkAl(asil: Kaynak, p: Ayar, x: Double, y: Double): List<Double>? {
        val k = Lekesiz.yap(Mercek.duzelt(asil, p), p.lekeler)
        val L = max(k.en, k.boy)
        val px = floor(x * L).toInt()
        val py = floor(y * L).toInt()
        if (px !in 0 until k.en || py !in 0 until k.boy) return null
        val x0 = max(0, px - 2)
        val y0 = max(0, py - 2)
        val w = min(k.en, px + 3) - x0
        val h = min(k.boy, py + 3) - y0
        val c = IntArray(w * h).also { k.oku(x0, y0, w, h, it) }
        return listOf(16, 8, 0).map { kanal -> c.sumOf { it shr kanal and 255 } / (255.0 * c.size) }
    }

    /** Dokunulan yerin rengini (renkAl) nötr gri yapan sıcaklık ve ton; çok koyu ya da patlamışsa null. */
    fun beyazAyari(renk: List<Double>): Map<String, Double>? {
        val (r, g, b) = renk
        if (renk.min() < 0.04 || renk.max() > 0.985) return null
        return beyaz(log2(b / r) / 0.7, log2(g / sqrt(r * b)) / 0.25)
    }

    private fun beyaz(s: Double, t: Double) = mapOf("sicaklik" to s, "ton" to t).mapValues { Math.rint(it.value.coerceIn(-1.0, 1.0) * 100) + 0.0 }

    /** Işığın rengini fotoğrafın bütününden kestirip gideren sıcaklık ve ton; renk yoksa ya da ışık okunmuyorsa null. */
    fun otomatikBeyaz(kaynak: Kaynak, p: Ayar): Map<String, Double>? {
        val q = Ayar.BOS.ile(p.kirp).ile(listOf("bozulma", "sac_k", "sac_m").associateWith { p[it] })
        val d = donusum(kaynak.en, kaynak.boy, p.kirp)
        val piksel = isle(kaynak, q)
        val k = min(1.0, 500.0 / max(d.en, d.boy))
        val en = max(1, Math.rint(d.en * k).toInt())
        val boy = max(1, Math.rint(d.boy * k).toInt())
        val c = listOf(16, 8, 0).map { s -> Duzlem(d.en, d.boy, FloatArray(piksel.size) { (piksel[it] shr s and 255) * PAY8 }).kucult(en, boy) }
        val n = en * boy
        fun uc(i: Int, cok: Boolean) = if (cok) max(c[0].v[i], max(c[1].v[i], c[2].v[i])) else min(c[0].v[i], min(c[1].v[i], c[2].v[i]))
        if ((0 until n).count { uc(it, true) - uc(it, false) < 0.01f } > 0.95 * n) return null  // siyah beyaz
        val dolu = (0 until n).filter { uc(it, true) < 0.98f && uc(it, false) > 0.03f }  // patlamış ve kararmış yer ışığın rengini göstermez
        if (dolu.size < 0.05 * n) return null
        fun ortadan(v: List<Double>) = v.average().let { o -> v.map { it - o } }
        fun kestir(k: List<Duzlem>, yer: List<Int>) = ortadan(k.map { z -> log2(yer.sumOf { z.v[it].toDouble().pow(6) } / yer.size) / 6 })
        val kestirim = mutableListOf(kestir(c, dolu))
        // Kenarlar: tek renk büyük bir yüzey (çim, gök) ışığın rengi sanılmasın
        val ic = Duzlem(en, boy).also { z -> dolu.forEach { z.v[it] = 1f } }.uc(2, false).v.let { v -> v.indices.filter { v[it] > 0 } }
        val kenar = c.map { it.gauss(1.0).kenar() }
        if (ic.isNotEmpty() && ic.any { i -> kenar.any { it.v[i] > 0.01f } }) kestirim += kestir(kenar, ic)
        var isik = List(3) { i -> kestirim.sumOf { it[i] } / kestirim.size }
        val renk = dolu.map { i -> DoubleArray(3) { log2(c[it].v[i].toDouble()) } }
        for (tur in 0 until 8) {  // bulunan ışıkta griye yakın duran yerlerle inceltilir
            var toplam = 0.0
            val gri = DoubleArray(3)
            for (r in renk) {
                val f = DoubleArray(3) { r[it] - isik[it] }
                val o = f.average()
                val a = Math.exp(-f.sumOf { (it - o) * (it - o) } / 0.02)
                toplam += a
                for (i in 0..2) gri[i] += r[i] * a
            }
            if (toplam / renk.size < 0.02) break
            isik = ortadan(gri.map { it / toplam })
        }
        val (r, g, b) = isik.map { it * 0.8 }  // tam düzeltme akşam ışığını da silerdi
        fun kis(v: Double, az: Double) = az * kotlin.math.tanh(v / az)  // büyük sapma çoğu zaman ışık değil konunun rengidir
        return beyaz(kis((b - r) / 0.7, 0.6), kis((g - (r + b) / 2) / 0.25, 0.4))
    }
}
