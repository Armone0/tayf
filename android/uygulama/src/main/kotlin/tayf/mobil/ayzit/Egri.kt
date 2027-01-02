// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import tayf.cekirdek.Isle
import tayf.mobil.ortak.T
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp
import kotlin.math.abs
import kotlin.math.hypot

/** Ton eğrisi: boş yere dokununca nokta eklenir, noktaya iki kez dokununca ya da dışarı sürükleyince silinir. */
@SuppressLint("ViewConstructor")
class Egri(baglam: Context, private val renk: Int, private val dagilim: () -> IntArray?, private val degisti: (List<Pair<Double, Double>>, Boolean) -> Unit) : View(baglam) {
    var noktalar = listOf(0.0 to 0.0, 1.0 to 1.0)
        set(v) {
            field = v
            invalidate()
        }
    private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)
    private var tutulan = -1
    private var sonBasma = 0L
    private var sonNokta = -1
    private var kaydi = false
    private var silinen: Pair<Double, Double>? = null

    init {
        contentDescription = c("Ton eğrisi")
    }

    private val pay get() = dp(12f)
    private fun ex(v: Double) = pay + v.toFloat() * (width - 2 * pay)
    private fun ey(v: Double) = height - pay - v.toFloat() * (height - 2 * pay)

    override fun onDraw(k: Canvas) {
        kalem.style = Paint.Style.FILL
        kalem.color = T.CUKUR
        k.drawRoundRect(ex(0.0), ey(1.0), ex(1.0), ey(0.0), dp(6f), dp(6f), kalem)
        dagilim()?.let { histogramCiz(k, it, ex(0.0), ey(1.0), ex(1.0), ey(0.0), kalem, 70) }
        kalem.style = Paint.Style.STROKE
        kalem.strokeWidth = dp(1f)
        kalem.color = T.CIZGI
        for (i in 1..3) {
            k.drawLine(ex(i / 4.0), ey(0.0), ex(i / 4.0), ey(1.0), kalem)
            k.drawLine(ex(0.0), ey(i / 4.0), ex(1.0), ey(i / 4.0), kalem)
        }
        k.drawLine(ex(0.0), ey(0.0), ex(1.0), ey(1.0), kalem)
        kalem.strokeWidth = dp(2.2f)
        kalem.color = renk
        k.drawPath(Path().apply {
            for (i in 0..96) {
                val x = i / 96.0
                val y = Isle.egriDeger(noktalar, x).coerceIn(0.0, 1.0)
                if (i == 0) moveTo(ex(x), ey(y)) else lineTo(ex(x), ey(y))
            }
        }, kalem)
        kalem.style = Paint.Style.FILL
        noktalar.forEachIndexed { i, (x, y) ->
            kalem.color = T.PANEL
            k.drawCircle(ex(x), ey(y), dp(if (i == tutulan) 10f else 7.5f), kalem)
            kalem.color = renk
            k.drawCircle(ex(x), ey(y), dp(if (i == tutulan) 8f else 5.5f), kalem)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        val x = ((e.x - pay) / (width - 2 * pay)).toDouble()
        val y = ((height - pay - e.y) / (height - 2 * pay)).toDouble()
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                parent.requestDisallowInterceptTouchEvent(true)
                silinen = null
                kaydi = false
                tutulan = noktalar.indices.minByOrNull { uzak(it, e) }!!.takeIf { uzak(it, e) < dp(28f) } ?: -1
                if (tutulan >= 0 && tutulan == sonNokta && e.eventTime - sonBasma < 300) {  // iki kez dokunma
                    if (tutulan in 1 until noktalar.size - 1) noktalar = noktalar.filterIndexed { i, _ -> i != tutulan }
                    tutulan = -1
                    sonNokta = -1
                    degisti(noktalar, false)
                    return true
                }
                if (tutulan < 0) {
                    val u = x.coerceIn(0.0, 1.0)
                    if (noktalar.size >= 12 || noktalar.any { abs(it.first - u) < ARA }) return true
                    val yeni = u to Isle.egriDeger(noktalar, u).coerceIn(0.0, 1.0)
                    noktalar = (noktalar + yeni).sortedBy { it.first }
                    tutulan = noktalar.indexOf(yeni)
                    performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
                    kaydi = true
                }
                sonBasma = e.eventTime
                sonNokta = tutulan
                invalidate()
            }
            MotionEvent.ACTION_MOVE -> if (tutulan >= 0) {
                val ara = tutulan in 1 until noktalar.size - 1
                if (ara && (y < -0.18 || y > 1.18)) {
                    noktalar = noktalar.filterIndexed { i, _ -> i != tutulan }
                    tutulan = -1
                    performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)
                    degisti(noktalar, false)
                    return true
                }
                if (!kaydi && uzak(tutulan, e) < dp(6f)) return true
                kaydi = true
                val az = if (tutulan == 0) 0.0 else noktalar[tutulan - 1].first + ARA
                val cok = if (tutulan == noktalar.size - 1) 1.0 else noktalar[tutulan + 1].first - ARA
                val yeni = Math.round(maxOf(az, minOf(cok, x)) * 1e4) / 1e4 to y.coerceIn(0.0, 1.0)
                noktalar = noktalar.mapIndexed { i, n -> if (i == tutulan) yeni else n }
                degisti(noktalar, true)
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> if (tutulan >= 0) {
                tutulan = -1
                invalidate()
                if (kaydi) degisti(noktalar, false)
            }
        }
        return true
    }

    private fun uzak(i: Int, e: MotionEvent) = hypot(e.x - ex(noktalar[i].first), e.y - ey(noktalar[i].second))

    private companion object {
        const val ARA = 0.03
    }
}

