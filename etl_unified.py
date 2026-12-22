# -*- coding: utf-8 -*-
"""
ETL: toma el par de Excel más reciente de datos_descargados/ y genera en output/:

  telefonia.json                  datos compactos que lee el dashboard
  telefonia_ecuador.xlsx          libro con indicadores en fórmulas (ver excel_export.py)
  lineas_por_servicio_long.csv    desde jul 2014 (inicio del desglose en 4 servicios)
  lineas_por_modalidad_long.csv   desde dic 2008, con sumas de control
  lineas_por_modalidad_fact.csv   igual, sin sumas de control
  densidad.csv                    líneas, población y densidad desde dic 2008
  validaciones.csv / validaciones_modalidad.csv   totales declarados vs. sumas
"""
from __future__ import annotations

import json
import re
import warnings
from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

import excel_export
from descargar_data import DOWNLOAD_DIR, MESES, pares_completos

OUTPUT_DIR = Path(__file__).resolve().parent / "output"
INICIO = date(2008, 12, 1)
INICIO_SERVICIOS = date(2014, 7, 1)
EMPRESAS = ["CONECEL S.A.", "OTECEL S.A.", "CNT EP"]
SERVICIOS = ["TELEFONIA", "TELEFONIA E INTERNET", "INTERNET", "DATOS"]
MODALIDADES = ["PREPAGO", "POSPAGO", "TTUP"]


def _mes_siguiente(d: date) -> date:
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def _leer_etiqueta(raw) -> date | None:
    """'Ago2026' / 'Ene 2009' -> fecha. ARCOTEL rotula diciembre solo con el año ('2025')."""
    if hasattr(raw, "year"):
        return date(raw.year, raw.month, 1)
    s = str(raw).strip()
    if re.fullmatch(r"\d{4}", s):
        return date(int(s), 12, 1)
    m = re.match(r"([A-Za-z]{3})[a-z]*\W*(\d{4})$", s)
    if m and m[1].lower() in MESES:
        return date(int(m[2]), MESES[m[1].lower()], 1)
    return None


def _num(v) -> float:
    return float(v) if isinstance(v, (int, float)) else 0.0


