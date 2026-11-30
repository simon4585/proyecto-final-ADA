import csv
import json
import math
from pathlib import Path

from src.dominio import Centro, Escenario, Prioridad, Ruta, TipoAyuda, Zona


def _numero_valido(valor) -> bool:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    try:
        return math.isfinite(valor)
    except OverflowError:
        return False


def validar_escenario(escenario: Escenario) -> list[str]:
    """Devuelve una lista de mensajes si el escenario tiene datos incompletos."""
    errores = []

    if not escenario.tipos:
        errores.append("Debe registrar al menos un tipo de ayuda.")
    if not escenario.prioridades:
        errores.append("Debe registrar al menos una prioridad.")
    if not escenario.centros:
        errores.append("Debe registrar al menos un centro.")
    if not escenario.zonas:
        errores.append("Debe registrar al menos una zona.")
    if not _numero_valido(escenario.alfa) or not 0 <= escenario.alfa <= 1:
        errores.append("El porcentaje mínimo alfa debe estar entre 0 y 1.")

    nombres_tipos = [tipo.nombre for tipo in escenario.tipos]
    nombres_prioridades = [prioridad.nombre for prioridad in escenario.prioridades]
    nombres_centros = [centro.nombre for centro in escenario.centros]
    nombres_zonas = [zona.nombre for zona in escenario.zonas]

    for grupo, nombres in (
        ("tipos de ayuda", nombres_tipos),
        ("prioridades", nombres_prioridades),
        ("centros", nombres_centros),
        ("zonas", nombres_zonas),
    ):
        validos = [nombre for nombre in nombres if isinstance(nombre, str)]
        if any(not nombre.strip() for nombre in validos) or len(validos) != len(nombres):
            errores.append(f"Todos los nombres de {grupo} deben estar completos.")
        if len(validos) != len(set(validos)):
            errores.append(f"Hay {grupo} con nombres repetidos.")

    for tipo in escenario.tipos:
        if not isinstance(tipo.indivisible, bool):
            errores.append(f"El dato indivisible del tipo {tipo.nombre} debe ser verdadero o falso.")

    for prioridad in escenario.prioridades:
        if not _numero_valido(prioridad.peso) or prioridad.peso <= 0:
            errores.append(f"El peso de la prioridad {prioridad.nombre} debe ser un número mayor que 0.")
        if not isinstance(prioridad.critica, bool):
            errores.append(f"El dato crítica de la prioridad {prioridad.nombre} debe ser verdadero o falso.")

    for centro in escenario.centros:
        if not _numero_valido(centro.capacidad_despacho) or centro.capacidad_despacho < 0:
            errores.append(f"La capacidad del centro {centro.nombre} no puede ser negativa.")
        if not isinstance(centro.activo, bool):
            errores.append(f"El estado del centro {centro.nombre} debe ser activo o inactivo.")
        for campo, cantidades in (
            ("inventario", centro.inventario),
            ("reserva", centro.reserva),
        ):
            if not isinstance(cantidades, dict):
                errores.append(f"El {campo} del centro {centro.nombre} debe ser una tabla de cantidades.")
                continue
            for tipo, cantidad in cantidades.items():
                if tipo not in nombres_tipos:
                    errores.append(f"El centro {centro.nombre} usa un tipo de ayuda no registrado: {tipo}.")
                if not _numero_valido(cantidad) or cantidad < 0:
                    errores.append(f"La cantidad de {campo} de {centro.nombre} debe ser un número no negativo.")
        if isinstance(centro.inventario, dict) and isinstance(centro.reserva, dict):
            for tipo, cantidad_reserva in centro.reserva.items():
                inventario = centro.inventario.get(tipo, 0)
                if (
                    _numero_valido(cantidad_reserva)
                    and _numero_valido(inventario)
                    and cantidad_reserva > inventario
                ):
                    errores.append(
                        f"La reserva de {tipo} en {centro.nombre} no puede superar su inventario."
                    )

    for zona in escenario.zonas:
        if (
            not _numero_valido(zona.poblacion)
            or zona.poblacion < 0
            or int(zona.poblacion) != zona.poblacion
        ):
            errores.append(f"La población de la zona {zona.nombre} debe ser un entero no negativo.")
        if zona.prioridad not in nombres_prioridades:
            errores.append(f"La prioridad de {zona.nombre} no está registrada.")
        if not isinstance(zona.demanda, dict):
            errores.append(f"La demanda de la zona {zona.nombre} debe ser una tabla de cantidades.")
            continue
        for tipo, cantidad in zona.demanda.items():
            if tipo not in nombres_tipos:
                errores.append(f"La zona {zona.nombre} usa un tipo de ayuda no registrado: {tipo}.")
            if not _numero_valido(cantidad) or cantidad < 0:
                errores.append(f"La demanda de {zona.nombre} debe ser un número no negativo.")

    rutas_vistas = set()
    for ruta in escenario.rutas:
        if ruta.origen not in nombres_centros:
            errores.append(f"La ruta tiene un centro inexistente: {ruta.origen}.")
        if ruta.destino not in nombres_zonas:
            errores.append(f"La ruta tiene una zona inexistente: {ruta.destino}.")
        par = (ruta.origen, ruta.destino)
        if par in rutas_vistas:
            errores.append(f"La ruta {ruta.origen}-{ruta.destino} está repetida.")
        rutas_vistas.add(par)
        if not isinstance(ruta.disponible, bool):
            errores.append(f"El estado de la ruta {ruta.origen}-{ruta.destino} debe ser disponible o bloqueada.")
        if not _numero_valido(ruta.costo) or ruta.costo < 0:
            errores.append(f"La ruta {ruta.origen}-{ruta.destino} tiene costo negativo.")
        if not _numero_valido(ruta.capacidad) or ruta.capacidad < 0:
            errores.append(f"La ruta {ruta.origen}-{ruta.destino} tiene capacidad negativa.")

    return errores


