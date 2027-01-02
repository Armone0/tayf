// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.cekirdek.tahta

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.security.MessageDigest
import java.util.Base64
import kotlin.math.abs

/** .excalidraw dosyası; karşılığı masaüstündeki tahta.excalidraw_oku() ve excalidraw_yaz(). */
object Excalidraw {
    private val TURLER = mapOf("rectangle" to "kutu", "diamond" to "baklava", "ellipse" to "elips", "arrow" to "ok", "line" to "cizgi", "freedraw" to "kalem", "text" to "yazi",
        "image" to "resim", "frame" to "cerceve", "magicframe" to "cerceve")
    private val ADLAR = mapOf("kutu" to "rectangle", "baklava" to "diamond", "elips" to "ellipse", "ok" to "arrow", "cizgi" to "line", "kalem" to "freedraw", "yazi" to "text",
        "resim" to "image", "cerceve" to "frame")
    private val OKUNAN_UC = mapOf("triangle" to "ucgen", "triangle_outline" to "ucgen", "dot" to "daire", "circle" to "daire", "circle_outline" to "daire", "bar" to "cubuk",
        "diamond" to "baklava", "diamond_outline" to "baklava")
    private val YAZILAN_UC = mapOf("ok" to "arrow", "ucgen" to "triangle", "daire" to "circle", "cubuk" to "bar", "baklava" to "diamond")

    /** Başka programlarla yalnız internet adresi paylaşılır. */
    private fun web(x: String) = if (x.startsWith("dosya:") || x.startsWith("oge:")) "" else x

    private fun JSONObject.sayi(k: String, yoksa: Double = 0.0) = if (isNull(k)) yoksa else (get(k) as Number).toDouble()
    private fun JSONObject.soz(k: String) = opt(k) as? String
    private fun JSONObject.dolu(k: String) = !isNull(k) && get(k).let { it != false && it != "" && (it as? Number)?.toDouble() != 0.0 && (it as? JSONArray)?.length() != 0 && (it as? JSONObject)?.length() != 0 }

    /** Kenara kadar giden bağlanma oranı, okun baktığı yere çevrilir. Kenar ortası olduğu gibi alınır. */
    private fun bag(b: JSONObject, no: Int): Bag {
        val p = b.optJSONArray("fixedPoint")?.takeIf { it.length() >= 2 } ?: return Bag(no, 0.5, 0.5)
        val u = p.getDouble(0).coerceIn(0.0, 1.0)
        val v = p.getDouble(1).coerceIn(0.0, 1.0)
        if (listOf(u to v, v to u).any { (a, c) -> abs(a - 0.5) < 0.02 && abs(c - 0.5) > 0.48 }) return Bag(no, u, v, true)
        return Bag(no, 0.5 + (u - 0.5) * 0.6, 0.5 + (v - 0.5) * 0.6)
    }

    /** Belge ve alınamayan öğe sayısı. Çizim değilse Dosya.Bozuk. */
    fun oku(s: String): Pair<Belge, Int> {
        val d: JSONObject
        val ham: List<JSONObject>
        try {
            d = JSONObject(s)
            if (d.getString("type") != "excalidraw") throw Dosya.Bozuk(false)
            val a = d.getJSONArray("elements")
            ham = List(minOf(a.length(), EN_COK_OGE)) { a.getJSONObject(it) }.filter { !it.dolu("isDeleted") }
            ham.forEach { it.getString("id") }
        } catch (e: JSONException) {
            throw Dosya.Bozuk(false)
        }
        val no = HashMap<String, Int>()
        ham.forEachIndexed { i, e -> no[e.getString("id")] = i + 1 }
        val dosyalar = d.optJSONObject("files") ?: JSONObject()
        val gruplar = HashMap<String, Int>()
        val resimler = HashMap<String, Resim>()
        val sonuc = LinkedHashMap<Int, Oge>()
        val yazilar = ArrayList<Pair<Int, Oge>>()
        var eksik = 0
        for (e in ham) try {
            val o = oge(e, no, dosyalar, gruplar, resimler)
            val kap = if (o.tur == "yazi") e.soz("containerId")?.let { no[it] } else null
            if (kap != null) yazilar += kap to o else sonuc[o.id] = o
        } catch (h: JSONException) {
            eksik++
        } catch (h: IllegalArgumentException) {
            eksik++
        } catch (h: ClassCastException) {
            eksik++
        }
        for ((kap, y) in yazilar) {
            val k = sonuc[kap]
            if (k != null && k.tur != "kalem") sonuc[kap] = k.copy(metin = y.metin, tip = y.tip, boy = y.boy, hiza = y.hiza, dikey = y.dikey) else sonuc[y.id] = y
        }
        fun uygun(x: Bag?) = x?.takeIf { b -> sonuc[b.id]?.let { !it.cizgiMi && it.tur != "cerceve" } == true }
        return Belge(sonuc.values.map { it.copy(bas = uygun(it.bas), son = uygun(it.son)) }, Dosya.renk(d.optJSONObject("appState")?.opt("viewBackgroundColor"), "#ffffff")) to eksik
    }

