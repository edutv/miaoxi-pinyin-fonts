"""Build the ten static TrueType faces from Source Serif 4 variable fonts."""

from copy import deepcopy
from hashlib import sha256
from math import radians, tan
from pathlib import Path
import unicodedata

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.removeOverlaps import _simplify, skPathFromGlyph, ttfGlyphFromSkPath
from fontTools.varLib.instancer import instantiateVariableFont
from pathops import Path as OutlinePath


HERE = Path(__file__).resolve().parent
DEST = HERE.parent / "字体"
FAMILY = "缪熙标准汉语拼音字体"
POSTSCRIPT = "MiaoXiPinyinSerif"
VERSION = "1.0"
OPTICAL_SIZE = 12
PINYIN_ASCENT = 1140
SERIF_SCALE = 0.75
PINHOLE_AREA = 10
WEIGHTS = (
    (200, "Extra Light", "ExtraLight", "特细"),
    (300, "Light", "Light", "细"),
    (400, "Regular", "Regular", "常规"),
    (700, "Bold", "Bold", "粗"),
    (900, "Black", "Black", "特粗"),
)
SOURCES = {
    False: ("SourceSerif4-R.ttf", "97b2d4da6e3cb494b5a1e66ae176914d852ccabef49e0c02c0df25f3e39aca0b"),
    True: ("SourceSerif4-I.ttf", "15fbc7e4679489a501998c3669272637a6646388ef7e4bd77eebb5bf967a1f42"),
}
TONES = ("\u0304", "\u0301", "\u030c", "\u0300")
BASES = "aeiouüêmnAEIOUÜÊMN"
MARKS = "\u0302\u0308" + "".join(TONES)
PUNCTUATION = "\u00a0·ʼ‐–—‘’“”…\u2009\u202f"
PINYIN = "".join(unicodedata.normalize("NFC", base + tone) for base in BASES for tone in TONES)
REPERTOIRE = set(range(0x20, 0x7F)) | {ord(char) for char in BASES + MARKS + PINYIN + PUNCTUATION + "ɑɡ"}

# Point indices of ends on integrated serifs in the pinned upstream outlines.
# The italic script joins and the horizontal strokes of f and t are separate.
INTEGRATED_SERIFS = {
    False: {
        "b": (0, 8), "d": (40, 46), "h": (12,), "i": (15,),
        "dotlessi": (15,), "j": (26,), "k": (13,), "l": (12,),
        "m": (16,), "n": (16,), "p": (16,), "r": (16,), "u": (6, 28, 34),
    },
    True: {
        "b": (11,), "d": (52,), "h": (7,), "i": (6,),
        "dotlessi": (6,), "j": (12,), "k": (6,), "l": (12,),
        "m": (4,), "n": (4,), "p": (9,), "r": (25,), "u": (10,),
    },
}
DETACHED_SERIF_GLYPHS = tuple("AFHIJKLMNPRTUVWXYfhiklmnpqrvwxy") + ("dotlessi",)


def refine_serifs(font, italic):
    """Shorten the serif projections without thinning the stems."""
    glyf = font["glyf"]
    slope = tan(radians(-font["post"].italicAngle))

    for name in DETACHED_SERIF_GLYPHS:
        glyph = glyf[name]
        start = 0
        for end in glyph.endPtsOfContours:
            points = glyph.coordinates[start : end + 1]
            flags = glyph.flags[start : end + 1]
            xs = [x - y * slope for x, y in points]
            ys = [y for _, y in points]
            if (
                len(points) == 6
                and all(flag & 1 for flag in flags)
                and max(xs) - min(xs) >= 130
                and 12 <= max(ys) - min(ys) <= 105
            ):
                # Scale the separate serif shape in the upright coordinate
                # frame, keeping the italic angle and every vertical position.
                center = (min(xs) + max(xs)) / 2
                for index, (x, y) in enumerate(points, start):
                    dx = (center - (x - y * slope)) * (1 - SERIF_SCALE)
                    glyph.coordinates[index] = (round(x + dx), y)
            start = end + 1

    for name, tips in INTEGRATED_SERIFS[italic].items():
        glyph = glyf[name]
        for tip in tips:
            end = next(point for point in glyph.endPtsOfContours if point >= tip)
            previous_end = max((point for point in glyph.endPtsOfContours if point < tip), default=-1)
            before = tip - 1 if tip > previous_end + 1 else end
            after = tip + 2 if tip + 2 <= end else previous_end + 1
            x1, y1 = glyph.coordinates[tip]
            x2, y2 = glyph.coordinates[tip + 1]
            xb, yb = glyph.coordinates[before]
            xa, ya = glyph.coordinates[after]
            distances = (xb - x1 - slope * (yb - y1), xa - x2 - slope * (ya - y2))
            if distances[0] * distances[1] <= 0:
                raise ValueError(f"Unexpected Source Serif 4 serif points in {name}")
            dx = round(min(distances, key=abs) * (1 - SERIF_SCALE))
            glyph.coordinates[tip] = (x1 + dx, y1)
            glyph.coordinates[tip + 1] = (x2 + dx, y2)


