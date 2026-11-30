# Profile visuals: source

Every image in the profile is built by `build.py`, in a light and a dark version. The main README uses `<picture>` so each viewer sees the one that matches their GitHub theme.

```bash
pip install fonttools brotli pillow
python assets/source/build.py
```

| Output | What it is | Edit in `build.py` |
| --- | --- | --- |
| `assets/hero-*.svg` | Bento header: intro, featured game, stats, toolkit | `HERO` |
| `assets/sections/*` | Numbered section titles | `SECTIONS` |
| `assets/cards/*` | Project cards with the real title screens | `PROJECTS` |
| `assets/more/*` | Small tiles for the other projects | `MORE` |
| `assets/experience-*.svg` | Timeline | `EXPERIENCE` |
| `assets/skills-*.svg` | Four skill tiles | `SKILLS` |
| `assets/contact-*.svg`, `assets/buttons/*` | Contact panel and link buttons | `CONTACT`, `BUTTONS` |
| `assets/footer-*.svg` | Sign-off line | `FOOTER` |

Colours for both themes live in `THEMES`. Motion is kept slow (featured slideshow, pen-tool drawing, pulse dots, drifting circles) and switches off for viewers who ask for reduced motion. The build stops with a clear message if a line of text is too long for its box, or if a character is missing from a font.

**Add a project card:** put an 800×400 `<slug>-banner.webp` in `art/`, add an entry to `PROJECTS`, rebuild, then copy one of the card lines in the main `README.md` and change the slug and link.

**Fonts.** Inter and Instrument Serif, embedded as subsets under the SIL Open Font License 1.1. The licence texts are in `fonts/`.
