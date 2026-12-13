"""ocm.py — MSXBOOK, OneChipBook, 1chipMSX y demas maquinas con OCM-PLD: la tarjeta se hace con el OCM-SDBIOS Pack de
KdL, que el usuario deja junto al programa, en la carpeta OCM-SDBIOS (el .7z tal como se descarga, o descomprimido).

MSX SD Maker NO lleva nada del pack: las BIOS llevan ROMs de sistema con derechos de terceros. Del pack salen
  make/roms/            las ROMs con las que se monta OCM-BIOS.DAT (el encadenado de make-sdb.cmd, firmware 2 y 3)
  make/sdcreate/os/     MSXDOS2.SYS, NEXTOR.SYS (2.1), COMMAND2.COM y N3XTOR.ZIP (NEXTOR.SYS 3, COMMAND3.COM, UTILS, HELP)
  make/sdcreate/help/   HELP
  make/sdcreate/utils/  UTILS (OCMINFO, SETSMART, SDBIOS.BTM, XSYS3.BTM...)
  make/make-sdb.cmd     solo para saber que ROM de Nextor usa cada opcion y su version

Lo que exige la IPL-ROM del OCM (ocm_iplrom_fat_driver.asm, OCM-PLD 3.9): tabla de particiones (coge la primera entrada
con sector de inicio distinto de 0, sin mirar el tipo), FAT12/16 en esa particion (FAT32 no), OCM-BIOS.DAT (o .DA0-.DA9:
la primera que encuentra) en la RAIZ, y sus 512 KB SEGUIDOS desde su primer cluster: los lee de un tiron. Si algo falla
arranca en silencio la BIOS de la flash (EPBIOS). Aqui OCM-BIOS.DAT es el primer fichero de la raiz y queda en el
cluster 2, como lo deja el sdcreate.cmd de KdL (RTCSAVE y las IPL anteriores a OCM-PLD 3.9.1 lo necesitan ahi)."""
import hashlib
import io
import os
import re
import sys
import tempfile
import zipfile

from . import carpeta_programa as _carpeta_programa
from .idioma import t as _t, tr

K = 1024
CARPETA = "OCM-SDBIOS"          # junto al programa: ahi se deja el pack de KdL

# Cada BIOS se describe con un dict (una "receta"), con las mismas opciones que los menus de make-sdb.cmd mas las
# MSX1 y MSX2 que monta su update-all.cmd:
#   tipo     msx2p (firmware 2: MSX2+, OCM-PLD 3.4 o posterior), turbor (firmware 3, "experimental"), msx2, msx1,
#            msx2p33 (firmware 1: MSX2+ para OCM-PLD 3.0-3.3.3, disco de 64 KB) o vacia (firmware 4: 512 KB de FF, la
#            IPL no la acepta y arranca la BIOS de la flash)
#   disco    nextor214 / nextor3 (las ROM de Nextor del menu Disk-ROM) o megasd1 / megasd2 (MegaSDHC FAT16X, MSX-DOS 2,
#            una o dos ranuras SD)
#   teclado  yen, bsl (barra invertida) o wst (occidental); el turboR no tiene occidental
#   logo     0-9 / A-E (el menu Kanji-ROM) o "propio" (KNCUSTOM.ROM + MSXPPOPT.ROM del ++Logo Toolkit); solo MSX2+
#   wifi     BIOS del ESP8266 en la Option-ROM (MSX2+ y turboR)
#   logo_tr  logo del turboR en la Option-ROM (solo turboR)
#   extra    3 BASIC'n turbo 2.1, 2 BASIC'n plus 2.0, 1 ninguna
#   menu     el menu de la SD de github.com/Papipapito/OCM-BIOS-menu (navegador de ROM/DSK, ZIP y File-Hunter), que va
#            dentro de la Music-ROM: "no", "manual" (sale con la G pulsada al encender) o "auto" (en cada arranque).
#            Solo MSX2+ (firmware 2) y con la MSX2PMUS.ROM del pack; sin CALL MUSIC. Ver poner_menu.
#   modulos  ROMs de 16 KB que sustituyen los bloques extra, music u option. Cada valor es
#            {"origen": "pack", "nombre": "UTIL.ROM"} o {"origen": "archivo", "ruta": "/.../UTIL.ROM"}.
# Los bloques (firmware 2 y 3, y MSX1/MSX2): DISK 128K + MAIN 32K + EXTRA 16K + MUSIC 16K + SUB 16K + KANJI 32K +
# OPTION 16K + JIS1 128K + JIS2 128K. Firmware 1: DISK 64K + MAIN + SUB + MUSIC + JIS1 + FREE + KANJI + FREE*2 + EXTRA
# + FREE*2 + 128K de FF.
# Los textos que ve el usuario son claves de idioma.py (t(clave)); los que no cambian de idioma van tal cual.
TIPOS = [("msx2p", "o.tipo.msx2p"), ("turbor", "o.tipo.turbor"), ("msx2", "MSX2"), ("msx1", "MSX1"),
         ("msx2p33", "o.tipo.msx2p33"), ("vacia", "o.tipo.vacia")]
NOMBRE_TIPO = {"msx2p": "MSX2+", "turbor": "turboR", "msx2": "MSX2", "msx1": "MSX1", "msx2p33": "MSX2+ (OCM-PLD 3.0-3.3)",
               "vacia": "o.nombre_tipo.vacia"}