def finalize_outline_metrics(font):
    """Round to TrueType units, then adjust the bearings for moved edges."""
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    old_bounds = {name: glyf[name].xMin for name in font.getGlyphOrder() if glyf[name].numberOfContours}
    # Check joins on the integer outlines actually stored in the font file.
    for name in old_bounds:
        glyph = glyf[name]
        if glyph.numberOfContours > 0:
            glyph.coordinates.toInt()
    calculated = set()
    for name in old_bounds:
        if name not in calculated:
            glyf[name].recalcBounds(glyf, boundsDone=calculated)
            calculated.add(name)
    for name, left in old_bounds.items():
        advance, bearing = metrics[name]
        metrics[name] = (advance, bearing + glyf[name].xMin - left)


def copy_mark_anchors(font, target, model):
    top_shift = None
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for table in lookup.SubTable:
            coverage = getattr(getattr(table, "BaseCoverage", None), "glyphs", ())
            if target not in coverage or model not in coverage:
                continue
            old = table.BaseArray.BaseRecord[coverage.index(target)]
            new = table.BaseArray.BaseRecord[coverage.index(model)]
            if old.BaseAnchor[0].YCoordinate > 0:
                top_shift = new.BaseAnchor[0].XCoordinate - old.BaseAnchor[0].XCoordinate
            old.BaseAnchor = deepcopy(new.BaseAnchor)
    if top_shift is None:
        raise ValueError(f"Missing Source Serif 4 top anchors for {target}")
    return top_shift


