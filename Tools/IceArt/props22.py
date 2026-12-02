"""Forts theme ("Rival Forts", 2 Dec 2026): two rival 1960s-70s outposts facing each other across a shallow creek in a
meadow canyon. An original setting (Tho asked for a two-forts map; it is NOT a copy of any existing game's level):
the RED half is a frontier timber stockade (pointed log palisades with red-painted tips, red crates, log piles,
wooden barrels, split-rail fences, wooden lamp poles), the BLUE half a poured-concrete bunker post (formwork concrete
with blue enamelled steel parapets, riveted blue steel boxes, drum racks, a generator, pipe guard rails, steel lamp
posts, searchlights). The middle is a creek crossed by two plank footbridges whose halves each team painted its own
colour, and stepping stones. Same palette as the other themes; incandescent lamp glass in slot 1 (glow).

Red walls ('#'): StockadeWall, RedCrateStack, LogPile.      Blue walls ('#'): BunkerBlock, SteelCrates, DrumRack.
Red small ('x'): RedBarrels, RedCrate.                       Blue small ('x'): BlueDrums, Generator.
Red fence ('f'): RailFence.                                  Blue fence ('f'): GuardRail.
Red tall ('t'): TimberLamp, FirTree.                         Blue tall ('t'): SteelLamp, Searchlight.
Bush ('b'): MeadowGrass. Decor: PebblePatch, Wildflowers, BankRocks. Creek: PlankBridge, CreekStones.
Border: StockadeBorderA/B/C (red end), BunkerBorderA/B/C (blue end), CanyonRockA/B/C (by the creek).
Gates: RedFortGate, BlueFortGate. Backdrop: Blockhouse, WatchTower (+ FirTree, CanyonRock)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from common import *
from props3 import blob
from props7 import tube
from props8 import Kit, rbox, sphere
from props16 import SKit
from props20 import bezier, pad, UP, disc_facing
from props21 import hip_roof
import grass

# ------------------------------------------------------------------ colours (by facing, never by the light)
def redp(f): return 'xmas_red_dark' if f.normal.z < -0.4 else 'red'                 # red barn paint
def bluep(f): return 'lapis' if f.normal.z < -0.4 else 'ice_deep'                    # blue enamel
def steelp(f): return 'black' if f.normal.z < -0.4 else 'stone_dark'               # dark painted steel
def drump(f): return 'stone_dark' if f.normal.z < -0.4 else 'metal'                  # bare grey steel drums
def enamelp(f): return 'pine_dark' if f.normal.z < -0.4 else 'enamel'               # 1960s machine-green enamel
def conc(f):                                                                          # poured concrete
    n = f.normal
    if n.z > 0.5: return 'ash'
    return 'basalt' if n.z < -0.5 else 'metal'
def woodc(f): return 'wood_dark' if f.normal.z < -0.4 else 'wood'
def steel(f): return 'stone_dark' if f.normal.z < -0.4 else 'metal'
def dirt(f): return 'khaki' if f.normal.z > 0.5 else 'sandstone_dark'
def rockc(f):
    """canyon rock: grass on what faces up, warm sandstone sides with darker streaks, dark underneath"""
    n = f.normal
    if n.z > 0.62: return 'palm'
    if n.z < -0.35: return 'basalt'
    c = f.calc_center_median()
    return 'sandstone_dark' if noise.noise(c * 0.9 + Vector((1.7, 4.2, 0.3))) > 0.15 else 'bone_dark'
def stonec(f):
    n = f.normal
    if n.z > 0.6: return 'ash'
    return 'bone_dark' if n.z > -0.3 else 'basalt'

def lumpy(bm, loc, scale, seed):
    """a smooth rounded boulder: an icosphere with soft noise lumps (no per-vertex jitter: that read as low-poly),
    flattened where it meets the ground"""
    vs = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0, matrix=Matrix())['verts']
    o = Vector((seed * 1.37 % 17.0, seed * 2.11 % 13.0, seed * 0.73 % 11.0))
    for v in vs:
        kk = 1.0 + 0.16 * noise.noise(v.co * 1.4 + o) + 0.05 * noise.noise(v.co * 3.7 + o)
        v.co = v.co * kk
    bmesh.ops.transform(bm, matrix=Matrix.Translation(loc) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1)), verts=vs)
    for v in vs:
        if v.co.z < 0: v.co.z = 0

def endc(axis, bark=woodc, cut='wood_light'):
    """a log / plank: the sawn ends (faces along its axis) light, the rest bark"""
    a = axis.normalized()
    return lambda f: cut if abs(f.normal.dot(a)) > 0.85 else bark(f)

def skirt(k, sx, sy, seed, h=0.04, x=0.0, y=0.0):
    """trodden earth round the foot of a piece"""
    k.add(lambda bm: blob(bm, 1.0, (x, y, 0), (sx, sy, h), 3, 0.02, seed), dirt)

def cube(bm, center, size, rot=None):
    M = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((size[0], size[1], size[2], 1))
    return bmesh.ops.create_cube(bm, size=1.0, matrix=M)['verts']

def log(k, a, b, r, segs=10, bark=woodc, cut='wood_light'):
    a = Vector(a); b = Vector(b)
    k.add(lambda bm: tube(bm, [a, (a + b) / 2, b], r, r * 0.96, segs), endc(b - a, bark, cut))

def stake(k, x, y, r, h, tip, seed, segs=8):
    """a palisade log sharpened to a point, the point painted (tip colour)"""
    rr = random.Random(seed)
    w = lambda i, kk, rad, z: (rad * (1 + 0.05 * math.sin(i * 2.3 + seed)), z)
    def col(f, h=h):
        return tip if f.calc_center_median().z > h + 0.02 else woodc(f)
    k.add(lambda bm: lathe(bm, [(r * 1.03, 0.0), (r, h * 0.5), (r * 0.97, h), (r * 0.45, h + r * 1.1), (0.0, h + r * 2.3)], segs, w, rr.uniform(0, 1), Matrix.Translation((x, y, 0))), col)

def rivets(k, pts, r=0.022, col='metal'):
    for p in pts:
        k.add(lambda bm, p=p: sphere(bm, r, p, (1, 1, 0.6), 1), col)

def lamp_glass(k, p, r=0.09):
    """an incandescent bulb (glows: slot 1)"""
    k.add(lambda bm: sphere(bm, r, p, (1, 1, 1.25), 2), 'lamp_warm', glow=True)

def pennant(k, x, y, z, L, H, col='red', yaw=0.0, droop=0.15):
    """a triangular pennant on a pole, two-sided, a little wave"""
    def build(bm):
        R = Matrix.Rotation(yaw, 3, 'Z')
        pts = []
        for i in range(7):
            t = i / 6
            pts.append((t, Vector((t * L, 0.06 * math.sin(t * 6.0), 0))))
        for side in (-1, 1):   # two sheets 1 cm apart (Unity culls back faces)
            top, bot = [], []
            off = Vector((0, side * 0.005, 0))
            for t, p in pts:
                h = H * (1 - t)
                top.append(bm.verts.new(Vector((x, y, z)) + R @ (p + off + Vector((0, 0, -droop * t)))))
                bot.append(bm.verts.new(Vector((x, y, z)) + R @ (p + off + Vector((0, 0, -h - droop * t)))))
            for i in range(6):
                if side > 0: bm.faces.new((top[i], top[i + 1], bot[i + 1], bot[i]))
                else: bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    k.add(build, col)

# ------------------------------------------------------------------ crates, barrels, drums
def crate(k, s, loc, yaw, body, trim, style='wood'):
    """a crate of side s standing on loc: body colour + corner battens and bands (style 'wood': diagonal braces;
    'steel': ribs, rivets, handles)"""
    x, y, z = loc
    R = Matrix.Rotation(yaw, 4, 'Z')
    C = lambda dx, dy, dz: Vector((x, y, z)) + (R.to_3x3() @ Vector((dx, dy, dz)))
    k.add(lambda bm: rbox(bm, (s, s, s), (x, y, z), 0.025, yaw, 1), body)
    e = s / 2 - 0.03
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.add(lambda bm, sx=sx, sy=sy: cube(bm, C(sx * e, sy * e, s / 2), (0.08, 0.08, s + 0.005), R), trim)
    for zz in (0.05, s - 0.1):
        for a in range(4):   # bands round the sides (not over the top: the top keeps the body colour from above)
            ra = Matrix.Rotation(yaw + a * math.pi / 2, 4, 'Z')
            k.add(lambda bm, zz=zz, ra=ra: cube(bm, Vector((x, y, z + zz)) + ra.to_3x3() @ Vector((0, -s / 2 - 0.006, 0)), (s - 0.04, 0.03, 0.07), ra), trim)
    if style == 'wood':
        seam = 'wood_dark'
        for a in range(4):   # board joints on the sides
            ra = Matrix.Rotation(yaw + a * math.pi / 2, 4, 'Z')
            for zz in (s * 0.36, s * 0.62):
                k.add(lambda bm, ra=ra, zz=zz: cube(bm, Vector((x, y, z + zz)) + ra.to_3x3() @ Vector((0, -s / 2 - 0.002, 0)), (s - 0.1, 0.012, 0.018), ra), seam)
        for o in (-s / 6, s / 6):   # and across the lid
            k.add(lambda bm, o=o: cube(bm, C(o, 0, s + 0.002), (0.018, s - 0.1, 0.012), R), seam)
        for a in range(4):
            ra = Matrix.Rotation(yaw + a * math.pi / 2, 4, 'Z')
            M = ra @ Matrix.Rotation(math.pi / 4 * (1 if a % 2 else -1), 4, 'Y')
            k.add(lambda bm, ra=ra, M=M: cube(bm, Vector((x, y, z + s / 2)) + ra.to_3x3() @ Vector((0, -s / 2 - 0.01, 0)), (s * 1.18, 0.025, 0.07), M), trim)
    else:
        for a in range(4):
            ra = Matrix.Rotation(yaw + a * math.pi / 2, 4, 'Z')
            for zz in (s * 0.38, s * 0.62):   # pressed ribs
                k.add(lambda bm, ra=ra, zz=zz: cube(bm, Vector((x, y, z + zz)) + ra.to_3x3() @ Vector((0, -s / 2 - 0.01, 0)), (s - 0.16, 0.02, 0.045), ra), trim)
            if a % 2 == 0:   # a handle on two sides
                k.add(lambda bm, ra=ra: cube(bm, Vector((x, y, z + s * 0.78)) + ra.to_3x3() @ Vector((0, -s / 2 - 0.035, 0)), (s * 0.3, 0.04, 0.035), ra), 'metal')
        rivets(k, [C(sx * (s / 2 - 0.08), sy * (s / 2 + 0.005), s - 0.065) for sx in (-1, 1) for sy in (-1, 1)], 0.018)

def barrel(k, x, y, z, r, h, staves, hoops, lid='wood_light'):
    k.add(lambda bm: lathe(bm, [(r * 0.86, 0.0), (r, h * 0.25), (r * 1.06, h * 0.5), (r, h * 0.75), (r * 0.86, h), (0.0, h)], 14, None, 0, Matrix.Translation((x, y, z))),
          lambda f: lid if f.normal.z > 0.8 else staves(f))
    for t in (0.12, 0.34, 0.66, 0.88):
        rr = r * (0.86 + 0.2 * math.sin(math.pi * t) * 0.97)
        k.add(lambda bm, t=t, rr=rr: lathe(bm, [(rr + 0.012, h * t - 0.025), (rr + 0.018, h * t), (rr + 0.012, h * t + 0.025)], 14, None, 0, Matrix.Translation((x, y, z))), hoops)

def drum(k, x, y, z, r, h, body, rib, rot=None):
    """a steel oil drum (two rolling ribs, a rim at each end, bung on the lid)"""
    M = Matrix.Translation((x, y, z)) @ (rot or Matrix())
    k.add(lambda bm: lathe(bm, [(r * 0.97, 0.0), (r, 0.03), (r, h - 0.03), (r * 0.97, h), (0.0, h - 0.01)], 16, None, 0, M), lambda f: 'metal' if abs((M.inverted().to_3x3() @ f.normal).z) > 0.8 else body(f))
    for t in (0.33, 0.66):
        k.add(lambda bm, t=t: lathe(bm, [(r + 0.005, h * t - 0.02), (r + 0.02, h * t), (r + 0.005, h * t + 0.02)], 16, None, 0, M), rib)
    k.add(lambda bm: lathe(bm, [(0.035, h - 0.01), (0.035, h + 0.015), (0.0, h + 0.015)], 8, None, 0, M @ Matrix.Translation((r * 0.55, 0, 0))), 'stone_dark')

# ------------------------------------------------------------------ red walls
def build_stockadewall(seed=4001):
    """a section of the stockade: pointed logs (bare wood, freshly cut points) side by side, a ledger plank
    bolted across front and back, two raking braces behind, trodden earth at the foot"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'black', 'khaki', 'sandstone_dark'])
    n = 7
    for i in range(n):
        x = -0.63 + i * 1.26 / (n - 1)
        stake(k, x, rnd.uniform(-0.015, 0.015), 0.105, rnd.uniform(1.62, 1.82), 'wood_light', seed + i)
    for y in (-0.13, 0.13):
        k.add(lambda bm, y=y: rbox(bm, (1.5, 0.05, 0.2), (0, y, 1.0), 0.015, 0, 1), lambda f: 'wood_dark' if f.normal.z < -0.4 else 'wood_light')
        rivets(k, [Vector((x, y * 1.22, 1.1)) for x in (-0.53, 0.0, 0.53)], 0.025, 'black')
    for x in (-0.45, 0.45):   # braces behind (+Y)
        k.add(lambda bm, x=x: tube(bm, [Vector((x, 0.62, 0.0)), Vector((x, 0.16, 1.15))], 0.05, 0.05, 6), endc(Vector((0, -0.46, 1.15))))
    skirt(k, 0.85, 0.5, seed)
    return k.obj('StockadeWall')

