# Copyright (c) 2026 Armone0
# SPDX-License-Identifier: GPL-3.0-only
"""Mockup ürünlerinin görsellerini Blender ile çizer (pip install bpy). Tayf bunu çalıştırmaz, yalnız çıkan dosyaları kullanır.

python docs/mockup/sahne.py <ürün> <klasör> [oran]
Her ürün için dört doğrusal görüntü (.npy): isik (her şey beyaz ve mat: yalnız ışık ve gölge), parlak (her şey siyah: yalnız yansıma),
harita (kırmızı, yeşil: tasarımın u, v yeri; mavi: tasarım alanı) ve urun (kırmızı: rengi değişen gövde, yeşil: ekran, mavi: koyu parça).
Sonra: python docs/mockup/cevir.py <klasör>
"""
import array
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

EN, BOY = 2400, 1800
SAKLI = os.environ.get("TISORT")  # hesaplanmış kumaşın dosyası


def temizle():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.color_depth = "32"
    s.view_settings.view_transform = "Raw"
    s.world = bpy.data.worlds.new("d")
    return s


def orgu(ad, v, f, uv=None, duz=True):
    """uv: köşe başına (u, v); 0..1 dışı tasarım alanının dışıdır."""
    m = bpy.data.meshes.new(ad)
    m.from_pydata(v, [], f)
    if uv:
        k = m.uv_layers.new(name="tas")
        for h in m.loops:
            k.data[h.index].uv = uv[h.vertex_index]
    if duz:
        m.shade_smooth()
    o = bpy.data.objects.new(ad, m)
    bpy.context.collection.objects.link(o)
    return o


def pah(o, en, parca=4):
    m = o.modifiers.new("pah", "BEVEL")
    m.width, m.segments, m.limit_method = en, parca, "ANGLE"
    m.harden_normals = False
    return o


def kutu(ad, x, y, z, yer=(0, 0, 0), r=0.0):
    v = [(sx * x / 2, sy * y / 2, sz * z / 2) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    o = orgu(ad, v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], duz=False)
    o.location = yer
    if r:
        pah(o, r)
        o.data.shade_smooth()
    return o


def yuvarlak(w, h, r, n=24):
    """Yuvarlak köşeli dikdörtgenin çevresi."""
    s = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        s += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return s


def levha(ad, cevre, z0, z1, uv=None):
    n = len(cevre)
    v = [(x, y, z0) for x, y in cevre] + [(x, y, z1) for x, y in cevre]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return orgu(ad, v, f, uv and [uv(x, y) for x, y in cevre] * 2, duz=False)


def donel(ad, profil, n=192, uv=None):
    """Profil (r, z) noktalarını z çevresinde döndürür."""
    v = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n) for r, z in profil]
    m = len(profil)
    f = [(i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + j + 1, i * m + j + 1) for i in range(n) for j in range(m - 1)]
    return orgu(ad, v, f, uv and [uv(*p) for p in v])


def zemin(egri=True, boy=6.0, arka=1.2):
    """Stüdyo fonu: yer, kıvrılıp duvar olur."""
    r, p = 0.6, [(-boy, 0.0)]
    p += [(arka + r * math.sin(a), r - r * math.cos(a)) for a in (math.pi / 2 * i / 24 for i in range(25))] + [(arka + r, boy)]
    v = [(x, y, z) for x in (-boy, boy) for y, z in p]
    n = len(p)
    return orgu("fon", v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])


def isik(yer, hedef, guc, en, boy=None):
    d = bpy.data.lights.new("i", "AREA")
    d.energy, d.shape, d.size, d.size_y = guc, "RECTANGLE", en, boy or en
    o = bpy.data.objects.new("i", d)
    bpy.context.collection.objects.link(o)
    o.location = yer
    o.rotation_euler = (Vector(hedef) - Vector(yer)).to_track_quat("-Z", "Y").to_euler()
    return o


