# -*- coding: utf-8 -*-
"""İnternet olmadan çalışma: vis-network (bilgi grafiği) ve yazı tipleri assets/ klasöründen gömülür.

Kaynaklar: vis-network 9.1.9 (Apache-2.0 / MIT), Inter ve Newsreader (SIL OFL, @fontsource paketleri).
"""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"

_LATIN = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
_LATIN_EXT = "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"
_FONTS = [("Inter", w) for w in (400, 500, 600, 700)] + [("Newsreader", 600)]


@lru_cache(maxsize=1)
def vis_network_js() -> str:
    """vis-network kütüphanesinin metni (HTML <script> içine gömülür)."""
    js = (ASSETS / "vis-network.min.js").read_text(encoding="utf-8")
    return js.replace("</script", "<\\/script")


@lru_cache(maxsize=1)
def font_face_css() -> str:
    """@font-face tanımları (woff2 dosyaları base64 olarak gömülür)."""
    parcalar = []
    for aile, agirlik in _FONTS:
        slug = aile.lower()
        for alt, aralik in (("latin", _LATIN), ("latin-ext", _LATIN_EXT)):
            yol = ASSETS / "fonts" / f"{slug}-{alt}-{agirlik}-normal.woff2"
            if not yol.exists():
                continue
            b64 = base64.b64encode(yol.read_bytes()).decode("ascii")
            parcalar.append(
                f"@font-face{{font-family:'{aile}';font-style:normal;font-weight:{agirlik};font-display:swap;"
                f"src:url(data:font/woff2;base64,{b64}) format('woff2');unicode-range:{aralik};}}"
            )
    return "\n".join(parcalar)