def woodbox(tone):
    """bare wooden crate boards: tone 'wood' or 'wood_light', darker underneath (Tho, 2 Dec 2026: plain wooden crates,
    not red-painted ones)"""
    return lambda f: 'wood_dark' if f.normal.z < -0.4 else tone

def build_woodcrates(seed=4011):
    """plain wooden crates (two wood tones) with darker battens and braces, four on the ground, two on top (both
    halves: Tho, 2 Dec 2026, no team colours on the props in the arena)"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_light', 'wood_dark', 'khaki', 'sandstone_dark'])
    s = 0.68
    tones = ['wood_light', 'wood', 'wood', 'wood_light', 'wood', 'wood_light']
    for i, (x, y) in enumerate([(-0.36, -0.36), (0.36, -0.36), (-0.36, 0.36), (0.36, 0.36)]):
        crate(k, s, (x + rnd.uniform(-0.02, 0.02), y + rnd.uniform(-0.02, 0.02), 0.0), rnd.uniform(-0.06, 0.06), woodbox(tones[i]), 'wood_dark')
    crate(k, s, (-0.3, -0.18, s), rnd.uniform(-0.15, 0.15), woodbox(tones[4]), 'wood_dark')
    crate(k, s, (0.34, 0.25, s), rnd.uniform(-0.15, 0.15), woodbox(tones[5]), 'wood_dark')
    skirt(k, 0.85, 0.85, seed)
    return k.obj('WoodCrates')

def build_logpile(seed=4021):
    """a crib-stacked pile of logs between stakes, a canvas tarp lashed over the top"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'khaki', 'sandstone_dark'])
    r = 0.165
    for row in range(5):
        for i in range(4):
            y = -0.5 + i * 0.335 + (0.02 if row % 2 else -0.02)
            z = r + row * 0.32
            L = 1.42 + rnd.uniform(-0.06, 0.06); dx = rnd.uniform(-0.04, 0.04)
            cut = 'wood_light'
            log(k, (-L / 2 + dx, y, z), (L / 2 + dx, y, z), r * rnd.uniform(0.92, 1.05), 10, woodc, cut)
    for x in (-0.48, 0.48):
        for y in (-0.72, 0.72):
            stake(k, x, y, 0.06, 1.55, 'wood_light', seed + int(x * 10 + y * 100), 6)
    def tarp(bm):   # a canvas tarp thrown over the top logs, hanging down the long sides, lashed with rope
        nx, ny = 8, 10; W, D = 1.25, 1.55
        def pt(i, j):
            x = -W / 2 + W * i / nx; y = -D / 2 + D * j / ny
            u = abs(y) / (D / 2)
            z = 1.67 - (0.0 if u < 0.62 else (u - 0.62) / 0.38 * 0.55) + 0.025 * math.sin(i * 1.7 + j * 0.9)
            yy = y if u < 0.62 else math.copysign(0.62 * D / 2 + (u - 0.62) / 0.38 * 0.18, y)
            return Vector((x, yy, z))
        top = {(i, j): bm.verts.new(pt(i, j)) for i in range(nx + 1) for j in range(ny + 1)}
        bot = {(i, j): bm.verts.new(pt(i, j) - Vector((0, 0, 0.012))) for i in range(nx + 1) for j in range(ny + 1)}   # its underside (Unity culls back faces)
        for i in range(nx):
            for j in range(ny):
                bm.faces.new((top[i, j], top[i + 1, j], top[i + 1, j + 1], top[i, j + 1]))
                bm.faces.new((bot[i, j + 1], bot[i + 1, j + 1], bot[i + 1, j], bot[i, j]))
    k.add(tarp, lambda f: 'khaki' if f.normal.z > -0.2 else 'sandstone_dark')
    for x in (-0.45, 0.45):
        k.add(lambda bm, x=x: tube(bm, [Vector((x, -0.75, 1.15)), Vector((x, -0.5, 1.68)), Vector((x, 0.5, 1.68)), Vector((x, 0.75, 1.15))], 0.018, 0.018, 6), 'khaki')
    skirt(k, 0.85, 0.85, seed)
    return k.obj('LogPile')