def kamera(yer, hedef, odak=70):
    d = bpy.data.cameras.new("k")
    d.lens = odak
    o = bpy.data.objects.new("k", d)
    bpy.context.collection.objects.link(o)
    o.location = yer
    o.rotation_euler = (Vector(hedef) - Vector(yer)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o
    return o


def tor(noktalar, r):
    """Noktalardan geçen yuvarlak boru."""
    c = bpy.data.curves.new("b", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u, c.use_fill_caps = "3D", r, 8, 32, True
    s = c.splines.new("NURBS")
    s.points.add(len(noktalar) - 1)
    for p, q in zip(s.points, noktalar):
        p.co = (*q, 1)
    s.use_endpoint_u, s.order_u = True, 4
    o = bpy.data.objects.new("b", c)
    bpy.context.collection.objects.link(o)
    return o


# ---------- ürünler: (nesne, tür, parlaklık) ; tür: fon, urun, koyu, ekran ----------

def kupa():
    r, h, k = 0.41, 0.95, 0.035
    kenar = [(r - k / 2 + k / 2 * math.cos(a), h + k / 2 * math.sin(a)) for a in (math.pi * i / 10 for i in range(11))]
    dip = [(0.0, 0.012), (r - 0.09, 0.012), (r - 0.07, 0.0)] + [(r - 0.05 + 0.05 * math.sin(a), 0.05 - 0.05 * math.cos(a)) for a in (math.pi / 2 * i / 8 for i in range(9))]
    yan = [(r, 0.05 + (h - 0.05) * i / 24) for i in range(1, 24)] + [(r, h - 0.012), (r, h - 0.004)]
    ic = [(r - k, h - 0.05 * i) for i in range(1, 17)] + [(r - k - 0.05, 0.06), (0.0, 0.05)]
    aci, alt, ust = math.radians(75), 0.12, 0.85

    def uv(x, y, z):
        a = math.atan2(x, -y)
        return ((a + aci) / (2 * aci), (z - alt) / (ust - alt)) if math.hypot(x, y) > r - 1e-4 else (-9.0, -9.0)
    g = donel("kupa", dip + yan + kenar + ic, uv=uv)
    g.rotation_euler.z = math.radians(-14)
    a = math.radians(14)
    x, y = math.cos(a), -math.sin(a)
    kulp = tor([(x * u, y * u, z) for u, z in ((r - 0.02, 0.76), (r + 0.09, 0.79), (r + 0.27, 0.77), (r + 0.29, 0.48), (r + 0.23, 0.22), (r + 0.08, 0.2), (r - 0.02, 0.24))], 0.047)
    kamera((0.0, -4.6, 1.75), (0.08, 0, 0.44), 85)
    isik((-2.4, -1.6, 2.6), (0, 0, 0.4), 84, 1.6)
    isik((2.6, -2.2, 1.6), (0, 0, 0.4), 22, 2.2)
    isik((0, 0.6, 3.6), (0, 0, 0), 40, 2.0)
    return [(zemin(), "fon", 0), (g, "urun", 1), (kulp, "urun", 1)]


def telefon():
    w, h, d = 0.75, 1.6, 0.075
    e = 0.022

    def uv(x, y):
        return (x + w / 2 - e) / (w - 2 * e), (y + h / 2 - e) / (h - 2 * e)
    govde = pah(levha("govde", yuvarlak(w, h, 0.125), 0, d), 0.018, 6)
    cam = levha("cam", yuvarlak(w - 0.014, h - 0.014, 0.118), d - 0.002, d + 0.0015)
    ekran = levha("ekran", yuvarlak(w - 2 * e, h - 2 * e, 0.105), d, d + 0.0022, uv)
    delik = levha("delik", yuvarlak(0.19, 0.055, 0.0274), d, d + 0.0027)
    delik.location.y = h / 2 - 0.085
    tuslar = [kutu("tus", 0.012, b, 0.022, (s * (w / 2 + 0.003), y, d / 2), 0.004) for s, y, b in ((1, 0.33, 0.2), (-1, 0.42, 0.12), (-1, 0.26, 0.12))]
    bag = bpy.data.objects.new("bag", None)
    bpy.context.collection.objects.link(bag)
    for o in (govde, cam, ekran, delik, *tuslar):
        o.parent = bag
    bag.rotation_euler = (math.radians(68), math.radians(0), math.radians(24))
    bag.location = (-0.05, 0, 0.745)
    destek = kutu("destek", 0.34, 0.3, 0.42, (0.1, 0.43, 0.21), 0.02)
    destek.rotation_euler.z = math.radians(24)
    kamera((0.0, -5.4, 1.35), (0.0, 0, 0.72), 76)
    isik((-2.6, -1.4, 2.8), (0, 0, 0.6), 100, 1.4)
    isik((3.0, -1.6, 1.4), (0, 0, 0.6), 24, 1.0, 2.6)
    isik((0, 0.8, 3.8), (0, 0, 0), 40, 2.0)
    return [(zemin(), "fon", 0), (destek, "fon", 0), (govde, "urun", 0.5), *((t, "urun", 0.5) for t in tuslar), (cam, "koyu", 0.7), (ekran, "ekran", 0.7), (delik, "koyu", 0.3)]


def kutu_urun():
    w, d, h = 0.9, 0.42, 1.2
    o = pah(kutu("kutu", w, d, h, (0, 0, h / 2)), 0.006, 3)
    pay = 0.0
    on = orgu("on", [(-w / 2 + 0.004, -d / 2 - 0.0008, 0.004), (w / 2 - 0.004, -d / 2 - 0.0008, 0.004), (w / 2 - 0.004, -d / 2 - 0.0008, h - 0.004), (-w / 2 + 0.004, -d / 2 - 0.0008, h - 0.004)],
              [(0, 1, 2, 3)], [(pay, pay), (1 - pay, pay), (1 - pay, 1 - pay), (pay, 1 - pay)], duz=False)
    kapak = [kutu("ek", w - 0.03, 0.0022, 0.001, (0, -d / 2 + 0.03, h + 0.0002)), kutu("ek", 0.0022, d - 0.06, 0.001, (-w / 2 + 0.014, 0, h + 0.0002))]
    bag = bpy.data.objects.new("bag", None)
    bpy.context.collection.objects.link(bag)
    for x in (o, on, *kapak):
        x.parent = bag
    bag.rotation_euler.z = math.radians(-27)
    kamera((0.0, -5.2, 2.1), (0.02, 0, 0.56), 85)
    isik((-2.6, -2.6, 2.6), (0, 0, 0.5), 120, 1.6)
    isik((3.0, -1.0, 1.6), (0, 0, 0.5), 14, 2.0)
    isik((0, 0.6, 3.8), (0, 0, 0), 46, 2.0)
    return [(zemin(), "fon", 0), (o, "urun", 0.25), (on, "urun", 0.25), *((x, "koyu", 0) for x in kapak)]


def tabela():
    w, h = 2.4, 0.8
    duvar = orgu("duvar", [(-9, 0, -4), (9, 0, -4), (9, 0, 6), (-9, 0, 6)], [(0, 1, 2, 3)])
    kasa = pah(kutu("kasa", w + 0.09, 0.16, h + 0.09, (0, -0.13, 0)), 0.012, 4)
    on = orgu("on", [(-w / 2, -0.213, -h / 2), (w / 2, -0.213, -h / 2), (w / 2, -0.213, h / 2), (-w / 2, -0.213, h / 2)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], duz=False)
    L = [(duvar, "fon", 0), (kasa, "urun", 0.3), (on, "urun", 0.15)]
    for x in (-0.8, 0.0, 0.8):
        L.append((tor([(x, 0.0, h / 2 + 0.2), (x, -0.12, h / 2 + 0.23), (x, -0.32, h / 2 + 0.36), (x, -0.5, h / 2 + 0.4), (x, -0.58, h / 2 + 0.33)], 0.013), "koyu", 0.5))
        b = donel("baslik", [(0.0, 0.09), (0.03, 0.09), (0.035, 0.05), (0.095, -0.03), (0.09, -0.03), (0.03, 0.045), (0.0, 0.05)], 64)
        b.location, b.rotation_euler.x = (x, -0.6, h / 2 + 0.27), math.radians(-28)
        L.append((b, "koyu", 0.5))
        d = bpy.data.lights.new("s", "SPOT")
        d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size = 13, math.radians(120), 1.0, 0.05
        s = bpy.data.objects.new("s", d)
        bpy.context.collection.objects.link(s)
        s.location = (x, -0.62, h / 2 + 0.22)
        s.rotation_euler = (Vector((x, -0.05, -0.25)) - s.location).to_track_quat("-Z", "Y").to_euler()
        ayak = donel("ayak", [(0.0, 0.02), (0.05, 0.02), (0.05, 0.0)], 48)
        ayak.location, ayak.rotation_euler.x = (x, 0.0, h / 2 + 0.2), math.radians(90)
        L.append((ayak, "koyu", 0.5))
    kamera((-2.9, -5.6, -0.75), (0.02, 0, 0.1), 72)
    isik((-3.4, -4.5, 4.5), (0, 0, 0), 300, 2.5)
    return L


def tisort():
    """Ön ve arka parça birbirine dikilir, kumaş olarak yere bırakılır; kırışıklar oradan gelir."""
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import noise
    aralik = 0.0135
    random.seed(4)

    def bol(a, b, bel=0.0):
        """a'dan b'ye, ortası bel kadar şişen eğri; son nokta yok."""
        n = max(2, round(math.dist(a, b) / aralik))
        dx, dy = b[0] - a[0], b[1] - a[1]
        return [(a[0] + dx * t - dy * bel * 4 * t * (1 - t), a[1] + dy * t + dx * bel * 4 * t * (1 - t)) for t in (i / n for i in range(n))]
    boyun, omuz, kol_u, kol_a, koltuk, etek = (0.19, 0.70), (0.47, 0.605), (0.86, 0.25), (0.665, 0.05), (0.485, 0.27), (0.5, -0.76)
    sag = bol(boyun, omuz, 0.02) + bol(omuz, kol_u, 0.03) + bol(kol_u, kol_a) + bol(kol_a, koltuk, -0.03) + bol(koltuk, etek, 0.012) + [etek]
    n_kol = len(bol(boyun, omuz)) + len(bol(omuz, kol_u))
    acik = {i for i in range(n_kol + 1, n_kol + len(bol(kol_u, kol_a)))}  # kol ağzı dikilmez
    alt = bol(etek, (-etek[0], etek[1]))[1:]
    sol = [(-x, y) for x, y in sag[::-1]]
    dikis = [True if i not in acik else False for i in range(len(sag))]
    cevre = sag + alt + sol
    dikili = dikis + [False] * len(alt) + dikis[::-1]

    def yaka(derin):
        return [(-boyun[0] * math.cos(t), boyun[1] - derin * math.sin(t) ** 0.8) for t in (math.pi * i / 40 for i in range(1, 40))]

    def parca(derin):
        dis = cevre + yaka(derin)
        n, kenar = len(dis), []
        ys = [y for _, y in dis]
        ic, y, sira = [], min(ys), 0
        while y < max(ys):
            kes = sorted(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(dis, dis[1:] + dis[:1]) if (a[1] > y) != (b[1] > y))
            for x0, x1 in zip(kes[::2], kes[1::2]):
                x = -1.0 + (sira % 2) * aralik / 2
                while x < x1 - aralik * 0.6:
                    if x > x0 + aralik * 0.6:
                        ic.append((x + random.uniform(-1, 1) * aralik * 0.12, y + random.uniform(-1, 1) * aralik * 0.12))
                    x += aralik
            y, sira = y + aralik * 0.87, sira + 1
        ic = [p for p in ic if min((p[0] - a) ** 2 + (p[1] - b) ** 2 for a, b in dis) > (aralik * 0.55) ** 2]
        kenar = [(i, (i + 1) % n) for i in range(n)]
        v, _, f, *_ = delaunay_2d_cdt([Vector(p) for p in dis + ic], kenar, [], 1, 1e-6)
        assert len(v) == n + len(ic)
        return [tuple(p) for p in v], [tuple(q) for q in f]
    on, f_on = parca(0.17)
    arka, f_arka = parca(0.035)
    no, v, duz = {}, [], []

    def z(p, taban):
        return taban + 0.03 * noise.noise(Vector((p[0] * 3.2, p[1] * 2.2, taban * 20)))
    for i, p in enumerate(on):
        no["on", i] = len(v)
        ortak = i < len(cevre) and dikili[i]
        v.append((p[0], p[1], z(p, 0.045 if ortak else 0.065)))
        duz.append(p)
    for i, p in enumerate(arka):
        if i < len(cevre) and dikili[i]:
            no["arka", i] = no["on", i]
            continue
        no["arka", i] = len(v)
        v.append((p[0], p[1], z(p, 0.022)))
        duz.append(p)

    def yon(q, ust):
        a, b, c = (duz[i] for i in q)
        return q if ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0) == ust else q[::-1]
    f = [yon(tuple(no["on", i] for i in q), True) for q in f_on]
    f_a = [yon(tuple(no["arka", i] for i in q), False) for q in f_arka]
    o = orgu("tisort", v, f + f_a)
    en, ust, bas = 0.54, 0.40, 0.72
    k = o.data.uv_layers.new(name="tas")
    for yuz in o.data.polygons:
        for h in yuz.loop_indices:
            x, y = duz[o.data.loops[h].vertex_index]
            k.data[h].uv = ((x + en / 2) / en, (y - ust + bas) / bas) if yuz.index < len(f) else (-9, -9)
    s = bpy.context.scene
    fon = orgu("fon", [(-5, -5, 0), (5, -5, 0), (5, 5, 0), (-5, 5, 0)], [(0, 1, 2, 3)])
    c = fon.modifiers.new("c", "COLLISION")
    fon.collision.thickness_outer, fon.collision.cloth_friction = 0.004, 12
    if SAKLI and os.path.exists(SAKLI):  # kumaşın hesabı uzun sürer: ışık ve kamera denenirken yeniden yapılmaz
        o.data.vertices.foreach_set("co", array.array("f", open(SAKLI, "rb").read()))
    else:
        c = o.modifiers.new("kumas", "CLOTH")
        a = c.settings
        a.quality, a.mass, a.tension_stiffness, a.compression_stiffness, a.shear_stiffness, a.bending_stiffness = 8, 0.3, 15, 15, 5, 6
        a.shrink_min = -0.022
        c.collision_settings.use_self_collision, c.collision_settings.self_distance_min, c.collision_settings.distance_min = True, 0.005, 0.004
        c.point_cache.frame_end = 45
        for kare in range(1, 46):
            s.frame_set(kare)
        ag = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.clear()
        o.data = ag
        yer = array.array("f", [0.0] * 3 * len(ag.vertices))
        ag.vertices.foreach_get("co", yer)
        if SAKLI:
            open(SAKLI, "wb").write(yer.tobytes())
    # Benzetimden yalnız kırışıklar alınır: dikişleri büzüşür, kenarı titrer. Kenarların biçimini kalıp verir.
    yer = np.empty(3 * len(o.data.vertices), np.float32)
    o.data.vertices.foreach_get("co", yer)
    yer, duz2 = yer.reshape(-1, 3), np.array(duz, np.float32)
    kapali = np.array(cevre, np.float32)
    a, b = kapali[:-1], kapali[1:]  # yaka dışındaki kenar
    uzak = np.empty(len(duz2), np.float32)
    for i, q in enumerate(duz2):
        t = np.clip(((q - a) * (b - a)).sum(1) / ((b - a) ** 2).sum(1), 0, 1)
        uzak[i] = np.sqrt(((a + (b - a) * t[:, None] - q) ** 2).sum(1)).min()

    def ortala(nerede, neyin, deger, sigma):
        cikti = []
        for q in np.array_split(nerede, len(nerede) // 500 + 1):
            w = np.exp(-((q[:, None] - neyin[None]) ** 2).sum(2) / (2 * sigma * sigma)) + 1e-12
            cikti.append(w @ deger / w.sum(1, keepdims=True))
        return np.concatenate(cikti)
    sis = np.sin(np.minimum(uzak / 0.05, 1) * np.pi / 2)
    yeni = np.empty_like(yer)
    for dilim, kalinlik, taban in ((slice(0, len(on)), 0.022, 0.012), (slice(len(on), None), 0.008, 0.01)):
        d, e, y = duz2[dilim], yer[dilim], sis[dilim]
        kat = ortala(d, d, e[:, 2:], 0.014) - ortala(d, d, e[:, 2:], 0.16)
        gecis = np.clip(uzak[dilim] / 0.11, 0, 1)
        gecis = gecis * gecis * (3 - 2 * gecis)
        genel = ortala(d, d, e[:, :2] - d, 0.09)
        ince = (ortala(d, d, e[:, :2] - d, 0.02) - genel) * gecis[:, None]
        yeni[dilim, :2] = d + genel + ince * 0.007 / np.percentile(np.abs(ince), 99)  # baskı kıvrımla birlikte dalgalanır
        yeni[dilim, 2] = taban + kalinlik * y + (2.1 * kat[:, 0] * gecis if kalinlik > 0.02 else 0)
    o.data.vertices.foreach_set("co", yeni.ravel())
    seritler = []
    for ad, dilim, derin in (("on_yaka", slice(0, len(on)), 0.17), ("arka_yaka", slice(len(on), None), 0.035)):  # yaka bandı
        orta = np.array([(-boyun[0], boyun[1]), *yaka(derin), boyun], np.float32)
        yon2 = np.gradient(orta, axis=0)
        dik = np.stack([yon2[:, 1], -yon2[:, 0]], 1) / np.hypot(*yon2.T)[:, None]  # yakadan dışarı, gövdeye doğru
        enler = np.linspace(-0.004, 0.05, 9)
        noktalar = (orta[:, None] + dik[:, None] * enler[None, :, None]).reshape(-1, 2).astype(np.float32)
        kay = ortala(noktalar, duz2[dilim], yeni[dilim] - np.c_[duz2[dilim], np.zeros(len(duz2[dilim]))], 0.018)
        kabar = np.tile(0.003 + 0.004 * np.sqrt(np.clip(1 - np.linspace(-1, 1, 9) ** 2, 0, 1)), len(orta))
        n = len(enler)
        yz = [(i * n + j, i * n + j + 1, i * n + n + j + 1, i * n + n + j) for i in range(len(orta) - 1) for j in range(n - 1)]
        q = orgu(ad, [(x + k[0], y + k[1], k[2] + h) for (x, y), k, h in zip(noktalar.tolist(), kay.tolist(), kabar.tolist())], yz)
        k = q.data.uv_layers.new(name="tas")
        for h in k.data:
            h.uv = (-9, -9)
        m2 = q.modifiers.new("kalin", "SOLIDIFY")
        m2.thickness, m2.offset = 0.006, 0
        m2 = q.modifiers.new("ince", "SUBSURF")
        m2.levels = m2.render_levels = 2
        q.data.shade_smooth()
        seritler.append((q, "urun", 0))
    m = o.modifiers.new("ince", "SUBSURF")
    m.levels = m.render_levels = 2
    o.data.shade_smooth()
    kamera((0.0, -0.5, 5.6), (0.0, -0.04, 0), 92)
    isik((-3.2, 2.2, 1.9), (0, 0, 0), 155, 1.2)
    isik((2.5, -1.5, 3.5), (0, 0, 0), 30, 2.5)
    return [(fon, "fon", 0), (o, "urun", 0), *seritler]


def kumas(t):
    n, b = t.nodes, t.nodes["Principled BSDF"]
    g, k, c = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump"), n.new("ShaderNodeTexCoord")
    g.inputs["Scale"].default_value, g.inputs["Detail"].default_value = 160, 3
    k.inputs["Strength"].default_value, k.inputs["Distance"].default_value = 0.25, 0.004
    t.links.new(c.outputs["Object"], g.inputs["Vector"])
    t.links.new(g.outputs["Fac"], k.inputs["Height"])
    t.links.new(k.outputs["Normal"], b.inputs["Normal"])


URUNLER = {"tisort": tisort, "kupa": kupa, "telefon": telefon, "kutu": kutu_urun, "tabela": tabela}


# ---------- katmanlar ----------

def malzeme(ad, renk, parlak):
    m = bpy.data.materials.new(ad)
    m.use_nodes = True
    n = m.node_tree.nodes["Principled BSDF"]
    n.inputs["Base Color"].default_value = (*(renk,) * 3, 1)
    n.inputs["Roughness"].default_value = 0.12 if parlak >= 1 else 0.08 if parlak == 0.7 else 0.35
    n.inputs["Specular IOR Level"].default_value = min(parlak, 0.5)
    if not parlak:
        n.inputs["Roughness"].default_value = 1
    return m, m.node_tree


def puruz(t, tur):
    """Duvar sıvası ve kumaş dokusu."""
    n, b = t.nodes, t.nodes["Principled BSDF"]
    g, k = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    if tur == "duvar":
        g.inputs["Scale"].default_value, g.inputs["Detail"].default_value, k.inputs["Strength"].default_value, k.inputs["Distance"].default_value = 9, 9, 0.35, 0.03
    c = n.new("ShaderNodeTexCoord")
    t.links.new(c.outputs["Object"], g.inputs["Vector"])
    t.links.new(g.outputs["Fac"], k.inputs["Height"])
    t.links.new(k.outputs["Normal"], b.inputs["Normal"])


def yayan(m, renk):
    """Işıksız düz renk; renk bir üçlü ya da "uv"."""
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    e, c = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
    t.links.new(e.outputs[0], c.inputs["Surface"])
    if renk != "uv":
        e.inputs["Color"].default_value = (*renk, 1)
        return m
    uv, ayir, bir, carp = (t.nodes.new("ShaderNode" + x) for x in ("UVMap", "SeparateXYZ", "CombineXYZ", "VectorMath"))
    uv.uv_map, carp.operation = "tas", "SCALE"
    t.links.new(uv.outputs[0], ayir.inputs[0])
    son = None
    for eksen in (0, 1):
        for tur, sinir in (("GREATER_THAN", 0.0), ("LESS_THAN", 1.0)):
            k = t.nodes.new("ShaderNodeMath")
            k.operation = tur
            k.inputs[1].default_value = sinir - 1e-5 if sinir == 0 else 1 + 1e-5
            t.links.new(ayir.outputs[eksen], k.inputs[0])
            if son:
                c2 = t.nodes.new("ShaderNodeMath")
                c2.operation = "MULTIPLY"
                t.links.new(son.outputs[0], c2.inputs[0])
                t.links.new(k.outputs[0], c2.inputs[1])
                k = c2
            son = k
        t.links.new(ayir.outputs[eksen], bir.inputs[eksen])
    bir.inputs[2].default_value = 1
    t.links.new(bir.outputs[0], carp.inputs[0])
    t.links.new(son.outputs[0], carp.inputs["Scale"])
    t.links.new(carp.outputs[0], e.inputs["Color"])
    return m


def ciz(ad, klasor, oran, ornek=96):
    s = temizle()
    L = URUNLER[ad]()
    s.render.resolution_x, s.render.resolution_y = round(EN * oran), round(BOY * oran)
    d = s.world
    d.use_nodes = True
    zemin_isik = next(n for n in d.node_tree.nodes if n.type == "BACKGROUND")
    zemin_isik.inputs[0].default_value = (1, 1, 1, 1)

    def tak(o, m):
        o.data.materials.clear()
        o.data.materials.append(m)

    def yaz(tur, n, gurultu=True):
        s.cycles.samples, s.cycles.use_denoising = n, gurultu
        s.render.filepath = f"{klasor}/{ad}-{tur}.exr"
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(os.path.abspath(s.render.filepath))
        im.colorspace_settings.name = "Non-Color"
        a = np.empty(im.size[0] * im.size[1] * im.channels, np.float32)
        im.pixels.foreach_get(a)
        np.save(f"{klasor}/{ad}-{tur}.npy", a.reshape(im.size[1], im.size[0], -1)[::-1, :, :3])
    guc = 0.35 if ad != "tabela" else 0.25
    zemin_isik.inputs[1].default_value = guc
    s.cycles.max_bounces = 6
    for tur, renk in (("isik", 0.8), ("parlak", 0.0)):
        for o, t, p in L:
            m, agac = malzeme(tur, renk if t != "koyu" else 0.0 if tur == "parlak" else 0.02, 0 if tur == "isik" else p)
            if ad == "tabela" and t == "fon":
                puruz(agac, "duvar")
            if ad == "tisort" and t != "fon":
                kumas(agac)
            tak(o, m)
        yaz(tur, ornek)
    zemin_isik.inputs[1].default_value = 0
    s.cycles.max_bounces = 0
    for i in bpy.data.lights:
        i.energy = 0
    for tur in ("harita", "urun"):
        for o, t, _ in L:
            if tur == "harita":
                renk = "uv" if o.type == "MESH" and o.data.uv_layers else (0, 0, 0)
            else:
                renk = {"urun": (1, 0, 0), "ekran": (0, 1, 0), "koyu": (0, 0, 1)}.get(t, (0, 0, 0))
            tak(o, yayan(bpy.data.materials.new(tur), renk))
        yaz(tur, 24, False)


if __name__ == "__main__":
    ciz(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 1.0, int(sys.argv[4]) if len(sys.argv) > 4 else 96)
