import csv
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("tkinter")

from src import interfaz
from src.dominio import Centro, Escenario, Prioridad, Ruta, TipoAyuda, Zona
from src.interfaz import Aplicacion


class EntradaFalsa:
    def __init__(self, valor=""):
        self.valor = valor

    def get(self):
        return self.valor

    def delete(self, *args):
        self.valor = ""

    def insert(self, *args):
        self.valor = args[-1]


class TablaFalsa:
    def __init__(self):
        self.filas = {}

    def get_children(self):
        return list(self.filas)

    def delete(self, fila):
        self.filas.pop(fila, None)

    def insert(self, padre, posicion, iid=None, values=()):
        iid = iid or str(len(self.filas))
        self.filas[iid] = values
        return iid

    def selection(self):
        return ()

    def item(self, iid, campo=None):
        return self.filas.get(iid, ())


class ComboFalsa(dict):
    pass


class EtiquetaFalsa:
    def __init__(self):
        self.text = ""

    def config(self, **kwargs):
        self.text = kwargs.get("text", self.text)


class TextoFalso:
    def __init__(self):
        self.value = ""

    def delete(self, *args):
        self.value = ""

    def insert(self, indice, texto):
        self.value = texto


class CuadernoFalso:
    def __init__(self):
        self.tab = None

    def select(self, tab):
        self.tab = tab


def escenario_valido():
    return Escenario(
        tipos=[TipoAyuda("Agua")],
        prioridades=[Prioridad("Crítica", 4, True)],
        centros=[Centro("C1", 100, True, {"Agua": 20}, {})],
        zonas=[Zona("Z1", 10, "Crítica", {"Agua": 10})],
        rutas=[Ruta("C1", "Z1", True, 2, 20)],
    )


def test_alfa_se_conserva_al_refrescar_sin_carga_nueva():
    app = Aplicacion.__new__(Aplicacion)
    app.escenario = escenario_valido()
    app.escenario.alfa = 0.5
    app.escenario.centros[0].activo = False
    app.escenario.centros[0].capacidad_despacho = 192.67266949152543
    app.escenario.centros[0].inventario["Agua"] = 45.99576271186441
    app.escenario.rutas[0].disponible = True
    app._cargar_alfa_en_campo = False
    app.alfa = EntradaFalsa("0.5")
    app.lista_tipos = TablaFalsa()
    app.lista_prioridades = TablaFalsa()
    app.lista_centros = TablaFalsa()
    app.lista_zonas = TablaFalsa()
    app.lista_rutas = TablaFalsa()
    app.ruta_origen = ComboFalsa()
    app.ruta_destino = ComboFalsa()
    app.zona_prioridad = ComboFalsa()
    app.ajustar_columnas = lambda tabla: None
    app.actualizar_aviso_resultado = lambda: None

    app.ruta_origen["values"] = []
    app.ruta_destino["values"] = []
    app.zona_prioridad["values"] = []
    app.refrescar_todo()

    assert app.escenario.alfa == 0.5
    assert app.alfa.get() == "0.5"
    assert app.lista_tipos.filas["0"] == ("Agua", "No")
    assert app.lista_prioridades.filas["0"] == ("Crítica", "4", "Sí")
    assert app.lista_centros.filas["0"][2] == "No"
    assert app.lista_centros.filas["0"][1] == "192.67"
    assert app.lista_centros.filas["0"][3] == "Agua=46"
    assert app.lista_rutas.filas["0"][2] == "Sí"


def test_editar_tipo_numerico_usa_indice_iid():
    app = Aplicacion.__new__(Aplicacion)
    app.escenario = Escenario(tipos=[
        TipoAyuda("001", True),
        TipoAyuda("2", False),
    ])
    app.lista_tipos = TablaFalsa()
    app.lista_tipos.selection = lambda: ("0",)
    app.cancelar_edicion = lambda: setattr(app, "tipo_editando", None)
    app.tipo_editando = None
    app.tipo_nombre = EntradaFalsa()
    app.tipo_indivisible = SimpleNamespace(set=lambda valor: setattr(app, "_indivisible", valor))
    app.boton_tipo = SimpleNamespace(config=lambda **kwargs: None)

    app.editar_tipo()

    assert app.tipo_editando is app.escenario.tipos[0]
    assert app._indivisible is True


def test_editar_centro_rellena_valores_sin_redondear():
    app = Aplicacion.__new__(Aplicacion)
    app.escenario = escenario_valido()
    centro = app.escenario.centros[0]
    centro.capacidad_despacho = 192.67266949152543
    centro.inventario["Agua"] = 45.99576271186441
    app.lista_centros = TablaFalsa()
    app.lista_centros.selection = lambda: ("0",)
    app.cancelar_edicion = lambda: None
    app.centro_editando = None
    app.centro_nombre = EntradaFalsa()
    app.centro_capacidad = EntradaFalsa()
    app.centro_activo = SimpleNamespace(set=lambda valor: None)
    app.centro_inventario = EntradaFalsa()
    app.centro_reserva = EntradaFalsa()
    app.boton_centro = SimpleNamespace(config=lambda **kwargs: None)

    app.editar_centro()

    assert app.centro_capacidad.get() == 192.67266949152543
    assert app.centro_inventario.get() == "Agua=45.99576271186441"


def test_actualiza_aviso_si_escenario_cambia():
    app = Aplicacion.__new__(Aplicacion)
    app.escenario = escenario_valido()
    app._firma_resultado = app.firma_escenario()
    app.aviso_resultado = EtiquetaFalsa()

    app.actualizar_aviso_resultado()
    assert app.aviso_resultado.text == ""

    app.escenario.centros[0].capacidad_despacho += 1
    app.actualizar_aviso_resultado()
    assert app.aviso_resultado.text == "Los datos cambiaron desde la última optimización"