# ------------------------------------------------------------------ blue walls
def build_bunkerblock(seed=4031):
    """a block of poured concrete: board-formwork seams, a firing slit, chamfered edges, a dark steel cap
    with rivets"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'stone', 'ice_deep', 'lapis', 'black', 'khaki', 'sandstone_dark'])
    k.add(lambda bm: rbox(bm, (1.46, 1.1, 1.55), (0, 0, 0), 0.07, 0, 1), conc)
    for z in (0.3, 0.62, 0.94, 1.26):   # formwork seams
        k.add(lambda bm, z=z: rbox(bm, (1.47, 1.11, 0.03), (0, 0, z), 0.005, 0, 1), 'stone')
    for y in (-1, 1):   # firing slits
        k.add(lambda bm, y=y: rbox(bm, (0.62, 0.04, 0.11), (0, y * 0.54, 1.05), 0.01, 0, 1), 'black')
    k.add(lambda bm: rbox(bm, (1.5, 1.16, 0.14), (0, 0, 1.55), 0.03, 0, 1), steelp)
    rivets(k, [Vector((x, y * 0.585, 1.62)) for x in (-0.6, -0.2, 0.2, 0.6) for y in (-1, 1)], 0.022, 'black')
    skirt(k, 0.85, 0.7, seed)
    return k.obj('BunkerBlock')

def build_drumrack(seed=4051):
    """a steel rack of two shelves holding oil drums on their sides"""
    rnd = random.Random(seed)
    k = Kit(['metal', 'stone_dark', 'ice_deep', 'lapis', 'khaki', 'sandstone_dark'])
    for x in (-0.68, 0.68):
        for y in (-0.4, 0.4):
            k.add(lambda bm, x=x, y=y: rbox(bm, (0.07, 0.07, 1.7), (x, y, 0), 0.01, 0, 1), steel)
    for z in (0.12, 0.88):
        for y in (-0.36, 0.36):
            k.add(lambda bm, z=z, y=y: rbox(bm, (1.42, 0.06, 0.08), (0, y, z), 0.01, 0, 1), steel)
    k.add(lambda bm: rbox(bm, (1.46, 0.9, 0.07), (0, 0, 1.64), 0.01, 0, 1), steel)
    rot = Matrix.Rotation(math.pi / 2, 4, 'Y')
    for z in (0.5, 1.26):
        for x in (-0.34, 0.34):
            drum(k, x - 0.43, 0.0, z, 0.3, 0.86, drump, 'stone_dark', rot)
    skirt(k, 0.85, 0.6, seed)
    return k.obj('DrumRack')

# ------------------------------------------------------------------ small cover
def build_woodbarrels(seed=4061):
    """three wooden barrels, black iron hoops"""
    rnd = random.Random(seed)
    k = Kit(['red', 'xmas_red_dark', 'black', 'wood_light', 'khaki', 'sandstone_dark'])
    for x, y, h in [(-0.27, -0.12, 0.9), (0.28, -0.1, 0.84), (0.0, 0.33, 0.95)]:
        barrel(k, x, y, 0.0, 0.27, h, lambda f: 'wood_dark' if f.normal.z < -0.4 else 'wood', 'black')
    skirt(k, 0.7, 0.65, seed)
    return k.obj('WoodBarrels')

def build_woodcrate(seed=4071):
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_light', 'wood_dark', 'khaki', 'sandstone_dark'])
    crate(k, 0.8, (0.0, 0.0, 0.0), 0.08, woodbox('wood_light'), 'wood_dark')
    crate(k, 0.45, (0.08, -0.05, 0.8), -0.35, woodbox('wood'), 'wood_dark')
    skirt(k, 0.7, 0.7, seed)
    return k.obj('WoodCrate')

def build_steeldrums(seed=4081):
    rnd = random.Random(seed)
    k = Kit(['ice_deep', 'lapis', 'metal', 'stone_dark', 'khaki', 'sandstone_dark'])
    drum(k, -0.26, -0.1, 0.0, 0.29, 0.9, drump, 'stone_dark')
    drum(k, 0.3, -0.05, 0.0, 0.29, 0.9, drump, 'stone_dark')
    drum(k, 0.0, 0.42, 0.0, 0.2, 0.55, enamelp, 'pine_dark')
    skirt(k, 0.7, 0.65, seed)
    return k.obj('SteelDrums')

def build_generator(seed=4091):
    """a 1960s field generator on skids: a machine-green enamelled cabinet, louvred side, round gauges, exhaust stack"""
    rnd = random.Random(seed)
    k = Kit(['ice_deep', 'lapis', 'metal', 'stone_dark', 'cream', 'black', 'khaki', 'sandstone_dark'])
    for y in (-0.3, 0.3):
        k.add(lambda bm, y=y: rbox(bm, (1.3, 0.1, 0.1), (0, y, 0), 0.02, 0, 1), steel)
    k.add(lambda bm: rbox(bm, (1.2, 0.78, 0.85), (0, 0, 0.1), 0.05, 0, 1), enamelp)
    for i in range(6):   # louvres on the front
        k.add(lambda bm, i=i: rbox(bm, (0.5, 0.03, 0.035), (-0.25, -0.4, 0.3 + i * 0.08), 0.005, 0, 1), 'pine_dark')
    for j, x in enumerate((0.2, 0.42)):   # gauges: a black bezel round a cream dial
        M = Matrix.Translation((x, -0.39, 0.68)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
        k.add(lambda bm, M=M: lathe(bm, [(0.085, 0.0), (0.085, 0.03), (0.068, 0.03), (0.068, 0.02), (0.0, 0.02)], 14, None, 0, M),
              lambda f: 'cream' if f.normal.y < -0.9 and f.calc_center_median().y > -0.415 else 'black')
    k.add(lambda bm: tube(bm, [Vector((0.4, 0.2, 0.9)), Vector((0.4, 0.2, 1.35))], 0.06, 0.06, 10), steel)
    k.add(lambda bm: lathe(bm, [(0.09, 1.35), (0.09, 1.4), (0.0, 1.4)], 10, None, 0, Matrix.Translation((0.4, 0.2, 0))), 'stone_dark')
    k.add(lambda bm: rbox(bm, (0.5, 0.08, 0.05), (-0.25, 0.0, 0.95), 0.01, 0, 1), 'metal')   # lifting handle
    skirt(k, 0.8, 0.6, seed)
    return k.obj('Generator')

# ------------------------------------------------------------------ fences
def build_railfence(seed=4101):
    """a post-and-rail fence: two square posts with pointed caps, three rails"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'khaki', 'sandstone_dark'])
    for x in (-0.66, 0.66):
        k.add(lambda bm, x=x: rbox(bm, (0.14, 0.14, 1.0), (x, 0, 0), 0.015, rnd.uniform(-0.05, 0.05), 1), woodc)
        k.add(lambda bm, x=x: lathe(bm, [(0.09, 1.0), (0.1, 1.04), (0.0, 1.14)], 4, None, math.pi / 4, Matrix.Translation((x, 0, 0))), 'wood_light')
    for z in (0.3, 0.58, 0.86):
        k.add(lambda bm, z=z: rbox(bm, (1.55, 0.06, 0.12), (0, -0.09, z - 0.06), 0.015, rnd.uniform(-0.02, 0.02), 1), lambda f: 'wood_dark' if f.normal.z < -0.4 else 'wood_light')
    skirt(k, 0.85, 0.3, seed)
    return k.obj('RailFence')

