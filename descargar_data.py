# -*- coding: utf-8 -*-
"""Descarga de ARCOTEL el juego más reciente de Excel: 1.1.1 servicio, 1.1.2 modalidad y 1.1.3 tecnología
(mensuales), y 3.1.1 cuentas de internet (trimestral)."""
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
INTERNET_URL = "https://www.arcotel.gob.ec/abonados-y-usuarios/"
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


def archivos_internet(nombres: dict[str, str]) -> dict[tuple[int, int], str]:
    """Archivos 3.1.1 por fecha de corte (también aparecen como '3-1-1')."""
    return {f: u for n, u in nombres.items() if n.replace("-", ".").startswith("3.1.1") and (f := fecha_desde_nombre(n))}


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


def _enlaces_excel(pagina: str) -> dict[str, str]:
    print(f"Consultando {pagina}")
    soup = BeautifulSoup(_get(pagina), "html.parser")
    enlaces = {}
    for a in soup.find_all("a", href=True):
        url = urljoin(pagina, a["href"])
        nombre = Path(unquote(url)).name
        if nombre.lower().endswith(".xlsx"):
            enlaces.setdefault(nombre, url)
    return enlaces


def _guardar(url: str) -> Path:
    contenido = _get(url)
    # Un .xlsx es un zip: así se detectan descargas truncadas antes de guardar.
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        if z.testzip() is not None:
            raise RuntimeError(f"Archivo dañado: {url}")
    DOWNLOAD_DIR.mkdir(exist_ok=True)
    destino = DOWNLOAD_DIR / Path(unquote(url)).name
    destino.write_bytes(contenido)
    print(f"  OK {destino.name} ({len(contenido) / 1024:.0f} KB)")
    return destino


def descargar_archivos_recientes() -> tuple[int, int]:
    juegos = juegos_completos(_enlaces_excel(BASE_URL))
    if not juegos:
        raise RuntimeError("ARCOTEL no muestra ningún mes con los tres archivos (1.1.1, 1.1.2 y 1.1.3).")
    fecha = max(juegos)
    print(f"Mes más reciente con los tres archivos: {fecha[0]}-{fecha[1]:02d}")

    for url in juegos[fecha].values():
        _guardar(url)

    internet = archivos_internet(_enlaces_excel(INTERNET_URL))
    if not internet:
        raise RuntimeError("ARCOTEL no muestra archivos 3.1.1 de cuentas de internet.")
    corte = max(internet)
    nuevo = _guardar(internet[corte])
    # ARCOTEL reemplaza un trimestre con otro nombre (_v2, _F): se conserva solo la versión vigente
    for viejo in DOWNLOAD_DIR.glob("3*.xlsx"):
        if viejo != nuevo and fecha_desde_nombre(viejo.name) == corte:
            viejo.unlink()
    return fecha


if __name__ == "__main__":
    descargar_archivos_recientes()
