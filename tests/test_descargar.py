"""Pruebas de src/descargar.py sin red: la descarga debe ser ligera, como pide la política de football-data.co.uk.

Con las temporadas cerradas ya en la caché, la corrida semanal pide a football-data solo la temporada en curso,
y las que dispara un push (BAJAR_EN_CURSO=0) no piden nada que ya esté en la caché.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import descargar  # noqa: E402


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    """Carpeta de crudos temporal, sin pausas y con las peticiones registradas en vez de enviadas."""
    pedidas = []

    def bajar(url, destino, intentos=3):
        pedidas.append(url)
        with open(destino, "wb") as f:
            f.write(b"Div,Date,HomeTeam\n")
        return 18

    monkeypatch.setattr(descargar, "RAW", str(tmp_path / "raw"))
    monkeypatch.setattr(descargar, "bajar", bajar)
    monkeypatch.setattr(descargar.time, "sleep", lambda s: None)
    monkeypatch.delenv("BAJAR_EN_CURSO", raising=False)
    return tmp_path / "raw", pedidas


def _de_football_data(pedidas):
    return [u for u in pedidas if "football-data.co.uk" in u]


def test_codigos_de_temporada():
    t = dict((a, cod) for cod, a in descargar.temporadas(2026))
    assert t[1993] == "9394" and t[1999] == "9900" and t[2000] == "0001" and t[2026] == "2627"
    assert min(t) == 1993 and max(t) == 2026 and len(t) == 34


def test_primera_corrida_baja_todo(entorno):
    raw, pedidas = entorno
    descargar.main(hasta=2026)
    assert len(_de_football_data(pedidas)) == 34
    assert _de_football_data(pedidas)[-1] == "https://www.football-data.co.uk/mmz4281/2627/E0.csv"
    assert (raw / "football-data" / "E0_1993.csv").exists()
    assert any("wikipedia.org" in u for u in pedidas)


def test_con_la_cache_llena_solo_pide_la_temporada_en_curso(entorno):
    raw, pedidas = entorno
    descargar.main(hasta=2026)
    pedidas.clear()
    descargar.main(hasta=2026)
    assert _de_football_data(pedidas) == ["https://www.football-data.co.uk/mmz4281/2627/E0.csv"]


def test_un_push_no_vuelve_a_pedir_la_temporada_en_curso(entorno, monkeypatch):
    raw, pedidas = entorno
    descargar.main(hasta=2026)
    pedidas.clear()
    monkeypatch.setenv("BAJAR_EN_CURSO", "0")
    descargar.main(hasta=2026)
    assert _de_football_data(pedidas) == []
    # pero si la caché no la tiene, la baja
    (raw / "football-data" / "E0_2026.csv").unlink()
    descargar.main(hasta=2026)
    assert _de_football_data(pedidas) == ["https://www.football-data.co.uk/mmz4281/2627/E0.csv"]
    # y el argumento manda sobre la variable de entorno
    pedidas.clear()
    descargar.main(hasta=2026, en_curso=True)
    assert _de_football_data(pedidas) == ["https://www.football-data.co.uk/mmz4281/2627/E0.csv"]


def test_vuelve_a_pedir_las_cerradas_que_faltan_o_quedaron_vacias(entorno):
    raw, pedidas = entorno
    descargar.main(hasta=2026)
    (raw / "football-data" / "E0_2003.csv").unlink()
    (raw / "football-data" / "E0_2010.csv").write_bytes(b"")
    pedidas.clear()
    descargar.main(hasta=2026)
    assert _de_football_data(pedidas) == [
        "https://www.football-data.co.uk/mmz4281/0304/E0.csv",
        "https://www.football-data.co.uk/mmz4281/1011/E0.csv",
        "https://www.football-data.co.uk/mmz4281/2627/E0.csv",
    ]


def test_bajar_no_deja_archivo_si_falla(tmp_path, monkeypatch):
    def falla(req, timeout):
        raise OSError("sin red")

    monkeypatch.setattr(descargar.urllib.request, "urlopen", falla)
    monkeypatch.setattr(descargar.time, "sleep", lambda s: None)
    destino = tmp_path / "E0_2026.csv"
    with pytest.raises(SystemExit, match="No se pudo bajar"):
        descargar.bajar("https://www.football-data.co.uk/mmz4281/2627/E0.csv", str(destino), intentos=2)
    assert not destino.exists()  # un archivo vacío haría creer a la siguiente corrida que la temporada ya está


def test_bajar_identifica_el_proyecto(tmp_path, monkeypatch):
    vistos = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"abc"

    def urlopen(req, timeout):
        vistos.append(req.get_header("User-agent"))
        return Resp()

    monkeypatch.setattr(descargar.urllib.request, "urlopen", urlopen)
    assert descargar.bajar("https://example.org/x.csv", str(tmp_path / "x.csv")) == 3
    assert "arsenal-arteta" in vistos[0]


def test_una_descarga_que_falla_al_escribir_no_toca_la_copia_de_la_cache(tmp_path, monkeypatch):
    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"Div,Date,HomeTeam\nE0,01/01/2027,Arsenal\n"

    def replace_falla(src, dst):
        raise OSError("disco lleno")

    monkeypatch.setattr(descargar.urllib.request, "urlopen", lambda req, timeout: Resp())
    monkeypatch.setattr(descargar.time, "sleep", lambda s: None)
    monkeypatch.setattr(descargar.os, "replace", replace_falla)
    destino = tmp_path / "E0_2026.csv"
    destino.write_bytes(b"copia buena de la semana pasada")
    with pytest.raises(SystemExit):
        descargar.bajar("https://www.football-data.co.uk/mmz4281/2627/E0.csv", str(destino), intentos=2)
    assert destino.read_bytes() == b"copia buena de la semana pasada"
    assert not (tmp_path / "E0_2026.csv.parcial").exists()
