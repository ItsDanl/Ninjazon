"""
Ninjazon asset generator.

Builds every generated texture, font and sound effect the game loads from
Assets/Ninjazon/Resources/NZ.  Run it from anywhere:

    python3 gen_assets.py "<path to>/2D PLATFORMER"

Why a script instead of hand-drawn files?  It keeps the whole UI kit in one
consistent style (same palette, same pixel scale) and it can be re-run any
time you want to tweak a colour or size.

Most UI sprites are drawn WHITE on purpose: the game tints them in code
(Image.color), so one sprite can be a cyan button, a pink button, etc.
"""
import math
import os
import random
import struct
import sys
import uuid
import urllib.request
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJECT = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = os.path.join(PROJECT, "Assets/Ninjazon/Resources/NZ")
ART = os.path.join(OUT, "Art")
UI = os.path.join(OUT, "UI")
FX = os.path.join(OUT, "FX")
SFX = os.path.join(OUT, "Audio")
FONTS = os.path.join(OUT, "Fonts")
for d in (OUT, ART, UI, FX, SFX, FONTS):
    os.makedirs(d, exist_ok=True)

random.seed(7)
np.random.seed(7)

# ---------------------------------------------------------------- metas ----
TEXTURE_META = """fileFormatVersion: 2
guid: {guid}
TextureImporter:
  internalIDToNameTable: []
  externalObjects: {{}}
  serializedVersion: 13
  mipmaps:
    mipMapMode: 0
    enableMipMap: 0
    sRGBTexture: 1
    linearTexture: 0
    fadeOut: 0
    borderMipMap: 0
    mipMapsPreserveCoverage: 0
    alphaTestReferenceValue: 0.5
    mipMapFadeDistanceStart: 1
    mipMapFadeDistanceEnd: 3
  bumpmap:
    convertToNormalMap: 0
    externalNormalMap: 0
    heightScale: 0.25
    normalMapFilter: 0
    flipGreenChannel: 0
  isReadable: {readable}
  streamingMipmaps: 0
  streamingMipmapsPriority: 0
  vTOnly: 0
  ignoreMipmapLimit: 0
  grayScaleToAlpha: 0
  generateCubemap: 6
  cubemapConvolution: 0
  seamlessCubemap: 0
  textureFormat: 1
  maxTextureSize: 4096
  textureSettings:
    serializedVersion: 2
    filterMode: {filter}
    aniso: 1
    mipBias: 0
    wrapU: {wrap}
    wrapV: {wrap}
    wrapW: {wrap}
  nPOTScale: 0
  lightmap: 0
  compressionQuality: 50
  spriteMode: 1
  spriteExtrude: 1
  spriteMeshType: 0
  alignment: 0
  spritePivot: {{x: 0.5, y: 0.5}}
  spritePixelsToUnits: 100
  spriteBorder: {{x: 0, y: 0, z: 0, w: 0}}
  spriteGenerateFallbackPhysicsShape: 0
  alphaUsage: 1
  alphaIsTransparency: 1
  spriteTessellationDetail: -1
  textureType: 8
  textureShape: 1
  singleChannelComponent: 0
  flipbookRows: 1
  flipbookColumns: 1
  maxTextureSizeSet: 0
  compressionQualitySet: 0
  textureFormatSet: 0
  ignorePngGamma: 0
  applyGammaDecoding: 0
  swizzle: 50462976
  cookieLightType: 0
  platformSettings:
  - serializedVersion: 4
    buildTarget: DefaultTexturePlatform
    maxTextureSize: 4096
    resizeAlgorithm: 0
    textureFormat: -1
    textureCompression: 0
    compressionQuality: 50
    crunchedCompression: 0
    allowsAlphaSplitting: 0
    overridden: 0
    ignorePlatformSupport: 0
    androidETC2FallbackOverride: 0
    forceMaximumCompressionQuality_BC6H_BC7: 0
  spriteSheet:
    serializedVersion: 2
    sprites: []
    outline: []
    customData:
    physicsShape: []
    bones: []
    spriteID:
    internalID: 0
    vertices: []
    indices:
    edges: []
    weights: []
    secondaryTextures: []
    spriteCustomMetadata:
      entries: []
    nameFileIdTable: {{}}
  mipmapLimitGroupName:
  pSDRemoveMatte: 0
  userData:
  assetBundleName:
  assetBundleVariant:
"""


def stable_guid(path):
    """Same file path -> same GUID every run, so re-running never breaks references."""
    rel = os.path.relpath(path, PROJECT).replace("\\", "/")
    return uuid.uuid5(uuid.NAMESPACE_URL, "ninjazon:" + rel).hex


def save_png(img, folder, name, smooth=False, readable=False, wrap_repeat=False):
    path = os.path.join(folder, name + ".png")
    img.save(path)
    meta = path + ".meta"
    with open(meta, "w", newline="\n") as f:
        f.write(TEXTURE_META.format(
            guid=stable_guid(path),
            filter=1 if smooth else 0,      # 0 = Point (crisp pixels), 1 = Bilinear (soft glows)
            readable=1 if readable else 0,  # readable textures can be recoloured in code
            wrap=0 if wrap_repeat else 1))
    return path


