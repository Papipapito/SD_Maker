"""ventana_autoexec.py — «Editar AUTOEXEC»: las lineas que genera SD Maker (con casilla para quitarlas), las del usuario
(donde las ponga) y las carpetas del PATH, con la vista previa del texto final y los avisos. Edita un Cambios
(autoexec_cambios.py); la ventana principal los guarda en ajustes.json y proceso.crear los lleva a la tarjeta (SDMAKER.INF),
y «Actualizar tarjeta» los respeta."""
import sys
import tkinter as tk
from tkinter import font as tkfont, messagebox, simpledialog, ttk

from . import autoexec_cambios as ac
from .idioma import t as tx

SI, NO = "[x]", "[ ]"


def normalizar_carpeta(texto):
    """Una carpeta escrita a secas (JUEGOS) es de la unidad de arranque: %1\\JUEGOS."""
    texto = texto.strip()
    if texto and not texto.startswith("%") and ":" not in texto:
        return "%1\\" + texto.lstrip("\\")
    return texto


class DialogoAutoexec:
    """path, resto = contenido.lineas_autoexec(...) de lo que hay marcado; raiz = el arbol de la tarjeta (para los
    avisos; puede ser None); cambios = los de ahora. Al cerrar con Aceptar, self.resultado es el Cambios nuevo; si no,
    None. bloquear=False: no espera a que se cierre (para las pruebas de la ventana)."""

    def __init__(self, padre, path, resto, raiz, cambios, nombre="AUTOEXEC.BAT", ocm=False, bloquear=True, info=()):
        self.path, self.resto, self.raiz, self.ocm = list(path), list(resto), raiz, ocm
        self.info = list(info)          # avisos de haber leido el AUTOEXEC de una tarjeta
        self.nombre = nombre
        self.cambios = (cambios or ac.Cambios()).copia()
        self.resultado = None
        self.filas = {}                 # iid -> fila de autoexec_cambios.filas()
        self.iid_path, self.s_path = None, 0
        self.top = tk.Toplevel(padre)
        self.top.title(tx("ae.titulo"))
        self.top.transient(padre)
        self._construir()
        self._pintar()
        self.top.update_idletasks()
        self.top.minsize(max(760, self.top.winfo_reqwidth()), self.top.winfo_reqheight())
        if bloquear:
            self.top.grab_set()
            self.top.wait_window()

    # ------------------------------------------------------------------ ventana
    def _construir(self):
        ttk.Style(self.top).configure("Ae.Treeview", rowheight=tkfont.nametofont("TkDefaultFont").metrics(
            "linespace") + 6)
        f = ttk.Frame(self.top, padding=12)
        f.pack(fill="both", expand=True)
        pie = ttk.Frame(f)
        pie.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(pie, text=tx("g.cancelar"), command=self._cancelar).pack(side="right")
        ttk.Button(pie, text=tx("g.aceptar"), command=self._aceptar).pack(side="right", padx=(0, 8))
        ttk.Button(pie, text=tx("ae.b_volver"), command=self._volver).pack(side="left")
        ttk.Label(f, text=tx("ae.cabecera", self.nombre), font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
        info = tx("ae.info") + ("\n" + tx("ae.nota_ocm") if self.ocm else "")
        ttk.Label(f, text=info, wraplength=760, justify="left").pack(anchor="w", pady=(2, 8))
        cuerpo = ttk.Frame(f)
        cuerpo.pack(fill="both", expand=True)
        botones = ttk.Frame(cuerpo)
        botones.pack(side="right", fill="y", padx=(10, 0))
        self.b_anadir = ttk.Button(botones, text=self._puntos("ae.b_anadir"), command=self._anadir)
        self.b_editar = ttk.Button(botones, text=self._puntos("ae.b_editar"), command=self._editar)
        self.b_quitar = ttk.Button(botones, text=tx("ae.b_quitar"), command=self._quitar)
        self.b_subir = ttk.Button(botones, text=tx("ae.b_subir"), command=lambda: self._mover(-1))
        self.b_bajar = ttk.Button(botones, text=tx("ae.b_bajar"), command=lambda: self._mover(1))
        self.b_carpeta = ttk.Button(botones, text=self._puntos("ae.b_carpeta"), command=self._carpeta)
        for b in (self.b_anadir, self.b_editar, self.b_quitar, self.b_subir, self.b_bajar, self.b_carpeta):
            b.pack(fill="x", pady=2)
        lista = ttk.Frame(cuerpo)
        lista.pack(side="left", fill="both", expand=True)
        self.arbol = ttk.Treeview(lista, columns=("marca", "origen"), height=12, style="Ae.Treeview",
                                  selectmode="browse")
        self.arbol.heading("#0", text=tx("ae.col_texto"))
        self.arbol.heading("marca", text="")
        self.arbol.heading("origen", text=tx("ae.col_origen"))
        self.arbol.column("#0", width=430, stretch=True)
        self.arbol.column("marca", width=44, stretch=False, anchor="center")
        self.arbol.column("origen", width=100, stretch=False)
        barra = ttk.Scrollbar(lista, orient="vertical", command=self.arbol.yview)
        self.arbol.configure(yscrollcommand=barra.set)
        self.arbol.pack(side="left", fill="both", expand=True)
        barra.pack(side="left", fill="y")
        self.arbol.bind("<Button-1>", self._clic)
        self.arbol.bind("<space>", lambda e: self._alternar(self.arbol.focus()))
        self.arbol.bind("<Double-1>", self._doble)
        self.arbol.bind("<<TreeviewSelect>>", lambda e: self._botones())
        ttk.Label(f, text=tx("ae.vista")).pack(anchor="w", pady=(8, 0))
        self.vista = tk.Text(f, height=8, wrap="none", font=("Courier", 9))
        self.vista.pack(fill="x")
        ttk.Label(f, text=tx("ae.avisos")).pack(anchor="w", pady=(6, 0))
        self.avisos = ttk.Label(f, text="", justify="left", wraplength=760, foreground="#b00000")
        self.avisos.pack(anchor="w")

    def _puntos(self, clave):
        texto = tx(clave)
        return texto if sys.platform == "darwin" else texto.replace("…", "...")

    # ------------------------------------------------------------------ pintar
    @staticmethod
    def _clave(fila):
        return (fila["sec"], fila["origen"], fila["ref"] if fila["origen"] == "propia" else fila["texto"])

    def _pintar(self, seleccion=None):
        """Rehace la lista, la vista previa y los avisos. seleccion = la clave de la fila que queda elegida."""
        a = self.arbol
        a.delete(*a.get_children())
        self.filas, self.iid_path, padre, elegido = {}, None, "", None
        for fila in ac.filas(self.path, self.resto, self.cambios):
            if fila["sec"] == "path":
                if self.iid_path is None:
                    self.iid_path = a.insert("", "end", text=tx("ae.seccion_path"), open=True)
                    self.s_path = fila["s"]
                padre = self.iid_path
            else:
                padre = ""
            marca = SI if fila["activa"] else NO
            iid = a.insert(padre, "end", text=fila["texto"], values=(marca, tx(
                "ae.origen_auto" if fila["origen"] == "auto" else "ae.origen_propia")))
            self.filas[iid] = fila
            if seleccion is not None and self._clave(fila) == seleccion:
                elegido = iid
        if elegido:
            a.selection_set(elegido)
            a.focus(elegido)
            a.see(elegido)
        self._botones()
        self.vista.configure(state="normal")
        self.vista.delete("1.0", "end")
        self.vista.insert("end", "\n".join(ac.componer(self.path, self.resto, self.cambios)))
        self.vista.configure(state="disabled")
        avisos = ac.avisos(self.path, self.resto, self.cambios, self.raiz)
        avisos = self.info + [texto for _, texto in avisos]
        self.avisos["text"] = "\n".join(avisos) if avisos else tx("ae.sin_avisos")
        self.avisos["foreground"] = "#b00000" if avisos else ""

    def _fila(self):
        """La fila elegida (o None; la cabecera PATH no cuenta)."""
        sel = self.arbol.selection()
        return self.filas.get(sel[0]) if sel else None

    def _botones(self):
        fila = self._fila()
        propia = fila is not None and fila["origen"] == "propia"
        linea_propia = propia and fila["sec"] == "linea"
        self.b_editar.state(["!disabled"] if propia else ["disabled"])
        self.b_subir.state(["!disabled"] if linea_propia else ["disabled"])
        self.b_bajar.state(["!disabled"] if linea_propia else ["disabled"])
        self.b_quitar.state(["!disabled"] if fila is not None else ["disabled"])
        self.b_quitar["text"] = tx("ae.b_quitar" if propia or fila is None else (
            "ae.b_desactivar" if fila["activa"] else "ae.b_activar"))

    # ------------------------------------------------------------------ acciones
    def _clic(self, evento):
        if self.arbol.identify_region(evento.x, evento.y) == "cell" and self.arbol.identify_column(evento.x) == "#1":
            self._alternar(self.arbol.identify_row(evento.y))

    def _doble(self, evento):
        if self.arbol.identify_region(evento.x, evento.y) == "tree":
            self._editar()

    def _alternar(self, iid):
        fila = self.filas.get(iid)
        if fila is None or fila["origen"] != "auto":
            return
        if fila["sec"] == "path":
            ac.alternar_carpeta(self.cambios, fila["texto"])
        else:
            ac.alternar_linea(self.cambios, fila["texto"])
        self._pintar(self._clave(fila))

    def _preguntar(self, titulo, texto, inicial="", valida=ac.valida_linea):
        """Pide un texto hasta que valga; None si se cancela."""
        while True:
            valor = simpledialog.askstring(tx(titulo), tx(texto), initialvalue=inicial, parent=self.top)
            if valor is None:
                return None
            error = valida(valor)
            if error is None:
                return valor.strip()
            messagebox.showerror(tx("ae.err_titulo"), error, parent=self.top)
            inicial = valor

    def _anadir(self):
        valor = self._preguntar("ae.dlg_linea_titulo", "ae.dlg_linea")
        if valor is None:
            return
        fila = self._fila()
        if fila is not None:
            tras = fila["s"]
        elif self.arbol.selection() and self.arbol.selection()[0] == self.iid_path:
            tras = self.s_path
        else:
            tras = None
        i = ac.anadir_linea(self.cambios, self.resto, valor, tras)
        self._pintar(("linea", "propia", i))

    def _editar(self):
        fila = self._fila()
        if fila is None or fila["origen"] != "propia":
            return
        if fila["sec"] == "linea":
            valor = self._preguntar("ae.dlg_linea_titulo", "ae.dlg_linea", fila["texto"])
            if valor is not None:
                ac.cambiar_linea(self.cambios, fila["ref"], valor)
        else:
            valor = self._preguntar("ae.dlg_carpeta_titulo", "ae.dlg_carpeta", fila["texto"], self._valida_carpeta)
            if valor is not None:
                self.cambios.path_anadir[fila["ref"]] = normalizar_carpeta(valor)
        self._pintar(self._clave(fila))

    @staticmethod
    def _valida_carpeta(texto):
        return ac.valida_carpeta(normalizar_carpeta(texto))

    def _quitar(self):
        fila = self._fila()
        if fila is None:
            return
        if fila["origen"] == "auto":
            self._alternar(self.arbol.selection()[0])
            return
        if fila["sec"] == "linea":
            ac.quitar_linea(self.cambios, fila["ref"])
        else:
            ac.quitar_carpeta(self.cambios, fila["ref"])
        self._pintar()

    def _mover(self, delta):
        fila = self._fila()
        if fila is None or fila["origen"] != "propia" or fila["sec"] != "linea":
            return
        i = ac.mover_linea(self.cambios, self.resto, fila["ref"], delta)
        self._pintar(("linea", "propia", i))

    def _carpeta(self):
        valor = self._preguntar("ae.dlg_carpeta_titulo", "ae.dlg_carpeta", "", self._valida_carpeta)
        if valor is None:
            return
        ac.anadir_carpeta(self.cambios, normalizar_carpeta(valor))
        self._pintar(("path", "propia", len(self.cambios.path_anadir) - 1))

    def _volver(self):
        if messagebox.askyesno(tx("ae.titulo"), tx("ae.volver_pregunta"), icon="warning", default="no",
                               parent=self.top):
            self.cambios = ac.Cambios()
            self._pintar()

    def _aceptar(self):
        self.resultado = self.cambios
        self.top.destroy()

    def _cancelar(self):
        self.top.destroy()


def abrir(padre, path, resto, raiz, cambios, nombre="AUTOEXEC.BAT", ocm=False, info=()):
    """Abre la ventana y espera. Devuelve el Cambios nuevo (Aceptar) o None (Cancelar)."""
    return DialogoAutoexec(padre, path, resto, raiz, cambios, nombre, ocm, info=info).resultado
