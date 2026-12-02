"""Tiling floor texture for the Forts theme (Assets/Art/IceTheme/FortGround.png, repeats every 10 m), numpy + Pillow:

    python Tools/IceArt/forts_tex.py

A summer meadow in a canyon: short green grass in lighter and darker patches, worn earth where boots trod it, short
grass strokes, clover dots, small pebbles, a few tiny flowers. Kept calm (it is the background of every fight).
Written only when its bytes change (Unity keeps imported textures mapped)."""
import numpy as np, math, os, random, io
from PIL import Image
_HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('ICE_OUT') or os.path.join(_HERE, '..', '..', 'Assets', 'Art', 'IceTheme')
N = 512
y, x = np.mgrid[0:N, 0:N] / N

def tile_noise(kmax, amp_fall=1.0, seed=0):
    r = np.random.RandomState(seed); f = np.zeros((N, N))
    for kx in range(-kmax, kmax + 1):
        for ky in range(-kmax, kmax + 1):
            if kx == 0 and ky == 0: continue
            a = r.normal() / (math.hypot(kx, ky) ** amp_fall)
            f += a * np.cos(2 * math.pi * (kx * x + ky * y) + r.uniform(0, 2 * math.pi))
    f -= f.min(); f /= f.max(); return f

def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1); return t * t * (3 - 2 * t)

def save(arr, name):
    im = Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8))
    b = io.BytesIO(); im.save(b, 'PNG'); data = b.getvalue()
    p = os.path.join(OUT, name)
    if os.path.exists(p) and open(p, 'rb').read() == data: return
    open(p, 'wb').write(data)

rnd = random.Random(23)
n1 = tile_noise(4, 1.2, 301); n2 = tile_noise(12, 0.9, 302); n3 = tile_noise(30, 0.7, 303)
g_light = np.array([0.56, 0.72, 0.34]); g_dark = np.array([0.40, 0.58, 0.26])
col = g_dark + (g_light - g_dark) * smooth(0.6 * n1 + 0.4 * n2, 0.25, 0.8)[..., None]
col = col * (1 + 0.06 * (n3[..., None] - 0.5))
# worn earth patches (trodden), soft edges, a little darker rim
worn = smooth(tile_noise(6, 1.15, 304) * 0.7 + n2 * 0.3, 0.74, 0.8) * 0.75   # a few soft trodden patches (more read as a pattern: the texture repeats every 10 m)
earth = np.array([0.62, 0.60, 0.38]) * (1 + 0.08 * (n3[..., None] - 0.5))
col = col * (1 - worn[..., None]) + earth * worn[..., None]
rim = smooth(worn, 0.05, 0.3) * (1 - smooth(worn, 0.4, 0.8))
col = col * (1 - 0.1 * rim[..., None])
a = col.copy()
# grass strokes: short blades, lighter and darker greens, not on the worn earth
blades = [(0.62, 0.78, 0.38), (0.48, 0.66, 0.30), (0.70, 0.82, 0.44), (0.36, 0.52, 0.22)]
for k in range(52000):
    px, py = rnd.randrange(N), rnd.randrange(N)
    if rnd.random() < worn[py, px] * 1.4: continue
    c = np.array(rnd.choice(blades)); ang = rnd.uniform(-0.9, 0.9) - math.pi / 2; L = rnd.randint(2, 5)
    for t in range(L):
        qx = int(round(px + math.cos(ang) * t)) % N; qy = int(round(py + math.sin(ang) * t)) % N
        a[qy, qx] = a[qy, qx] * 0.35 + c * 0.65
# clover clusters: small round darker-green dots in groups
for k in range(160):
    cx, cy = rnd.randrange(N), rnd.randrange(N)
    if worn[cy, cx] > 0.3: continue
    for j in range(rnd.randint(5, 12)):
        px = (cx + rnd.randint(-7, 7)) % N; py = (cy + rnd.randint(-7, 7)) % N
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            a[(py + dy) % N, (px + dx) % N] = np.array([0.34, 0.56, 0.26])
# tiny flowers (white, yellow), sparse
for k in range(260):
    px, py = rnd.randrange(N), rnd.randrange(N)
    if worn[py, px] > 0.2: continue
    c = np.array(rnd.choice([(0.97, 0.96, 0.88), (0.98, 0.86, 0.32), (0.97, 0.96, 0.88)]))
    a[py, px] = c; a[py, (px + 1) % N] = c * 0.9
# pebbles on the worn earth
for k in range(900):
    px, py = rnd.randrange(N), rnd.randrange(N)
    if worn[py, px] < 0.5: continue
    c = rnd.choice([(0.86, 0.82, 0.74), (0.62, 0.58, 0.54), (0.76, 0.68, 0.58)])
    a[py, px] = c
    if rnd.random() < 0.5: a[py, (px + 1) % N] = c; a[(py + 1) % N, (px + 1) % N] = np.array(c) * 0.75
save(np.clip(a, 0, 1), 'FortGround.png')
print('ok')
