from pathlib import Path
import subprocess
import sys
import time

#Configuramos el PIPELINE
BASE_DIR = Path(__file__).resolve().parent

PASOS_PIPELINE = [
    ("Extracción del catálogo (scraper.py)", BASE_DIR / "scraper.py"),
    ("Limpieza y carga en CSV/SQLite (limpieza.py)", BASE_DIR / "limpieza.py"),
]


#Ejecutamos paso a paso con control de errores
def ejecutar_paso(nombre_paso: str, ruta_script: Path) -> None:
    #Ejecutamos los scripts con subprocess y se detiene en caso de encontrar errores.
    if not ruta_script.exists():
        raise FileNotFoundError(f"No se encontró el archivo requerido: '{ruta_script}'")

    print(f"\n>>> Iniciando: {nombre_paso}")
    inicio_paso = time.perf_counter()
    resultado = subprocess.run(
        [sys.executable, str(ruta_script)],
        cwd=BASE_DIR,
        check=False,
    )

    duracion_paso = time.perf_counter() - inicio_paso
    if resultado.returncode != 0:
        raise RuntimeError(
            f"Falló '{ruta_script.name}' (código {resultado.returncode}) "
            f"tras {duracion_paso:.1f}s. Se detiene el pipeline."
        )

    print(f"<<< Completado: {nombre_paso} ({duracion_paso:.1f}s)")


def main() -> None:
    inicio_total = time.perf_counter()
    print("=== PIPELINE BOOKS TO SCRAPE (SCRAPER -> LIMPIEZA) ===")

    try:
        for nombre_paso, ruta_script in PASOS_PIPELINE:
            ejecutar_paso(nombre_paso, ruta_script)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"\n[ERROR] {exc}")
        sys.exit(1)

    duracion_total = time.perf_counter() - inicio_total
    print(f"\n=== PIPELINE FINALIZADO CON ÉXITO EN {duracion_total:.1f}s ===")


if __name__ == "__main__":
    main()