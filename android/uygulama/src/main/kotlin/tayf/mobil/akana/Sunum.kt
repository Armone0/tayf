// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.annotation.SuppressLint
import android.app.Activity
import android.app.Dialog
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.SystemClock
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.Kutu
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.cerceveIci
import tayf.cekirdek.tahta.kapsam
import tayf.cekirdek.tahta.siraliCerceveler
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dp
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/** Çerçeveleri sırayla tam ekran gösterir; parmak iz bırakıp kaybolan lazer kalem olur. Karşılığı masaüstündeki tahtasunum.py. */
class Sunum(a: Activity, b: Belge, ilk: Int? = null) {
    class Slayt(val ogeler: List<Oge>, val alan: Kutu)

    private val slaytlar: List<Slayt>
    val gorunum: Ekran
    private val d = Dialog(a, android.R.style.Theme_Black_NoTitleBar_Fullscreen)

    init {
        val L = b.siraliCerceveler()
        slaytlar = if (L.isEmpty()) listOf(Slayt(b.ogeler, kapsam(b.ogeler)!!.let { Kutu(it.x0 - PAY, it.y0 - PAY, it.x1 + PAY, it.y1 + PAY) }))
        else L.map { Slayt(b.cerceveIci(it), Kutu(it.x, it.y, it.x + it.w, it.y + it.h)) }
        gorunum = Ekran(a, slaytlar, b.zemin, L.indexOfFirst { it.id == ilk }.coerceAtLeast(0))
        d.setContentView(gorunum, ViewGroup.LayoutParams(-1, -1))
        d.window!!.run {
            addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            setLayout(-1, -1)
            attributes = attributes.apply { layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES }
        }
    }

    fun ac() {
        d.show()
        val w = d.window!!
        if (android.os.Build.VERSION.SDK_INT >= 30) w.insetsController?.run {
            hide(WindowInsets.Type.systemBars())
            systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        } else @Suppress("DEPRECATION") {
            w.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_LAYOUT_STABLE
        }
    }

    @SuppressLint("ViewConstructor")
    class Ekran(a: Activity, private val slaytlar: List<Slayt>, private val zemin: String, ilk: Int) : View(a) {
        var no = ilk
            private set

        private class Iz(val x: Float, val y: Float, val an: Long, val bagli: Boolean)

        private val iz = ArrayList<Iz>()
        private var resim: Bitmap? = null
        private var resimNo = -1
        private var basX = 0f
        private var basY = 0f
        private var oynadi = false
        private var bilgiSonu = SystemClock.uptimeMillis() + 5000
        private var ipucu = true
        private val esik = ViewConfiguration.get(a).scaledTouchSlop
        private val firca = Paint(Paint.ANTI_ALIAS_FLAG)

        fun git(yeni: Int) {
            val n = yeni.coerceIn(slaytlar.indices)
            ipucu = false
            if (n != no) iz.clear()
            no = n
            bilgiSonu = SystemClock.uptimeMillis() + 1500
            contentDescription = "${n + 1} / ${slaytlar.size}"
            invalidate()
        }

        private fun sayfa(): Bitmap {
            val eski = resim
            if (eski != null && resimNo == no && eski.width == width && eski.height == height) return eski
            val r = eski?.takeIf { it.width == width && it.height == height } ?: Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
            r.eraseColor(ARKA)
            val s = slaytlar[no]
            val k = Canvas(r)
            val n = min(width / max(s.alan.x1 - s.alan.x0, 1.0), height / max(s.alan.y1 - s.alan.y0, 1.0)).toFloat()
            k.translate(width / 2f, height / 2f)
            k.scale(n, n)
            k.translate(-s.alan.orta.x.toFloat(), -s.alan.orta.y.toFloat())
            k.clipRect(s.alan.x0.toFloat(), s.alan.y0.toFloat(), s.alan.x1.toFloat(), s.alan.y1.toFloat())
            k.drawColor(Color.parseColor(zemin))
            val cizer = Cizer(Resimler::simdi)
            for (o in s.ogeler) cizer.ciz(k, o)
            resim = r
            resimNo = no
            return r
        }

        override fun onDraw(k: Canvas) {
            if (width == 0) return
            k.drawBitmap(sayfa(), 0f, 0f, null)
            val simdi = SystemClock.uptimeMillis()
            iz.removeAll { simdi - it.an > OMUR }
            for ((kalinlik, saydam, uc) in listOf(Triple(14f, 45, Paint.Cap.BUTT), Triple(5f, 600, Paint.Cap.ROUND))) for ((a, b) in iz.zipWithNext()) if (b.bagli) {  // hale, üstünde çizgi
                val n = 1 - (simdi - b.an).toFloat() / OMUR  // eski yerler hem incelir hem solar
                firca.reset()
                firca.isAntiAlias = true
                firca.color = LAZER and 0xFFFFFF or (min(255, (saydam * n).toInt()) shl 24)
                firca.strokeWidth = dp(max(1f, kalinlik * n))
                firca.strokeCap = uc
                k.drawLine(a.x, a.y, b.x, b.y, firca)
            }
            if (simdi < bilgiSonu) {
                firca.reset()
                firca.isAntiAlias = true
                firca.textSize = dp(13f)
                val L = listOfNotNull("${no + 1} / ${slaytlar.size}", if (ipucu) c("Dokun: sonraki, sola dokun: önceki") else null, if (ipucu) c("Parmağını sürükle: lazer, geri: çık") else null)
                val en = L.maxOf { firca.measureText(it) } + dp(32f)
                val boy = L.size * dp(20f) + dp(14f)
                val ust = height - boy - dp(36f)
                firca.color = 0xAA000000.toInt()
                k.drawRoundRect((width - en) / 2, ust, (width + en) / 2, ust + boy, dp(17f), dp(17f), firca)
                firca.color = Color.WHITE
                firca.textAlign = Paint.Align.CENTER
                L.forEachIndexed { i, s -> k.drawText(s, width / 2f, ust + dp(21f) + i * dp(20f), firca) }
                if (iz.isEmpty()) postInvalidateDelayed(bilgiSonu - simdi + 1)
            }
            if (iz.isNotEmpty()) postInvalidateOnAnimation()
        }

        @SuppressLint("ClickableViewAccessibility")  // dokunmak performClick'i çağırır
        override fun onTouchEvent(e: MotionEvent): Boolean {
            val an = SystemClock.uptimeMillis()
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    basX = e.x
                    basY = e.y
                    oynadi = false
                }
                MotionEvent.ACTION_MOVE -> {
                    if (!oynadi && hypot(e.x - basX, e.y - basY) < esik) return true
                    if (!oynadi) iz += Iz(basX, basY, an, false)
                    oynadi = true
                    for (i in 0 until e.historySize) iz += Iz(e.getHistoricalX(i), e.getHistoricalY(i), an, true)
                    iz += Iz(e.x, e.y, an, true)
                    invalidate()
                }
                MotionEvent.ACTION_UP -> if (!oynadi) {
                    if (e.x < width / 3f) git(no - 1) else performClick()
                }
            }
            return true
        }

        override fun performClick(): Boolean {
            super.performClick()
            git(no + 1)
            return true
        }
    }

    private companion object {
        const val PAY = 24.0
        const val OMUR = 1100L  // lazer izinin ömrü
        val ARKA = Color.parseColor("#111214")
        val LAZER = Color.parseColor("#ff3b30")
    }
}
