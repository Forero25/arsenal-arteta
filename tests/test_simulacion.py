"""Pruebas de las piezas de la simulación de títulos y de las utilidades de análisis, con datos sintéticos.

No necesitan la base de DuckDB: cada función se alimenta con tablas fabricadas cuya respuesta se conoce.
"""
import json, math, os, sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from analisis import _modelo_puntos, _redondear, _umbral, bootstrap_media, p_titulo
from elo import multiplicador


def tabla_sintetica(a=20.0, b=0.6, sd=5.0, clubes=20, temporadas=40, semilla=1):
    """Puntos que siguen exactamente puntos(t+1) = a + b · puntos(t) + ruido normal."""
    rng = np.random.default_rng(semilla)
    filas = []
    pts = rng.normal(52, 15, clubes)
    for t in range(1990, 1990 + temporadas):
        orden = np.argsort(-pts)
        puesto = np.empty(clubes, int)
        puesto[orden] = np.arange(1, clubes + 1)
        filas += [{"temporada": t, "club": f"C{i}", "pts": float(pts[i]), "puesto": int(puesto[i])} for i in range(clubes)]
        pts = a + b * pts + rng.normal(0, sd, clubes)
    return pd.DataFrame(filas)


def test_modelo_de_puntos_recupera_la_persistencia():
    coef, sd = _modelo_puntos(tabla_sintetica())
    assert coef[0] == pytest.approx(20, abs=3)
    assert coef[1] == pytest.approx(0.6, abs=0.05)
    assert sd == pytest.approx(5, rel=0.1)


def test_modelo_de_puntos_salta_temporadas_no_consecutivas_y_respeta_el_corte():
    # un club que desciende y vuelve no aporta el par (antes de bajar, al volver)
    t = pd.DataFrame({"temporada": [2000, 2001, 2004, 2005, 2000, 2001, 2002, 2003, 2004, 2005],
                      "club": ["A"] * 4 + ["B"] * 6,
                      "pts": [50., 60., 0., 1000., 40., 50., 60., 70., 80., 90.], "puesto": 1})
    coef, _ = _modelo_puntos(t, hasta=2004)
    # pares válidos hasta 2004: A (50→60) y B (40→50, 50→60, 60→70, 70→80): la recta es puntos + 10
    assert coef == pytest.approx([10, 1], abs=1e-9)


def test_umbral_es_el_maximo_de_los_demas_para_cada_uno_de_los_cuatro_primeros():
    t = pd.DataFrame({"temporada": 2000, "club": list("ABCDE"), "pts": [90., 85., 80., 70., 60.],
                      "puesto": [1, 2, 3, 4, 5]})
    assert _umbral(t).tolist() == [85, 90, 90, 90]
    t2 = pd.concat([t, t.assign(temporada=2001)])
    assert len(_umbral(t2, hasta=2000)) == 4


def test_probabilidad_de_titulo_crece_con_los_puntos_previos():
    coef, sd, umbrales = np.array([20.0, 0.75]), 7.0, np.array([86.0, 88.0, 90.0])
    ps = [p_titulo(x, coef, sd, umbrales, n=20000) for x in (70, 80, 90, 100)]
    assert ps == sorted(ps) and 0 <= ps[0] < ps[-1] <= 1
    # con ruido cero y un solo umbral, la respuesta es determinista
    assert p_titulo(100, coef, 1e-9, np.array([90.0])) == 1.0   # 20 + 75 = 95 > 90
    assert p_titulo(80, coef, 1e-9, np.array([90.0])) == 0.0    # 20 + 60 = 80 < 90


def test_bootstrap_cubre_la_media_e_ignora_faltantes():
    x = np.r_[np.random.default_rng(3).normal(2.0, 0.5, 200), [np.nan] * 10]
    lo, hi = bootstrap_media(x)
    assert lo < np.nanmean(x) < hi and hi - lo < 0.2
    assert all(math.isnan(v) for v in bootstrap_media([1.0, 2.0, np.nan]))   # menos de 5 datos


def test_redondear_deja_json_valido():
    o = {"a": np.float64(1 / 3), "b": [float("nan"), np.int64(7)], "c": (np.float32("nan"), "texto")}
    r = _redondear(o)
    assert r == {"a": round(1 / 3, 9), "b": [None, 7], "c": [None, "texto"]}
    json.dumps(r, allow_nan=False)


def test_multiplicador_de_goles():
    assert multiplicador(np.array([0, 1, -1, 2, -3, 5])).tolist() == [1.0, 1.0, 1.0, 1.5, 1.75, 2.0]


def test_guardar_csv_no_cambia_por_ruido_de_punto_flotante(tmp_path):
    from analisis import guardar_csv
    base = pd.DataFrame({"entrenador": ["A", "B"], "pj": [38, 12], "elo": [1410.6178325332312, 1389.502887666761],
                         "cuota": [0.450837184977138, np.nan]})
    ruido = base.assign(elo=base.elo + 2e-13, cuota=base.cuota * (1 + 1e-15))   # lo que cambia entre corridas
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    guardar_csv(base, str(a))
    guardar_csv(ruido, str(b))
    assert a.read_bytes() == b.read_bytes()
    leido = pd.read_csv(a)
    assert leido.elo.tolist() == [1410.617832533, 1389.502887667] and leido.pj.tolist() == [38, 12]
    assert np.isnan(leido.cuota[1])                       # el vacío sigue vacío
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.csv", "b.csv"]   # sin .parcial
    assert base.elo[0] == 1410.6178325332312              # no modifica el DataFrame que recibe