def guardar_json(escenario: Escenario, ruta: str):
    datos = {
        "alfa": escenario.alfa,
        "tipos": [
            {"nombre": tipo.nombre, "indivisible": tipo.indivisible}
            for tipo in escenario.tipos
        ],
        "prioridades": [
            {"nombre": prioridad.nombre, "peso": prioridad.peso, "critica": prioridad.critica}
            for prioridad in escenario.prioridades
        ],
        "centros": [
            {
                "nombre": centro.nombre,
                "capacidad_despacho": centro.capacidad_despacho,
                "activo": centro.activo,
                "inventario": centro.inventario,
                "reserva": centro.reserva,
            }
            for centro in escenario.centros
        ],
        "zonas": [
            {
                "nombre": zona.nombre,
                "poblacion": zona.poblacion,
                "prioridad": zona.prioridad,
                "demanda": zona.demanda,
            }
            for zona in escenario.zonas
        ],
        "rutas": [
            {
                "origen": ruta.origen,
                "destino": ruta.destino,
                "disponible": ruta.disponible,
                "costo": ruta.costo,
                "capacidad": ruta.capacidad,
            }
            for ruta in escenario.rutas
        ],
    }
    Path(ruta).write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def cargar_json(ruta: str) -> Escenario:
    try:
        texto = Path(ruta).read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"El archivo no está codificado en UTF-8: {ruta}") from error
    except OSError:
        raise
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"JSON mal formado en línea {error.lineno}, columna {error.colno}: {error.msg}"
        ) from error
    if not isinstance(datos, dict):
        raise ValueError("El JSON debe contener un objeto en la sección raíz.")

    secciones = {
        "tipos": ("nombre", "indivisible"),
        "prioridades": ("nombre", "peso", "critica"),
        "centros": ("nombre", "capacidad_despacho", "activo", "inventario", "reserva"),
        "zonas": ("nombre", "poblacion", "prioridad", "demanda"),
        "rutas": ("origen", "destino", "disponible", "costo", "capacidad"),
    }
    for clave in datos:
        if clave not in {"alfa", *secciones}:
            raise ValueError(f"Campo desconocido en la sección raíz: \"{clave}\".")
    if "alfa" in datos:
        if isinstance(datos["alfa"], bool) or not isinstance(datos["alfa"], (int, float)):
            raise ValueError("El campo alfa debe ser un número.")
    for seccion, campos in secciones.items():
        elementos = datos.get(seccion, [])
        if not isinstance(elementos, list):
            raise ValueError(f"La sección \"{seccion}\" debe ser una lista.")
        for indice, elemento in enumerate(elementos, start=1):
            if not isinstance(elemento, dict):
                raise ValueError(
                    f"Campo faltante o elemento inválido en la sección \"{seccion}\", elemento {indice}."
                )
            for clave in elemento:
                if clave not in campos:
                    raise ValueError(
                        f"Campo desconocido en la sección \"{seccion}\", elemento {indice}: \"{clave}\"."
                    )
            for campo in campos:
                if campo not in elemento:
                    raise ValueError(
                        f"Campo faltante en la sección \"{seccion}\", elemento {indice}: \"{campo}\"."
                    )
    try:
        return Escenario(
            alfa=float(datos.get("alfa", 0.3)),
            tipos=[TipoAyuda(**tipo) for tipo in datos.get("tipos", [])],
            prioridades=[Prioridad(**prioridad) for prioridad in datos.get("prioridades", [])],
            centros=[Centro(**centro) for centro in datos.get("centros", [])],
            zonas=[Zona(**zona) for zona in datos.get("zonas", [])],
            rutas=[Ruta(**ruta) for ruta in datos.get("rutas", [])],
        )
    except (TypeError, KeyError, AttributeError, ValueError) as error:
        if isinstance(error, ValueError):
            raise
        raise ValueError(f"Error en los datos del JSON: {error}") from error


