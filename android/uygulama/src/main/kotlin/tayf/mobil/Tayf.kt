// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil

import android.app.Application
import android.content.res.Configuration
import org.json.JSONObject
import tayf.cekirdek.Katalog
import tayf.mobil.ortak.Dil
import tayf.mobil.ortak.T
import tayf.mobil.ortak.maskeResmi

class Tayf : Application() {
    override fun onCreate() {
        super.onCreate()
        tayf.cekirdek.Maske.resimCoz = ::maskeResmi
        tayf.mobil.ortak.Lutlar.kur(this)
        // Masaüstüyle ortak bilgi: ayarlar, hazır ayarlar, temalar, İngilizce (testler/mobil_yap.py)
        val d = JSONObject(assets.open("tayf.json").bufferedReader().use { it.readText() })
        Katalog.kur(d)
        Dil.kur(this, d)
        T.kur(this, d)
    }

    override fun onConfigurationChanged(c: Configuration) {
        super.onConfigurationChanged(c)
        Dil.sec(this)  // telefonun dili değişmiş olabilir
    }
}
