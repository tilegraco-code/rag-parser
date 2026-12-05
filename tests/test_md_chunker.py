"""python -m pytest tests (no necesita Docling ni credenciales)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from md_chunker import chunk_markdown, clean_inline  # noqa: E402

CATALOGO = """# Catálogo Ortopedia

Fuente: https://www.ortopediaguerra.com/productos/ · 3 productos
Precios en ARS, precio final de contado.

## Categorías

- Ortopedia técnica (2)
- Movilidad (1)

## Ortopedia técnica

### Bota Walker Corta

- **Marca:** Hollywood
- **Link:** [ver producto](https://www.ortopediaguerra.com/productos/bota-walker-corta/)
- **Precio:** $58.900
- **Talle:** S / M / L
- **Descripción:** Bota inmovilizadora para esguinces.

### Rodillera Elástica

- **Marca:** Ortho
- **Precio:** $12.500
- **Disponibilidad:** sin stock

## Movilidad

### Bastón Canadiense

- **Precio:** *$21.000*
"""


def test_cada_producto_queda_entero_con_su_nombre_y_sus_valores():
    chunks = chunk_markdown(CATALOGO)
    bota = next(c for c in chunks if "Bota Walker Corta" in c)
    assert bota.startswith("Catálogo Ortopedia > Ortopedia técnica > Bota Walker Corta\n")
    for dato in ("Marca: Hollywood", "Precio: $58.900", "Talle: S / M / L", "Bota inmovilizadora",
                 "ver producto (https://www.ortopediaguerra.com/productos/bota-walker-corta/)"):
        assert dato in bota
    assert "Rodillera" not in bota  # un producto por fragmento
    baston = next(c for c in chunks if "Bastón Canadiense" in c)
    assert "Precio: $21.000" in baston
    assert not any("RawText" in c or "**" in c for c in chunks)


def test_texto_antes_de_las_secciones_y_secciones_sin_cuerpo():
    chunks = chunk_markdown(CATALOGO)
    assert chunks[0].startswith("Catálogo Ortopedia\nFuente:")
    assert "Catálogo Ortopedia > Categorías\n- Ortopedia técnica (2)\n- Movilidad (1)" in chunks
    # "## Ortopedia técnica" no tiene cuerpo propio: su nombre va en la ruta de sus productos.
    assert not any(c.strip() == "Catálogo Ortopedia > Ortopedia técnica" for c in chunks)
    assert len(chunks) == 5


def test_seccion_larga_se_parte_sin_cortar_lineas():
    lineas = "\n".join(f"- Producto {i}: precio ${i * 1000}" for i in range(300))
    chunks = chunk_markdown(f"## Lista\n\n{lineas}", max_chars=500)
    assert len(chunks) > 5
    assert all(len(c) <= 520 for c in chunks)
    assert all(c.startswith("Lista\n") for c in chunks)
    juntos = "\n".join(c.split("\n", 1)[1] for c in chunks)
    assert juntos.count("- Producto ") == 300 and "- Producto 299: precio $299000" in juntos


def test_tabla_larga_repite_el_encabezado():
    filas = "\n".join(f"| Item {i} | ${i} |" for i in range(200))
    chunks = chunk_markdown(f"# Precios\n\n| Producto | Precio |\n|---|---|\n{filas}", max_chars=400)
    assert len(chunks) > 3
    assert all("| Producto | Precio |\n|---|---|" in c for c in chunks)
    assert sum(c.count("| Item ") for c in chunks) == 200


def test_numerales_dentro_de_codigo_no_son_titulos():
    md = "# A\n\n```\n# no es título\n```\n\ntexto"
    (chunk,) = chunk_markdown(md)
    assert chunk.startswith("A\n") and "# no es título" in chunk and "texto" in chunk


def test_texto_plano_sin_titulos():
    assert chunk_markdown("Horario: lunes a viernes de 9 a 18.\n\nDirección: Gorriti 4567.") == [
        "Horario: lunes a viernes de 9 a 18.\n\nDirección: Gorriti 4567."]
    assert chunk_markdown("") == [] and chunk_markdown("\n\n  \n") == []


def test_documento_que_genera_el_copiloto():
    md = "# Datos: Responder sobre tarifas\n\nLo que definió el dueño\n\n- Cumpleaños: $50.000.\n- Book: $80.000.\n"
    assert chunk_markdown(md) == ["Datos: Responder sobre tarifas\nLo que definió el dueño\n\n- Cumpleaños: $50.000.\n- Book: $80.000."]


def test_clean_inline():
    assert clean_inline("**Precio:** $10 y __otro__ *it* [link](http://a.b) ![](http://img)") == \
        "Precio: $10 y otro it link (http://a.b) http://img"
    assert clean_inline("2 * 3 * 4 y snake_case_name") == "2 * 3 * 4 y snake_case_name"