DISCOS = ["nextor214", "nextor3", "megasd1", "megasd2"]
MAIN = {"msx2p": {"yen": "A1WSXYEN.ROM", "bsl": "A1WSXBSL.ROM", "wst": "A1WSXWST.ROM"},
        "turbor": {"yen": "MSXTRYEN.ROM", "bsl": "MSXTRBSL.ROM"},
        "msx2": {"yen": "MSX2-YEN.ROM", "bsl": "MSX2-BSL.ROM", "wst": "MSX2-WST.ROM"},
        "msx1": {"yen": "MSX1-YEN.ROM", "bsl": "MSX1-BSL.ROM", "wst": "MSX1-WST.ROM"}}
MAIN["msx2p33"] = MAIN["msx2p"]
TECLADOS = [("bsl", "o.teclado.bsl"), ("yen", "o.teclado.yen"), ("wst", "o.teclado.wst")]
EXTRAS = [("3", "BASIC'n turbo 2.1", "XBASIC21.ROM"), ("2", "BASIC'n plus 2.0", "XBASIC20.ROM"),
          ("1", "o.extra.ninguna", "FREE16KB.ROM")]
LOGOS = [("2", "o.logo.2", "KNMSXPPL.ROM"), ("1", "MSX2+", "KNMFIXV2.ROM"), ("0", "o.logo.0", "KNNOLOGO.ROM"),
         ("B", "o.logo.B", "KNOCMGV2.ROM"), ("9", "1chipMSX-Kai (HRA!)", "KNMKAI15.ROM"),
         ("3", "Sony", "KNSONYV2.ROM"), ("4", "Philips", "KNPHILV2.ROM"), ("D", "Panasonic", "KNPANAV1.ROM"),
         ("5", "o.logo.5", "KNZNEOKR.ROM"), ("6", "o.logo.6", "KNZNEOBR.ROM"),
         ("7", "SX-1 (8bits4ever)", "KNSX-1V4.ROM"), ("A", "SX-2 (8bits4ever)", "KNSX-2V4.ROM"),
         ("E", "SX-E (8bits4ever)", "KNSX-EV7.ROM"), ("8", "SM-X (Victor Trucco)", "KNSM-XV2.ROM"),
         ("C", "u2-SX (Denjhang)", "KNU2SXV3.ROM"), ("propio", "o.logo.propio", "KNCUSTOM.ROM")]
TAMANOS = {"disk": 128 * K, "main": 32 * K, "extra": 16 * K, "music": 16 * K, "sub": 16 * K, "kanji": 32 * K,
           "option": 16 * K, "jis1": 128 * K, "jis2": 128 * K}
MODULOS = [("extra", "Extra-ROM", "slot 3-3"), ("music", "Music-ROM / MSX-MUSIC", "slot 0-2"),
           ("option", "Option-ROM", "slot 0-3")]
# Sólo estas ROM del pack son intercambiables con seguridad en cada bloque. Que otra ROM mida 16 KB no basta:
# CBIOSSUB, 2PEXTRTC, etc. pertenecen a otros slots y antes aparecían mezcladas en los tres desplegables.
MODULOS_SEGUROS = {
    "extra": ["FREE16KB.ROM", "XBASIC20.ROM", "XBASIC21.ROM"],
    "music": ["FREE16KB.ROM", "MSX2PMUS.ROM", "MSXTRMUS.ROM"],
    "option": ["FREE16KB.ROM", "EMPTYOPT.ROM", "ESP8266E.ROM", "ESP8266M.ROM", "MSXPPOPT.ROM", "MSXTROPT.ROM"],
}
MENUS = [("no", "o.menu.no"), ("manual", "o.menu.manual"), ("auto", "o.menu.auto")]
DEFECTO = {"tipo": "msx2p", "disco": "nextor214", "teclado": "bsl", "logo": "2", "wifi": True, "logo_tr": True,
           "extra": "3", "menu": "no", "modulos": {}}
FLASHEO = ("PLDFLASH.COM", "SMXFLASH.COM")      # flashean el FPGA: solo si se piden (grupo "flash")
NOMBRES = ["OCM-BIOS.DAT"] + ["ALT-BIOS.DA%d" % i for i in range(10)]


def nombre_tipo(tipo, lang=None):
    return tr(lang, NOMBRE_TIPO[tipo])


def que_se_puede(tipo):
    """Que opciones tienen sentido en ese tipo (para la ventana y para normalizar)."""
    return {"discos": ["megasd1", "megasd2"] if tipo == "msx2p33" else [] if tipo == "vacia" else list(DISCOS),
            "teclados": list(MAIN.get(tipo, {})), "logo": tipo in ("msx2p", "msx2p33"),
            "wifi": tipo in ("msx2p", "turbor"), "logo_tr": tipo == "turbor", "extra": tipo != "vacia",
            "menu": tipo == "msx2p",
            "modulos": (["extra", "music"] if tipo == "msx2p33" else [] if tipo == "vacia" else
                        ["extra", "music", "option"])}


