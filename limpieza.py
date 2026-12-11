from pathlib import Path
import re
import sqlite3

import pandas as pd

#Configuramos las rutas
CARPETA_DATA = Path("data")
RUTA_CSV_CRUDO = CARPETA_DATA / "libros_crudo.csv"
RUTA_CSV_LIMPIO = CARPETA_DATA / "libros_limpio.csv"
RUTA_DB_SQLITE = CARPETA_DATA / "libros.db"
NOMBRE_TABLA = "libros"

MAPA_ESTRELLAS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
}

#Aca definiermos las limpiezas por campo
def limpiar_precio(valor: object) -> float | None:
    #Convierte strings como '£51.77' o 'Â£51.77' a float (51.77).
    if pd.isna(valor):
        return None
    texto = str(valor).strip()
    # Conservamos solo dígitos, puntos y comas para eliminar símbolos raros o texto.
    match = re.search(r"(\d+(?:[.,]\d+)?)", texto)
    if not match:
        return None
    numero_str = match.group(1).replace(",", ".")
    return float(numero_str)


def limpiar_estrellas(valor: object) -> int | None:
    #Convertimos 'One'..'Five' (o dígitos '1'..'5') a entero 1..5.
    if pd.isna(valor):
        return None
    texto = str(valor).strip().lower()
    if texto in MAPA_ESTRELLAS:
        return MAPA_ESTRELLAS[texto]
    if texto.isdigit():
        num = int(texto)
        return num if 1 <= num <= 5 else None
    return None


def limpiar_stock(valor: object) -> int | None:
    #Extraemos el número de unidades de textos como 'In stock (22 available)'.
    if pd.isna(valor):
        return None
    texto = str(valor).strip()
    match = re.search(r"(\d+)", texto)
    return int(match.group(1)) if match else None


def limpiar_texto(valor: object) -> str:
    #Limpiamos espacios en blanco alrededor de campos de texto.
    if pd.isna(valor):
        return ""
    return re.sub(r"\s+", " ", str(valor)).strip()

#Hacemos el Pipeline de limpieza y eliminamos datos duplicados con UPC (Universal Product Code 12 digitos)
def limpiar_dataframe(df_crudo: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    #Aplicamos las reglas de limpieza y devolvemos el DataFrame limpio con las metricas.
    df = df_crudo.copy()
    filas_iniciales = len(df)

    df["upc"] = df["upc"].apply(limpiar_texto)
    df["titulo"] = df["titulo"].apply(limpiar_texto)
    df["categoria"] = df["categoria"].apply(limpiar_texto)
    df["link"] = df["link"].apply(limpiar_texto)
    df["fecha_scrapeo"] = df["fecha_scrapeo"].apply(limpiar_texto)

    df["precio"] = df["precio"].apply(limpiar_precio)
    df["estrellas"] = df["estrellas"].apply(limpiar_estrellas)
    df["stock"] = df["stock"].apply(limpiar_stock)

    # Eliminamos filas sin UPC válido antes de deduplicar por UPC.
    df = df[df["upc"] != ""].copy()
    sin_upc = filas_iniciales - (len(df) + df_crudo["upc"].apply(limpiar_texto).duplicated().sum())

    # Eliminamos duplicados por upc conservando el primer registro.
    antes_dedup = len(df)
    df = df.drop_duplicates(subset=["upc"], keep="first").copy()
    duplicados_upc = antes_dedup - len(df)

    # Filtramos registros que no hayan podido parsearse en campos numéricos esenciales.
    antes_nulos = len(df)
    df = df.dropna(subset=["precio", "estrellas", "stock"]).copy()
    nulos_descartados = antes_nulos - len(df)

    df["precio"] = df["precio"].astype(float)
    df["estrellas"] = df["estrellas"].astype(int)
    df["stock"] = df["stock"].astype(int)

    columnas_finales = [
        "upc",
        "titulo",
        "categoria",
        "precio",
        "stock",
        "estrellas",
        "link",
        "fecha_scrapeo",
    ]
    df = df[columnas_finales].reset_index(drop=True)

    resumen = {
        "filas_crudo": filas_iniciales,
        "sin_upc": max(0, sin_upc),
        "duplicados_upc": duplicados_upc,
        "nulos_descartados": nulos_descartados,
        "filas_limpias": len(df),
    }
    return df, resumen

#Guardamos el CSV limpio y tambien la base de datos
def guardar_csv_limpio(df_limpio: pd.DataFrame, ruta_csv: Path) -> None:
    #Guardamos el DataFrame limpio en CSV.
    ruta_csv.parent.mkdir(parents=True, exist_ok=True)
    df_limpio.to_csv(ruta_csv, index=False, encoding="utf-8")


def guardar_sqlite(df_limpio: pd.DataFrame, ruta_db: Path, tabla: str = NOMBRE_TABLA) -> None:
    #Creamos la tabla "libros" en SQLite con tipos de datos explícitos.
    ruta_db.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(ruta_db) as conn:
        cursor = conn.cursor()
        cursor.execute(f"DROP TABLE IF EXISTS {tabla}")
        cursor.execute(
            f"""
            CREATE TABLE {tabla} (
                upc TEXT PRIMARY KEY,
                titulo TEXT NOT NULL,
                categoria TEXT NOT NULL,
                precio REAL NOT NULL,
                stock INTEGER NOT NULL,
                estrellas INTEGER NOT NULL,
                link TEXT NOT NULL,
                fecha_scrapeo TEXT NOT NULL
            )
            """
        )
        filas = list(df_limpio.itertuples(index=False, name=None))
        cursor.executemany(
            f"""
            INSERT INTO {tabla} (
                upc, titulo, categoria, precio, stock, estrellas, link, fecha_scrapeo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            filas,
        )
        conn.commit()


def main() -> None:
    if not RUTA_CSV_CRUDO.exists():
        raise FileNotFoundError(
            f"No se encontró '{RUTA_CSV_CRUDO}'. Ejecutá primero 'scraper.py'."
        )

    df_crudo = pd.read_csv(RUTA_CSV_CRUDO, dtype=str, keep_default_na=True)
    df_limpio, resumen = limpiar_dataframe(df_crudo)

    guardar_csv_limpio(df_limpio, RUTA_CSV_LIMPIO)
    guardar_sqlite(df_limpio, RUTA_DB_SQLITE, NOMBRE_TABLA)

    print("=== RESUMEN DE LIMPIEZA ===")
    print(f"Filas en CSV crudo:      {resumen['filas_crudo']}")
    print(f"Duplicados por UPC quit.: {resumen['duplicados_upc']}")
    print(f"Filas con nulos quit.:    {resumen['nulos_descartados']}")
    print(f"Filas limpias finales:    {resumen['filas_limpias']}")
    print(f"\nCSV limpio guardado en:   '{RUTA_CSV_LIMPIO}'")
    print(f"Base SQLite guardada en:  '{RUTA_DB_SQLITE}' (tabla '{NOMBRE_TABLA}')")


if __name__ == "__main__":
    main()