def build_guardrail(seed=4111):
    """a steel pipe guard rail: posts on concrete footings, two steel pipe rails, a kick plate"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'ice_deep', 'lapis', 'stone_dark', 'khaki', 'sandstone_dark'])
    k.add(lambda bm: rbox(bm, (1.5, 0.34, 0.22), (0, 0, 0), 0.04, 0, 1), conc)
    for x in (-0.62, 0.0, 0.62):
        k.add(lambda bm, x=x: tube(bm, [Vector((x, 0, 0.2)), Vector((x, 0, 1.0))], 0.045, 0.045, 10), steelp)
        k.add(lambda bm, x=x: sphere(bm, 0.055, (x, 0, 1.0), (1, 1, 0.8), 1), 'stone_dark')
    for z in (0.55, 0.95):
        k.add(lambda bm, z=z: tube(bm, [Vector((-0.75, 0, z)), Vector((0.75, 0, z))], 0.04, 0.04, 10), steelp)
    k.add(lambda bm: rbox(bm, (1.48, 0.04, 0.22), (0, -0.06, 0.22), 0.01, 0, 1), steelp)
    skirt(k, 0.85, 0.3, seed)
    return k.obj('GuardRail')

# ------------------------------------------------------------------ tall
def build_timberlamp(seed=4121):
    """a wooden lamp pole: a tarred pole on a stone footing, a cross arm with two porcelain insulators, a green enamel
    shade over a bare bulb, iron step pegs"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'cream', 'black', 'ash', 'bone_dark', 'basalt', 'snow'])
    for j in range(5):
        a = j * 1.3; k.add(lambda bm, a=a, j=j: blob(bm, 1.0, (math.cos(a) * 0.22, math.sin(a) * 0.22, 0.06), (0.14, 0.12, 0.1), 1, 0.02, seed + j), stonec)
    log(k, (0, 0, 0), (0, 0, 3.4), 0.1, 10, lambda f: 'wood_dark', 'wood')
    k.add(lambda bm: rbox(bm, (1.0, 0.1, 0.1), (0, 0, 3.0), 0.015, 0, 1), woodc)
    for x in (-0.42, 0.42):
        k.add(lambda bm, x=x: lathe(bm, [(0.04, 3.1), (0.05, 3.14), (0.03, 3.2), (0.0, 3.22)], 8, None, 0, Matrix.Translation((x, 0, 0))), 'snow')
    # the arm and the shade, out over the arena side (-Y)
    k.add(lambda bm: tube(bm, [Vector((0, -0.08, 3.25)), Vector((0, -0.45, 3.35)), Vector((0, -0.7, 3.25))], 0.03, 0.03, 6), 'black')
    M = Matrix.Translation((0, -0.72, 2.98))
    k.add(lambda bm: lathe(bm, [(0.34, 0.0), (0.3, 0.05), (0.12, 0.22), (0.05, 0.28), (0.0, 0.28)], 16, None, 0, M), lambda f: 'cream' if f.normal.z < -0.2 else 'enamel')
    lamp_glass(k, Vector((0, -0.72, 3.0)), 0.075)
    for j in range(6):
        z = 0.9 + j * 0.34; a = (j % 2) * math.pi
        k.add(lambda bm, z=z, a=a: tube(bm, [Vector((math.cos(a) * 0.08, math.sin(a) * 0.08, z)), Vector((math.cos(a) * 0.22, math.sin(a) * 0.22, z))], 0.016, 0.016, 6), 'black')
    return k.obj('TimberLamp')

def fir_into(k, ox, oy, oz, s, rnd, R0=1.0):
    """a fir added into a kit: a short dark trunk, four drooping tiers of needles, each tier dark at its hanging rim and
    light towards its top (papyrus green ramp per vertex), so the tiers read apart from above"""
    log(k, (ox, oy, oz), (ox, oy, oz + 1.3 * s), 0.13 * s, 10, lambda f: 'wood_dark', 'wood_dark')
    tiers = [(0.75, 1.0, 1.25), (1.5, 0.82, 1.1), (2.2, 0.62, 0.95), (2.85, 0.42, 1.0)]
    for j, (z, R, h) in enumerate(tiers):
        R *= R0; ph = rnd.uniform(0, 6.28)
        def rim(i, kk, rr, zz, ph=ph, R=R):
            a = i * 2 * math.pi / 18
            wob = 1 + 0.1 * math.sin(a * 5 + ph) + 0.05 * math.sin(a * 11 + ph * 2)
            return rr * wob, zz - (0.14 * R * s * (1 + math.sin(a * 5 + ph)) if kk == 1 else 0.0)
        z0 = oz + z * s; z1 = oz + (z + h) * s
        k.grad(lambda bm, z=z, R=R, h=h, rim=rim: lathe(bm, [(R * 0.55 * s, (z + 0.18) * s), (R * s, z * s), (R * 0.45 * s, (z + h * 0.55) * s), (0.0, (z + h) * s)], 18, rim, 0, Matrix.Translation((ox, oy, oz))),
               'papyrus_grad', lambda v, z0=z0, z1=z1: 0.12 + 0.6 * min(1.0, max(0.0, (v.co.z - z0 + 0.2 * s) / (z1 - z0 + 0.2 * s))))

def build_firtree(seed=4131, name='FirTree', H=4.0):
    """a fir (~2 m across: a wide crown overhead would hide the players under it from the top-down camera)"""
    rnd = random.Random(seed)
    k = SKit(['wood_dark', 'papyrus_grad', 'khaki', 'sandstone_dark'])
    fir_into(k, 0, 0, 0, H / 4.0, rnd)
    skirt(k, 0.5 * H / 4.0, 0.5 * H / 4.0, seed)
    return k.obj(name)

def build_steellamp(seed=4141):
    """a steel lamp post: a concrete foot, a tapered steel tube, a goose-neck arm, a green enamel shade"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'ice_deep', 'lapis', 'cream', 'stone_dark', 'khaki', 'sandstone_dark'])
    k.add(lambda bm: lathe(bm, [(0.32, 0.0), (0.3, 0.3), (0.22, 0.36), (0.0, 0.36)], 8, None, math.pi / 8), conc)
    k.add(lambda bm: lathe(bm, [(0.11, 0.36), (0.12, 0.5), (0.075, 3.3), (0.0, 3.3)], 12), steelp)
    k.add(lambda bm: lathe(bm, [(0.14, 0.36), (0.14, 0.62), (0.0, 0.62)], 12), 'black')   # the door collar
    k.add(lambda bm: tube(bm, bezier(Vector((0, 0, 3.2)), Vector((0, -0.1, 3.75)), Vector((0, -0.75, 3.55)), 7), 0.05, 0.04, 8), steelp)
    M = Matrix.Translation((0, -0.8, 3.24))
    k.add(lambda bm: lathe(bm, [(0.36, 0.0), (0.33, 0.04), (0.14, 0.24), (0.06, 0.32), (0.0, 0.32)], 16, None, 0, M), lambda f: 'cream' if f.normal.z < -0.2 else 'enamel')
    lamp_glass(k, Vector((0, -0.8, 3.27)), 0.08)
    skirt(k, 0.55, 0.55, seed)
    return k.obj('SteelLamp')

def build_searchlight(seed=4151):
    """a searchlight on a round concrete plinth: dark steel yoke and drum, the lens glowing, tilted up a little"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'ice_deep', 'lapis', 'stone_dark', 'black', 'khaki', 'sandstone_dark'])
    k.add(lambda bm: lathe(bm, [(0.55, 0.0), (0.52, 0.85), (0.58, 0.9), (0.58, 1.0), (0.0, 1.0)], 16), conc)
    k.add(lambda bm: lathe(bm, [(0.32, 1.0), (0.28, 1.12), (0.0, 1.12)], 14), steelp)
    for x in (-0.36, 0.36):
        k.add(lambda bm, x=x: rbox(bm, (0.07, 0.16, 0.62), (x, 0, 1.1), 0.02, 0, 1), steelp)
    tilt = Matrix.Translation((0, 0, 1.62)) @ Matrix.Rotation(math.radians(70), 4, 'X') @ Matrix.Translation((0, 0, -0.45))
    k.add(lambda bm: lathe(bm, [(0.0, 0.0), (0.22, 0.0), (0.3, 0.12), (0.3, 0.8), (0.33, 0.84), (0.33, 0.9), (0.0, 0.9)], 18, None, 0, tilt),
          lambda f: 'black' if (tilt.inverted().to_3x3() @ f.normal).z < -0.6 else 'stone_dark')
    k.add(lambda bm: lathe(bm, [(0.28, 0.0), (0.0, 0.02)], 18, None, 0, tilt @ Matrix.Translation((0, 0, 0.905))), 'lamp_warm', glow=True)
    for a in range(4):
        aa = a * math.pi / 2 + math.pi / 4
        k.add(lambda bm, aa=aa: cube(bm, tilt @ Vector((math.cos(aa) * 0.28, math.sin(aa) * 0.28, 0.5)), (0.05, 0.05, 0.5), tilt.to_3x3().to_4x4() @ Matrix.Rotation(aa, 4, 'Z')), 'black')   # cooling fins
    skirt(k, 0.75, 0.75, seed)
    return k.obj('Searchlight')

