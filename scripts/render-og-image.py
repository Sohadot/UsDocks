#!/usr/bin/env python3
"""Render assets/og-image.png (1200x630) for the USDocks share card.

Regenerate the committed PNG with:

    python3 scripts/render-og-image.py

The card is an HTML document rendered by headless Chrome, using the same
typefaces as the homepage (Playfair Display, Barlow, Barlow Condensed).
Requires Python 3, Pillow, and Google Chrome.
"""

from __future__ import annotations

import subprocess
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT_PNG = ROOT / "assets" / "og-image.png"

FONT_CSS = (
    "https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600"
    "&family=Barlow:wght@400&family=Barlow+Condensed:wght@500&display=swap"
)
FONT_FILES = {
    "PlayfairDisplay-SemiBold.ttf": "Playfair Display",
    "Barlow-Regular.ttf": "Barlow",
    "BarlowCondensed-Medium.ttf": "Barlow Condensed",
}
UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
WIDTH, HEIGHT = 1200, 630
MAX_BYTES = 300 * 1024

CARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>USDocks.com share card</title>
<style>
  @font-face {
    font-family: "Playfair Display";
    src: url("PlayfairDisplay-SemiBold.ttf") format("truetype");
    font-weight: 600;
    font-style: normal;
  }
  @font-face {
    font-family: "Barlow";
    src: url("Barlow-Regular.ttf") format("truetype");
    font-weight: 400;
    font-style: normal;
  }
  @font-face {
    font-family: "Barlow Condensed";
    src: url("BarlowCondensed-Medium.ttf") format("truetype");
    font-weight: 500;
    font-style: normal;
  }

  * { margin: 0; padding: 0; box-sizing: border-box; }

  html, body {
    width: 1200px;
    height: 630px;
    overflow: hidden;
    background: #f6f2e9;
  }

  body {
    position: relative;
    background: linear-gradient(102deg, #eceae7 0%, #f4f1ea 46%, #f6f2e9 100%);
  }

  .frame {
    position: absolute;
    left: 28px;
    top: 28px;
    width: 1144px;
    height: 574px;
    border: 2px solid #0a0f1e;
  }

  .lockup {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .stack { text-align: center; }

  .domain {
    font-family: "Playfair Display", Georgia, serif;
    font-weight: 600;
    font-size: 92px;
    line-height: 0.95;
    letter-spacing: -0.025em;
    color: #0a0f1e;
  }

  .rule {
    width: 132px;
    height: 4px;
    margin: 26px auto 0;
    background: #2454d3;
  }

  .tagline {
    margin-top: 28px;
    padding-left: 0.34em;
    font-family: "Barlow Condensed", "Arial Narrow", sans-serif;
    font-weight: 500;
    font-size: 20px;
    line-height: 1;
    letter-spacing: 0.34em;
    text-transform: uppercase;
    color: #5c6678;
  }

  .desc {
    margin-top: 22px;
    font-family: "Barlow", "Helvetica Neue", Arial, sans-serif;
    font-weight: 400;
    font-size: 26px;
    line-height: 1;
    letter-spacing: 0.005em;
    color: #465064;
  }
</style>
</head>
<body>
  <div class="frame"></div>
  <div class="lockup">
    <div class="stack">
      <div class="domain">USDocks.com</div>
      <div class="rule"></div>
      <p class="tagline">Docks · Marinas · Loading Infrastructure</p>
      <p class="desc">A descriptive digital asset for U.S. dock infrastructure.</p>
    </div>
  </div>
</body>
</html>
"""


def font_urls() -> dict[str, str]:
    request = urllib.request.Request(FONT_CSS, headers={"User-Agent": UA})
    css = urllib.request.urlopen(request, timeout=30).read().decode("utf-8")
    urls: dict[str, str] = {}
    for block in css.split("@font-face"):
        family = next(
            (filename for filename, family_name in FONT_FILES.items()
             if f"font-family: '{family_name}'" in block or f'font-family: "{family_name}"' in block),
            None,
        )
        if family is None:
            continue
        start = block.find("url(")
        end = block.find(")", start)
        if start == -1 or end == -1:
            continue
        urls[family] = block[start + 4 : end].strip("'\"")
    missing = [name for name in FONT_FILES if name not in urls]
    if missing:
        raise SystemExit(f"Could not resolve font URLs for {', '.join(missing)}")
    return urls


def render(work: Path) -> None:
    for name, url in font_urls().items():
        urllib.request.urlretrieve(url, work / name)
    html_path = work / "og-card.html"
    html_path.write_text(CARD_HTML, encoding="utf-8")
    shot = work / "shot.png"
    # Invoke the Chrome binary directly. The google-chrome wrapper on this
    # image pins a shared user-data-dir and does not exit after --screenshot.
    cmd = [
        "/usr/bin/google-chrome-stable",
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--no-first-run",
        "--force-device-scale-factor=1",
        f"--user-data-dir={work / 'chrome-profile'}",
        "--window-size=1200,630",
        f"--screenshot={shot}",
        html_path.as_uri(),
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        proc.wait(timeout=45)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
    if proc.returncode not in (0, None) and not shot.is_file():
        raise SystemExit(f"Chrome exited {proc.returncode} without a screenshot")
    image = Image.open(shot).convert("RGB")
    if image.size != (WIDTH, HEIGHT):
        raise SystemExit(f"Expected {WIDTH}x{HEIGHT}, got {image.size}")
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUT_PNG, "PNG", optimize=True)
    size = OUT_PNG.stat().st_size
    print(f"Wrote {OUT_PNG.relative_to(ROOT)} {image.size[0]}x{image.size[1]} {size} bytes")
    if size > MAX_BYTES:
        raise SystemExit(f"Image is {size} bytes, over the {MAX_BYTES} byte limit")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="usdocks-og-") as tmp:
        render(Path(tmp))


if __name__ == "__main__":
    main()
