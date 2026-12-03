# Proyecto final - Optimización de ayuda humanitaria

Aplicación de programación lineal entera para distribuir ayuda desde centros
hacia zonas afectadas con PuLP, HiGHS y una interfaz tkinter.

## integrantes
- Simon David Tarazona Melo - 2459421
- Karen Andrea Sanabria Gonzáles - 2459413

## Requisitos

- Python 3.11 o superior.
- Tkinter (incluido con las instalaciones habituales de Python; en Linux puede
  requerirse el paquete del sistema para Tk).
- PowerShell o terminal compatible.

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Ejecutar la aplicación

```powershell
python main.py
```

La interfaz permite cargar y guardar JSON/CSV, editar escenarios, optimizar y
consultar las tablas y gráficos de resultados.

## Ejecutar las pruebas

```powershell
python -m pytest tests
```

## Generar las instancias

```powershell
python -m src.experimentos
```

Este comando crea o actualiza los JSON de `instancias_prueba/` y el archivo
`instancias_prueba/resultados.csv`.

## Arquitectura por capas

- `src/dominio.py`: entidades de datos.
- `src/datos.py`: carga, validación de archivos y persistencia.
- `src/modelo.py`: construcción del modelo matemático.
- `src/solver.py`: ejecución de PuLP/HiGHS.
- `src/interprete.py`: lectura y resumen de la solución.
- `src/presentacion.py`: transformación pura de resultados para tablas.
- `src/interfaz.py`: interfaz gráfica tkinter.
- `src/experimentos.py`: generación y medición de instancias.

## Formato JSON

El archivo JSON debe ser un objeto con `alfa` y listas `tipos`, `prioridades`,
`centros`, `zonas` y `rutas`.

```json
{
  "alfa": 0.3,
  "tipos": [{"nombre": "Agua", "indivisible": false}],
  "prioridades": [{"nombre": "Crítica", "peso": 4, "critica": true}],
  "centros": [{
    "nombre": "C1",
    "capacidad_despacho": 100,
    "activo": true,
    "inventario": {"Agua": 100},
    "reserva": {"Agua": 10}
  }],
  "zonas": [{
    "nombre": "Z1",
    "poblacion": 500,
    "prioridad": "Crítica",
    "demanda": {"Agua": 80}
  }],
  "rutas": [{
    "origen": "C1",
    "destino": "Z1",
    "disponible": true,
    "costo": 2,
    "capacidad": 100
  }]
}
```

No se admiten campos desconocidos ni elementos incompletos. Los archivos deben
estar codificados en UTF-8.

## Formato CSV

El CSV debe tener la columna `seccion`. Las secciones son `config`, `tipo`,
`prioridad`, `centro`, `zona` y `ruta`. Los booleanos aceptan `True` o `False`
sin distinguir mayúsculas y minúsculas (por ejemplo, `TRUE` exportado por Excel).
Los mapas de inventario, reserva y demanda se representan como objetos JSON.

Ejemplo:

```csv
seccion,nombre,peso,critica,indivisible,capacidad_despacho,activo,inventario,reserva,poblacion,prioridad,demanda,origen,destino,disponible,costo,capacidad,alfa
config,,,,,,,,,,,,,,,,,0.3
tipo,Agua,,,FALSE,,,,,,,,,,,,,
prioridad,Crítica,4,TRUE,,,,,,,,,,,,,,
centro,C1,,,,100,TRUE,"{""Agua"":100}","{""Agua"":10}",,,,,,,,,
zona,Z1,,,,,,,,500,Crítica,"{""Agua"":80}",,,,,,
ruta,,,,,,,,,,,,C1,Z1,TRUE,2,100,
```
