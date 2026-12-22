# -*- coding: utf-8 -*-
"""Actualización completa: descarga + ETL. Cualquier error termina con código distinto de 0,
para que GitHub Actions marque la ejecución como fallida en lugar de ocultarla."""
import sys

import descargar_data
import etl_unified

if __name__ == "__main__":
    if "--sin-descarga" not in sys.argv:
        descargar_data.descargar_archivos_recientes()
    etl_unified.main()
