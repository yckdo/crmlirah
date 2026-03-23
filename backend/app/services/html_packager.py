"""
html_packager.py
----------------
Transforme un fichier HTML "seul" en document HTML "dossier" :

Sortie dans PRIVATE_DOCS_PATH/<slug>/ :
- index.html   (réécrit)
- styles.css   (CSS extrait des <style>)
- app.js       (JS extrait des <script> inline sans src)

But :
- compatibilité navigateur/mobile
- éviter les pages blanches dues aux scripts/styles inline
- permettre un HTML servi comme un dossier avec assets relatifs
"""

from __future__ import annotations

from pathlib import Path
from bs4 import BeautifulSoup


def package_single_html_to_folder(content: bytes, output_dir: Path) -> None:
    """
    Convertit un HTML brut en dossier (index.html + styles.css + app.js).

    Règles :
    - On extrait :
        - <style> inline -> styles.css
        - <script> inline sans src -> app.js
    - On conserve :
        - <script src="...">
        - scripts JSON (application/ld+json, application/json)
    """

    # 1) S'assurer que le dossier existe
    output_dir.mkdir(parents=True, exist_ok=True)

    # 2) Decoder le HTML
    html_text = content.decode("utf-8", errors="replace")

    # 3) Parser le HTML
    soup = BeautifulSoup(html_text, "html.parser")

    # 4) Extraire CSS
    css_chunks: list[str] = []
    for style_tag in soup.find_all("style"):
        css = (style_tag.get_text() or "").strip()
        if css:
            css_chunks.append(css)
        style_tag.decompose()

    # 5) Extraire JS inline (sans src)
    js_chunks: list[str] = []
    for script_tag in soup.find_all("script"):
        if script_tag.get("src"):
            continue

        script_type = (script_tag.get("type") or "").strip().lower()
        if script_type in {"application/ld+json", "application/json"}:
            continue

        js = (script_tag.get_text() or "").strip()
        if js:
            js_chunks.append(js)

        script_tag.decompose()

    # 6) Écrire styles.css si besoin
    if css_chunks:
        (output_dir / "styles.css").write_text(
            "\n\n/* ---- extracted ---- */\n\n".join(css_chunks),
            encoding="utf-8",
        )

    # 7) Écrire app.js si besoin
    if js_chunks:
        (output_dir / "app.js").write_text(
            "\n\n// ---- extracted ----\n\n".join(js_chunks),
            encoding="utf-8",
        )

    # 8) S'assurer d'avoir <head> et <body>
    if soup.head is None:
        head_tag = soup.new_tag("head")
        if soup.html:
            soup.html.insert(0, head_tag)
        else:
            soup.insert(0, head_tag)
    else:
        head_tag = soup.head

    if soup.body is None:
        body_tag = soup.new_tag("body")
        if soup.html:
            soup.html.append(body_tag)
        else:
            soup.append(body_tag)
    else:
        body_tag = soup.body

    # 9) Injecter liens vers assets
    if css_chunks:
        link_tag = soup.new_tag("link", rel="stylesheet", href="styles.css")
        head_tag.append(link_tag)

    if js_chunks:
        script_src_tag = soup.new_tag("script", src="app.js")
        body_tag.append(script_src_tag)

    # 10) Écrire index.html final
    (output_dir / "index.html").write_text(str(soup), encoding="utf-8")