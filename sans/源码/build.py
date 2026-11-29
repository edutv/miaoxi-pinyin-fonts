"""Build the MiaoXi Pinyin Sans static TrueType family from Source Sans 3."""

from copy import deepcopy
from hashlib import sha256
from math import radians, tan
from pathlib import Path
import unicodedata

from fontTools import subset
from fontTools.otlLib.builder import buildAnchor, buildBaseRecord
from fontTools.cu2qu.cu2qu import curve_to_quadratic
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.removeOverlaps import _simplify, skPathFromGlyph, ttfGlyphFromSkPath
from fontTools.varLib.instancer import instantiateVariableFont
from pathops import Path as OutlinePath


HERE = Path(__file__).resolve().parent
DEST = HERE.parent / "字体"
FAMILY = "缪熙标准汉语拼音无衬线字体"
POSTSCRIPT = "MiaoXiPinyinSans"
VERSION = "1.0"
PINYIN_ASCENT = 1140
PINHOLE_AREA = 10
WEIGHTS = (
    (200, "Extra Light", "ExtraLight", "特细"),
    (300, "Light", "Light", "细"),
    (400, "Regular", "Regular", "常规"),
    (700, "Bold", "Bold", "粗"),
    (900, "Black", "Black", "特粗"),
)
SOURCES = {
    False: ("SourceSans3-R.ttf", "042fe2cc0b933e328410d7acbd0aa6a1873dca5aef81875f4bc214b08825c7b9"),
    True: ("SourceSans3-I.ttf", "39e3ab05ccd7cb94907c31005bb5bec1d5432f0b096a2b782976e217a540eb6c"),
}
TONES = ("\u0304", "\u0301", "\u030c", "\u0300")
BASES = "aeiouüêmnAEIOUÜÊMN"
MARKS = "\u0302\u0308" + "".join(TONES)
PUNCTUATION = "\u00a0·ʼ‐–—‘’“”…\u2009\u202f"
PINYIN = "".join(unicodedata.normalize("NFC", base + tone) for base in BASES for tone in TONES)
REPERTOIRE = set(range(0x20, 0x7F)) | {ord(char) for char in BASES + MARKS + PINYIN + PUNCTUATION + "ɑɡ"}

def copy_mark_anchors(font, target, model):
    """Copy top and bottom attachment points and return the top-anchor shift."""
    top_shift = None
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for table in lookup.SubTable:
            coverage = getattr(getattr(table, "BaseCoverage", None), "glyphs", ())
            if target not in coverage or model not in coverage:
                continue
            old = table.BaseArray.BaseRecord[coverage.index(target)]
            new = table.BaseArray.BaseRecord[coverage.index(model)]
            old_anchor, new_anchor = old.BaseAnchor[0], new.BaseAnchor[0]
            if old_anchor.YCoordinate > 0:
                top_shift = (
                    new_anchor.XCoordinate - old_anchor.XCoordinate,
                    new_anchor.YCoordinate - old_anchor.YCoordinate,
                )
            old.BaseAnchor = deepcopy(new.BaseAnchor)
    if top_shift is None:
        raise ValueError(f"Missing Source Sans 3 top anchor for {target}")
    return top_shift


def round_shoulder(glyph, crown, stem, contour_ends):
    """Replace the notch with a curve tangent to the crown and stem."""
    if list(glyph.endPtsOfContours) != contour_ends:
        raise ValueError("Unexpected Source Sans 3 single-storey outline")
    points = list(glyph.coordinates)
    x0, y0 = points[crown]
    tip_x, tip_y = points[stem]
    next_x, next_y = points[stem + 1]
    slope = (tip_x - next_x) / (tip_y - next_y)
    width = tip_x - x0
    depth = width * 0.30
    end_y = y0 - depth
    end_x = tip_x + (end_y - tip_y) * slope
    rise = depth * 0.63
    control_points = (
        (x0, y0),
        (x0 + width * 0.48, y0),
        (end_x + rise * slope, end_y + rise),
        (end_x, end_y),
    )
    curve = curve_to_quadratic(control_points, 0.5, all_quadratic=True)[1:]
    glyph.coordinates = GlyphCoordinates(points[:crown + 1] + curve + points[stem + 1:])
    glyph.flags = (
        glyph.flags[:crown + 1] + bytearray([0] * (len(curve) - 1) + [1]) + glyph.flags[stem + 1:]
    )
    shift = len(curve) - (stem - crown)
    glyph.endPtsOfContours = [end + shift for end in contour_ends]
    glyph.removeHinting()


