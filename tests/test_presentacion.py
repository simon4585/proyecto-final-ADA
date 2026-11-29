from types import SimpleNamespace

from src.presentacion import filas_resultados


def test_filas_resultados_no_requiere_tk():
    resultado = SimpleNamespace(
        tiene_solucion=True,
        rutas_usadas={("C1", "Z1"): {"Agua": 50}},
        costo_por_ruta={("C1", "Z1"): 2},
        demanda_atendida={("Z1", "Agua"): 50},
        demanda_no_atendida={("Z1", "Agua"): 30},
        recibido_por_zona={"Z1": {"Agua": 50}},
        enviado_por_centro={"C1": {"Agua": 50}},
        inventario_restante={"C1": {"Agua": 50}},
    )
    filas = filas_resultados(resultado)
    assert filas["rutas"] == [("C1", "Z1", "Agua", 50, 2)]
    assert filas["demanda"][0][:6] == ("Z1", "Agua", 80, 50, 50, 30)
    assert filas["centros"] == [("C1", "Agua", 50, 50)]
