"""autoexec_cambios.py — los cambios del usuario sobre el AUTOEXEC que genera contenido.autoexec.

No se guarda el texto final sino lo que el usuario ha tocado, para que siga valiendo cuando cambian los programas
marcados o la version de SD Maker:
  quitar       lineas automaticas desactivadas (se comparan sin mayusculas ni blancos de mas; el PATH no va aqui)
  path_quitar  carpetas automaticas del PATH desactivadas (por ejemplo "%1\\UTIL")
  path_anadir  carpetas que anade el usuario, al final del PATH
  anadir       lineas propias [(ancla, texto)]. El ancla es el texto de la linea automatica tras la que va: "" = al
               principio (antes del PATH), "path" = tras el PATH, "$" = al final. Si ya no existe esa linea automatica
               (porque ha cambiado lo marcado), la linea propia va al final. Una linea automatica desactivada sigue
               valiendo de ancla.
Sin cambios, contenido.autoexec escribe exactamente lo de siempre. El REBOOT.BAT del OCM aplica lo del PATH y quitar,
no las lineas propias."""
import re

from .idioma import t

CLAVE_PATH = "path"     # el ancla de «justo tras el PATH»
FIN = "$"               # el ancla de «al final»
MAX_LINEA = 127         # la linea de ordenes de MSX-DOS
MAX_PATH = 255

# Ordenes que no son un programa: internas de COMMAND2/COMMAND3 y las de los .BTM de Nextor 3.
INTERNAS = set("""ALIAS ASSIGN ATDIR ATTRIB BASIC BUFFERS CD CHDIR CLS COPY DATE DEL DIR DISKCOPY ECHO ERA ERASE EXIT
FIXDISK FORMAT HELP KMODE MD MKDIR MODE MOVE MVDIR PATH PAUSE RAMDISK RD REM REN RENAME RMDIR RNDIR SET TIME TYPE UNDEL
VER VERIFY VOL YENSLASH BEEP CALL DO ENDDO ELSE ENDIFF END FOR GOSUB GOTO IF IFF RETURN SHIFT TIMER UNSET QUIT""".split())

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def norma(texto):
    """La forma con la que se comparan las lineas: sin mayusculas ni blancos sobrantes."""
    return " ".join(texto.split()).lower()


def valida_linea(texto):
    """None si vale como linea del AUTOEXEC; si no, el texto del motivo."""
    if not texto or not texto.strip():
        return t("ae.err_vacia")
    if not texto.isascii():
        return t("ae.err_ascii")
    if _CONTROL.search(texto):
        return t("ae.err_control")
    return None


def valida_carpeta(texto):
    """None si vale como carpeta del PATH; si no, el texto del motivo."""
    error = valida_linea(texto)
    if error:
        return error
    if ";" in texto or " " in texto.strip():
        return t("ae.err_carpeta")
    return None


def _limpia(texto, valida=valida_linea):
    if not isinstance(texto, str):
        return None
    texto = texto.strip()
    return texto if valida(texto) is None else None


class Cambios:
    def __init__(self, quitar=(), path_quitar=(), path_anadir=(), anadir=()):
        self.quitar = [x for x in map(_limpia, quitar) if x]
        self.path_quitar = [x for x in map(_limpia, path_quitar) if x]
        self.path_anadir = [x for x in (_limpia(c, valida_carpeta) for c in path_anadir) if x]
        self.anadir = []
        for ancla, texto in anadir:
            texto = "" if isinstance(texto, str) and not texto.strip() else _limpia(texto)     # una en blanco vale
            ancla = _limpia(ancla) if ancla else ""
            if texto is not None and ancla is not None and "|" not in ancla:
                self.anadir.append((ancla, texto))

    def vacio(self):
        return not (self.quitar or self.path_quitar or self.path_anadir or self.anadir)

    def copia(self):
        return Cambios(self.quitar, self.path_quitar, self.path_anadir, self.anadir)

    def _clave(self):
        return (self.quitar, self.path_quitar, self.path_anadir, self.anadir)

    def __eq__(self, otro):
        return isinstance(otro, Cambios) and self._clave() == otro._clave()

    __hash__ = None

    def __bool__(self):
        return not self.vacio()

    def __repr__(self):
        return "Cambios(%r)" % (self.a_dict(),)

    # --- ajustes.json
    def a_dict(self):
        return {"quitar": list(self.quitar), "path_quitar": list(self.path_quitar),
                "path_anadir": list(self.path_anadir), "anadir": [[a, x] for a, x in self.anadir]}

    @classmethod
    def de_dict(cls, d):
        """Lo que haya en ajustes.json (o nada, o algo mal formado: se ignora lo que no valga)."""
        if not isinstance(d, dict):
            return cls()

        def lista(clave):
            v = d.get(clave)
            return v if isinstance(v, list) else []
        anadir = [(p[0], p[1]) for p in lista("anadir") if isinstance(p, (list, tuple)) and len(p) == 2
                  and isinstance(p[0], str) and isinstance(p[1], str)]
        return cls(lista("quitar"), lista("path_quitar"), lista("path_anadir"), anadir)

    # --- SDMAKER.INF (seccion [autoexec], una clave=valor por linea; el ancla de las propias no lleva "|")
    def a_lineas(self):
        L = ["quitar=" + x for x in self.quitar]
        L += ["path_quitar=" + x for x in self.path_quitar]
        L += ["path_anadir=" + x for x in self.path_anadir]
        L += ["anadir=%s|%s" % (a, x) for a, x in self.anadir]
        return L

    @classmethod
    def de_lineas(cls, lineas):
        q, pq, pa, an = [], [], [], []
        for linea in lineas:
            k, _, v = linea.strip().partition("=")
            k = k.strip().lower()
            if k == "quitar":
                q.append(v)
            elif k == "path_quitar":
                pq.append(v)
            elif k == "path_anadir":
                pa.append(v)
            elif k == "anadir" and "|" in v:
                a, _, x = v.partition("|")
                an.append((a, x))
        return cls(q, pq, pa, an)