# ------------------------------------------------------------------ bush, decor
def build_meadowgrass():
    """the hiding bush: the Brawl leaf clump on the papyrus green ramp (tan tips), medium blades"""
    return grass.build_frostgrass(4161, 'MeadowGrass', 'papyrus_grad', 0.68)

def build_pebblepatch(seed=4171):
    rnd = random.Random(seed)
    k = Kit(['ash', 'bone_dark', 'basalt', 'bone'])
    for j in range(7):
        a = rnd.uniform(0, 6.28); r = rnd.uniform(0.05, 0.45)
        k.add(lambda bm, a=a, r=r, j=j: blob(bm, 1.0, (math.cos(a) * r, math.sin(a) * r, 0.0), (rnd.uniform(0.06, 0.13), rnd.uniform(0.05, 0.1), rnd.uniform(0.03, 0.06)), 1, 0.01, seed + j), stonec)
    return k.obj('PebblePatch')

def build_wildflowers(seed=4181):
    """a clump of meadow leaves with small flower heads (yellow, white, red)"""
    rnd = random.Random(seed)
    k = SKit(['papyrus_grad', 'yellow', 'snow', 'red', 'orange'])
    for j in range(14):
        a = rnd.uniform(0, 6.28); d = Vector((math.cos(a), math.sin(a), 0))
        p0 = d * rnd.uniform(0.0, 0.12); p2 = p0 + d * rnd.uniform(0.18, 0.3) + UP * rnd.uniform(0.1, 0.22)
        k.grad(lambda bm, p0=p0, p2=p2, d=d: tube(bm, bezier(p0, p0 + d * 0.06 + UP * 0.2, p2, 4), 0.03, 0.006, 3), 'papyrus_grad', lambda v: 0.25 + 0.5 * min(1.0, v.co.z / 0.3))
    for j in range(7):
        a = rnd.uniform(0, 6.28); r = rnd.uniform(0.05, 0.3); h = rnd.uniform(0.22, 0.4)
        p = Vector((math.cos(a) * r, math.sin(a) * r, 0))
        k.grad(lambda bm, p=p, h=h: tube(bm, [p, p + UP * h], 0.008, 0.008, 4), 'papyrus_grad', 0.35)
        col = rnd.choice(['yellow', 'snow', 'red', 'yellow', 'orange'])
        k.add(lambda bm, p=p, h=h: sphere(bm, 0.035, (p.x, p.y, h + 0.01), (1, 1, 0.55), 1), col)
    return k.obj('Wildflowers')

def build_bankrocks(seed=4191):
    """rounded creek-bank rocks, grass on their tops"""
    rnd = random.Random(seed)
    k = Kit(['palm', 'sandstone_dark', 'bone_dark', 'basalt', 'ash'])
    for j, (x, y, s) in enumerate([(-0.3, 0.0, 0.32), (0.18, 0.12, 0.24), (0.32, -0.25, 0.17), (-0.05, -0.32, 0.13)]):
        k.add(lambda bm, x=x, y=y, s=s, j=j: lumpy(bm, (x, y, s * 0.4), (s * 1.2, s, s), seed + j), rockc)
    return k.obj('BankRocks')

def build_creekstones(seed=4201):
    """flat stepping stones in the creek, their tops just above the water"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'bone_dark', 'basalt', 'palm'])
    for j, (x, y) in enumerate([(-0.12, -1.25), (0.15, -0.42), (-0.1, 0.42), (0.12, 1.25)]):
        r = rnd.uniform(0.3, 0.36)
        k.add(lambda bm, x=x, y=y, r=r, j=j: lathe(bm, [(r, 0.0), (r * 1.02, 0.08), (r * 0.9, 0.13), (0.0, 0.135)], 12, lambda i, kk, rr, zz: (rr * (1 + 0.09 * math.sin(i * 1.9 + j * 2)), zz), 0, Matrix.Translation((x, y, 0))),
              lambda f: 'ash' if f.normal.z > 0.6 else 'bone_dark')
    return k.obj('CreekStones')

# ------------------------------------------------------------------ the bridge
def build_plankbridge(seed=4211):
    """a plank footbridge over the creek (4.8 m long along Y, 2.3 m wide): planks across two log stringers, end planks
    stepping down to the bank, posts and rails on both sides. bare wood (no team colours: Tho, 2 Dec 2026)"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'ice_deep', 'lapis', 'black', 'khaki', 'sandstone_dark'])
    for x in (-0.75, 0.75):
        log(k, (x, -2.45, 0.07), (x, 2.45, 0.07), 0.09, 8)
    j = 0; y = -2.3
    while y <= 2.31:
        top = 0.2 if abs(y) < 1.95 else 0.13
        col = rnd.choice(['wood', 'wood', 'wood_light'])
        k.add(lambda bm, y=y, top=top, col=col: rbox(bm, (2.3 + rnd.uniform(-0.05, 0.05), 0.2, 0.06), (rnd.uniform(-0.03, 0.03), y, top - 0.06), 0.012, rnd.uniform(-0.02, 0.02), 1), lambda f, col=col: col if f.normal.z > -0.4 else 'wood_dark')
        y += 0.23; j += 1
    for sx in (-1, 1):
        x = sx * 1.08
        for yp in (-2.1, -1.05, 0.0, 1.05, 2.1):
            paint = 'wood_light'
            k.add(lambda bm, x=x, yp=yp: rbox(bm, (0.12, 0.12, 1.02), (x, yp, 0.0), 0.015, 0, 1), woodc)
            k.add(lambda bm, x=x, yp=yp: lathe(bm, [(0.08, 1.02), (0.09, 1.05), (0.0, 1.13)], 4, None, math.pi / 4, Matrix.Translation((x, yp, 0))), paint)
        for z in (0.55, 0.95):
            for half in (-1, 1):
                col = lambda f: 'wood_dark' if f.normal.z < -0.4 else 'wood_light'
                y0, y1 = (0.0, 2.15) if half > 0 else (-2.15, 0.0)
                k.add(lambda bm, x=x, z=z, y0=y0, y1=y1: rbox(bm, (0.06, y1 - y0, 0.1), (x - sx * 0.08, (y0 + y1) / 2, z - 0.05), 0.012, 0, 1), col)
    return k.obj('PlankBridge')