/** Renk çemberi: açı renk, merkeze uzaklık miktar. */
@SuppressLint("ViewConstructor")
class Teker(baglam: Context, private val degisti: (aci: Double, miktar: Double, suruyor: Boolean) -> Unit) : View(baglam) {
    private var aci = 0.0
    private var miktar = 0.0
    private val kalem = Paint(Paint.ANTI_ALIAS_FLAG)
    private val daire = Paint(Paint.ANTI_ALIAS_FLAG)
    private val orta = Paint(Paint.ANTI_ALIAS_FLAG)

    init {
        contentDescription = c("Renklendirme")
    }

    fun goster(a: Double, m: Double) {
        aci = a
        miktar = m
        invalidate()
    }

    private val yari get() = minOf(width, height) / 2f - dp(10f)

    override fun onSizeChanged(w: Int, h: Int, ew: Int, eh: Int) {
        val r = IntArray(13) { android.graphics.Color.HSVToColor(floatArrayOf((it * 30 % 360).toFloat(), 0.8f, 0.85f)) }
        daire.shader = android.graphics.SweepGradient(w / 2f, h / 2f, r, null)
        orta.shader = android.graphics.RadialGradient(w / 2f, h / 2f, maxOf(1f, yari), intArrayOf(0xFF808080.toInt(), 0x00808080), null, android.graphics.Shader.TileMode.CLAMP)
    }

    override fun onDraw(k: Canvas) {
        val x = width / 2f
        val y = height / 2f
        k.drawCircle(x, y, yari, daire)
        k.drawCircle(x, y, yari, orta)
        val a = Math.toRadians(aci)
        val px = x + (Math.cos(a) * miktar / 100).toFloat() * yari
        val py = y + (Math.sin(a) * miktar / 100).toFloat() * yari
        kalem.color = 0x80000000.toInt()
        k.drawCircle(px, py, dp(10f), kalem)
        kalem.color = -1
        k.drawCircle(px, py, dp(8f), kalem)
        kalem.color = android.graphics.Color.HSVToColor(floatArrayOf(aci.toFloat() % 360, (miktar / 100).toFloat(), 0.9f))
        k.drawCircle(px, py, dp(5.5f), kalem)
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        parent.requestDisallowInterceptTouchEvent(true)
        val dx = e.x - width / 2f
        val dy = e.y - height / 2f
        val u = hypot(dx, dy) / yari
        miktar = Math.round(u.coerceAtMost(1f) * 100).toDouble().let { if (it < 4) 0.0 else it }  // ortaya yaklaşınca sıfıra oturur
        if (u > 0.02f) aci = Math.round((Math.toDegrees(Math.atan2(dy.toDouble(), dx.toDouble())) + 360) % 360).toDouble()
        invalidate()
        degisti(aci, miktar, e.actionMasked != MotionEvent.ACTION_UP && e.actionMasked != MotionEvent.ACTION_CANCEL)
        return true
    }
}

/** d: 3 x 128 sayı (kırmızı, yeşil, mavi). Üst üste gelen renkler masaüstündeki gibi açılır. */
fun histogramCiz(k: Canvas, d: IntArray, x0: Float, y0: Float, x1: Float, y1: Float, kalem: Paint, saydam: Int = 255) {
    val n = d.size / 3
    val cok = d.sorted()[(d.size * 0.985).toInt()].coerceAtLeast(1).toFloat()  // tek bir sivri uç ötekileri ezmesin
    val en = (x1 - x0) / n
    fun boy(kanal: Int, i: Int) = minOf(1f, d[kanal * n + i] / cok) * (y1 - y0)
    kalem.style = Paint.Style.FILL
    for (i in 0 until n) {
        val sira = (0..2).sortedBy { boy(it, i) }
        var alt = 0f
        var maske = 7
        for (kanal in sira) {
            val h = boy(kanal, i)
            kalem.color = (RENKLER[maske] and 0xFFFFFF) or (saydam shl 24)
            if (h > alt) k.drawRect(x0 + i * en, y1 - h, x0 + (i + 1) * en + 0.5f, y1 - alt, kalem)
            alt = maxOf(alt, h)
            maske = maske and (1 shl kanal).inv()
        }
    }
}

// Bit: 1 kırmızı, 2 yeşil, 4 mavi
private val RENKLER = intArrayOf(0, 0xC8504F, 0x4FA860, 0xC9B860, 0x5078C8, 0xB46AB4, 0x62B9BE, 0xD8D8D8)
