// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import android.app.Activity
import android.content.ClipData
import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import java.io.File
import java.io.FileNotFoundException

/** Paylaşılan dosyaları başka uygulamalara okutur: yalnız önbellekteki "paylas" klasörü, yalnız izin verilen dosya. */
class Saglayici : ContentProvider() {
    private fun dosya(u: Uri): File {
        val f = File(klasor(context!!), u.lastPathSegment ?: "").canonicalFile
        if (f.parentFile != klasor(context!!).canonicalFile || !f.isFile) throw FileNotFoundException(u.toString())
        return f
    }

    override fun onCreate() = true
    override fun openFile(u: Uri, m: String): ParcelFileDescriptor = ParcelFileDescriptor.open(dosya(u), ParcelFileDescriptor.MODE_READ_ONLY)
    override fun getType(u: Uri) = turu(u.lastPathSegment ?: "")

    override fun query(u: Uri, p: Array<String>?, s: String?, a: Array<String>?, o: String?): Cursor {
        val f = dosya(u)
        val sutun = (p ?: arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)).filter { it == OpenableColumns.DISPLAY_NAME || it == OpenableColumns.SIZE }
        return MatrixCursor(sutun.toTypedArray(), 1).apply { addRow(sutun.map { if (it == OpenableColumns.SIZE) f.length() else f.name }) }
    }

    override fun insert(u: Uri, v: ContentValues?): Uri? = throw UnsupportedOperationException()
    override fun delete(u: Uri, s: String?, a: Array<String>?) = throw UnsupportedOperationException()
    override fun update(u: Uri, v: ContentValues?, s: String?, a: Array<String>?) = throw UnsupportedOperationException()

    companion object {
        fun klasor(c: Context) = File(c.cacheDir, "paylas").apply { mkdirs() }

        private fun turu(ad: String) = when (ad.substringAfterLast('.').lowercase()) {
            "jpg", "jpeg" -> "image/jpeg"
            "png" -> "image/png"
            "webp" -> "image/webp"
            "heic", "heif" -> "image/heif"
            "json" -> "application/json"
            "pdf" -> "application/pdf"
            "svg" -> "image/svg+xml"
            else -> "application/octet-stream"
        }

        /** Klasördeki dosyaları paylaşma penceresine verir. */
        fun paylas(a: Activity, dosyalar: List<File>) {
            val u = dosyalar.map { Uri.Builder().scheme("content").authority(a.packageName + ".paylas").appendPath(it.name).build() }
            val i = if (u.size == 1) Intent(Intent.ACTION_SEND).putExtra(Intent.EXTRA_STREAM, u[0])
            else Intent(Intent.ACTION_SEND_MULTIPLE).putParcelableArrayListExtra(Intent.EXTRA_STREAM, ArrayList(u))
            i.type = if (u.size == 1) turu(dosyalar[0].name) else if (dosyalar.all { turu(it.name).startsWith("image/") }) "image/*" else "*/*"
            i.clipData = ClipData(ClipData.newRawUri("", u[0])).apply { u.drop(1).forEach { addItem(ClipData.Item(it)) } }
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            a.startActivity(Intent.createChooser(i, null))
        }
    }
}
