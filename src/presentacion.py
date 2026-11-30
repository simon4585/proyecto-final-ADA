"""Funciones puras para preparar datos que presenta la interfaz."""


def filas_resultados(resultado) -> dict[str, list[tuple]]:
    """Convierte el resumen de la solución en filas listas para tablas."""
    tablas = {
        "rutas": [],
        "demanda": [],
        "centros": [],
    }
    if resultado is None or not getattr(resultado, "tiene_solucion", False):
        return tablas

    for (centro, zona), tipos in resultado.rutas_usadas.items():
        costo = resultado.costo_por_ruta[centro, zona]
        for tipo, cantidad in tipos.items():
            tablas["rutas"].append((centro, zona, tipo, cantidad, costo))

    for (zona, tipo), atendida in resultado.demanda_atendida.items():
        no_atendida = resultado.demanda_no_atendida[zona, tipo]
        demanda = atendida + no_atendida
        recibida = resultado.recibido_por_zona[zona][tipo]
        cobertura = 100 * atendida / demanda if demanda else 0
        tablas["demanda"].append(
            (zona, tipo, demanda, recibida, atendida,
             no_atendida, f"{cobertura:.2f}%")
        )

    for centro, cantidades in resultado.enviado_por_centro.items():
        for tipo, enviado in cantidades.items():
            restante = resultado.inventario_restante[centro][tipo]
            tablas["centros"].append((centro, tipo, enviado, restante))
    return tablas