# ------------------------------------------------------------------ el orden de las lineas
def secuencia(resto, cambios=None):
    """Las lineas en su orden real, sin quitar ninguna: [("a", clave, texto)] las automaticas (la primera, el PATH, con
    clave CLAVE_PATH y sin texto) y [("p", indice en cambios.anadir, texto)] las propias."""
    c = cambios or Cambios()
    auto = [(CLAVE_PATH, None)] + [(norma(x), x) for x in resto]
    claves = [a[0] for a in auto]
    tras, cola, cabeza = {}, [], []
    for i, (ancla, _) in enumerate(c.anadir):
        a = norma(ancla)
        if a == "":
            cabeza.append(i)
        elif a == FIN or a not in claves:
            cola.append(i)
        else:
            tras.setdefault(claves.index(a), []).append(i)

    def propias(indices):
        return [("p", i, c.anadir[i][1]) for i in indices]
    S = propias(cabeza)
    for k, (clave, texto) in enumerate(auto):
        S.append(("a", clave, texto))
        S += propias(tras.get(k, []))
    return S + propias(cola)


def _reasignar(cambios, S):
    """Escribe en cambios.anadir las lineas propias de S (con su ancla: la automatica anterior) y devuelve la lista de
    indices nuevos de cada una, en el orden de S."""
    ultima = max((j for j, e in enumerate(S) if e[0] == "a"), default=-1)
    ancla, nuevas = "", []
    for j, e in enumerate(S):
        if e[0] == "a":
            ancla = e[2] if e[2] is not None else e[1]
        else:
            nuevas.append((FIN if j > ultima else ancla, e[2]))
    cambios.anadir = nuevas


def componer(path, resto, cambios=None, propias=True):
    """Las lineas finales (sin CRLF): el PATH, lo automatico menos lo quitado y, si propias, las lineas propias."""
    c = cambios or Cambios()
    quitar = {norma(x) for x in c.quitar}
    L = []
    for e in secuencia(resto, c):
        if e[0] == "p":
            if propias:
                L.append(e[2])
        elif e[1] == CLAVE_PATH:
            carpetas = carpetas_path(path, c)
            if carpetas:
                L.append("PATH " + ";".join(carpetas))
        elif e[1] not in quitar:
            L.append(e[2])
    return L


def carpetas_path(path, cambios=None):
    c = cambios or Cambios()
    quitadas = {norma(x) for x in c.path_quitar}
    return [p for p in path if norma(p) not in quitadas] + list(c.path_anadir)


# ------------------------------------------------------------------ editar (lo que hace la ventana)
def filas(path, resto, cambios=None):
    """Las filas de la ventana, en orden: dicts con sec ("path" una carpeta del PATH o "linea"), origen ("auto" o
    "propia"), texto, activa, ref (indice en la lista del usuario, si es propia) y s (posicion en secuencia())."""
    c = cambios or Cambios()
    quitar = {norma(x) for x in c.quitar}
    quitadas = {norma(x) for x in c.path_quitar}
    out = []
    for s, e in enumerate(secuencia(resto, c)):
        if e[0] == "p":
            out.append({"sec": "linea", "origen": "propia", "texto": e[2], "activa": True, "ref": e[1], "s": s})
        elif e[1] == CLAVE_PATH:
            out += [{"sec": "path", "origen": "auto", "texto": p, "activa": norma(p) not in quitadas, "ref": None,
                     "s": s} for p in path]
            out += [{"sec": "path", "origen": "propia", "texto": p, "activa": True, "ref": i, "s": s}
                    for i, p in enumerate(c.path_anadir)]
        else:
            out.append({"sec": "linea", "origen": "auto", "texto": e[2], "activa": e[1] not in quitar, "ref": None,
                        "s": s})
    return out


