# -*- coding: utf-8 -*-
"""Genera telefonia_ecuador.xlsx: las hojas Datos, Servicios y Tecnología tienen los insumos;
Indicadores y Resumen son fórmulas.
Cada fórmula se escribe con su resultado para que también se vea en visores que no recalculan."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import xlsxwriter

OPS = ["CONECEL", "OTECEL", "CNT"]
COLORES = {"CONECEL": "#D63A3A", "OTECEL": "#1380A1", "CNT": "#C98A00"}
F0 = 4  # primera fila de datos (base 0) en Datos e Indicadores


def exportar(d: dict, net: dict, ruta: Path) -> None:
    fechas = [datetime.strptime(m, "%Y-%m") for m in d["meses"]]
    n = len(fechas)
    wb = xlsxwriter.Workbook(str(ruta))
    wb.set_properties({"title": "Telefonía móvil en Ecuador", "created": fechas[-1]})
    f = lambda **k: wb.add_format({"font_name": "Calibri", "font_size": 11, **k})
    tit, sub = f(bold=True, font_size=16), f(font_color="#666666")
    enc = f(bold=True, bottom=1, text_wrap=True, valign="bottom", align="right")
    enc_i = f(bold=True, bottom=1, valign="bottom")
    mes = f(num_format="mmm yyyy", align="left")
    dato = f(num_format="#,##0", font_color="#0000FF")
    ent, pct, dec = f(num_format="#,##0"), f(num_format="0.0%"), f(num_format="#,##0.0")
    txt = f()

    res, ind, dat, ser, tec = (wb.add_worksheet(x) for x in ("Resumen", "Indicadores", "Datos", "Servicios", "Tecnologia"))
    for ws in (res, ind, dat, ser, tec):
        ws.hide_gridlines(2)

    # Datos -------------------------------------------------------------
    dat.write(0, 0, "Líneas activas y población", tit)
    dat.write(1, 0, "Fuente: ARCOTEL, archivos 1.1.1 y 1.1.2. Insumos en azul.", sub)
    cols = [(f"{o} {c}", d["operadores"][o]["total"] if c == "total" else d["operadores"][o]["modalidad"][c.upper()])
            for o in OPS for c in ("total", "prepago", "pospago", "TTUP")] + [("Población", d["poblacion"])]
    dat.write(F0 - 1, 0, "Mes", enc_i)
    for j, (nombre, vals) in enumerate(cols, 1):
        dat.write(F0 - 1, j, nombre, enc)
        dat.write_column(F0, j, vals, dato)
    dat.write_column(F0, 0, fechas, mes)
    dat.set_column(0, 0, 11)
    dat.set_column(1, len(cols), 13)
    dat.freeze_panes(F0, 1)

    # Servicios y tecnología ---------------------------------------------
    for ws, clave, titulo, fuente in (
            (ser, "servicio", "Líneas por tipo de servicio", "ARCOTEL, archivo 1.1.1. Desglose en cuatro servicios desde julio de 2014."),
            (tec, "tecnologia", "Líneas por tecnología", "ARCOTEL, archivo 1.1.3. CONECEL no separa HSPA+ de UMTS desde 2024.")):
        ws.write(0, 0, titulo, tit)
        ws.write(1, 0, "Fuente: " + fuente, sub)
        ws.write(F0 - 1, 0, "Mes", enc_i)
        ws.write_column(F0, 0, fechas, mes)
        j = 1
        for o in OPS:
            for cat, vals in d["operadores"][o][clave].items():
                ws.write(F0 - 1, j, f"{o} {cat}", enc)
                ws.write_column(F0, j, vals, dato)
                j += 1
        ws.set_column(0, 0, 11)
        ws.set_column(1, j - 1, 13)
        ws.freeze_panes(F0, 1)

    # Indicadores -------------------------------------------------------
    tot = {o: d["operadores"][o]["total"] for o in OPS}
    pre = [sum(d["operadores"][o]["modalidad"]["PREPAGO"][i] for o in OPS) for i in range(n)]
    modt = [sum(d["operadores"][o]["modalidad"][c][i] for o in OPS for c in ("PREPAGO", "POSPAGO", "TTUP")) for i in range(n)]
    T = [sum(tot[o][i] for o in OPS) for i in range(n)]
    ind.write(0, 0, "Indicadores mensuales del mercado móvil", tit)
    ind.write(1, 0, "Todas las columnas son fórmulas sobre las hojas de insumos. IHH: suma de participaciones al cuadrado, escala 0 a 10.000.", sub)
    for j, h in enumerate(["Mes", "Total de líneas", "Var. mensual", "Var. anual", "Líneas por 100 hab.", "Part. CONECEL",
                           "Part. OTECEL", "Part. CNT", "IHH", "% prepago", "% LTE (4G)", "% 5G"]):
        ind.write(F0 - 1, j, h, enc if j else enc_i)
    for i in range(n):
        r, x = F0 + i, F0 + i + 1
        w = lambda c, form, fmt, v: ind.write_formula(r, c, form, fmt, v)
        w(0, f"=Datos!A{x}", mes, (fechas[i] - datetime(1899, 12, 30)).days)
        w(1, f"=Datos!B{x}+Datos!F{x}+Datos!J{x}", ent, T[i])
        if i >= 1:
            w(2, f"=B{x}/B{x - 1}-1", pct, T[i] / T[i - 1] - 1)
        if i >= 12:
            w(3, f"=B{x}/B{x - 12}-1", pct, T[i] / T[i - 12] - 1)
        w(4, f"=B{x}/Datos!N{x}*100", dec, T[i] / d["poblacion"][i] * 100)
        for j, (o, c) in enumerate(zip(OPS, "BFJ")):
            w(5 + j, f"=Datos!{c}{x}/B{x}", pct, tot[o][i] / T[i])
        w(8, f"=SUMSQ(F{x}:H{x})*10000", ent, sum((tot[o][i] / T[i]) ** 2 for o in OPS) * 1e4)
        w(9, f"=(Datos!C{x}+Datos!G{x}+Datos!K{x})/(SUM(Datos!C{x}:E{x})+SUM(Datos!G{x}:I{x})+SUM(Datos!K{x}:M{x}))",
          pct, pre[i] / modt[i])
        for c, t, cols_t in ((10, "LTE", "FLR"), (11, "5G", "GMS")):
            w(c, "=(" + "+".join(f"Tecnologia!{k}{x}" for k in cols_t) + f")/SUM(Tecnologia!B{x}:S{x})", pct,
              sum(d["operadores"][o]["tecnologia"][t][i] for o in OPS)
              / sum(v[i] for o in OPS for v in d["operadores"][o]["tecnologia"].values()))
    ind.set_column(0, 11, 13)
    ind.freeze_panes(F0, 1)

    # Internet ----------------------------------------------------------
    hi, hp, hv = (wb.add_worksheet(x) for x in ("Internet", "Internet provincias", "Internet proveedores"))
    for ws in (hi, hp, hv):
        ws.hide_gridlines(2)
    hi.write(0, 0, "Cuentas de internet fijo y móvil", tit)
    hi.write(1, 0, "Fuente: ARCOTEL, archivos 3.1.1 y 1.1.1. Insumos en azul, el resto son fórmulas.", sub)
    for j, h in enumerate(["Trimestre", "Fijo", "Móvil", "Banda ancha fijo", "Población", "Total", "Fijo por 100 hab.",
                           "Móvil por 100 hab.", "Var. anual fijo", "% banda ancha"]):
        hi.write(F0 - 1, j, h, enc if j else enc_i)
    filas = [i for i, v in enumerate(net["fijo"]) if v is not None]
    pos = {net["trimestres"][i]: F0 + k + 1 for k, i in enumerate(filas)}
    for k, i in enumerate(filas):
        r, x, t = F0 + k, F0 + k + 1, net["trimestres"][i]
        fi, mo, ba, po = (net[c][i] for c in ("fijo", "movil", "banda_ancha", "poblacion"))
        hi.write_datetime(r, 0, datetime.strptime(t, "%Y-%m"), mes)
        for j, v in enumerate((fi, mo, ba, po), 1):
            if v is not None:
                hi.write(r, j, v, dato)
        hi.write_formula(r, 5, f"=B{x}+C{x}", ent, fi + mo)
        hi.write_formula(r, 6, f"=B{x}/E{x}*100", dec, fi / po * 100)
        hi.write_formula(r, 7, f"=C{x}/E{x}*100", dec, mo / po * 100)
        previo = f"{int(t[:4]) - 1}{t[4:]}"
        if previo in pos:
            hi.write_formula(r, 8, f"=B{x}/B{pos[previo]}-1", pct, fi / net["fijo"][net["trimestres"].index(previo)] - 1)
        if ba is not None:
            hi.write_formula(r, 9, f"=D{x}/B{x}", pct, ba / fi)
    hi.set_column(0, 9, 13)
    hi.freeze_panes(F0, 1)
    for ws, titulo, etiqueta, datos in (
            (hp, "Internet fijo por provincia", "Provincia", [(n, v) for _, n, v in net["provincias"]]),
            (hv, "Internet fijo por proveedor", "Proveedor", net["proveedores"])):
        ws.write(0, 0, f"{titulo}, {net['trimestres'][-1]}", tit)
        ws.write(1, 0, "Fuente: ARCOTEL, archivo 3.1.1. Insumos en azul.", sub)
        for j, h in enumerate((etiqueta, "Cuentas", "Participación")):
            ws.write(F0 - 1, j, h, enc if j else enc_i)
        m, suma = F0 + len(datos), sum(v for _, v in datos)
        for k, (nombre, v) in enumerate(datos):
            ws.write(F0 + k, 0, nombre, txt)
            ws.write(F0 + k, 1, v, dato)
            ws.write_formula(F0 + k, 2, f"=B{F0 + k + 1}/B${m + 1}", pct, v / suma)
        ws.write(m, 0, "Total", f(bold=True, top=1))
        ws.write_formula(m, 1, f"=SUM(B{F0 + 1}:B{m})", f(num_format="#,##0", bold=True, top=1), suma)
        ws.write_formula(m, 2, f"=SUM(C{F0 + 1}:C{m})", f(num_format="0.0%", bold=True, top=1), 1)
        ws.set_column(0, 0, 44)
        ws.set_column(1, 2, 14)

    # Resumen -----------------------------------------------------------
    fin = F0 + n
    res.write(0, 0, "Telefonía móvil en Ecuador", tit)
    res.write(1, 0, "Cambie el mes en B4 (primer día del mes) para recalcular el resumen.", sub)
    res.write(3, 0, "Mes de análisis", txt)
    res.write_datetime(3, 1, fechas[-1], f(num_format="mmm yyyy", font_color="#0000FF", bg_color="#FFF7DB"))
    res.data_validation(3, 1, 3, 1, {"validate": "list", "source": f"=Datos!$A${F0 + 13}:$A${fin}"})
    res.write(4, 0, "Fila en Datos", txt)
    res.write_formula(4, 1, f"=MATCH(B4,Datos!A{F0 + 1}:A{fin},0)", ent, n)
    for j, h in enumerate(["Líneas activas", "Mes elegido", "Un año antes", "Cambio", "Cambio %", "Participación"]):
        res.write(6, j, h, enc if j else enc_i)
    for k, (o, c) in enumerate(zip(OPS, "BFJ")):
        r, x = 7 + k, 8 + k
        a, b = tot[o][-1], tot[o][-13]
        rng = f"Datos!{c}${F0 + 1}:{c}${fin}"
        res.write(r, 0, o, txt)
        res.write_formula(r, 1, f"=INDEX({rng},$B$5)", ent, a)
        res.write_formula(r, 2, f"=INDEX({rng},$B$5-12)", ent, b)
        res.write_formula(r, 3, f"=B{x}-C{x}", ent, a - b)
        res.write_formula(r, 4, f"=B{x}/C{x}-1", pct, a / b - 1)
        res.write_formula(r, 5, f"=B{x}/B$11", pct, a / T[-1])
    b_ent, b_pct = f(num_format="#,##0", bold=True, top=1), f(num_format="0.0%", bold=True, top=1)
    res.write(10, 0, "Total", f(bold=True, top=1))
    res.write_formula(10, 1, "=SUM(B8:B10)", b_ent, T[-1])
    res.write_formula(10, 2, "=SUM(C8:C10)", b_ent, T[-13])
    res.write_formula(10, 3, "=B11-C11", b_ent, T[-1] - T[-13])
    res.write_formula(10, 4, "=B11/C11-1", b_pct, T[-1] / T[-13] - 1)
    res.write_formula(10, 5, "=SUM(F8:F10)", b_pct, 1)
    res.set_column(0, 0, 18)
    res.set_column(1, 5, 14)

    def grafico(titulo, series, fmt, celda):
        ch = wb.add_chart({"type": "line"})
        for nombre, hoja, col, color in series:
            ch.add_series({"name": nombre, "categories": [hoja, F0, 0, fin - 1, 0],
                           "values": [hoja, F0, col, fin - 1, col], "line": {"color": color, "width": 2}})
        ch.set_title({"name": titulo, "overlay": False, "name_font": {"size": 12, "bold": True}})
        ch.set_x_axis({"date_axis": True, "num_format": "yyyy", "major_unit": 2, "major_unit_type": "years"})
        ch.set_y_axis({"num_format": fmt, "min": 0, "major_gridlines": {"visible": True, "line": {"color": "#E0E0E0"}},
                       "line": {"none": True}})
        ch.set_legend({"position": "top"} if len(series) > 1 else {"none": True})
        ch.set_size({"width": 620, "height": 320})
        res.insert_chart(celda, ch)

    grafico("Líneas activas por operador (millones)",
            [(o, "Datos", c, COLORES[o]) for o, c in zip(OPS, (1, 5, 9))], '0,,', "A14")
    grafico("Líneas activas por cada 100 habitantes", [("Densidad", "Indicadores", 4, "#1380A1")], "0", "H14")
    grafico("Porcentaje de líneas 4G y 5G", [("LTE (4G)", "Indicadores", 10, "#3F8F5F"), ("5G", "Indicadores", 11, "#B0579B")], "0%", "A31")
    wb.close()
