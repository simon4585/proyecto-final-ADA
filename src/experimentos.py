import csv
import math
from statistics import median
from pathlib import Path

from src.datos import guardar_json, validar_escenario
from src.dominio import Centro, Escenario, Prioridad, Ruta, TipoAyuda, Zona
from src.interprete import interpretar
from src.modelo import construir_modelo
from src.solver import ejecutar_solver

REPETICIONES_MEDICION = 5


def crear_instancias_prueba() -> dict[str, Escenario]:
    """Crea escenarios que cumplen los tamaños mínimos del proyecto."""
    configuraciones = {
        "pequena": (3, 4, ["Agua", "Alimentos", "Kits de aseo"]),
        "mediana": (5, 12, [
            "Agua", "Alimentos", "Kits de aseo", "Kits de cocina", "Kits de descanso",
        ]),
        "grande": (10, 30, [
            "Agua", "Alimentos", "Kits de aseo", "Kits de cocina", "Kits de descanso",
            "Kits primera infancia",
        ]),
        "estres": (20, 60, [
            "Agua", "Alimentos", "Kits de aseo", "Kits de cocina", "Kits de descanso",
            "Kits primera infancia", "Medicinas", "Mantas",
        ]),
        "suficiente": (4, 8, ["Agua", "Alimentos", "Kits de aseo", "Medicinas"]),
    }
    escenarios = {}

    for nombre, (cantidad_centros, cantidad_zonas, nombres_tipos) in configuraciones.items():
        tipos = [
            TipoAyuda(nombre_tipo, indivisible=nombre_tipo.startswith("Kits"))
            for nombre_tipo in nombres_tipos
        ]
        prioridades = [
            Prioridad("Crítica", peso=4, critica=True),
            Prioridad("Alta", peso=3),
            Prioridad("Media", peso=2),
            Prioridad("Baja", peso=1),
        ]
        centros = []
        for indice in range(cantidad_centros):
            if nombre == "suficiente":
                inventario = {
                    tipo.nombre: 240 + indice * 35 + tipo_indice * 20
                    for tipo_indice, tipo in enumerate(tipos)
                }
            elif nombre in {"mediana", "grande", "estres"}:
                activo = not (
                    (cantidad_centros >= 10 and indice == cantidad_centros - 1)
                    or (nombre == "mediana" and indice == 2)
                )
                indices_activos = [
                    i for i in range(cantidad_centros)
                    if not (
                        (cantidad_centros >= 10 and i == cantidad_centros - 1)
                        or (nombre == "mediana" and i == 2)
                    )
                ]
                peso_centro = 1 + ((indice * 3) % 5) * 0.08
                suma_pesos = sum(1 + ((i * 3) % 5) * 0.08 for i in indices_activos)
                inventario = {}
                for tipo_indice, tipo in enumerate(tipos):
                    demanda_tipo = sum(
                        20 + ((zona_indice * 7 + tipo_indice * 11) % 16)
                        for zona_indice in range(cantidad_zonas)
                    )
                    reserva_tipo = 2 if indice % 3 == 1 else 0
                    if activo:
                        disponible = demanda_tipo * 0.65 * peso_centro / suma_pesos
                    else:
                        disponible = 0
                    cantidad = disponible + reserva_tipo
                    inventario[tipo.nombre] = (
                        math.floor(cantidad)
                        if tipo.indivisible
                        else round(cantidad, 2)
                    )
            else:
                inventario = {
                    tipo.nombre: 20 + ((indice * 5 + tipo_indice * 3) % 11)
                    for tipo_indice, tipo in enumerate(tipos)
                }
            reserva = {
                tipo.nombre: 2
                for tipo in tipos
                if indice % 3 == 1
            }
            centros.append(Centro(
                nombre=f"C{indice + 1}",
                capacidad_despacho=(
                    250 + indice * 40
                    if nombre == "suficiente"
                    else round(
                        sum(inventario.values()) * (0.85 + 0.03 * (indice % 4)),
                        2,
                    )
                    if nombre in {"mediana", "grande", "estres"}
                    else 45 + ((indice * 30) % 90)
                ),
                activo=not (
                    (cantidad_centros >= 10 and indice == cantidad_centros - 1)
                    or (nombre == "mediana" and indice == 2)
                ),
                inventario=inventario,
                reserva=reserva,
            ))

        zonas = []
        for indice in range(cantidad_zonas):
            if indice % 4 == 0:
                prioridad = "Crítica"
            elif indice % 2 == 1:
                prioridad = "Alta"
            elif indice % 4 == 2:
                prioridad = "Media"
            else:
                prioridad = "Baja"
            demanda = {
                tipo.nombre: 20 + ((indice * 7 + tipo_indice * 11) % 16)
                for tipo_indice, tipo in enumerate(tipos)
            }
            zonas.append(Zona(
                nombre=f"Z{indice + 1}",
                poblacion=500 + indice * 100,
                prioridad=prioridad,
                demanda=demanda,
            ))

        rutas = [
            Ruta(
                origen=centro.nombre,
                destino=zona.nombre,
                disponible=not (
                    (centro_indice + zona_indice) % 7 == 0
                    or (centro_indice == 0 and zona_indice == 1)
                ),
                costo=1 + ((centro_indice + zona_indice) % 5),
                capacidad=(
                    40 + ((centro_indice * 13 + zona_indice * 7) % 61)
                    if nombre != "suficiente"
                    else 250 + ((centro_indice * 25 + zona_indice * 11) % 150)
                ),
            )
            for centro_indice, centro in enumerate(centros)
            for zona_indice, zona in enumerate(zonas)
        ]
        escenarios[nombre] = Escenario(
            centros=centros,
            zonas=zonas,
            tipos=tipos,
            prioridades=prioridades,
            rutas=rutas,
            alfa=0.3,
        )

    return escenarios


