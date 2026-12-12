# Hoale Cursive

![The opening title of the Instruction of Ptahhotep, sbꜣyt nt jmj-rꜣ njwt ṯꜣtj Ptḥ-ḥtp, three times: in red ink on Papyrus Prisse, in Hoale Cursive, and in Noto Sans Egyptian Hieroglyphs](documentation/sample-prisse.jpg)

*The red title at the start of the Instruction of Ptahhotep, Papyrus Prisse page 4, line 1: *sbꜣyt nt jmj-rꜣ njwt ṯꜣtj Ptḥ-ḥtp*, “The teaching of the mayor of the city and vizier Ptahhotep”. On the papyrus (Bibliothèque nationale de France, Égyptien 186, public domain), typed in Hoale Cursive, and in Noto Sans. The signs typed are those of Žába’s transcription (Z. Žába, *Les Maximes de Ptahhotep*, 1956, as encoded in [M.-J. Nederhof’s corpus](https://mjn.host.cs.st-andrews.ac.uk/egyptian/texts/)): 𓇼𓄿𓇋𓇋𓏏𓏛 𓈖𓏏 𓅓𓂋 𓊖𓏏𓏤 𓅷𓏏𓏤 𓊪𓏏𓎛𓊵𓏏𓊪𓀻. The papyrus is written right to left; both fonts are drawn left to right, so their lines here are mirrored, which turns every sign and reverses the order. To write mirrored, right-to-left hieratic yourself, use the [Bastet hieratic keyboard](https://bastet-app.com/keyboard#hieratic) and choose **Right to left** before you download the picture.*

[![The Bastet hieratic keyboard with the same title typed in Hoale Cursive and its right-to-left picture](documentation/keyboard-hieratic.png)](https://bastet-app.com/keyboard#hieratic)

**[⬇ Download HoaleCursive-Regular.ttf](https://github.com/Hutalit/hieratic-font/releases/latest/download/HoaleCursive-Regular.ttf)** · [WOFF2 for websites](https://github.com/Hutalit/hieratic-font/releases/latest/download/HoaleCursive-Regular.woff2) · [all releases and install notes](https://github.com/Hutalit/hieratic-font/releases/latest) · [type hieratic online](https://bastet-app.com/keyboard#hieratic) · [type hieroglyphs online](https://bastet-app.com/keyboard#hieroglyphs)

**Hoale Cursive** is an open-source font that draws Egyptian hieroglyphs in hieratic, the cursive hand Egyptian scribes wrote with a reed pen.

Hieratic has no Unicode code points of its own: it is written with the code points of the Egyptian Hieroglyphs block (U+13000–U+1342F), and the font gives them hieratic shapes. Type or paste ordinary hieroglyph text and it shows in hieratic.

- **Signs:** 344 hieroglyphs from Gardiner's sign list (U+13000–U+1342C), drawn as hieratic.
- **Groups:** 170 hand-drawn ligatures. Where hieratic joins two or three signs into one group, the font replaces the sequence with one joined form, through the OpenType feature `clig`. Turn `clig` off (CSS `font-feature-settings: "clig" 0`; HarfBuzz `-clig`) to see the separate signs. To keep two particular signs apart, put a ZWNJ (U+200C) between them.
- **Punctuation:** `! " # % ' * + , - . / : ; = ?`, the hyphens and dashes (U+2010–U+2014) and the curly quotes, drawn with the same pen as the signs.
- **Latin:** the rest of the Google Fonts Latin core set, taken from Noto Sans, so the font also covers transliteration notes and digits.

The font is a single static TTF, unhinted. It has no glyphs for the Unicode hieroglyph format controls (U+13430–U+13455), so it does not stack signs into quadrats.

## Building

This repository follows the [Google Fonts project template](https://github.com/googlefonts/googlefonts-project-template), so the font builds with Google's own tools and can later be submitted to Google Fonts. GitHub Actions builds and tests it on every push. To build it on your own computer:

```bash
make build   # builds fonts/ttf/HoaleCursive-Regular.ttf and the WOFF2 with gftools builder
make test    # checks the shaping against the original TTF, then runs fontspector (Google Fonts profile)
make proof   # HTML proofs in out/proof (needs diff3proof)
```

`sources/config.yaml` sets up `gftools builder`. It builds from `sources/HoaleCursive.designspace`, whose only source is `sources/HoaleCursive-Regular.ufo`, and adds the Latin glyphs from a tagged Noto Sans release, which it downloads on the first build. Built fonts are not committed. A tag (e.g. `v1.000`) makes CI publish a release with the TTF, the WOFF2, a zip of both with the licence, and short install notes.

## Where the source came from

The font was first published only as a compiled TTF. `sources/ttf2ufo.py` recovered the UFO from it once (see the script's header): every outline, advance and ligature rule is copied unchanged. Two things changed. Glyphs got valid AGL names (`u1300a` became `u1300A`, `___73` became `u1320E_u1308B`). The empty `kern` table and the empty GPOS `kern` feature were dropped. `tests/test_shaping.py` shapes about 130,000 texts with HarfBuzz in the designer's TTF (`tests/reference/HoaleCursive-Original.ttf`) and in the build, under six script and feature settings. It fails on any difference in glyph, cluster, advance or offset.

The designer still sends new versions as TTFs. `sources/ttfupdate.py` brings one into the UFO (see the script's header): it adds the glyphs that are new since the reference TTF and redraws the ones whose outline or advance changed, with the same AGL names and contour direction as the first import, and leaves every other glyph as it is. Signs the repository draws as components of another sign follow that sign. Then the new TTF becomes the reference. Version 7 (December 2026) added M17A (𓇌, y), Z7 (𓏲, w) and the punctuation, redrew A55 (𓁀) and touched up 34 outlines. Version 8 redrew F32, G43, O4, U28, V31, V33, W9, W11 and W19 and the 13 ligatures that hold them, dropped 9 ligatures (I9+D40, Q3+Q3+N35, Q3+X1+N35, V30+I9, W11+D21, X1+I9, X1+W11, Aa1+I9+X1, Aa1+W10) and touched up 15 outlines.

Changes made for Google Fonts, none of them to a drawing:

- name table: copyright holder, OFL licence text and URL (name IDs 0, 13, 14);
- vertical metrics: no line gaps; hhea and typo ascender 970, descender −315; `USE_TYPO_METRICS` set; win ascent 1019 and descent 315 cover every glyph. The line is now 1.25 em high. In the original it was 1.09 em, which Google Fonts does not allow;
- a no-break space as wide as the space, and a dotted circle from Noto Sans;
- a `meta` table naming the design script (`Egyh`, hieratic) and the supported scripts (`Egyp`, `Egyh`, `Latn`);
- `gasp` and `prep` set for an unhinted font by `gftools fix`.

## License

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is available with a FAQ at https://openfontlicense.org

The Latin glyphs come from [Noto Sans](https://github.com/notofonts/latin-greek-cyrillic), Copyright 2022 The Noto Project Authors, also under the OFL.

## Repository layout

- `sources/` – the UFO source, the designspace, the builder configuration, the one-off importer and the updater for new TTFs.
- `tests/` – the shaping test and the original TTF it compares against.
- `documentation/` – the Google Fonts description.
- `scripts/`, `Makefile`, `.github/`, `requirements.txt` – from the Google Fonts project template (`.templaterc.json`).