def upscale(img, k):
    return img.resize((img.width * k, img.height * k), Image.NEAREST)


WHITE = (255, 255, 255, 255)

# ------------------------------------------------------------- UI kit -------
K = 4  # every UI "pixel" becomes 4x4 real pixels -> chunky pixel-art look


# The panel/button frame language comes from the free "Pixel UI Sci-Fi" pack
# (Assets/PixelUISciFiFree): cut top-left/bottom-right corners with bright accent
# pixels on them. We rebuild its panel in WHITE/grey so code can tint it any colour.
KIT = os.path.join(PROJECT, "Assets/PixelUISciFiFree/Sprites")
KIT_K = 5  # kit border = 4px -> 20px after upscaling, matching Art.Sliced(..., 20f) in UIKit.cs


def kit_image(*parts):
    return Image.open(os.path.join(KIT, *parts)).convert("RGBA")


def white_rgba(alpha, grey=None):
    """A white (or grey) sprite with the given alpha array. Tinted in code."""
    h, w = alpha.shape
    rgb = np.full((h, w), 255) if grey is None else grey
    arr = np.dstack([rgb, rgb, rgb, alpha]).astype("uint8")
    return Image.fromarray(arr, "RGBA")


def chamfer_sprites():
    panel = np.array(kit_image("themes", "cyan", "panel.png")).astype(int)
    solid = panel[:, :, 3] > 0
    lum = panel[:, :, :3].max(axis=2)
    border = solid & (lum > 60)      # the kit's fill is near-black, its frame is bright
    accent = border & (lum > 180)    # corner accent pixels
    inner = solid & ~border

    save_png(upscale(white_rgba(np.where(solid, 255, 0)), KIT_K), UI, "chamfer_fill")
    # Two-tone frame: accents stay white, plain edges are grey (60%) once tinted.
    save_png(upscale(white_rgba(np.where(border, 255, 0), np.where(accent, 255, 150)), KIT_K), UI, "chamfer_frame")
    # One-pixel highlight just under the top edge: a hard pixel bevel instead of a soft gradient.
    top = inner & np.roll(border, 1, axis=0)
    save_png(upscale(white_rgba(np.where(top, 255, 0)), KIT_K), UI, "chamfer_sheen")

    # Hatched stripe overlay (diagonal lines) for "danger" and locked states.
    st = Image.new("L", (16, 16), 0)
    sd = ImageDraw.Draw(st)
    for i in range(-16, 32, 6):
        sd.line([(i, 16), (i + 16, 0)], fill=70, width=2)
    stripes = Image.merge("RGBA", (*[Image.new("L", (16, 16), 255)] * 3, st))
    save_png(upscale(stripes, K), UI, "stripes", wrap_repeat=True)


def circle_sprites():
    n = 24
    big = 24 * 8
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).ellipse([4, 4, big - 5, big - 5], fill=255)
    m = m.resize((n, n), Image.LANCZOS).point(lambda v: 255 if v > 110 else 0)
    fill = Image.merge("RGBA", (*[Image.new("L", (n, n), 255)] * 3, m))
    save_png(upscale(fill, K), UI, "circle_fill")
    inner = Image.new("L", (big, big), 0)
    ImageDraw.Draw(inner).ellipse([4 + 16, 4 + 16, big - 5 - 16, big - 5 - 16], fill=255)
    inner = inner.resize((n, n), Image.LANCZOS).point(lambda v: 255 if v > 110 else 0)
    ring = np.clip(np.array(m).astype(int) - np.array(inner).astype(int), 0, 255).astype("uint8")
    frame = Image.merge("RGBA", (*[Image.new("L", (n, n), 255)] * 3, Image.fromarray(ring)))
    save_png(upscale(frame, K), UI, "circle_frame")

    # Smooth radial-fill ring for cooldown / timer meters (Image.Type = Filled).
    s = 128
    yy, xx = np.mgrid[0:s, 0:s]
    r = np.hypot(xx - s / 2 + 0.5, yy - s / 2 + 0.5)
    a = np.clip(1 - np.abs(r - 54) / 7, 0, 1) * 255
    ring = Image.merge("RGBA", (*[Image.new("L", (s, s), 255)] * 3, Image.fromarray(a.astype("uint8"))))
    save_png(ring, UI, "ring_smooth", smooth=True)
    a = np.clip((58 - r) / 2, 0, 1) * 255
    disc = Image.merge("RGBA", (*[Image.new("L", (s, s), 255)] * 3, Image.fromarray(a.astype("uint8"))))
    save_png(disc, UI, "disc_smooth", smooth=True)


def hex_pips():
    w, h = 13, 14
    pts = [(6, 0), (12, 3), (12, 10), (6, 13), (0, 10), (0, 3)]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    fill = Image.merge("RGBA", (*[Image.new("L", (w, h), 255)] * 3, m))
    save_png(upscale(fill, K), UI, "hex_fill")
    o = Image.new("L", (w, h), 0)
    ImageDraw.Draw(o).polygon(pts, outline=255)
    frame = Image.merge("RGBA", (*[Image.new("L", (w, h), 255)] * 3, o))
    save_png(upscale(frame, K), UI, "hex_frame")


