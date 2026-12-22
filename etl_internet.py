# -*- coding: utf-8 -*-
"""ETL del archivo trimestral 3.1.1 (cuentas de internet fijo y móvil).

El internet móvil se toma del archivo mensual 1.1.1 desde sep 2014 (líneas INTERNET más TELEFONIA E
INTERNET, la misma definición). La hoja histórica de 3.1.1 coincide con esa cifra salvo en trimestres
con errores, como sep 2026, donde contradice a su propia hoja por prestador."""
from __future__ import annotations

import json
import re
import unicodedata
import warnings
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

TABLAS = {"fijo": "Internet Fijo por", "movil": "Internet Móvil por", "banda_ancha": "Banda Ancha Fijo por"}
NOMBRES = {"CONECEL": "CONECEL", "CNT EP": "CNT EP", "SETEL S.A.": "SETEL S.A."}  # terminación -> nombre corto


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip().upper()


def _es_num(v) -> bool:
    return isinstance(v, (int, float))


def leer(path: Path) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = load_workbook(path, data_only=True)
    hojas = {ws.title.strip(): ws for ws in wb.worksheets}

    series, pob, actual = {k: {} for k in TABLAS}, {}, None
    for a, b, c, d in hojas["Cuentas100hab"].iter_rows(min_row=10, max_col=4, values_only=True):
        if a == "Año":
            t = re.sub(r"\s+", " ", str(d))
            actual = next((k for k, v in TABLAS.items() if v in t), None)
        elif hasattr(a, "strftime") and _es_num(b):
            pob[f"{a:%Y-%m}"] = c
            if actual:
                series[actual][f"{a:%Y-%m}"] = b

    def mensual(nombre):
        """Filas con número correlativo: (nombre, valores de los tres meses del trimestre)."""
        ws = hojas[nombre]
        meses = [f"{c.value:%Y-%m}" for c in ws[10][2:5]]
        filas = [(str(r[1]).strip(), list(r[2:5])) for r in ws.iter_rows(min_row=11, max_col=5, values_only=True)
                 if _es_num(r[0]) or str(r[0]).strip().isdigit()]
        total = next(r for r in ws.iter_rows(min_row=11, max_col=5, values_only=True)
                     if str(r[0] or r[1] or "").strip().startswith("TOTAL"))
        total = [x for x in total if _es_num(x)][:3]
        return meses, filas, total

    meses, provs, total = mensual("D Provincia")
    _, prest, total_p = mensual("D Prestador")
    parroquias = [r for r in hojas["Pro_Cant_Parr"].iter_rows(min_row=2, max_col=4, values_only=True) if r[0]]

    fin = max(series["fijo"])
    esperado = series["fijo"][fin]
    sumas = {"provincia": sum(v[2] or 0 for _, v in provs), "prestador": sum(v[2] or 0 for _, v in prest),
             "parroquia": sum(r[3] or 0 for r in parroquias), "total provincia": total[2], "total prestador": total_p[2]}
    if meses[2] != fin:
        raise ValueError(f"{path.name}: el detalle termina en {meses[2]} y la serie en {fin}")
    for k, v in sumas.items():
        if abs(v - esperado) > 1:
            print(f"  AVISO: internet fijo por {k} suma {v:.0f} y la serie dice {esperado:.0f}")
    return {"series": series, "poblacion": pob, "meses": meses, "provincias": provs, "prestadores": prest,
            "parroquias": parroquias}


def procesar(path: Path, telefonia: dict, salida: Path) -> dict:
    d = leer(path)
    s, fin = d["series"], max(d["series"]["fijo"])
    linea = {m: sum(o["servicio"][k][i] for o in telefonia["operadores"].values() for k in ("TELEFONIA E INTERNET", "INTERNET"))
             for i, m in enumerate(telefonia["meses"]) if m >= "2014-07"}
    for m, v in s["movil"].items():
        if m in linea:
            if abs(v - linea[m]) > 1000:
                print(f"  AVISO: {m}, internet móvil {v:.0f} en 3.1.1 y {linea[m]} en 1.1.1; se usa 1.1.1")
            s["movil"][m] = linea[m]

    # Eje trimestral completo: hasta 2015 solo hay dato de diciembre
    trims = [f"{q.year}-{q.month:02d}" for q in pd.period_range(min(s["fijo"]), fin, freq="Q").asfreq("M", "end")]
    col = lambda x: [None if x.get(t) is None else round(x[t]) for t in trims]
    datos = {"trimestres": trims, **{k: col(v) for k, v in s.items()}, "poblacion": col(d["poblacion"])}

    prest = sorted(((n, v[2]) for n, v in d["prestadores"] if v[2]), key=lambda x: -x[1])
    corto = lambda n: next((c for k, c in NOMBRES.items() if n.upper().endswith(k)), n)
    datos["proveedores"] = [[corto(n), v] for n, v in prest[:10]] + [["Otros proveedores", sum(v for _, v in prest[10:])]]
    datos["n_proveedores"] = len(prest)
    datos["provincias"] = [[_norm(n), n, v[2]] for n, v in d["provincias"]]
    cant = pd.DataFrame(d["parroquias"], columns=["provincia", "canton", "parroquia", "cuentas"])
    datos["cantones"] = [[_norm(p), c, int(v)] for (p, c), v in cant.groupby(["provincia", "canton"])["cuentas"].sum().items()]

    def guardar(df, nombre):
        df.to_csv(salida / nombre, index=False, encoding="utf-8-sig", lineterminator="\n")
        print(f"  {nombre}: {len(df)} filas")

    guardar(pd.DataFrame({"trimestre": trims, "fijo": datos["fijo"], "movil": datos["movil"], "banda_ancha_fijo": datos["banda_ancha"],
                          "poblacion": datos["poblacion"]}).dropna(subset=["fijo"]).astype({k: "Int64" for k in ("fijo", "movil", "banda_ancha_fijo", "poblacion")}),
            "internet_trimestral.csv")
    guardar(cant, "internet_fijo_parroquias.csv")
    guardar(pd.DataFrame([[n, *v] for n, v in d["prestadores"]], columns=["proveedor", *d["meses"]]), "internet_fijo_proveedores.csv")
    (salida / "internet.json").write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return datos