def leer_hoja(path: Path, hoja: str, fila_enc: int, categorias: list[str]) -> pd.DataFrame:
    """Lee la tabla de una hoja. Columnas: date, (empresa, categoría)..., (empresa, TOTAL_EMPRESA),
    más TOTAL_MERCADO y las dos columnas que siguen (población y densidad en el archivo 1.1.1)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = load_workbook(path, data_only=True)[hoja]

    # Si ARCOTEL mueve columnas, es preferible fallar a publicar cifras cruzadas.
    enc = [str(c.value or "").strip() for c in ws[fila_enc][:17]]
    n = len(categorias)
    for i, empresa in enumerate(EMPRESAS):
        ini = 1 + i * (n + 1)
        esperado = categorias + [empresa.split()[0]]
        if enc[ini:ini + n + 1] != esperado:
            raise ValueError(f"{path.name}: encabezados inesperados {enc[ini:ini + n + 1]}, se esperaba {esperado}")

    filas, esperada = [], INICIO
    for r in ws.iter_rows(min_row=fila_enc + 1, max_col=19, values_only=True):
        if r[0] is None or str(r[0]).strip().lower().startswith("nota"):
            break
        fecha = _leer_etiqueta(r[0])
        if fecha != esperada:
            raise ValueError(f"{path.name}: etiqueta '{r[0]}' donde se esperaba {esperada:%Y-%m}")
        if not _num(r[16]):
            raise ValueError(f"{path.name}: {esperada:%Y-%m} no tiene total de mercado")
        fila = {"date": fecha, "TOTAL_MERCADO": _num(r[16]), "extra1": _num(r[17]), "extra2": _num(r[18])}
        for i, empresa in enumerate(EMPRESAS):
            ini = 1 + i * (n + 1)
            for j, cat in enumerate(categorias + ["TOTAL_EMPRESA"]):
                fila[(empresa, cat)] = _num(r[ini + j])
        filas.append(fila)
        esperada = _mes_siguiente(esperada)
    return pd.DataFrame(filas)


def a_formato_largo(df: pd.DataFrame, categorias: list[str], fuente: str, check: str) -> pd.DataFrame:
    out = []
    for f in df.to_dict("records"):
        def add(empresa, cat, valor):
            out.append({"date": f["date"], "company": empresa, "category": cat, "value": valor, "source": fuente})
        for e in EMPRESAS:
            for c in categorias:
                add(e, c, f[(e, c)])
            add(e, "TOTAL_EMPRESA", f[(e, "TOTAL_EMPRESA")])
            add(e, check, sum(f[(e, c)] for c in categorias))
        add("TOTAL_MERCADO", "TOTAL_MERCADO", f["TOTAL_MERCADO"])
        add("TOTAL_MERCADO", "CHECK_SUM_TOTALES_EMPRESA", sum(f[(e, "TOTAL_EMPRESA")] for e in EMPRESAS))
    return pd.DataFrame(out)


def validar(df: pd.DataFrame, categorias: list[str]) -> pd.DataFrame:
    out = []
    for f in df.to_dict("records"):
        for e in EMPRESAS:
            out.append((f["date"], e, f[(e, "TOTAL_EMPRESA")], sum(f[(e, c)] for c in categorias)))
        out.append((f["date"], "TOTAL_MERCADO", f["TOTAL_MERCADO"], sum(f[(e, "TOTAL_EMPRESA")] for e in EMPRESAS)))
    v = pd.DataFrame(out, columns=["date", "company", "declarado", "suma"])
    v["diferencia"] = (v["declarado"] - v["suma"]).round(2)
    return v


def main() -> None:
    pares = pares_completos({p.name: p for p in DOWNLOAD_DIR.glob("*.xlsx")})
    if not pares:
        raise FileNotFoundError(f"No hay un par completo de archivos en {DOWNLOAD_DIR}")
    corte = max(pares)
    print(f"Procesando corte {corte[0]}-{corte[1]:02d}")

    serv = leer_hoja(pares[corte]["servicio"], "Líneas por servicio", 11, SERVICIOS)
    mod = leer_hoja(pares[corte]["modalidad"], "Lineas por modalidad", 12, MODALIDADES)
    for nombre, df in (("servicio", serv), ("modalidad", mod)):
        ultima = df["date"].iloc[-1]
        if (ultima.year, ultima.month) != corte:
            raise ValueError(f"El archivo de {nombre} termina en {ultima:%Y-%m}, no en el mes de su nombre")

    OUTPUT_DIR.mkdir(exist_ok=True)

    def guardar(df, nombre):
        df.to_csv(OUTPUT_DIR / nombre, index=False, encoding="utf-8-sig", lineterminator="\n")
        print(f"  {nombre}: {len(df)} filas")

    serv_4 = serv[serv["date"] >= INICIO_SERVICIOS]
    guardar(a_formato_largo(serv_4, SERVICIOS, "servicios", "CHECK_SUM_SERVICIOS"), "lineas_por_servicio_long.csv")
    largo = a_formato_largo(mod, MODALIDADES, "modalidad", "CHECK_SUM_MODALIDADES")
    guardar(largo, "lineas_por_modalidad_long.csv")
    guardar(largo[~largo["category"].str.startswith("CHECK_")], "lineas_por_modalidad_fact.csv")
    guardar(pd.DataFrame({"date": serv["date"], "lineas": serv["TOTAL_MERCADO"], "poblacion": serv["extra1"],
                          "densidad": serv["extra2"]}), "densidad.csv")

    for df, cats, nombre in ((serv, SERVICIOS, "validaciones.csv"), (mod, MODALIDADES, "validaciones_modalidad.csv")):
        v = validar(df, cats)
        guardar(v, nombre)
        malas = v[v["diferencia"].abs() > 1]
        if len(malas):
            print(f"  AVISO: sumas que no cuadran en {nombre}:\n{malas.to_string(index=False)}")
    cruce = (serv["TOTAL_MERCADO"] - mod["TOTAL_MERCADO"]).abs()
    for d, x in zip(serv["date"][cruce > 1], cruce[cruce > 1]):
        print(f"  AVISO: {d:%Y-%m}, el total difiere en {x:.0f} líneas entre 1.1.1 y 1.1.2")

    def lista(s, desde=None):
        return [None if desde and d < desde else round(v) for d, v in zip(serv["date"], s)]

    datos = {
        "meses": [f"{d:%Y-%m}" for d in serv["date"]],
        "poblacion": lista(serv["extra1"]),
        "total": lista(serv["TOTAL_MERCADO"]),
        "operadores": {
            e.split()[0]: {
                "total": lista(serv[(e, "TOTAL_EMPRESA")]),
                "modalidad": {c: lista(mod[(e, c)]) for c in MODALIDADES},
                "servicio": {c: lista(serv[(e, c)], INICIO_SERVICIOS) for c in SERVICIOS},
            } for e in EMPRESAS
        },
    }
    (OUTPUT_DIR / "telefonia.json").write_text(json.dumps(datos, separators=(",", ":")), encoding="utf-8")
    excel_export.exportar(datos, OUTPUT_DIR / "telefonia_ecuador.xlsx")
    print("ETL terminado.")


if __name__ == "__main__":
    main()
