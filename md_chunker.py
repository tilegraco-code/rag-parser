"""Chunking de Markdown / texto plano sin Docling.

Por qué: el backend de Markdown de Docling 2.15 pierde texto. En un ítem de lista con formato
(`- **Precio:** $50.000`) se queda solo con el primer pedazo en negrita y guarda la repr del nodo
(`[<RawText children='Precio:'>]`): el valor desaparece. Y el chunker deja los títulos
(`### Bota Walker`) fuera de `chunk.text`. Un catálogo en .md quedaba con 551 fragmentos sin un
solo nombre de producto ni precio.

Acá se corta por títulos: cada sección queda entera en un fragmento, precedida por su ruta de
títulos ("Ortopedia técnica > Botas > Bota Walker"), así un producto (nombre, precio, talle,
link) se encuentra junto. Las secciones largas se parten por párrafos/líneas sin cortar una línea
al medio, y si es una tabla, cada pedazo repite el encabezado.
"""
from __future__ import annotations

import re

MAX_CHARS = 1800  # ~450 tokens: del orden de los chunks de Docling (512 tokens)

_HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s{0,3}(```|~~~)")
_LINK = re.compile(r"!?\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def clean_inline(text: str) -> str:
    """Saca el formato que no aporta a la búsqueda (negritas, itálicas) y deja los links legibles."""
    text = _LINK.sub(lambda m: f"{m.group(1)} ({m.group(2)})" if m.group(1) else m.group(2), text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"\1", text)
    return text


def _sections(text: str) -> list[tuple[list[str], list[str]]]:
    """[(ruta de títulos, líneas del cuerpo)] en orden. Los # dentro de bloques de código no son títulos."""
    out: list[tuple[list[str], list[str]]] = []
    path: list[tuple[int, str]] = []
    body: list[str] = []
    in_code = False

    def flush():
        if any(ln.strip() for ln in body):
            out.append(([t for _, t in path], list(body)))
        body.clear()

    for line in text.splitlines():
        if _FENCE.match(line):
            in_code = not in_code
            body.append(line)
            continue
        m = None if in_code else _HEADING.match(line)
        if m:
            flush()
            level, title = len(m.group(1)), clean_inline(m.group(2)).strip()
            path = [(lv, t) for lv, t in path if lv < level] + [(level, title)]
            continue
        body.append(line)
    flush()
    return out


def _blocks(lines: list[str]) -> list[list[str]]:
    """Agrupa en bloques: párrafos/listas separados por línea en blanco; una tabla es un bloque."""
    blocks: list[list[str]] = []
    cur: list[str] = []
    for ln in lines:
        if not ln.strip():
            if cur:
                blocks.append(cur)
                cur = []
            continue
        cur.append(ln.rstrip())
    if cur:
        blocks.append(cur)
    return blocks


def _is_table(block: list[str]) -> bool:
    return len(block) >= 2 and block[0].lstrip().startswith("|") and re.match(r"^\s*\|?\s*:?-{2,}", block[1]) is not None


def _split_block(block: list[str], room: int) -> list[str]:
    """Un bloque más largo que `room`: por líneas enteras (una tabla repite su encabezado)."""
    header: list[str] = []
    rows = block
    if _is_table(block):
        header, rows = block[:2], block[2:]
    pieces, cur = [], list(header)
    for ln in rows:
        size = sum(len(x) + 1 for x in cur) + len(ln)
        if size > room and len(cur) > len(header):
            pieces.append("\n".join(cur))
            cur = list(header)
        if len(ln) > room:  # una sola línea gigante: se corta por caracteres
            for i in range(0, len(ln), room):
                pieces.append("\n".join([*header, ln[i:i + room]]))
            continue
        cur.append(ln)
    if len(cur) > len(header):
        pieces.append("\n".join(cur))
    return pieces


def chunk_markdown(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Fragmentos listos para embeber: cada uno lleva su ruta de títulos adelante."""
    chunks: list[str] = []
    for path, lines in _sections(text or ""):
        prefix = " > ".join(p for p in path if p)
        room = max(200, max_chars - len(prefix) - 1)
        blocks = ["\n".join(clean_inline(ln) for ln in b) for b in _blocks(lines)]
        parts: list[str] = []
        cur = ""
        for b in blocks:
            if len(b) > room:
                if cur:
                    parts.append(cur)
                    cur = ""
                parts.extend(_split_block(b.split("\n"), room))
                continue
            if cur and len(cur) + 2 + len(b) > room:
                parts.append(cur)
                cur = b
            else:
                cur = f"{cur}\n\n{b}" if cur else b
        if cur:
            parts.append(cur)
        chunks.extend(f"{prefix}\n{p}" if prefix else p for p in parts if p.strip())
    return chunks