def exportar_csv(escenario: Escenario, ruta: str):
    """Exporta todas las entidades en un único CSV con una columna 'seccion'."""
    columnas = [
        "seccion", "nombre", "peso", "critica", "indivisible",
        "capacidad_despacho", "activo", "inventario", "reserva",
        "poblacion", "prioridad", "demanda", "origen", "destino",
        "disponible", "costo", "capacidad", "alfa",
    ]
    filas = [
        {"seccion": "config", "alfa": escenario.alfa},
        *({"seccion": "tipo", "nombre": t.nombre, "indivisible": t.indivisible}
          for t in escenario.tipos),
        *({"seccion": "prioridad", "nombre": p.nombre, "peso": p.peso, "critica": p.critica}
          for p in escenario.prioridades),
        *({"seccion": "centro", "nombre": c.nombre,
           "capacidad_despacho": c.capacidad_despacho, "activo": c.activo,
           "inventario": json.dumps(c.inventario, ensure_ascii=False),
           "reserva": json.dumps(c.reserva, ensure_ascii=False)}
          for c in escenario.centros),
        *({"seccion": "zona", "nombre": z.nombre, "poblacion": z.poblacion,
           "prioridad": z.prioridad, "demanda": json.dumps(z.demanda, ensure_ascii=False)}
          for z in escenario.zonas),
        *({"seccion": "ruta", "origen": r.origen, "destino": r.destino,
           "disponible": r.disponible, "costo": r.costo, "capacidad": r.capacidad}
          for r in escenario.rutas),
    ]
    with open(ruta, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas)


