# Arteta entre los grandes

¿Dónde está Mikel Arteta frente a los grandes entrenadores de la Premier League, y qué tendría que pasar para alcanzarlos? Arsenal ganó la liga 2025-26 con él, su primer título en 22 años. Este repositorio compara su proceso con el de Ferguson, Wenger, Mourinho, Guardiola y Klopp, partido a partido, desde 1993-94.

- **App interactiva** (Shiny for Python): `app.py`, publicada en [Posit Connect Cloud](https://01a1f297-a04e-16bc-6933-c0d05dc9ade0.share.connect.posit.cloud/).
- **Artículo:** [en español](https://nicolasforero.pages.dev/escritos/arteta/) y [en inglés](https://nicolasforero.pages.dev/en/writing/arteta/)
- **Método explicado y glosario:** [METODO.md](METODO.md)

## Resultado

<!-- resultado:inicio -->
Cifras de `resultados/*.json` (partidos hasta el 21 de diciembre de 2026; cambian cada semana).

- **Los grandes, por regla:** con al menos 300 partidos y 1,9 puntos por partido en la Premier quedan exactamente cinco: Guardiola, Ferguson, Klopp, Mourinho y Wenger.
- **Elo frente al mercado:** en 5.100 partidos desde 2013-14 el error cuadrático de las cuotas es 0,151, el del Elo propio 0,157 y el de una constante 0,187.
- **Sobre el mercado:** Arteta saca +0,14 puntos por partido más de lo que implicaban las cuotas (+5,3 por temporada de 38 partidos), segundo entre los grandes después de Ferguson (+0,17) y por delante de Mourinho, Klopp, Wenger y Guardiola. Su intervalo del 95 % (+0,006 a +0,281) excluye el cero por poco: puede volver a tocarlo con las jornadas siguientes. Con el de Ferguson, son los únicos entre los grandes que lo excluyen.
- **El campeón menos dominante:** el Arsenal de 2025-26 terminó la temporada con un Elo de 1.613, puesto 30 de 31 campeones desde 1995-96.
- **A quién se parece:** sus vecinos más cercanos en siete rasgos de carrera son Conte, Mourinho y Mancini.
- **Lo que le falta:** con el pronóstico de premier-pronostico para 2026-27 (probabilidad de título de 68 %, datos hasta el 19 de diciembre de 2026), la probabilidad de llegar a tres títulos, los de Wenger y Mourinho, es de 21 % en tres temporadas contando la actual y de 33 % en ocho; la de llegar a seis, los de Guardiola, es de 4 % en ocho temporadas.
<!-- resultado:fin -->

## Arquitectura

```
football-data.co.uk ─┐                       ┌─ sql/ (vistas: equipo por partido, tablas, etapas, carreras)
Wikipedia ───────────┼─> src/descargar.py ─> src/base.py ─> DuckDB ─> src/analisis.py ─> resultados/*.json
                     │   (data/raw, sin         (Elo, asignación de               (mercado, clústeres,     publicado/*.csv
                     │    publicar)            entrenadores)                     simulación)              └─> app.py
premier-pronostico ──┘ (entradas/: probabilidad de título de la temporada en curso)
```

- **Docker:** el `Dockerfile` fija el entorno; GitHub Actions construye la imagen y corre el pipeline y las pruebas dentro del contenedor cada martes, con una corrida de respaldo el miércoles que solo sigue si el pronóstico de premier-pronostico llegó después (`.github/workflows/analisis.yml`).
- **README:** la sección «Resultado» la escribe `src/readme_resultado.py` con los JSON de cada corrida; el flujo la guarda junto con los resultados (`--revisar` comprueba que estén al día).
- **SQL:** todas las métricas por entrenador, temporada y etapa salen de consultas DuckDB en `sql/`.
- **Pruebas** (`tests/`): el parser de Wikipedia, la asignación de entrenadores por fecha, la lectura de CSV con filas irregulares, las probabilidades de las cuotas, la conservación del Elo, que los campeones calculados coincidan con la historia y que el mercado prediga mejor que el Elo, y que la descarga sea ligera (sin red: con la caché llena, solo la temporada en curso en la corrida semanal y nada en un push).

## Análisis

1. **Validación de datos:** todos los partidos desde 1993-94 (12.844 con la corrida del 8 de diciembre de 2026; la cuenta crece con cada jornada y queda en `resultados/validacion.json`); los 33 campeones con temporada completa y sus puntos coinciden con la historia.
2. **Comparación de modelos:** en 2013-2026 (fuera de la calibración), las cuotas predicen mejor que el Elo propio, y el Elo mejor que una constante.
3. **El proceso de Arteta:** Elo partido a partido, puntos, goles, tiros y rendimiento sobre el mercado por temporada.
4. **Comparación por temporada de gestión** con los grandes.
5. **Mérito frente al mercado** con intervalos de confianza por remuestreo (bootstrap).
6. **Clústeres** (k-means contrastado con Ward) y vecinos más cercanos de Arteta.
7. **Simulación** de su carrera, con validación hacia adelante de las probabilidades de título.

## Lo que este proyecto no hace

- **No mide la calidad del plantel ni el gasto.** Las cuotas resumen lo que el mercado esperaba del equipo, que incluye al plantel y también la reputación del entrenador; no son una medida pura del "mérito del técnico".
- **No cubre 1992-93** (no está en la fuente) ni lo anterior: a Ferguson le faltan sus primeras seis temporadas y un título.
- **No incluye copas ni Champions.** Solo la Premier League.
- **La simulación no modela el desgaste ni la salida del entrenador.** Supone que el Arsenal mantiene su nivel con la persistencia histórica de los equipos; por eso se presenta por número de temporadas adicionales.
- **No usa goles esperados (xG)** salvo como referencia: la fuente solo los trae para 2026-27.

## Reproducir

```
docker build -t arsenal-arteta .
docker run --rm -v "$PWD/data:/app/data" -v "$PWD/resultados:/app/resultados" -v "$PWD/publicado:/app/publicado" arsenal-arteta
shiny run app.py
python tests/humo_app.py   # abre la app en un navegador sin pantalla y falla si alguna pestaña muestra un error o deja una gráfica sin dibujar
```

El flujo «App» repite esa prueba de humo cada vez que cambian la app o los resultados que lee.

## Fuentes y licencias

- Resultados, tiros y cuotas: [football-data.co.uk](https://www.football-data.co.uk), de Joseph Buchdahl. No tiene licencia abierta: su política de uso lo destina a particulares, para apuestas personales o investigación académica, con descarga manual o automática ligera (a lo sumo dos veces por semana), y no a proyectos comerciales ni de entrenamiento de IA. Este es un proyecto personal sin fines comerciales, y Joseph Buchdahl confirmó por correo el 30 de noviembre de 2026 que este uso es aceptable. Aun así, **los CSV no se redistribuyen**: el repositorio publica solo resultados derivados, y `src/descargar.py` baja los originales de la fuente (las temporadas cerradas una sola vez; cada semana, solo la temporada en curso; las corridas que dispara un cambio de código usan la caché y no piden nada que ya esté en ella).
- Entrenadores: [Wikipedia, List of Premier League managers](https://en.wikipedia.org/wiki/List_of_Premier_League_managers) (CC BY-SA 4.0).
- Probabilidad de la temporada en curso: [premier-pronostico](https://nicolasforero.pages.dev/escritos/premier-pronostico/).

Código bajo licencia MIT. José Nicolás Forero Urrego.
