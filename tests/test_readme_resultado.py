"""Pruebas del generador de la sección «Resultado» del README (src/readme_resultado.py), con resultados fabricados.

No leen el README ni los JSON del repositorio: así corren igual dentro del contenedor, antes de que el flujo reescriba el
README con los resultados nuevos.
"""
import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import readme_resultado as rr

GRANDES = ["Pep Guardiola", "Alex Ferguson", "Jürgen Klopp"]


def mercado(arteta=0.14, ic_arteta=(0.006, 0.281), **otros):
    base = {"Pep Guardiola": (0.03, (-0.08, 0.13)), "Alex Ferguson": (0.17, (0.07, 0.26)), "Jürgen Klopp": (0.07, (-0.05, 0.19))}
    base.update(otros)
    m = {n: {"sobre_mercado_pp": v, "ic95": list(ic), "por_38": v * 38} for n, (v, ic) in base.items()}
    m["Mikel Arteta"] = {"sobre_mercado_pp": arteta, "ic95": list(ic_arteta), "por_38": arteta * 38}
    return m


def resultados():
    return {
        "grandes": {"regla": {"min_pj": 300, "min_ppp": 1.9}, "grandes": GRANDES},
        "modelos": {"periodo": "2013-14 a la fecha", "n": 5100,
                    "error_cuadratico": {"constante": 0.1868, "elo": 0.1570, "mercado": 0.1511}},
        "mercado": mercado(),
        "campeones_elo": [{"temporada": 1994, "club": "Blackburn Rovers", "elo_fin": 1500.0},
                          {"temporada": 2003, "club": "Arsenal", "elo_fin": 1695.2},
                          {"temporada": 2018, "club": "Manchester City", "elo_fin": 1706.4},
                          {"temporada": 2025, "club": "Arsenal", "elo_fin": 1613.1}],
        "clusteres": {"vecinos_arteta": [{"entrenador": "Antonio Conte"}, {"entrenador": "José Mourinho"},
                                         {"entrenador": "Roberto Mancini"}, {"entrenador": "Arsène Wenger"}],
                      "variables": list("abcdefg")},
        "simulacion": {"temporada_en_curso": {"p_campeon": 0.6832, "datos_hasta": "2026-12-19"},
                       "metas": {"Klopp": 1, "Wenger": 3, "Mourinho": 3, "Guardiola": 6},
                       "por_temporadas": {str(t): {"p_al_menos": {"3": 0.07 * t, "6": 0.005 * t}} for t in range(1, 9)}},
    }


META = {"temporada": "2026-27"}


def texto(r=None):
    return rr.seccion(r or resultados(), META, "2026-12-21 00:00:00")


def test_formato_colombiano_y_signos():
    assert rr.co(0.1511, 3) == "0,151"
    assert rr.signo(0.14, 2) == "+0,14" and rr.signo(-0.004, 3) == "−0,004"
    assert rr.miles(5100) == "5.100" and rr.miles(1613.1) == "1.613"
    assert rr.pct(0.20655) == "21 %" and rr.pct(0.042) == "4 %"
    assert rr.fecha_larga("2026-12-21 00:00:00") == "21 de diciembre de 2026"
    assert rr.temporada(1999) == "1999-00" and rr.temporada(2025) == "2025-26"


def test_seccion_completa():
    t = texto()
    assert t.startswith(rr.INICIO) and t.endswith(rr.FIN)
    assert "(partidos hasta el 21 de diciembre de 2026; cambian cada semana)" in t
    assert "quedan exactamente tres: Guardiola, Ferguson y Klopp." in t
    assert "en 5.100 partidos desde 2013-14 el error cuadrático de las cuotas es 0,151, el del Elo propio 0,157" in t
    assert "segundo entre los grandes después de Ferguson (+0,17) y por delante de Klopp y Guardiola" in t
    assert "en siete rasgos de carrera son Conte, Mourinho y Mancini." in t
    assert "probabilidad de título de 68 %, datos hasta el 19 de diciembre de 2026" in t
    assert "los de Wenger y Mourinho, es de 21 % en tres temporadas contando la actual y de 56 % en ocho" in t
    assert "los de Guardiola, es de 4 % en ocho temporadas." in t


def test_campeon_cuenta_desde_1995_y_cambia_la_etiqueta():
    t = texto()
    # Blackburn 1994 queda fuera: tres campeones desde 1995-96 y el Arsenal 2025-26 es el último por Elo.
    assert "**El campeón menos dominante:** el Arsenal de 2025-26" in t and "puesto 3 de 3 campeones desde 1995-96" in t
    r = resultados()
    r["campeones_elo"][-1]["elo_fin"] = 1800.0
    r["campeones_elo"] += [{"temporada": 1996, "club": "X", "elo_fin": 1400.0}, {"temporada": 1997, "club": "Y", "elo_fin": 1410.0}]
    assert "**El último campeón:** el Arsenal de 2025-26 terminó la temporada con un Elo de 1.800, puesto 1 de 5" in texto(r)


@pytest.mark.parametrize("ic, esperado", [
    ((0.006, 0.281), "excluye el cero por poco: puede volver a tocarlo con las jornadas siguientes. Con el de Ferguson, son los únicos"),
    ((0.05, 0.3), "(+0,050 a +0,300) excluye el cero. Con el de Ferguson, son los únicos entre los grandes que lo excluyen."),
    ((-0.004, 0.271), "(−0,004 a +0,271) incluye el cero: con estos partidos su ventaja no se distingue de la suerte. "
                      "Entre los grandes lo excluye el de Ferguson."),
])
def test_intervalo_de_arteta(ic, esperado):
    r = resultados()
    r["mercado"] = mercado(ic_arteta=ic)
    assert esperado in texto(r)


def test_nadie_mas_excluye_el_cero():
    r = resultados()
    r["mercado"] = mercado(**{"Alex Ferguson": (0.17, (-0.01, 0.3))})
    assert "Es el único entre los grandes que lo excluye." in texto(r)


def test_posicion_primero_y_ultimo():
    r = resultados()
    r["mercado"] = mercado(arteta=0.2)
    assert "primero entre los grandes, por delante de Ferguson, Klopp y Guardiola." in texto(r)
    r["mercado"] = mercado(arteta=0.01, ic_arteta=(-0.1, 0.12))
    assert "cuarto entre los grandes después de Ferguson (+0,17), Klopp (+0,07) y Guardiola (+0,03)." in texto(r)


def test_actualizar_reemplaza_solo_la_seccion_marcada():
    r = resultados()
    readme = f"# Título\n\n## Resultado\n\n{rr.INICIO}\ntexto viejo\n{rr.FIN}\n\n## Arquitectura\n"
    nuevo = rr.actualizar(readme, r, META, "2026-12-21")
    assert nuevo.startswith("# Título\n\n## Resultado\n\n") and nuevo.endswith("\n\n## Arquitectura\n")
    assert "texto viejo" not in nuevo
    assert rr.actualizar(nuevo, copy.deepcopy(r), META, "2026-12-21") == nuevo   # idempotente
    with pytest.raises(SystemExit, match="una sola sección"):
        rr.actualizar("# README sin marcas\n", r, META, "2026-12-21")
