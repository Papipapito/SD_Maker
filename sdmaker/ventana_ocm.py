"""ventana_ocm.py — el menu de las BIOS del MSXBOOK / OneChipBook / 1chipMSX: las que lleva la tarjeta (la principal,
OCM-BIOS.DAT, y las de reserva, ALT-BIOS.DA0-.DA9) y, de cada una, las opciones de make-sdb.cmd de KdL: tipo de
maquina, disco (Nextor o MegaSDHC), teclado, logo (con su imagen), WiFi, logo del turboR y Extra-ROM."""
import base64
import copy
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import filehunter, ocm
from .idioma import t as tx


class DialogoFileHunter:
    """Búsqueda y descarga mediante la misma API que usa el menú de MSXnano."""

    def __init__(self, padre, bloque=None, tamano_kb=16, contexto=None):
        self.bloque = bloque
        self.tamano_kb = tamano_kb
        self.contexto = contexto or tx("vo.fh_contexto")
        self.entradas = []
        self.resultado = None
        self.top = tk.Toplevel(padre)
        self.top.title(tx("vo.fh_titulo"))
        self.top.transient(padre)
        self.top.resizable(False, False)
        cuerpo = ttk.Frame(self.top, padding=14)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text=tx("vo.fh_cabecera"), font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(cuerpo, text=tx("vo.fh_info"), wraplength=640, justify="left").pack(anchor="w", pady=(4, 12))
        fila = ttk.Frame(cuerpo)
        fila.pack(fill="x", pady=(0, 10))
        self.consulta = tk.StringVar(value="music" if bloque == "music" else "")
        entrada = ttk.Entry(fila, textvariable=self.consulta, width=46)
        entrada.pack(side="left", fill="x", expand=True)
        entrada.bind("<Return>", lambda _e: self._buscar())
        ttk.Button(fila, text=tx("vo.fh_buscar"), command=self._buscar).pack(side="left", padx=(8, 0))
        self.lista = tk.Listbox(cuerpo, width=88, height=10, exportselection=False)
        self.lista.pack(fill="x")
        self.lista.bind("<<ListboxSelect>>", lambda _e: self._actualizar())
        self.lista.bind("<Double-Button-1>", lambda _e: self._aceptar())
        self.detalle = ttk.Label(cuerpo, text=tx("vo.fh_escribe"), wraplength=640, justify="left")
        self.detalle.pack(anchor="w", pady=(10, 0))
        pie = ttk.Frame(cuerpo)
        pie.pack(fill="x", pady=(16, 0))
        ttk.Button(pie, text=tx("g.cancelar"), command=self.top.destroy).pack(side="right")
        self.b_descargar = ttk.Button(pie, text=tx("vo.fh_descargar"), command=self._aceptar, state="disabled")
        self.b_descargar.pack(side="right", padx=(0, 8))
        entrada.focus_set()
        self.top.grab_set()
        self.top.wait_window()

    def _indice(self):
        seleccion = self.lista.curselection()
        return seleccion[0] if seleccion else None

    def _buscar(self):
        try:
            self.top.configure(cursor="wait")
            self.top.update_idletasks()
            self.entradas = filehunter.buscar(self.consulta.get())
        except Exception as e:
            messagebox.showerror(tx("vo.fh_err_buscar"), str(e), parent=self.top)
            return
        finally:
            self.top.configure(cursor="")
        self.lista.delete(0, "end")
        for e in self.entradas:
            compatible = e["kb"] == self.tamano_kb
            self.lista.insert("end", "%4d KB  %s%s" %
                              (e["kb"], e["nombre"], "" if compatible else tx("vo.fh_no_cabe")))
        if self.entradas:
            self.lista.selection_set(0)
            self._actualizar()
        else:
            self.detalle["text"] = tx("vo.fh_sin_resultados")
            self.b_descargar["state"] = "disabled"

    def _actualizar(self):
        indice = self._indice()
        if indice is None:
            return
        e = self.entradas[indice]
        if e["kb"] == self.tamano_kb:
            self.detalle["text"] = tx("vo.fh_tam_ok", self.contexto)
            self.b_descargar["state"] = "normal"
        else:
            self.detalle["text"] = tx("vo.fh_tam_mal", e["kb"], self.tamano_kb)
            self.b_descargar["state"] = "disabled"

    def _aceptar(self):
        indice = self._indice()
        if indice is None or self.entradas[indice]["kb"] != self.tamano_kb:
            return
        if not messagebox.askyesno(tx("vo.fh_exp_titulo"), tx("vo.fh_exp_texto", self.contexto), parent=self.top):
            return
        try:
            self.top.configure(cursor="wait")
            self.top.update_idletasks()
            ruta = filehunter.descargar(self.consulta.get(), self.entradas[indice],
                                        tamano_esperado=self.tamano_kb * 1024)
        except Exception as e:
            messagebox.showerror(tx("vo.fh_err_descargar"), str(e), parent=self.top)
            return
        finally:
            self.top.configure(cursor="")
        self.resultado = ruta
        self.top.destroy()


