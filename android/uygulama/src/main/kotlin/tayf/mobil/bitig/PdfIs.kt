// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.bitig

import java.util.concurrent.PriorityBlockingQueue
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

/** PDF'in tek iş parçacığı: küçük öncelikli iş önce, eşitse önce gelen. */
internal class PdfIs {
    private class Is(val oncelik: Int, val sira: Long, val f: () -> Unit) : Runnable, Comparable<Is> {
        override fun run() = f()
        override fun compareTo(other: Is) = compareValuesBy(this, other, Is::oncelik, Is::sira)
    }

    private val sayac = AtomicLong()
    private val kuyruk = PriorityBlockingQueue<Runnable>()
    private val is_ = ThreadPoolExecutor(1, 1, 0, TimeUnit.SECONDS, kuyruk)

    fun ekle(oncelik: Int, f: () -> Unit) = try {
        is_.execute(Is(oncelik, sayac.incrementAndGet(), f))
    } catch (e: RejectedExecutionException) {
        Unit  // ekran kapanıyor
    }

    /** Bekleyenleri bırakır, süren iş bitince son'u yapar. */
    fun kapat(son: () -> Unit) {
        kuyruk.clear()
        ekle(EN_ON, son)
        is_.shutdown()
    }

    companion object {
        const val EN_ON = 0
        const val SAYFA = 1     // ekrandaki sayfa
        const val NET = 2       // yakınlaştırılınca netleşen parça
        const val KOMSU = 3     // az sonra görünecek sayfa
        const val KUCUK = 4     // küçük sayfalar
        const val OLCU = 5
        const val ARA = 6
    }
}
