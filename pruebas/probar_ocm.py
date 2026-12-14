"""probar_ocm.py — pruebas de la maquina "ocm" (MSXBOOK, OneChipBook, 1chipMSX) con el OCM-SDBIOS Pack de KdL.

  python pruebas/probar_ocm.py RUTA_DEL_PACK [carpeta de trabajo]

1. Las BIOS: cada combinacion de opciones se monta y se compara con TODAS las que KdL trae hechas en sdbios-*/ (solo si
   el pack esta descomprimido): las de Nextor y MegaSDHC tienen que salir identicas (no se ofrecen la C-BIOS ni la MSX2
   para OCM-PLD 3.0-3.3, que no salen de make-sdb.cmd).
2. Varias tarjetas (imagenes) con MSXsdmaker.py: la IPL simulada (ipl_ocm.py) tiene que cargar OCM-BIOS.DAT del
   cluster 2, contiguo e igual a la receta principal; cada ALT-BIOS igual a su receta; NEXTOR.SYS el de la principal
   (y N2XTOR/N3XTOR si hace falta); UTILS y HELP los del pack (con las de N3XTOR.ZIP encima si arranca Nextor 3);
   sin PLDFLASH/SMXFLASH salvo con el grupo flash; FAT16 en todas las particiones.
Sale con 1 si algo falla."""
import glob
import hashlib
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
from sdmaker import dispositivos, ocm, particiones, verificar  # noqa: E402

fallos = 0


def mal(texto):
    global fallos
    fallos += 1
    print("  MAL: " + texto)


def recetas_todas(pack):
    for tipo, _ in ocm.TIPOS:
        q = ocm.que_se_puede(tipo)
        for disco in (q["discos"] or ["nextor214"]):
            if disco not in pack.nucleos:
                continue
            for tec in (q["teclados"] or ["bsl"]):
                logos = [c for c, _, _ in ocm.LOGOS if c != "propio" or (tipo == "msx2p" and pack.tiene_propio())]
                for logo in (logos if q["logo"] else ["2"]):
                    for wifi in ((True, False) if q["wifi"] else (True,)):
                        for ltr in ((True, False) if q["logo_tr"] else (True,)):
                            for ex in ("1", "2", "3"):
                                yield ocm.receta(tipo=tipo, disco=disco, teclado=tec, logo=logo, wifi=wifi,
                                                 logo_tr=ltr, extra=ex)


def probar_bios(pack, ruta):
    print("== 1. BIOS contra las de KdL")
    hechas = sorted(f for f in glob.glob(os.path.join(ruta, "sdbios-*", "*", "*")) if os.path.getsize(f) == 512 * 1024)
    if not hechas:
        print("  (el pack no esta descomprimido: no hay sdbios-*/ con que comparar)")
        return
    nuestras = {hashlib.md5(ocm.construir_dat(pack, r)).hexdigest() for r in recetas_todas(pack)}
    sin = [os.path.relpath(f, ruta) for f in hechas if hashlib.md5(open(f, "rb").read()).hexdigest() not in nuestras]
    esperadas = [s for s in sin if "c-bios" in s or os.path.join("sdbios-k33", "msx2") in s]
    print("  %d hechas por KdL, %d iguales a una nuestra, %d sin pareja (C-BIOS y MSX2 de OCM-PLD 3.0-3.3: %d)"
          % (len(hechas), len(hechas) - len(sin), len(sin), len(esperadas)))
    for s in sin:
        if s not in esperadas:
            mal("sin pareja: " + s)