class DialogoModulos:
    """Selector de las ROM de extensión que ocupan los bloques intercambiables de 16 KB."""

    def __init__(self, padre, pack, receta, permitidos):
        self.pack = pack
        self.modulos = copy.deepcopy(receta.get("modulos", {}))
        self.resultado = None
        self.vars = {}
        self.combos = {}
        self.auto = tx("vo.auto")
        self.nombres_pack = {b: pack.roms_para_modulo(b, receta["tipo"]) for b in permitidos}
        self.top = tk.Toplevel(padre)
        self.top.title(tx("vo.mod_titulo"))
        self.top.transient(padre)
        self.top.resizable(False, False)

        cuerpo = ttk.Frame(self.top, padding=14)
        cuerpo.pack(fill="both", expand=True)
        ttk.Label(cuerpo, text=tx("vo.mod_cabecera"), font=("Segoe UI", 13, "bold")).grid(
            row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(cuerpo, text=tx("vo.mod_info"), wraplength=610, justify="left").grid(
            row=1, column=0, columnspan=4, sticky="w", pady=(4, 14))

        etiquetas = {c: (n, slot) for c, n, slot in ocm.MODULOS}
        for fila, bloque in enumerate(permitidos, 2):
            nombre, slot = etiquetas[bloque]
            ttk.Label(cuerpo, text=nombre, font=("Segoe UI", 9, "bold")).grid(row=fila, column=0, sticky="w", pady=5)
            ttk.Label(cuerpo, text=slot).grid(row=fila, column=1, sticky="w", padx=(8, 12))
            var = tk.StringVar()
            combo = ttk.Combobox(cuerpo, textvariable=var, state="readonly", width=35)
            combo.grid(row=fila, column=2, sticky="ew", pady=5)
            combo.bind("<<ComboboxSelected>>", lambda e, b=bloque: self._seleccionar(b))
            ttk.Button(cuerpo, text=tx("g.archivo"), command=lambda b=bloque: self._archivo(b)).grid(
                row=fila, column=3, padx=(8, 0), pady=5)
            ttk.Button(cuerpo, text="File-Hunter…", command=lambda b=bloque: self._filehunter(b)).grid(
                row=fila, column=4, padx=(8, 0), pady=5)
            self.vars[bloque], self.combos[bloque] = var, combo
            self._refrescar(bloque)

        ttk.Separator(cuerpo).grid(row=5, column=0, columnspan=5, sticky="ew", pady=(12, 10))
        ttk.Label(cuerpo, text=tx("vo.mod_nota1"), foreground="#7a4c00",
                  wraplength=690, justify="left").grid(row=6, column=0, columnspan=5, sticky="w")
        ttk.Label(cuerpo, text=tx("vo.mod_nota2"), foreground="#7a4c00",
                  wraplength=690, justify="left").grid(row=7, column=0, columnspan=5, sticky="w", pady=(4, 0))
        pie = ttk.Frame(cuerpo)
        pie.grid(row=8, column=0, columnspan=5, sticky="e", pady=(16, 0))
        ttk.Button(pie, text=tx("g.cancelar"), command=self.top.destroy).pack(side="right")
        ttk.Button(pie, text=tx("g.aceptar"), command=self._aceptar).pack(side="right", padx=(0, 8))
        self.top.grab_set()
        self.top.wait_window()

    def _refrescar(self, bloque):
        especificacion = self.modulos.get(bloque)
        actual = self.auto
        if especificacion:
            if especificacion["origen"] == "pack":
                actual = especificacion["nombre"]
            else:
                actual = tx("vo.mod_archivo_de", os.path.basename(especificacion["ruta"]))
        valores = [self.auto] + self.nombres_pack[bloque]
        if actual not in valores:
            valores.append(actual)
        self.combos[bloque]["values"] = valores
        self.vars[bloque].set(actual)

    def _seleccionar(self, bloque):
        valor = self.vars[bloque].get()
        if valor == self.auto:
            self.modulos.pop(bloque, None)
        elif valor in self.nombres_pack[bloque]:
            self.modulos[bloque] = {"origen": "pack", "nombre": valor}
        self._refrescar(bloque)

    def _archivo(self, bloque):
        ruta = filedialog.askopenfilename(parent=self.top, title=tx("vo.mod_elegir"),
                                          filetypes=[(tx("vo.mod_tipo_rom"), "*.rom"), (tx("g.todos_archivos"), "*")])
        if not ruta:
            return
        try:
            tam = os.path.getsize(ruta)
        except OSError as e:
            messagebox.showerror("MSX SD Maker", str(e), parent=self.top)
            return
        if tam != 16 * ocm.K:
            messagebox.showerror(tx("vo.mod_incompatible"), tx("vo.mod_incompatible_texto", os.path.basename(ruta), tam),
                                 parent=self.top)
            return
        self.modulos[bloque] = {"origen": "archivo", "ruta": os.path.abspath(ruta)}
        self._refrescar(bloque)

    def _filehunter(self, bloque):
        d = DialogoFileHunter(self.top, bloque)
        if not d.resultado:
            return
        self.modulos[bloque] = {"origen": "archivo", "ruta": d.resultado}
        self._refrescar(bloque)

    def _aceptar(self):
        self.resultado = self.modulos
        self.top.destroy()


class DialogoBios:
    def __init__(self, padre, pack, lista):
        self.pack = pack
        self.lista = [(n, ocm.receta(r)) for n, r in copy.deepcopy(lista)]     # (las de antes no traen "menu")
        self.resultado = None
        self.actual = 0
        self.cargando = False
        self.imagen = None
        self.top = tk.Toplevel(padre)
        self.top.title(tx("vo.bios_titulo", pack.texto()))
        self.top.transient(padre)
        self.top.resizable(False, False)
        self.v = {"tipo": tk.StringVar(), "disco": tk.StringVar(), "teclado": tk.StringVar(), "logo": tk.StringVar(),
                  "wifi": tk.BooleanVar(), "logo_tr": tk.BooleanVar(), "extra": tk.StringVar(),
                  "menu": tk.StringVar()}
        self.nombre = tk.StringVar()
        self._construir()
        self._rellenar_lista()
        self._elegir(0)
        for var in self.v.values():
            var.trace_add("write", lambda *a: self._cambio())
        self.top.grab_set()
        self.top.wait_window()

    # ------------------------------------------------------------------ interfaz
    def _construir(self):
        p = {"padx": 8, "pady": 4}
        cuerpo = ttk.Frame(self.top)
        cuerpo.pack(fill="both", expand=True, **p)

        izq = ttk.LabelFrame(cuerpo, text=tx("vo.bios_lista"))
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.lb = tk.Listbox(izq, width=34, height=12, exportselection=False, font=("Consolas", 9))
        self.lb.pack(fill="both", expand=True, padx=6, pady=6)
        self.lb.bind("<<ListboxSelect>>", lambda e: self._elegir(self.lb.curselection()[0])
                     if self.lb.curselection() else None)
        fila = ttk.Frame(izq)
        fila.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Button(fila, text=tx("vo.bios_anadir"), command=self._anadir).pack(side="left")
        self.b_quitar = ttk.Button(fila, text=tx("vo.bios_quitar"), command=self._quitar)
        self.b_quitar.pack(side="left", padx=6)
        fila = ttk.Frame(izq)
        fila.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(fila, text=tx("vo.bios_nombre")).pack(side="left")
        self.c_nombre = ttk.Combobox(fila, textvariable=self.nombre, state="readonly", width=14,
                                     values=ocm.NOMBRES[1:])
        self.c_nombre.pack(side="left", padx=6)
        self.c_nombre.bind("<<ComboboxSelected>>", lambda e: self._renombrar())
        ttk.Label(izq, text=tx("vo.bios_ayuda"), justify="left").pack(anchor="w", padx=6, pady=(0, 6))

        der = ttk.LabelFrame(cuerpo, text=tx("vo.bios_opciones"))
        der.grid(row=0, column=1, sticky="nsew")
        fila = 0

        def titulo(texto):
            nonlocal fila
            ttk.Label(der, text=texto, font=("Segoe UI", 9, "bold")).grid(row=fila, column=0, sticky="nw", padx=6,
                                                                       pady=(6, 0))
        titulo(tx("vo.bios_tipo"))
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 0))
        self.r_tipo = {}
        for clave, texto in ocm.TIPOS:
            self.r_tipo[clave] = ttk.Radiobutton(caja, text=tx(texto), value=clave, variable=self.v["tipo"])
            self.r_tipo[clave].pack(anchor="w")
        fila += 1
        titulo(tx("vo.bios_disco"))
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 0))
        self.r_disco = {}
        for clave in ocm.DISCOS:
            self.r_disco[clave] = ttk.Radiobutton(caja, text=self.pack.texto_disco(clave), value=clave,
                                                  variable=self.v["disco"])
            self.r_disco[clave].pack(anchor="w")
            if clave not in self.pack.nucleos:
                self.r_disco[clave].state(["disabled"])
        fila += 1
        titulo(tx("vo.bios_teclado"))
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 0))
        self.r_teclado = {}
        for clave, texto in ocm.TECLADOS:
            self.r_teclado[clave] = ttk.Radiobutton(caja, text=tx(texto), value=clave, variable=self.v["teclado"])
            self.r_teclado[clave].pack(side="left", padx=(0, 12))
        fila += 1
        titulo(tx("vo.bios_logo"))
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 0))
        self.logos = [(c, tx(t)) for c, t, _ in ocm.LOGOS if c != "propio" or self.pack.tiene_propio()]
        self.c_logo = ttk.Combobox(caja, state="readonly", width=40, values=[t for _, t in self.logos])
        self.c_logo.pack(anchor="w")
        self.c_logo.bind("<<ComboboxSelected>>", lambda e: self.v["logo"].set(self.logos[self.c_logo.current()][0]))
        marco = ttk.Frame(caja, width=400, height=152, relief="sunken")     # los PNG de KdL miden 392x146
        marco.pack(anchor="w", pady=4)
        marco.pack_propagate(False)
        self.vista = ttk.Label(marco, anchor="center")
        self.vista.pack(fill="both", expand=True)
        fila += 1
        titulo("Option-ROM")
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 0))
        self.ch_wifi = ttk.Checkbutton(caja, text=tx("vo.bios_wifi"), variable=self.v["wifi"])
        self.ch_wifi.pack(anchor="w")
        self.ch_tr = ttk.Checkbutton(caja, text=tx("vo.bios_logo_tr"), variable=self.v["logo_tr"])
        self.ch_tr.pack(anchor="w")
        fila += 1
        titulo("Extra-ROM")
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 6))
        self.r_extra = {}
        for clave, texto, _ in ocm.EXTRAS:
            self.r_extra[clave] = ttk.Radiobutton(caja, text=tx(texto), value=clave, variable=self.v["extra"])
            self.r_extra[clave].pack(side="left", padx=(0, 12))
        fila += 1
        titulo(tx("vo.bios_menu"))
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 6))
        self.r_menu = {}
        for clave, texto in ocm.MENUS:
            self.r_menu[clave] = ttk.Radiobutton(caja, text=tx(texto), value=clave, variable=self.v["menu"])
            self.r_menu[clave].pack(anchor="w")
        fila += 1
        titulo(tx("vo.bios_avanzados"))
        caja = ttk.Frame(der)
        caja.grid(row=fila, column=1, sticky="w", pady=(6, 6))
        self.b_modulos = ttk.Button(caja, text=tx("vo.bios_elegir_roms"), command=self._modulos)
        self.b_modulos.pack(side="left")
        self.t_modulos = ttk.Label(caja, text=tx("vo.bios_automaticos"), foreground="#555555")
        self.t_modulos.pack(side="left", padx=(10, 0))
        self.resumen = ttk.Label(der, text="", foreground="#004080", wraplength=520, justify="left")
        self.resumen.grid(row=fila + 1, column=0, columnspan=2, sticky="w", padx=6, pady=(0, 6))

        pie = ttk.Frame(self.top)
        pie.pack(fill="x", **p)
        ttk.Button(pie, text=tx("g.aceptar"), command=self._aceptar).pack(side="right")
        ttk.Button(pie, text=tx("g.cancelar"), command=self.top.destroy).pack(side="right", padx=6)
        ttk.Button(pie, text=tx("vo.bios_defecto"), command=self._defecto).pack(side="left")

    # ------------------------------------------------------------------ lista
    def _rellenar_lista(self):
        self.lb.delete(0, "end")
        for nombre, r in self.lista:
            disco = {"nextor214": "Nextor 2", "nextor3": "Nextor 3", "megasd1": "MegaSDHC",
                     "megasd2": "MegaSDHC"}[r["disco"]] if r["tipo"] != "vacia" else ""
            self.lb.insert("end", "%-13s %-7s %s" % (nombre, ocm.nombre_tipo(r["tipo"]).split(" (")[0], disco))
        self.lb.selection_clear(0, "end")
        if self.lista:
            self.lb.selection_set(min(self.actual, len(self.lista) - 1))

    def _elegir(self, i):
        self.actual = i
        nombre, r = self.lista[i]
        self.cargando = True
        for k, var in self.v.items():
            var.set(r[k])
        self.cargando = False
        self.nombre.set(nombre)
        principal = nombre == "OCM-BIOS.DAT"
        self.c_nombre.state(["disabled"] if principal else ["!disabled", "readonly"])
        self.b_quitar.state(["disabled"] if principal else ["!disabled"])
        self.r_tipo["vacia"].state(["disabled"] if principal else ["!disabled"])
        self._ajustar()

    def _libre(self):
        usados = {n for n, _ in self.lista}
        for n in ["ALT-BIOS.DA%d" % i for i in list(range(1, 10)) + [0]]:
            if n not in usados:
                return n
        return None

    def _anadir(self):
        n = self._libre()
        if n is None:
            messagebox.showinfo("MSX SD Maker", tx("vo.bios_diez"), parent=self.top)
            return
        self.lista.append((n, ocm.receta(self.lista[self.actual][1], tipo="turbor"
                                         if self.lista[self.actual][1]["tipo"] == "msx2p" else "msx2p")))
        self.actual = len(self.lista) - 1
        self._rellenar_lista()
        self._elegir(self.actual)

    def _quitar(self):
        if self.actual == 0:
            return
        del self.lista[self.actual]
        self.actual = max(0, self.actual - 1)
        self._rellenar_lista()
        self._elegir(self.actual)

    def _renombrar(self):
        nuevo = self.nombre.get()
        if any(n == nuevo for k, (n, _) in enumerate(self.lista) if k != self.actual):
            messagebox.showwarning("MSX SD Maker", tx("vo.bios_repetida", nuevo), parent=self.top)
            self.nombre.set(self.lista[self.actual][0])
            return
        self.lista[self.actual] = (nuevo, self.lista[self.actual][1])
        self._rellenar_lista()

    # ------------------------------------------------------------------ opciones
    def _cambio(self):
        if self.cargando:
            return
        self._ajustar()

    def _modulos(self):
        r = self.lista[self.actual][1]
        d = DialogoModulos(self.top, self.pack, r, ocm.que_se_puede(r["tipo"])["modulos"])
        if d.resultado is not None:
            nuevo = copy.deepcopy(r)
            nuevo["modulos"] = d.resultado
            self.lista[self.actual] = (self.lista[self.actual][0], ocm.receta(nuevo))
            self._ajustar()

    def _ajustar(self):
        """Lo que no vale en el tipo elegido se corrige y se desactiva; se guarda la receta y se pinta el logo."""
        tipo = self.v["tipo"].get()
        q = ocm.que_se_puede(tipo)
        self.cargando = True
        if q["discos"] and self.v["disco"].get() not in q["discos"]:
            self.v["disco"].set(next(d for d in q["discos"] if d in self.pack.nucleos))
        if q["teclados"] and self.v["teclado"].get() not in q["teclados"]:
            self.v["teclado"].set("bsl")
        if self.v["logo"].get() == "propio" and tipo != "msx2p":
            self.v["logo"].set("2")
        if not q["menu"] and self.v["menu"].get() != "no":
            self.v["menu"].set("no")
        self.cargando = False
        for clave, rb in self.r_disco.items():
            rb.state(["!disabled"] if clave in q["discos"] and clave in self.pack.nucleos else ["disabled"])
        for clave, rb in self.r_teclado.items():
            rb.state(["!disabled"] if clave in q["teclados"] else ["disabled"])
        for clave, rb in self.r_extra.items():
            rb.state(["!disabled"] if q["extra"] else ["disabled"])
        for clave, rb in self.r_menu.items():
            rb.state(["!disabled"] if q["menu"] else ["disabled"])
        self.c_logo.state(["!disabled", "readonly"] if q["logo"] else ["disabled"])
        propio = self.v["logo"].get() == "propio"
        self.ch_wifi.state(["!disabled"] if q["wifi"] and not propio else ["disabled"])
        self.ch_tr.state(["!disabled"] if q["logo_tr"] else ["disabled"])
        self.b_modulos.state(["!disabled"] if q["modulos"] else ["disabled"])
        codigos = [c for c, _ in self.logos]
        if self.v["logo"].get() in codigos:
            self.c_logo.current(codigos.index(self.v["logo"].get()))
        r = {k: var.get() for k, var in self.v.items()}
        r["modulos"] = copy.deepcopy(self.lista[self.actual][1].get("modulos", {}))
        try:
            r = ocm.receta(r)
        except ValueError as e:
            self.resumen["text"] = str(e)
            return
        antes = self.lista[self.actual][1]
        if self.actual == 0 and antes["disco"] != r["disco"]:
            # la principal cambia de Nextor/MegaSDHC: las de reserva que llevaban el mismo la siguen
            for k, (n, otra) in enumerate(self.lista[1:], 1):
                if otra["disco"] == antes["disco"] and otra["tipo"] != "vacia":
                    try:
                        self.lista[k] = (n, ocm.receta(otra, disco=r["disco"]))
                    except ValueError:
                        pass
        self.lista[self.actual] = (self.lista[self.actual][0], r)
        self._rellenar_lista()
        personalizados = []
        etiquetas = {c: n for c, n, _ in ocm.MODULOS}
        for bloque, especificacion in r["modulos"].items():
            nombre = especificacion.get("nombre") or os.path.basename(especificacion["ruta"])
            personalizados.append("%s: %s" % (etiquetas[bloque], nombre))
        self.t_modulos["text"] = "; ".join(personalizados) if personalizados else tx("vo.bios_automaticos")
        texto = ocm.describir(r, self.pack)
        if propio and q["logo"]:
            texto += tx("vo.bios_nota_propio")
        if r["tipo"] == "turbor":
            texto += tx("vo.bios_nota_turbor")
        if r["disco"].startswith("megasd") and r["tipo"] != "vacia":
            texto += tx("vo.bios_nota_megasd")
        if r["menu"] != "no":
            texto += tx("vo.bios_nota_menu")
            if not propio and not r["wifi"]:
                texto += tx("vo.bios_nota_menu_sin_fh")
        self.resumen["text"] = texto
        self._pintar_logo(r["logo"] if q["logo"] else None, r["tipo"])

    def _pintar_logo(self, codigo, tipo):
        png = self.pack.logo_png(codigo) if codigo else None
        if png is None:
            self.imagen = None
            self.vista.configure(image="", text=tx("vo.logo_sin_imagen") if tipo in ("msx2p", "msx2p33") else
                                 tx("vo.logo_fijo") if tipo != "vacia" else "-", width=40)
            return
        try:
            self.imagen = tk.PhotoImage(data=base64.b64encode(png).decode("ascii"))
            self.vista.configure(image=self.imagen, text="", width=0)
        except tk.TclError:
            self.imagen = None
            self.vista.configure(image="", text=tx("vo.logo_error"))

    # ------------------------------------------------------------------ fin
    def _defecto(self):
        sistema = "nextor3" if self.lista[0][1]["disco"] == "nextor3" else "nextor214"
        self.lista = ocm.por_defecto(sistema)
        self.actual = 0
        self._rellenar_lista()
        self._elegir(0)

    def _aceptar(self):
        try:
            ocm.comprobar_lista(self.lista)
        except ValueError as e:
            messagebox.showerror("MSX SD Maker", str(e), parent=self.top)
            return
        self.resultado = self.lista
        self.top.destroy()


def elegir(padre, pack, lista):
    """Abre el menu; devuelve la lista nueva o None si se cancela."""
    return DialogoBios(padre, pack, lista).resultado