def receta(r=None, **cambios):
    """Una receta completa y valida (lo que no tenga sentido en su tipo queda en su valor por defecto)."""
    o = dict(DEFECTO)
    o["modulos"] = {}
    o.update(r or {})
    o.update(cambios)
    if o["tipo"] not in NOMBRE_TIPO:
        raise ValueError(_t("o.err.tipo", ", ".join(NOMBRE_TIPO)))
    q = que_se_puede(o["tipo"])
    if q["discos"] and o["disco"] not in q["discos"]:
        raise ValueError(_t("o.err.discos", nombre_tipo(o["tipo"]), ", ".join(q["discos"])))
    if q["teclados"] and o["teclado"] not in q["teclados"]:
        raise ValueError(_t("o.err.teclados", nombre_tipo(o["tipo"]), ", ".join(q["teclados"])))
    o["logo"] = str(o["logo"]) if o["logo"] == "propio" else str(o["logo"]).upper()
    if o["logo"] not in {c for c, _, _ in LOGOS} or (o["logo"] == "propio" and o["tipo"] != "msx2p"):
        raise ValueError(_t("o.err.logo"))
    if o["extra"] not in {c for c, _, _ in EXTRAS}:
        raise ValueError(_t("o.err.extra"))
    o["menu"] = str(o.get("menu") or "no").lower()
    if o["menu"] not in {c for c, _ in MENUS}:
        raise ValueError(_t("o.err.menu"))
    if not q["menu"]:
        o["menu"] = "no"
    modulos = o.get("modulos") or {}
    if not isinstance(modulos, dict):
        raise ValueError(_t("o.err.modulos_formato"))
    normalizados = {}
    for bloque, especificacion in modulos.items():
        if bloque not in {x[0] for x in MODULOS}:
            raise ValueError(_t("o.err.modulo_desconocido", bloque))
        if bloque not in q["modulos"]:
            continue
        if not isinstance(especificacion, dict):
            raise ValueError(_t("o.err.modulo_formato", bloque))
        origen = especificacion.get("origen")
        if origen == "pack":
            nombre = os.path.basename(str(especificacion.get("nombre", "")))
            if not nombre or not nombre.lower().endswith(".rom"):
                raise ValueError(_t("o.err.rom_pack", bloque))
            normalizados[bloque] = {"origen": "pack", "nombre": nombre}
        elif origen == "archivo":
            ruta = os.path.abspath(os.path.expanduser(str(especificacion.get("ruta", ""))))
            if not ruta.lower().endswith(".rom"):
                raise ValueError(_t("o.err.rom_archivo", bloque))
            normalizados[bloque] = {"origen": "archivo", "ruta": ruta}
        else:
            raise ValueError(_t("o.err.origen", bloque))
    o["modulos"] = normalizados
    if o["menu"] != "no" and "music" in normalizados:
        raise ValueError(_t("o.err.menu_music"))
    o["wifi"], o["logo_tr"] = bool(o["wifi"]), bool(o["logo_tr"])
    return o


def leer_receta(texto):
    """"turbor,nextor3,yen,logo=B,sin-wifi,extra=2,menu-auto" -> receta (para la linea de ordenes)."""
    r = {}
    for t in (x.strip() for x in texto.split(",") if x.strip()):
        tl = t.lower()
        if tl in NOMBRE_TIPO:
            r["tipo"] = tl
        elif tl in DISCOS:
            r["disco"] = tl
        elif tl in ("bsl", "yen", "wst"):
            r["teclado"] = tl
        elif tl in ("wifi", "sin-wifi"):
            r["wifi"] = tl == "wifi"
        elif tl in ("logo-tr", "sin-logo-tr"):
            r["logo_tr"] = tl == "logo-tr"
        elif tl in ("menu-manual", "menu-auto", "sin-menu"):
            r["menu"] = {"menu-manual": "manual", "menu-auto": "auto", "sin-menu": "no"}[tl]
        elif tl.startswith("logo="):
            r["logo"] = t[5:]
        elif tl.startswith("extra="):
            r["extra"] = t[6:]
        else:
            raise ValueError("no entiendo %r en la BIOS %r" % (t, texto))
    return receta(r)


def por_defecto(sistema="nextor214"):
    """[(nombre, receta)]: la principal (MSX2+ con WiFi) y una turboR de reserva; con Nextor 3, otra con Nextor 2.1.4."""
    lista = [("OCM-BIOS.DAT", receta(disco=sistema)), ("ALT-BIOS.DA1", receta(tipo="turbor", disco=sistema))]
    if sistema == "nextor3":
        lista.append(("ALT-BIOS.DA2", receta(disco="nextor214")))
    return lista