def build_creekdeck(seed=4221):
    """King of the Hill: a timber landing stage standing in the middle of the creek (6.2 m along X, 5.8 m along Y, the
    water flows under it): planks along X on three log bearers, the deck top at 0.2 m, a lower step plank round the
    edge, short mooring posts at the corners with rope coiled round them, a coil of rope and a bucket on the boards.
    Open on every side (no rails): the hill point sits on it"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'khaki', 'sandstone_dark', 'metal', 'stone_dark'])
    W, D = 6.2, 5.8
    for y in (-D / 2 + 0.4, 0.0, D / 2 - 0.4):
        log(k, (-W / 2 + 0.1, y, 0.07), (W / 2 - 0.1, y, 0.07), 0.1, 8)
    y = -D / 2 + 0.35
    while y <= D / 2 - 0.34:
        col = rnd.choice(['wood', 'wood', 'wood_light'])
        k.add(lambda bm, y=y, col=col: rbox(bm, (W - 0.5 + rnd.uniform(-0.06, 0.06), 0.22, 0.06), (rnd.uniform(-0.04, 0.04), y, 0.14), 0.012, rnd.uniform(-0.01, 0.01), 1), lambda f, col=col: col if f.normal.z > -0.4 else 'wood_dark')
        y += 0.25
    for (sx, sy) in ((-1, 0), (1, 0), (0, -1), (0, 1)):   # the lower step round the edge (top 0.12 m)
        if sx: k.add(lambda bm, sx=sx: rbox(bm, (0.3, D - 0.2, 0.05), (sx * (W / 2 - 0.15), 0, 0.07), 0.01, 0, 1), lambda f: 'wood' if f.normal.z > -0.4 else 'wood_dark')
        else: k.add(lambda bm, sy=sy: rbox(bm, (W - 0.2, 0.3, 0.05), (0, sy * (D / 2 - 0.15), 0.07), 0.01, 0, 1), lambda f: 'wood' if f.normal.z > -0.4 else 'wood_dark')
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = (sx * (W / 2 - 0.45), sy * (D / 2 - 0.45))
            k.add(lambda bm, p=p: lathe(bm, [(0.13, 0.0), (0.13, 0.62), (0.1, 0.68), (0.0, 0.7)], 10, None, 0, Matrix.Translation((p[0], p[1], 0))), endc(Vector((0, 0, 1)), woodc, 'wood_light'))
            for i in range(3):   # rope coiled round the post
                k.add(lambda bm, p=p, i=i: lathe(bm, [(0.15, 0.38 + i * 0.05), (0.17, 0.4 + i * 0.05), (0.15, 0.42 + i * 0.05), (0.13, 0.4 + i * 0.05)], 10, None, 0, Matrix.Translation((p[0], p[1], 0))), 'khaki')
    k.add(lambda bm: lathe(bm, [(0.34, 0.2), (0.36, 0.23), (0.3, 0.26), (0.2, 0.26), (0.18, 0.23), (0.2, 0.2)], 14, None, 0, Matrix.Translation((1.6, -1.5, 0))), 'khaki')   # rope coil
    k.add(lambda bm: lathe(bm, [(0.0, 0.2), (0.15, 0.2), (0.18, 0.48), (0.16, 0.48), (0.13, 0.23), (0.0, 0.23)], 12, None, 0, Matrix.Translation((-1.9, 1.7, 0))), 'metal')   # bucket
    return k.obj('CreekDeck')

# ------------------------------------------------------------------ border
def build_stockadeborder(kind, seed, name):
    """a border piece of the red fort (7.6 m along X, front = -Y): a palisade of tall pointed logs (red points) on an
    earth bank, a red ledger plank, a fire-step walkway behind. 'B' adds a corner blockhouse tower behind (red tin
    roof), 'C' a lookout platform with a red pennant."""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'black', 'khaki', 'sandstone_dark', 'palm', 'bone_dark', 'basalt', 'ash', 'cream'])
    L = 7.6
    k.add(lambda bm: blob(bm, 1.0, (0, -0.2, 0), (L * 0.5, 0.75, 0.35), 3, 0.04, seed), dirt)
    n = 26
    for i in range(n):
        x = -L / 2 + 0.15 + i * (L - 0.3) / (n - 1)
        stake(k, x, rnd.uniform(-0.02, 0.02), 0.16, rnd.uniform(3.2, 3.55), 'red', seed + i, 8)
    k.add(lambda bm: rbox(bm, (L, 0.06, 0.26), (0, -0.19, 1.6), 0.02, 0, 1), redp)
    rivets(k, [Vector((x, -0.225, 1.73)) for x in [(-L / 2 + 0.4 + j * (L - 0.8) / 9) for j in range(10)]], 0.03, 'black')
    for j in range(6):   # the fire step behind
        x = -L / 2 + 0.4 + j * (L - 0.8) / 5
        k.add(lambda bm, x=x: rbox(bm, (0.14, 0.14, 2.1), (x, 1.25, 0), 0.01, 0, 1), woodc)
    k.add(lambda bm: rbox(bm, (L, 1.2, 0.1), (0, 0.8, 2.1), 0.01, 0, 1), lambda f: 'wood_light' if f.normal.z > 0.5 else 'wood_dark')
    if kind == 'B':
        blockhouse(k, -1.6, 3.2, 0.0, 0.62, rnd, seed + 40)
    if kind == 'C':
        cx = 2.0
        for sx in (-1, 1):
            for sy in (0.6, 1.9):
                k.add(lambda bm, sx=sx, sy=sy: rbox(bm, (0.16, 0.16, 4.4), (cx + sx * 0.75, sy, 0), 0.01, 0, 1), woodc)
        k.add(lambda bm: rbox(bm, (1.8, 1.6, 0.12), (cx, 1.25, 4.3), 0.01, 0, 1), lambda f: 'wood_light' if f.normal.z > 0.5 else 'wood_dark')
        for sy in (0.5, 2.0):
            k.add(lambda bm, sy=sy: rbox(bm, (1.8, 0.07, 0.6), (cx, sy, 4.42), 0.01, 0, 1), redp)
        k.add(lambda bm: tube(bm, [Vector((cx + 0.7, 1.9, 4.4)), Vector((cx + 0.7, 1.9, 6.6))], 0.04, 0.035, 8), 'wood_dark')
        pennant(k, cx + 0.7, 1.9, 6.55, 1.3, 0.55, 'red', 0.4)
    return k.obj(name)

def blockhouse(k, cx, cy, z0, s, rnd, seed):
    """a two-storey log blockhouse: horizontal logs crossing at the corners, the upper storey overhanging, loopholes,
    a red hipped roof. s scales it (1 = 5 m wide lower storey)"""
    def walls(W, z, rows, r):
        for row in range(rows):
            zz = z + r + row * r * 1.9
            off = r if row % 2 else 0.0
            for sgn in (-1, 1):
                log(k, (cx - W / 2 - 0.25 * s, cy + sgn * (W / 2), zz + off * 0.0), (cx + W / 2 + 0.25 * s, cy + sgn * (W / 2), zz), r, 8)
                log(k, (cx + sgn * (W / 2), cy - W / 2 - 0.25 * s, zz + r * 0.95), (cx + sgn * (W / 2), cy + W / 2 + 0.25 * s, zz + r * 0.95), r, 8)
        return z + rows * r * 1.9 + r
    W1, W2, r = 5.0 * s, 6.2 * s, 0.16 * s
    k.add(lambda bm: rbox(bm, (W1 + 0.4 * s, W1 + 0.4 * s, 0.35 * s), (cx, cy, z0), 0.05, 0, 1), stonec)
    z = walls(W1, z0 + 0.35 * s, 8, r)
    k.add(lambda bm: rbox(bm, (W2 + 0.2 * s, W2 + 0.2 * s, 0.14 * s), (cx, cy, z), 0.02, 0, 1), woodc)
    z = walls(W2, z + 0.14 * s, 7, r)
    for a in range(4):   # loopholes on the upper storey
        d = Vector((math.cos(a * math.pi / 2), math.sin(a * math.pi / 2), 0))
        for o in (-0.25, 0.25):
            p = Vector((cx, cy, z - 1.0 * s)) + d * (W2 / 2 + r + 0.01) + Vector((-d.y, d.x, 0)) * o * W2
            k.add(lambda bm, p=p, d=d: disc_facing(bm, p, d, 0.13 * s, 4), 'black')
    hip_roof(k, cx, cy, z, W2 + 1.2 * s, W2 + 1.2 * s, 2.4 * s, 0.05 * s, redp, 'wood_dark', 0.12 * s, 6)
    k.add(lambda bm: tube(bm, [Vector((cx, cy, z + 2.3 * s)), Vector((cx, cy, z + 4.6 * s))], 0.05 * s, 0.04 * s, 8), 'wood_dark')
    pennant(k, cx, cy, z + 4.5 * s, 1.6 * s, 0.7 * s, 'red', -0.3)

def build_bunkerborder(kind, seed, name):
    """a border piece of the blue post (7.6 m along X, front = -Y): a poured concrete wall with board seams and
    buttresses, firing slits, a blue steel parapet rail and coping on top. 'B' adds an observation tower behind (blue
    steel cabin, searchlight), 'C' a blue fuel tank on a cradle behind the wall."""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'stone', 'ice_deep', 'lapis', 'black', 'khaki', 'sandstone_dark', 'palm', 'stone_dark', 'lamp_warm', 'ice_light'])
    L = 7.6
    k.add(lambda bm: rbox(bm, (L, 1.3, 3.0), (0, 0.35, 0), 0.08, 0, 1), conc)
    for z in (0.45, 0.95, 1.45, 1.95, 2.45):
        k.add(lambda bm, z=z: rbox(bm, (L + 0.01, 1.31, 0.035), (0, 0.35, z), 0.005, 0, 1), 'stone')
    for j in range(5):   # buttresses on the front
        x = -L / 2 + 0.5 + j * (L - 1.0) / 4
        def butt(bm, x=x):
            vs = cube(bm, Vector((x, -0.55, 1.2)), (0.5, 0.6, 2.4))
            for v in vs:
                if v.co.z > 2.0 and v.co.y < -0.5: v.co.y += 0.45   # battered face
        k.add(butt, conc)
    for j in range(4):
        x = -L / 2 + 1.45 + j * (L - 2.9) / 3
        k.add(lambda bm, x=x: rbox(bm, (0.7, 0.04, 0.13), (x, -0.31, 2.2), 0.01, 0, 1), 'black')
    k.add(lambda bm: rbox(bm, (L + 0.05, 1.38, 0.16), (0, 0.35, 3.0), 0.03, 0, 1), bluep)
    for j in range(7):
        x = -L / 2 + 0.3 + j * (L - 0.6) / 6
        k.add(lambda bm, x=x: tube(bm, [Vector((x, -0.15, 3.16)), Vector((x, -0.15, 4.0))], 0.045, 0.045, 8), bluep)
    for z in (3.55, 4.0):
        k.add(lambda bm, z=z: tube(bm, [Vector((-L / 2, -0.15, z)), Vector((L / 2, -0.15, z))], 0.04, 0.04, 8), bluep)
    if kind == 'B':
        tx, ty = -1.8, 2.6
        def shaft(bm):
            vs = cube(bm, Vector((tx, ty, 3.6)), (2.4, 2.4, 7.2))
            for v in vs:
                if v.co.z > 5: v.co.x = tx + (v.co.x - tx) * 0.8; v.co.y = ty + (v.co.y - ty) * 0.8
        k.add(shaft, conc)
        k.add(lambda bm: rbox(bm, (3.0, 3.0, 1.7), (tx, ty, 7.2), 0.04, 0, 1), bluep)
        for a in range(4):
            d = Vector((math.cos(a * math.pi / 2), math.sin(a * math.pi / 2), 0))
            k.add(lambda bm, d=d: cube(bm, Vector((tx, ty, 8.15)) + d * 1.51, (2.3 if abs(d.x) < 0.5 else 0.03, 2.3 if abs(d.y) < 0.5 else 0.03, 0.6)), 'ice_light')
        k.add(lambda bm: rbox(bm, (3.4, 3.4, 0.22), (tx, ty, 8.9), 0.04, 0, 1), conc)
        M = Matrix.Translation((tx + 0.6, ty - 0.6, 9.12))
        k.add(lambda bm: lathe(bm, [(0.3, 0.0), (0.3, 0.35), (0.0, 0.35)], 12, None, 0, M), bluep)
        k.add(lambda bm: lathe(bm, [(0.3, 0.0), (0.0, 0.01)], 12, None, 0, M @ Matrix.Translation((0, 0, 0.18)) @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Translation((0, 0, 0.31))), 'lamp_warm', glow=True)
        k.add(lambda bm: tube(bm, [Vector((tx - 1.0, ty + 1.0, 9.1)), Vector((tx - 1.0, ty + 1.0, 11.5))], 0.04, 0.02, 6), 'metal')
    if kind == 'C':
        rot = Matrix.Rotation(math.pi / 2, 4, 'Y')
        for x in (-1.0, 1.0):
            k.add(lambda bm, x=x: rbox(bm, (0.3, 1.6, 1.6), (0.8 + x, 2.6, 0), 0.03, 0, 1), conc)
        k.add(lambda bm: lathe(bm, [(0.0, 0.0), (0.7, 0.05), (0.95, 0.3), (0.95, 3.4), (0.7, 3.65), (0.0, 3.7)], 20, None, 0, Matrix.Translation((-1.05, 2.6, 2.15)) @ rot), bluep)
        for t in (0.9, 1.85, 2.8):
            k.add(lambda bm, t=t: lathe(bm, [(0.97, t - 0.05), (0.99, t), (0.97, t + 0.05)], 20, None, 0, Matrix.Translation((-1.05, 2.6, 2.15)) @ rot), 'lapis')
    return k.obj(name)

def build_canyonrock(kind, seed, name):
    """a border piece by the creek (7.6 m along X, front = -Y): a low bank of rounded sandstone boulders, grass on
    top. 'B' with a fir tree on it, 'C' with reeds and a fallen log at its foot."""
    rnd = random.Random(seed)
    k = SKit(['palm', 'sandstone_dark', 'bone_dark', 'basalt', 'ash', 'wood', 'wood_dark', 'wood_light', 'papyrus_grad', 'khaki'])
    L = 7.6
    for j in range(9):
        x = -L / 2 + 0.4 + j * (L - 0.8) / 8 + rnd.uniform(-0.2, 0.2)
        sx = rnd.uniform(0.9, 1.3); h = rnd.uniform(1.8, 3.0)
        k.add(lambda bm, x=x, sx=sx, h=h, j=j: lumpy(bm, (x, rnd.uniform(0.1, 0.5), h * 0.45), (sx, rnd.uniform(1.1, 1.5), h * 0.6), seed + j), rockc)
    for j in range(6):
        x = rnd.uniform(-L / 2 + 0.5, L / 2 - 0.5)
        k.add(lambda bm, x=x, j=j: lumpy(bm, (x, -1.1, 0.2), (rnd.uniform(0.3, 0.55), 0.4, rnd.uniform(0.3, 0.5)), seed + 20 + j), rockc)
    if kind == 'B':
        fir_into(k, 1.2, 0.6, 2.0, 1.2, rnd, 1.2)
    if kind == 'C':
        log(k, (-2.6, -1.6, 0.18), (-0.4, -1.3, 0.22), 0.18, 10)
    return k.obj(name)

# ------------------------------------------------------------------ gates
def build_redfortgate(seed=4301):
    """the red stockade's gate behind its spawn (~11 m wide): two square log towers with red tin roofs, a closed double
    plank gate painted red with cream Z-braces and iron straps, a walkway over it, lamps on the towers"""
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'cream', 'black', 'khaki', 'sandstone_dark', 'palm', 'lamp_warm', 'ash', 'bone_dark', 'basalt'])
    for sx in (-1, 1):
        cx = sx * 4.3
        for i in range(5):
            for j in range(5):
                if 0 < i < 4 and 0 < j < 4: continue
                x = cx - 0.9 + i * 0.45; y = -0.9 + j * 0.45
                stake(k, x, y, 0.2, 5.0 + rnd.uniform(-0.1, 0.1), 'red', seed + i * 7 + j + int(cx), 8)
        k.add(lambda bm, cx=cx: rbox(bm, (2.6, 2.6, 0.15), (cx, 0, 5.0), 0.02, 0, 1), woodc)
        for a in range(4):
            d = Vector((math.cos(a * math.pi / 2), math.sin(a * math.pi / 2), 0))
            k.add(lambda bm, cx=cx, d=d: cube(bm, Vector((cx, 0, 5.45)) + d * 1.27, (2.6 if abs(d.x) < 0.5 else 0.08, 2.6 if abs(d.y) < 0.5 else 0.08, 0.75)), redp)
        hip_roof(k, cx, 0, 6.6, 3.2, 3.2, 1.3, 0.05, redp, 'wood_dark', 0.1, 6)
        for sy in (-1, 1):
            for sx2 in (-1, 1):
                k.add(lambda bm, cx=cx, sx2=sx2, sy=sy: rbox(bm, (0.14, 0.14, 0.85), (cx + sx2 * 1.2, sy * 1.2, 5.8), 0.01, 0, 1), woodc)
        k.add(lambda bm, cx=cx: lathe(bm, [(0.26, 0.0), (0.22, 0.05), (0.08, 0.2), (0.0, 0.22)], 14, None, 0, Matrix.Translation((cx - sx * 1.3, -1.5, 3.6))), lambda f: 'cream' if f.normal.z < -0.2 else 'red')
        lamp_glass(k, Vector((cx - sx * 1.3, -1.5, 3.62)), 0.07)
        k.add(lambda bm, cx=cx: tube(bm, [Vector((cx - sx * 1.05, -1.0, 3.9)), Vector((cx - sx * 1.3, -1.45, 3.85))], 0.03, 0.03, 6), 'black')
    for sx in (-1, 1):   # the two gate leaves (closed)
        for i in range(7):
            x = sx * (0.2 + i * 0.4)
            k.add(lambda bm, x=x: rbox(bm, (0.38, 0.12, 4.0), (x, 0.1, 0.05), 0.02, 0, 1), redp)
        for z in (0.6, 3.2):
            k.add(lambda bm, z=z, sx=sx: rbox(bm, (2.75, 0.06, 0.24), (sx * 1.45, -0.0, z), 0.015, 0, 1), 'cream')
        k.add(lambda bm, sx=sx: cube(bm, Vector((sx * 1.45, -0.01, 1.95)), (3.1, 0.05, 0.22), Matrix.Rotation(sx * math.atan2(2.6, 2.6), 4, 'Y')), 'cream')
        for z in (0.7, 3.3):
            k.add(lambda bm, z=z, sx=sx: rbox(bm, (0.9, 0.05, 0.1), (sx * 2.45, -0.05, z), 0.01, 0, 1), 'black')
    k.add(lambda bm: rbox(bm, (6.6, 2.0, 0.18), (0, 0.4, 4.15), 0.02, 0, 1), lambda f: 'wood_light' if f.normal.z > 0.5 else 'wood_dark')
    k.add(lambda bm: rbox(bm, (6.6, 0.08, 0.7), (0, -0.62, 4.33), 0.01, 0, 1), redp)
    k.add(lambda bm: blob(bm, 1.0, (0, -1.0, 0), (5.8, 1.6, 0.05), 3, 0.02, seed), dirt)
    return k.obj('RedFortGate')

def build_bluefortgate(seed=4311):
    """the blue post's gate behind its spawn (~11 m wide): two concrete pylons with blue steel caps, a concrete lintel
    carrying a blue riveted girder, a closed blue steel door of ribbed panels, caged lamps"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'stone', 'ice_deep', 'lapis', 'black', 'khaki', 'sandstone_dark', 'stone_dark', 'lamp_warm', 'palm'])
    for sx in (-1, 1):
        cx = sx * 4.3
        def pylon(bm, cx=cx):
            vs = cube(bm, Vector((cx, 0, 2.9)), (2.4, 2.4, 5.8))
            for v in vs:
                if v.co.z > 3: v.co.x = cx + (v.co.x - cx) * 0.85; v.co.y = v.co.y * 0.85
        k.add(pylon, conc)
        for z in (0.8, 1.6, 2.4, 3.2, 4.0, 4.8):
            w = 2.41 - max(0, z - 2.9) / 2.9 * 0.36 * 2.4 / 2
            k.add(lambda bm, z=z, cx=cx, w=w: rbox(bm, (w * (1.0 if z < 2.9 else 0.95), w * (1.0 if z < 2.9 else 0.95), 0.035), (cx, 0, z), 0.005, 0, 1), 'stone')
        k.add(lambda bm, cx=cx: rbox(bm, (2.3, 2.3, 0.3), (cx, 0, 5.8), 0.04, 0, 1), bluep)
        M = Matrix.Translation((cx - sx * 1.18, -1.15, 3.4))
        k.add(lambda bm, M=M: lathe(bm, [(0.2, 0.0), (0.2, 0.4), (0.0, 0.4)], 4, None, math.pi / 4, M), lambda f: 'lapis')
        lamp_glass(k, M @ Vector((0, 0, 0.2)), 0.1)
        for a in range(4):   # the cage bars
            aa = a * math.pi / 2 + math.pi / 4
            k.add(lambda bm, M=M, aa=aa: tube(bm, [M @ Vector((math.cos(aa) * 0.15, math.sin(aa) * 0.15, 0.0)), M @ Vector((math.cos(aa) * 0.15, math.sin(aa) * 0.15, 0.4))], 0.015, 0.015, 4), 'stone_dark')
    k.add(lambda bm: rbox(bm, (6.4, 1.6, 0.9), (0, 0, 4.3), 0.04, 0, 1), conc)
    k.add(lambda bm: rbox(bm, (6.5, 0.2, 0.55), (0, -0.85, 4.45), 0.02, 0, 1), bluep)
    rivets(k, [Vector((-3.0 + j * 0.5, -0.96, z)) for j in range(13) for z in (4.55, 4.9)], 0.03, 'lapis')
    k.add(lambda bm: rbox(bm, (6.2, 0.16, 4.3), (0, 0.1, 0.0), 0.02, 0, 1), bluep)
    for j in range(8):
        k.add(lambda bm, j=j: rbox(bm, (6.0, 0.05, 0.08), (0, -0.0, 0.35 + j * 0.5), 0.01, 0, 1), 'lapis')
    k.add(lambda bm: rbox(bm, (0.08, 0.06, 4.3), (0, -0.02, 0.0), 0.01, 0, 1), 'stone_dark')
    k.add(lambda bm: blob(bm, 1.0, (0, -1.0, 0), (5.8, 1.6, 0.05), 3, 0.02, seed), dirt)
    return k.obj('BlueFortGate')

