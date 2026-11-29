"""Build the self-hosted WOFF2 webfonts and CSS from the release TTFs."""

from pathlib import Path
from shutil import copyfile
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
FAMILIES = {"serif": "MiaoXi Pinyin Serif", "sans": "MiaoXi Pinyin Sans"}
WEIGHTS = (200, 300, 400, 700, 900)


def build():
    rules = []
    for key, family in FAMILIES.items():
        source = ROOT / key
        destination = WEB / "fonts" / key
        destination.mkdir(parents=True, exist_ok=True)
        copyfile(source / "OFL.txt", destination / "OFL.txt")

        seen = set()
        for path in sorted((source / "字体").glob("*.ttf")):
            with TTFont(path, recalcTimestamp=False) as font:
                weight = font["OS/2"].usWeightClass
                style = "italic" if font["OS/2"].fsSelection & 1 else "normal"
                if (weight, style) in seen or "fvar" in font or not font["name"].getDebugName(13):
                    raise ValueError(f"Unexpected face: {path}")
                seen.add((weight, style))
                name = path.with_suffix(".woff2").name
                font.flavor = "woff2"
                font.save(destination / name)
            rules.append(
                f'@font-face {{\n'
                f'  font-family: "{family}";\n'
                f'  src: url("./fonts/{key}/{name}") format("woff2");\n'
                f'  font-style: {style};\n'
                f'  font-weight: {weight};\n'
                f'  font-display: swap;\n'
                f'}}'
            )

        required = {(weight, style) for weight in WEIGHTS for style in ("normal", "italic")}
        if seen != required:
            raise ValueError(f"Incomplete face set for {family}")

    rules.append(
        '.pinyin-serif {\n'
        '  font-family: "MiaoXi Pinyin Serif", serif;\n'
        '  font-synthesis: none;\n'
        '}'
    )
    rules.append(
        '.pinyin-sans {\n'
        '  font-family: "MiaoXi Pinyin Sans", sans-serif;\n'
        '  font-synthesis: none;\n'
        '}'
    )
    (WEB / "pinyin.css").write_text("\n\n".join(rules) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