# ------------------------------------------------------------------ el pack
class Pack:
    """Un OCM-SDBIOS Pack abierto. Solo se leen make/roms, make/sdcreate, make/make-sdb.cmd y readme.txt (en memoria)."""

    def __init__(self, ruta, ficheros):
        self.ruta = ruta
        self.f = {}              # "make/roms/a1wsxbsl.rom" -> (nombre original, datos, mtime)
        for nombre, (datos, mtime) in ficheros.items():
            self.f[nombre.replace("\\", "/").lower()] = (nombre.replace("\\", "/"), datos, mtime)
        m = re.search(rb"OCM-SDBIOS Pack v([0-9.]+)", self.datos("readme.txt") or b"")
        self.version = m.group(1).decode() if m else "?"
        self.nucleos = self._nucleos()

    def datos(self, ruta):
        e = self.f.get(ruta.lower())
        return e[1] if e else None

    def _nucleos(self):
        """{disco: (rom, texto)} sacado del menu Disk-ROM de make-sdb.cmd (asi se sigue al pack): nextor214, nextor3,
        megasd1 y megasd2."""
        sdb = (self.datos("make/make-sdb.cmd") or b"").decode("latin-1")
        textos = dict(re.findall(r"echo (\d) = ((?:Nextor Kernel|MegaSDHC)[^\r\n]*)", sdb))
        out = {}
        for ident, rom in re.findall(r'if "%ID%"=="(\d)" set DISK=([\w.-]+\.ROM)', sdb, re.I):
            t = textos.get(ident, "")
            m = re.search(r"Nextor Kernel v(\d[\w. ]*?) Single", t)
            if m:
                clave = {"2": "nextor214", "3": "nextor3"}.get(m.group(1)[0])
                texto = "Nextor " + m.group(1)
            elif t.startswith("MegaSDHC"):
                clave = "megasd2" if "Double" in t else "megasd1"
                texto = "MegaSDHC FAT16X"       # el texto completo, en el idioma de la ventana: texto_disco
            else:
                continue
            if clave and clave not in out and self.datos("make/roms/" + rom) is not None:
                out[clave] = (rom.upper(), texto)
        return out

    def texto_disco(self, disco, lang=None):
        if disco.startswith("megasd") and disco in self.nucleos:
            return tr(lang, "o.megasd", tr(lang, "o.ranuras_2" if disco == "megasd2" else "o.ranuras_1"))
        return self.nucleos[disco][1] if disco in self.nucleos else disco

    def tiene_propio(self):
        """Logo propio: KNCUSTOM.ROM y MSXPPOPT.ROM en make/roms (los deja ahi el ++Logo Toolkit de KdL)."""
        return self.datos("make/roms/kncustom.rom") is not None and self.datos("make/roms/msxppopt.rom") is not None

    def logo_png(self, codigo):
        """La imagen del logo (make/toolkit/logos/default/<nombre>.png) o None."""
        rom = {c: r for c, _, r in LOGOS}.get(codigo, "")
        nombre = rom[2:-4].lower() if rom.startswith("KN") else ""
        return self.datos("make/toolkit/logos/default/%s.png" % nombre) if nombre else None

    def rom(self, nombre, tam=None):
        d = self.datos("make/roms/" + nombre)
        if d is None:
            raise ValueError(_t("o.err.falta_rom", nombre.lower()))
        if tam is not None and len(d) != tam:
            raise ValueError(_t("o.err.tam_rom", nombre.lower(), len(d), tam))
        return d

    def roms_de_tamano(self, tam=16 * K):
        """Nombres de las ROM del pack que caben exactamente en un bloque intercambiable."""
        return [nombre for nombre, datos, _ in self.carpeta("make/roms")
                if nombre.lower().endswith(".rom") and len(datos) == tam]

    def roms_para_modulo(self, bloque, tipo):
        """ROM del pack conocidas como seguras para ese bloque y tipo de máquina."""
        disponibles = {n.upper(): n for n in self.roms_de_tamano(16 * K)}
        nombres = list(MODULOS_SEGUROS[bloque])
        if bloque == "music":
            nombres.remove("MSXTRMUS.ROM" if tipo != "turbor" else "MSX2PMUS.ROM")
        elif bloque == "option":
            if tipo == "turbor":
                nombres.remove("MSXPPOPT.ROM")
            elif tipo == "msx2p":
                for n in ("EMPTYOPT.ROM", "ESP8266M.ROM", "MSXTROPT.ROM"):
                    nombres.remove(n)
            else:
                nombres = ["FREE16KB.ROM"]
        return [disponibles[n] for n in nombres if n in disponibles]

    def carpeta(self, ruta):
        """[(nombre, datos, mtime)] de los ficheros que hay directamente en ruta (p.ej. "make/sdcreate/utils")."""
        pre = ruta.lower().rstrip("/") + "/"
        out = []
        for k, (nombre, datos, mtime) in self.f.items():
            if k.startswith(pre) and "/" not in k[len(pre):]:
                out.append((nombre[len(pre):], datos, mtime))
        return sorted(out, key=lambda x: x[0].upper())

    def n3xtor(self):
        """{ruta dentro de N3XTOR.ZIP: (datos, mtime)}: Nextor 3 de KdL (NEXTOR.SYS, COMMAND3.COM, UTILS/, HELP/)."""
        z = self.datos("make/sdcreate/os/n3xtor.zip")
        if z is None:
            return {}
        out = {}
        with zipfile.ZipFile(io.BytesIO(z)) as zf:
            for i in zf.infolist():
                if not i.is_dir():
                    out[i.filename] = (zf.read(i), _mtime_zip(i))
        return out

    def problemas(self):
        """Lo que impide usar el pack: ROMs que no cuadran con make/roms/_checksum.md5 (lo trae el pack) o que faltan."""
        out = []
        lista = self.datos("make/roms/_checksum.md5")
        if lista is None:
            out.append(_t("o.pr.sin_checksum"))
        else:
            for linea in lista.decode("latin-1").splitlines():
                m = re.match(r"([0-9a-fA-F]{32}) \*?(\S.*\.rom)$", linea.strip(), re.I)
                if not m:
                    continue
                d = self.datos("make/roms/" + m.group(2))
                if d is None:
                    out.append(_t("o.pr.falta_rom", m.group(2)))
                elif hashlib.md5(d).hexdigest() != m.group(1).lower():
                    out.append(_t("o.pr.no_coincide", m.group(2)))
        for f in ("make/sdcreate/os/msxdos2.sys", "make/sdcreate/os/command2.com", "make/sdcreate/os/nextor.sys",
                  "make/sdcreate/utils/sdbios.btm"):
            if self.datos(f) is None:
                out.append(_t("o.pr.falta", f))
        if "nextor214" not in self.nucleos:
            out.append(_t("o.pr.sin_nextor214"))
        return out

    def texto(self, lang=None):
        n = ", ".join(self.texto_disco(k, lang) for k in ("nextor214", "nextor3") if k in self.nucleos)
        return tr(lang, "o.pack_texto", self.version, n or tr(lang, "o.sin_nextor"))