def draw_upright_a(font):
    """Join the bowl and stem into a continuous outline with a round shoulder."""
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    model = glyf["uni0251"]
    glyph = deepcopy(model)
    points = list(model.coordinates)
    if list(model.endPtsOfContours) != [33, 53]:
        raise ValueError("Unexpected Source Serif 4 a outline")

    stem_left = points[34][0]
    stem_right = points[40][0]
    crown_x, crown_y = points[8]
    shoulder_span = stem_right - crown_x
    shoulder_drop = round(shoulder_span * 0.12)
    shoulder_radius = min(58, round((stem_right - stem_left) * 0.60 + 5))
    shoulder = [
        (crown_x + round(shoulder_span * 0.42), crown_y),
        (stem_right - shoulder_radius, crown_y - round(shoulder_drop * 0.55)),
        (stem_right, crown_y - shoulder_drop - round(shoulder_radius * 0.2)),
        (stem_right, crown_y - shoulder_drop - shoulder_radius),
    ]
    bowl_end_x, bowl_end_y = points[30]
    foot_end_x, foot_end_y = points[53]
    notch_y = min(bowl_end_y, foot_end_y) - 6
    notch = [(foot_end_x, notch_y), (bowl_end_x, notch_y)]
    outside = points[:9] + shoulder + points[40:53] + notch + points[31:34]
    outside_flags = (
        model.flags[:9] + bytearray([0, 0, 0, 1])
        + model.flags[40:53] + bytearray([0, 0]) + model.flags[31:34]
    )

    # The inner curve meets the stem tangentially at both ends of the counter.
    upper_x, upper_y = points[17]
    lower_x, lower_y = points[25]
    top_span = stem_left - upper_x
    bottom_span = stem_left - lower_x
    inner_turn = [
        (lower_x + round(bottom_span * 0.54), lower_y),
        (stem_left, lower_y + round(bottom_span * 0.35)),
        (stem_left, lower_y + round(bottom_span * 0.66)),
        (stem_left, upper_y - round(top_span * 0.66)),
        (stem_left, upper_y - round(top_span * 0.35)),
        (upper_x + round(top_span * 0.54), upper_y),
    ]
    inside = points[17:26] + inner_turn
    inside_flags = model.flags[17:26] + bytearray([0, 0, 1, 1, 0, 0])
    glyph.coordinates = GlyphCoordinates(outside + inside)
    glyph.flags = outside_flags + inside_flags
    glyph.endPtsOfContours = [len(outside) - 1, len(glyph.coordinates) - 1]
    glyph.recalcBounds(glyf)
    glyf["a"] = glyph
    glyf["uni0251"] = deepcopy(glyph)
    metrics["a"] = metrics["uni0251"]

    # Use the single-storey glyph's tone center for both precomposed
    # characters and mark positioning over decomposed input.
    top_shift = copy_mark_anchors(font, "a", "uni0251")

    cmap = font.getBestCmap()
    for tone in TONES:
        name = cmap[ord(unicodedata.normalize("NFC", "a" + tone))]
        composed = glyf[name]
        base, mark = composed.components
        if base.glyphName != "a" or (base.x, base.y) != (0, 0):
            raise ValueError(f"Unexpected component in {name}")
        mark.x += top_shift
        composed.recalcBounds(glyf)
        metrics[name] = (metrics["a"][0], composed.xMin)


def draw_second_tone(font):
    """Put the heavier start of the rising stroke at its lower-left end."""
    acute = "\u0301"
    cmap = font.getBestCmap()
    glyf = font["glyf"]
    combining = cmap[ord(acute)]
    marks = {combining}
    for base in BASES:
        composed = unicodedata.normalize("NFC", base + acute)
        glyph = glyf[cmap[ord(composed)]]
        marks.add(glyph.components[-1].glyphName)

    # Include the alternates used by OpenType during mark positioning.
    for lookup in font["GSUB"].table.LookupList.Lookup:
        for table in lookup.SubTable:
            alternate = getattr(table, "mapping", {}).get(combining)
            if isinstance(alternate, str):
                marks.add(alternate)

    for name in marks:
        glyph = glyf[name]
        starts = [0] + [end + 1 for end in glyph.endPtsOfContours[:-1]]
        contours = [range(start, end + 1) for start, end in zip(starts, glyph.endPtsOfContours)]
        top = max(contours, key=lambda part: max(glyph.coordinates[i][1] for i in part))
        xs, ys = zip(*(glyph.coordinates[i] for i in top))
        center_x_twice = min(xs) + max(xs)
        center_y_twice = min(ys) + max(ys)
        # A half-turn keeps the diagonal and the control-point bounds. In
        # stacked forms only the acute moves, so the lower marks stay put.
        for i in top:
            x, y = glyph.coordinates[i]
            glyph.coordinates[i] = (center_x_twice - x, center_y_twice - y)


def seal_pinhole_joins(font):
    """Fill microscopic holes left by touching strokes in simple glyphs."""
    glyphset = font.getGlyphSet()
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    for name in font.getGlyphOrder():
        if glyf[name].numberOfContours <= 0:
            continue
        outline = _simplify(skPathFromGlyph(name, glyphset), name)
        contours = list(outline.contours)
        if not contours:
            continue
        outside_winding = max(contours, key=lambda contour: contour.area).clockwise
        kept = [
            contour for contour in contours
            if contour.clockwise == outside_winding or contour.area > PINHOLE_AREA
        ]
        if len(kept) == len(contours):
            continue
        repaired = OutlinePath()
        for contour in kept:
            repaired.addPath(contour)
        glyph = ttfGlyphFromSkPath(repaired)
        advance, _ = metrics[name]
        metrics[name] = (advance, glyph.xMin)
        glyf[name] = glyph


