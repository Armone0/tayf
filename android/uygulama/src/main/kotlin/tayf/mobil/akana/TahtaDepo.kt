// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.akana

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.net.Uri
import android.provider.OpenableColumns
import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import tayf.cekirdek.tahta.Belge
import tayf.cekirdek.tahta.Dosya
import tayf.cekirdek.tahta.Oge
import tayf.cekirdek.tahta.Resim
import tayf.mobil.ortak.Fotograf
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.UUID

/** Telefondaki tahtalar: her biri masaüstünün de açtığı bir .tht dosyası, yanında adı ve küçük resmi. */
class TahtaDepo(private val c: Context) {
    class Kayit(val id: String, val ad: String, val zaman: Long)

    private val klasor = File(c.filesDir, "tahtalar").apply { mkdirs() }
    private fun dosya(id: String, uzanti: String) = File(klasor, "$id.$uzanti")
    fun kucukResim(id: String) = dosya(id, "jpg")

    /** En yenisi başta. */
    fun hepsi(): List<Kayit> = klasor.listFiles { f -> f.name.endsWith(".json") }.orEmpty().mapNotNull { bilgi(it.name.removeSuffix(".json")) }.sortedByDescending { it.zaman }

    fun bilgi(id: String): Kayit? = try {
        JSONObject(dosya(id, "json").readText()).let { Kayit(id, it.getString("ad"), it.getLong("zaman")) }
    } catch (e: IOException) {
        null
    } catch (e: JSONException) {
        null
    }

    /** Bozuksa Dosya.Bozuk. */
    fun oku(id: String) = Dosya.oku(dosya(id, "tht").readText())

    fun yaz(id: String, ad: String, b: Belge) {
        tamYaz(dosya(id, "tht"), Dosya.yaz(b))
        tamYaz(dosya(id, "json"), JSONObject().put("ad", ad).put("zaman", System.currentTimeMillis()).toString())
    }

    /** Boş tahtanın küçük resmi olmaz. */
    fun kucukResimYaz(id: String, b: Belge) {
        if (b.ogeler.isEmpty()) kucukResim(id).delete()
        else kucukResim(id).outputStream().use { Cizer.resme(b.ogeler, b.zemin, 2.0, 480).compress(Bitmap.CompressFormat.JPEG, 88, it) }
    }

    fun sil(id: String) {
        for (u in listOf("json", "tht", "jpg")) dosya(id, u).delete()
    }

    class SvgDosyasi : IOException()

    class Gelen(val ad: String, val b: Belge, val eksik: Int)

    /** Dışarıdan gelen .tht ya da .excalidraw dosyası: adı, içindekiler ve alınamayan öğe sayısı. */
    fun gelen(u: Uri): Gelen {
        val ad = try {
            c.contentResolver.query(u, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { if (it.moveToFirst()) it.getString(0) else null }
        } catch (e: RuntimeException) {  // gönderen uygulamanın kusuru dosyayı açmaya engel olmasın
            null
        }
        val veri = ByteArrayOutputStream()
        (c.contentResolver.openInputStream(u) ?: throw IOException(u.toString())).use { g ->
            val t = ByteArray(1 shl 16)
            while (true) {
                val n = g.read(t)
                if (n < 0) break
                veri.write(t, 0, n)
                if (veri.size() > EN_COK) throw IOException("büyük")
            }
        }
        val s = veri.toString("UTF-8").removePrefix("\uFEFF")
        if (s.take(2000).contains("<svg")) throw SvgDosyasi()
        val adi = (ad ?: "").substringBeforeLast('.').trim().take(60)
        if (!Regex("\"type\"\\s*:\\s*\"excalidraw\"").containsMatchIn(s.take(400))) return Gelen(adi, Dosya.oku(s), 0)
        val (b, eksik) = Aktar.excalidrawOku(s)
        return Gelen(adi, b, eksik)
    }

    // ---------- kendi şekillerin ----------

    private val sekilDosyasi = File(c.filesDir, "tahta-sekiller.json")

    /** Ad ve öğeler; biçimi masaüstündeki tahta-sekiller.json ile aynı. Bozuk şekil atlanır. */
    fun sekiller(): List<Pair<String, List<Oge>>> = try {
        val a = JSONObject(sekilDosyasi.readText()).getJSONArray("sekiller")
        (0 until a.length()).mapNotNull { i ->
            try {
                a.getJSONObject(i).let { it.getString("ad") to Dosya.oku(it.getJSONObject("sekil").toString()).ogeler }.takeIf { it.second.isNotEmpty() }
            } catch (e: Dosya.Bozuk) {
                null
            }
        }
    } catch (e: IOException) {
        emptyList()
    } catch (e: JSONException) {
        emptyList()
    }

    fun sekilleriYaz(L: List<Pair<String, List<Oge>>>) {
        val a = JSONArray()
        for ((ad, S) in L.take(200)) a.put(JSONObject().put("ad", ad).put("sekil", JSONObject(Dosya.yaz(Belge(S)))))
        tamYaz(sekilDosyasi, JSONObject().put("surum", 1).put("sekiller", a).toString())
    }

    class Foto(val resim: Resim, val en: Int, val boy: Int)

    /** Tahtaya konacak fotoğraf; tahta dosyası şişmesin diye küçültülür. */
    fun foto(u: Uri): Foto {
        val b = Fotograf.coz(c, u, 2400)
        val t = ByteArrayOutputStream()
        if (!b.compress(if (b.hasAlpha()) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, 90, t)) throw IOException("resim")
        return Foto(Resim(t.toByteArray()), b.width, b.height).also { b.recycle() }
    }

    companion object {
        private const val EN_COK = 64 shl 20

        /** Resmi yatay (i 0) ya da dikey (i 1) aynalar. */
        fun aynala(r: Resim, i: Int): Resim {
            val b = BitmapFactory.decodeByteArray(r.veri, 0, r.veri.size) ?: return r
            val y = Bitmap.createBitmap(b, 0, 0, b.width, b.height, Matrix().apply { setScale(if (i == 0) -1f else 1f, if (i == 1) -1f else 1f) }, false)
            val t = ByteArrayOutputStream()
            y.compress(if (b.hasAlpha()) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, 95, t)
            return Resim(t.toByteArray())
        }

        fun yeniId() = UUID.randomUUID().toString()

        /** Dosya adında kullanılabilen hâli. */
        fun dosyaAdi(ad: String) = ad.replace(Regex("[/\\\\:*?\"<>|\\x00-\\x1f]"), "_").trim('.', ' ').ifEmpty { "tahta" }

        private fun tamYaz(f: File, s: String) {
            val g = File(f.path + ".tmp")
            g.writeText(s)
            if (!g.renameTo(f)) throw IOException(f.path)
        }
    }
}
