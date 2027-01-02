// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

/** Hazır şekiller ve tahtalar. Şekillerin kendisi masaüstündeki tahtasekil.py'den gelir (testler/mobil_yap.py). */
private val V = Oge(0, "")

/** Hazır şekli eldeki ayarlarla kurar: kendi rengi yazılmamışsa elindeki renk ve kalınlık. Parçaları tek gruptur. */
fun sekliHazirla(ogeler: List<Oge>, stil: Oge, zemin: String, ceviri: (String) -> String): List<Oge> = ogeler.mapIndexed { i, o ->
    val buyuk = o.dolgu.isEmpty() && !o.cizgiMi && o.w * o.h > 0.4 * ogeler[0].w * ogeler[0].h  // ekrandaki düğme gibi küçük parçalar boş kalır
    o.copy(
        id = i + 1, metin = if (o.metin.isEmpty()) "" else ceviri(o.metin), tohum = (i + 1) * 7919L, tip = stil.tip, grup = if (ogeler.size > 1) 1 else 0,
        cizgi = uyan(if (o.cizgi == V.cizgi) stil.cizgi else o.cizgi, zemin), kalinlik = if (o.kalinlik == V.kalinlik) stil.kalinlik else o.kalinlik,
        stil = if (o.stil == V.stil) stil.stil else o.stil, puruz = if (o.puruz == V.puruz) stil.puruz else o.puruz, opaklik = if (o.opaklik == V.opaklik) stil.opaklik else o.opaklik,
        dolgu = uyan(if (buyuk) stil.dolgu else o.dolgu, zemin), doku = if (buyuk) stil.doku else o.doku,
    )
}

/** Hazır tahtanın öğeleri; zemin koyuysa renkleri ona uyar. */
fun tahtaKur(ogeler: List<Oge>, zemin: String, ceviri: (String) -> String): List<Oge> = ogeler.map {
    it.copy(metin = if (it.metin.isEmpty()) "" else ceviri(it.metin), tohum = it.id * 7919L, cizgi = uyan(it.cizgi, zemin), dolgu = uyan(it.dolgu, zemin))
}

private const val CERCEVE = "#8a9099"

/** Öğeyi adı ad olan çerçeve yapar. */
fun cerceveYap(o: Oge, ad: String) =
    o.copy(metin = ad.trim().split(Regex("\\s+")).joinToString(" "), cizgi = CERCEVE, dolgu = "", kalinlik = 1.5, opaklik = 1.0, tip = "duz", boy = 14.0, hiza = "sol")
