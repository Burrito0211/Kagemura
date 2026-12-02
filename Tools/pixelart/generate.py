"""
Kagemura pixel art generator (spec §4: pixel art, decided 2026-12-01; detail pass 2026-12-01).

Every sprite in Assets/_Project/Art is drawn by this script, so the art is reproducible and
re-tunable the same way LevelData is: change a colour or a pose here, run it again, and Unity
re-imports. Nothing in Assets/_Project/Art should be hand-edited while this is the source.

    python Tools/pixelart/generate.py                 # writes into Assets/_Project/Art
    python Tools/pixelart/generate.py --preview PATH  # also writes upscaled contact sheets

How the characters are made: each one is a small rig (hips, torso, head, two-bone limbs) posed
per frame, with cloth (sleeves, ponytail, cape, tongue) drawn as ribbons that follow a travelling
wave. Every part is filled from a three-tone ramp and cel-shaded automatically: a highlight on
the edge facing the light (upper left), a shadow band on the far edge, and a darker key-line
where a part overlaps another. One ink outline goes round the whole silhouette last.

Conventions the Unity side depends on (PixelArtImporter.cs, LevelDressing.cs):
  - 32 pixels per world unit, point filtered, pivot at the canvas centre.
  - Characters face RIGHT. Gameplay flips them by negating the root's scale.x.
  - Each canvas is sized so that, with a centre pivot, the feet land on the bottom of that
    character's collider:
        Ren     96x96,   collider 2.0 tall -> feet on row 79
        enemies 80x80,   collider 1.8 tall -> feet on row 68
        boss    128x128, collider 2.6 tall -> feet on row 105
  - Frames are numbered name_0, name_1, ... and Unity loads however many there are.
  - Backgrounds tile horizontally (every curve has a whole number of periods across the width),
    and keep their skylines on the rows LevelDressing.Cards was solved for.

Palette is spec §4: indigo, vermillion, parchment cream, ink black, plus one accent per season.
Characters stay mid-to-light in value on purpose: enemies telegraph by MULTIPLYING a tint over
their sprite, and a dark sprite swallows the tell.
"""

import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ART = os.path.join(ROOT, "Assets", "_Project", "Art")

# ---------------------------------------------------------------------------- palette

INK = (24, 20, 30)

# three-tone ramps: (highlight, base, shadow)
R_INDIGO = ((92, 112, 176), (56, 70, 130), (34, 40, 86))
R_HAKAMA = ((66, 76, 128), (42, 50, 98), (26, 30, 64))
R_KIMONO = ((74, 136, 138), (40, 98, 104), (22, 60, 70))       # Ren: weathered sea-green kimono
R_SLATE = ((104, 118, 114), (68, 80, 80), (40, 48, 52))        # Ren: slate-green hakama
R_OBI = ((70, 66, 74), (40, 36, 44), (22, 20, 26))
R_VERM = ((244, 118, 86), (208, 58, 44), (142, 32, 30))
R_MASK = ((255, 255, 252), (238, 234, 224), (190, 182, 172))
R_STRAW = ((236, 206, 138), (204, 166, 98), (148, 112, 62))
R_SKIN = ((248, 222, 190), (228, 188, 150), (176, 132, 102))
R_HAIR = ((78, 72, 96), (42, 38, 52), (22, 20, 28))
R_STEEL = ((252, 253, 255), (204, 212, 226), (128, 136, 160))
R_GOLD = ((252, 226, 128), (224, 178, 66), (156, 112, 38))
R_CREAM = ((252, 246, 226), (234, 222, 192), (196, 180, 146))
R_WOOD = ((190, 132, 84), (150, 96, 58), (96, 58, 36))
R_LACQUER = ((80, 70, 86), (44, 38, 50), (24, 20, 28))
R_STONE = ((220, 224, 232), (180, 184, 198), (122, 126, 146))
R_ASH = ((244, 232, 226), (216, 198, 192), (164, 140, 140))
R_MOSS = ((150, 180, 110), (110, 140, 80), (70, 96, 54))
R_IRON = ((150, 156, 172), (98, 104, 120), (60, 64, 78))
R_PAPER = ((255, 248, 226), (240, 226, 192), (204, 184, 144))

WHITE = (255, 255, 255)

WRITTEN = set()


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def darker(ramp, t=0.35):
    """The same material in shadow: used for limbs on the far side of the body."""
    return tuple(mix(c, (20, 18, 40), t) for c in ramp)


# ---------------------------------------------------------------------------- canvas

def shift(m, dy, dx):
    out = np.zeros_like(m)
    h, w = m.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = m[ys, xs]
    return out


