// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.graphics.Canvas
import android.graphics.Path
import android.view.View
import tayf.cekirdek.Leke
import tayf.cekirdek.Nokta
import tayf.mobil.R
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Kaydirici
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bosluk
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.dugme
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import kotlin.math.hypot

/** Leke silme: dokunulan ya da boyanan yer, yakınındaki benzer dokuyla kapanır. */
internal class LekeBolumu(private val e: AyzitEkran) {
    private var boy = 25.0
    private var secili = -1

    fun arac(t: Tuval): Tuval.Arac = Arac(t)

    /** Fotoğrafın yerine toz arama görüntüsü: küçük lekeler siyah üstünde parlar. */
    var toz = false
        private set

    fun panel(): View = e.kaydirmali {
        val l = e.p.lekeler
        if (secili !in l.indices) secili = -1
        addView(Kaydirici(context, c("Boyut"), 1.0, 100.0, 1.0, 25.0) { v, _ -> boy = v }.apply { deger = boy }, yer(DOLU, SARMA))
        addView(e.yazi(
            when {
                secili >= 0 && l[secili].k != null -> c("Dolu yuvarlağı sürükleyince doku başka yerden alınır.")
                l.isNotEmpty() -> c("Lekeye dokun ya da üstünü boya. Silinen lekenin noktasına dokununca seçilir.")
                else -> c("Lekeye dokun ya da üstünü boya. Çevresindeki dokuyla kapanır.")
            }, 13.5f, T.YAZI2,
        ), yer(DOLU, SARMA).bosluk(dp(16), dp(4), dp(16), dp(8)))
        addView(e.dugmeler(*listOfNotNull(
            e.sec(c("Tozları göster"), toz, R.drawable.s_goz) {
                toz = !toz
                e.panelKur()
            },
            if (secili < 0) null else e.dugme(c("Geri getir"), false, R.drawable.s_sil) {
                val s = secili
                secili = -1
                e.degistir(e.p.lekelerle(e.p.lekeler.filterIndexed { i, _ -> i != s }), false)
                e.panelKur()
            },
        ).toTypedArray()))
    }

    private fun sec(i: Int) {
        secili = i
        e.panelKur()
    }

    private inner class Arac(t: Tuval) : Boyama(t, e::cevirici) {
        private var tasinan: Pair<Leke, Nokta>? = null
        private var dokunulan = -1
        private var x0 = 0f
        private var y0 = 0f

        override val yaricap get() = t.dp((4 + boy * 0.5).toFloat())
        override val izRengi = 0x90FFFFFF.toInt()

        private fun kaynagi(l: Leke) = l.k?.let { l.n[0].first + it.second to l.n[0].second + it.first }

        override fun bas(x: Float, y: Float): Boolean {
            val c = e.cevirici()
            x0 = x
            y0 = y
            fun uzak(n: Nokta) = c.ekrana(n).let { hypot(it.first - x, it.second - y) }
            val l = e.p.lekeler
            l.getOrNull(secili)?.let { s ->
                if (kaynagi(s)?.let { uzak(it) < t.dp(26f) } == true) {
                    tasinan = s to c.fotografa(x, y)
                    return true
                }
            }
            dokunulan = l.indices.filter { uzak(l[it].n[0]) < t.dp(18f) }.minByOrNull { uzak(l[it].n[0]) } ?: -1
            return super.bas(x, y)
        }

        private fun tasi(x: Float, y: Float): Leke {
            val (l, b) = tasinan!!
            val n = e.cevirici().fotografa(x, y)
            return l.copy(k = l.k!!.first + n.second - b.second to l.k!!.second + n.first - b.first)
        }

        private fun koy(l: Leke, suruyor: Boolean) = e.degistir(e.p.lekelerle(e.p.lekeler.mapIndexed { i, x -> if (i == secili) l else x }), suruyor)

        override fun surukle(x: Float, y: Float) {
            if (tasinan != null) return koy(tasi(x, y), true)
            if (hypot(x - x0, y - y0) > t.dp(8f)) dokunulan = -1
            super.surukle(x, y)
        }

        override fun birak(x: Float, y: Float, tamam: Boolean) {
            tasinan?.let {
                koy(if (tamam) tasi(x, y) else it.first, false)
                tasinan = null
                return
            }
            val d = dokunulan
            super.birak(x, y, tamam && d < 0)
            if (tamam && d >= 0) sec(if (d == secili) -1 else d)
        }

        override fun bitti(n: List<Nokta>, r: Double) = e.lekeBul(n, r.coerceIn(0.001, 0.2)) { l ->
            secili = e.p.lekeler.size
            e.degistir(e.p.lekelerle(e.p.lekeler + l), false)
            e.panelKur()
        }

        override fun ciz(k: Canvas) {
            val c = e.cevirici()
            e.p.lekeler.forEachIndexed { i, l ->
                val (x, y) = c.ekrana(l.n[0])
                if (i == secili) {
                    val r = (l.r / c.piksel).toFloat()
                    kaynagi(l)?.let { s ->
                        val (sx, sy) = c.ekrana(s)
                        k.iz(t, kalem, yol(listOf(x to y, sx to sy)), 1f)
                        k.iz(t, kalem, Path().apply { addCircle(sx, sy, r, Path.Direction.CW) })
                        k.tutamac(t, kalem, sx, sy, true)
                    }
                    k.iz(t, kalem, Path().apply { addCircle(x, y, r, Path.Direction.CW) })
                } else k.tutamac(t, kalem, x, y, false, 4f)
            }
            izCiz(k)
        }
    }
}
