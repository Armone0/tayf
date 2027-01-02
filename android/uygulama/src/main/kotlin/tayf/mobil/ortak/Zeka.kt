// Copyright (c) 2026 Armone0
// SPDX-License-Identifier: GPL-3.0-only
package tayf.mobil.ortak

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import java.nio.FloatBuffer
import kotlin.math.sqrt

/** Uygulamanın içindeki küçük yapay zekâ modelleri; internetsiz, telefonda çalışır. */
object Zeka {
    /** Modeli açar, işi yapar, kapatır: belleği boşuna tutmaz. Testler yerine sahtesini koyar. */
    @Volatile var ac: (Context, String, ((FloatArray) -> FloatArray) -> Any?) -> Any? = { c, ad, f ->
        val ortam = OrtEnvironment.getEnvironment()
        ortam.setTelemetry(false)
        OrtSession.SessionOptions().use { a ->
            a.setIntraOpNumThreads(Runtime.getRuntime().availableProcessors().coerceIn(1, 4))
            a.addConfigEntry("session.intra_op.allow_spinning", "0")  // bekleyen çekirdek boşuna dönüp pil harcamasın
            ortam.createSession(c.assets.open(ad).use { it.readBytes() }, a).use { s ->
                f { x ->
                    val kenar = sqrt(x.size / 3.0).toLong()
                    OnnxTensor.createTensor(ortam, FloatBuffer.wrap(x), longArrayOf(1, kenar, kenar, 3)).use { g ->
                        s.run(mapOf(s.inputNames.first() to g)).use { y -> (y[0] as OnnxTensor).floatBuffer.let { b -> FloatArray(b.remaining()).also(b::get) } }
                    }
                }
            }
        }
    }

    @Suppress("UNCHECKED_CAST")
    fun <T> kullan(c: Context, model: String, f: ((FloatArray) -> FloatArray) -> T): T = ac(c, model, f) as T
}
