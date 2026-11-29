import sys
import tempfile
import json
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.datos import (
    cargar_csv,
    cargar_json,
    exportar_csv,
    guardar_json,
    validar_escenario,
)
from tests.test_modelo import escenario_base


def test_json_guarda_y_carga_el_escenario():
    escenario = escenario_base()
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "escenario.json"
        guardar_json(escenario, str(ruta))
        cargado = cargar_json(str(ruta))

    assert cargado == escenario


def test_csv_guarda_y_carga_el_escenario():
    escenario = escenario_base()
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "escenario.csv"
        exportar_csv(escenario, str(ruta))
        cargado = cargar_csv(str(ruta))

    assert cargado == escenario


def test_validacion_detecta_datos_negativos():
    escenario = escenario_base()
    escenario.centros[0].capacidad_despacho = -10
    escenario.zonas[0].demanda["Agua"] = -20

    errores = validar_escenario(escenario)

    assert any("capacidad" in error.lower() for error in errores)
    assert any("demanda" in error.lower() for error in errores)


def test_validacion_detecta_pesos_y_reservas_invalidas():
    escenario = escenario_base()
    escenario.prioridades[0].peso = 0
    escenario.centros[0].reserva["Agua"] = escenario.centros[0].inventario["Agua"] + 1

    errores = validar_escenario(escenario)

    assert any("peso" in error.lower() for error in errores)
    assert any("reserva" in error.lower() for error in errores)


def test_validacion_detecta_rutas_repetidas_y_valores_no_finitos():
    escenario = escenario_base()
    escenario.rutas.append(escenario.rutas[0])
    escenario.zonas[0].demanda["Agua"] = float("inf")

    errores = validar_escenario(escenario)

    assert any("repetida" in error.lower() for error in errores)
    assert any("demanda" in error.lower() for error in errores)


def test_json_malformado_indica_linea_y_columna():
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "mal.json"
        ruta.write_text("{\"alfa\": 0.3,", encoding="utf-8")
        with pytest.raises(ValueError, match=r"línea.*columna"):
            cargar_json(str(ruta))


def test_json_rechaza_campo_desconocido_y_faltante():
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "desconocido.json"
        ruta.write_text(json.dumps({"alfa": 0.3, "inventos": []}), encoding="utf-8")
        with pytest.raises(ValueError, match=r"Campo desconocido.*sección raíz"):
            cargar_json(str(ruta))

        ruta.write_text(json.dumps({"tipos": [{"nombre": "Agua"}]}), encoding="utf-8")
        with pytest.raises(ValueError, match=r"sección \"tipos\".*elemento 1.*indivisible"):
            cargar_json(str(ruta))


def test_json_rechaza_alfa_no_numerico_y_archivo_no_utf8():
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "alfa.json"
        ruta.write_text(json.dumps({"alfa": "medio"}), encoding="utf-8")
        with pytest.raises(ValueError, match=r"alfa.*número"):
            cargar_json(str(ruta))

        ruta.write_bytes(b'\xff\xfe')
        with pytest.raises(ValueError, match=r"UTF-8"):
            cargar_json(str(ruta))


def test_csv_sin_seccion_y_seccion_desconocida():
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "sin_seccion.csv"
        ruta.write_text("nombre,alfa\nAgua,0.3\n", encoding="utf-8")
        with pytest.raises(ValueError, match=r"columna obligatoria.*seccion"):
            cargar_csv(str(ruta))

        ruta.write_text("seccion,nombre\notro,Agua\n", encoding="utf-8")
        with pytest.raises(ValueError, match=r"Fila 2.*sección desconocida"):
            cargar_csv(str(ruta))


@pytest.mark.parametrize("valor", ["si", "Verdadero", "", "1"])
def test_csv_booleanos_son_estrictos(valor):
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "booleano.csv"
        ruta.write_text(
            "seccion,nombre,indivisible\n"
            f"tipo,Agua,{valor}\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match=r"Fila 2 \(tipo\).*True o False"):
            cargar_csv(str(ruta))


@pytest.mark.parametrize("valor", ["True", "true", "TRUE", " False "])
def test_csv_acepta_booleanos_sin_distinguir_mayusculas(valor):
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "booleano.csv"
        ruta.write_text(
            "seccion,nombre,indivisible\n"
            f"tipo,Agua,{valor}\n",
            encoding="utf-8",
        )
        assert cargar_csv(str(ruta)).tipos[0].indivisible is (valor.strip().lower() == "true")


if __name__ == "__main__":
    test_json_guarda_y_carga_el_escenario()
    test_csv_guarda_y_carga_el_escenario()
    test_validacion_detecta_datos_negativos()
    test_validacion_detecta_pesos_y_reservas_invalidas()
    test_validacion_detecta_rutas_repetidas_y_valores_no_finitos()
    print("Todas las pruebas de datos pasaron")