def _mtime_zip(info):
    import time
    try:
        return time.mktime(info.date_time + (0, 0, -1))
    except (OverflowError, ValueError):
        return None


def _quiero(ruta):
    r = ruta.replace("\\", "/").lower()
    return (r.startswith("make/roms/") or r.startswith("make/sdcreate/") or r == "make/make-sdb.cmd"
            or r == "readme.txt" or (r.startswith("make/toolkit/logos/default/") and r.endswith(".png")))


def abrir(ruta):
    """Pack desde una carpeta (la del pack descomprimido, o una que la contenga) o desde el .7z / .zip descargado."""
    if os.path.isdir(ruta):
        base = _raiz_pack(ruta)
        if base is None:
            raise ValueError(_t("o.err.no_pack_carpeta", ruta))
        ficheros = {}
        for d, _, ns in os.walk(base):
            for n in ns:
                p = os.path.join(d, n)
                rel = os.path.relpath(p, base).replace("\\", "/")
                if _quiero(rel):
                    with open(p, "rb") as fh:
                        ficheros[rel] = (fh.read(), os.path.getmtime(p))
        return Pack(base, ficheros)
    if ruta.lower().endswith(".zip"):
        with zipfile.ZipFile(ruta) as zf:
            nombres = [i.filename for i in zf.infolist() if not i.is_dir()]
            pre = _prefijo(nombres, ruta)
            ficheros = {i.filename[len(pre):]: (zf.read(i), _mtime_zip(i)) for i in zf.infolist()
                        if not i.is_dir() and i.filename.startswith(pre) and _quiero(i.filename[len(pre):])}
        return Pack(ruta, ficheros)
    if ruta.lower().endswith(".7z"):
        try:
            import py7zr
        except ImportError:
            raise ValueError(_t("o.err.sin_py7zr", CARPETA))
        with py7zr.SevenZipFile(ruta) as z:
            info = {i.filename: i for i in z.list() if not i.is_directory}
            pre = _prefijo(list(info), ruta)
            quiero = [n for n in info if n.startswith(pre) and _quiero(n[len(pre):])]
            with tempfile.TemporaryDirectory(prefix="msxsdmaker_ocm_") as tmp:
                z.extract(path=tmp, targets=quiero)
                ficheros = {}
                for n in quiero:
                    with open(os.path.join(tmp, *n.split("/")), "rb") as fh:
                        creada = info[n].creationtime
                        ficheros[n[len(pre):]] = (fh.read(), creada.timestamp() if creada else None)
        return Pack(ruta, ficheros)
    raise ValueError(_t("o.err.formato_pack", ruta))


def _prefijo(nombres, ruta):
    """La carpeta del pack dentro del comprimido ("" si make/ esta en la raiz)."""
    for n in nombres:
        if n.lower().endswith("make/make-sdb.cmd"):
            return n[:-len("make/make-sdb.cmd")]
    raise ValueError(_t("o.err.no_pack_cmd", ruta))


def _raiz_pack(carpeta):
    if os.path.isdir(os.path.join(carpeta, "make", "roms")) and os.path.isdir(os.path.join(carpeta, "make", "sdcreate")):
        return carpeta
    for n in sorted(os.listdir(carpeta), key=_clave_version, reverse=True):
        p = os.path.join(carpeta, n)
        if os.path.isdir(p) and os.path.isdir(os.path.join(p, "make", "roms")):
            return p
    return None


def _clave_version(nombre):
    m = re.search(r"v(\d+)\.(\d+)(?:\.(\d+))?", os.path.basename(nombre))
    return tuple(int(x or 0) for x in m.groups()) if m else (0, 0, 0)


def carpeta_programa():
    return _carpeta_programa()


def buscar():
    """Ruta del pack: MSXSDMAKER_OCM, o en la carpeta OCM-SDBIOS junto al programa (o junto al programa mismo) un .7z /
    .zip con «SDBIOS» en el nombre o una carpeta con el pack descomprimido; si hay varios, el de version mas alta."""
    env = os.environ.get("MSXSDMAKER_OCM")
    if env and os.path.exists(env):
        return env
    base = carpeta_programa()
    for c in (os.path.join(base, CARPETA), base):
        if not os.path.isdir(c):
            continue
        if c != base and _raiz_pack(c) == c:
            return c
        cand = []
        for n in os.listdir(c):
            p = os.path.join(c, n)
            if os.path.isfile(p) and n.lower().endswith((".7z", ".zip")) and "sdbios" in n.lower():
                cand.append(p)
            elif os.path.isdir(p) and c != base and _raiz_pack(p) == p:
                cand.append(p)
        if cand:
            return max(cand, key=_clave_version)
    return None