def test_optimizacion_llena_tablas_y_abre_resultados(monkeypatch):
    app = Aplicacion.__new__(Aplicacion)
    app.escenario = escenario_valido()
    app.alfa = EntradaFalsa("0.3")
    app.indicadores = [EtiquetaFalsa() for _ in range(4)]
    app.aviso_resultado = EtiquetaFalsa()
    app.tabla_resultados = TablaFalsa()
    app.tabla_demanda = TablaFalsa()
    app.tabla_centros = TablaFalsa()
    app.texto_resultado = TextoFalso()
    app.cuaderno = CuadernoFalso()
    app.tab_resultado = object()
    app.ajustar_columnas = lambda tabla: None
    app.dibujar_tabla_cobertura = lambda: None

    resultado = SimpleNamespace(
        tiene_solucion=True,
        estado="Optimal",
        cobertura_global=80.0,
        costo_total=16,
        tiempo=0.01,
        mensaje="Se encontró una solución óptima.",
        solver="HiGHS",
        num_variables=2,
        num_restricciones=5,
        valor_objetivo=0.2,
        demanda_total=10,
        demanda_atendida_total=8,
        demanda_no_atendida_total=2,
        rutas_usadas={("C1", "Z1"): {"Agua": 8}},
        costo_por_ruta={("C1", "Z1"): 2},
        demanda_atendida={("Z1", "Agua"): 8},
        demanda_no_atendida={("Z1", "Agua"): 2},
        recibido_por_zona={"Z1": {"Agua": 8}},
        enviado_por_centro={"C1": {"Agua": 8}},
        inventario_restante={"C1": {"Agua": 12}},
        cobertura_por_zona={"Z1": 80},
        cobertura_por_tipo={"Agua": 80},
    )
    monkeypatch.setattr(interfaz, "construir_modelo", lambda escenario: object())
    monkeypatch.setattr(interfaz, "ejecutar_solver", lambda modelo: object())
    monkeypatch.setattr(interfaz, "interpretar", lambda modelo, solucion: resultado)

    app.optimizar()

    assert len(app.tabla_resultados.filas) == 1
    assert len(app.tabla_demanda.filas) == 1
    assert len(app.tabla_centros.filas) == 1
    assert next(iter(app.tabla_resultados.filas.values())) == (
        "C1", "Z1", "Agua", "8", "2",
    )
    assert app.cuaderno.tab is app.tab_resultado


def test_generar_rutas_faltantes_usa_valores_del_formulario(monkeypatch):
    app = Aplicacion.__new__(Aplicacion)
    app.escenario = escenario_valido()
    app.escenario.centros.append(Centro("C2", 100, True, {"Agua": 20}, {}))
    app.escenario.zonas.append(Zona("Z2", 10, "Crítica", {"Agua": 10}))
    app.ruta_costo = EntradaFalsa("7")
    app.ruta_capacidad = EntradaFalsa("33")
    app.refrescar_todo = lambda: None
    monkeypatch.setattr(interfaz.messagebox, "showinfo", lambda *args: None)

    app.generar_rutas_faltantes()

    pares = {(ruta.origen, ruta.destino) for ruta in app.escenario.rutas}
    assert pares == {
        ("C1", "Z1"), ("C1", "Z2"), ("C2", "Z1"), ("C2", "Z2")
    }
    assert all(ruta.costo == 7 and ruta.capacidad == 33 for ruta in app.escenario.rutas[1:])
    assert float(app.ruta_costo.get()) == 7
    assert float(app.ruta_capacidad.get()) == 33


def test_ejemplo_csv_readme_carga_desde_interfaz(tmp_path, monkeypatch):
    readme = Path(__file__).resolve().parents[1] / "README.md"
    texto = readme.read_text(encoding="utf-8")
    bloque = texto.split("```csv\n", 1)[1].split("\n```", 1)[0]
    filas = list(csv.reader(io.StringIO(bloque)))
    assert all(len(fila) == len(filas[0]) for fila in filas)
    archivo = tmp_path / "ejemplo.csv"
    archivo.write_text(bloque, encoding="utf-8")

    app = Aplicacion.__new__(Aplicacion)
    app.escenario = Escenario()
    app.cancelar_edicion = lambda: None
    app.refrescar_todo = lambda: None
    mensajes = []
    monkeypatch.setattr(interfaz.filedialog, "askopenfilename", lambda **kwargs: str(archivo))
    monkeypatch.setattr(interfaz.messagebox, "showinfo", lambda *args: mensajes.append(args))
    monkeypatch.setattr(interfaz.messagebox, "showerror", lambda *args: mensajes.append(args))

    app.cargar_csv()

    assert len(app.escenario.tipos) == 1
    assert app.escenario.tipos[0].nombre == "Agua"
    assert app.escenario.centros[0].inventario == {"Agua": 100}
    assert not any(mensaje[0] == "Error al cargar" for mensaje in mensajes)


def test_cargar_csv_muestra_el_error(monkeypatch):
    app = Aplicacion.__new__(Aplicacion)
    app.cancelar_edicion = lambda: None
    app.refrescar_todo = lambda: None
    errores = []
    monkeypatch.setattr(interfaz.filedialog, "askopenfilename", lambda **kwargs: "mal.csv")
    monkeypatch.setattr(
        interfaz, "cargar_csv",
        lambda ruta: (_ for _ in ()).throw(ValueError("Fila 2 (tipo): dato inválido")),
    )
    monkeypatch.setattr(
        interfaz.messagebox, "showerror",
        lambda titulo, mensaje: errores.append((titulo, mensaje)),
    )

    app.cargar_csv()

    assert errores == [("Error al cargar", "Fila 2 (tipo): dato inválido")]