def cargar_csv(ruta: str) -> Escenario:
    try:
        archivo = open(ruta, newline="", encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"El archivo no está codificado en UTF-8: {ruta}") from error
    with archivo:
        try:
            lector = csv.DictReader(archivo)
            if not lector.fieldnames or "seccion" not in lector.fieldnames:
                raise ValueError('El CSV no contiene la columna obligatoria "seccion".')
            columnas_permitidas = set([
                "seccion", "nombre", "peso", "critica", "indivisible",
                "capacidad_despacho", "activo", "inventario", "reserva",
                "poblacion", "prioridad", "demanda", "origen", "destino",
                "disponible", "costo", "capacidad", "alfa",
            ])
            desconocidas = [campo for campo in lector.fieldnames if campo not in columnas_permitidas]
            if desconocidas:
                raise ValueError(
                    f"Campo desconocido en la sección CSV: \"{desconocidas[0]}\"."
                )
            escenario = Escenario()
            for numero_fila, fila in enumerate(lector, start=2):
                try:
                    seccion = (fila.get("seccion") or "").strip()
                    etiqueta = f"Fila {numero_fila}"
                    if seccion:
                        etiqueta += f" ({seccion})"
                    if seccion not in {"config", "tipo", "prioridad", "centro", "zona", "ruta"}:
                        raise ValueError(f"{etiqueta}: sección desconocida \"{seccion}\".")

                    def texto(campo):
                        valor = fila.get(campo)
                        if valor is None or not str(valor).strip():
                            raise ValueError(f"{etiqueta}: campo faltante \"{campo}\".")
                        return str(valor).strip()

                    def numero(campo):
                        valor = texto(campo)
                        try:
                            resultado = float(valor)
                        except (TypeError, ValueError) as error:
                            raise ValueError(f"{etiqueta}: el campo \"{campo}\" debe ser un número.") from error
                        if not math.isfinite(resultado):
                            raise ValueError(f"{etiqueta}: el campo \"{campo}\" debe ser un número finito.")
                        return resultado

                    def booleano(campo):
                        valor = fila.get(campo)
                        valor = "" if valor is None else str(valor).strip().lower()
                        if valor not in {"true", "false"}:
                            raise ValueError(
                                f"{etiqueta}: el campo \"{campo}\" debe ser True o False."
                            )
                        return valor == "true"

                    def mapa_json(campo):
                        valor = texto(campo)
                        try:
                            resultado = json.loads(valor)
                        except json.JSONDecodeError as error:
                            raise ValueError(
                                f"{etiqueta}: el campo \"{campo}\" no contiene JSON válido "
                                f"(línea {error.lineno}, columna {error.colno})."
                            ) from error
                        if not isinstance(resultado, dict):
                            raise ValueError(f"{etiqueta}: el campo \"{campo}\" debe contener un mapa.")
                        return resultado

                    if seccion == "config":
                        escenario.alfa = numero("alfa")
                    elif seccion == "tipo":
                        escenario.tipos.append(TipoAyuda(texto("nombre"), booleano("indivisible")))
                    elif seccion == "prioridad":
                        escenario.prioridades.append(Prioridad(
                            texto("nombre"), numero("peso"), booleano("critica")
                        ))
                    elif seccion == "centro":
                        escenario.centros.append(Centro(
                            texto("nombre"), numero("capacidad_despacho"), booleano("activo"),
                            mapa_json("inventario"), mapa_json("reserva"),
                        ))
                    elif seccion == "zona":
                        poblacion = numero("poblacion")
                        if not poblacion.is_integer():
                            raise ValueError(f"{etiqueta}: el campo \"poblacion\" debe ser entero.")
                        escenario.zonas.append(Zona(
                            texto("nombre"), int(poblacion),
                            texto("prioridad"), mapa_json("demanda"),
                        ))
                    elif seccion == "ruta":
                        escenario.rutas.append(Ruta(
                            texto("origen"), texto("destino"), booleano("disponible"),
                            numero("costo"), numero("capacidad"),
                        ))
                except (ValueError, TypeError, KeyError, AttributeError) as error:
                    if isinstance(error, ValueError) and str(error).startswith("Fila "):
                        raise
                    raise ValueError(f"{etiqueta}: {error}") from error
        except UnicodeDecodeError as error:
            raise ValueError(f"El archivo no está codificado en UTF-8: {ruta}") from error
    return escenario