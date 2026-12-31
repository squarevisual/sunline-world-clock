# Sunline World Clock

A world clock on a live day and night map. It works offline and has no accounts,
ads, analytics or tracking.

- 160 cities, pinned clocks, the difference from your time, and time travel
- Meeting planner, sunrise and sunset
- Opens on your own part of the world, based on your time zone
- Optional Ethiopian calendar and clock, off unless you turn it on
- Touch, touchpad, mouse and keyboard controls
- Installs on phones and computers, or runs from a single HTML file

## Put it online (GitHub Pages)

1. Create a **public** repository and upload everything in this folder,
   including `.github` (hidden on some computers).
2. In the repository, open **Settings > Pages** and set **Source** to
   **GitHub Actions**.
3. Open the **Actions** tab. "Test and publish" builds, tests and publishes on
   every push to `main`; you can also start it by hand. The address appears on
   the finished run, usually `https://<user>.github.io/<repository>/`.

The About box links to the repository's source and issues automatically.

## Build

    python3 build.py

This writes `dist/index.html` (the single file) and `site/` (the website). It
needs only Python. Edit `src/`, never the built files. The name and version are
at the bottom of `build.py`.

A service worker only runs over HTTPS or on `localhost`. To try the website
locally: `python3 -m http.server -d site 8000`.

## Test

    pip install -r requirements-dev.txt
    CHROME=/usr/bin/google-chrome python3 tests/test_release.py

Run every `tests/test_*.py` before a release. Without `CHROME`, run
`playwright install chromium` first.

## Credits and licence

MIT licence, see `LICENSE`. Country outlines are from Natural Earth (public
domain) through the `world-atlas` package, see `data/world-atlas-LICENSE.txt`.
Borders follow Natural Earth, which shows who controls an area on the ground.