def probar_menu(pack):
    """El menu de la SD (receta "menu"): solo cambia la Music-ROM y, con la BIOS del ESP8266, el hueco de 6880h de
    la Option-ROM; manual y automatico difieren en un byte; no entra en lo que no es MSX2+ ni con otra Music-ROM."""
    from sdmaker import idioma
    print("== 1b. El menu de la SD")
    M, O, K = ocm.MENU_MUSIC, ocm.MENU_OPTION, 16 * 1024
    antes = idioma.actual()
    for lang in ("es", "en"):
        idioma.fijar(lang)
        for disco in [d for d in ("nextor214", "nextor3", "megasd1") if d in pack.nucleos]:
            base = ocm.construir_dat(pack, ocm.receta(disco=disco))
            man = ocm.construir_dat(pack, ocm.receta(disco=disco, menu="manual"))
            aut = ocm.construir_dat(pack, ocm.receta(disco=disco, menu="auto"))
            dif = [i for i in range(0, len(base), K) if base[i:i + K] != man[i:i + K]]
            if dif != [M, O]:
                mal("%s/%s: el menu cambia los bloques %s" % (lang, disco, [hex(x) for x in dif]))
            if man[M:M + 4] != b"AB\x60\x47" or man[M + 4:M + 6] != b"\0\0":
                mal("%s/%s: cabecera de la Music-ROM con menu: %s" % (lang, disco, man[M:M + 6].hex()))
            d = [i for i in range(len(man)) if man[i] != aut[i]]
            if d != [M + 0x789] or man[d[0]] != 0 or aut[d[0]] != 1:
                mal("%s/%s: manual y automatico difieren en %s" % (lang, disco, [hex(x) for x in d[:5]]))
            cambio = [i for i in range(K) if base[O + i] != man[O + i]]
            if not cambio or cambio[0] != 0x2880 or man[O + 0x2880:O + 0x2882] != b"ZX" \
                    or len({base[O + i] for i in range(0x2880, cambio[-1] + 1)}) != 1:
                mal("%s/%s: el File-Hunter no esta en el hueco libre de la Option-ROM" % (lang, disco))
        sin = ocm.construir_dat(pack, ocm.receta(menu="manual", wifi=False))
        if sin[O:O + K] != ocm.construir_dat(pack, ocm.receta(wifi=False))[O:O + K]:
            mal("%s: sin WiFi el menu toca la Option-ROM" % lang)
        if ocm.poner_menu(ocm.construir_dat(pack, ocm.receta(wifi=False)))[1]:
            mal("%s: sin WiFi dice que entra el File-Hunter" % lang)
    es = ocm.poner_menu(ocm.construir_dat(pack, ocm.receta()), idioma="es")[0]
    en = ocm.poner_menu(ocm.construir_dat(pack, ocm.receta()), idioma="en")[0]
    if es == en:
        mal("el menu sale igual en castellano y en ingles")
    idioma.fijar(antes)
    for tipo in ("turbor", "msx2", "msx1", "msx2p33", "vacia"):
        r = ocm.receta(tipo=tipo, menu="auto", disco="megasd1" if tipo == "msx2p33" else "nextor214")
        if r["menu"] != "no" or ocm.construir_dat(pack, r) != ocm.construir_dat(pack, dict(r, menu="no")):
            mal("el menu entra en una BIOS %s" % tipo)
    try:
        ocm.receta(menu="manual", modulos={"music": {"origen": "pack", "nombre": "FREE16KB.ROM"}})
        mal("deja poner el menu con otra Music-ROM")
    except ValueError:
        pass
    try:
        ocm.poner_menu(ocm.construir_dat(pack, ocm.receta(menu="manual")))
        mal("deja poner el menu dos veces")
    except ValueError:
        pass
    if ocm.leer_receta("msx2p,nextor214,menu-auto")["menu"] != "auto" or ocm.leer_receta("msx2p,sin-menu")["menu"] != "no":
        mal("leer_receta no entiende menu-auto / sin-menu")
    if "menu" not in ocm.describir(ocm.receta(menu="manual"), pack, "es").lower().replace("\u00fa", "u"):
        mal("describir no nombra el menu")
    print("  menu manual y automatico, en castellano e ingles, con y sin WiFi")


