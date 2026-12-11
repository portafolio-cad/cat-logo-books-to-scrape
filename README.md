# Pipeline de datos: catálogo de Books to Scrape

Pipeline de punta a punta (ETL) que extrae el catálogo completo de una tienda online, limpia los datos, los guarda en SQLite y los analiza con SQL. Simula lo que una tienda querría saber de su competencia: precios, stock y valoraciones.

Sitio usado: [books.toscrape.com](https://books.toscrape.com), un sitio hecho para practicar scraping.

## Qué hace

1. **Extracción** (`scraper.py`): recorre las 50 páginas del catálogo y entra a cada uno de los 1.000 libros. Saca título, categoría, precio, stock, estrellas, UPC, link y fecha. Pausa de 1 segundo entre pedidos.
2. **Datos crudos**: `data/libros_crudo.csv`, tal cual salen de la web.
3. **Limpieza** (`limpieza.py`): precio a número (quita `£` y caracteres mal codificados como `Â`), estrellas de palabra a número (`Three` → 3), stock solo el número (`In stock (22 available)` → 22), sin duplicados por UPC.
4. **Carga**: `data/libros_limpio.csv` y `data/libros.db` (tabla `libros`).
5. **Análisis** (`analisis.ipynb`): consultas SQL y gráficos.

Todo corre con un solo comando:

```
python run.py
```

## Resultados

- **1.000 libros** extraídos y limpios, 0 descartados, en **50 categorías**, con **8.585 unidades** en stock.
- **Precios** entre £10,00 y £59,99, con un promedio de £35,07.
- **Las estrellas casi no cambian el precio**: un libro de 1 estrella cuesta en promedio £34,56 y uno de 5, £35,37 (correlación 0,03). En esta tienda, el precio no refleja la valoración.
- **Categorías más caras** (con 5 libros o más): New Adult (£46,38), Sports and Games (£41,17) y Self Help (£40,62). Las más baratas: Food and Drink (£31,41), Thriller (£31,43) y Mystery (£31,72).
- **5 estrellas más barato**: *An Abundance of Katherines*, a £10,00.

## Hallazgos de calidad de datos

- 152 libros vienen en la categoría **Default**, que es la categoría sin asignar del sitio. Una tienda real tendría que clasificarlos.
- Varias categorías tienen 1 solo libro, lo que distorsiona su precio promedio. Por eso el ranking de precios usa categorías con 5 libros o más.

## Tecnologías

Python, requests, BeautifulSoup, pandas, SQLite, SQL, matplotlib, Jupyter.

## Autor

Carlos L. · Analista de datos junior · https://www.workana.com/freelancer/2ebbd45a1811308fb2f2f3f5ea591fa6