# ------------------------------------------------------------------ la BIOS
def _modulo(pack, r, bloque, predeterminado):
    """Lee un módulo personalizado o el predeterminado, siempre del tamaño exacto de su bloque."""
    especificacion = r["modulos"].get(bloque)
    tam = TAMANOS[bloque]
    if not especificacion:
        return pack.rom(predeterminado, tam)
    if especificacion["origen"] == "pack":
        return pack.rom(especificacion["nombre"], tam)
    ruta = especificacion["ruta"]
    try:
        with open(ruta, "rb") as f:
            datos = f.read()
    except OSError as e:
        raise ValueError(_t("o.err.leer_modulo", os.path.basename(ruta), e)) from e
    if len(datos) != tam:
        raise ValueError(_t("o.err.tam_modulo", os.path.basename(ruta), len(datos), bloque, tam))
    return datos


def construir_dat(pack, r):
    """OCM-BIOS.DAT de 512 KB a partir de una receta, como lo montan make-sdb.cmd (MSX2+, turboR, OCM-PLD 3.0-3.3.3 y
    vacia) y update-all.cmd (MSX1 y MSX2)."""
    r = receta(r)
    t = TAMANOS
    free = pack.rom("FREE16KB.ROM", 16 * K)
    tipo = r["tipo"]
    if tipo == "vacia":
        return free * 32
    if r["disco"] not in pack.nucleos:
        raise ValueError(_t("o.err.pack_sin_disco", r["disco"]))
    disco = pack.rom(pack.nucleos[r["disco"]][0])
    if r["disco"].startswith("megasd"):
        if len(disco) != 64 * K:
            raise ValueError(_t("o.err.megasd_64"))
        if tipo != "msx2p33":
            disco += pack.rom("NULL64KB.ROM", 64 * K)
    elif len(disco) != t["disk"]:
        raise ValueError(_t("o.err.nextor_128"))
    main = pack.rom(MAIN[tipo][r["teclado"]], t["main"])
    extra = _modulo(pack, r, "extra", {c: n for c, _, n in EXTRAS}[r["extra"]])
    jis1, jis2 = pack.rom("A1XXJIS1.ROM", t["jis1"]), pack.rom("A1XXJIS2.ROM", t["jis2"])
    logo = {c: n for c, _, n in LOGOS}[r["logo"]]
    if tipo == "msx2p33":
        dat = (disco + main + pack.rom("2PEXTR01.ROM", t["sub"]) + _modulo(pack, r, "music", "MSX2PMUS.ROM") + jis1 + free
               + pack.rom(logo, t["kanji"]) + free * 2 + extra + free * 2 + free * 8)
    elif tipo in ("msx2p", "turbor"):
        tr = tipo == "turbor"
        if tr:
            kanji = pack.rom("KNMFIXV2.ROM", t["kanji"])
            opcion = {(False, False): "EMPTYOPT.ROM", (False, True): "MSXTROPT.ROM", (True, False): "ESP8266E.ROM",
                      (True, True): "ESP8266M.ROM"}[(r["wifi"], r["logo_tr"])]
        elif r["logo"] == "propio":
            kanji, opcion = pack.rom("KNCUSTOM.ROM", t["kanji"]), "MSXPPOPT.ROM"
        else:
            kanji, opcion = pack.rom(logo, t["kanji"]), "ESP8266E.ROM" if r["wifi"] else "FREE16KB.ROM"
        dat = (disco + main + extra + _modulo(pack, r, "music", "MSXTRMUS.ROM" if tr else "MSX2PMUS.ROM")
               + pack.rom("TREXTRTC.ROM" if tr else "2PEXTRTC.ROM", t["sub"]) + kanji
               + _modulo(pack, r, "option", opcion)
               + jis1 + jis2)
    else:                                   # msx1 / msx2 (update-all.cmd)
        dat = (disco + main + extra + _modulo(pack, r, "music", "MSX2PMUS.ROM") + pack.rom("X2EXTRTC.ROM", t["sub"])
               + pack.rom("KNMFIXV2.ROM", t["kanji"]) + _modulo(pack, r, "option", "FREE16KB.ROM") + jis1 + jis2)
    assert len(dat) == 512 * K, len(dat)
    if r["menu"] != "no":
        dat = poner_menu(dat, r["menu"] == "auto")[0]
    return dat


# El menu de la SD (github.com/Papipapito/OCM-BIOS-menu). Va como parche en ocm_menu_datos.py: solo los bytes del menu.
#   0   8   "OCMMENU" + version
#   8   16  md5 de la MSX2PMUS.ROM para la que esta hecho
#   24  2   desplazamiento del byte de modo en el bloque MUSIC (0 = manual, 1 = automatico)
#   26  ..  registros: bloque ('M' = MUSIC, 'O' = OPTION), desplazamiento (2), longitud (2) y datos; un 0 cierra
MENU_MUSIC, MENU_OPTION = 0x2C000, 0x3C000      # los bloques en el .DAT de firmware 2