def name_face(font, weight, english, slug, chinese, italic):
    bold = weight == 700
    style_slug = "Italic" if weight == 400 and italic else slug + ("Italic" if italic else "")
    filename = f"{POSTSCRIPT}-{style_slug}"
    legacy_family = FAMILY if weight in (400, 700) else f"{FAMILY} {chinese}"
    english_style = "Italic" if weight == 400 and italic else f"{english}{' Italic' if italic else ''}"
    chinese_style = chinese + ("斜体" if italic else "")
    legacy_style = {(False, False): "Regular", (False, True): "Italic", (True, False): "Bold", (True, True): "Bold Italic"}[bold, italic]
    legacy_style_zh = {"Regular": "常规", "Italic": "斜体", "Bold": "粗", "Bold Italic": "粗斜体"}[legacy_style]
    name_table = font["name"]
    for name_id in (1, 2, 3, 4, 5, 6, 16, 17, 18, 20, 21, 22, 25):
        name_table.removeNames(nameID=name_id)

    for lang, subfamily, style in ((0x0409, legacy_style, english_style), (0x0804, legacy_style_zh, chinese_style)):
        for identifier, value in {
            1: legacy_family,
            2: subfamily,
            3: f"{VERSION};{filename}",
            4: FAMILY if weight == 400 and not italic else f"{FAMILY} {chinese_style}",
            5: f"Version {VERSION}",
            6: filename,
            16: FAMILY,
            17: style,
        }.items():
            name_table.setName(value, identifier, 3, 1, lang)

    os2 = font["OS/2"]
    os2.usWeightClass = weight
    os2.fsSelection &= ~((1 << 0) | (1 << 5) | (1 << 6) | (1 << 9))
    os2.fsSelection |= (1 << 8) | int(italic) | (int(bold) << 5) | (int(not bold and not italic) << 6)
    font["head"].macStyle = int(bold) | (int(italic) << 1)
    font["head"].fontRevision = float(VERSION)

    # Leave room for uppercase vowels with two stacked marks in line boxes
    # and in engines that use the separate Windows clipping metrics.
    os2.usWinAscent = PINYIN_ASCENT
    os2.sTypoAscender = PINYIN_ASCENT
    font["hhea"].ascent = PINYIN_ASCENT
    return filename


def build():
    DEST.mkdir(exist_ok=True)
    for italic, (source, expected_hash) in SOURCES.items():
        source_path = HERE / "upstream" / source
        if sha256(source_path.read_bytes()).hexdigest() != expected_hash:
            raise ValueError(f"Unexpected upstream file: {source_path}")

        for weight, english, slug, chinese in WEIGHTS:
            with TTFont(source_path, recalcTimestamp=False) as font:
                instantiateVariableFont(font, {"wght": weight, "opsz": OPTICAL_SIZE}, inplace=True)
                refine_serifs(font, italic)
                if not italic:
                    draw_upright_a(font)
                font["glyf"]["g"] = deepcopy(font["glyf"]["uni0261"])
                font["hmtx"]["g"] = font["hmtx"]["uni0261"]
                copy_mark_anchors(font, "g", "uni0261")
                draw_second_tone(font)

                missing = REPERTOIRE - font.getBestCmap().keys()
                if missing:
                    raise ValueError(f"Missing characters: {sorted(missing)}")
                options = subset.Options()
                options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14, 16, 17]
                options.name_languages = [0x0409, 0x0804]
                options.glyph_names = True
                sub = subset.Subsetter(options=options)
                sub.populate(unicodes=REPERTOIRE)
                sub.subset(font)
                finalize_outline_metrics(font)
                seal_pinhole_joins(font)
                filename = name_face(font, weight, english, slug, chinese, italic)
                font.save(DEST / f"{filename}.ttf")
                print(filename, flush=True)


if __name__ == "__main__":
    build()