def probar_nextor3_final(pack):
    """El pack 3.8.4 debe llevar exactamente los ficheros oficiales finales, no los de la beta 2."""
    if pack.version != "3.8.4":
        return
    n3 = pack.n3xtor()
    esperados = {
        "NEXTOR.SYS": "b2d37b035bf352367ee2500309c3f09c985f68413333e94a55c761ee6b5111c3",
        "COMMAND3.COM": "8afd16453e9ef5c0ac8d87a0852cafc051e5d24bed32c2a0e09900153504efcf",
    }
    for nombre, sha in esperados.items():
        datos = n3.get(nombre, (b"", None))[0]
        if hashlib.sha256(datos).hexdigest() != sha:
            mal("%s del pack 3.8.4 no es el oficial de Nextor 3.0 final" % nombre)
    print("  Nextor 3.0 final: NEXTOR.SYS y COMMAND3.COM oficiales")


def leer_fichero(L, ruta):
    import struct
    c = 0
    datos = None
    for parte in ruta.strip("/").split("/"):
        d = L._dir(c)
        hallado = None
        for i in range(0, len(d), 32):
            e = d[i:i + 32]
            if e[0] == 0:
                break
            if e[0] == 0xE5 or e[11] == 0x0F or e[11] & 0x08:
                continue
            n = (e[:8].decode("latin-1").rstrip() + "." + e[8:11].decode("latin-1").rstrip()).rstrip(".")
            if n.upper() == parte.upper():
                hallado = e
                break
        if hallado is None:
            return None
        c = struct.unpack_from("<H", hallado, 26)[0]
        datos = (c, struct.unpack_from("<I", hallado, 28)[0], hallado[11] & 0x10)
    if datos[2]:
        return None
    return L._leer_clusters(datos[0], datos[1])