def poner_menu(dat, auto=False, idioma=None):
    """El .DAT (MSX2+, firmware 2) con el menu de la SD en la Music-ROM -> (dat, True si entra el File-Hunter).
    El File-Hunter necesita la BIOS del ESP8266 en la Option-ROM y libre su hueco de 6880h: si no, el menu va igual
    y la tecla F no hace nada. Los textos del menu, en el idioma del programa (castellano o ingles)."""
    import struct
    from . import ocm_menu_datos
    from .idioma import actual
    parche = ocm_menu_datos.parche(idioma or actual())
    if parche[:7] != b"OCMMENU":
        raise ValueError(_t("o.err.menu_parche"))
    dat = bytearray(dat)
    if hashlib.md5(dat[MENU_MUSIC:MENU_MUSIC + 16 * K]).digest() != parche[8:24]:
        raise ValueError(_t("o.err.menu_rom"))
    modo = struct.unpack_from("<H", parche, 24)[0]
    fh, p = False, 26
    while parche[p]:
        off, lon = struct.unpack_from("<HH", parche, p + 1)
        datos = parche[p + 5:p + 5 + lon]
        if parche[p:p + 1] == b"M":
            dat[MENU_MUSIC + off:MENU_MUSIC + off + lon] = datos
        elif parche[p:p + 1] == b"O":
            opt = dat[MENU_OPTION:MENU_OPTION + 16 * K]
            hueco = set(opt[off:off + lon + 16])          # libre: todo FF (con el logo de KdL) o todo C9 (ESP8266E.ROM)
            if b"ESP8266 TCP/IP UNAPI" in opt and hueco in ({0xFF}, {0xC9}):
                dat[MENU_OPTION + off:MENU_OPTION + off + lon] = datos
                fh = True
        p += 5 + lon
    dat[MENU_MUSIC + modo] = 1 if auto else 0
    return bytes(dat), fh


def describir(r, pack=None, lang=None):
    """La BIOS en una frase, en el idioma de la ventana (lang="es" para lo que va a la tarjeta)."""
    r = receta(r)
    if r["tipo"] == "vacia":
        return tr(lang, "o.desc.vacia")
    q = que_se_puede(r["tipo"])
    p = [nombre_tipo(r["tipo"], lang), pack.texto_disco(r["disco"], lang) if pack else r["disco"],
         tr(lang, "o.desc.teclado", "\\" if r["teclado"] == "bsl" else "yen" if r["teclado"] == "yen"
            else tr(lang, "o.teclado_corto.wst"))]
    if q["logo"]:
        p.append(tr(lang, "o.desc.logo", tr(lang, {c: x for c, x, _ in LOGOS}[r["logo"]]).split(" (")[0]))
    if q["wifi"] and r["logo"] != "propio":
        p.append(tr(lang, "o.desc.wifi" if r["wifi"] else "o.desc.sin_wifi"))
    if q["logo_tr"]:
        p.append(tr(lang, "o.desc.logo_tr" if r["logo_tr"] else "o.desc.sin_logo_tr"))
    p.append(tr(lang, {c: x for c, x, _ in EXTRAS}[r["extra"]]) if r["extra"] != "1" else tr(lang, "o.desc.sin_extra"))
    if r["menu"] != "no":
        p.append(tr(lang, "o.desc.menu_auto" if r["menu"] == "auto" else "o.desc.menu_manual"))
    etiquetas = {c: n for c, n, _ in MODULOS}
    for bloque, especificacion in r["modulos"].items():
        nombre = especificacion.get("nombre") or os.path.basename(especificacion["ruta"])
        p.append(tr(lang, "o.desc.personalizada", etiquetas[bloque], nombre))
    return ", ".join(p)


def nextor_de(r):
    """2, 3 o None: que NEXTOR.SYS necesita esa BIOS."""
    return {"nextor214": 2, "nextor3": 3}.get(r["disco"]) if r["tipo"] != "vacia" else None


def sistema_de(lista):
    """El sistema de la tarjeta: el NEXTOR.SYS de la primera BIOS con Nextor (la principal primero), o MSX-DOS 2."""
    for _, r in lista:
        n = nextor_de(receta(r))
        if n:
            return "nextor3" if n == 3 else "nextor214"
    return "msxdos"


def comprobar_lista(lista):
    nombres = [n for n, _ in lista]
    if not lista or nombres[0] != "OCM-BIOS.DAT":
        raise ValueError(_t("o.err.primera"))
    if len(set(nombres)) != len(nombres) or any(n not in NOMBRES for n in nombres):
        raise ValueError(_t("o.err.nombres"))
    if receta(lista[0][1])["tipo"] == "vacia":
        raise ValueError(_t("o.err.principal_vacia"))


# ------------------------------------------------------------------ la tarjeta
def poner_sistema(raiz, pack, lista, flasheo, Nodo, meter_datos):
    """Mete en raiz (fatfs.Nodo) las BIOS (las PRIMERAS de la raiz: OCM-BIOS.DAT queda en el cluster 2), el sistema,
    HELP y UTILS del pack. lista = [(nombre, receta)], la principal primero. meter_datos es el de contenido.py.
    Sistema: MSXDOS2.SYS y COMMAND2.COM siempre (MegaSDHC y la BIOS de la flash los usan); NEXTOR.SYS el de la primera
    BIOS con Nextor; si otra lleva el otro Nextor, su NEXTOR.SYS va como N2XTOR.SYS / N3XTOR.SYS para XSYS3.BTM."""
    comprobar_lista(lista)
    datos = [(n, construir_dat(pack, r), describir(r, pack, "es"), receta(r)) for n, r in lista]
    for nombre, dat, _, _ in datos:
        meter_datos(raiz, nombre, dat, None)
    versiones = [v for v in (nextor_de(r) for _, _, _, r in datos) if v]
    activo = poner_sistema_sin_bios(raiz, pack, versiones, flasheo, Nodo, meter_datos)
    meter_datos(raiz, "BIOS.TXT", texto_bios(pack, datos, activo, versiones), None)
    return datos