def draw_single_storey_letters(font, italic):
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    a = deepcopy(glyf["uni0251"])
    a_points = (8, 14, [36, 51]) if italic else (7, 13, [30, 44])
    round_shoulder(a, *a_points)
    g_model = "g" if italic else "uni0261"
    g = deepcopy(glyf[g_model])
    round_shoulder(g, 22, 28, [31, 46] if italic else [31, 45])

    glyf["a"], glyf["uni0251"] = a, deepcopy(a)
    glyf["g"], glyf["uni0261"] = g, deepcopy(g)
    metrics["a"] = metrics["uni0251"]
    metrics["g"] = metrics["uni0261"] = metrics[g_model]

    shift_x, shift_y = copy_mark_anchors(font, "a", "uni0251")
    copy_mark_anchors(font, "g", "uni0261")
    cmap = font.getBestCmap()
    for tone in TONES:
        name = cmap[ord(unicodedata.normalize("NFC", "a" + tone))]
        composed = glyf[name]
        base, mark = composed.components
        if base.glyphName != "a" or (base.x, base.y) != (0, 0):
            raise ValueError(f"Unexpected component in {name}")
        mark.x += shift_x
        mark.y += shift_y
        metrics[name] = (metrics["a"][0], composed.xMin)


def draw_l_and_capital_i(font):
    """Use a straight ascender for l and short crossbars for capital I."""
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    glyf["l"] = deepcopy(glyf["l.a"])
    metrics["l"] = metrics["l.a"]

    capital = glyf["I"]
    if list(capital.endPtsOfContours) != [3]:
        raise ValueError("Unexpected Source Sans 3 capital I outline")
    (left, baseline), (top_left, top), _, (right, _) = capital.coordinates
    width = right - left
    slope = (top_left - left) / (top - baseline)
    extension = round(65 + 0.06 * width)
    thickness = round(17 + 0.44 * width)
    padding = extension - 22
    outline = [
        (left - extension, baseline), (left - extension, baseline + thickness),
        (left, baseline + thickness), (left, top - thickness),
        (left - extension, top - thickness), (left - extension, top),
        (right + extension, top), (right + extension, top - thickness),
        (right, top - thickness), (right, baseline + thickness),
        (right + extension, baseline + thickness), (right + extension, baseline),
    ]
    capital.coordinates = GlyphCoordinates(
        (x + padding + slope * (y - baseline), y) for x, y in outline
    )
    capital.flags = bytearray([1] * len(outline))
    capital.endPtsOfContours = [len(outline) - 1]
    capital.removeHinting()

    advance = metrics["I"][0] + 2 * padding
    metrics["I"] = (advance, metrics["I"][1])
    cmap = font.getBestCmap()
    for tone in TONES:
        name = cmap[ord(unicodedata.normalize("NFC", "I" + tone))]
        base, mark = glyf[name].components
        if base.glyphName != "I" or (base.x, base.y) != (0, 0):
            raise ValueError(f"Unexpected component in {name}")
        mark.x += padding
        metrics[name] = (advance, metrics[name][1])

    for lookup in font["GPOS"].table.LookupList.Lookup:
        for table in lookup.SubTable:
            coverage = getattr(getattr(table, "BaseCoverage", None), "glyphs", ())
            if "I" in coverage:
                record = table.BaseArray.BaseRecord[coverage.index("I")]
                for anchor in record.BaseAnchor:
                    if anchor is not None:
                        anchor.XCoordinate += padding