# 16x16 icon pixel maps ('#' = solid, '+' = half-tone highlight, '.' = empty).
ICONS = {
    "cart": [
        "................",
        "##..............",
        "###.............",
        ".##.###########.",
        ".##.##########..",
        "..##.#########..",
        "..##.########...",
        "...##.#######...",
        "...###########..",
        "....##########..",
        "................",
        "....###...###...",
        "....###...###...",
        "................",
        "................",
        "................"],
    "trophy": [
        "................",
        "..############..",
        "###.########.###",
        "#.#.########.#.#",
        "#.#.########.#.#",
        ".##.########.##.",
        "...##########...",
        "....########....",
        ".....######.....",
        "......####......",
        ".......##.......",
        ".......##.......",
        ".....######.....",
        "....########....",
        "....########....",
        "................"],
    "magnet": [
        "................",
        "...####..####...",
        "..#####..#####..",
        "..####....####..",
        "..###......###..",
        "..###......###..",
        "..###......###..",
        "..###......###..",
        "..####....####..",
        "...####..####...",
        "....########....",
        ".....######.....",
        "................",
        "..+++......+++..",
        "..+++......+++..",
        "................"],
    "hand": [
        "................",
        "......##........",
        ".....####.......",
        ".....####.......",
        ".....####.......",
        ".....######.....",
        ".....########...",
        "..##.##########.",
        "..#############.",
        "..#############.",
        "...############.",
        "...###########..",
        "....##########..",
        ".....########...",
        ".....########...",
        "................"],
    "arrow_up": [
        ".......##.......",
        "......####......",
        ".....######.....",
        "....########....",
        "...##########...",
        "..############..",
        ".......##.......",
        "......####......",
        "......####......",
        "......####......",
        "......####......",
        "......####......",
        "......####......",
        "......####......",
        "................",
        "................"],
    "dash": [
        "................",
        "................",
        "........##......",
        "........###.....",
        "######..####....",
        "........#####...",
        "####....######..",
        "........#######.",
        "........#######.",
        "####....######..",
        "........#####...",
        "######..####....",
        "........###.....",
        "........##......",
        "................",
        "................"],
    "coin": [
        "................",
        ".....######.....",
        "...##########...",
        "..###++++++###..",
        "..##+######+##..",
        ".##+###..###+##.",
        ".##+##.##.##+##.",
        ".##+##.##.##+##.",
        ".##+##.##.##+##.",
        ".##+###..###+##.",
        "..##+######+##..",
        "..###++++++###..",
        "...##########...",
        ".....######.....",
        "................",
        "................"],
    "scarf": [
        "................",
        "................",
        "..####..........",
        ".######.........",
        ".##..###........",
        "......###.......",
        ".......####.....",
        "........######..",
        "...........####.",
        "...........##.##",
        "..........##..##",
        ".........##.....",
        "........##......",
        "................",
        "................",
        "................"],
    "music": [
        "................",
        "......########..",
        "......########..",
        "......##....##..",
        "......##....##..",
        "......##....##..",
        "......##....##..",
        "......##....##..",
        "......##..####..",
        "......##.#####..",
        "..######.####...",
        ".#######........",
        ".######.........",
        "..####..........",
        "................",
        "................"],
}


# Icons taken from the Pixel UI Sci-Fi pack (already white with a black outline,
# so tinting colours the icon and keeps the outline). name -> kit file.
KIT_ICONS = {"pause": "pause", "play": "play", "gear": "gear", "shield": "shield", "heart": "heart",
             "lock": "lock", "check": "check", "star": "star", "back": "arrow_right", "close": "cross",
             "target": "crosshair", "bolt": "energy"}


def icons():
    for name, kit_name in KIT_ICONS.items():
        img = kit_image("icons", kit_name + ".png")
        if name == "back":
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        canvas = Image.new("RGBA", (18, 18), (0, 0, 0, 0))  # same 18x18 canvas as the drawn icons
        canvas.paste(img, (1, 1), img)
        save_png(upscale(canvas, 6), UI, "icon_" + name)
    for name, rows in ICONS.items():
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        px = img.load()
        for y, row in enumerate(rows):
            for x, ch in enumerate(row[:16]):
                if ch == "#":
                    px[x, y] = WHITE
                elif ch == "+":
                    px[x, y] = (255, 255, 255, 150)
        # 1px black outline (same as the Pixel UI kit icons) keeps icons readable on any background.
        a = np.array(img)[:, :, 3]
        out = np.zeros_like(a)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                out = np.maximum(out, np.roll(np.roll(a, dy, 0), dx, 1))
        canvas = Image.new("RGBA", (18, 18), (0, 0, 0, 0))
        shadow = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        sa = np.zeros((16, 16, 4), dtype="uint8")
        sa[:, :, 3] = np.where((out > 0) & (a == 0), 255, 0)
        shadow = Image.fromarray(sa)
        canvas.paste(shadow, (1, 1), shadow)
        canvas.paste(img, (1, 1), img)
        save_png(upscale(canvas, 6), UI, "icon_" + name)


# ------------------------------------------------------------- FX -----------

