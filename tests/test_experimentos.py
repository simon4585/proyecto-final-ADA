import csv
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.experimentos import crear_instancias_prueba, generar_resultados
from src.datos import cargar_json
from src.modelo import construir_modelo


def test_instancias_tienen_tamanos_diferentes():
    instancias = crear_instancias_prueba()

    assert list(instancias) == ["pequena", "mediana", "grande", "estres", "suficiente"]
    assert len(instancias["pequena"].zonas) < len(instancias["mediana"].zonas)
    assert len(instancias["mediana"].zonas) < len(instancias["grande"].zonas)
    assert len(instancias["grande"].zonas) < len(instancias["estres"].zonas)

    minima = {
        "pequena": (2, 3, 2),
        "mediana": (4, 8, 4),
        "grande": (8, 20, 6),
    }
    for nombre, (centros_min, zonas_min, tipos_min) in minima.items():
        escenario = instancias[nombre]
        assert len(escenario.centros) >= centros_min
        assert len(escenario.zonas) >= zonas_min
        assert len(escenario.tipos) >= tipos_min
    assert any(not centro.activo for centro in instancias["mediana"].centros)
    for escenario in instancias.values():
        assert any(not ruta.disponible for ruta in escenario.rutas)
        assert any(centro.reserva for centro in escenario.centros)
        assert any(tipo.indivisible for tipo in escenario.tipos)
        assert len({ruta.capacidad for ruta in escenario.rutas}) > 1
        pares_demanda = sum(
            cantidad > 0
            for zona in escenario.zonas
            for cantidad in zona.demanda.values()
        )
        zonas_criticas = sum(
            escenario.prioridad_de(zona).critica for zona in escenario.zonas
        )
        modelo = construir_modelo(escenario)
        assert modelo.num_variables == pares_demanda * (len(escenario.centros) + 1)
        assert modelo.num_restricciones == (
            len(escenario.centros) * len(escenario.tipos)
            + len(escenario.centros)
            + len(escenario.centros) * len(escenario.zonas)
            + pares_demanda
            + zonas_criticas * len(escenario.tipos)
        )
    for nombre in ("mediana", "grande", "estres"):
        escenario = instancias[nombre]
        tipos_indivisibles = {
            tipo.nombre for tipo in escenario.tipos if tipo.indivisible
        }
        assert all(
            (
                cantidad == math.floor(cantidad)
                if tipo in tipos_indivisibles
                else cantidad == round(cantidad, 2)
            )
            for centro in escenario.centros
            for tipo, cantidad in centro.inventario.items()
        )
        assert all(
            centro.capacidad_despacho == round(centro.capacidad_despacho, 2)
            for centro in escenario.centros
        )
        demanda = sum(sum(z.demanda.values()) for z in escenario.zonas)
        oferta = sum(
            max(0, c.inventario.get(t.nombre, 0) - c.reserva.get(t.nombre, 0))
            for c in escenario.centros if c.activo
            for t in escenario.tipos
        )
        assert 0.5 <= oferta / demanda <= 0.8
    demanda = sum(sum(z.demanda.values()) for z in instancias["suficiente"].zonas)
    oferta = sum(
        max(0, c.inventario.get(t.nombre, 0) - c.reserva.get(t.nombre, 0))
        for c in instancias["suficiente"].centros if c.activo
        for t in instancias["suficiente"].tipos
    )
    assert oferta >= demanda


def test_generacion_guarda_datos_y_metricas():
    with tempfile.TemporaryDirectory() as carpeta:
        resultados = generar_resultados(carpeta)
        ruta = Path(carpeta)

        assert len(resultados) == 5
        assert all(r["repeticiones_tiempo"] == 5 for r in resultados)
        assert all(resultado["estado"] == "Optimal" for resultado in resultados)
        assert all(resultado["variables"] > 0 for resultado in resultados)
        assert all(resultado["restricciones"] > 0 for resultado in resultados)
        assert all(resultado["objetivo"] is not None for resultado in resultados)
        assert all(resultado["demanda_total"] > 0 for resultado in resultados)
        assert all(resultado["observaciones"] for resultado in resultados)
        assert any("ruta(s) a capacidad máxima" in r["observaciones"] for r in resultados)
        assert (ruta / "pequena.json").exists()
        assert (ruta / "mediana.json").exists()
        assert (ruta / "grande.json").exists()
        assert (ruta / "estres.json").exists()
        assert (ruta / "suficiente.json").exists()
        assert (ruta / "resultados.csv").exists()

        with (ruta / "resultados.csv").open(newline="", encoding="utf-8") as archivo:
            filas = list(csv.DictReader(archivo))
        columnas = {
            "variables", "restricciones", "tiempo_segundos", "objetivo",
            "cobertura_porcentaje", "demanda_no_atendida", "observaciones",
        }
        assert len(filas) == 5
        assert columnas.issubset(filas[0])


def test_instancias_guardadas_coinciden_con_generador():
    generadas = crear_instancias_prueba()
    for nombre, generada in generadas.items():
        guardada = cargar_json(str(Path("instancias_prueba") / f"{nombre}.json"))
        assert guardada == generada


if __name__ == "__main__":
    test_instancias_tienen_tamanos_diferentes()
    test_generacion_guarda_datos_y_metricas()
    print("Todas las pruebas de experimentos pasaron")
