// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek

import kotlin.random.Random
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class KirpKutusuTest {
    @Test
    fun `kutu fotograftan tasmaz ve orani bozulmaz`() {
        val r = Random(1)
        for (oran in listOf(null, 1.0, 0.42, 2.3)) {
            var k = listOf(0.2, 0.2, 0.8, 0.8).let { if (oran == null) it else KirpKutusu.oranla(it, oran) }
            repeat(3000) {
                k = KirpKutusu.surukle(k, r.nextInt(-1, 2), r.nextInt(-1, 2), r.nextDouble(-0.5, 0.5), r.nextDouble(-0.5, 0.5), oran)
                val (x0, y0, x1, y1) = k
                assertTrue(x0 >= 0 && y0 >= 0 && x1 <= 1 && y1 <= 1 && x1 - x0 > 0.02 && y1 - y0 > 0.02, "$oran $k")
                if (oran != null) assertEquals(oran, (x1 - x0) / (y1 - y0), 1e-6)
            }
        }
    }

    @Test
    fun `karsi kose yerinde kalir`() {
        val k = KirpKutusu.surukle(listOf(0.1, 0.1, 0.5, 0.5), 1, 1, 0.2, 0.1, 1.0)
        listOf(0.1, 0.1, 0.7, 0.7).zip(k).forEach { (a, b) -> assertEquals(a, b, 1e-9) }
        assertEquals(0 to 0, KirpKutusu.tutulan(k, 0.4, 0.4, 0.1, 0.1))
        assertEquals(-1 to 1, KirpKutusu.tutulan(k, 0.08, 0.72, 0.1, 0.1))
        assertEquals(null, KirpKutusu.tutulan(k, 0.95, 0.4, 0.1, 0.1))
    }
}
