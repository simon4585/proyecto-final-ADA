import math
import json
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, filedialog, ttk

import pulp

from src.dominio import Centro, Escenario, Prioridad, Ruta, TipoAyuda, Zona
from src.datos import (
    cargar_csv, cargar_json, exportar_csv, guardar_json, validar_escenario,
)
from src.modelo import construir_modelo
from src.solver import ejecutar_solver
from src.interprete import interpretar
from src.presentacion import filas_resultados


def entero(texto: str, campo: str) -> float:
    try:
        valor = float(texto)
    except ValueError:
        raise ValueError(f"{campo} debe ser un número.")
    if not math.isfinite(valor):
        raise ValueError(f"{campo} debe ser un número finito.")
    return valor


def mapa(texto: str, campo: str) -> dict:
    if not texto.strip():
        return {}
    resultado = {}
    for parte in texto.split(","):
        if "=" not in parte:
            raise ValueError(f"{campo}: use el formato Nombre=Cantidad.")
        nombre, cantidad = parte.split("=", 1)
        nombre = nombre.strip()
        if not nombre:
            raise ValueError(f"{campo}: falta el nombre.")
        if nombre in resultado:
            raise ValueError(f"{campo}: el tipo {nombre} está repetido.")
        resultado[nombre] = entero(cantidad.strip(), campo)
    return resultado


def mapa_a_texto(datos: dict) -> str:
    return ", ".join(f"{nombre}={cantidad}" for nombre, cantidad in datos.items())


def numero_a_texto(valor: float) -> str:
    redondeado = round(float(valor), 2)
    if redondeado == 0:
        return "0"
    return f"{redondeado:.2f}".rstrip("0").rstrip(".")


def mapa_a_texto_resumido(datos: dict) -> str:
    return ", ".join(
        f"{nombre}={numero_a_texto(cantidad)}"
        for nombre, cantidad in datos.items()
    )


def si_no(valor: bool) -> str:
    return "Sí" if valor else "No"


