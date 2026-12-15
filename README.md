# Hoale Egyptian Hieratic

![The opening title of the Instruction of Ptahhotep, sbꜣyt nt jmj-rꜣ njwt ṯꜣtj Ptḥ-ḥtp, three times: in red ink on Papyrus Prisse, in Hoale Egyptian Hieratic, and in Noto Sans Egyptian Hieroglyphs](documentation/sample-prisse.jpg)

*Papyrus Prisse 4,1 (BnF, after Žába), which reads right to left; the font lines below it are set left to right. Write it yourself with the [hieratic keyboard](https://bastet-app.com/keyboard#hieratic).*

[![The Bastet hieratic keyboard with the same title typed in Hoale Egyptian Hieratic and its right-to-left picture](documentation/keyboard-hieratic.png)](https://bastet-app.com/keyboard#hieratic)

**[⬇ Download HoaleEgyptianHieratic-Regular.ttf](https://github.com/Hutalit/hieratic-font/releases/latest/download/HoaleEgyptianHieratic-Regular.ttf)** · [WOFF2 for websites](https://github.com/Hutalit/hieratic-font/releases/latest/download/HoaleEgyptianHieratic-Regular.woff2) · [all releases and install notes](https://github.com/Hutalit/hieratic-font/releases/latest) · [type hieratic online](https://bastet-app.com/keyboard#hieratic) · [type hieroglyphs online](https://bastet-app.com/keyboard#hieroglyphs)

**Hoale Egyptian Hieratic** is an open-source font that draws Egyptian hieroglyphs in hieratic, the cursive hand Egyptian scribes wrote with a reed pen. Until version 1.005 (December 2026) it was called Hoale Cursive.

Hieratic has no Unicode code points of its own: it is written with the code points of the Egyptian Hieroglyphs block (U+13000–U+1342F), and the font gives them hieratic shapes. Type or paste ordinary hieroglyph text and it shows in hieratic.

- **Signs:** 412 hieroglyphs from Gardiner's sign list (U+13000–U+1342D), drawn as hieratic.
- **Groups:** 170 hand-drawn ligatures. Where hieratic joins two or three signs into one group, the font replaces the sequence with one joined form, through the OpenType feature `clig`. Turn `clig` off (CSS `font-feature-settings: "clig" 0`; HarfBuzz `-clig`) to see the separate signs. To keep two particular signs apart, put a ZWNJ (U+200C) between them.
- **Stacking:** two low signs that no group joins stand one above the other in one block, the rule of the [Thoth](https://github.com/bastet00/thoth) hieroglyph font: reading from the start, a sign takes the next one when both are half-block signs, or when one is half-block and the other a partner sign and the two fit at full size; three half-block signs in a row are a block and a lone sign. The lists, measured on the hieratic outlines, are in `sources/stacking.txt` (76 half-block signs, 6 partners; numbers never stack). Groups come first. Stacking is the feature `calt`: turn it off (`font-feature-settings: "calt" 0`; HarfBuzz `-calt`) for one row of signs; a ZWNJ keeps two signs apart.
- **Punctuation:** `! " # % ' * + , - . / : ; = ?`, the hyphens and dashes (U+2010–U+2014) and the curly quotes, drawn with the same pen as the signs.
- **Latin:** the rest of the Google Fonts Latin core set, taken from Noto Sans, so the font also covers transliteration notes and digits.

The font is a single static TTF, unhinted. It has no glyphs for the Unicode hieroglyph format controls (U+13430–U+13455), so it does not stack signs into quadrats.

## Philosophy

Hoale Egyptian Hieratic is a book hand: the even, careful hieratic of literary and religious manuscripts, not the hurried hand of letters and accounts.
Its forms come mainly from the 9th to the 20th Dynasty, and reach past the 20th only when necessary.

## Credits

Designed by Osama Refaai. OpenType layout (stacking and the sign groups) and font engineering by Amro Abdalla.

## Building

This repository follows the [Google Fonts project template](https://github.com/googlefonts/googlefonts-project-template), so the font builds with Google's own tools and can later be submitted to Google Fonts. GitHub Actions builds and tests it on every push. To build it on your own computer:

```bash
make build   # builds fonts/ttf/HoaleEgyptianHieratic-Regular.ttf and the WOFF2 with gftools builder
make test    # checks the shaping against the original TTF, then runs fontspector (Google Fonts profile)
make proof   # HTML proofs in out/proof (needs diff3proof)
```

`sources/config.yaml` sets up `gftools builder`. It builds from `sources/HoaleEgyptianHieratic.designspace`, whose only source is `sources/HoaleEgyptianHieratic-Regular.ufo`, and adds the Latin glyphs from a tagged Noto Sans release, which it downloads on the first build. Built fonts are not committed. A tag (e.g. `v1.000`) makes CI publish a release with the TTF, the WOFF2, a zip of both with the licence, and short install notes.

## Where the source came from

The font was first published only as a compiled TTF. `sources/ttf2ufo.py` recovered the UFO from it once (see the script's header): every outline, advance and ligature rule is copied unchanged. Two things changed. Glyphs got valid AGL names (`u1300a` became `u1300A`, `___73` became `u1320E_u1308B`). The empty `kern` table and the empty GPOS `kern` feature were dropped. `tests/test_shaping.py` shapes about 130,000 texts with HarfBuzz in the designer's TTF (`tests/reference/HoaleCursive-Original.ttf`) and in the build, under six script and feature settings, with the stacking feature off. It fails on any difference in glyph, cluster, advance or offset.

The designer still sends new versions as TTFs. `sources/ttfupdate.py` brings one into the UFO (see the script's header): it adds the glyphs that are new since the reference TTF and redraws the ones whose outline or advance changed, with the same AGL names and contour direction as the first import, and leaves every other glyph as it is. Signs the repository draws as components of another sign follow that sign. Then the new TTF becomes the reference. Run `sources/stacking.py` afterwards: it remakes the stack glyphs and the stacking features from `sources/stacking.txt`, so a redrawn sign stacks at its new size; `tests/test_stacking.py` checks the result. Version 7 (December 2026) added M17A (𓇌, y), Z7 (𓏲, w) and the punctuation, redrew A55 (𓁀) and touched up 34 outlines. Version 8 redrew F32, G43, O4, U28, V31, V33, W9, W11 and W19 and the 13 ligatures that hold them, dropped 9 ligatures (I9+D40, Q3+Q3+N35, Q3+X1+N35, V30+I9, W11+D21, X1+I9, X1+W11, Aa1+I9+X1, Aa1+W10) and touched up 15 outlines. Version 9 added G5 and G27 and the group I10+X1+N16, redrew 16 signs and dropped 2 ligatures (V13+O34, X1+Aa2); version 10 redrew that group without the grains. Version 11 added A24, A25, R20, T13, T14, U24, W3, W15, W22, Z3, Z5, Z9 and the group N35+V28+N5+V28, and redrew 18 signs; it dropped Z2 and its 6 groups, which the repository keeps (`ttfupdate.py --keep-dropped`). Version 12 added A5A, A6, A6A and A6B and redrew 16 signs (A24, A25, G5, G35, G39, M13, M15, Q3, R20, T14, U23, U24, U36, W3, W15, W22) and the groups G39+Z1 and Q3+Q3. Version 13 added A10, A11 and A15 and redrew A7 and A14; it dropped A6A, A6B and A25, which are now copies of the signs they look like (A6A and A6B like A6, A25 like A24), as are the new A3 (like A7) and A17A (like A17). Hieratic writes many signs alike, so the repository also draws 50 signs as components of the sign they look like, with that sign's groups (for example Z16 like Z15, Aa14 to Aa16 like Aa13, Z3A and Z3B like Z3, W12 and W13 like W11, V34 and V35 like V33).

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
- `tests/` – the shaping test and the original TTF it compares against, and the stacking test.
- `documentation/` – the Google Fonts description, and `documentation/article/` the Google Fonts article with its images.
- `scripts/`, `Makefile`, `.github/`, `requirements.txt` – from the Google Fonts project template (`.templaterc.json`).