def caso(nombre, pack, ruta_pack, trabajo, tamano, args, bios=None, flash=False):
    print("== %s: %s %s" % (nombre, tamano, " ".join(args)))
    img = os.path.join(trabajo, nombre + ".img")
    orden = [sys.executable, os.path.join(AQUI, "..", "MSXsdmaker.py"), "imagen", img, "--tamano", tamano,
             "--maquina", "ocm", "--pack", ruta_pack] + args
    for n, texto in (bios or []):
        orden += ["--bios", "%s=%s" % (n, texto)]
    r = subprocess.run(orden, capture_output=True, text=True)
    if r.returncode != 0 or "ERROR" in r.stdout:
        mal("MSXsdmaker: %s %s" % (r.stdout[-400:], r.stderr[-400:]))
        return
    lista = [(n, ocm.leer_receta(t)) for n, t in bios] if bios else ocm.por_defecto(
        "nextor3" if "nextor3" in args else "nextor214")
    lista = [("ALT-BIOS." + n if n.startswith("DA") else n, rr) for n, rr in lista]
    ipl = subprocess.run([sys.executable, os.path.join(AQUI, "ipl_ocm.py"), img], capture_output=True, text=True)
    print("  " + ipl.stdout.strip().replace("\n", "\n  "))
    if ipl.returncode != 0 or "cluster 2 " not in ipl.stdout or "entrada 1 " not in ipl.stdout:
        mal("la IPL no carga OCM-BIOS.DAT desde el cluster 2 como primera entrada")
    dev = dispositivos.Imagen(img)
    try:
        tabla = particiones.leer_tabla(lambda lba: dev.leer(lba))
        if any(t != 0x0E for _, t, _, _ in tabla):
            mal("hay particiones que no son FAT16: %s" % tabla)
        L = verificar.LectorFat(dev, tabla[0][2])
        for n, rr in lista:
            if leer_fichero(L, n) != ocm.construir_dat(pack, rr):
                mal("%s no es su receta" % n)
        print("  %d BIOS iguales a sus recetas" % len(lista))
        os_ = {n.upper(): d for n, d, _ in pack.carpeta("make/sdcreate/os")}
        n3 = {k: v[0] for k, v in pack.n3xtor().items()} if "nextor3" in pack.nucleos else {}
        versiones = [v for v in (ocm.nextor_de(rr) for _, rr in lista) if v]
        sys_ = {2: os_["NEXTOR.SYS"], 3: n3.get("NEXTOR.SYS")}
        if versiones:
            if leer_fichero(L, "NEXTOR.SYS") != sys_[versiones[0]]:
                mal("NEXTOR.SYS no es el de Nextor %d" % versiones[0])
            otro = 5 - versiones[0]
            esta = leer_fichero(L, "N%dXTOR.SYS" % otro)
            if (otro in versiones) != (esta is not None) or (esta is not None and esta != sys_[otro]):
                mal("N%dXTOR.SYS" % otro)
        for f in ("MSXDOS2.SYS", "COMMAND2.COM"):
            if leer_fichero(L, f) != os_[f]:
                mal(f)
        if (3 in versiones) != (leer_fichero(L, "COMMAND3.COM") is not None):
            mal("COMMAND3.COM")
        for sub in ("utils", "help"):
            esperado = {n.upper(): d for n, d, _ in pack.carpeta("make/sdcreate/" + sub) if not n.startswith("__")}
            if sub == "utils" and not flash:
                for f in ocm.FLASHEO:
                    esperado.pop(f, None)
            if versiones and versiones[0] == 3:
                for k, d in n3.items():
                    p = k.split("/")
                    if len(p) == 2 and p[0].lower() == sub:
                        esperado[p[1].upper()] = d
            malos = [n for n, d in esperado.items() if leer_fichero(L, sub.upper() + "/" + n) != d]
            sobran = [k for k in L.listar() if k.upper().startswith("/%s/" % sub.upper())
                      and k.split("/")[-1].upper() not in esperado]
            if malos or sobran:
                mal("%s: distintos %s, sobran %s" % (sub.upper(), malos[:5], sobran[:5]))
            else:
                print("  %s: %d ficheros, los del pack" % (sub.upper(), len(esperado)))
        for f in ("AUTOEXEC.BAT", "AUTOEXEC.BTM"):
            a = leer_fichero(L, f)
            if a:
                lineas = [x for x in a.decode("ascii").replace("\x1a", "").split("\r\n") if x]
                print("  %s: %s" % (f, " | ".join(x for x in lineas if x.upper().startswith(("PATH", "MAPDRV")))))
    finally:
        dev.cerrar()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ruta = sys.argv[1]
    trabajo = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.expanduser("~"), "sdimg_ocm")
    os.makedirs(trabajo, exist_ok=True)
    pack = ocm.abrir(ruta)
    print(pack.texto(), "problemas:", pack.problemas() or "ninguno")
    probar_nextor3_final(pack)
    probar_bios(pack, ruta)
    probar_menu(pack)
    caso("o1_defecto_3x200M", pack, ruta, trabajo, "1G", ["--n", "3", "--tam-particion", "200M"])
    caso("o2_nextor3_resto", pack, ruta, trabajo, "6G", ["--sistema", "nextor3", "--n", "1", "--resto"])
    caso("o3_mezcla", pack, ruta, trabajo, "1G", ["--n", "2", "--tam-particion", "300M", "--programas", "todos"],
         bios=[("OCM-BIOS.DAT", "msx2p,nextor3,yen,logo=B,sin-wifi,extra=2"), ("DA0", "msx1,nextor214,wst"),
               ("DA5", "turbor,megasd1,sin-logo-tr"), ("DA9", "vacia")], flash=True)
    caso("o4_megasd_4g", pack, ruta, trabajo, "5G", ["--esquema", "fat16-4g", "--n", "1"],
         bios=[("OCM-BIOS.DAT", "msx2p,megasd1,logo=9"), ("DA1", "msx2,megasd2,yen,extra=1")])
    caso("o6_menu_sd", pack, ruta, trabajo, "1G", ["--tam-particion", "300M"],
         bios=[("OCM-BIOS.DAT", "msx2p,nextor214,menu-auto"), ("DA1", "msx2p,nextor214,yen,menu-manual,sin-wifi"),
               ("DA2", "turbor,nextor214")])
    if pack.tiene_propio():
        caso("o5_logo_propio", pack, ruta, trabajo, "1G", ["--tam-particion", "300M"],
             bios=[("OCM-BIOS.DAT", "msx2p,nextor214,logo=propio")])
    print("PRUEBAS OCM: %d fallos" % fallos)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
