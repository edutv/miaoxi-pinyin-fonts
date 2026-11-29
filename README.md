# MiaoXi Standard Hanyu Pinyin Fonts

MiaoXi Pinyin offers serif and sans-serif families for Mandarin pronunciation guides in textbooks, picture books, and on the web. Both families are available in version **1.0** and are free for commercial and noncommercial use under the SIL Open Font License 1.1.

[Download v1.0](https://github.com/edutv/miaoxi-pinyin-fonts/releases/tag/v1.0) · [Compare the families in “Ode to the Goose” (咏鹅)](https://edutv.github.io/miaoxi-pinyin-fonts/web/)

## Features

- **Single-storey `a` and `g`.** Both letters use single-storey forms in all upright and italic faces. The bowl-to-stem joins are smoothly curved, and `ā á ǎ à` share the same lowercase `a`.
- **A rising second-tone stroke.** The acute accent starts heavier at the lower left and tapers toward the upper right, following the direction of the handwritten Pinyin tone mark.
- **Tone marks for real text.** Each face covers 180 Unicode code points, including the Latin alphabet, common Pinyin punctuation, tone-marked vowels, syllabic `m` and `n`, and combining marks. Both `ǚ` and the sequence `u` + U+0308 + U+030C are supported. Marks can stack over `ü` and `ê`.
- **Five weights and true italics.** Each family has ten static faces. The weights are Extra Light (200), Light (300), Regular (400), Bold (700), and Black (900).
- **Clear letterforms at annotation sizes.** The serif family has reduced serif projections. The sans-serif family uses a straight, hookless lowercase `l` and short horizontal bars on uppercase `I`, including `Ī Í Ǐ Ì`.

| Family | Desktop family name | Upstream source |
| --- | --- | --- |
| [MiaoXi Pinyin Serif](serif/) | 缪熙标准汉语拼音字体 | Adobe Source Serif 4 |
| [MiaoXi Pinyin Sans](sans/) | 缪熙标准汉语拼音无衬线字体 | Adobe Source Sans 3 |

## Desktop use

Download the ZIP from the release page and install the TTF files from `serif/字体/` or `sans/字体/`. Apply the selected font to the Pinyin and use your preferred Chinese font for the Han text. Each family includes an offline character gallery and a 300 dpi A4 proof with samples at 7, 9, and 11 pt.

## Web use

Copy `web/pinyin.css` and `web/fonts/` together to your site, preserving the relative paths and the two OFL files. Apply the appropriate CSS class to the Pinyin text or to the `<rt>` element in a ruby annotation.

```html
<link rel="stylesheet" href="/assets/pinyin/pinyin.css">

<ruby>鹅<rt class="pinyin-sans" lang="zh-Latn-pinyin">é</rt></ruby>
<ruby>歌<rt class="pinyin-serif" lang="zh-Latn-pinyin">gē</rt></ruby>
```

Use `font-weight` and `font-style` to select a face. For example, `font-weight: 700; font-style: italic` selects Bold Italic. Serve WOFF2 files as `font/woff2`. A separate font host needs to allow the page origin through CORS.

To preview a local copy, run this from the release directory and open [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

```sh
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

## Build from source

The source directories contain the build scripts and pinned upstream variable fonts. Use Python 3.12 and run the following from the repository root.

```sh
python -m pip install fonttools==4.61.1 skia-pathops==0.8.0.post2 Brotli==1.2.0
python serif/源码/build.py
python sans/源码/build.py
python build-web.py
```

## License and credits

Pinyin design direction and proofing by MiaoXi. The serif family is a derivative of Adobe Source Serif 4, and the sans-serif family is a derivative of Adobe Source Sans 3. The upstream copyright notices are included in each family's license file.

You may use, embed, modify, and redistribute the fonts under **SIL Open Font License 1.1 (OFL-1.1)**. When redistributing the fonts, keep the applicable copyright notices and license, and distribute the fonts under the OFL. The OFL prohibits selling the fonts by themselves. Printed books, PDFs, and other content made using the fonts may use their own terms.

[Project license](LICENSE) · [Serif license and copyright notices](serif/OFL.txt) · [Sans-serif license and copyright notices](sans/OFL.txt) · [Official OFL FAQ](https://openfontlicense.org/ofl-faq/)