def _alternar(lista, texto):
    k = norma(texto)
    if k in [norma(x) for x in lista]:
        lista[:] = [x for x in lista if norma(x) != k]
    else:
        lista.append(texto)


def alternar_linea(cambios, texto):
    """Activa o desactiva una linea automatica."""
    _alternar(cambios.quitar, texto.strip())


def alternar_carpeta(cambios, carpeta):
    """Activa o desactiva una carpeta automatica del PATH."""
    _alternar(cambios.path_quitar, carpeta.strip())


def anadir_carpeta(cambios, carpeta):
    error = valida_carpeta(carpeta)
    if error:
        raise ValueError(error)
    carpeta = carpeta.strip()
    if norma(carpeta) not in [norma(x) for x in cambios.path_anadir]:
        cambios.path_anadir.append(carpeta)


def quitar_carpeta(cambios, indice):
    del cambios.path_anadir[indice]


def anadir_linea(cambios, resto, texto, tras=None):
    """Mete una linea propia detras de la posicion tras de secuencia() (None: al final). Devuelve su indice."""
    error = valida_linea(texto)
    if error:
        raise ValueError(error)
    S = secuencia(resto, cambios)
    pos = len(S) if tras is None else tras + 1
    S.insert(pos, ("p", -1, texto.strip()))
    _reasignar(cambios, S)
    return sum(1 for e in S[:pos] if e[0] == "p")


def cambiar_linea(cambios, indice, texto):
    error = valida_linea(texto)
    if error:
        raise ValueError(error)
    cambios.anadir[indice] = (cambios.anadir[indice][0], texto.strip())


def quitar_linea(cambios, indice):
    del cambios.anadir[indice]


def mover_linea(cambios, resto, indice, delta):
    """Sube (delta=-1) o baja (+1) una linea propia un puesto en el orden real; cambia su ancla. Devuelve el indice
    nuevo."""
    S = secuencia(resto, cambios)
    pos = next(j for j, e in enumerate(S) if e[0] == "p" and e[1] == indice)
    nueva = pos + delta
    if not 0 <= nueva < len(S):
        return indice
    S[pos], S[nueva] = S[nueva], S[pos]
    _reasignar(cambios, S)
    return sum(1 for e in S[:nueva] if e[0] == "p")


# ------------------------------------------------------------------ avisos (no bloquean)
def _carpeta_en(raiz, ruta):
    """El nodo de una carpeta del PATH ("A:\\", "%1\\UTIL"...) en el arbol de la tarjeta, o None."""
    ruta = ruta.strip()
    if ruta[:2].upper() == "A:":
        ruta = ruta[2:]
    elif ruta.startswith("%1"):
        ruta = ruta[2:]
    else:
        return None
    n = raiz
    for p in [p for p in ruta.split("\\") if p]:
        n = n.hijo(p) if n is not None else None
    return n


def _existe_orden(orden, raiz, carpetas):
    nombres = [orden] if "." in orden else [orden + e for e in (".COM", ".BAT", ".BTM")]
    sitios = [raiz] + [_carpeta_en(raiz, c) for c in carpetas]
    return any(s is not None and s.hijo(n) is not None and not s.hijo(n).es_dir for s in sitios for n in nombres)


def avisos(path, resto, cambios, raiz=None):
    """[(codigo, texto)] de lo que puede salir mal con estos cambios: no_ascii, larga (mas de 127 caracteres),
    path_larga (el PATH pasa de 255) y orden (la primera palabra de una linea propia no es una orden interna ni un
    .COM / .BAT / .BTM de la raiz o del PATH de la tarjeta; solo si se da raiz, el arbol de la tarjeta)."""
    out = []
    for _, texto in cambios.anadir:
        if not texto.isascii():
            out.append(("no_ascii", t("ae.av.no_ascii", texto)))
        if len(texto) > MAX_LINEA:
            out.append(("larga", t("ae.av.larga", texto[:30], len(texto), MAX_LINEA)))
    for carpeta in cambios.path_anadir:
        if not carpeta.isascii():
            out.append(("no_ascii", t("ae.av.no_ascii", carpeta)))
    carpetas = carpetas_path(path, cambios)
    n = len(";".join(carpetas))
    if n > MAX_PATH:
        out.append(("path_larga", t("ae.av.path_larga", n, MAX_PATH)))
    if raiz is not None:
        for _, texto in cambios.anadir:
            orden = texto.split()[0].lstrip("@") if texto.split() else ""
            if (not orden or orden.upper() in INTERNAS or orden[0] in ":.$%" or any(c in orden for c in "\\/:=%")
                    or _existe_orden(orden, raiz, carpetas)):
                continue
            out.append(("orden", t("ae.av.orden", orden)))
    return out
