# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Eklenti işleminin yerine geçen sahtesi: gerçek VST3 dosyası olmadan aynı işlem, aynı yazışma. Dosyanın adı nasıl davranacağını söyler."""
import sys
import time
import types

import ortam  # noqa: F401
import numpy as np

HIZ = 44100


class Ayar:
    def __init__(self, ad, v):
        self.name, self.raw_value = ad, v


class VST3Plugin:
    """gecikmeli: 1000 örnek geciktiren kazanç; calgi: sinüs; cokme: işlerken ölür; bozuk: açılmaz."""

    def __init__(self, yol, plugin_name=None, initialization_timeout=10):
        self.yol, self.ad = yol, plugin_name
        if "bozuk" in yol:
            raise ImportError("eklenti bozuk")
        self.is_instrument, self.manufacturer_name = "calgi" in yol, "Deneme"
        self.reported_latency_samples = 1000 if "gecikmeli" in yol else 0
        self.parameters = {"kazanc": Ayar("Kazanç", 0.5), "ton": Ayar("Ton", 0.2)}
        self.reset()

    @staticmethod
    def get_plugin_names_for_file(yol):
        return ["Bir", "İki"] if "iki" in yol else ["Bir"]

    def reset(self):
        self.b, self.basili, self.t, self.atla = np.zeros((2, self.reported_latency_samples), np.float32), {}, 0, self.reported_latency_samples

    @property
    def raw_state(self):
        return f"{self.parameters['kazanc'].raw_value:.3f}".encode()

    @raw_state.setter
    def raw_state(self, x):
        self.parameters["kazanc"].raw_value = float(x)

    def show_editor(self, kapa):
        self.parameters["kazanc"].raw_value = 0.25  # kullanıcı pencerede ayarı değiştirdi
        kapa.wait(10)

    def process(self, x, *a):
        g = self.parameters["kazanc"].raw_value * 2
        if "cokme" in self.yol and self.t > 5000:
            import os
            os._exit(3)
        if "takil" in self.yol and self.t > 5000:
            time.sleep(60)
        if self.is_instrument:
            n = round(a[0] * HIZ)
            c, bas = np.zeros((2, n), np.float32), 0
            for m, sn in [*x, (None, n / HIZ)]:
                k = round(sn * HIZ)
                for p, guc in self.basili.items():
                    c[:, bas:k] += np.sin(2 * np.pi * 440 * 2 ** ((p - 69) / 12) * (self.t + np.arange(bas, k)) / HIZ) * guc / 127 * g * 0.5
                bas = k
                if m and m[0] == 0x90:
                    self.basili[m[1]] = m[2]
                elif m and m[0] == 0x80:
                    self.basili.pop(m[1], None)
                elif m:
                    self.basili.clear()
            self.t += n
            return c
        if x.shape[0] != 2:
            raise ValueError("yalnız iki kanal")
        self.t += x.shape[1]
        y = np.concatenate([self.b, x * g], 1)  # pedalboard gibi: gecikme kadar sessizliği baştan atar
        self.b = y[:, x.shape[1]:]
        y = y[:, :x.shape[1]]
        n = min(self.atla, y.shape[1])
        self.atla -= n
        return y[:, n:]


if __name__ == "__main__":
    sys.modules["pedalboard"] = types.SimpleNamespace(VST3Plugin=VST3Plugin)
    import eklenti
    eklenti.ana(sys.argv)