    /** Öğeyi kendi dosya biçimimize çevirip oradaki denetimden geçirir. */
    private fun oge(e: JSONObject, no: Map<String, Int>, dosyalar: JSONObject, gruplar: HashMap<String, Int>, resimler: HashMap<String, Resim>): Oge {
        val tur = TURLER[e.getString("type")] ?: throw IllegalArgumentException()
        val t = JSONObject()
        t.put("id", no.getValue(e.getString("id"))).put("tur", tur).put("x", e.getDouble("x")).put("y", e.getDouble("y")).put("w", abs(e.sayi("width"))).put("h", abs(e.sayi("height")))
        t.put("aci", Math.toDegrees(e.sayi("angle"))).put("cizgi", e.opt("strokeColor")).put("dolgu", e.opt("backgroundColor"))
        t.put("doku", when (e.soz("fillStyle")) { "cross-hatch" -> "capraz"; "solid" -> "duz"; else -> "tarama" })
        t.put("kalinlik", e.sayi("strokeWidth").let { if (it == 0.0) 2.0 else it } * if (tur == "kalem") 1.6 else 1.0)
        t.put("stil", when (e.soz("strokeStyle")) { "dashed" -> "kesik"; "dotted" -> "nokta"; else -> "duz" }).put("puruz", e.sayi("roughness"))
        t.put("yuvarlak", e.dolu("roundness") || e.dolu("elbowed")).put("opaklik", e.sayi("opacity", 100.0) / 100)
        t.put("tohum", abs(e.sayi("seed").toLong().let { if (it == 0L) 1 else it }) % (1L shl 31)).put("dik", e.dolu("elbowed")).put("kilitli", e.dolu("locked"))
        t.put("adres", web(e.soz("link") ?: ""))
        e.optJSONArray("groupIds")?.takeIf { it.length() > 0 }?.let { g -> t.put("grup", gruplar.getOrPut(g.getString(g.length() - 1)) { gruplar.size + 1 }) }
        if (tur == "ok") {
            for ((k, b) in listOf("uc_bas" to "startArrowhead", "uc_son" to "endArrowhead")) t.put(k, e.soz(b)?.let { OKUNAN_UC[it] ?: "ok" } ?: "")
            for ((k, b) in listOf("bas" to "startBinding", "son" to "endBinding")) e.optJSONObject(b)?.let { x -> no[x.soz("elementId")]?.let { bag(x, it) } }?.let { t.put(k, JSONArray().put(it.id).put(it.u).put(it.v).put(it.sabit)) }
        }
        when (tur) {
            "resim" -> {
                t.put("resim", dosyalar.getJSONObject(e.getString("fileId")).getString("dataURL").let { require(',' in it); it.substringAfter(',') })
                e.optJSONObject("crop")?.let { k ->
                    val w = maxOf(k.getDouble("naturalWidth"), 1.0)
                    val h = maxOf(k.getDouble("naturalHeight"), 1.0)
                    val (x, y) = k.getDouble("x") to k.getDouble("y")
                    t.put("kirp", JSONArray().put(x / w).put(y / h).put((x + k.getDouble("width")) / w).put((y + k.getDouble("height")) / h))
                }
            }
            "yazi" -> {
                val kutuda = e.dolu("containerId")
                val duz = e.sayi("fontFamily") in listOf(2.0, 3.0, 6.0, 8.0)
                t.put("metin", e.soz("originalText")?.takeIf { it.isNotEmpty() } ?: e.getString("text")).put("tip", if (duz) "duz" else "el").put("boy", e.getDouble("fontSize") * if (duz) 0.9 else 1.25)
                t.put("hiza", when (e.soz("textAlign")) { "left" -> "sol"; "right" -> "sag"; else -> "orta" })
                t.put("dikey", if (!kutuda) "orta" else when (e.soz("verticalAlign")) { "top" -> "ust"; "bottom" -> "alt"; else -> "orta" })
                t.put("sarma", if (e.opt("autoResize") == false && !kutuda) e.getDouble("width") else 0.0)
            }
            "kalem" -> t.put("noktalar", e.getJSONArray("points"))
            "ok", "cizgi" -> {  // noktalar ilk noktaya göredir; kutunun ortası öyle bulunur
                val a = e.getJSONArray("points")
                require(a.length() in 2..EN_COK_NOKTA)
                val (x, y) = e.getDouble("x") to e.getDouble("y")
                val L = List(a.length()) { i -> a.getJSONArray(i).let { N(x + it.getDouble(0), y + it.getDouble(1)) } }
                val m = N((L.minOf { it.x } + L.maxOf { it.x }) / 2, (L.minOf { it.y } + L.maxOf { it.y }) / 2)
                val o = Oge(0, tur).noktali(L.map { dondur(it, m, t.getDouble("aci")) })
                t.put("aci", 0.0).put("x", o.x).put("y", o.y).put("w", o.w).put("h", o.h)
                t.put("noktalar", JSONArray().also { n -> o.noktalar.forEach { p -> n.put(JSONArray().put(p.x).put(p.y)) } })
            }
        }
        val o = Dosya.oge(t, resimler)
        return if (tur == "cerceve") cerceveYap(o, (e.soz("name") ?: "").ifEmpty { "Çerçeve" }) else o
    }

