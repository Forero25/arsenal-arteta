"""Pruebas del cambio de temporada, el puntaje y la calibración del Elo (src/elo.py), con ligas sintéticas."""
import os, sys
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from elo import correr, puntaje, calibrar


def _liga(temporadas, equipos_por_temporada, semilla=0, fuerza=None):
    """Todos contra todos, ida y vuelta; goles de Poisson según una fuerza fija por equipo."""
    rng = np.random.default_rng(semilla)
    fuerza = fuerza or {}
    filas, i = [], 0
    for t, eqs in zip(temporadas, equipos_por_temporada):
        for l in eqs:
            for v in eqs:
                if l != v:
                    gl = rng.poisson(np.exp(0.25 + fuerza.get(l, 0) - fuerza.get(v, 0)))
                    gv = rng.poisson(np.exp(fuerza.get(v, 0) - fuerza.get(l, 0)))
                    filas.append((i, t, l, v, gl, gv)); i += 1
    return pd.DataFrame(filas, columns=["id", "temporada", "local", "visita", "gl", "gv"])


def _ratings_finales(p, elo, K=20, H=60):
    """Rating de cada equipo después de su último partido, reconstruido desde el último registro."""
    m = p.join(elo, on="id")
    r = {}
    for row in m.itertuples():
        res = 1.0 if row.gl > row.gv else 0.5 if row.gl == row.gv else 0.0
        mult = 1.0 if abs(row.gl - row.gv) <= 1 else 1.5 if abs(row.gl - row.gv) == 2 else (11 + abs(row.gl - row.gv)) / 8
        d = K * mult * (res - row.esperado_l)
        r[row.local], r[row.visita] = row.elo_l + d, row.elo_v - d
    return r


def test_cambio_de_temporada_regresa_a_la_media_y_hereda_a_los_descendidos():
    p = _liga([2000, 2001], [["A", "B", "C", "D"], ["A", "B", "C", "E"]], fuerza={"A": 0.6, "D": -0.6})
    e = correr(p, K=20, H=60, regresion=0.2)
    fin = _ratings_finales(p[p.temporada == 2000], e)
    media = np.mean(list(fin.values()))
    primeros = p[p.temporada == 2001].join(e, on="id").groupby("local").first()
    # A abre la temporada 2001 de local: su rating de arranque es el de fin de 2000 acercado 20 % a la media.
    assert primeros.loc["A", "elo_l"] == pytest.approx(fin["A"] + 0.2 * (media - fin["A"]))
    # E, recién ascendido, entra con el rating de D, el único que descendió (antes de la regresión).
    primer_e = p[(p.temporada == 2001) & ((p.local == "E") | (p.visita == "E"))].iloc[0]
    fila = e.loc[primer_e.id]
    assert (fila.elo_l if primer_e.local == "E" else fila.elo_v) == pytest.approx(fin["D"])


def test_puntaje_es_el_error_cuadratico_desde_la_temporada_pedida():
    p = pd.DataFrame({"id": [0, 1, 2], "temporada": [1993, 1995, 1996], "gl": [1, 2, 0], "gv": [0, 2, 3]})
    elo = pd.DataFrame({"esperado_l": [0.9, 0.6, 0.3]}, index=pd.Index([0, 1, 2], name="id"))
    # 1993 queda fuera; 1995 es empate (0,5) y 1996 derrota local (0).
    assert puntaje(p, elo) == pytest.approx(((0.6 - 0.5) ** 2 + 0.3 ** 2) / 2)
    assert puntaje(p, elo, desde=1990) == pytest.approx(((0.9 - 1) ** 2 + 0.01 + 0.09) / 3)


def test_calibrar_recorre_la_rejilla_y_devuelve_su_minimo():
    eqs = list("ABCDEFGH")
    p = _liga(range(1993, 1999), [eqs] * 6, semilla=4, fuerza={"A": 0.5, "B": 0.3, "G": -0.3, "H": -0.5})
    mejor, tabla = calibrar(p)
    assert len(tabla) == 5 * 4 * 4
    fila = tabla.loc[tabla.error.idxmin()]
    assert mejor == (fila.K, fila.H, fila.regresion, fila.error)
    # Con equipos de fuerza distinta, el Elo calibrado predice mejor que decir 50 % siempre.
    res = np.where(p.gl > p.gv, 1.0, np.where(p.gl == p.gv, 0.5, 0.0))[p.temporada >= 1995]
    assert mejor[3] < np.mean((0.5 - res) ** 2)