def fx():
    s = 64
    yy, xx = np.mgrid[0:s, 0:s]
    r = np.hypot(xx - s / 2 + 0.5, yy - s / 2 + 0.5) / (s / 2)
    glow = np.clip(np.exp(-r * r * 4.5) - 0.012, 0, 1)
    save_png(rgba_white(glow), FX, "glow", smooth=True)
    core = np.clip(1 - r, 0, 1) ** 2.2
    save_png(rgba_white(core), FX, "soft_dot", smooth=True)

    ring = np.clip(1 - np.abs(r - 0.82) / 0.1, 0, 1)
    save_png(rgba_white(ring), FX, "ring", smooth=True)

    # Spark: bright streak that fades along its length.
    w, h = 64, 12
    yy, xx = np.mgrid[0:h, 0:w]
    sp = np.clip(1 - np.abs(yy - h / 2 + 0.5) / (h / 2), 0, 1) ** 1.6 * (xx / w) ** 1.2
    save_png(rgba_white(sp), FX, "spark", smooth=True)

    # Speed line / beam core.
    w, h = 128, 16
    yy, xx = np.mgrid[0:h, 0:w]
    v = np.clip(1 - np.abs(yy - h / 2 + 0.5) / (h / 2), 0, 1) ** 2.5
    edge = np.clip(np.minimum(xx, w - 1 - xx) / 20, 0, 1)
    save_png(rgba_white(v * edge), FX, "line", smooth=True)
    beam = np.clip(1 - np.abs(yy - h / 2 + 0.5) / (h / 2), 0, 1)
    beam = np.clip(beam ** 3 + (beam > 0.82) * 1.0, 0, 1)
    save_png(rgba_white(beam), FX, "beam", smooth=True)

    # Smoke puff: lumpy cloud.
    s = 64
    img = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(img)
    for _ in range(9):
        cx, cy = random.randint(20, 44), random.randint(22, 42)
        rr = random.randint(9, 16)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
    img = img.filter(ImageFilter.GaussianBlur(4))
    save_png(rgba_white(np.array(img) / 255.0), FX, "puff", smooth=True)

    # Crisp pixel square (pixel-art particles).
    sq = Image.new("RGBA", (4, 4), WHITE)
    save_png(sq, FX, "pixel")

    # Screen vignette (dark corners) and a vertical fog gradient.
    s = 256
    yy, xx = np.mgrid[0:s, 0:s]
    r = np.hypot((xx - s / 2) / (s / 2), (yy - s / 2) / (s / 2))
    vig = np.clip((r - 0.55) / 0.75, 0, 1) ** 1.6
    a = (vig * 255).astype("uint8")
    v = Image.merge("RGBA", (Image.new("L", (s, s), 0),) * 3 + (Image.fromarray(a),))
    save_png(v, FX, "vignette", smooth=True)
    fog = np.repeat((np.linspace(0, 1, 256) ** 1.5)[:, None], 8, axis=1)
    save_png(rgba_white(fog), FX, "fog", smooth=True)
    edge_fade = np.repeat(np.linspace(1, 0, 256)[None, :], 8, axis=0)
    save_png(rgba_white(edge_fade), FX, "hfade", smooth=True)