    /** Yazının, öğesinin köşesine göre yeri ve satırlarına bölünmüş metni. */
    class Yazisi(val x: Double, val y: Double, val w: Double, val h: Double, val metin: String)

    fun yaz(b: Belge, yazi: (Oge) -> Yazisi, resimBoyu: (Oge) -> Pair<Int, Int>): String {
        val cerceveler = HashMap<Int, String>()
        for (c in b.ogeler) if (c.tur == "cerceve") for (no in b.icindekiler(setOf(c.id))) if (no != c.id) cerceveler[no] = "o${c.id}"
        val d = b.ogeler.associateBy { it.id }
        val baglilar = HashMap<Int, JSONArray>()
        for (o in b.ogeler) if (o.tur == "ok") for (x in listOf(o.bas, o.son)) if (x != null && d[x.id].let { it != null && it.tur !in CIZGILER })  // orada çizgi şekle bağlanmaz
            baglilar.getOrPut(x.id) { JSONArray() }.put(JSONObject().put("id", "o${o.id}").put("type", "arrow"))
        val L = JSONArray()
        val dosyalar = JSONObject()
        val yok = JSONObject.NULL

        fun bag(x: Bag?): Any {
            if (x == null || d[x.id].let { it == null || it.tur in CIZGILER }) return yok  // orada kapalı çizgiye ok bağlanmaz
            fun oran(k: Double) = Math.rint((if (x.sabit) k else (k - 0.5) / 0.6 + 0.5) * 1e4) / 1e4
            return JSONObject().put("elementId", "o${x.id}").put("mode", "orbit").put("focus", 0).put("gap", 1).put("fixedPoint", JSONArray().put(oran(x.u)).put(oran(x.v)))
        }

        fun temel(o: Oge, tur: String) = JSONObject().put("id", "o${o.id}").put("type", tur).put("x", o.x).put("y", o.y).put("width", o.w).put("height", o.h).put("angle", Math.toRadians(o.aci))
            .put("strokeColor", o.cizgi).put("backgroundColor", o.dolgu.ifEmpty { "transparent" }).put("fillStyle", when (o.doku) { "capraz" -> "cross-hatch"; "duz" -> "solid"; else -> "hachure" })
            .put("strokeWidth", o.kalinlik).put("strokeStyle", when (o.stil) { "kesik" -> "dashed"; "nokta" -> "dotted"; else -> "solid" }).put("roughness", minOf(o.puruz, 2))
            .put("opacity", Math.rint(o.opaklik * 100).toInt()).put("groupIds", JSONArray().apply { if (o.grup != 0) put("g${o.grup}") })
            .put("frameId", if (o.tur == "cerceve") yok else cerceveler[o.id] ?: yok).put("roundness", yok).put("seed", o.tohum).put("version", 1).put("versionNonce", o.tohum).put("isDeleted", false)
            .put("boundElements", JSONArray().apply { baglilar[o.id]?.let { a -> for (i in 0 until a.length()) put(a[i]) } }).put("updated", 1).put("link", web(o.adres).ifEmpty { null } ?: yok).put("locked", o.kilitli)

        for (o in b.ogeler) {
            val e = temel(o, ADLAR.getValue(o.tur))
            if ((o.tur == "kutu" || o.tur == "baklava") && o.yuvarlak) e.put("roundness", JSONObject().put("type", if (o.tur == "kutu") 3 else 2))
            else if (o.tur in CIZGILER) {
                val a = o.noktalar[0]
                e.put("x", o.x + a.x).put("y", o.y + a.y).put("lastCommittedPoint", yok)
                e.put("points", JSONArray().also { n -> o.noktalar.forEach { n.put(JSONArray().put(it.x - a.x).put(it.y - a.y)) } })
                if (o.tur == "kalem") e.put("pressures", JSONArray()).put("simulatePressure", true).put("strokeWidth", o.kalinlik / 1.6)
                else {
                    val ok = o.tur == "ok"
                    e.put("startBinding", if (ok) bag(o.bas) else yok).put("endBinding", if (ok) bag(o.son) else yok)
                    e.put("startArrowhead", (if (ok) YAZILAN_UC[o.ucBas] else null) ?: yok).put("endArrowhead", (if (ok) YAZILAN_UC[o.ucSon] else null) ?: yok)
                    if (o.yuvarlak && !o.dik) e.put("roundness", JSONObject().put("type", 2))
                    if (ok) e.put("elbowed", o.dik)
                    if (o.dik) e.put("fixedSegments", yok).put("startIsSpecial", yok).put("endIsSpecial", yok)
                }
            } else if (o.tur == "resim") {
                val veri = o.resim?.veri ?: ByteArray(0)
                val no = MessageDigest.getInstance("SHA-1").digest(veri).joinToString("") { "%02x".format(it) }
                val mime = "image/" + resimTuru(veri)
                dosyalar.put(no, JSONObject().put("mimeType", mime).put("id", no).put("dataURL", "data:$mime;base64," + Base64.getEncoder().encodeToString(veri)).put("created", 1))
                e.put("fileId", no).put("status", "saved").put("scale", JSONArray().put(1).put(1)).put("strokeColor", "transparent")
                o.kirp?.let { k ->
                    val (w, h) = resimBoyu(o)
                    e.put("crop", JSONObject().put("x", k.x0 * w).put("y", k.y0 * h).put("width", (k.x1 - k.x0) * w).put("height", (k.y1 - k.y0) * h).put("naturalWidth", w).put("naturalHeight", h))
                }
            } else if (o.tur == "cerceve") e.put("name", o.metin.ifEmpty { null } ?: yok).put("strokeWidth", 2).put("roughness", 0)
            if (o.metin.isEmpty() || o.tur == "resim" || o.tur == "cerceve") {
                L.put(e)
                continue
            }
            val y = yazi(o)
            val ek = y.w * 0.35  // oradaki yazı tipi daha geniştir, dar kutuda son harfler kesilir
            val x = y.x - ek * when (o.hiza) { "sol" -> 0.0; "orta" -> 0.5; else -> 1.0 }
            val w = y.w + ek
            val m = dondur(N(o.x + x + w / 2, o.y + y.y + y.h / 2), o.orta, o.aci)
            fun yazisi(t: JSONObject) = t.put("strokeColor", yaziRengi(o)).put("backgroundColor", "transparent").put("text", y.metin).put("originalText", o.metin)
                .put("fontSize", if (o.tip == "el") o.boy / 1.25 else o.boy / 0.9).put("fontFamily", if (o.tip == "el") 5 else 6).put("textAlign", when (o.hiza) { "sol" -> "left"; "sag" -> "right"; else -> "center" })
                .put("lineHeight", 1.25).put("autoResize", o.sarma == 0.0).put("x", m.x - w / 2).put("y", m.y - y.h / 2).put("width", w).put("height", y.h).put("verticalAlign", "top").put("containerId", yok)
            if (o.tur == "yazi") {
                L.put(yazisi(e))
                continue
            }
            val t = yazisi(temel(o, "text")).put("id", "y${o.id}").put("boundElements", JSONArray()).put("verticalAlign", when (o.dikey) { "ust" -> "top"; "alt" -> "bottom"; else -> "middle" })
            if (o.tur == "cizgi" || o.tur == "kalem") e.put("groupIds", JSONArray().put("y${o.id}").apply { if (o.grup != 0) put("g${o.grup}") })  // orada çizginin yazısı olmaz: yanında durur, birlikte taşınır
            else {
                t.put("containerId", "o${o.id}")
                e.getJSONArray("boundElements").put(JSONObject().put("id", "y${o.id}").put("type", "text"))
            }
            L.put(e).put(t.put("groupIds", e.getJSONArray("groupIds")))
        }
        return JSONObject().put("type", "excalidraw").put("version", 2).put("source", "Tayf").put("elements", L)
            .put("appState", JSONObject().put("viewBackgroundColor", b.zemin).put("gridSize", yok)).put("files", dosyalar).toString()
    }
}

fun resimTuru(v: ByteArray): String {
    fun var_(yer: Int, s: String) = v.size >= yer + s.length && s.indices.all { v[yer + it] == s[it].code.toByte() }
    return if (v.size > 1 && v[0] == 0xFF.toByte() && v[1] == 0xD8.toByte()) "jpeg" else if (var_(8, "WEBP")) "webp" else if (var_(0, "GIF")) "gif" else "png"
}