def finalize_outline_metrics(font):
    """Round to TrueType units, then recalculate outline bounds and bearings."""
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    active = [name for name in font.getGlyphOrder() if glyf[name].numberOfContours]
    for name in active:
        glyph = glyf[name]
        if glyph.numberOfContours > 0:
            glyph.coordinates.toInt()
    calculated = set()
    for name in active:
        glyph = glyf[name]
        if name not in calculated:
            glyph.recalcBounds(glyf, boundsDone=calculated)
            calculated.add(name)
        metrics[name] = (metrics[name][0], glyph.xMin)


def anchor_circumflex_stacks(font):
    """Attach tones over ê and Ê when Unicode has no precomposed letter."""
    glyf = font["glyf"]
    slope = tan(radians(-font["post"].italicAngle))
    for lookup in font["GPOS"].table.LookupList.Lookup:
        if lookup.LookupType != 4:
            continue
        for table in lookup.SubTable:
            coverage = table.BaseCoverage.glyphs
            marks = table.MarkCoverage.glyphs
            if "uni0304" not in marks or "e" not in coverage:
                continue
            bases = dict(zip(coverage, table.BaseArray.BaseRecord))
            for name, suffix in (("ecircumflex", ""), ("Ecircumflex", ".c")):
                tone_names = [tone + suffix for tone in ("uni0304", "uni030C")]
                clearance = min(
                    glyf[tone].yMin - table.MarkArray.MarkRecord[marks.index(tone)].MarkAnchor.YCoordinate
                    for tone in tone_names
                )
                arch = glyf[name].components[-1]
                arch_glyph = glyf[arch.glyphName]
                top = max(y for _, y in arch_glyph.coordinates)
                peaks = [x for x, y in arch_glyph.coordinates if y == top]
                y = round(arch.y + top + 36 - clearance)
                x = round(arch.x + sum(peaks) / len(peaks) + slope * (y - arch.y - top))
                bases[name] = buildBaseRecord([buildAnchor(x, y)])
            table.BaseCoverage.glyphs = sorted(bases, key=font.getGlyphID)
            table.BaseArray.BaseRecord = [bases[name] for name in table.BaseCoverage.glyphs]
            table.BaseArray.BaseCount = len(bases)
            return
    raise ValueError("Missing Source Sans 3 mark-to-base attachment for circumflex stacks")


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
        glyph.removeHinting()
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
    top = max(glyph.yMax for glyph in font["glyf"].glyphs.values() if glyph.numberOfContours)
    os2.usWinAscent = os2.sTypoAscender = font["hhea"].ascent = max(top, PINYIN_ASCENT)
    return filename


def build():
    DEST.mkdir(exist_ok=True)
    for italic, (source, expected_hash) in SOURCES.items():
        source_path = HERE / "upstream" / source
        if sha256(source_path.read_bytes()).hexdigest() != expected_hash:
            raise ValueError(f"Unexpected upstream file: {source_path}")

        for weight, english, slug, chinese in WEIGHTS:
            with TTFont(source_path, recalcTimestamp=False) as font:
                instantiateVariableFont(font, {"wght": weight}, inplace=True)
                draw_single_storey_letters(font, italic)
                draw_l_and_capital_i(font)
                draw_second_tone(font)
                anchor_circumflex_stacks(font)
                missing = REPERTOIRE - font.getBestCmap().keys()
                if missing:
                    raise ValueError(f"Missing characters: {sorted(missing)}")

                options = subset.Options()
                options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14, 16, 17]
                options.name_languages = [0x0409, 0x0804]
                options.glyph_names = True
                # Keep Pinyin shaping, but omit stylistic substitutions for a and g.
                options.layout_features = ["ccmp", "kern", "mark", "mkmk"]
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
