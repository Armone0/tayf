// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/** Parmakla kırpma kutusu. Kutular 0..1; oran, kutunun 0..1 birimindeki en/boyu (piksel oranı x fotoğrafın boyu / eni), null: serbest. */
object KirpKutusu {
    private const val EN_AZ = 0.06

    /** yatay, dikey: tutulan kenar; -1 sol/üst, 1 sağ/alt, 0 o yönde tutulmuyor. İkisi de 0: kutunun tamamı taşınır. */
    fun surukle(k: List<Double>, yatay: Int, dikey: Int, dx: Double, dy: Double, oran: Double?): List<Double> {
        var (x0, y0, x1, y1) = k
        if (yatay == 0 && dikey == 0) {
            val x = dx.coerceIn(-x0, 1 - x1)
            val y = dy.coerceIn(-y0, 1 - y1)
            return listOf(x0 + x, y0 + y, x1 + x, y1 + y)
        }
        // coerceIn değil: kutu kenardayken yuvarlama yüzünden alt sınır üstü geçebilir, coerceIn o zaman hata verir
        if (yatay < 0) x0 = max(0.0, min(x1 - EN_AZ, x0 + dx))
        if (yatay > 0) x1 = min(1.0, max(x0 + EN_AZ, x1 + dx))
        if (dikey < 0) y0 = max(0.0, min(y1 - EN_AZ, y0 + dy))
        if (dikey > 0) y1 = min(1.0, max(y0 + EN_AZ, y1 + dy))
        if (oran == null) return listOf(x0, y0, x1, y1)
        // Karşı köşe (kenar tutuluyorsa karşı kenarın ortası) yerinde kalır, kutu oradan büyür
        val enBuyuk = { bas: Double, son: Double, yon: Int -> if (yon < 0) son else if (yon > 0) 1 - bas else 2 * min((bas + son) / 2, 1 - (bas + son) / 2) }
        var en = if (yatay == 0) (y1 - y0) * oran else if (dikey == 0) x1 - x0 else max(x1 - x0, (y1 - y0) * oran)
        en = min(en, min(enBuyuk(x0, x1, yatay), enBuyuk(y0, y1, dikey) * oran))
        val boy = en / oran
        val sol = if (yatay < 0) x1 - en else if (yatay > 0) x0 else (x0 + x1 - en) / 2
        val ust = if (dikey < 0) y1 - boy else if (dikey > 0) y0 else (y0 + y1 - boy) / 2
        return sinirla(sol, ust, en, boy)
    }

    /** Kutunun ortasını koruyarak orana uyan, kutuya sığan en büyük kutu. */
    fun oranla(k: List<Double>, oran: Double): List<Double> {
        val (x0, y0, x1, y1) = k
        val en = min(x1 - x0, (y1 - y0) * oran)
        return sinirla((x0 + x1 - en) / 2, (y0 + y1 - en / oran) / 2, en, en / oran)
    }

    private fun sinirla(x: Double, y: Double, en: Double, boy: Double): List<Double> {
        val a = x.coerceIn(0.0, max(0.0, 1 - en))
        val b = y.coerceIn(0.0, max(0.0, 1 - boy))
        return listOf(a, b, min(1.0, a + en), min(1.0, b + boy))
    }

    /** Dokunulan yerin tuttuğu kenar (yatay, dikey); kutunun dışıysa null. pay: 0..1 biriminde tutma uzaklığı. */
    fun tutulan(k: List<Double>, x: Double, y: Double, payX: Double, payY: Double): Pair<Int, Int>? {
        val (x0, y0, x1, y1) = k
        if (x < x0 - payX || x > x1 + payX || y < y0 - payY || y > y1 + payY) return null
        fun yon(v: Double, a: Double, b: Double, pay: Double): Int {
            val p = min(pay, (b - a) / 3)  // küçük kutuda ortadan tutup taşımaya yer kalsın
            return if (abs(v - a) < abs(v - b)) (if (v < a + p) -1 else 0) else if (v > b - p) 1 else 0
        }
        return yon(x, x0, x1, payX) to yon(y, y0, y1, payY)
    }
}
