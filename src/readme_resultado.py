"""Escribe la sección «Resultado» del README a partir de resultados/*.json.

El flujo «Análisis» recalcula los JSON cada martes y el bot los publica, pero las cifras del README se copiaban a mano:
el 25-dic-2026 hubo que corregir el intervalo de Arteta, que llevaba una semana viejo. Ahora el flujo corre este script
después del análisis y guarda el README junto con los resultados. Solo usa la biblioteca estándar, para correr fuera del
contenedor.

    python src/readme_resultado.py            # reescribe la sección marcada del README
    python src/readme_resultado.py --revisar  # sale con error si el README no coincide con los JSON
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
README = RAIZ / "README.md"
INICIO, FIN = "<!-- resultado:inicio -->", "<!-- resultado:fin -->"
POR_POCO = 0.02   # un límite inferior del intervalo por debajo de esto (puntos por partido) "excluye el cero por poco"
DESDE_ELO = 1995  # primera temporada con el Elo ya calentado (calibración 1995-2012, ver src/base.py)

NUMEROS = {1: "uno", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve",
           10: "diez", 11: "once", 12: "doce", 13: "trece"}
ORDINALES = {1: "primero", 2: "segundo", 3: "tercero", 4: "cuarto", 5: "quinto", 6: "sexto", 7: "séptimo"}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def co(x: float, decimales: int) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def signo(x: float, decimales: int) -> str:
    """+0,14 o −0,004 (con el signo menos tipográfico, como en el resto del README)."""
    return ("+" if x >= 0 else "−") + co(abs(x), decimales)


def miles(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


def pct(p: float) -> str:
    return f"{round(p * 100)} %"


def lista(nombres: list[str]) -> str:
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]


def corto(nombre: str) -> str:
    """Apellido con el que el README nombra a cada entrenador: «Alex Ferguson» → «Ferguson»."""
    return nombre.split()[-1]


def fecha_larga(iso: str) -> str:
    anio, mes, dia = (int(x) for x in iso[:10].split("-"))
    return f"{dia} de {MESES[mes - 1]} de {anio}"


def temporada(t: int) -> str:
    return f"{t}-{(t + 1) % 100:02d}"


def frase_mercado(mercado: dict, grandes: list[str]) -> str:
    """Posición de Arteta entre los grandes por puntos sobre el mercado y qué intervalos excluyen el cero."""
    a = mercado["Mikel Arteta"]
    orden = sorted(grandes + ["Mikel Arteta"], key=lambda n: -mercado[n]["sobre_mercado_pp"])
    puesto = orden.index("Mikel Arteta") + 1
    antes = [f"{corto(n)} ({signo(mercado[n]['sobre_mercado_pp'], 2)})" for n in orden[:puesto - 1]]
    despues = [corto(n) for n in orden[puesto:]]
    texto = (f"Arteta saca {signo(a['sobre_mercado_pp'], 2)} puntos por partido más de lo que implicaban las cuotas "
             f"({signo(a['por_38'], 1)} por temporada de 38 partidos), {ORDINALES[puesto]} entre los grandes")
    if antes:
        texto += f" después de {lista(antes)}"
        if despues:
            texto += f" y por delante de {lista(despues)}"
    elif despues:
        texto += f", por delante de {lista(despues)}"
    lo, hi = a["ic95"]
    otros = [corto(n) for n in grandes if mercado[n]["ic95"][0] > 0]
    texto += f". Su intervalo del 95 % ({signo(lo, 3)} a {signo(hi, 3)})"
    if lo > 0:
        texto += " excluye el cero"
        if lo < POR_POCO:
            texto += " por poco: puede volver a tocarlo con las jornadas siguientes"
        texto += (f". Con el de {lista(otros)}, son los únicos entre los grandes que lo excluyen." if otros
                  else ". Es el único entre los grandes que lo excluye.")
    else:
        texto += " incluye el cero: con estos partidos su ventaja no se distingue de la suerte."
        if otros:
            texto += f" Entre los grandes lo excluye{'n' if len(otros) > 1 else ''} el de {lista(otros)}."
    return texto


def frase_campeon(campeones: list[dict]) -> str:
    desde = sorted((c for c in campeones if c["temporada"] >= DESDE_ELO), key=lambda c: -c["elo_fin"])
    ultimo = max(desde, key=lambda c: c["temporada"])
    puesto, n = desde.index(ultimo) + 1, len(desde)
    etiqueta = "El campeón menos dominante" if puesto >= n - 1 else "El último campeón"
    return (f"**{etiqueta}:** el {ultimo['club']} de {temporada(ultimo['temporada'])} terminó la temporada con un Elo de "
            f"{miles(ultimo['elo_fin'])}, puesto {puesto} de {n} campeones desde {temporada(DESDE_ELO)}.")


def frase_simulacion(sim: dict, meta_pronostico: dict) -> str:
    en_curso, por_t = sim["temporada_en_curso"], sim["por_temporadas"]
    por_meta: dict[int, list[str]] = {}
    for quien, titulos in sim["metas"].items():
        por_meta.setdefault(titulos, []).append(quien)
    larga = max(int(t) for t in por_t)
    p = lambda temporadas, meta: pct(por_t[str(temporadas)]["p_al_menos"][str(meta)])  # noqa: E731
    return (f"**Lo que le falta:** con el pronóstico de premier-pronostico para {meta_pronostico['temporada']} "
            f"(probabilidad de título de {pct(en_curso['p_campeon'])}, datos hasta el {fecha_larga(en_curso['datos_hasta'])}), "
            f"la probabilidad de llegar a {NUMEROS[3]} títulos, los de {lista(por_meta[3])}, es de {p(3, 3)} en tres "
            f"temporadas contando la actual y de {p(larga, 3)} en {NUMEROS[larga]}; la de llegar a {NUMEROS[6]}, los de "
            f"{lista(por_meta[6])}, es de {p(larga, 6)} en {NUMEROS[larga]} temporadas.")


def seccion(r: dict, meta_pronostico: dict, hasta: str) -> str:
    g, mo, cl = r["grandes"], r["modelos"], r["clusteres"]
    grandes = g["grandes"]
    err = mo["error_cuadratico"]
    vecinos = [corto(v["entrenador"]) for v in cl["vecinos_arteta"][:3]]
    return "\n".join([
        INICIO,
        f"Cifras de `resultados/*.json` (partidos hasta el {fecha_larga(hasta)}; cambian cada semana).",
        "",
        f"- **Los grandes, por regla:** con al menos {g['regla']['min_pj']} partidos y {co(g['regla']['min_ppp'], 1)} "
        f"puntos por partido en la Premier quedan exactamente {NUMEROS[len(grandes)]}: {lista([corto(n) for n in grandes])}.",
        f"- **Elo frente al mercado:** en {miles(mo['n'])} partidos desde {mo['periodo'].split()[0]} el error cuadrático "
        f"de las cuotas es {co(err['mercado'], 3)}, el del Elo propio {co(err['elo'], 3)} y el de una constante "
        f"{co(err['constante'], 3)}.",
        f"- **Sobre el mercado:** {frase_mercado(r['mercado'], grandes)}",
        f"- {frase_campeon(r['campeones_elo'])}",
        f"- **A quién se parece:** sus vecinos más cercanos en {NUMEROS[len(cl['variables'])]} rasgos de carrera son "
        f"{lista(vecinos)}.",
        f"- {frase_simulacion(r['simulacion'], meta_pronostico)}",
        FIN,
    ])


def leer(raiz: pathlib.Path = RAIZ) -> tuple[dict, dict, str]:
    r = {n: json.loads((raiz / "resultados" / f"{n}.json").read_text(encoding="utf-8"))
         for n in ("grandes", "modelos", "mercado", "campeones_elo", "clusteres", "simulacion")}
    meta = json.loads((raiz / "entradas" / "premier_pronostico_metadata.json").read_text(encoding="utf-8"))
    with open(raiz / "publicado" / "elo_por_partido.csv", encoding="utf-8", newline="") as f:
        hasta = max(fila["fecha"] for fila in csv.DictReader(f))
    return r, meta, hasta


def actualizar(texto: str, r: dict, meta: dict, hasta: str) -> str:
    patron = re.compile(re.escape(INICIO) + r".*?" + re.escape(FIN), re.S)
    if len(patron.findall(texto)) != 1:
        raise SystemExit(f"README: se esperaba una sola sección entre {INICIO} y {FIN}")
    return patron.sub(lambda _: seccion(r, meta, hasta), texto)


def main(argv: list[str]) -> int:
    actual = README.read_text(encoding="utf-8")
    nuevo = actualizar(actual, *leer())
    if "--revisar" in argv:
        if nuevo != actual:
            print("La sección «Resultado» del README no coincide con resultados/*.json: corre python src/readme_resultado.py",
                  file=sys.stderr)
            return 1
        return 0
    if nuevo != actual:
        README.write_text(nuevo, encoding="utf-8")
        print("README: sección «Resultado» actualizada")
    else:
        print("README: la sección «Resultado» ya estaba al día")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
