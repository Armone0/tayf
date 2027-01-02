// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ayzit

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.os.Bundle
import android.view.GestureDetector
import android.view.Gravity
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import android.view.View
import tayf.cekirdek.Ayar
import tayf.mobil.R
import tayf.mobil.ortak.DOLU
import tayf.mobil.ortak.Depo
import tayf.mobil.ortak.Fotograf
import tayf.mobil.ortak.Is
import tayf.mobil.ortak.SARMA
import tayf.mobil.ortak.T
import tayf.mobil.ortak.bildir
import tayf.mobil.ortak.c
import tayf.mobil.ortak.dizi
import tayf.mobil.ortak.dp
import tayf.mobil.ortak.kokKur
import tayf.mobil.ortak.simgeDugme
import tayf.mobil.ortak.tekSatir
import tayf.mobil.ortak.yazi
import tayf.mobil.ortak.yer
import java.io.IOException
import java.util.concurrent.Executors
import kotlin.math.max
import kotlin.math.min

/** Yıldız, bayrak ve etiketin kısa yazısı. */
internal fun isaretYazisi(p: Ayar) = (if (p.bayrak > 0) "✓" else if (p.bayrak < 0) "✕" else "") + "★".repeat(p.yildiz)

/** İki fotoğraf üst üste (yatay ekranda yan yana); birini yakınlaştırınca öbürü de aynı yere yakınlaşır. */
class KarsilastirEkran : Activity() {
    private val is_ = Executors.newSingleThreadExecutor()
    private lateinit var depo: Depo
    private val resimler = arrayOfNulls<Bitmap>(2)
    private var isler = emptyList<Is>()
    private val bakis = Bakis()

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        depo = Depo(this)
        isler = intent.getStringArrayExtra(IDLER).orEmpty().mapNotNull { depo.oku(it) }.take(2)
        if (isler.size < 2) return finish()
        kur()
        isler.forEachIndexed { n, i ->
            is_.execute {
                val b = try {
                    Fotograf.isle(applicationContext, i, { _, _ -> 2400 })
                } catch (e: IOException) {
                    null
                } catch (e: SecurityException) {
                    null
                } catch (e: OutOfMemoryError) {
                    null
                }
                runOnUiThread {
                    resimler[n] = b
                    if (b == null) bildir(c("Fotoğraf açılamadı. Silinmiş, taşınmış ya da bozuk olabilir."))
                    bakis.yenile()
                }
            }
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        is_.shutdownNow()
    }

    override fun onConfigurationChanged(y: Configuration) {
        super.onConfigurationChanged(y)
        kur()
    }

