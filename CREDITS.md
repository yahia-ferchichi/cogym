# Credits & Third-Party Licenses

CoGym bundles a few openly-licensed assets. All are license-compatible with
commercial use. Attribution and license notices are reproduced below.

---

## Exercise muscle map (Explore tab)

Anatomical muscle polygon geometry adapted from **react-body-highlighter** by GV79.
- Repo: https://github.com/giavinh79/react-body-highlighter
- License: **MIT**
- We parse its SVG muscle polygons into `app/static/bodymap.json` (see
  `scripts/build_bodymap.py`) and render them ourselves.

```
MIT License

Copyright (c) 2020 GV79

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## Exercise demonstrations & instructions (GIFs + how-to)

From the **Free Exercise DB**.
- Repo: https://github.com/yuhonas/free-exercise-db
- License: **The Unlicense** (public domain dedication) — free to use, modify,
  and distribute for any purpose, including commercially, with no attribution
  required. We credit it anyway in-app (exercise demo modal) and here.
- We generate looping GIFs from its images via `scripts/build_exercise_gifs.py`.

---

## Fonts

- **Oswald** and **Inter** — loaded from Google Fonts; both licensed under the
  **SIL Open Font License 1.1** (free for commercial use).

---

## Notes

- Python/JS dependencies (FastAPI, SQLAlchemy, LiteLLM, Pillow, Playwright, etc.)
  are used as libraries under their respective OSI-approved licenses; their
  license texts ship inside each installed package.
- The CoGym application code itself is proprietary — see `LICENSE`
  (All Rights Reserved).
