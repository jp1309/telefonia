# Telefonía móvil en Ecuador

Dashboard de líneas activas del Servicio Móvil Avanzado por operador (CONECEL, OTECEL, CNT), modalidad y tipo de servicio, con datos mensuales de ARCOTEL desde diciembre de 2008.

**[Ver el dashboard](https://jp1309.github.io/telefonia/)**

## Qué incluye

- Explorador con filtros de desglose, operador, medida (líneas, participación, variación anual) y periodo.
- Cambio mensual por operador, prepago y pospago, composición por servicio, densidad e índice de concentración (IHH).
- Tabla de datos en cada gráfico, modo claro y oscuro automático, navegación con teclado.
- Descarga en CSV y en Excel con fórmulas explícitas.

## Uso local

```bash
pip install -r requirements.txt
python update_pipeline.py                  # descarga de ARCOTEL + ETL
python update_pipeline.py --sin-descarga   # solo ETL, con los Excel ya descargados
python -m http.server 8080                 # abrir http://localhost:8080
```

## Cómo funciona

| Archivo | Función |
|---|---|
| `descargar_data.py` | Descarga el par más reciente de Excel (1.1.1 y 1.1.2) y verifica que no estén dañados |
| `etl_unified.py` | Valida encabezados, fechas y sumas, y genera los archivos de `output/` |
| `excel_export.py` | Crea `output/telefonia_ecuador.xlsx` con indicadores en fórmulas |
| `index.html`, `style.css`, `app.js` | Interfaz estática, sin librerías de JavaScript |

GitHub Actions ejecuta el proceso los días 20 y 27 de cada mes. Si ARCOTEL cambia el formato o la descarga falla, la ejecución termina en error en lugar de dejar el sitio desactualizado sin aviso.

## Archivos que ya no se usan

`etl_process.py`, `convert_to_js.py`, `data_static.js`, los dos Excel de octubre de 2025 en la raíz y `datos_descargados/1.1.3-Lineas-activas-por-tecnologia_Abr-2023.xlsx` (descarga truncada, no abre).

Fuente: [ARCOTEL, líneas activas](https://www.arcotel.gob.ec/lineas-activas/).
