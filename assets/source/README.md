# Profile visuals: source

The profile is mostly plain markdown. Only two kinds of image are generated here:

- `assets/header-light.svg` and `assets/header-dark.svg`: the header with name, intro line and four project screens. The README shows the right one for the viewer's GitHub theme.
- `assets/work/*.webp`: the project thumbnails in the "Selected work" grid, with rounded corners.

```bash
pip install fonttools brotli pillow
python assets/source/build.py
```

- **Change the header text or screens:** edit `HEADER` in `build.py`.
- **Add a project thumbnail:** put an 800×400 `<name>-banner.webp` in `art/`, add `<name>` to `PROJECTS`, rebuild, then add a cell to the "Selected work" table in the main `README.md`.

**Font.** The header uses Inter, embedded as a subset under the SIL Open Font License 1.1 (licence text in `fonts/OFL-Inter.txt`). The build stops with an error if a character is missing from the font, or if the header text grows wide enough to run into the screens.