def erode4(m):
    return m & shift(m, 1, 0) & shift(m, -1, 0) & shift(m, 0, 1) & shift(m, 0, -1)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.rgb = np.zeros((h, w, 3), np.uint8)
        self.alpha = np.zeros((h, w), np.uint8)

    # ---- masks
    def _mask(self, fn):
        img = Image.new("L", (self.w, self.h), 0)
        fn(ImageDraw.Draw(img))
        return np.array(img) > 0

    def m_poly(self, pts):
        return self._mask(lambda d: d.polygon([(round(x), round(y)) for x, y in pts], fill=255))

    def m_ellipse(self, cx, cy, rx, ry):
        return self._mask(lambda d: d.ellipse([round(cx - rx), round(cy - ry), round(cx + rx), round(cy + ry)], fill=255))

    def m_line(self, pts, width):
        return self._mask(lambda d: d.line([(round(x), round(y)) for x, y in pts], fill=255, width=max(1, round(width))))

    def m_limb(self, p0, p1, w0, w1):
        """A tapered segment with round ends: a thigh, a forearm, a horn."""
        (x0, y0), (x1, y1) = p0, p1
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        poly = [(x0 + nx * w0 / 2, y0 + ny * w0 / 2), (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
                (x1 - nx * w1 / 2, y1 - ny * w1 / 2), (x0 - nx * w0 / 2, y0 - ny * w0 / 2)]
        m = self.m_poly(poly)
        m |= self.m_ellipse(x0, y0, w0 / 2 - 0.3, w0 / 2 - 0.3)
        m |= self.m_ellipse(x1, y1, w1 / 2 - 0.3, w1 / 2 - 0.3)
        return m

    def m_ribbon(self, pts, widths):
        m = np.zeros((self.h, self.w), bool)
        for (x, y), w in zip(pts, widths):
            r = max(0.5, w / 2)
            m |= self.m_ellipse(x, y, r, r)
        return m

    # ---- painting
    def paint(self, m, ramp, shade=True, keyline=True):
        """Fill a mask from a ramp with cel shading and a key-line against what it overlaps."""
        hi_c, base_c, sh_c = ramp
        before = self.alpha > 0
        self.rgb[m] = base_c
        if shade:
            hi = m & ~shift(m, 1, 1)
            sh = m & ~shift(m, -2, -2) & ~hi
            self.rgb[sh] = sh_c
            self.rgb[hi] = hi_c
        if keyline:
            border = m & ~erode4(m) & before
            self.rgb[border] = mix(sh_c, INK, 0.55)
        self.alpha[m] = 255

    def flat(self, m, c):
        self.rgb[m] = c
        self.alpha[m] = 255

    def px(self, x, y, c):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < self.w and 0 <= y < self.h:
            self.rgb[y, x] = c
            self.alpha[y, x] = 255

    def outline(self):
        m = self.alpha > 0
        ring = (shift(m, 1, 0) | shift(m, -1, 0) | shift(m, 0, 1) | shift(m, 0, -1)) & ~m
        self.rgb[ring] = INK
        self.alpha[ring] = 255

    def glow(self, m, c, a=150):
        """Effect pixels (sword smears, embers): blended, never outlined."""
        a_new = np.where(m, a, 0).astype(np.float32) / 255
        base_a = self.alpha.astype(np.float32) / 255
        out_a = a_new + base_a * (1 - a_new)
        safe = np.maximum(out_a, 1e-6)
        for i in range(3):
            ch = self.rgb[..., i].astype(np.float32)
            self.rgb[..., i] = np.clip((c[i] * a_new + ch * base_a * (1 - a_new)) / safe, 0, 255).astype(np.uint8)
        self.alpha = np.clip(out_a * 255, 0, 255).astype(np.uint8)

    def image(self):
        return Image.fromarray(np.dstack([self.rgb, self.alpha]), "RGBA")

    def save(self, *parts):
        path = os.path.join(ART, *parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.image().save(path)
        WRITTEN.add(os.path.normcase(path))
        return path


# ---------------------------------------------------------------------------- rig maths

def polar(origin, angle_from_down, length):
    """Angle measured from straight down, positive swinging FORWARD (+x)."""
    a = math.radians(angle_from_down)
    return (origin[0] + math.sin(a) * length, origin[1] + math.cos(a) * length)


def direction(origin, theta, length):
    """Screen angle: 0 = forward (+x), 90 = up."""
    t = math.radians(theta)
    return (origin[0] + math.cos(t) * length, origin[1] - math.sin(t) * length)


def ik(root, target, l1, l2, bend=1):
    """Two-bone IK. bend=+1 puts the joint on the forward/upper side."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = max(1e-3, min(math.hypot(dx, dy), l1 + l2 - 1e-3))
    a = math.atan2(dy, dx)
    cos_b = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    b = math.acos(max(-1, min(1, cos_b)))
    j = a - bend * b
    return (root[0] + math.cos(j) * l1, root[1] + math.sin(j) * l1)


def wave(start, theta, length, n, amp, k, phase, droop=0.0):
    """Points along a cloth ribbon: heads off at screen angle theta, waving as it trails."""
    pts = []
    t0 = math.radians(theta)
    dx, dy = math.cos(t0), -math.sin(t0)
    nx, ny = -dy, dx
    for i in range(n):
        u = i / (n - 1)
        off = amp * u * math.sin(k * u * math.pi * 2 - phase)
        pts.append((start[0] + dx * length * u + nx * off,
                    start[1] + dy * length * u + ny * off + droop * u * u * length))
    return pts


def arc(cv, cx, cy, r0, r1, a0, a1, steps=40):
    """A filled ring segment between screen angles a0 and a1 (degrees): a weapon smear."""
    outer = [direction((cx, cy), a0 + (a1 - a0) * i / steps, r1) for i in range(steps + 1)]
    inner = [direction((cx, cy), a1 - (a1 - a0) * i / steps, r0) for i in range(steps + 1)]
    return cv.m_poly(outer + inner)


# ---------------------------------------------------------------------------- Ren

REN = 96
REN_FEET = 79
THIGH, SHIN = 17, 16
UPPER, FORE = 10, 10
TORSO = 20


def sleeve(cv, shoulder, elbow, hand, ramp, skin, wind, phase):
    """
    A wide kimono sleeve: the arm inside it, the cuff open at the wrist, and the long sleeve
    bag hanging under the forearm. The bag always hangs DOWN (gravity), swaying with the wind,
    whatever the arm is doing, which is what makes a raised sword arm read as cloth.
    """
    cuff = (elbow[0] + (hand[0] - elbow[0]) * 0.55, elbow[1] + (hand[1] - elbow[1]) * 0.55)
    # the bag first, so it hangs behind the forearm and never hides the hand
    sway = (wind - 172) * 0.4
    bag_root = ((elbow[0] + cuff[0]) / 2, (elbow[1] + cuff[1]) / 2 + 1)
    bag = wave(bag_root, 262 + sway, 12, 7, 1.4, 0.7, phase)
    cv.paint(cv.m_ribbon(bag, [9, 10, 10, 10, 10, 9, 8]), darker(ramp, 0.12))
    cv.paint(cv.m_limb(shoulder, elbow, 8, 8), ramp)
    cv.paint(cv.m_limb(elbow, cuff, 8, 9), ramp)
    cv.paint(cv.m_limb(cuff, hand, 4, 4), skin)
    cv.paint(cv.m_ellipse(hand[0], hand[1], 2.5, 2.5), skin)


def ren(p, phase=0.0, effect=None):
    """
    p: pose dict
      legs  : ((thigh, bend), (thigh, bend))  back leg first
      lean  : torso lean in degrees, + forward
      hip   : optional (x, y); otherwise the lowest foot is planted on REN_FEET
      hx    : hip x (default 46)
      fhand / bhand : hand targets relative to the shoulders, or None for defaults
      weapon: None | 'sheathed' | ('katana', theta) | ('kama', theta) | ('bow', draw)
      wind  : screen angle the sleeves and ponytail stream toward (default 170 = back)
      air   : extra lift off the ground in pixels
    """
    cv = Canvas(REN, REN)
    hx = p.get("hx", 46)

    # --- legs (FK) and grounding
    def leg(root, thigh, bend):
        knee = polar(root, thigh, THIGH)
        foot = polar(knee, thigh - bend, SHIN)
        return knee, foot

    legs_rel = []
    for i, (thigh, bend) in enumerate(p["legs"]):
        root = (hx + (-2 if i == 0 else 2), 0)
        legs_rel.append((root,) + leg(root, thigh, bend))
    lowest = max(f[1] for _, _, f in legs_rel)
    hy = p["hip"][1] if "hip" in p else REN_FEET - 1 - lowest - p.get("air", 0)
    legs = [((r[0], r[1] + hy), (k[0], k[1] + hy), (f[0], f[1] + hy)) for r, k, f in legs_rel]

    lean = p.get("lean", 6)
    hip = (hx, hy)
    neck = direction(hip, 90 - lean, TORSO)
    head = direction(neck, 90 - lean * 0.5, 9)
    fwd = math.radians(lean)
    sh_f = (neck[0] + 2 + math.sin(fwd) * 1, neck[1] + 2)
    sh_b = (neck[0] - 3, neck[1] + 2)

    wind = p.get("wind", 172)
    ph = phase

    # --- 1. ponytail: long ink hair streaming from the crown
    tail_root = (head[0] - 6, head[1] - 4)
    tail = wave(tail_root, wind - 14, 30, 16, 4.5, 1.2, ph, droop=p.get("droop", 0.12) + 0.08)
    cv.paint(cv.m_ribbon(tail, [4.5 - 3.3 * i / 15 for i in range(16)]), R_HAIR)
    cv.flat(cv.m_ellipse(tail_root[0] - 1, tail_root[1] + 1, 2, 2), R_VERM[1])     # red cord

    # --- 2. back arm, inside a wide kimono sleeve
    bhand = p.get("bhand")
    bhand = (sh_b[0] + bhand[0], sh_b[1] + bhand[1]) if bhand else (sh_b[0] - 4, sh_b[1] + 17)
    belbow = ik(sh_b, bhand, UPPER, FORE, bend=p.get("bbend", -1))
    far_k = darker(R_KIMONO, 0.3)
    sleeve(cv, sh_b, belbow, bhand, far_k, darker(R_SKIN, 0.25), wind, ph + 0.7)

    # --- 4. back leg
    def draw_leg(root, knee, foot, ramp, sock):
        cv.paint(cv.m_limb(root, knee, 11, 10), ramp)
        cv.paint(cv.m_limb(knee, (foot[0], foot[1] - 2), 10, 13), ramp)           # hakama flares at the hem
        cv.paint(cv.m_ellipse(foot[0] + 1, foot[1] - 1, 3, 2), sock)               # tabi
        cv.flat(cv.m_poly([(foot[0] - 3, foot[1]), (foot[0] + 6, foot[1]), (foot[0] + 6, foot[1] + 1),
                           (foot[0] - 3, foot[1] + 1)]), R_STRAW[2])                # waraji sole
        # pleat lines down the shin
        for off in (-2, 2):
            a = (knee[0] + off, knee[1] + 2)
            b = (foot[0] + off * 1.4, foot[1] - 5)
            cv.flat(cv.m_line([a, b], 1), ramp[2])

    r, k, f = legs[0]
    draw_leg(r, k, f, darker(R_SLATE, 0.3), darker(R_CREAM, 0.25))

    # --- 5. the daisho thrust through the obi: wakizashi above, katana below
    weapon = p.get("weapon", "sheathed")
    katana_drawn = isinstance(weapon, tuple) and weapon[0] == "katana"

    def sheathed(a, b, hilt_len, show_hilt):
        cv.paint(cv.m_limb(a, b, 4, 3), R_LACQUER)
        cv.px(b[0] + 1, b[1], R_GOLD[2])                                            # kojiri cap
        if show_hilt:
            ux, uy = a[0] - b[0], a[1] - b[1]
            L = math.hypot(ux, uy) or 1
            end = (a[0] + ux / L * hilt_len, a[1] + uy / L * hilt_len)
            cv.paint(cv.m_limb(a, end, 4, 4), R_CREAM)
            for t in (0.2, 0.45, 0.7, 0.95):                                       # diamond wrap
                cv.px(a[0] + (end[0] - a[0]) * t, a[1] + (end[1] - a[1]) * t, INK)
            cv.paint(cv.m_ellipse(a[0], a[1], 2.2, 3), R_GOLD)                      # tsuba

    sheathed((hip[0] + 6, hip[1] - 9), (hip[0] - 15, hip[1] - 3), 7, True)          # wakizashi
    sheathed((hip[0] + 7, hip[1] - 5), (hip[0] - 22, hip[1] + 5), 10, not katana_drawn)
    cv.flat(cv.m_line([(hip[0] + 2, hip[1] - 4), (hip[0] - 1, hip[1] + 3)], 1), R_VERM[1])   # sageo cord
    saya_a = (hip[0] + 7, hip[1] - 5)

    # --- 7. front leg
    r, k, f = legs[1]
    draw_leg(r, k, f, R_SLATE, R_CREAM)

    # --- 8. torso: kimono worn loose and open at the chest, tucked into the hakama
    perp = (math.cos(fwd), math.sin(fwd))
    torso = [(hip[0] - 8 * perp[0], hip[1] - 8 * perp[1] + 1), (hip[0] + 8 * perp[0], hip[1] + 8 * perp[1] + 1),
             (neck[0] + 8, neck[1] + 2), (neck[0] - 7, neck[1] + 1)]
    cv.paint(cv.m_poly(torso), R_KIMONO)
    # bare chest in the deep V
    chest = cv.m_poly([(neck[0] - 4, neck[1] + 1), (neck[0] + 4, neck[1] + 1), (neck[0] + 1, neck[1] + 15),
                       (neck[0] - 1, neck[1] + 15)])
    cv.paint(chest, R_SKIN, keyline=False)
    cv.flat(cv.m_line([(neck[0] - 2, neck[1] + 4), (neck[0] + 2, neck[1] + 4)], 1), R_SKIN[2])   # collarbones
    cv.flat(cv.m_line([(neck[0], neck[1] + 7), (neck[0], neck[1] + 11)], 1), R_SKIN[2])          # sternum
    # the lapels: a pale inner edge where the collar folds back
    cv.flat(cv.m_line([(neck[0] - 5, neck[1] + 1), (neck[0] - 1, neck[1] + 16)], 2), R_KIMONO[0])
    cv.flat(cv.m_line([(neck[0] + 5, neck[1] + 1), (neck[0] + 1, neck[1] + 16)], 2), R_KIMONO[2])
    # loose folds where the kimono blouses over the obi
    for off in (-5, 1):
        cv.flat(cv.m_line([(hip[0] + off, hip[1] - 14), (hip[0] + off + 2, hip[1] - 8)], 1), R_KIMONO[2])
    # high-waisted hakama front panel over the kimono
    cv.paint(cv.m_poly([(hip[0] - 9, hip[1] - 4), (hip[0] + 9, hip[1] - 4), (hip[0] + 10, hip[1] + 7),
                        (hip[0] - 10, hip[1] + 7)]), R_SLATE)
    cv.flat(cv.m_line([(hip[0] - 1, hip[1] - 2), (hip[0] - 2, hip[1] + 7)], 1), R_SLATE[2])
    cv.flat(cv.m_line([(hip[0] + 4, hip[1] - 2), (hip[0] + 5, hip[1] + 7)], 1), R_SLATE[2])
    # dark obi, wrapped twice, with the hakama ties over it
    ob = hip[1] - 6
    cv.paint(cv.m_poly([(hip[0] - 9, ob - 2), (hip[0] + 9, ob - 2), (hip[0] + 9, ob + 2), (hip[0] - 9, ob + 2)]), R_OBI)
    cv.flat(cv.m_line([(hip[0] - 9, ob), (hip[0] + 9, ob)], 1), R_OBI[0])
    cv.flat(cv.m_line([(hip[0] - 8, ob + 3), (hip[0] + 9, ob + 2)], 1), R_SLATE[0])

    # --- 9. head: bare-headed, wild hair tied back, the mask pushed to the side of the head
    hx0, hy0 = head
    cv.paint(cv.m_limb((hx0 + 1, hy0 + 5), (neck[0] + 1, neck[1] + 2), 6, 6), R_SKIN)      # neck
    # face in profile, facing forward: forehead, brow ridge, nose, mouth, jaw
    face = cv.m_poly([(hx0 - 3, hy0 - 6), (hx0 + 5, hy0 - 6), (hx0 + 6, hy0 - 2), (hx0 + 8, hy0 + 1),
                      (hx0 + 6, hy0 + 2), (hx0 + 6, hy0 + 4), (hx0 + 5, hy0 + 5), (hx0 + 5, hy0 + 7),
                      (hx0 + 1, hy0 + 8), (hx0 - 3, hy0 + 6)])
    cv.paint(face, R_SKIN)
    cv.flat(cv.m_line([(hx0 + 2, hy0 - 3), (hx0 + 5, hy0 - 3)], 1), R_HAIR[1])             # brow
    cv.flat(cv.m_line([(hx0 + 3, hy0 - 1), (hx0 + 4, hy0 - 1)], 1), INK)                   # eye
    cv.px(hx0 + 2, hy0 - 1, R_SKIN[2])
    cv.flat(cv.m_line([(hx0 + 4, hy0 + 4), (hx0 + 5, hy0 + 4)], 1), R_SKIN[2])             # mouth
    cv.flat(cv.m_line([(hx0 + 1, hy0 + 2), (hx0 + 2, hy0 + 6)], 1), R_SKIN[2])             # cheekbone
    cv.px(hx0 + 4, hy0 + 7, R_HAIR[0])                                                    # stubble
    cv.px(hx0 + 2, hy0 + 7, R_HAIR[0])
    # hair: over the crown and the back of the head, with loose spikes
    cv.paint(cv.m_ellipse(hx0 - 3, hy0 - 4, 6, 5), R_HAIR)
    cv.paint(cv.m_poly([(hx0 - 8, hy0 - 4), (hx0 - 2, hy0 - 4), (hx0 - 2, hy0 + 4), (hx0 - 6, hy0 + 6)]), R_HAIR)
    for k, (dx, ang, ln) in enumerate(((-7, 150, 6), (-4, 118, 7), (-1, 96, 6), (2, 72, 5), (-9, 178, 5))):
        root = (hx0 + dx, hy0 - 6)
        tip = direction(root, ang + math.sin(ph + k) * 6, ln)
        cv.paint(cv.m_limb(root, tip, 3.5, 1.2), R_HAIR)
    # the mask, small, worn on the side of the head over the ear, tilted back
    mc = (hx0 - 4, hy0 + 1)
    mask = cv.m_poly([(mc[0] - 3, mc[1] - 4), (mc[0] + 2, mc[1] - 4), (mc[0] + 3, mc[1] - 1),
                      (mc[0] + 2, mc[1] + 3), (mc[0] - 1, mc[1] + 4), (mc[0] - 3, mc[1] + 2)])
    cv.paint(mask, R_MASK)
    cv.flat(cv.m_line([(mc[0] - 1, mc[1] - 2), (mc[0] + 2, mc[1] - 2)], 1), INK)           # eye slit
    cv.flat(cv.m_line([(mc[0] + 1, mc[1]), (mc[0], mc[1] + 3)], 1), R_VERM[1])             # the stroke
    cv.flat(cv.m_line([(mc[0] + 2, mc[1] - 4), (hx0 + 4, hy0 - 6)], 1), R_VERM[2])         # cord over the crown

    # --- 11. front arm in its wide sleeve
    fhand = p.get("fhand")
    fhand = (sh_f[0] + fhand[0], sh_f[1] + fhand[1]) if fhand else (saya_a[0] + 5, saya_a[1] - 2)
    felbow = ik(sh_f, fhand, UPPER, FORE, bend=p.get("fbend", 1))
    sleeve(cv, sh_f, felbow, fhand, R_KIMONO, R_SKIN, wind, ph)

    # --- 12. weapon in hand
    string = None
    if katana_drawn:
        theta = weapon[1]
        tip = direction(fhand, theta, 30)
        butt = direction(fhand, theta + 180, 7)
        cv.paint(cv.m_limb(fhand, butt, 4, 4), R_CREAM)
        cv.px(*direction(fhand, theta + 180, 3), INK)
        cv.px(*direction(fhand, theta + 180, 5), INK)
        cv.paint(cv.m_limb(fhand, tip, 3, 1.5), R_STEEL)
        edge = [direction(fhand, theta, 3 + i) for i in range(0, 26, 2)]
        for e in edge:
            cv.px(e[0], e[1] - 0.6, WHITE)
        cv.paint(cv.m_ellipse(*direction(fhand, theta, 2), 2.5, 2.5), R_GOLD)
    elif isinstance(weapon, tuple) and weapon[0] == "kama":
        theta = weapon[1]
        end = direction(fhand, theta, 12)
        butt = direction(fhand, theta + 180, 3)
        cv.paint(cv.m_limb(butt, end, 3, 3), R_WOOD)
        hook = [direction(end, theta - 90 + d, 2 + d * 0.06) for d in range(0, 150, 15)]
        cv.paint(cv.m_ribbon([end] + hook, [4, 4, 4, 3.5, 3, 3, 2.5, 2, 1.5, 1.2, 1]), R_STEEL)
        cv.flat(cv.m_ellipse(end[0], end[1], 1.5, 1.5), R_IRON[1])
    elif isinstance(weapon, tuple) and weapon[0] == "bow":
        draw = weapon[1]
        grip = fhand
        top = (grip[0] - 3, grip[1] - 46)
        bottom = (grip[0] - 3, grip[1] + 24)
        limb_pts = []
        for i in range(25):
            u = i / 24
            y = top[1] + (bottom[1] - top[1]) * u
            bulge = math.sin(u * math.pi) * (5 + 3 * draw)
            limb_pts.append((top[0] + bulge, y))
        cv.paint(cv.m_ribbon(limb_pts, [2.4] * 25), R_WOOD)
        cv.flat(cv.m_ellipse(grip[0], grip[1], 2, 3), R_VERM[1])
        nock = bhand
        string = [top, nock, bottom]          # drawn after the outline: a string has no key-line
        cv.flat(cv.m_line([nock, (grip[0] + 16, grip[1] - 1)], 1), R_STRAW[1])
        cv.flat(cv.m_poly([(grip[0] + 16, grip[1] - 3), (grip[0] + 20, grip[1] - 1), (grip[0] + 16, grip[1] + 1)]), R_STEEL[1])
        cv.flat(cv.m_poly([(nock[0], nock[1] - 3), (nock[0] + 5, nock[1] - 1), (nock[0], nock[1] + 1)]), WHITE)

    cv.outline()

    # --- 13. effects, unoutlined
    if string:
        cv.glow(cv.m_line(string, 1), R_CREAM[0], 210)
    if effect:
        kind, a0, a1, r0, r1, colour = effect
        cx, cy = sh_f[0] + 4, sh_f[1] + 2
        cv.glow(arc(cv, cx, cy, r0, r1, a0, a1), colour, 95)
        cv.glow(arc(cv, cx, cy, r1 - 3, r1, a0, a1), colour, 170)
        cv.glow(arc(cv, cx, cy, r1 - 1, r1, a0, a1), WHITE, 235)
    return cv


def build_ren():
    out = []

    def put(name, cv):
        cv.save("Sprites", "Characters", "Ren", f"ren_{name}.png")
        out.append(name)

    # idle: a breathing stance, hand resting on the hilt, cloth drifting
    for i in range(4):
        b = math.sin(i / 4 * math.pi * 2)
        put(f"idle_{i}", ren(dict(legs=((-10, 4), (12, 8 + b * 2)), lean=4 + b,
                                  bhand=(-3, 17 - b)), phase=i / 4 * math.pi * 2))

    # run: eight-beat cycle, arms counter-swinging
    for i in range(8):
        ph = i / 8 * math.pi * 2
        legs = []
        for off in (math.pi, 0.0):
            q = ph + off
            legs.append((34 * math.sin(q), 12 + 52 * max(0.0, math.cos(q))))
        sw = math.sin(ph)
        put(f"run_{i}", ren(dict(legs=tuple(legs), lean=14, hx=44,
                                 fhand=(4 - 8 * sw, 14), bhand=(-4 + 8 * sw, 14), fbend=1, bbend=-1,
                                 wind=176, droop=0.02), phase=ph * 1.5))

    # air
    put("jump_0", ren(dict(legs=((24, 76), (54, 96)), lean=4, fhand=(11, 6), bhand=(-10, 6), air=4,
                           wind=205, droop=0.25), phase=0.4))
    put("jump_1", ren(dict(legs=((14, 60), (40, 80)), lean=2, fhand=(12, 4), bhand=(-11, 4), air=2,
                           wind=190, droop=0.2), phase=1.4))
    put("fall_0", ren(dict(legs=((-14, 22), (22, 34)), lean=0, fhand=(12, -4), bhand=(-12, -2), air=2,
                           wind=140, droop=-0.1), phase=0.8))
    put("fall_1", ren(dict(legs=((-8, 30), (16, 26)), lean=-2, fhand=(12, -6), bhand=(-12, -4), air=2,
                           wind=135, droop=-0.12), phase=2.2))

    # dodge: crouch, dash low, tuck, rise
    put("dodge_0", ren(dict(legs=((-30, 70), (40, 80)), lean=24, fhand=(8, 10), bhand=(-8, 10), wind=175), phase=0.2))
    put("dodge_1", ren(dict(legs=((-62, 12), (64, 96)), lean=52, hx=44, fhand=(12, 6), bhand=(-10, 4),
                            wind=178, droop=0.0), phase=1.0))
    put("dodge_2", ren(dict(legs=((80, 130), (92, 140)), lean=78, hx=40, fhand=(10, 10), bhand=(4, 12),
                            wind=180, droop=0.0), phase=1.8))
    put("dodge_3", ren(dict(legs=((-20, 50), (34, 64)), lean=26, fhand=(8, 8), bhand=(-8, 10), wind=172), phase=2.6))

    # sword: wind-up, the cut, follow-through, recover
    put("sword_0", ren(dict(legs=((-16, 10), (20, 18)), lean=-6, weapon=("katana", 148),
                            fhand=(-4, -12), bhand=(-10, 10))))
    put("sword_1", ren(dict(legs=((-34, 8), (34, 30)), lean=16, hx=44, weapon=("katana", 4),
                            fhand=(16, 0), bhand=(-12, 6), wind=178),
                       effect=("smear", 100, 4, 22, 31, R_MASK[1])))
    put("sword_2", ren(dict(legs=((-36, 6), (36, 34)), lean=22, hx=44, weapon=("katana", -40),
                            fhand=(14, 8), bhand=(-12, 4), wind=178),
                       effect=("smear", 30, -40, 22, 34, R_MASK[1])))
    put("sword_3", ren(dict(legs=((-22, 8), (24, 20)), lean=10, weapon=("katana", 18),
                            fhand=(12, 4), bhand=(-8, 10))))

    # sickle: two quick cuts, the curse-mark red trailing them
    put("sickle_0", ren(dict(legs=((-14, 8), (18, 16)), lean=0, weapon=("kama", 120), fhand=(4, -12))))
    put("sickle_1", ren(dict(legs=((-26, 8), (28, 26)), lean=14, weapon=("kama", -30), fhand=(14, 6)),
                        effect=("smear", 60, -30, 14, 24, R_VERM[0])))
    put("sickle_2", ren(dict(legs=((-26, 8), (28, 26)), lean=14, weapon=("kama", 70), fhand=(13, -6)),
                        effect=("smear", -40, 50, 14, 22, R_VERM[0])))
    put("sickle_3", ren(dict(legs=((-16, 8), (20, 16)), lean=6, weapon=("kama", 30), fhand=(10, 2))))

    # bow: nock, half draw, full draw (Unity picks the frame from the draw progress)
    for i, draw in enumerate((0.0, 0.5, 1.0)):
        put(f"bow_{i}", ren(dict(legs=((-20, 6), (22, 12)), lean=-2, weapon=("bow", draw),
                                 fhand=(17, 0), bhand=(9 - 14 * draw, 0 - 2 * draw), bbend=1)))
    return out


# ---------------------------------------------------------------------------- yokai

EN = 80
EN_FEET = 68


def stride(i, n, amp=26, lift=40):
    ph = i / n * math.pi * 2
    return [(amp * math.sin(ph + off), 8 + lift * max(0.0, math.cos(ph + off))) for off in (math.pi, 0.0)], ph


def rusher(i, n, moving):
    """Ash oni: hunched, horned, long-armed, with a tiger-skin loincloth."""
    cv = Canvas(EN, EN)
    if moving:
        legs, ph = stride(i, n, 30, 44)
    else:
        ph = i / n * math.pi * 2
        legs = [(-12, 10), (14, 14)]
    b = math.sin(ph) * (1.5 if not moving else 1)
    th, sn = 11, 11
    hip = [34, 0]
    rel = []
    for j, (thigh, bend) in enumerate(legs):
        root = (hip[0] + (-3 if j == 0 else 3), 0)
        knee = polar(root, thigh, th)
        foot = polar(knee, thigh - bend, sn)
        rel.append((root, knee, foot))
    hy = EN_FEET - 1 - max(f[1] for _, _, f in rel)
    lg = [((r[0], r[1] + hy), (k[0], k[1] + hy), (f[0], f[1] + hy)) for r, k, f in rel]
    hipp = (hip[0], hy)

    body_c = (hipp[0] + 3, hipp[1] - 12 + b)
    head_c = (body_c[0] + 13, body_c[1] - 6)
    swing = math.sin(ph) * (10 if moving else 3)

    # back arm
    sh_b = (body_c[0] - 4, body_c[1] - 6)
    hb = (sh_b[0] - 4 - swing, sh_b[1] + 20)
    eb = ik(sh_b, hb, 11, 11, -1)
    far = darker(R_ASH, 0.3)
    cv.paint(cv.m_limb(sh_b, eb, 7, 6), far)
    cv.paint(cv.m_limb(eb, hb, 6, 5), far)
    for c in range(3):
        cv.flat(cv.m_line([(hb[0] - 1 + c, hb[1] + 1), (hb[0] - 1 + c, hb[1] + 4)], 1), INK)
    # legs
    for j, (r, k, f) in enumerate(lg):
        ramp = far if j == 0 else R_ASH
        cv.paint(cv.m_limb(r, k, 8, 7), ramp)
        cv.paint(cv.m_limb(k, f, 7, 5), ramp)
        cv.flat(cv.m_poly([(f[0] - 3, f[1]), (f[0] + 5, f[1]), (f[0] + 5, f[1] + 1), (f[0] - 3, f[1] + 1)]), INK)
        cv.px(f[0] + 6, f[1], INK)
    # body: hunched barrel with belly and back muscles
    cv.paint(cv.m_ellipse(body_c[0], body_c[1], 13, 11), R_ASH)
    cv.paint(cv.m_ellipse(body_c[0] + 4, body_c[1] + 4, 7, 6), R_CREAM)
    cv.flat(cv.m_line([(body_c[0] - 8, body_c[1] - 4), (body_c[0] - 2, body_c[1] - 9)], 1), R_ASH[2])
    cv.flat(cv.m_line([(body_c[0] - 9, body_c[1] + 1), (body_c[0] - 4, body_c[1] - 3)], 1), R_ASH[2])
    # tiger-skin loincloth
    lc = cv.m_poly([(hipp[0] - 9, hipp[1] - 5), (hipp[0] + 10, hipp[1] - 5), (hipp[0] + 8, hipp[1] + 5),
                    (hipp[0] + 2, hipp[1] + 7), (hipp[0] - 7, hipp[1] + 5)])
    cv.paint(lc, R_GOLD)
    for x in range(-8, 10, 4):
        cv.flat(cv.m_line([(hipp[0] + x, hipp[1] - 5), (hipp[0] + x + 2, hipp[1] + 4)], 1), INK)
    # head
    cv.paint(cv.m_ellipse(head_c[0], head_c[1], 9, 8), R_ASH)
    # horns
    for hx, lean in ((-4, -10), (4, 12)):
        base = (head_c[0] + hx, head_c[1] - 6)
        pts = [direction(base, 90 + lean - k * 3 * (1 if lean > 0 else -1), k * 1.2) for k in range(9)]
        cv.paint(cv.m_ribbon(pts, [4, 3.6, 3.2, 2.8, 2.4, 2, 1.6, 1.2, 1]), R_VERM)
    # wild hair
    hair = cv.m_poly([(head_c[0] - 10, head_c[1] - 2), (head_c[0] - 14, head_c[1] - 9 + b), (head_c[0] - 6, head_c[1] - 7),
                      (head_c[0] - 9, head_c[1] - 13), (head_c[0] - 1, head_c[1] - 8), (head_c[0] - 3, head_c[1] + 2)])
    cv.paint(hair, R_HAIR)
    # face: brow, eye, snarl
    cv.flat(cv.m_line([(head_c[0] + 1, head_c[1] - 3), (head_c[0] + 7, head_c[1] - 1)], 2), R_ASH[2])
    cv.flat(cv.m_ellipse(head_c[0] + 4, head_c[1], 2, 1.5), R_GOLD[0])
    cv.px(head_c[0] + 5, head_c[1], INK)
    mouth = cv.m_poly([(head_c[0] + 1, head_c[1] + 3), (head_c[0] + 9, head_c[1] + 2), (head_c[0] + 8, head_c[1] + 6),
                       (head_c[0] + 2, head_c[1] + 6)])
    cv.flat(mouth, R_VERM[2])
    for fx in (2, 7):
        cv.flat(cv.m_poly([(head_c[0] + fx, head_c[1] + 3), (head_c[0] + fx + 1, head_c[1] + 3),
                           (head_c[0] + fx + 0.5, head_c[1] + 5)]), WHITE)
    # front arm: long, reaching, clawed
    sh_f = (body_c[0] + 6, body_c[1] - 5)
    hf = (sh_f[0] + 9 + swing, sh_f[1] + 19)
    ef = ik(sh_f, hf, 12, 12, 1)
    cv.paint(cv.m_limb(sh_f, ef, 8, 7), R_ASH)
    cv.paint(cv.m_limb(ef, hf, 7, 6), R_ASH)
    cv.paint(cv.m_ellipse(ef[0], ef[1], 3, 3), R_GOLD)                                    # gold armlet
    for c in range(3):
        cv.flat(cv.m_line([(hf[0] - 1 + c * 2, hf[1] + 2), (hf[0] + c * 2, hf[1] + 6)], 1), INK)
    cv.outline()
    return cv


def lantern(i, n, moving):
    """Chochin-obake: a torn paper lantern with one eye and a long tongue, hopping on one leg."""
    cv = Canvas(EN, EN)
    if moving:
        hop = [0, 4, 8, 9, 6, 1][i % 6]
        squash = 2 if i % 6 == 0 else 0
    else:
        hop = [0, 1, 1, 0][i % 4]
        squash = 0
    cx = 38
    bottom = EN_FEET - 12 - hop
    top = bottom - 38 + squash
    mid = (top + bottom) / 2
    rx = 17 + squash

    # wooden leg and geta
    knee_y = bottom + 6 if hop < 3 else bottom + 8
    cv.paint(cv.m_limb((cx, bottom - 2), (cx - 2, EN_FEET - 4 - max(0, hop - 6)), 4, 4), R_WOOD)
    gy = EN_FEET - max(0, hop - 6) - 1
    cv.paint(cv.m_poly([(cx - 8, gy - 2), (cx + 5, gy - 2), (cx + 5, gy), (cx - 8, gy)]), R_WOOD)
    cv.flat(cv.m_poly([(cx - 6, gy + 1), (cx - 4, gy + 1), (cx - 4, gy + 1), (cx - 6, gy + 1)]), R_WOOD[2])
    cv.flat(cv.m_line([(cx - 6, gy), (cx - 6, gy + 1)], 1), R_WOOD[2])
    cv.flat(cv.m_line([(cx + 2, gy), (cx + 2, gy + 1)], 1), R_WOOD[2])

    # paper body
    body = cv.m_ellipse(cx, mid, rx, (bottom - top) / 2)
    cv.paint(body, R_PAPER)
    # inner flame glow, flickering
    flick = [0, 1, 0, 2, 1, 0][i % 6]
    glow = cv.m_ellipse(cx - 3, mid + 3, 9 + flick, 10 + flick) & body
    cv.rgb[glow] = mix(R_PAPER[0], (255, 214, 120), 0.45)
    core = cv.m_ellipse(cx - 3, mid + 5, 4 + flick * 0.5, 5) & body
    cv.rgb[core] = (255, 236, 170)
    # bamboo ribs
    for k in range(1, 7):
        y = top + (bottom - top) * k / 7
        half = rx * math.sqrt(max(0, 1 - ((y - mid) / ((bottom - top) / 2)) ** 2))
        rib = cv.m_line([(cx - half + 1, y), (cx + half - 1, y)], 1) & body
        cv.rgb[rib] = R_PAPER[2]
    # caps
    cv.paint(cv.m_poly([(cx - 9, top - 3), (cx + 9, top - 3), (cx + 10, top + 2), (cx - 10, top + 2)]), R_LACQUER)
    cv.paint(cv.m_poly([(cx - 9, bottom - 2), (cx + 9, bottom - 2), (cx + 8, bottom + 3), (cx - 8, bottom + 3)]), R_LACQUER)
    cv.flat(cv.m_line([(cx, top - 3), (cx, top - 8)], 1), R_LACQUER[2])
    cv.flat(cv.m_ellipse(cx, top - 9, 2, 1.5), R_GOLD[1])
    # a brush stroke on the paper's far side
    cv.flat(cv.m_line([(cx - 11, mid - 6), (cx - 12, mid + 2), (cx - 9, mid + 7)], 2), R_HAIR[1])
    # torn mouth with teeth, and the tongue
    mouth = cv.m_poly([(cx + 1, mid + 4), (cx + 16, mid + 2), (cx + 15, mid + 8), (cx + 3, mid + 9)])
    cv.flat(mouth, R_VERM[2])
    for tx in (3, 7, 11):
        cv.flat(cv.m_poly([(cx + tx, mid + 3), (cx + tx + 2, mid + 3), (cx + tx + 1, mid + 6)]), WHITE)
    tongue = wave((cx + 12, mid + 7), -55, 16, 9, 2.5, 0.8, i * 1.1)
    cv.paint(cv.m_ribbon(tongue, [5, 5, 4.6, 4.2, 4, 3.6, 3.2, 3, 2.6]), R_VERM)
    # the eye, with a blink on one idle frame
    eye_c = (cx + 5, mid - 8)
    if not moving and i == 2:
        cv.flat(cv.m_line([(eye_c[0] - 6, eye_c[1]), (eye_c[0] + 6, eye_c[1])], 2), INK)
    else:
        cv.paint(cv.m_ellipse(eye_c[0], eye_c[1], 7, 6), R_MASK)
        cv.flat(cv.m_ellipse(eye_c[0] + 2, eye_c[1], 3.5, 3.5), R_VERM[1])
        cv.flat(cv.m_ellipse(eye_c[0] + 2, eye_c[1], 1.6, 2.2), INK)
        cv.px(eye_c[0] + 1, eye_c[1] - 2, WHITE)
        cv.flat(cv.m_line([(eye_c[0] - 7, eye_c[1] - 5), (eye_c[0] + 6, eye_c[1] - 7)], 1), R_PAPER[2])
    cv.outline()
    return cv


def guardian(i, n, moving):
    """Gate-bearer: a squat stone oni carrying a temple door as a shield on its facing side."""
    cv = Canvas(EN, EN)
    rnd = random.Random(7)
    if moving:
        legs, ph = stride(i, n, 18, 26)
    else:
        ph = i / n * math.pi * 2
        legs = [(-8, 6), (10, 8)]
    b = round(math.sin(ph) * (1 if not moving else 1.5))
    hip = [30, 0]
    rel = []
    for j, (thigh, bend) in enumerate(legs):
        root = (hip[0] + (-5 if j == 0 else 4), 0)
        knee = polar(root, thigh, 9)
        foot = polar(knee, thigh - bend, 9)
        rel.append((root, knee, foot))
    hy = EN_FEET - 1 - max(f[1] for _, _, f in rel)
    lg = [((r[0], r[1] + hy), (k[0], k[1] + hy), (f[0], f[1] + hy)) for r, k, f in rel]
    hipp = (hip[0], hy + b)

    far = darker(R_STONE, 0.3)
    for j, (r, k, f) in enumerate(lg):
        ramp = far if j == 0 else R_STONE
        cv.paint(cv.m_limb(r, k, 11, 10), ramp)
        cv.paint(cv.m_limb(k, f, 10, 11), ramp)
        cv.flat(cv.m_poly([(f[0] - 5, f[1] - 1), (f[0] + 6, f[1] - 1), (f[0] + 6, f[1] + 1), (f[0] - 5, f[1] + 1)]), R_STONE[2])
    # body block
    body = cv.m_poly([(hipp[0] - 13, hipp[1] + 3), (hipp[0] + 11, hipp[1] + 3), (hipp[0] + 12, hipp[1] - 22),
                      (hipp[0] - 12, hipp[1] - 24)])
    cv.paint(body, R_STONE)
    # cracks and moss
    for _ in range(4):
        x0 = hipp[0] + rnd.randint(-10, 8)
        y0 = hipp[1] + rnd.randint(-20, 0)
        cv.flat(cv.m_line([(x0, y0), (x0 + rnd.randint(-3, 3), y0 + 3), (x0 + rnd.randint(-3, 3), y0 + 6)], 1) & body, R_STONE[2])
    for _ in range(3):
        cv.flat(cv.m_ellipse(hipp[0] + rnd.randint(-11, 0), hipp[1] - 23 + rnd.randint(0, 2), 2.5, 1.5) & body, R_MOSS[1])
    # shimenawa rope belt
    belt_y = hipp[1] - 4
    cv.paint(cv.m_poly([(hipp[0] - 13, belt_y - 2), (hipp[0] + 12, belt_y - 2), (hipp[0] + 12, belt_y + 2),
                        (hipp[0] - 13, belt_y + 2)]), R_STRAW)
    for x in range(-12, 12, 3):
        cv.flat(cv.m_line([(hipp[0] + x, belt_y + 2), (hipp[0] + x + 2, belt_y - 2)], 1), R_STRAW[2])
    for x, zig in ((-8, 0), (2, 1)):                                            # shide paper streamers
        z = [(hipp[0] + x, belt_y + 2), (hipp[0] + x + 3, belt_y + 5), (hipp[0] + x, belt_y + 8), (hipp[0] + x + 3, belt_y + 11)]
        cv.flat(cv.m_line(z, 2), R_MASK[0])
    # head and helmet
    hc = (hipp[0] - 1, hipp[1] - 30)
    cv.paint(cv.m_ellipse(hc[0], hc[1], 8, 7), R_STONE)
    cv.paint(cv.m_poly([(hc[0] - 10, hc[1] - 2), (hc[0] + 10, hc[1] - 2), (hc[0] + 8, hc[1] - 8), (hc[0] - 8, hc[1] - 9)]), R_IRON)
    horn = [direction((hc[0] - 1, hc[1] - 8), 95 - k * 2, k * 1.3) for k in range(8)]
    cv.paint(cv.m_ribbon(horn, [4, 3.6, 3.2, 2.8, 2.2, 1.8, 1.4, 1]), R_VERM)
    cv.flat(cv.m_ellipse(hc[0] + 4, hc[1] + 1, 2, 1.4), R_GOLD[0])
    cv.px(hc[0] + 5, hc[1] + 1, INK)
    cv.flat(cv.m_line([(hc[0] + 1, hc[1] + 4), (hc[0] + 6, hc[1] + 4)], 1), R_STONE[2])
    # arm behind the door
    sh = (hipp[0] + 8, hipp[1] - 19)
    cv.paint(cv.m_limb(sh, (sh[0] + 6, sh[1] + 9), 9, 8), R_STONE)
    # the door shield
    sx0, sx1 = hipp[0] + 12, hipp[0] + 30
    sy0, sy1 = hipp[1] - 34, hipp[1] + 6
    door = cv.m_poly([(sx0, sy0 + 2), (sx1, sy0), (sx1, sy1 - 2), (sx0, sy1)])
    cv.paint(door, R_WOOD)
    for x in range(sx0 + 4, sx1, 5):                                            # planks and grain
        cv.flat(cv.m_line([(x, sy0 + 2), (x, sy1 - 2)], 1) & door, R_WOOD[2])
        cv.flat(cv.m_line([(x + 2, sy0 + 6 + (x % 7)), (x + 2, sy0 + 12 + (x % 7))], 1) & door, R_WOOD[0])
    for y in (sy0 + 6, sy1 - 8):                                                # iron bands with studs
        cv.paint(cv.m_poly([(sx0, y), (sx1, y - 1), (sx1, y + 3), (sx0, y + 4)]), R_IRON)
        for x in range(sx0 + 3, sx1, 5):
            cv.px(x, y + 1, R_IRON[0])
    # mon crest: a ring with three commas
    mc = ((sx0 + sx1) / 2, (sy0 + sy1) / 2)
    cv.paint(cv.m_ellipse(mc[0], mc[1], 6, 6), R_VERM)
    cv.flat(cv.m_ellipse(mc[0], mc[1], 4, 4), R_WOOD[1])
    for k in range(3):
        a = k * 120 + i * 0
        p0 = direction(mc, a, 2.5)
        cv.flat(cv.m_ellipse(p0[0], p0[1], 1.3, 1.3), R_VERM[1])
    cv.outline()
    return cv


BOSS = 128
BOSS_FEET = 105


def boss(i, n, moving, unmasked):
    """Akabane, the Red Feather. Phase 2: the oni mask splits and Sota's face shows through."""
    cv = Canvas(BOSS, BOSS)
    if moving:
        legs, ph = stride(i, n, 28, 40)
    else:
        ph = i / n * math.pi * 2
        legs = [(-14, 8), (16, 14)]
    b = math.sin(ph) * 1.2
    th, sn = 20, 20
    hipx = 60
    rel = []
    for j, (thigh, bend) in enumerate(legs):
        root = (hipx + (-4 if j == 0 else 4), 0)
        knee = polar(root, thigh, th)
        foot = polar(knee, thigh - bend, sn)
        rel.append((root, knee, foot))
    hy = BOSS_FEET - 1 - max(f[1] for _, _, f in rel)
    lg = [((r[0], r[1] + hy), (k[0], k[1] + hy), (f[0], f[1] + hy)) for r, k, f in rel]
    hip = (hipx, hy)
    neck = (hip[0] + 3, hip[1] - 32 + b)
    head = (neck[0] + 2, neck[1] - 10)

    # red feathered cape
    cape_root = (neck[0] - 6, neck[1] + 2)
    cape = wave(cape_root, 232 if not moving else 215, 46, 18, 4, 1.1, i / n * math.pi * 2, droop=0.05)
    widths = [10 + 12 * u for u in [k / 17 for k in range(18)]]
    cv.paint(cv.m_ribbon(cape, widths), R_VERM)
    for k in range(5, 18, 3):                                                   # feather serrations
        x, y = cape[k]
        cv.flat(cv.m_line([(x - widths[k] / 2, y), (x - widths[k] / 2 - 4, y + 4)], 2), R_VERM[2])
    # back arm
    sh_b = (neck[0] - 7, neck[1] + 4)
    hb = (sh_b[0] - 6, sh_b[1] + 26)
    eb = ik(sh_b, hb, 14, 14, -1)
    cv.paint(cv.m_limb(sh_b, eb, 10, 9), darker(R_LACQUER, 0.1))
    cv.paint(cv.m_limb(eb, hb, 9, 8), darker(R_LACQUER, 0.1))
    # legs: lacquered greaves over steel thigh plates
    for j, (r, k, f) in enumerate(lg):
        dim = 0.3 if j == 0 else 0
        cv.paint(cv.m_limb(r, k, 15, 13), darker(R_STEEL, dim + 0.15))
        cv.paint(cv.m_limb(k, (f[0], f[1] - 3), 12, 13), darker(R_LACQUER, dim))
        cv.flat(cv.m_line([(k[0] - 4, k[1] + 5), (k[0] + 4, k[1] + 5)], 1), R_VERM[1])
        cv.flat(cv.m_poly([(f[0] - 6, f[1] - 2), (f[0] + 9, f[1] - 2), (f[0] + 9, f[1] + 1), (f[0] - 6, f[1] + 1)]), R_LACQUER[2])
    # tassets
    for k, x in enumerate(range(-14, 14, 7)):
        plate = cv.m_poly([(hip[0] + x, hip[1] - 4), (hip[0] + x + 7, hip[1] - 4), (hip[0] + x + 8, hip[1] + 11),
                           (hip[0] + x - 1, hip[1] + 11)])
        cv.paint(plate, R_STEEL if k % 2 else darker(R_STEEL, 0.1))
        for y in (2, 6):
            cv.flat(cv.m_line([(hip[0] + x, hip[1] + y), (hip[0] + x + 7, hip[1] + y)], 1) & plate, R_VERM[1])
    # cuirass: lamellar rows with vermillion lacing
    chest = cv.m_poly([(hip[0] - 14, hip[1] - 2), (hip[0] + 14, hip[1] - 2), (neck[0] + 14, neck[1] + 4),
                       (neck[0] - 14, neck[1] + 4)])
    cv.paint(chest, R_STEEL)
    for y in range(int(neck[1]) + 8, int(hip[1]) - 2, 5):
        cv.flat(cv.m_line([(hip[0] - 16, y), (hip[0] + 16, y)], 1) & chest, R_STEEL[2])
        for x in range(-12, 14, 4):
            cv.px(hip[0] + x, y + 2, R_VERM[1])
    cv.paint(cv.m_poly([(hip[0] - 15, hip[1] - 7), (hip[0] + 15, hip[1] - 7), (hip[0] + 15, hip[1] - 2),
                        (hip[0] - 15, hip[1] - 2)]), R_VERM)
    # sode: big shoulder plates
    for side, ramp in ((-1, darker(R_STEEL, 0.2)), (1, R_STEEL)):
        sx = neck[0] + side * 14
        sode = cv.m_poly([(sx - 7, neck[1] + 1), (sx + 7, neck[1] + 1), (sx + 8, neck[1] + 16), (sx - 6, neck[1] + 16)])
        cv.paint(sode, ramp)
        for y in (5, 10):
            cv.flat(cv.m_line([(sx - 7, neck[1] + 1 + y), (sx + 8, neck[1] + 1 + y)], 1) & sode, R_VERM[1])
    # head: hair, then mask or the broken mask
    cv.paint(cv.m_ellipse(head[0] - 2, head[1] - 1, 10, 10), R_HAIR)
    for k in range(5):                                                         # wild locks
        root = (head[0] - 6 - k * 2, head[1] - 6 + k * 3)
        lock = wave(root, 200 - k * 12, 12, 6, 1.5, 0.8, ph + k)
        cv.paint(cv.m_ribbon(lock, [4, 3.5, 3, 2.5, 2, 1.5]), R_HAIR)
    feather = wave((head[0] - 5, head[1] - 9), 130, 20, 9, 1.5, 0.5, ph)
    cv.paint(cv.m_ribbon(feather, [2, 3, 4, 4, 4, 3.5, 3, 2, 1]), R_VERM)
    face = cv.m_poly([(head[0] - 6, head[1] - 7), (head[0] + 8, head[1] - 7), (head[0] + 9, head[1] + 3),
                      (head[0] + 5, head[1] + 9), (head[0] - 4, head[1] + 9), (head[0] - 6, head[1] + 2)])
    if not unmasked:
        cv.paint(face, R_VERM)
        for hx, ang in ((-4, 110), (6, 70)):
            base = (head[0] + hx, head[1] - 7)
            horn = [direction(base, ang + (k * 3 if hx < 0 else -k * 3), k * 1.4) for k in range(9)]
            cv.paint(cv.m_ribbon(horn, [4, 3.6, 3.2, 2.8, 2.4, 2, 1.6, 1.2, 1]), R_CREAM)
        cv.flat(cv.m_line([(head[0] - 3, head[1] - 3), (head[0] + 1, head[1] - 1)], 2), INK)
        cv.flat(cv.m_line([(head[0] + 4, head[1] - 1), (head[0] + 8, head[1] - 3)], 2), INK)
        cv.flat(cv.m_ellipse(head[0] - 1, head[1] + 1, 1.6, 1.4), R_GOLD[0])
        cv.flat(cv.m_ellipse(head[0] + 6, head[1] + 1, 1.6, 1.4), R_GOLD[0])
        cv.flat(cv.m_poly([(head[0] - 3, head[1] + 5), (head[0] + 8, head[1] + 5), (head[0] + 6, head[1] + 8),
                           (head[0] - 2, head[1] + 8)]), INK)
        for fx in (-1, 5):
            cv.flat(cv.m_poly([(head[0] + fx, head[1] + 5), (head[0] + fx + 2, head[1] + 5), (head[0] + fx + 1, head[1] + 8)]), WHITE)
    else:
        cv.paint(face, R_SKIN)
        left = face & cv.m_poly([(head[0] - 8, head[1] - 9), (head[0] + 1, head[1] - 9), (head[0] + 3, head[1] - 2),
                                 (head[0], head[1] + 2), (head[0] + 2, head[1] + 10), (head[0] - 8, head[1] + 10)])
        cv.paint(left, R_VERM)
        cv.flat(cv.m_line([(head[0] + 1, head[1] - 7), (head[0] + 3, head[1] - 2), (head[0], head[1] + 2),
                           (head[0] + 2, head[1] + 9)], 1), INK)
        cv.flat(cv.m_ellipse(head[0] - 2, head[1] + 1, 1.6, 1.4), R_GOLD[0])
        cv.flat(cv.m_line([(head[0] + 4, head[1] - 2), (head[0] + 8, head[1] - 2)], 1), R_HAIR[1])  # brow
        cv.flat(cv.m_ellipse(head[0] + 6, head[1] + 1, 1.5, 1.0), INK)                              # tired eye
        cv.px(head[0] + 5, head[1] + 1, WHITE)
        cv.flat(cv.m_line([(head[0] + 4, head[1] + 6), (head[0] + 7, head[1] + 6)], 1), R_SKIN[2])
        cv.flat(cv.m_line([(head[0] + 8, head[1] - 4), (head[0] + 7, head[1] + 4)], 1), R_VERM[2])  # dojo scar
        frag = cv.m_poly([(head[0] + 2, head[1] + 10), (head[0] + 7, head[1] + 11), (head[0] + 5, head[1] + 16)])
        cv.paint(frag, R_VERM)                                                                      # a falling piece
    # front arm and the odachi, held low and forward
    sh_f = (neck[0] + 12, neck[1] + 6)
    hf = (sh_f[0] + 12 + math.sin(ph) * 2, sh_f[1] + 20)
    ef = ik(sh_f, hf, 14, 14, 1)
    cv.paint(cv.m_limb(sh_f, ef, 10, 9), R_LACQUER)
    cv.paint(cv.m_limb(ef, hf, 9, 8), R_LACQUER)
    cv.paint(cv.m_ellipse(hf[0], hf[1], 4, 4), R_SKIN)
    theta = 24 if not unmasked else 16
    tip = direction(hf, theta, 50)
    cv.paint(cv.m_limb(hf, direction(hf, theta + 180, 13), 5, 5), R_VERM)
    cv.paint(cv.m_limb(hf, tip, 5, 2), R_STEEL)
    for k in range(4, 46, 3):
        e = direction(hf, theta, k)
        cv.px(e[0], e[1] - 1, WHITE)
    cv.paint(cv.m_ellipse(*direction(hf, theta, 3), 4, 4), R_GOLD)
    cv.outline()
    return cv


def build_yokai():
    for kind, fn, folder in (("rusher", rusher, "Rusher"), ("lantern", lantern, "Lantern"),
                             ("guardian", guardian, "Guardian")):
        for i in range(4):
            fn(i, 4, False).save("Sprites", "Characters", folder, f"{kind}_idle_{i}.png")
        for i in range(6):
            fn(i, 6, True).save("Sprites", "Characters", folder, f"{kind}_move_{i}.png")
    for i in range(4):
        boss(i, 4, False, False).save("Sprites", "Characters", "Akabane", f"akabane_idle_{i}.png")
        boss(i, 4, False, True).save("Sprites", "Characters", "Akabane", f"akabane_p2_idle_{i}.png")
    for i in range(6):
        boss(i, 6, True, False).save("Sprites", "Characters", "Akabane", f"akabane_move_{i}.png")
        boss(i, 6, True, True).save("Sprites", "Characters", "Akabane", f"akabane_p2_move_{i}.png")


# ---------------------------------------------------------------------------- props

def torii():
    """The level exit, 3x4 units. The exit trigger is 2x4; the beam overhangs it."""
    cv = Canvas(96, 128)
    for x0 in (24, 64):                                                        # pillars on stone bases
        cv.paint(cv.m_poly([(x0, 28), (x0 + 8, 28), (x0 + 9, 118), (x0 - 1, 118)]), R_VERM)
        cv.paint(cv.m_poly([(x0 - 4, 116), (x0 + 12, 116), (x0 + 12, 127), (x0 - 4, 127)]), R_LACQUER)
        cv.paint(cv.m_poly([(x0 - 2, 108), (x0 + 10, 108), (x0 + 10, 117), (x0 - 2, 117)]), R_LACQUER)
    cv.paint(cv.m_poly([(14, 36), (82, 36), (82, 42), (14, 42)]), R_VERM)       # nuki
    cv.paint(cv.m_poly([(44, 18), (52, 18), (52, 36), (44, 36)]), R_VERM)       # strut
    cv.paint(cv.m_poly([(41, 20), (55, 20), (55, 33), (41, 33)]), R_LACQUER)    # plaque
    cv.paint(cv.m_poly([(43, 22), (53, 22), (53, 31), (43, 31)]), R_GOLD)
    cv.flat(cv.m_line([(48, 23), (48, 30)], 1), R_LACQUER[1])
    cv.flat(cv.m_line([(45, 26), (51, 26)], 1), R_LACQUER[1])
    cv.paint(cv.m_poly([(4, 12), (92, 12), (88, 18), (8, 18)]), R_VERM)         # kasagi
    top = cv.m_poly([(0, 4), (8, 8), (88, 8), (96, 4), (96, 9), (88, 12), (8, 12), (0, 9)])
    cv.paint(top, R_LACQUER)
    # shimenawa rope and shide across the nuki
    rope = [(18 + k * 4, 46 + 3 * math.sin(k / 15 * math.pi)) for k in range(16)]
    cv.paint(cv.m_ribbon(rope, [4] * 16), R_STRAW)
    for x in (30, 48, 66):
        z = [(x, 48), (x + 3, 52), (x, 56), (x + 3, 60)]
        cv.flat(cv.m_line(z, 2), R_MASK[0])
    cv.outline()
    return cv


# ---------------------------------------------------------------------------- terrain

SEASONS = {
    "spring": dict(sky0=(244, 208, 210), sky1=(252, 240, 222), far=(184, 164, 204), far_d=(150, 128, 176),
                   mid=(116, 94, 134), mid_d=(96, 76, 114), near=(66, 46, 72), fill=(110, 82, 96), fill_d=(84, 60, 76),
                   fill_l=(132, 104, 116), top=(152, 194, 112), top_d=(110, 150, 84), accent=(248, 172, 196),
                   accent_d=(222, 120, 152), sun=(236, 104, 76), roof=(92, 60, 80), weather="petals"),
    "summer": dict(sky0=(66, 92, 110), sky1=(146, 166, 166), far=(52, 70, 104), far_d=(38, 52, 84),
                   mid=(34, 76, 68), mid_d=(26, 60, 54), near=(18, 40, 38), fill=(54, 64, 62), fill_d=(38, 46, 46),
                   fill_l=(72, 84, 80), top=(66, 134, 84), top_d=(44, 100, 64), accent=(52, 116, 82),
                   accent_d=(30, 82, 58), sun=(214, 224, 218), roof=(30, 40, 52), weather="rain"),
    "autumn": dict(sky0=(226, 130, 70), sky1=(248, 212, 162), far=(172, 88, 66), far_d=(140, 66, 52),
                   mid=(118, 56, 44), mid_d=(98, 44, 36), near=(64, 30, 28), fill=(96, 60, 44), fill_d=(72, 42, 34),
                   fill_l=(118, 78, 58), top=(198, 112, 48), top_d=(160, 80, 36), accent=(228, 90, 44),
                   accent_d=(182, 56, 32), sun=(250, 236, 200), roof=(70, 36, 34), weather="leaves"),
    "winter": dict(sky0=(172, 192, 220), sky1=(234, 240, 248), far=(208, 220, 238), far_d=(168, 184, 212),
                   mid=(98, 114, 148), mid_d=(80, 94, 128), near=(40, 46, 66), fill=(76, 86, 110), fill_d=(56, 64, 86),
                   fill_l=(96, 106, 132), top=(246, 250, 254), top_d=(204, 216, 236), accent=(246, 250, 254),
                   accent_d=(196, 210, 232), sun=(252, 252, 255), roof=(54, 60, 84), weather="snow"),
    "arena": dict(sky0=(14, 14, 22), sky1=(44, 30, 46), far=(32, 28, 42), far_d=(22, 20, 30),
                  mid=(26, 22, 34), mid_d=(20, 18, 28), near=(10, 10, 16), fill=(38, 36, 48), fill_d=(26, 24, 34),
                  fill_l=(52, 50, 64), top=(72, 68, 86), top_d=(52, 48, 64), accent=(208, 58, 44),
                  accent_d=(146, 36, 32), sun=(208, 58, 44), roof=(16, 14, 22), weather="embers"),
}


def ground_tiles(name, p):
    """32x32 stone fill and a 32x16 top edge (rows 0-7 stand above the walkable surface)."""
    rnd = random.Random(name)
    cv = Canvas(32, 32)
    cv.flat(np.ones((32, 32), bool), p["fill_d"])
    # staggered stone courses, each stone shaded on its own; wraps in both axes
    for row, y0 in enumerate((0, 11, 22)):
        h = 10 if row < 2 else 9
        off = (row % 2) * 8
        for x0 in range(-16 + off, 32, 16):
            w = 15
            stone = np.zeros((32, 32), bool)
            for dx in range(w):
                x = (x0 + dx) % 32
                stone[y0:y0 + h, x] = True
            m = stone.copy()
            ramp = (p["fill_l"], p["fill"], mix(p["fill"], p["fill_d"], 0.6))
            cv.paint(m, ramp, keyline=False)
            for _ in range(2):
                cv.px((x0 + rnd.randint(2, 12)) % 32, y0 + rnd.randint(2, h - 2), p["fill_d"])
    cv.save("Sprites", "Terrain", f"{name}_fill.png")

    top = Canvas(32, 16)
    for x in range(32):
        h = 2 + int(2.5 + 2.5 * math.sin(2 * math.pi * x / 16 + 1.3) + 1.2 * math.sin(2 * math.pi * x / 8))
        top.flat(top.m_line([(x, 8 - h), (x, 15)], 1), p["top"])
    top.flat(top.m_line([(0, 12), (31, 12)], 2), p["top_d"])
    top.flat(top.m_line([(0, 15), (31, 15)], 1), p["fill_d"])
    for x in range(0, 32, 3):
        top.px(x, 9 + (x * 5) % 3, p["top_d"])
    for x in (4, 13, 21, 27):                                                  # blossoms / leaves / berries
        top.flat(top.m_ellipse(x, 7, 1.5, 1.2), p["accent"])
        top.px(x, 8, p["accent_d"])
    top.save("Sprites", "Terrain", f"{name}_top.png")


# ---------------------------------------------------------------------------- backgrounds

BG_W, BG_H = 640, 360


def periodic(x, terms):
    return sum(a * math.sin(2 * math.pi * k * x / BG_W + ph) for k, a, ph in terms)


def bg_sky(name, p):
    cv = Canvas(BG_W, BG_H)
    bands = 14
    for y in range(BG_H):
        t = y / (BG_H - 1)
        band = min(bands - 1, int(t * bands))
        frac = t * bands - band
        c0 = mix(p["sky0"], p["sky1"], band / (bands - 1))
        c1 = mix(p["sky0"], p["sky1"], min(1, (band + 1) / (bands - 1)))
        row = np.array([c1 if (frac > 0.75 and (x + y) % 2 == 0) or (frac > 0.9) else c0 for x in range(BG_W)], np.uint8)
        cv.rgb[y] = row
        cv.alpha[y] = 255
    # sun / moon with a halo ring
    sx, sy, r = 456, 92, (44 if name == "arena" else 30)
    cv.flat(cv.m_ellipse(sx, sy, r + 10, r + 10) & ~cv.m_ellipse(sx, sy, r + 7, r + 7), mix(p["sun"], p["sky0"], 0.55))
    cv.flat(cv.m_ellipse(sx, sy, r, r), p["sun"])
    if name == "arena":
        cv.flat(cv.m_ellipse(sx - 6, sy - 5, r - 10, r - 10), mix(p["sun"], (255, 140, 110), 0.35))
        for cx, cy, cr in ((sx + 14, sy + 8, 6), (sx - 12, sy + 16, 4), (sx + 4, sy - 18, 5)):
            cv.flat(cv.m_ellipse(cx, cy, cr, cr), mix(p["sun"], (90, 20, 20), 0.35))
    # Hokusai cloud scrolls: a band with curled heads
    cloud = mix(p["sky1"], WHITE, 0.55) if name != "arena" else (58, 42, 60)
    line = mix(cloud, p["sky0"], 0.45)
    for cx0, cy0, length in ((60, 124, 150), (300, 66, 110), (520, 170, 130), (180, 210, 90)):
        band = np.zeros((BG_H, BG_W), bool)
        for i in range(length):
            x = (cx0 + i) % BG_W
            band[cy0:cy0 + 7, x] = True
        cv.flat(band, cloud)
        for k in range(4):
            ex = (cx0 + k * length // 4 + 10) % BG_W
            cv.flat(cv.m_ellipse(ex, cy0 - 4, 12, 9), cloud)
            spiral = [(ex + math.cos(a) * (8 - a), cy0 - 4 + math.sin(a) * (6 - a * 0.7)) for a in np.linspace(0, 7, 24)]
            cv.flat(cv.m_line(spiral, 1), line)
        cv.flat(cv.m_line([(cx0, cy0 + 7), (cx0 + length, cy0 + 7)], 1), line)
    # birds
    rnd = random.Random(name + "birds")
    if name in ("spring", "autumn", "winter"):
        for _ in range(7):
            bx, by = rnd.randrange(BG_W), rnd.randrange(40, 160)
            cv.flat(cv.m_line([(bx - 3, by - 2), (bx, by), (bx + 3, by - 2)], 1), mix(p["sky0"], INK, 0.6))
    return cv


def bg_far(name, p):
    cv = Canvas(BG_W, BG_H)
    back = [(2, 10, 1.4), (5, 6, 0.3), (9, 3, 2.1)]
    front = [(1, 12, 0.4), (3, 8, 1.1), (5, 5, 2.0), (11, 2, 0.3)]
    for x in range(BG_W):
        hb = int(170 + periodic(x, back))
        cv.flat(cv.m_line([(x, hb), (x, BG_H - 1)], 1), mix(p["far"], p["sky1"], 0.35))
    for x in range(BG_W):
        h = 208 + periodic(x, front)
        d = abs(x - 220)
        if d < 140:
            h = min(h, 93 + d * 0.84)
        top = int(h)
        cv.flat(cv.m_line([(x, top), (x, BG_H - 1)], 1), p["far"])
        if (x // 3) % 7 == 0 and d >= 140:
            cv.flat(cv.m_line([(x, top + 6), (x, top + 26)], 1), p["far_d"])
        cv.flat(cv.m_line([(x, top + 52), (x, BG_H - 1)], 1), p["far_d"])
        if d < 140 and top < 150 and name != "arena":
            snow = (250, 250, 252) if name != "autumn" else (246, 232, 214)
            depth = 150 - top
            drip = 8 * (math.sin(x * 0.55) > 0.3) + 4 * (math.sin(x * 1.7) > 0.6)
            cap = int(min(depth, 30) + drip)
            cv.flat(cv.m_line([(x, top), (x, top + cap)], 1), snow)
            if x < 220 and x % 2 == 0:
                cv.px(x, top + cap // 2, mix(snow, p["far_d"], 0.25))
    # mist band
    for y in range(236, 252):
        for x in range(BG_W):
            if (x + y) % (2 if y % 4 else 3) == 0:
                cv.px(x, y, mix(p["sky1"], p["far"], 0.3))
    if name == "arena":
        for x0 in range(30, BG_W, 128):                                        # the bandit fort
            cv.flat(cv.m_poly([(x0, 150), (x0 + 60, 150), (x0 + 60, 230), (x0, 230)]), p["far_d"])
            cv.flat(cv.m_poly([(x0 - 14, 154), (x0 + 30, 126), (x0 + 74, 154)]), p["far_d"])
            cv.flat(cv.m_poly([(x0 + 4, 186), (x0 + 56, 186), (x0 + 30, 170)]), p["far_d"])
            for wx in (14, 40):
                cv.flat(cv.m_poly([(x0 + wx, 196), (x0 + wx + 6, 196), (x0 + wx + 6, 206), (x0 + wx, 206)]), (180, 60, 40))
    return cv


def tree(cv, x, base, kind, p, rnd, scale=1.0):
    s = scale
    if kind in ("blossom", "maple"):
        trunk = [(x, base), (x + 2 * s, base - 12 * s), (x - 1 * s, base - 22 * s)]
        cv.flat(cv.m_line(trunk, max(2, 3 * s)), p["near"])
        cv.flat(cv.m_line([(x + 1, base - 14 * s), (x + 9 * s, base - 22 * s)], max(1, 2 * s)), p["near"])
        for _ in range(9):
            ox, oy = rnd.uniform(-14, 14) * s, rnd.uniform(-38, -20) * s
            r = rnd.uniform(5, 9) * s
            cv.flat(cv.m_ellipse(x + ox, base + oy, r, r * 0.8), p["accent"])
        for _ in range(6):
            ox, oy = rnd.uniform(-12, 12) * s, rnd.uniform(-32, -18) * s
            r = rnd.uniform(3, 6) * s
            cv.flat(cv.m_ellipse(x + ox, base + oy, r, r * 0.8), p["accent_d"])
        for _ in range(5):
            ox, oy = rnd.uniform(-12, 12) * s, rnd.uniform(-40, -28) * s
            cv.flat(cv.m_ellipse(x + ox, base + oy, 2 * s, 1.5 * s), mix(p["accent"], WHITE, 0.4))
    elif kind == "pine":
        cv.flat(cv.m_line([(x, base), (x, base - 18 * s)], max(2, 3 * s)), p["near"])
        for i, w in enumerate((6, 10, 14, 17)):
            y = base - 52 * s + i * 11 * s
            cv.flat(cv.m_poly([(x - w * s, y + 14 * s), (x + 0.5, y), (x + w * s + 1, y + 14 * s)]), p["mid_d"])
            cv.flat(cv.m_poly([(x, y + 2), (x + w * s, y + 14 * s), (x + 2, y + 14 * s)]), p["mid"])
            if p["weather"] == "snow":
                cv.flat(cv.m_line([(x - w * s + 3, y + 12 * s), (x + w * s - 2, y + 12 * s)], 2), (240, 244, 252))
    elif kind == "bamboo":
        for k in range(3):
            bx = x + k * 5 * s
            h = (60 + k * 8) * s
            cv.flat(cv.m_line([(bx, base), (bx + 2, base - h)], max(2, 2 * s)), p["mid_d"])
            for j in range(1, 6):
                cv.px(bx + 1, base - h * j / 6, p["near"])


def pagoda(cv, x, base, c, c2):
    for i in range(5):
        w = 24 - i * 3.5
        y = base - i * 17
        cv.flat(cv.m_poly([(x - w + 8, y - 13), (x + w - 8, y - 13), (x + w - 8, y), (x - w + 8, y)]), c)
        cv.flat(cv.m_poly([(x - w - 3, y - 11), (x - w + 2, y - 16), (x + w - 2, y - 16), (x + w + 3, y - 11),
                           (x + w - 3, y - 13), (x - w + 3, y - 13)]), c2)
    cv.flat(cv.m_line([(x, base - 84), (x, base - 104)], 2), c2)
    for k in range(5):
        cv.flat(cv.m_line([(x - 3, base - 88 - k * 3), (x + 3, base - 88 - k * 3)], 1), c2)


def houses(cv, x, base, p, rnd):
    for k in range(rnd.randint(2, 4)):
        w = rnd.randint(14, 22)
        hx = x + k * (w + 4)
        cv.flat(cv.m_poly([(hx, base), (hx + w, base), (hx + w, base - 10), (hx, base - 10)]), p["mid"])
        cv.flat(cv.m_poly([(hx - 3, base - 9), (hx + w / 2, base - 18), (hx + w + 3, base - 9)]), p["roof"])
        cv.flat(cv.m_poly([(hx + 4, base - 7), (hx + 8, base - 7), (hx + 8, base - 3), (hx + 4, base - 3)]),
                mix(p["accent"], (255, 220, 140), 0.5) if p["weather"] != "embers" else (200, 80, 40))


def bg_mid(name, p):
    cv = Canvas(BG_W, BG_H)
    rnd = random.Random(name + "mid")
    terms = [(2, 10, 0.9), (4, 6, 2.2), (7, 3, 0.1), (13, 1.2, 1.0)]
    tops = []
    for x in range(BG_W):
        top = int(248 + periodic(x, terms))
        tops.append(top)
        cv.flat(cv.m_line([(x, top), (x, BG_H - 1)], 1), p["mid"])
        cv.flat(cv.m_line([(x, top + 30 + int(4 * math.sin(x / 9))), (x, BG_H - 1)], 1), p["mid_d"])
    kind = {"spring": "blossom", "summer": "pine", "autumn": "maple", "winter": "pine"}.get(name)
    if name == "arena":
        for x in range(20, BG_W, 64):
            t = tops[x]
            cv.flat(cv.m_line([(x, t - 60), (x, t)], 2), p["near"])
            cv.flat(cv.m_poly([(x + 2, t - 60), (x + 16, t - 60), (x + 16, t - 34), (x + 2, t - 34)]), R_VERM[2])
            cv.flat(cv.m_ellipse(x + 9, t - 47, 3, 3), R_VERM[1])
            cv.flat(cv.m_ellipse(x + 30, t - 20, 4, 6), (230, 140, 60))           # a torch
            cv.flat(cv.m_line([(x + 30, t - 16), (x + 30, t)], 2), p["near"])
    else:
        pagoda(cv, 500, tops[500] + 4, p["mid"], p["roof"])
        houses(cv, 120, tops[130] + 4, p, rnd)
        for x in range(14, BG_W - 14, 34):
            xx = x + rnd.randint(-6, 6)
            if 470 < xx < 530 or 110 < xx < 200:
                continue
            tree(cv, xx, tops[xx] + 4, kind, p, rnd, scale=rnd.uniform(0.8, 1.15))
        if name == "summer":
            for x in (60, 260, 380):
                tree(cv, x, tops[x] + 6, "bamboo", p, rnd)
        for x in (90, 330, 590):                                                # stone lanterns
            t = tops[x] + 4
            c = mix(p["mid_d"], INK, 0.2)
            cv.flat(cv.m_poly([(x - 3, t), (x + 3, t), (x + 2, t - 10), (x - 2, t - 10)]), c)
            cv.flat(cv.m_poly([(x - 6, t - 10), (x + 6, t - 10), (x + 4, t - 16), (x - 4, t - 16)]), c)
            cv.flat(cv.m_poly([(x - 2, t - 15), (x + 2, t - 15), (x + 2, t - 12), (x - 2, t - 12)]), (250, 210, 130))
            cv.flat(cv.m_poly([(x - 8, t - 16), (x + 8, t - 16), (x, t - 22)]), c)
    return cv


def bg_near(name, p):
    cv = Canvas(BG_W, BG_H)
    rnd = random.Random(name + "near")
    terms = [(3, 8, 0.2), (6, 4, 1.7), (11, 2, 0.5), (19, 1, 2.0)]
    for x in range(BG_W):
        top = int(312 + periodic(x, terms))
        cv.flat(cv.m_line([(x, top), (x, BG_H - 1)], 1), p["near"])
        if x % 3 == 0:
            cv.flat(cv.m_line([(x, top - 3 - (x * 7) % 5), (x, top)], 1), p["near"])
    # foreground plants: reeds and a few big leaves
    for x in range(10, BG_W, 46):
        base = int(312 + periodic(x, terms)) + 2
        h = rnd.randint(18, 34)
        for k in range(3):
            cv.flat(cv.m_line([(x + k * 3, base), (x + k * 3 + rnd.randint(-4, 4), base - h + k * 4)], 1), p["near"])
        if name in ("summer", "spring"):
            cv.flat(cv.m_ellipse(x + 12, base - 6, 7, 3), p["near"])
    w = p["weather"]
    for _ in range(320 if w in ("rain", "snow") else 120):
        x, y = rnd.randrange(BG_W), rnd.randrange(0, 300)
        if w == "rain":
            cv.glow(cv.m_line([(x, y), (x - 3, y + 10)], 1), (196, 216, 226), 140)
        elif w == "snow":
            r = rnd.choice((0.6, 0.6, 1.2))
            cv.glow(cv.m_ellipse(x, y, r, r), WHITE, 230)
        elif w == "petals":
            cv.px(x, y, p["accent"]); cv.px(x + 1, y + 1, p["accent_d"]); cv.px(x + 1, y, p["accent"])
        elif w == "leaves":
            cv.px(x, y, p["accent"]); cv.px(x + 1, y, p["accent_d"]); cv.px(x, y + 1, p["accent_d"]); cv.px(x - 1, y, p["accent"])
        elif w == "embers":
            cv.glow(cv.m_ellipse(x, y, 0.8, 0.8), (255, 140, 80), 220)
    return cv


def build_world():
    for name, p in SEASONS.items():
        ground_tiles(name, p)
        bg_sky(name, p).save("Backgrounds", name, "sky.png")
        bg_far(name, p).save("Backgrounds", name, "far.png")
        bg_mid(name, p).save("Backgrounds", name, "mid.png")
        bg_near(name, p).save("Backgrounds", name, "near.png")


# ---------------------------------------------------------------------------- preview

def contact_sheet(out_path):
    files = []
    for dirpath, _, names in os.walk(os.path.join(ART, "Sprites", "Characters")):
        for n in sorted(names):
            if n.endswith(".png"):
                files.append(os.path.join(dirpath, n))
    scale, cell, cols = 3, 128 * 3 + 8, 8
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell, rows * cell), (205, 200, 190, 255))
    for i, f in enumerate(files):
        im = Image.open(f)
        im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        sheet.alpha_composite(im, ((i % cols) * cell + 4, (i // cols) * cell + 4))
    sheet.save(out_path)

    comps = []
    for name in SEASONS:
        layers = [Image.open(os.path.join(ART, "Backgrounds", name, f"{l}.png")) for l in ("sky", "far", "mid", "near")]
        comp = layers[0].copy()
        for l in layers[1:]:
            comp.alpha_composite(l)
        comps.append(comp)
    out = Image.new("RGBA", (BG_W * 2, BG_H * 3), (0, 0, 0, 255))
    for i, c in enumerate(comps):
        out.paste(c, ((i % 2) * BG_W, (i // 2) * BG_H))
    out.save(out_path.replace(".png", "_bg.png"))


def remove_stale(folder):
    """
    Delete character frames this run did not write (and their .meta), so Unity never loads a
    frame left over from an earlier, longer cycle. Frames that were rewritten keep their .meta,
    and with it their GUID, so nothing that references them breaks.
    """
    path = os.path.join(ART, "Sprites", "Characters", folder)
    if not os.path.isdir(path):
        return
    for n in os.listdir(path):
        full = os.path.join(path, n)
        if n.endswith(".png") and os.path.normcase(full) not in WRITTEN:
            os.remove(full)
            if os.path.exists(full + ".meta"):
                os.remove(full + ".meta")


if __name__ == "__main__":
    build_ren()
    build_yokai()
    for f in ("Ren", "Rusher", "Lantern", "Guardian", "Akabane"):
        remove_stale(f)
    torii().save("Sprites", "Props", "torii.png")
    build_world()
    if "--preview" in sys.argv:
        i = sys.argv.index("--preview")
        target = sys.argv[i + 1] if i + 1 < len(sys.argv) else os.path.join(ROOT, "art_preview.png")
        contact_sheet(target)
    print("Art written to", ART)