# ------------------------------------------------------------------ backdrop
def build_blockhouse(seed=4321):
    rnd = random.Random(seed)
    k = Kit(['wood', 'wood_dark', 'wood_light', 'red', 'xmas_red_dark', 'black', 'ash', 'bone_dark', 'basalt'])
    blockhouse(k, 0, 0, 0, 1.0, rnd, seed)
    return k.obj('Blockhouse')

def build_watchtower(seed=4331):
    """the blue post's concrete watchtower (backdrop): a tapered shaft, a blue steel cabin with a window band, a
    flat roof, a searchlight and a radio mast"""
    rnd = random.Random(seed)
    k = Kit(['ash', 'metal', 'basalt', 'stone', 'ice_deep', 'lapis', 'black', 'ice_light', 'lamp_warm', 'stone_dark'])
    def shaft(bm):
        vs = cube(bm, Vector((0, 0, 5.0)), (3.4, 3.4, 10.0))
        for v in vs:
            if v.co.z > 5: v.co.x *= 0.75; v.co.y *= 0.75
    k.add(shaft, conc)
    for z in range(1, 10):
        f = 1 - 0.25 * z / 10
        k.add(lambda bm, z=z, f=f: rbox(bm, (3.42 * f, 3.42 * f, 0.04), (0, 0, z), 0.005, 0, 1), 'stone')
    k.add(lambda bm: rbox(bm, (4.2, 4.2, 2.2), (0, 0, 10.0), 0.05, 0, 1), bluep)
    for a in range(4):
        d = Vector((math.cos(a * math.pi / 2), math.sin(a * math.pi / 2), 0))
        k.add(lambda bm, d=d: cube(bm, Vector((0, 0, 11.3)) + d * 2.11, (3.6 if abs(d.x) < 0.5 else 0.03, 3.6 if abs(d.y) < 0.5 else 0.03, 0.8)), 'ice_light')
    k.add(lambda bm: rbox(bm, (4.8, 4.8, 0.3), (0, 0, 12.2), 0.05, 0, 1), conc)
    M = Matrix.Translation((1.2, -1.2, 12.5))
    k.add(lambda bm: lathe(bm, [(0.4, 0.0), (0.4, 0.5), (0.0, 0.5)], 14, None, 0, M), bluep)
    k.add(lambda bm: tube(bm, [Vector((-1.6, 1.6, 12.5)), Vector((-1.6, 1.6, 16.0))], 0.06, 0.03, 6), 'metal')
    return k.obj('WatchTower')
