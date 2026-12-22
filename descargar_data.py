# -*- coding: utf-8 -*-
"""Descarga de ARCOTEL el juego más reciente de Excel: 1.1.1 servicio, 1.1.2 modalidad y 1.1.3 tecnología."""
from __future__ import annotations

import io
import re
import time
import zipfile
from pathlib import Path
from urllib.parse import unquote, urljoin

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.arcotel.gob.ec/lineas-activas/"
DOWNLOAD_DIR = Path(__file__).resolve().parent / "datos_descargados"
TIPOS = {"1.1.1": "servicio", "1.1.2": "modalidad", "1.1.3": "tecnologia"}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
}
MESES = {m: i for i, m in enumerate(
    ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"], 1)}


def fecha_desde_nombre(nombre: str) -> tuple[int, int] | None:
    """'..._agosto_2026.xlsx' o '..._Abr-2023.xlsx' -> (2026, 8)."""
    for mes, anio in re.findall(r"([a-zA-Z]+)[_\-\s]+(\d{4})", nombre):
        num = MESES.get(mes.lower()[:3])
        if num:
            return int(anio), num
    return None


def tipo_archivo(nombre: str) -> str | None:
    return TIPOS.get(nombre[:5])


def juegos_completos(nombres: dict[str, str]) -> dict[tuple[int, int], dict[str, str]]:
    """{nombre: ubicación} -> {(año, mes): {tipo: ubicación}}, solo meses con los tres archivos."""
    juegos: dict[tuple[int, int], dict[str, str]] = {}
    for nombre, ubicacion in nombres.items():
        tipo, fecha = tipo_archivo(nombre), fecha_desde_nombre(nombre)
        if tipo and fecha:
            juegos.setdefault(fecha, {})[tipo] = ubicacion
    return {f: j for f, j in juegos.items() if len(j) == len(TIPOS)}


def _get(url: str, intentos: int = 4) -> bytes:
    for i in range(intentos):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            return r.content
        except requests.RequestException as e:
            if i == intentos - 1:
                raise
            print(f"  Reintento {i + 1} tras error: {e}")
            time.sleep(5 * 2 ** i)
    raise RuntimeError("inalcanzable")


def descargar_archivos_recientes() -> tuple[int, int]:
    print(f"Consultando {BASE_URL}")
    soup = BeautifulSoup(_get(BASE_URL), "html.parser")
    enlaces = {}
    for a in soup.find_all("a", href=True):
        url = urljoin(BASE_URL, a["href"])
        nombre = Path(unquote(url)).name
        if nombre.lower().endswith(".xlsx"):
            enlaces[nombre] = url

    juegos = juegos_completos(enlaces)
    if not juegos:
        raise RuntimeError("ARCOTEL no muestra ningún mes con los tres archivos (1.1.1, 1.1.2 y 1.1.3).")
    fecha = max(juegos)
    print(f"Mes más reciente con los tres archivos: {fecha[0]}-{fecha[1]:02d}")

    DOWNLOAD_DIR.mkdir(exist_ok=True)
    for url in juegos[fecha].values():
        contenido = _get(url)
        # Un .xlsx es un zip: así se detectan descargas truncadas antes de guardar.
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            if z.testzip() is not None:
                raise RuntimeError(f"Archivo dañado: {url}")
        destino = DOWNLOAD_DIR / Path(unquote(url)).name
        destino.write_bytes(contenido)
        print(f"  OK {destino.name} ({len(contenido) / 1024:.0f} KB)")
    return fecha


if __name__ == "__main__":
    descargar_archivos_recientes()