    private fun kur() {
        bakis.gorunumler.clear()
        val yatik = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
        kokKur(dizi(true) {
            addView(dizi(false) {
                gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(4), dp(4), dp(10), dp(4))
                addView(simgeDugme(R.drawable.s_kapali, c("Kapat")) { finish() }.apply { scaleX = -1f })
                addView(yazi(c("Karşılaştır"), 17f, kalin = true), yer(0, SARMA, 1f))
            })
            addView(dizi(!yatik) {
                for (n in 0..1) {
                    if (n == 1) addView(View(context).apply { setBackgroundColor(T.CIZGI) }, if (yatik) yer(1, DOLU) else yer(DOLU, 1))
                    addView(bolme(n), if (yatik) yer(0, DOLU, 1f) else yer(DOLU, 0, 1f))
                }
            }, yer(DOLU, 0, 1f))
        }, T.CUBUK)
    }

    private fun bolme(n: Int) = dizi(true) {
        addView(Foto(context, bakis) { resimler[n] }.apply { contentDescription = isler[n].ad }, yer(DOLU, 0, 1f))
        addView(dizi(false) {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), 0, dp(4), 0)
            val isaret = yazi(isaretYazisi(isler[n].ayar), 14f, T.VURGU)
            addView(yazi(isler[n].ad, 13.5f, T.YAZI2).tekSatir(), yer(0, SARMA, 1f))
            addView(isaret)
            addView(simgeDugme(R.drawable.s_yildiz, c("İşaretle") + " ${n + 1}") {
                isaretSor(isler[n].ayar) { f ->
                    val i = isler[n].let { Is(it.id, it.uri, it.ad, it.zaman, f(it.ayar)) }
                    isler = isler.mapIndexed { m, x -> if (m == n) i else x }
                    isaret.text = isaretYazisi(i.ayar)
                    is_.execute {
                        try {
                            depo.yaz(i, i.zaman)
                        } catch (e: IOException) {
                            runOnUiThread { bildir(c("Düzenleme saklanamadı. Telefonda yer kalmamış olabilir.")) }
                        }
                    }
                }
            })
        }, yer(DOLU, dp(48)))
    }

    /** İki görünümün ortak yakınlığı ve baktığı yer (fotoğrafta 0..1). */
    private class Bakis {
        var kat = 1f
        var x = 0.5f
        var y = 0.5f
        val gorunumler = ArrayList<View>()
        fun yenile() = gorunumler.forEach { it.invalidate() }
    }

    @SuppressLint("ViewConstructor")
    private class Foto(c: Context, private val b: Bakis, private val resim: () -> Bitmap?) : View(c) {
        private val boya = Paint(Paint.FILTER_BITMAP_FLAG)
        private val yer = RectF()

        init {
            b.gorunumler += this
        }

        private fun yerlestir(): Boolean {
            val r = resim() ?: return false
            val pay = dp(8f)
            val k = min((width - 2 * pay) / r.width, (height - 2 * pay) / r.height) * b.kat
            val w = r.width * k
            val h = r.height * k
            fun kis(v: Float, boy: Float, ekran: Int) = if (boy <= ekran) 0.5f else v.coerceIn(ekran / 2f / boy, 1 - ekran / 2f / boy)
            val x = width / 2f - kis(b.x, w, width) * w
            val y = height / 2f - kis(b.y, h, height) * h
            yer.set(x, y, x + w, y + h)
            return true
        }

        override fun onDraw(k: Canvas) {
            k.drawColor(T.TUVAL)
            if (!yerlestir()) return
            k.clipRect(0, 0, width, height)
            k.drawBitmap(resim()!!, null, yer, boya)
        }

        private fun kaydir(dx: Float, dy: Float) {
            b.x = (b.x + dx / max(1f, yer.width())).coerceIn(0f, 1f)
            b.y = (b.y + dy / max(1f, yer.height())).coerceIn(0f, 1f)
            b.yenile()
        }

        /** Parmağın altındaki yer yerinde kalır. */
        private fun yaklas(k: Float, px: Float, py: Float) {
            val u = (px - yer.left) / max(1f, yer.width())
            val v = (py - yer.top) / max(1f, yer.height())
            val yeni = (b.kat * k).coerceIn(1f, 10f)
            val g = b.kat / yeni
            b.x = (u + ((width / 2f - px) / max(1f, yer.width())) * g).coerceIn(0f, 1f)
            b.y = (v + ((height / 2f - py) / max(1f, yer.height())) * g).coerceIn(0f, 1f)
            b.kat = yeni
            b.yenile()
        }

        private val parmak = GestureDetector(c, object : GestureDetector.SimpleOnGestureListener() {
            override fun onDown(e: MotionEvent) = true
            override fun onScroll(a: MotionEvent?, e: MotionEvent, dx: Float, dy: Float): Boolean {
                kaydir(dx, dy)
                return true
            }

            override fun onDoubleTap(e: MotionEvent): Boolean {
                yaklas(if (b.kat > 1.05f) 0.01f else 3f, e.x, e.y)
                return true
            }
        })
        private val olcek = ScaleGestureDetector(c, object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScale(d: ScaleGestureDetector): Boolean {
                yaklas(d.scaleFactor, d.focusX, d.focusY)
                return true
            }
        }).apply { isQuickScaleEnabled = false }

        @SuppressLint("ClickableViewAccessibility")
        override fun onTouchEvent(e: MotionEvent): Boolean {
            olcek.onTouchEvent(e)
            parmak.onTouchEvent(e)
            return true
        }
    }

    companion object {
        const val IDLER = "idler"
    }
}
