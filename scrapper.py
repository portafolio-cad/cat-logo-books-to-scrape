from datetime import datetime, timezone
from pathlib import Path
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import pandas as pd
import requests
#Configuramos la sesion HTTP
BASE_URL = "https://books.toscrape.com/"
PAUSA_SEGUNDOS = 1.0

CARPETA_DATA = Path("data")
RUTA_CSV_CRUDO = CARPETA_DATA / "libros_crudo.csv"

COLUMNAS_CRUDO = [
    "titulo",
    "categoria",
    "precio",
    "stock",
    "estrellas",
    "upc",
    "link",
    "fecha_scrapeo",
]


def crear_sesion() -> requests.Session:
    #Creamos una sesión HTTP reutilizable con User-Agent.
    sesion = requests.Session()
    sesion.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    })
    return sesion


def obtener_soup(sesion: requests.Session, url: str, timeout: int = 15) -> BeautifulSoup:
    #Descargamos una página y nos devuelve su árbol HTML parseado con BeautifulSoup.
    respuesta = sesion.get(url, timeout=timeout)
    respuesta.raise_for_status()
    respuesta.encoding = respuesta.encoding or "utf-8"
    return BeautifulSoup(respuesta.text, "html.parser")


#Recorremos los enlaces (Crawling)
def obtener_enlaces_catalogo(sesion: requests.Session) -> list[dict]:
    #Recorre todas las páginas del catálogo y devuelve título, estrellas y URL de cada libro.
    url_actual = BASE_URL
    enlaces_libros = []
    pagina = 1

    while url_actual:
        print(f"[Catálogo] Leyendo página {pagina}: {url_actual}")
        soup = obtener_soup(sesion, url_actual)

        tarjetas = soup.select("article.product_pod")
        for tarjeta in tarjetas:
            enlace_tag = tarjeta.select_one("h3 a")
            if not enlace_tag or not enlace_tag.get("href"):
                continue

            # El atributo `title` guarda el título completo (el texto visible a veces viene cortado).
            titulo_crudo = enlace_tag.get("title") or enlace_tag.get_text(strip=True)
            link_libro = urljoin(url_actual, enlace_tag["href"])

            # En la pagina principal, las estrellas vienen en la clase de `<p class="star-rating Three">`.
            rating_tag = tarjeta.select_one("p.star-rating")
            clases_rating = rating_tag.get("class", []) if rating_tag else []
            estrellas_crudo = next((c for c in clases_rating if c != "star-rating"), "")

            enlaces_libros.append({
                "titulo_catalogo": titulo_crudo,
                "estrellas_catalogo": estrellas_crudo,
                "link": link_libro,
            })
        #Buscamos el boton NEXT para poder seguir con el catalogo.
        boton_next = soup.select_one("li.next a")
        if boton_next and boton_next.get("href"):
            url_actual = urljoin(url_actual, boton_next["href"])
            pagina += 1
            time.sleep(PAUSA_SEGUNDOS)
        else:
            url_actual = None

    return enlaces_libros


#Extraemos el detalle y lo almacenamos en el CSV como crudo.
def parsear_detalle_libro(sesion: requests.Session, item_catalogo: dict) -> dict:
    """Entra a la página individual del libro y extrae categoría, precio, stock, UPC y fecha."""
    link = item_catalogo["link"]
    soup = obtener_soup(sesion, link)

    # Título completo desde la ficha del libro (con fallback al del catálogo).
    h1_tag = soup.select_one("div.product_main h1")
    titulo = h1_tag.get_text(strip=True) if h1_tag else item_catalogo["titulo_catalogo"]

    # Categoría en el breadcrumb: Home > Books > <Categoria> > <Libro>.
    items_breadcrumb = soup.select("ul.breadcrumb li a")
    categoria = items_breadcrumb[-1].get_text(strip=True) if items_breadcrumb else ""

    # Tabla de información del producto (UPC, Price, Availability, etc.).
    datos_tabla = {}
    for fila in soup.select("table.table.table-striped tr"):
        encabezado = fila.select_one("th")
        valor = fila.select_one("td")
        if encabezado and valor:
            clave = encabezado.get_text(strip=True)
            datos_tabla[clave] = valor.get_text(strip=True)

    upc = datos_tabla.get("UPC", "")
    precio = datos_tabla.get("Price (incl. tax)", "")
    stock = datos_tabla.get("Availability", "")
    estrellas = item_catalogo["estrellas_catalogo"]
    fecha_scrapeo = datetime.now(timezone.utc).isoformat(timespec="seconds")

    return {
        "titulo": titulo,
        "categoria": categoria,
        "precio": precio,
        "stock": stock,
        "estrellas": estrellas,
        "upc": upc,
        "link": link,
        "fecha_scrapeo": fecha_scrapeo,
    }


def guardar_csv_crudo(registros: list[dict], ruta_salida: Path) -> pd.DataFrame:
    """Guarda los datos crudos sin modificar valores en un archivo CSV."""
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    df_crudo = pd.DataFrame(registros, columns=COLUMNAS_CRUDO)
    df_crudo.to_csv(ruta_salida, index=False, encoding="utf-8")
    return df_crudo


def main() -> None:
    inicio = time.perf_counter()
    sesion = crear_sesion()

    catalogo = obtener_enlaces_catalogo(sesion)
    print(f"\nTotal de libros encontrados en catálogo: {len(catalogo)}")
    print("Iniciando extracción detallada por libro (pausa de 1s entre pedidos)...\n")

    registros_crudos = []
    total = len(catalogo)

    for idx, item in enumerate(catalogo, start=1):
        # Pausa de 1 segundo antes de cada petición de detalle para respetar el ritmo pedido.
        time.sleep(PAUSA_SEGUNDOS)
        try:
            detalle = parsear_detalle_libro(sesion, item)
            registros_crudos.append(detalle)
            if idx % 50 == 0 or idx == total:
                print(f"Progreso: {idx}/{total} libros procesados")
        except requests.RequestException as exc:
            print(f"[Error HTTP] Falló {item['link']} -> {exc}")

    df_crudo = guardar_csv_crudo(registros_crudos, RUTA_CSV_CRUDO)
    duracion = time.perf_counter() - inicio

    print(f"\nListo. Guardados {len(df_crudo)} registros en '{RUTA_CSV_CRUDO}' en {duracion:.1f}s.")


if __name__ == "__main__":
    main()