def fx_flipbooks():
    """Frame-by-frame pixel effects from the free "FX" pack (Assets/FX), saved white for tinting.
    Fx.Flipbook() in Fx.cs plays them: FX/<name>_0, FX/<name>_1, ..."""
    sets = {
        "pop": [("Smoke/FX001", i) for i in range(1, 6)],     # expanding puff ring
        "splash": [("Smoke/FX002", i) for i in range(4, 9)],  # rain splash on the ground
        "burst": [("LightFX/FX003", i) for i in range(1, 6)], # upward ground burst
    }
    src = os.path.join(PROJECT, "Assets/FX/Sprites")
    for name, frames in sets.items():
        for n, (folder, i) in enumerate(frames):
            img = Image.open(os.path.join(src, folder, "%s_%02d.png" % (os.path.basename(folder), i))).convert("RGBA")
            a = np.array(img).astype(int)
            lum = a[:, :, :3].max(axis=2)
            # Keep the frame's brightness as grey levels (the FX003 core stays brightest).
            grey = np.clip(lum * 255 // max(1, lum[a[:, :, 3] > 0].max() if (a[:, :, 3] > 0).any() else 1), 0, 255)
            save_png(white_rgba(a[:, :, 3], grey), FX, "%s_%d" % (name, n))


def rgba_white(alpha01):
    a = (np.clip(alpha01, 0, 1) * 255).astype("uint8")
    h, w = a.shape
    return Image.merge("RGBA", (Image.new("L", (w, h), 255),) * 3 + (Image.fromarray(a),))


# ------------------------------------------------------------- World --------

WC = os.path.join(PROJECT, "Assets/Ninjazon/Art/WarpedCity")  # CC0 art by ansimuz (see LICENSE.txt there)
PIXEL_PPU = 25  # world pixel scale: 25 art pixels = 1 Unity unit (keep World.cs / Art.cs in sync)

# Warped City 2 palette (sampled from its rooftop tiles) so generated pieces match the pack.
WC_DARK = (26, 5, 33, 255)
WC_SHADE = (63, 37, 102, 255)
WC_MID = (107, 74, 146, 255)
WC_TOP = (147, 95, 161, 255)
WC_LIGHT = (185, 120, 203, 255)
WC_BLUE = (77, 60, 144, 255)
WC_TEAL = (10, 125, 151, 255)
WC_TEAL_DARK = (7, 86, 104, 255)
NEON_PINK = (255, 60, 170, 255)
NEON_CYAN = (64, 224, 255, 255)
AMBER = (255, 176, 48, 255)


def wc(*parts):
    return Image.open(os.path.join(WC, *parts)).convert("RGBA")


def tile_x(img, times):
    out = Image.new("RGBA", (img.width * times, img.height))
    for i in range(times):
        out.paste(img, (i * img.width, 0))
    return out


def outline(img, color=(10, 4, 20, 255)):
    """1px dark outline around the opaque pixels (keeps sprites readable on any floor)."""
    a = np.array(img)[:, :, 3] > 0
    grown = a.copy()
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        grown |= np.roll(np.roll(a, dy, 0), dx, 1)
    ring = np.zeros((img.height, img.width, 4), dtype="uint8")
    ring[grown & ~a] = color
    out = Image.fromarray(ring)
    out.alpha_composite(img)
    return out


def pad(img, n=1):
    out = Image.new("RGBA", (img.width + 2 * n, img.height + 2 * n), (0, 0, 0, 0))
    out.paste(img, (n, n))
    return out


def world():
    # --- parallax sky: Warped City backdrop layers, tiled so each copy is wide enough.
    save_png(tile_x(wc("city1", "ENVIRONMENT", "background", "back.png"), 3), ART, "sky_far")
    save_png(tile_x(wc("city1", "ENVIRONMENT", "background", "mid.png"), 3), ART, "sky_mid")
    save_png(wc("city1", "ENVIRONMENT", "background", "front.png"), ART, "sky_near")

    # --- rooftop with three depth lanes, drawn at the pack's pixel scale.
    # Rows (top->bottom): back railing 18 | floor 85 | front edge 44  = 147 px (5.88 units).
    # Lane feet rows: 89 (front), 61.5, 34 (back) -> 27.5 px = World.LaneSpacing (1.1 units).
    W = 320  # two pack edge tiles wide, so the floor pattern repeats less often
    tiles = wc("city2", "Environment", "tileset.png")
    edge = tiles.crop((0, 34, 160, 62))            # pack's platform front face, tiles every 160 px
    roof = Image.new("RGBA", (W, 147), (0, 0, 0, 0))
    d = ImageDraw.Draw(roof)
    rnd = random.Random(7)
    # back railing
    d.rectangle([0, 0, W, 17], fill=WC_DARK)
    d.rectangle([0, 6, W, 7], fill=WC_TEAL_DARK)
    d.rectangle([0, 5, W, 5], fill=WC_TEAL)
    for x in range(4, W, 20):
        d.rectangle([x, 3, x + 1, 17], fill=WC_SHADE)
    for x in (30, 150, 250):
        d.rectangle([x - 2, 9, x + 2, 12], fill=AMBER)
        d.point((x, 8), fill=(255, 230, 160, 255))
    d.rectangle([0, 16, W, 17], fill=WC_SHADE)
    # floor surface (rows 18..102)
    d.rectangle([0, 18, W, 102], fill=WC_TOP)
    for _ in range(1400):  # pack-style speckle texture
        x, y = rnd.randrange(W), rnd.randrange(18, 103)
        d.point((x, y), fill=WC_MID if rnd.random() < 0.7 else WC_LIGHT)
    # slanted slab seams like the pack's rooftop tiles (dark line + highlight)
    for x0 in (0, 80, 160, 240):
        for y in range(18, 103):
            x = (x0 + (102 - y) * 0.42) % W
            d.point((int(x), y), fill=WC_SHADE)
            d.point((int(x + 1) % W, y), fill=WC_LIGHT)
    # Wet roof: dark puddles with a pale sky glint (neutral, so amber/red/cyan stay
    # reserved for hazards and the player's lane), and the railing lamps reflected as
    # dithered vertical streaks running down the wet floor.
    for cx, cy in ((44, 88), (205, 60), (130, 33), (284, 84)):
        w = rnd.randrange(9, 15)
        d.ellipse([cx - w, cy - 3, cx + w, cy + 3], fill=WC_SHADE)
        d.line([cx - w + 5, cy, cx + w - 7, cy], fill=(150, 140, 200, 255))
        d.line([cx - 3, cy - 1, cx + 2, cy - 1], fill=(235, 230, 255, 200))
    for x in (30, 150, 250):
        for y in range(19, 103):
            fade = 1.0 - (y - 19) / 90.0
            wobble = int(round(1.5 * math.sin(y * 0.45 + x)))  # rippling water, not a ruler line
            for dx in range(-3, 4):  # a 7px-wide smear, brightest in the middle
                if (x + dx + y) % 2 == 0 and rnd.random() < fade * fade * (1.0 - abs(dx) / 4.0):
                    d.point((x + dx + wobble, y), fill=(255, 200, 120, 255) if abs(dx) < 2 else (200, 140, 170, 255))
    # depth: the floor darkens toward the back lane (rows nearer the railing)
    arr = np.array(roof).astype(float)
    for y in range(18, 103):
        k = 0.62 + 0.38 * (y - 18) / 84.0
        arr[y, :, :3] *= k
    roof = Image.fromarray(arr.clip(0, 255).astype("uint8"))
    d = ImageDraw.Draw(roof)
    # front edge face and dark wall below
    roof.paste(edge, (0, 103))
    roof.paste(edge, (160, 103))
    d.rectangle([0, 131, W, 146], fill=WC_DARK)
    d.rectangle([0, 131, W, 131], fill=WC_TEAL_DARK)
    save_png(roof, ART, "roof_lanes")

    # Lane divider: dark groove with a lit neon stud every 16 px (tiles horizontally).
    dash = Image.new("RGBA", (16, 3), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dash)
    dd.rectangle([0, 0, 15, 1], fill=WC_SHADE)
    dd.rectangle([0, 2, 15, 2], fill=WC_LIGHT)
    dd.rectangle([6, 0, 9, 1], fill=NEON_CYAN)
    save_png(dash, ART, "lane_dash")

    # Building under each roof: a floor band of the pack's blue tower, tiled both ways.
    save_png(wc("city1", "ENVIRONMENT", "background", "front.png").crop((197, 70, 298, 160)), ART, "facade",
             wrap_repeat=True)

    # Edge cap: hazard stripes on the wall where a gap starts.
    cap = Image.new("RGBA", (4, 16), WC_DARK)
    px = cap.load()
    for y in range(16):
        for x in range(1, 4):
            px[x, y] = AMBER if ((x + y) // 3) % 2 == 0 else (20, 8, 24, 255)
        px[0, y] = (255, 220, 150, 255)
    save_png(cap, ART, "edge_cap")

    # --- obstacles from the pack (Warped City 2 tileset), outlined so they pop off the floor.
    # Hot rim (outside the dark outline) in the hazard's warning colour, so obstacles
    # never blend into the purple roof: amber = jump it, red = leave the lane / dash.
    def hazard(img, rim):
        return outline(outline(pad(img, 2)), rim)
    save_png(hazard(tiles.crop((185, 80, 270, 123)), AMBER), ART, "barricade")
    save_png(hazard(tiles.crop((361, 16, 446, 112)), AMBER), ART, "crate")
    for i in range(4):
        save_png(hazard(wc("city1", "SPRITES", "misc", "drone", f"drone{i + 1}.png"), (255, 59, 78, 255)), ART, f"drone_{i}")

    # Laser gate post (pixel scale, magenta emitters).
    post = Image.new("RGBA", (8, 48), (0, 0, 0, 0))
    pd = ImageDraw.Draw(post)
    pd.rectangle([1, 3, 6, 47], fill=WC_SHADE, outline=WC_DARK)
    pd.rectangle([2, 4, 2, 46], fill=WC_MID)
    for y in (9, 24, 39):
        pd.rectangle([1, y, 6, y + 2], fill=NEON_PINK)
    pd.rectangle([0, 0, 7, 3], fill=WC_MID, outline=WC_DARK)
    pd.rectangle([0, 44, 7, 47], fill=WC_DARK)
    save_png(post, ART, "laser_post")

    # Pickups: chunky gold credit coin, cyan data chip, power capsule shell (tinted in code).
    coin = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    cd = ImageDraw.Draw(coin)
    cd.ellipse([0, 0, 13, 13], fill=(122, 62, 10, 255))
    cd.ellipse([1, 1, 12, 12], fill=(255, 190, 40, 255))
    cd.ellipse([3, 3, 10, 10], fill=(255, 150, 20, 255))
    cd.rectangle([6, 4, 7, 9], fill=(255, 236, 150, 255))
    cd.point((3, 3), fill=(255, 255, 230, 255))
    save_png(outline(pad(coin)), ART, "coin")
    chip = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    hd = ImageDraw.Draw(chip)
    hd.rectangle([2, 2, 9, 9], fill=(20, 60, 90, 255), outline=NEON_CYAN)
    for i in (3, 6, 8):
        hd.point((0, i), fill=NEON_CYAN)
        hd.point((11, i), fill=NEON_CYAN)
        hd.point((i, 0), fill=NEON_CYAN)
        hd.point((i, 11), fill=NEON_CYAN)
    hd.rectangle([4, 4, 7, 7], fill=(150, 250, 255, 255))
    save_png(outline(pad(chip)), ART, "chip")
    capsule = Image.new("RGBA", (18, 18), (0, 0, 0, 0))
    kd = ImageDraw.Draw(capsule)
    kd.ellipse([0, 0, 17, 17], fill=(255, 255, 255, 255))
    kd.ellipse([2, 2, 15, 15], fill=(40, 30, 70, 255))
    kd.arc([2, 2, 15, 15], 200, 290, fill=(255, 255, 255, 255))
    save_png(outline(pad(capsule)), ART, "capsule")

    # Lane pad: a filled warning tile under a hazard, as deep as its lane (white, tinted
    # amber/red in code): translucent fill, diagonal hazard stripes, solid 2px rim.
    shape = [(8, 0), (43, 0), (35, 21), (0, 21)]
    lp = Image.new("RGBA", (44, 22), (0, 0, 0, 0))
    ImageDraw.Draw(lp).polygon(shape, fill=(255, 255, 255, 100))
    stripes = Image.new("RGBA", lp.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(stripes)
    for x in range(-22, 44, 8):
        sd.polygon([(x, 21), (x + 4, 21), (x + 12, 0), (x + 8, 0)], fill=(255, 255, 255, 150))
    mask = Image.new("L", lp.size, 0)
    ImageDraw.Draw(mask).polygon(shape, fill=255)
    lp.paste(stripes, (0, 0), Image.fromarray(np.minimum(np.array(mask), np.array(stripes)[:, :, 3])))
    ImageDraw.Draw(lp).line(shape + [shape[0]], fill=(255, 255, 255, 255), width=2)
    save_png(lp, ART, "lane_pad")

    runner_sheet()


# Runner cells (80x80 each, feet on the bottom row), in this order. Runner.cs indexes these.
RUNNER_CELLS = (
    [("Idle", f"Idle{i}") for i in range(1, 5)] +          # 0-3   idle
    [("Run", f"Run{i}") for i in range(1, 9)] +            # 4-11  run
    [("Jump", "Jump5"), ("Jump", "Jump6"), ("Jump", "Jump7")] +  # 12-14 rise, apex, fall
    [("Jump", f"Jump{i}") for i in range(1, 5)] +          # 15-18 double-jump roll
    [("Duck", f"Duck{i}") for i in range(1, 5)] +          # 19-22 slide
    [("Hurt", "Hurt2")]                                    # 23    hit
)


def runner_sheet():
    sheet = Image.new("RGBA", (80 * len(RUNNER_CELLS), 80), (0, 0, 0, 0))
    for i, (folder, name) in enumerate(RUNNER_CELLS):
        sheet.paste(wc("city2", "Sprites", "Player", folder, name + ".png"), (i * 80, 0))
    save_png(sheet, ART, "runner", readable=True)  # readable -> hair recoloured per trail


# ------------------------------------------------------------- Fonts --------

def fonts():
    base = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
    wanted = {
        # Display font (titles, numbers, buttons): classic arcade pixel font, unambiguous digits.
        "PressStart2P-Regular.ttf": base + "pressstart2p/PressStart2P-Regular.ttf",
        "PressStart2P-OFL.txt": base + "pressstart2p/OFL.txt",
        # Body font: titles/buttons use Press Start 2P; descriptions and stats use this
        # tall, narrow terminal font (every glyph stays distinct at small sizes).
        "VT323-Regular.ttf": base + "vt323/VT323-Regular.ttf",
        "VT323-OFL.txt": base + "vt323/OFL.txt",
    }
    for name, url in wanted.items():
        path = os.path.join(FONTS, name)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        try:
            urllib.request.urlretrieve(url, path)
            print("downloaded", name)
        except Exception as e:  # game falls back to the default TMP font
            print("FONT DOWNLOAD FAILED", name, e)


# ------------------------------------------------------------- Audio --------
RATE = 44100


def env_adsr(n, a=0.005, d=0.05, s=0.6, r=0.05):
    t = np.arange(n) / RATE
    total = n / RATE
    e = np.ones(n) * s
    e[t < a] = t[t < a] / a
    m = (t >= a) & (t < a + d)
    e[m] = 1 - (1 - s) * (t[m] - a) / d
    rel = t > total - r
    e[rel] *= np.clip((total - t[rel]) / r, 0, 1)
    return e


def osc(freq, dur, kind="square"):
    n = int(RATE * dur)
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,)) if np.ndim(freq) else np.full(n, float(freq))
    phase = np.cumsum(f) / RATE
    if kind == "square":
        return np.sign(np.sin(2 * np.pi * phase)) * 0.6
    if kind == "saw":
        return 2 * (phase % 1) - 1
    if kind == "tri":
        return 2 * np.abs(2 * (phase % 1) - 1) - 1
    return np.sin(2 * np.pi * phase)


def sweep(f0, f1, dur, curve=1.0):
    n = int(RATE * dur)
    t = np.linspace(0, 1, n) ** curve
    return f0 + (f1 - f0) * t


def noise(dur):
    return np.random.uniform(-1, 1, int(RATE * dur))


def lowpass(x, alpha):
    y = np.zeros_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def write_wav(name, x, gain=0.8):
    x = np.asarray(x, dtype=float)
    peak = np.max(np.abs(x)) or 1
    x = x / peak * gain
    fade = min(len(x), 200)
    x[-fade:] *= np.linspace(1, 0, fade)
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    path = os.path.join(SFX, name + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def mix(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


def seq(*parts):
    return np.concatenate(parts)


def tone(freq, dur, kind="square", a=0.002, d=0.03, s=0.5, r=0.03):
    x = osc(freq, dur, kind)
    return x * env_adsr(len(x), a, d, s, r)


def sfx():
    write_wav("jump", mix(tone(sweep(260, 720, 0.13, 0.6), 0.13, "square", s=0.4, r=0.06),
                          lowpass(noise(0.1), 0.15) * env_adsr(int(RATE * 0.1), 0.001, 0.04, 0.2, 0.05) * 0.6), 0.55)
    write_wav("double_jump", mix(tone(sweep(480, 1180, 0.14, 0.5), 0.14, "square", s=0.4),
                                 seq(np.zeros(int(RATE * 0.05)), tone(1568, 0.06, "sine")) * 0.5), 0.55)
    write_wav("land", lowpass(noise(0.09), 0.08) * env_adsr(int(RATE * 0.09), 0.001, 0.03, 0.3, 0.05), 0.6)
    sl = lowpass(noise(0.32), 0.25)
    write_wav("slide", sl * env_adsr(len(sl), 0.02, 0.05, 0.7, 0.15) * np.linspace(1, 0.4, len(sl)), 0.5)
    dn = noise(0.3)
    dn = lowpass(dn, 0.4) * np.linspace(1, 0.1, len(dn))
    write_wav("dash", mix(dn, tone(sweep(900, 140, 0.3, 0.5), 0.3, "saw", s=0.5, r=0.1) * 0.5), 0.7)
    ring = osc(2350, 0.32, "sine") * np.exp(-np.linspace(0, 9, int(RATE * 0.32)))
    ring2 = osc(3520, 0.32, "sine") * np.exp(-np.linspace(0, 12, int(RATE * 0.32)))
    burst = noise(0.05) * np.linspace(1, 0, int(RATE * 0.05))
    write_wav("slice", mix(burst, ring * 0.7, ring2 * 0.4, tone(sweep(1200, 300, 0.12), 0.12, "saw", s=0.4) * 0.4), 0.7)
    write_wav("coin", seq(tone(988, 0.05, "square", s=0.6, r=0.01), tone(1319, 0.11, "square", s=0.5, r=0.08)), 0.42)
    chip = seq(*[tone(f, 0.045, "square", s=0.6, r=0.01) for f in (1047, 1319, 1568, 2093)], tone(2637, 0.12, "sine", r=0.1))
    write_wav("chip", chip, 0.45)
    up = seq(*[tone(f, 0.06, "square", s=0.6, r=0.02) for f in (523, 659, 784, 1047, 1319)], tone(1568, 0.2, "tri", r=0.15))
    write_wav("powerup", up, 0.5)
    hit = mix(tone(sweep(220, 60, 0.32), 0.32, "square", s=0.7, r=0.12),
              lowpass(noise(0.25), 0.35) * env_adsr(int(RATE * 0.25), 0.001, 0.08, 0.3, 0.1))
    hit = np.round(hit * 6) / 6  # bit-crush grit
    write_wav("hit", hit, 0.75)
    write_wav("fall", tone(sweep(1200, 150, 0.6, 0.7), 0.6, "tri", s=0.7, r=0.2), 0.5)
    wob = osc(sweep(300, 900, 1.2) + 60 * np.sin(np.linspace(0, 40, int(RATE * 1.2))), 1.2, "saw")
    write_wav("capture", lowpass(wob, 0.2) * env_adsr(int(RATE * 1.2), 0.05, 0.2, 0.7, 0.4), 0.55)
    write_wav("ui_tap", tone(1760, 0.035, "square", s=0.3, r=0.02), 0.35)
    write_wav("ui_back", tone(sweep(900, 600, 0.06), 0.06, "square", s=0.3, r=0.03), 0.35)
    write_wav("ui_buy", seq(tone(1319, 0.06, "square"), tone(1760, 0.06, "square"), tone(2637, 0.22, "sine", r=0.18)), 0.5)
    write_wav("ui_deny", seq(tone(196, 0.08, "square"), tone(147, 0.16, "square", r=0.1)), 0.45)
    fan = seq(tone(784, 0.09, "square"), tone(988, 0.09, "square"), tone(1175, 0.09, "square"),
              tone(1568, 0.35, "square", s=0.5, r=0.25))
    write_wav("mission", fan, 0.5)
    best = seq(*[tone(f, 0.08, "square") for f in (523, 659, 784, 1047, 784, 1047)], tone(1319, 0.5, "square", s=0.5, r=0.4))
    write_wav("new_best", best, 0.5)
    write_wav("combo", tone(sweep(700, 1400, 0.08), 0.08, "square", s=0.5, r=0.03), 0.4)
    shatter = mix(noise(0.3) * np.exp(-np.linspace(0, 8, int(RATE * 0.3))),
                  *[osc(f, 0.3, "sine") * np.exp(-np.linspace(0, 10, int(RATE * 0.3))) * 0.3 for f in (2800, 3600, 4400)])
    write_wav("shield_break", shatter, 0.6)
    write_wav("whoosh", lowpass(noise(0.45), 0.3) * np.sin(np.linspace(0, np.pi, int(RATE * 0.45))), 0.5)
    write_wav("tick", tone(2200, 0.02, "square", s=0.2, r=0.01), 0.3)


if __name__ == "__main__":
    chamfer_sprites()
    circle_sprites()
    hex_pips()
    icons()
    fx()
    fx_flipbooks()
    world()
    fonts()
    sfx()
    print("ASSETS DONE ->", OUT)
