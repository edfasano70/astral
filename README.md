# Astro Plotter

Generador de cartas astrales de escritorio con interfaz gráfica, cálculo astronómico
y generación de interpretaciones asistidas por IA (Google Gemini).

![Astro Plotter - modo oscuro](docs/screenshots/app-dark.png)

## Características

- **Carta natal completa** con los siete planetas clásicos (Sol, Luna, Mercurio,
  Venus, Marte, Júpiter y Saturno).
- **Ascendente** calculado a partir del tiempo sidéreo y la latitud.
- **Casas por sistema de signos iguales** (30° exactos desde el Ascendente).
- **Aspectos mayores** (conjunción, sextil, cuadratura, trígono y oposición) con
  orbe configurable de 8°.
- **Rueda zodiacal** dibujada con Qt, con planetas, grados dentro del signo,
  cúspides de casas y líneas de aspectos.
- **Selector de ubicación en un mapa** interactivo (folium) con marcador
  arrastrable y clic para reposicionar.
- **Detección automática de zona horaria** (UTC offset) a partir de las
  coordenadas y la fecha.
- **Prompt listo para IA** con todos los datos de la carta.
- **Interpretación generada con Google Gemini** directamente desde la app.
- **Exportación a PDF** con la rueda de la carta, el listado de posiciones y la
  interpretación.
- **Temas claro y oscuro** y persistencia del estado entre sesiones.

## Capturas

| Modo oscuro | Modo claro |
| --- | --- |
| ![Modo oscuro](docs/screenshots/app-dark.png) | ![Modo claro](docs/screenshots/app-light.png) |

| Rueda (oscuro) | Rueda (claro) |
| --- | --- |
| ![Rueda oscura](docs/screenshots/chart-dark.png) | ![Rueda clara](docs/screenshots/chart-light.png) |

## Requisitos

- Python 3.10 o superior.
- Las dependencias listadas en `requirements.txt`:

```bash
pip install -r requirements.txt
```

## Uso

```bash
python main.py
```

1. Introduce los datos de nacimiento (nombre, fecha, hora).
2. Indica latitud/longitud manualmente o selecciona la ubicación en el mapa.
   El offset UTC se calcula automáticamente salvo que desactives la casilla
   **Auto**.
3. Pulsa **Generar Carta Astral**.
4. Opcionalmente, introduce tu API Key de Google Gemini AI Studio y pulsa
   **Obtener Interpretación IA**.
5. Exporta el resultado con **Generar PDF**.

> La API Key puede indicarse en la propia interfaz o mediante la variable de
> entorno `GEMINI_API_KEY`.

## Estructura del proyecto

| Archivo | Descripción |
| --- | --- |
| `main.py` | Interfaz principal, integración con Gemini y exportación a PDF. |
| `calculator.py` | Cálculo de posiciones planetarias, Ascendente y casas. |
| `chart_widget.py` | Dibujo de la rueda zodiacal con Qt. |
| `icon.png` | Icono de la aplicación. |
| `requirements.txt` | Dependencias de Python. |

## Notas sobre el cálculo

- Las posiciones planetarias se obtienen con `pyephem` en longitud eclíptica
  tropical.
- El Ascendente se calcula a partir del tiempo sidéreo local (RAMC) y la latitud
  del observador.
- Las casas usan el sistema de **signos iguales**; no se emplean Placidus, Koch
  ni otros sistemas de casas desiguales.
- No se incluyen planetas exteriores, nodos lunares, Quirón ni retrogradaciones.

## Autor

Program by **edfasano70**