class Aplicacion:
    def __init__(self, raiz):
        self.raiz = raiz
        self.raiz.title("Sistema de ayuda humanitaria")
        self.raiz.geometry("1180x740")
        self.raiz.minsize(800, 560)
        self.raiz.resizable(True, True)
        self.raiz.configure(background="#F2F6FA")
        self.configurar_estilos()
        self.escenario = Escenario()
        self.resultado = None
        self.tipo_editando = None
        self.prioridad_editando = None
        self.centro_editando = None
        self.zona_editando = None
        self.ruta_editando = None
        self._cargar_alfa_en_campo = True
        self._firma_resultado = None

        encabezado = ttk.Frame(raiz, style="App.TFrame")
        encabezado.pack(fill="x", padx=20, pady=(16, 4))
        ttk.Label(
            encabezado, text="Sistema de ayuda humanitaria", style="Title.TLabel"
        ).pack(anchor="w")
        ttk.Label(
            encabezado,
            text="Planificación y optimización de distribución",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        barra = ttk.Frame(raiz, style="App.TFrame")
        barra.pack(fill="x", padx=16, pady=(10, 4))
        ttk.Button(barra, text="Cargar JSON", command=self.cargar_json).pack(side="left", padx=4)
        ttk.Button(barra, text="Cargar CSV", command=self.cargar_csv).pack(side="left", padx=4)
        ttk.Button(barra, text="Guardar JSON", command=self.guardar_json).pack(side="left", padx=4)
        ttk.Button(barra, text="Exportar CSV", command=self.exportar_csv).pack(side="left", padx=4)
        ttk.Button(
            barra, text="Optimizar", command=self.optimizar, style="Accent.TButton"
        ).pack(side="right", padx=4)

        cuaderno = ttk.Notebook(raiz)
        cuaderno.pack(fill="both", expand=True, padx=16, pady=(4, 16))
        self.cuaderno = cuaderno
        self.tab_tipo = ttk.Frame(cuaderno)
        self.tab_prioridad = ttk.Frame(cuaderno)
        self.tab_centro = ttk.Frame(cuaderno)
        self.tab_zona = ttk.Frame(cuaderno)
        self.tab_ruta = ttk.Frame(cuaderno)
        self.tab_resultado = ttk.Frame(cuaderno)

        cuaderno.add(self.tab_tipo, text="Tipos de ayuda")
        cuaderno.add(self.tab_prioridad, text="Prioridades")
        cuaderno.add(self.tab_centro, text="Centros")
        cuaderno.add(self.tab_zona, text="Zonas")
        cuaderno.add(self.tab_ruta, text="Rutas")
        cuaderno.add(self.tab_resultado, text="Resultados")

        self.crear_tipos()
        self.crear_prioridades()
        self.crear_centros()
        self.crear_zonas()
        self.crear_rutas()
        self.crear_resultados()
        self.refrescar_todo()

    def configurar_estilos(self):
        colores = {
            "fondo": "#F2F6FA",
            "superficie": "#FFFFFF",
            "texto": "#243447",
            "secundario": "#66788A",
            "borde": "#D8E2EC",
            "acento": "#287D8E",
            "acento_hover": "#216B7A",
            "seleccion": "#DCEEF2",
        }
        estilo = ttk.Style(self.raiz)
        if "clam" in estilo.theme_names():
            estilo.theme_use("clam")

        for nombre in (
            "TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
            "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont",
        ):
            fuente = tkfont.nametofont(nombre)
            fuente.configure(family="Segoe UI", size=10)
        tkfont.nametofont("TkHeadingFont").configure(size=10, weight="bold")

        estilo.configure(".", font=("Segoe UI", 10), foreground=colores["texto"])
        estilo.configure("TFrame", background=colores["fondo"])
        estilo.configure("App.TFrame", background=colores["fondo"])
        estilo.configure("Title.TLabel", background=colores["fondo"],
                         foreground=colores["texto"], font=("Segoe UI", 20, "bold"))
        estilo.configure("Subtitle.TLabel", background=colores["fondo"],
                         foreground=colores["secundario"], font=("Segoe UI", 10))
        estilo.configure("TLabel", background=colores["fondo"],
                         foreground=colores["texto"], padding=(2, 3))
        estilo.configure("TButton", padding=(12, 7), borderwidth=0,
                         background=colores["superficie"], foreground=colores["texto"])
        estilo.map(
            "TButton",
            background=[
                ("pressed", "#DCE6ED"),
                ("active", "#E6F0F4"),
            ],
            foreground=[("disabled", "#9AA8B5")],
        )
        estilo.configure("Accent.TButton", padding=(16, 8), borderwidth=0,
                         background=colores["acento"], foreground="#FFFFFF",
                         font=("Segoe UI", 10, "bold"))
        estilo.map(
            "Accent.TButton",
            background=[
                ("pressed", colores["acento_hover"]),
                ("active", colores["acento_hover"]),
            ],
            foreground=[("disabled", "#DCE6ED")],
        )
        estilo.configure("TEntry", padding=(8, 7), fieldbackground=colores["superficie"],
                         bordercolor=colores["borde"], lightcolor=colores["borde"],
                         darkcolor=colores["borde"])
        estilo.configure("TCombobox", padding=(7, 6), fieldbackground=colores["superficie"],
                         bordercolor=colores["borde"], lightcolor=colores["borde"],
                         darkcolor=colores["borde"])
        estilo.configure("TCheckbutton", background=colores["fondo"], padding=4)
        estilo.configure("TNotebook", background=colores["fondo"], borderwidth=0,
                         tabmargins=(2, 5, 2, 0))
        estilo.configure("TNotebook.Tab", padding=(15, 9), background="#E7EEF4",
                         foreground=colores["secundario"])
        estilo.map(
            "TNotebook.Tab",
            background=[("selected", colores["superficie"]), ("active", "#DCEEF2")],
            foreground=[("selected", colores["acento"]), ("active", colores["texto"])],
        )
        estilo.configure("Treeview", background=colores["superficie"],
                         fieldbackground=colores["superficie"],
                         foreground=colores["texto"], rowheight=30,
                         bordercolor=colores["borde"])
        estilo.map("Treeview", background=[("selected", colores["seleccion"])],
                   foreground=[("selected", colores["texto"])])
        estilo.configure("Treeview.Heading", background="#E7EEF4",
                         foreground=colores["texto"], font=("Segoe UI", 10, "bold"),
                         padding=(8, 8), relief="flat")
        estilo.map("Treeview.Heading", background=[("active", "#DCE7EF")])
        estilo.configure("Metric.TLabel", background=colores["superficie"],
                         foreground=colores["texto"], padding=(14, 11),
                         font=("Segoe UI", 10, "bold"))

    def crear_tabla(self, padre, columnas, altura=None, expandir=True):
        marco = ttk.Frame(padre)
        marco.pack(
            fill="both" if expandir else "x",
            expand=expandir,
            padx=12,
            pady=8,
        )
        opciones = {"columns": columnas, "show": "headings"}
        if altura is not None:
            opciones["height"] = altura
        tabla = ttk.Treeview(marco, **opciones)
        barra_horizontal = ttk.Scrollbar(
            marco, orient="horizontal", command=tabla.xview
        )
        barra_vertical = ttk.Scrollbar(
            marco, orient="vertical", command=tabla.yview
        )
        tabla.configure(
            xscrollcommand=barra_horizontal.set,
            yscrollcommand=barra_vertical.set,
        )
        tabla.bind(
            "<Configure>",
            lambda evento, widget=tabla: self.ajustar_columnas(widget),
        )
        tabla.grid(row=0, column=0, sticky="nsew")
        barra_horizontal.grid(row=1, column=0, sticky="ew")
        barra_vertical.grid(row=0, column=1, sticky="ns")
        marco.grid_rowconfigure(0, weight=1)
        marco.grid_columnconfigure(0, weight=1)
        return tabla

    def ajustar_columnas(self, tabla):
        fuente = tkfont.nametofont("TkDefaultFont")
        fuente_titulo = tkfont.nametofont("TkHeadingFont")
        anchos = {}
        for columna in tabla["columns"]:
            ancho = fuente_titulo.measure(tabla.heading(columna, "text")) + 28
            for fila in tabla.get_children():
                valor = tabla.set(fila, columna)
                ancho = max(ancho, fuente.measure(valor) + 28)
            anchos[columna] = ancho

        espacio = max(0, tabla.winfo_width() - 4 - sum(anchos.values()))
        columnas = list(anchos)
        if columnas:
            extra, sobrante = divmod(espacio, len(columnas))
            for indice, columna in enumerate(columnas):
                ancho = anchos[columna] + extra + (1 if indice < sobrante else 0)
                tabla.column(
                    columna,
                    width=ancho,
                    minwidth=anchos[columna],
                    stretch=False,
                )

    def crear_tipos(self):
        form = ttk.Frame(self.tab_tipo)
        form.pack(fill="x", padx=12, pady=12)
        ttk.Label(form, text="Nombre").grid(row=0, column=0)
        ttk.Label(form, text="Indivisible").grid(row=0, column=1)
        self.tipo_nombre = ttk.Entry(form, width=20)
        self.tipo_indivisible = tk.BooleanVar()
        self.tipo_nombre.grid(row=1, column=0, padx=5, pady=4)
        ttk.Checkbutton(form, variable=self.tipo_indivisible).grid(row=1, column=1)
        self.boton_tipo = ttk.Button(
            form, text="Agregar", command=self.agregar_tipo, style="Accent.TButton"
        )
        self.boton_tipo.grid(row=1, column=2, padx=5, pady=4)
        ttk.Button(form, text="Editar", command=self.editar_tipo).grid(row=1, column=3)
        ttk.Button(form, text="Eliminar", command=self.eliminar_tipo).grid(row=1, column=4)

        self.lista_tipos = self.crear_tabla(
            self.tab_tipo, ("nombre", "indivisible")
        )
        self.lista_tipos.heading("nombre", text="Nombre")
        self.lista_tipos.heading("indivisible", text="Indivisible")

    def agregar_tipo(self):
        nombre = self.tipo_nombre.get().strip()
        if not nombre:
            messagebox.showwarning("Dato incompleto", "Escriba el nombre del tipo de ayuda.")
            return
        if any(t.nombre == nombre and t is not self.tipo_editando for t in self.escenario.tipos):
            messagebox.showwarning("Nombre repetido", "Ese tipo de ayuda ya existe.")
            return
        if self.tipo_editando:
            anterior = self.tipo_editando.nombre
            self.tipo_editando.nombre = nombre
            self.tipo_editando.indivisible = self.tipo_indivisible.get()
            for centro in self.escenario.centros:
                for datos in (centro.inventario, centro.reserva):
                    if anterior in datos:
                        datos[nombre] = datos.pop(anterior)
            for zona in self.escenario.zonas:
                if anterior in zona.demanda:
                    zona.demanda[nombre] = zona.demanda.pop(anterior)
            self.tipo_editando = None
            self.boton_tipo.config(text="Agregar")
        else:
            self.escenario.tipos.append(TipoAyuda(nombre, self.tipo_indivisible.get()))
        self.tipo_nombre.delete(0, tk.END)
        self.tipo_indivisible.set(False)
        self.refrescar_todo()

    def editar_tipo(self):
        seleccion = self.lista_tipos.selection()
        if not seleccion:
            messagebox.showwarning("Selecciona un tipo", "Selecciona un tipo de ayuda para editarlo.")
            return
        try:
            indice = int(seleccion[0])
            tipo = self.escenario.tipos[indice]
        except (ValueError, IndexError):
            messagebox.showerror("Selección inválida", "No se pudo identificar el tipo seleccionado.")
            return
        nombre = tipo.nombre
        self.cancelar_edicion()
        self.tipo_editando = tipo
        self.tipo_nombre.delete(0, tk.END)
        self.tipo_nombre.insert(0, nombre)
        self.tipo_indivisible.set(tipo.indivisible)
        self.boton_tipo.config(text="Guardar cambios")

    def eliminar_tipo(self):
        seleccion = self.lista_tipos.selection()
        if seleccion:
            try:
                nombre = self.escenario.tipos[int(seleccion[0])].nombre
            except (ValueError, IndexError):
                messagebox.showerror("Selección inválida", "No se pudo identificar el tipo seleccionado.")
                return
            if any(nombre in z.demanda for z in self.escenario.zonas):
                messagebox.showerror("No se puede eliminar", "El tipo todavía tiene demanda registrada.")
                return
            self.cancelar_edicion()
            self.escenario.tipos = [t for t in self.escenario.tipos if t.nombre != nombre]
            for centro in self.escenario.centros:
                centro.inventario.pop(nombre, None)
                centro.reserva.pop(nombre, None)
            self.refrescar_todo()

    def crear_prioridades(self):
        form = ttk.Frame(self.tab_prioridad)
        form.pack(fill="x", padx=12, pady=12)
        labels = ["Nombre", "Peso", "Crítica"]
        for col, label in enumerate(labels):
            ttk.Label(form, text=label).grid(row=0, column=col)
        self.prioridad_nombre = ttk.Entry(form, width=20)
        self.prioridad_peso = ttk.Entry(form, width=10)
        self.prioridad_critica = tk.BooleanVar()
        self.prioridad_nombre.grid(row=1, column=0, padx=5, pady=4)
        self.prioridad_peso.grid(row=1, column=1, padx=5, pady=4)
        ttk.Checkbutton(form, variable=self.prioridad_critica).grid(row=1, column=2)
        self.boton_prioridad = ttk.Button(
            form, text="Agregar", command=self.agregar_prioridad, style="Accent.TButton"
        )
        self.boton_prioridad.grid(row=1, column=3, padx=5, pady=4)
        ttk.Button(form, text="Editar", command=self.editar_prioridad).grid(row=1, column=4)
        ttk.Button(form, text="Eliminar", command=self.eliminar_prioridad).grid(row=1, column=5)
        ttk.Label(form, text="Alfa mínimo zonas críticas").grid(row=2, column=0, pady=8)
        self.alfa = ttk.Entry(form, width=10)
        self.alfa.insert(0, "0.3")
        self.alfa.grid(row=2, column=1, padx=5, pady=4)
        self.alfa.bind("<FocusOut>", lambda evento: self.aplicar_alfa_de_campo())

        self.lista_prioridades = self.crear_tabla(
            self.tab_prioridad, ("nombre", "peso", "critica")
        )
        for nombre in ("nombre", "peso", "critica"):
            self.lista_prioridades.heading(nombre, text=nombre.capitalize())

    def agregar_prioridad(self):
        try:
            nombre = self.prioridad_nombre.get().strip()
            peso = entero(self.prioridad_peso.get(), "Peso")
            alfa = entero(self.alfa.get(), "Alfa")
            if not nombre:
                raise ValueError("Escriba el nombre de la prioridad.")
            if peso <= 0:
                raise ValueError("El peso de prioridad debe ser mayor que cero.")
            if alfa < 0 or alfa > 1:
                raise ValueError("El alfa debe estar entre 0 y 1.")
            if any(p.nombre == nombre and p is not self.prioridad_editando
                   for p in self.escenario.prioridades):
                raise ValueError("Ese nombre de prioridad ya existe.")
            self.escenario.alfa = alfa
            if self.prioridad_editando:
                anterior = self.prioridad_editando.nombre
                self.prioridad_editando.nombre = nombre
                self.prioridad_editando.peso = peso
                self.prioridad_editando.critica = self.prioridad_critica.get()
                for zona in self.escenario.zonas:
                    if zona.prioridad == anterior:
                        zona.prioridad = nombre
                self.prioridad_editando = None
                self.boton_prioridad.config(text="Agregar")
            else:
                self.escenario.prioridades.append(
                    Prioridad(nombre, peso, self.prioridad_critica.get())
                )
            self.prioridad_nombre.delete(0, tk.END)
            self.prioridad_peso.delete(0, tk.END)
            self.refrescar_todo()
        except ValueError as error:
            messagebox.showerror("Error", str(error))

    def actualizar_alfa(self):
        alfa = entero(self.alfa.get(), "Alfa")
        if alfa < 0 or alfa > 1:
            raise ValueError("El alfa debe estar entre 0 y 1.")
        self.escenario.alfa = alfa

    def aplicar_alfa_de_campo(self):
        try:
            self.actualizar_alfa()
        except ValueError as error:
            messagebox.showerror("Alfa inválido", str(error))

    def editar_prioridad(self):
        seleccion = self.lista_prioridades.selection()
        if not seleccion:
            messagebox.showwarning("Selecciona una prioridad", "Selecciona una prioridad para editarla.")
            return
        try:
            prioridad = self.escenario.prioridades[int(seleccion[0])]
        except (ValueError, IndexError):
            messagebox.showerror("Selección inválida", "No se pudo identificar la prioridad seleccionada.")
            return
        nombre, peso = prioridad.nombre, prioridad.peso
        self.cancelar_edicion()
        self.prioridad_editando = prioridad
        self.prioridad_nombre.delete(0, tk.END)
        self.prioridad_nombre.insert(0, nombre)
        self.prioridad_peso.delete(0, tk.END)
        self.prioridad_peso.insert(0, peso)
        self.prioridad_critica.set(prioridad.critica)
        self.boton_prioridad.config(text="Guardar cambios")

    def eliminar_prioridad(self):
        seleccion = self.lista_prioridades.selection()
        if seleccion:
            try:
                nombre = self.escenario.prioridades[int(seleccion[0])].nombre
            except (ValueError, IndexError):
                messagebox.showerror("Selección inválida", "No se pudo identificar la prioridad seleccionada.")
                return
            if any(z.prioridad == nombre for z in self.escenario.zonas):
                messagebox.showerror("No se puede eliminar", "La prioridad está asignada a una zona.")
                return
            self.cancelar_edicion()
            self.escenario.prioridades = [p for p in self.escenario.prioridades if p.nombre != nombre]
            self.refrescar_todo()

    def crear_centros(self):
        form = ttk.Frame(self.tab_centro)
        form.pack(fill="x", padx=12, pady=12)
        ttk.Label(form, text="Nombre").grid(row=0, column=0)
        ttk.Label(form, text="Capacidad").grid(row=0, column=1)
        ttk.Label(form, text="Inventario (Agua=100,...)").grid(row=0, column=2)
        ttk.Label(form, text="Reserva").grid(row=0, column=3)
        self.centro_nombre = ttk.Entry(form, width=14)
        self.centro_capacidad = ttk.Entry(form, width=10)
        self.centro_inventario = ttk.Entry(form, width=28)
        self.centro_reserva = ttk.Entry(form, width=20)
        self.centro_activo = tk.BooleanVar(value=True)
        self.centro_nombre.grid(row=1, column=0, padx=5, pady=4)
        self.centro_capacidad.grid(row=1, column=1, padx=5, pady=4)
        self.centro_inventario.grid(row=1, column=2, padx=5, pady=4)
        self.centro_reserva.grid(row=1, column=3, padx=5, pady=4)
        ttk.Checkbutton(form, text="Activo", variable=self.centro_activo).grid(row=1, column=4)
        self.boton_centro = ttk.Button(
            form, text="Agregar", command=self.agregar_centro, style="Accent.TButton"
        )
        self.boton_centro.grid(row=1, column=5, padx=5, pady=4)
        ttk.Button(form, text="Editar", command=self.editar_centro).grid(row=1, column=6)
        ttk.Button(form, text="Eliminar", command=self.eliminar_centro).grid(row=1, column=7)

        self.lista_centros = self.crear_tabla(
            self.tab_centro,
            ("nombre", "capacidad", "activo", "inventario", "reserva"),
        )
        for nombre in ("nombre", "capacidad", "activo", "inventario", "reserva"):
            self.lista_centros.heading(nombre, text=nombre.capitalize())

    def agregar_centro(self):
        try:
            nombre = self.centro_nombre.get().strip()
            if not nombre:
                raise ValueError("Escriba el nombre del centro.")
            capacidad = entero(self.centro_capacidad.get(), "Capacidad")
            inventario = mapa(self.centro_inventario.get(), "Inventario")
            reserva = mapa(self.centro_reserva.get(), "Reserva")
            if capacidad < 0:
                raise ValueError("La capacidad no puede ser negativa.")
            if any(c.nombre == nombre and c is not self.centro_editando
                   for c in self.escenario.centros):
                raise ValueError("Ese nombre de centro ya existe.")
            if self.centro_editando:
                anterior = self.centro_editando.nombre
                self.centro_editando.nombre = nombre
                self.centro_editando.capacidad_despacho = capacidad
                self.centro_editando.activo = self.centro_activo.get()
                self.centro_editando.inventario = inventario
                self.centro_editando.reserva = reserva
                for ruta in self.escenario.rutas:
                    if ruta.origen == anterior:
                        ruta.origen = nombre
                self.centro_editando = None
                self.boton_centro.config(text="Agregar")
            else:
                self.escenario.centros.append(Centro(
                    nombre, capacidad, self.centro_activo.get(), inventario, reserva
                ))
            for campo in (self.centro_nombre, self.centro_capacidad,
                          self.centro_inventario, self.centro_reserva):
                campo.delete(0, tk.END)
            self.centro_activo.set(True)
            self.refrescar_todo()
        except ValueError as error:
            messagebox.showerror("Error", str(error))

    def editar_centro(self):
        seleccion = self.lista_centros.selection()
        if not seleccion:
            messagebox.showwarning("Selecciona un centro", "Selecciona un centro para editarlo.")
            return
        try:
            centro = self.escenario.centros[int(seleccion[0])]
        except (ValueError, IndexError):
            messagebox.showerror("Selección inválida", "No se pudo identificar el centro seleccionado.")
            return
        nombre = centro.nombre
        self.cancelar_edicion()
        self.centro_editando = centro
        self.centro_nombre.delete(0, tk.END)
        self.centro_nombre.insert(0, nombre)
        self.centro_capacidad.delete(0, tk.END)
        self.centro_capacidad.insert(0, centro.capacidad_despacho)
        self.centro_activo.set(centro.activo)
        self.centro_inventario.delete(0, tk.END)
        self.centro_inventario.insert(0, mapa_a_texto(self.centro_editando.inventario))
        self.centro_reserva.delete(0, tk.END)
        self.centro_reserva.insert(0, mapa_a_texto(self.centro_editando.reserva))
        self.boton_centro.config(text="Guardar cambios")

    def eliminar_centro(self):
        seleccion = self.lista_centros.selection()
        if seleccion:
            try:
                nombre = self.escenario.centros[int(seleccion[0])].nombre
            except (ValueError, IndexError):
                messagebox.showerror("Selección inválida", "No se pudo identificar el centro seleccionado.")
                return
            self.cancelar_edicion()
            self.escenario.centros = [c for c in self.escenario.centros if c.nombre != nombre]
            self.escenario.rutas = [r for r in self.escenario.rutas if r.origen != nombre]
            self.refrescar_todo()

    def crear_zonas(self):
        form = ttk.Frame(self.tab_zona)
        form.pack(fill="x", padx=12, pady=12)
        ttk.Label(form, text="Nombre").grid(row=0, column=0)
        ttk.Label(form, text="Población").grid(row=0, column=1)
        ttk.Label(form, text="Prioridad").grid(row=0, column=2)
        ttk.Label(form, text="Demanda (Agua=80,...)").grid(row=0, column=3)
        self.zona_nombre = ttk.Entry(form, width=14)
        self.zona_poblacion = ttk.Entry(form, width=10)
        self.zona_prioridad = ttk.Combobox(form, width=16, state="readonly")
        self.zona_demanda = ttk.Entry(form, width=28)
        self.zona_nombre.grid(row=1, column=0, padx=5, pady=4)
        self.zona_poblacion.grid(row=1, column=1, padx=5, pady=4)
        self.zona_prioridad.grid(row=1, column=2, padx=5, pady=4)
        self.zona_demanda.grid(row=1, column=3, padx=5, pady=4)
        self.boton_zona = ttk.Button(
            form, text="Agregar", command=self.agregar_zona, style="Accent.TButton"
        )
        self.boton_zona.grid(row=1, column=4, padx=5, pady=4)
        ttk.Button(form, text="Editar", command=self.editar_zona).grid(row=1, column=5)
        ttk.Button(form, text="Eliminar", command=self.eliminar_zona).grid(row=1, column=6)

        self.lista_zonas = self.crear_tabla(
            self.tab_zona, ("nombre", "poblacion", "prioridad", "demanda")
        )
        for nombre in ("nombre", "poblacion", "prioridad", "demanda"):
            self.lista_zonas.heading(nombre, text=nombre.capitalize())

    def agregar_zona(self):
        try:
            nombre = self.zona_nombre.get().strip()
            poblacion = entero(self.zona_poblacion.get(), "Población")
            prioridad = self.zona_prioridad.get()
            demanda = mapa(self.zona_demanda.get(), "Demanda")
            if not nombre:
                raise ValueError("Escriba el nombre de la zona.")
            if poblacion < 0 or not poblacion.is_integer():
                raise ValueError("La población debe ser un entero no negativo.")
            if not prioridad:
                raise ValueError("Seleccione una prioridad.")
            if any(z.nombre == nombre and z is not self.zona_editando
                   for z in self.escenario.zonas):
                raise ValueError("Ese nombre de zona ya existe.")
            if self.zona_editando:
                anterior = self.zona_editando.nombre
                self.zona_editando.nombre = nombre
                self.zona_editando.poblacion = int(poblacion)
                self.zona_editando.prioridad = prioridad
                self.zona_editando.demanda = demanda
                for ruta in self.escenario.rutas:
                    if ruta.destino == anterior:
                        ruta.destino = nombre
                self.zona_editando = None
                self.boton_zona.config(text="Agregar")
            else:
                self.escenario.zonas.append(Zona(nombre, int(poblacion), prioridad, demanda))
            for campo in (self.zona_nombre, self.zona_poblacion, self.zona_demanda):
                campo.delete(0, tk.END)
            self.refrescar_todo()
        except ValueError as error:
            messagebox.showerror("Error", str(error))

    def editar_zona(self):
        seleccion = self.lista_zonas.selection()
        if not seleccion:
            messagebox.showwarning("Selecciona una zona", "Selecciona una zona para editarla.")
            return
        try:
            zona = self.escenario.zonas[int(seleccion[0])]
        except (ValueError, IndexError):
            messagebox.showerror("Selección inválida", "No se pudo identificar la zona seleccionada.")
            return
        self.cancelar_edicion()
        self.zona_editando = zona
        self.zona_nombre.delete(0, tk.END)
        self.zona_nombre.insert(0, zona.nombre)
        self.zona_poblacion.delete(0, tk.END)
        self.zona_poblacion.insert(0, zona.poblacion)
        self.zona_prioridad.set(zona.prioridad)
        self.zona_demanda.delete(0, tk.END)
        self.zona_demanda.insert(0, mapa_a_texto(self.zona_editando.demanda))
        self.boton_zona.config(text="Guardar cambios")

    def eliminar_zona(self):
        seleccion = self.lista_zonas.selection()
        if seleccion:
            try:
                nombre = self.escenario.zonas[int(seleccion[0])].nombre
            except (ValueError, IndexError):
                messagebox.showerror("Selección inválida", "No se pudo identificar la zona seleccionada.")
                return
            self.cancelar_edicion()
            self.escenario.zonas = [z for z in self.escenario.zonas if z.nombre != nombre]
            self.escenario.rutas = [r for r in self.escenario.rutas if r.destino != nombre]
            self.refrescar_todo()

    def crear_rutas(self):
        form = ttk.Frame(self.tab_ruta)
        form.pack(fill="x", padx=12, pady=12)
        ttk.Label(form, text="Origen").grid(row=0, column=0)
        ttk.Label(form, text="Destino").grid(row=0, column=1)
        ttk.Label(form, text="Costo").grid(row=0, column=2)
        ttk.Label(form, text="Capacidad").grid(row=0, column=3)
        self.ruta_origen = ttk.Combobox(form, width=16, state="readonly")
        self.ruta_destino = ttk.Combobox(form, width=16, state="readonly")
        self.ruta_costo = ttk.Entry(form, width=10)
        self.ruta_capacidad = ttk.Entry(form, width=10)
        self.ruta_disponible = tk.BooleanVar(value=True)
        self.ruta_origen.grid(row=1, column=0, padx=5, pady=4)
        self.ruta_destino.grid(row=1, column=1, padx=5, pady=4)
        self.ruta_costo.grid(row=1, column=2, padx=5, pady=4)
        self.ruta_capacidad.grid(row=1, column=3, padx=5, pady=4)
        ttk.Checkbutton(form, text="Disponible", variable=self.ruta_disponible).grid(row=1, column=4)
        self.boton_ruta = ttk.Button(
            form, text="Agregar", command=self.agregar_ruta, style="Accent.TButton"
        )
        self.boton_ruta.grid(row=1, column=5, padx=5, pady=4)
        ttk.Button(form, text="Editar", command=self.editar_ruta).grid(row=1, column=6)
        ttk.Button(form, text="Eliminar", command=self.eliminar_ruta).grid(row=1, column=7)
        ttk.Button(form, text="Bloquear/Habilitar", command=self.cambiar_ruta).grid(row=1, column=8)
        ttk.Button(form, text="Generar rutas faltantes",
                   command=self.generar_rutas_faltantes).grid(row=1, column=9, padx=4)

        self.lista_rutas = self.crear_tabla(
            self.tab_ruta,
            ("origen", "destino", "disponible", "costo", "capacidad"),
        )
        for nombre in ("origen", "destino", "disponible", "costo", "capacidad"):
            self.lista_rutas.heading(nombre, text=nombre.capitalize())

    def agregar_ruta(self):
        try:
            origen = self.ruta_origen.get()
            destino = self.ruta_destino.get()
            costo = entero(self.ruta_costo.get(), "Costo")
            capacidad = entero(self.ruta_capacidad.get(), "Capacidad")
            if not origen or not destino:
                raise ValueError("Seleccione origen y destino.")
            if costo < 0 or capacidad < 0:
                raise ValueError("Costo y capacidad no pueden ser negativos.")
            if any(r.origen == origen and r.destino == destino and r is not self.ruta_editando
                   for r in self.escenario.rutas):
                raise ValueError("Ya existe esa ruta.")
            if self.ruta_editando:
                self.ruta_editando.origen = origen
                self.ruta_editando.destino = destino
                self.ruta_editando.disponible = self.ruta_disponible.get()
                self.ruta_editando.costo = costo
                self.ruta_editando.capacidad = capacidad
                self.ruta_editando = None
                self.boton_ruta.config(text="Agregar")
            else:
                self.escenario.rutas.append(
                    Ruta(origen, destino, self.ruta_disponible.get(), costo, capacidad)
                )
            self.refrescar_todo()
        except ValueError as error:
            messagebox.showerror("Error", str(error))

    def editar_ruta(self):
        seleccion = self.lista_rutas.selection()
        if not seleccion:
            messagebox.showwarning("Selecciona una ruta", "Selecciona una ruta para editarla.")
            return
        try:
            ruta = self.escenario.rutas[int(seleccion[0])]
        except (ValueError, IndexError):
            messagebox.showerror("Selección inválida", "No se pudo identificar la ruta seleccionada.")
            return
        self.cancelar_edicion()
        self.ruta_editando = ruta
        self.ruta_origen.set(ruta.origen)
        self.ruta_destino.set(ruta.destino)
        self.ruta_costo.delete(0, tk.END)
        self.ruta_costo.insert(0, ruta.costo)
        self.ruta_capacidad.delete(0, tk.END)
        self.ruta_capacidad.insert(0, ruta.capacidad)
        self.ruta_disponible.set(ruta.disponible)
        self.boton_ruta.config(text="Guardar cambios")

    def eliminar_ruta(self):
        seleccion = self.lista_rutas.selection()
        if seleccion:
            try:
                ruta = self.escenario.rutas[int(seleccion[0])]
                origen, destino = ruta.origen, ruta.destino
            except (ValueError, IndexError):
                messagebox.showerror("Selección inválida", "No se pudo identificar la ruta seleccionada.")
                return
            self.cancelar_edicion()
            self.escenario.rutas = [r for r in self.escenario.rutas
                                    if not (r.origen == origen and r.destino == destino)]
            self.refrescar_todo()

    def cambiar_ruta(self):
        seleccion = self.lista_rutas.selection()
        if seleccion:
            try:
                ruta = self.escenario.rutas[int(seleccion[0])]
                ruta.disponible = not ruta.disponible
            except (ValueError, IndexError):
                messagebox.showerror("Selección inválida", "No se pudo identificar la ruta seleccionada.")
                return
            self.refrescar_todo()

    def generar_rutas_faltantes(self):
        pares_existentes = {(ruta.origen, ruta.destino) for ruta in self.escenario.rutas}
        agregadas = 0
        costo = 1
        capacidad = 45
        try:
            if self.ruta_costo.get():
                costo = entero(self.ruta_costo.get(), "Costo")
            if self.ruta_capacidad.get():
                capacidad = entero(self.ruta_capacidad.get(), "Capacidad")
        except ValueError as error:
            messagebox.showerror("Error", str(error))
            return
        for centro in self.escenario.centros:
            for zona in self.escenario.zonas:
                if (centro.nombre, zona.nombre) not in pares_existentes:
                    self.escenario.rutas.append(
                        Ruta(centro.nombre, zona.nombre, True, costo, capacidad)
                    )
                    pares_existentes.add((centro.nombre, zona.nombre))
                    agregadas += 1
        self.ruta_costo.delete(0, tk.END)
        self.ruta_costo.insert(0, str(costo))
        self.ruta_capacidad.delete(0, tk.END)
        self.ruta_capacidad.insert(0, str(capacidad))
        self.refrescar_todo()
        messagebox.showinfo(
            "Rutas generadas",
            f"Se generaron {agregadas} ruta(s) faltante(s).",
        )

    def crear_resultados(self):
        indicadores = ttk.Frame(self.tab_resultado)
        indicadores.pack(fill="x", padx=12, pady=12)
        self.aviso_resultado = ttk.Label(
            self.tab_resultado,
            text="",
            foreground="#a00000",
        )
        self.aviso_resultado.pack(fill="x", padx=8)
        self.indicadores = [
            ttk.Label(indicadores, text="Estado:", style="Metric.TLabel"),
            ttk.Label(indicadores, text="Cobertura global:", style="Metric.TLabel"),
            ttk.Label(indicadores, text="Costo total:", style="Metric.TLabel"),
            ttk.Label(indicadores, text="Tiempo:", style="Metric.TLabel"),
        ]
        for indice, etiqueta in enumerate(self.indicadores):
            etiqueta.grid(row=0, column=indice, padx=6, sticky="ew")
            indicadores.grid_columnconfigure(indice, weight=1)

        detalle = ttk.Notebook(self.tab_resultado)
        detalle.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        tab_resumen = ttk.Frame(detalle)
        tab_envios = ttk.Frame(detalle)
        tab_demanda = ttk.Frame(detalle)
        tab_centros = ttk.Frame(detalle)
        tab_cobertura = ttk.Frame(detalle)
        detalle.add(tab_resumen, text="Resumen")
        detalle.add(tab_envios, text="Rutas utilizadas")
        detalle.add(tab_demanda, text="Demanda y recibidos")
        detalle.add(tab_centros, text="Centros e inventario")
        detalle.add(tab_cobertura, text="Cobertura")

        resumen_frame = ttk.Frame(tab_resumen)
        resumen_frame.pack(fill="both", expand=True, padx=8, pady=8)
        self.texto_resultado = tk.Text(
            resumen_frame, height=12, wrap="word", font=("Segoe UI", 10),
            bg="#FFFFFF", fg="#243447", insertbackground="#287D8E",
            relief="flat", padx=14, pady=12,
        )
        barra_resumen = ttk.Scrollbar(
            resumen_frame, orient="vertical", command=self.texto_resultado.yview
        )
        self.texto_resultado.configure(yscrollcommand=barra_resumen.set)
        self.texto_resultado.pack(side="left", fill="both", expand=True)
        barra_resumen.pack(side="right", fill="y")

        self.tabla_resultados = self.crear_tabla(
            tab_envios,
            ("centro", "zona", "tipo", "cantidad", "costo"),
        )
        for nombre, titulo in (
            ("centro", "Centro"), ("zona", "Zona"), ("tipo", "Tipo de ayuda"),
            ("cantidad", "Cantidad enviada"), ("costo", "Costo de la ruta"),
        ):
            self.tabla_resultados.heading(nombre, text=titulo)
        self.tabla_demanda = self.crear_tabla(
            tab_demanda,
            ("zona", "tipo", "demanda", "recibida", "atendida", "no_atendida", "cobertura"),
        )
        for nombre, titulo in (
            ("zona", "Zona"), ("tipo", "Tipo de ayuda"), ("demanda", "Demanda"),
            ("recibida", "Recibida"), ("atendida", "Atendida"),
            ("no_atendida", "No atendida"), ("cobertura", "Cobertura"),
        ):
            self.tabla_demanda.heading(nombre, text=titulo)
        self.tabla_centros = self.crear_tabla(
            tab_centros, ("centro", "tipo", "enviado", "restante")
        )
        for nombre, titulo in (
            ("centro", "Centro"), ("tipo", "Tipo de ayuda"),
            ("enviado", "Enviado"), ("restante", "Inventario restante"),
        ):
            self.tabla_centros.heading(nombre, text=titulo)
        cobertura_frame = ttk.Frame(tab_cobertura)
        cobertura_frame.pack(fill="both", expand=True, padx=8, pady=8)
        self.canvas_cobertura = tk.Canvas(
            cobertura_frame, bg="#FFFFFF", highlightthickness=0
        )
        barra_vertical = ttk.Scrollbar(
            cobertura_frame, orient="vertical", command=self.canvas_cobertura.yview
        )
        barra_horizontal = ttk.Scrollbar(
            cobertura_frame, orient="horizontal", command=self.canvas_cobertura.xview
        )
        self.canvas_cobertura.configure(
            xscrollcommand=barra_horizontal.set,
            yscrollcommand=barra_vertical.set,
        )
        self.canvas_cobertura.grid(row=0, column=0, sticky="nsew")
        barra_horizontal.grid(row=1, column=0, sticky="ew")
        barra_vertical.grid(row=0, column=1, sticky="ns")
        cobertura_frame.grid_rowconfigure(0, weight=1)
        cobertura_frame.grid_columnconfigure(0, weight=1)
        self.canvas_cobertura.bind("<Configure>", self.dibujar_tabla_cobertura)

    def dibujar_tabla_cobertura(self, evento=None):
        canvas = self.canvas_cobertura
        vista_x = canvas.xview()[0] if evento else 0
        vista_y = canvas.yview()[0] if evento else 0
        canvas.delete("all")

        resultado = self.resultado
        filas = []
        if resultado and resultado.tiene_solucion:
            filas.extend(
                ("Zona", zona, porcentaje)
                for zona, porcentaje in resultado.cobertura_por_zona.items()
            )
            filas.extend(
                ("Tipo de ayuda", tipo, porcentaje)
                for tipo, porcentaje in resultado.cobertura_por_tipo.items()
            )

        fuente = tkfont.nametofont("TkDefaultFont")
        fuente_titulo = tkfont.nametofont("TkHeadingFont")
        margen = 12
        ancho_grupo = max(150, fuente_titulo.measure("Cobertura de") + 28)
        ancho_nombre = max(
            fuente_titulo.measure("Zona o tipo") + 28,
            max((fuente.measure(nombre) + 28 for _, nombre, _ in filas), default=0),
        )
        ancho_vista = evento.width if evento else canvas.winfo_width()
        ancho_porcentaje = max(
            320, ancho_vista - margen * 2 - ancho_grupo - ancho_nombre
        )
        x_inicio = margen
        x_grupo = x_inicio + ancho_grupo
        x_nombre = x_grupo + ancho_nombre
        x_fin = x_nombre + ancho_porcentaje
        alto_cabecera = 38
        alto_fila = 34

        encabezados = (
            (x_inicio, x_grupo, "Cobertura de"),
            (x_grupo, x_nombre, "Zona o tipo"),
            (x_nombre, x_fin, "Porcentaje"),
        )
        for izquierda, derecha, texto in encabezados:
            canvas.create_rectangle(
                izquierda, 0, derecha, alto_cabecera,
                fill="#E7EEF4", outline="#D8E2EC", tags=("encabezado",),
            )
            canvas.create_text(
                (izquierda + derecha) / 2,
                alto_cabecera / 2,
                text=texto,
                font="TkHeadingFont",
            )

        ancho_texto = max(0, ancho_porcentaje - 28)
        for indice, (grupo, nombre, porcentaje) in enumerate(filas):
            y = alto_cabecera + indice * alto_fila
            color_fila = "#FFFFFF" if indice % 2 == 0 else "#F7FAFC"
            canvas.create_rectangle(
                x_inicio, y, x_fin, y + alto_fila,
                fill=color_fila, outline="#D8E2EC",
            )
            canvas.create_line(x_grupo, y, x_grupo, y + alto_fila, fill="#D8E2EC")
            canvas.create_line(x_nombre, y, x_nombre, y + alto_fila, fill="#D8E2EC")
            canvas.create_text(
                x_inicio + 10, y + alto_fila / 2, text=grupo, anchor="w"
            )
            canvas.create_text(
                x_grupo + 10, y + alto_fila / 2, text=nombre, anchor="w"
            )

            porcentaje = max(0, min(100, porcentaje))
            x_barra = x_nombre + 14
            ancho_barra = ancho_texto
            y_barra = y + (alto_fila - 18) / 2
            canvas.create_rectangle(
                x_barra, y_barra, x_barra + ancho_barra, y_barra + 18,
                fill="#E7EEF4", outline="#D8E2EC", tags=("porcentaje_barra",),
            )
            ancho_lleno = ancho_barra * porcentaje / 100
            if ancho_lleno > 0:
                canvas.create_rectangle(
                    x_barra, y_barra, x_barra + ancho_lleno, y_barra + 18,
                    fill="#287D8E", outline="", tags=("porcentaje_relleno",),
                )
            texto = f"{porcentaje:.2f}%"
            if ancho_lleno >= fuente.measure(texto) + 14:
                x_texto = x_barra + ancho_lleno / 2
                color_texto = "white"
            else:
                x_texto = x_barra + ancho_barra / 2
                color_texto = "#222222"
            canvas.create_text(
                x_texto,
                y + alto_fila / 2,
                text=texto,
                fill=color_texto,
                font=("TkDefaultFont", 9, "bold"),
                tags=("porcentaje_texto",),
            )

        alto_total = alto_cabecera + len(filas) * alto_fila
        canvas.configure(scrollregion=(0, 0, x_fin + margen, alto_total))
        if evento:
            canvas.xview_moveto(vista_x)
            canvas.yview_moveto(vista_y)

    def cancelar_edicion(self):
        self.tipo_editando = None
        self.prioridad_editando = None
        self.centro_editando = None
        self.zona_editando = None
        self.ruta_editando = None
        for boton in (
            self.boton_tipo, self.boton_prioridad, self.boton_centro,
            self.boton_zona, self.boton_ruta,
        ):
            boton.config(text="Agregar")

    def firma_escenario(self):
        datos = {
            "alfa": self.escenario.alfa,
            "tipos": [(t.nombre, t.indivisible) for t in self.escenario.tipos],
            "prioridades": [(p.nombre, p.peso, p.critica) for p in self.escenario.prioridades],
            "centros": [
                (c.nombre, c.capacidad_despacho, c.activo, c.inventario, c.reserva)
                for c in self.escenario.centros
            ],
            "zonas": [
                (z.nombre, z.poblacion, z.prioridad, z.demanda)
                for z in self.escenario.zonas
            ],
            "rutas": [
                (r.origen, r.destino, r.disponible, r.costo, r.capacidad)
                for r in self.escenario.rutas
            ],
        }
        return json.dumps(datos, ensure_ascii=False, sort_keys=True, default=str)

    def actualizar_aviso_resultado(self):
        if not hasattr(self, "aviso_resultado"):
            return
        texto = ""
        if self._firma_resultado is not None:
            if self.firma_escenario() != self._firma_resultado:
                texto = "Los datos cambiaron desde la última optimización"
        self.aviso_resultado.config(text=texto)

    def refrescar_todo(self):
        for lista in (self.lista_tipos, self.lista_prioridades, self.lista_centros,
                      self.lista_zonas, self.lista_rutas):
            for fila in lista.get_children():
                lista.delete(fila)

        for indice, tipo in enumerate(self.escenario.tipos):
            self.lista_tipos.insert("", "end", iid=str(indice),
                                    values=(tipo.nombre, si_no(tipo.indivisible)))
        for indice, prioridad in enumerate(self.escenario.prioridades):
            self.lista_prioridades.insert(
                "", "end", iid=str(indice),
                values=(
                    prioridad.nombre, numero_a_texto(prioridad.peso),
                    si_no(prioridad.critica),
                )
            )
        for indice, centro in enumerate(self.escenario.centros):
            self.lista_centros.insert("", "end", iid=str(indice), values=(
                centro.nombre, numero_a_texto(centro.capacidad_despacho),
                si_no(centro.activo),
                mapa_a_texto_resumido(centro.inventario),
                mapa_a_texto_resumido(centro.reserva),
            ))
        for indice, zona in enumerate(self.escenario.zonas):
            self.lista_zonas.insert("", "end", iid=str(indice), values=(
                zona.nombre, zona.poblacion, zona.prioridad,
                mapa_a_texto_resumido(zona.demanda),
            ))
        for indice, ruta in enumerate(self.escenario.rutas):
            self.lista_rutas.insert("", "end", iid=str(indice), values=(
                ruta.origen, ruta.destino, si_no(ruta.disponible),
                numero_a_texto(ruta.costo), numero_a_texto(ruta.capacidad),
            ))

        for tabla in (
            self.lista_tipos, self.lista_prioridades, self.lista_centros,
            self.lista_zonas, self.lista_rutas,
        ):
            self.ajustar_columnas(tabla)

        self.ruta_origen["values"] = [c.nombre for c in self.escenario.centros]
        self.ruta_destino["values"] = [z.nombre for z in self.escenario.zonas]
        self.zona_prioridad["values"] = [p.nombre for p in self.escenario.prioridades]
        if hasattr(self, "alfa") and getattr(self, "_cargar_alfa_en_campo", False):
            self.alfa.delete(0, tk.END)
            self.alfa.insert(0, str(self.escenario.alfa))
        self._cargar_alfa_en_campo = False
        self.actualizar_aviso_resultado()

    def cargar_json(self):
        ruta = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if ruta:
            try:
                escenario = cargar_json(ruta)
                errores = validar_escenario(escenario)
                if errores:
                    raise ValueError("\n".join(errores))
                self.cancelar_edicion()
                self.escenario = escenario
                self._cargar_alfa_en_campo = True
                self.refrescar_todo()
                messagebox.showinfo("Carga completa", "Escenario cargado desde JSON.")
            except (ValueError, TypeError, KeyError, AttributeError, OSError) as error:
                messagebox.showerror("Error al cargar", str(error))

    def cargar_csv(self):
        ruta = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if ruta:
            try:
                escenario = cargar_csv(ruta)
                errores = validar_escenario(escenario)
                if errores:
                    raise ValueError("\n".join(errores))
                self.cancelar_edicion()
                self.escenario = escenario
                self._cargar_alfa_en_campo = True
                self.refrescar_todo()
                messagebox.showinfo("Carga completa", "Escenario cargado desde CSV.")
            except (ValueError, TypeError, KeyError, AttributeError, OSError) as error:
                messagebox.showerror("Error al cargar", str(error))

    def guardar_json(self):
        ruta = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if ruta:
            try:
                self.actualizar_alfa()
                errores = validar_escenario(self.escenario)
                if errores:
                    raise ValueError("\n".join(errores))
                guardar_json(self.escenario, ruta)
                messagebox.showinfo("Guardado", "Escenario guardado correctamente.")
            except (ValueError, OSError) as error:
                messagebox.showerror("No se pudo guardar", str(error))

    def exportar_csv(self):
        ruta = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if ruta:
            try:
                self.actualizar_alfa()
                errores = validar_escenario(self.escenario)
                if errores:
                    raise ValueError("\n".join(errores))
                exportar_csv(self.escenario, ruta)
                messagebox.showinfo("Exportado", "Escenario exportado correctamente.")
            except (ValueError, OSError) as error:
                messagebox.showerror("No se pudo exportar", str(error))

    def optimizar(self):
        try:
            self.actualizar_alfa()
            errores = validar_escenario(self.escenario)
            if errores:
                messagebox.showerror("Datos incompletos", "\n".join(errores))
                return
            modelo = construir_modelo(self.escenario)
            solucion = ejecutar_solver(modelo)
            self.resultado = interpretar(modelo, solucion)
            self._firma_resultado = self.firma_escenario()
            self.mostrar_resultado()
            self.actualizar_aviso_resultado()
            if hasattr(self, "cuaderno"):
                self.cuaderno.select(self.tab_resultado)
        except (ValueError, TypeError, AttributeError, RuntimeError, pulp.PulpSolverError) as error:
            messagebox.showerror("Error al optimizar", str(error))

    def mostrar_resultado(self):
        r = self.resultado
        self.indicadores[0].config(text=f"Estado: {r.estado}")
        self.indicadores[1].config(text=f"Cobertura global: {r.cobertura_global:.2f}%")
        self.indicadores[2].config(text=f"Costo total: {r.costo_total:g}")
        self.indicadores[3].config(text=f"Tiempo: {r.tiempo:.4f} s")

        for tabla in (self.tabla_resultados, self.tabla_demanda, self.tabla_centros):
            for fila in tabla.get_children():
                tabla.delete(fila)

        filas = filas_resultados(r)
        for fila in filas["rutas"]:
            self.tabla_resultados.insert(
                "", "end",
                values=(*fila[:3], numero_a_texto(fila[3]), numero_a_texto(fila[4])),
            )
        for fila in filas["demanda"]:
            self.tabla_demanda.insert(
                "", "end",
                values=(*fila[:2], *(numero_a_texto(valor) for valor in fila[2:6]), fila[6]),
            )
        for fila in filas["centros"]:
            self.tabla_centros.insert(
                "", "end",
                values=(*fila[:2], numero_a_texto(fila[2]), numero_a_texto(fila[3])),
            )


        for tabla in (self.tabla_resultados, self.tabla_demanda, self.tabla_centros):
            self.ajustar_columnas(tabla)
        self.dibujar_tabla_cobertura()

        self.texto_resultado.delete("1.0", tk.END)
        lineas = [
            r.mensaje,
            f"Solver: {r.solver} | Variables: {r.num_variables} | "
            f"Restricciones: {r.num_restricciones} | Tiempo: {r.tiempo:.4f} s",
        ]
        if r.valor_objetivo is not None:
            lineas.append(f"Valor de la función objetivo: {r.valor_objetivo:.6f}")
        if r.tiene_solucion:
            lineas.extend((
                f"Cobertura global: {r.cobertura_global:.2f}%",
                f"Demanda total: {r.demanda_total:g}",
                f"Demanda atendida: {r.demanda_atendida_total:g}",
                f"Demanda no atendida: {r.demanda_no_atendida_total:g}",
                f"Costo total estimado de transporte: {r.costo_total:g}",
            ))
        texto = "\n".join(lineas)
        self.texto_resultado.insert("1.0", texto)


def ejecutar_interfaz():
    raiz = tk.Tk()
    Aplicacion(raiz)
    raiz.mainloop()