def poner_sistema_sin_bios(raiz, pack, versiones, flasheo, Nodo, meter_datos):
    """Lo de poner_sistema que no son las BIOS: MSXDOS2.SYS, COMMAND2.COM, NEXTOR.SYS (y N2XTOR / N3XTOR), COMMAND3.COM,
    HELP y UTILS del pack. versiones = el Nextor (2 o 3) de cada BIOS, la principal primero. Devuelve el Nextor activo."""
    os_ = {n.upper(): (d, t) for n, d, t in pack.carpeta("make/sdcreate/os")}
    for f in ("MSXDOS2.SYS", "COMMAND2.COM"):
        meter_datos(raiz, f, *os_[f])
    activo = versiones[0] if versiones else None
    n3 = pack.n3xtor() if 3 in versiones else {}
    if 3 in versiones and ("NEXTOR.SYS" not in n3 or "COMMAND3.COM" not in n3):
        raise ValueError(_t("o.err.sin_n3xtor"))
    sys_ = {2: os_["NEXTOR.SYS"], 3: n3.get("NEXTOR.SYS")}
    if activo:
        meter_datos(raiz, "NEXTOR.SYS", *sys_[activo])
        otro = 5 - activo
        if otro in versiones:
            meter_datos(raiz, "N%dXTOR.SYS" % otro, *sys_[otro])
    if 3 in versiones:
        meter_datos(raiz, "COMMAND3.COM", *n3["COMMAND3.COM"])
    help_ = Nodo("HELP", es_dir=True)
    raiz.hijos.append(help_)
    for n, d, t in pack.carpeta("make/sdcreate/help"):
        if n.upper().endswith(".HLP"):              # como sdcreate.cmd: solo los .HLP (no su __readme)
            meter_datos(help_, n, d, t)
    utils = Nodo("UTILS", es_dir=True)
    raiz.hijos.append(utils)
    for n, d, t in pack.carpeta("make/sdcreate/utils"):
        if n.startswith("__") or (n.upper() in FLASHEO and not flasheo):
            continue
        meter_datos(utils, n, d, t)
    if activo == 3:                     # Nextor 3 arranca: sus herramientas y su ayuda encima (lo que pide KdL)
        for ruta, (d, t) in sorted(n3.items()):
            partes = ruta.split("/")
            if len(partes) == 2 and partes[0].upper() in ("UTILS", "HELP"):
                meter_datos(utils if partes[0].upper() == "UTILS" else help_, partes[1], d, t)
    return activo


def texto_bios(pack, datos, activo, versiones):
    """BIOS.TXT: que BIOS hay y como se cambia (ASCII, CRLF y ^Z como los ficheros de texto de MSX-DOS)."""
    L = ["BIOS de esta tarjeta (%s)" % _ascii(pack.texto("es")), ""]
    for nombre, _, desc, r in datos:
        L.append("%-13s %s" % (nombre, _ascii(desc)))
        if nombre != "OCM-BIOS.DAT":
            otro = activo and nextor_de(r) and nextor_de(r) != activo
            L.append("%-13s se elige con: %s" % ("", "SDBIOS %s, XSYS3 y reinicio completo (abajo)" % nombre[-1]
                                                 if otro else "SDBIOS %s -R" % nombre[-1]))
    for nombre, _, _, r in datos:
        if r.get("menu", "no") != "no":
            L += ["", "%s lleva el menu de la SD (ROM, DSK, ZIP y File-Hunter con la F):" % nombre,
                  "  sale en cada arranque; ESC sigue al sistema." if r["menu"] == "auto" else
                  "  sale si se enciende con la tecla G pulsada (o joystick 1 izquierda + disparo).",
                  "  Con el no hay CALL MUSIC en el BASIC (los juegos con FM suenan igual)."]
    L += ["", "SDBIOS -R vuelve a la principal (OCM-BIOS.DAT).",
          "Si la BIOS no cambia: pulsacion larga del reset o SETSMART -F8FD.",
          "Boton de reset durante el parpadeo inicial: arranca la BIOS de la flash."]
    if activo and len(set(versiones)) > 1:
        # XSYS3 reinicia sin recargar la BIOS (probado en un MSXBOOK, 04/10/2026): hace falta el reinicio completo
        L += ["", "Nextor 2 y Nextor 3 necesitan cada uno su NEXTOR.SYS. Para pasar a una BIOS",
              "con el otro Nextor: SDBIOS n (sin -R), luego XSYS3 (cambia NEXTOR.SYS por",
              "N%dXTOR.SYS) y despues un reinicio completo: pulsacion larga del reset o" % (5 - activo),
              "apagar y encender. Sin el sigue la BIOS de antes y NEXTOR.SYS da el error",
              "de que necesita otro kernel. Para volver: SDBIOS, XSYS3 y reinicio completo."]
    return ("\r\n".join(L) + "\r\n").encode("ascii") + b"\x1a"


def _ascii(t):
    import unicodedata
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