def _observaciones(escenario: Escenario, resumen) -> str:
    demanda_total = sum(sum(zona.demanda.values()) for zona in escenario.zonas)
    oferta_utilizable = sum(
        max(0, centro.inventario.get(tipo.nombre, 0) - centro.reserva.get(tipo.nombre, 0))
        for centro in escenario.centros if centro.activo
        for tipo in escenario.tipos
    )
    rutas_bloqueadas = sum(not ruta.disponible for ruta in escenario.rutas)
    centros_inactivos = sum(not centro.activo for centro in escenario.centros)
    centros_con_reserva = sum(bool(centro.reserva) for centro in escenario.centros)
    despachos_agotados = sum(
        sum(resumen.enviado_por_centro[centro.nombre].values())
        >= centro.capacidad_despacho - 1e-6
        for centro in escenario.centros
    )
    rutas_al_limite = sum(
        sum(cantidades.values()) >= escenario.ruta_entre(centro, zona).capacidad - 1e-6
        for (centro, zona), cantidades in resumen.rutas_usadas.items()
    )

    observaciones = []
    if oferta_utilizable < demanda_total:
        observaciones.append(
            f"escasez: oferta utilizable {oferta_utilizable:g} < demanda {demanda_total:g}"
        )
    else:
        observaciones.append("la oferta utilizable alcanza la demanda total")
    observaciones.append(
        f"{rutas_bloqueadas} de {len(escenario.rutas)} rutas bloqueadas"
    )
    if centros_inactivos:
        observaciones.append(f"{centros_inactivos} centro(s) inactivo(s)")
    if centros_con_reserva:
        observaciones.append(f"{centros_con_reserva} centro(s) con reserva")
    observaciones.append(f"despacho agotado en {despachos_agotados} centro(s)")
    observaciones.append(f"{rutas_al_limite} ruta(s) a capacidad máxima")

    zonas_criticas = [
        zona.nombre for zona in escenario.zonas
        if escenario.prioridad_de(zona).critica
    ]
    if zonas_criticas:
        cobertura_minima = min(
            resumen.cobertura_por_zona.get(zona, 0) for zona in zonas_criticas
        )
        observaciones.append(
            f"cobertura mínima en zonas críticas {cobertura_minima:.1f}%"
        )
    return "; ".join(observaciones)


def generar_resultados(carpeta: str | Path = "instancias_prueba") -> list[dict]:
    """Guarda los escenarios y las métricas solicitadas en el proyecto."""
    destino = Path(carpeta)
    destino.mkdir(parents=True, exist_ok=True)
    resultados = []

    for nombre, escenario in crear_instancias_prueba().items():
        errores = validar_escenario(escenario)
        if errores:
            raise ValueError(f"Instancia {nombre} inválida: {'; '.join(errores)}")

        guardar_json(escenario, str(destino / f"{nombre}.json"))
        tiempos = []
        for _ in range(REPETICIONES_MEDICION):
            modelo = construir_modelo(escenario)
            solucion = ejecutar_solver(modelo)
            tiempos.append(solucion.tiempo)
        resumen = interpretar(modelo, solucion)
        resultado = {
            "instancia": nombre,
            "centros": len(escenario.centros),
            "zonas": len(escenario.zonas),
            "tipos": len(escenario.tipos),
            "estado": resumen.estado,
            "variables": resumen.num_variables,
            "restricciones": resumen.num_restricciones,
            "tiempo_segundos": median(tiempos),
            "repeticiones_tiempo": REPETICIONES_MEDICION,
            "objetivo": resumen.valor_objetivo,
            "cobertura_porcentaje": resumen.cobertura_global,
            "demanda_total": resumen.demanda_total,
            "demanda_no_atendida": resumen.demanda_no_atendida_total,
            "costo_total": resumen.costo_total,
            "observaciones": _observaciones(escenario, resumen),
        }
        resultados.append(resultado)

    archivo_resultados = destino / "resultados.csv"
    columnas = [
        "instancia", "centros", "zonas", "tipos", "estado", "variables",
        "restricciones", "tiempo_segundos", "objetivo", "cobertura_porcentaje",
        "demanda_total", "demanda_no_atendida", "costo_total", "observaciones",
        "repeticiones_tiempo",
    ]
    with archivo_resultados.open("w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(resultados)

    return resultados


if __name__ == "__main__":
    for resultado in generar_resultados():
        print(
            f"{resultado['instancia']}: estado={resultado['estado']}, "
            f"centros={resultado['centros']}, zonas={resultado['zonas']}, "
            f"tipos={resultado['tipos']}, "
            f"variables={resultado['variables']}, "
            f"restricciones={resultado['restricciones']}, "
            f"tiempo={resultado['tiempo_segundos']:.4f}s, "
            f"objetivo={resultado['objetivo']}, "
            f"cobertura={resultado['cobertura_porcentaje']:.2f}%, "
            f"demanda no atendida={resultado['demanda_no_atendida']:g}, "
            f"observaciones={resultado['observaciones']}"
        )
