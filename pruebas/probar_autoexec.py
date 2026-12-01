"""Pruebas de los cambios del usuario sobre el AUTOEXEC (sdmaker/autoexec_cambios.py), de su paso por SDMAKER.INF y de la
ventana «Editar AUTOEXEC» (esta se salta si no hay pantalla). Lo de «Actualizar tarjeta» con cambios esta en
probar_actualizar.py.

  python -m unittest pruebas.probar_autoexec"""
import json
import os
import time
import unittest
from unittest import mock

from sdmaker import actualizar, autoexec_cambios as ac, contenido, idioma
from sdmaker.fatfs import Nodo

idioma.fijar("es")
CRLF = "\r\n"


def arbol_falso(*rutas):
    """Un arbol de tarjeta con esos ficheros ("UTIL/X.COM") y carpetas ("TMP/")."""
    raiz = Nodo("", es_dir=True)
    for ruta in rutas:
        n = raiz
        partes = [p for p in ruta.split("/") if p]
        for i, p in enumerate(partes):
            h = n.hijo(p)
            if h is None:
                es_dir = i < len(partes) - 1 or ruta.endswith("/")
                h = Nodo(p, es_dir=es_dir, datos=None if es_dir else b"")
                n.hijos.append(h)
            n = h
    return raiz


def volcar(nodo, carpeta):
    for h in nodo.hijos:
        p = os.path.join(carpeta, h.nombre)
        if h.es_dir:
            os.makedirs(p, exist_ok=True)
            volcar(h, p)
        else:
            with open(p, "wb") as f:
                f.write(h.leer())


def texto(datos):
    """Las lineas de un AUTOEXEC en bytes."""
    assert datos.endswith(b"\x1a")
    return datos.decode("ascii").strip("\x1a").split(CRLF)[:-1]


MM = ["PATH A:\\;%1\\MM", "SET TIMEZONE=+02:00", "mode 80", 'ALIAS .BAS = "BASIC "', 'ALIAS .ASC = "BASIC "',
      "set temp %1\\TMP", "set MM=%1\\MM", "echo Type MM to start Multi Mente"]


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = arbol_falso("TMP/", "MM/MM.COM", "UTIL/PROG.COM", "UTIL/LOTE.BAT")

    def autoexec(self, cambios=None, grupos=("mm",), arranque=True, maquina="fpga", sistema="nextor214"):
        return contenido.autoexec(sistema, set(grupos), 1, self.raiz, None, maquina, arranque, cambios)

    def base(self, grupos=("mm",), maquina="fpga"):
        return contenido.lineas_autoexec("nextor214", set(grupos), 1, self.raiz, None, maquina)


class SinCambios(Base):
    def test_identico_a_lo_de_siempre(self):
        esperado = (CRLF.join(MM) + CRLF).encode("ascii") + b"\x1a"
        self.assertEqual(self.autoexec(), esperado)
        self.assertEqual(self.autoexec(ac.Cambios()), esperado)

    def test_identico_en_todas_las_variantes(self):
        """Con cambios vacios sale lo mismo que sin ellos, y es PATH + lo automatico (el REBOOT, con A: por %1)."""
        todos = {g[0] for g in contenido.GRUPOS}
        for sistema in ("nextor214", "nextor3", "msxdos"):
            raiz = contenido.arbol(sistema, todos, 1)
            for maquina in ("fpga", "ocm"):
                for arranque in (True, False):
                    path, resto = contenido.lineas_autoexec(sistema, todos, 3, raiz, None, maquina, arranque)
                    L = ["PATH " + ";".join(path)] + resto
                    if not arranque:
                        L = [x.replace("%1", "A:") for x in L]
                    esperado = (CRLF.join(L) + CRLF).encode("ascii") + b"\x1a"
                    self.assertEqual(contenido.autoexec(sistema, todos, 3, raiz, None, maquina, arranque), esperado)
                    self.assertEqual(contenido.autoexec(sistema, todos, 3, raiz, None, maquina, arranque,
                                                        ac.Cambios()), esperado)

    def test_el_arbol_sin_cambios_no_cambia(self):
        a = contenido.arbol("nextor3", {"mm", "util"}, 2).hijo("AUTOEXEC.BAT").datos
        b = contenido.arbol("nextor3", {"mm", "util"}, 2, None, None, None, ac.Cambios()).hijo("AUTOEXEC.BAT").datos
        self.assertEqual(a, b)


class Aplicar(Base):
    def test_quitar_una_linea_sin_mayusculas_ni_blancos_de_mas(self):
        c = ac.Cambios(quitar=["  SET   mm=%1\\mm "])
        self.assertEqual(texto(self.autoexec(c)), [x for x in MM if x != "set MM=%1\\MM"])

    def test_quitar_no_toca_el_path(self):
        c = ac.Cambios(quitar=["PATH A:\\;%1\\MM"])
        self.assertEqual(texto(self.autoexec(c)), MM)

    def test_path_quitar_y_anadir(self):
        c = ac.Cambios(path_quitar=["%1\\mm"], path_anadir=["%1\\JUEGOS", "%1\\MAS"])
        self.assertEqual(texto(self.autoexec(c))[0], "PATH A:\\;%1\\JUEGOS;%1\\MAS")
        self.assertEqual(texto(self.autoexec(c))[1:], MM[1:])

    def test_path_vacio_no_escribe_la_linea(self):
        c = ac.Cambios(path_quitar=["A:\\", "%1\\MM"])
        self.assertEqual(texto(self.autoexec(c)), MM[1:])

    def test_linea_propia_con_ancla_que_existe(self):
        c = ac.Cambios(anadir=[("set MM=%1\\MM", "echo hola")])
        L = texto(self.autoexec(c))
        self.assertEqual(L, MM[:7] + ["echo hola"] + MM[7:])

    def test_el_ancla_se_compara_sin_mayusculas(self):
        c = ac.Cambios(anadir=[("SET  mm=%1\\mm", "echo hola")])
        self.assertEqual(texto(self.autoexec(c)).index("echo hola"), 7)

    def test_linea_propia_con_ancla_desaparecida_va_al_final(self):
        c = ac.Cambios(anadir=[("echo Type HUBG to start HUB Gui or HUB to CLI", "echo hola")])
        self.assertEqual(texto(self.autoexec(c)), MM + ["echo hola"])

    def test_anclas_especiales(self):
        c = ac.Cambios(anadir=[("", "echo primero"), ("path", "echo tras el path"), ("$", "echo ultimo")])
        L = texto(self.autoexec(c))
        self.assertEqual(L[0], "echo primero")
        self.assertEqual(L[1:3], [MM[0], "echo tras el path"])
        self.assertEqual(L[-1], "echo ultimo")
        self.assertEqual(len(L), len(MM) + 3)

    def test_varias_con_la_misma_ancla_conservan_el_orden(self):
        c = ac.Cambios(anadir=[("mode 80", "echo uno"), ("mode 80", "echo dos")])
        self.assertEqual(texto(self.autoexec(c))[3:5], ["echo uno", "echo dos"])

    def test_una_linea_desactivada_sigue_valiendo_de_ancla(self):
        c = ac.Cambios(quitar=["mode 80"], anadir=[("mode 80", "echo aqui")])
        L = texto(self.autoexec(c))
        self.assertEqual(L[1:3], ["SET TIMEZONE=+02:00", "echo aqui"])
        self.assertNotIn("mode 80", L)

    def test_reboot_aplica_path_y_quitar_pero_no_las_propias(self):
        c = ac.Cambios(quitar=["set MM=%1\\MM"], path_quitar=["%1\\MM"], path_anadir=["%1\\JUEGOS"],
                       anadir=[("", "echo propia"), ("$", "echo otra")])
        L = texto(self.autoexec(c, arranque=False, maquina="ocm"))
        self.assertEqual(L, ["PATH A:\\;A:\\JUEGOS", "SET TIMEZONE=+02:00", 'ALIAS .BAS = "BASIC "',
                             'ALIAS .ASC = "BASIC "', "set temp A:\\TMP"])
        self.assertIn("echo propia", texto(self.autoexec(c, maquina="ocm")))

    def test_en_el_arbol_van_el_autoexec_y_el_reboot(self):
        c = ac.Cambios(path_anadir=["%1\\JUEGOS"], anadir=[("$", "echo fin")])
        raiz = contenido.arbol("nextor214", {"mm"}, 1, None, None, None, c)
        self.assertIn(b"echo fin", raiz.hijo("AUTOEXEC.BAT").datos)
        self.assertIn(b"%1\\JUEGOS", raiz.hijo("AUTOEXEC.BAT").datos)

    def test_btm_con_nextor3(self):
        c = ac.Cambios(anadir=[("$", "echo fin")])
        raiz = contenido.arbol("nextor3", {"mm"}, 1, None, {"btm": True}, None, c)
        self.assertIn(b"echo fin", raiz.hijo("AUTOEXEC.BTM").datos)


class Serializar(unittest.TestCase):
    def cambios(self):
        return ac.Cambios(quitar=["mode 80", "echo Type MM to start Multi Mente"], path_quitar=["%1\\UTIL"],
                          path_anadir=["%1\\JUEGOS"],
                          anadir=[("", "echo a|b"), ("set temp %1\\TMP", "set X=1"), ("$", "echo fin")])

    def test_ida_y_vuelta_dict_por_json(self):
        c = self.cambios()
        d = json.loads(json.dumps(c.a_dict()))
        self.assertEqual(ac.Cambios.de_dict(d), c)

    def test_ida_y_vuelta_lineas_del_inf(self):
        c = self.cambios()
        L = c.a_lineas()
        self.assertTrue(all(x.isascii() for x in L))
        self.assertEqual(ac.Cambios.de_lineas(L), c)
        self.assertEqual(ac.Cambios.de_lineas(["  " + x + "  " for x in L]), c)

    def test_vacio(self):
        self.assertTrue(ac.Cambios().vacio())
        self.assertFalse(ac.Cambios())
        self.assertEqual(ac.Cambios().a_lineas(), [])
        self.assertEqual(ac.Cambios.de_dict(None), ac.Cambios())
        self.assertEqual(ac.Cambios.de_dict("basura"), ac.Cambios())
        self.assertEqual(ac.Cambios.de_dict({"quitar": 5, "anadir": [1, ["a"], ["", "ok"], ["", 3]]}),
                         ac.Cambios(anadir=[("", "ok")]))

    def test_lo_que_no_es_ascii_no_entra(self):
        c = ac.Cambios.de_dict({"quitar": ["ñ"], "anadir": [["", "echo ñandú"], ["", "echo bien"]],
                                "path_anadir": ["%1\\ÑU"]})
        self.assertEqual((c.quitar, c.path_anadir, c.anadir), ([], [], [("", "echo bien")]))

    def test_la_marca_lleva_la_seccion_antes_de_ficheros(self):
        txt = actualizar.texto_marca({"A.COM": "0" * 40}, "fpga", "nextor214", {"mm"}, 1, None, self.cambios())
        s = txt.decode("ascii")
        self.assertLess(s.index("[autoexec]"), s.index("[ficheros]"))
        self.assertNotIn("[autoexec]", actualizar.texto_marca({}, "fpga", "nextor214", {"mm"}, 1, None).decode())
        self.assertNotIn("[autoexec]", actualizar.texto_marca({}, "fpga", "nextor214", {"mm"}, 1, None,
                                                              ac.Cambios()).decode())

    def test_ida_y_vuelta_por_la_marca(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            c = self.cambios()
            with open(os.path.join(tmp, "SDMAKER.INF"), "wb") as f:
                f.write(actualizar.texto_marca({"MM/MM.COM": "a" * 40}, "fpga", "nextor3", {"mm", "util"}, 2, None, c))
            m = actualizar.leer_marca(actualizar.Tarjeta(tmp))
            self.assertEqual(m["autoexec"], c)
            self.assertEqual(m["ficheros"], {"MM/MM.COM": "a" * 40})
            self.assertEqual((m["MAQUINA"], m["SISTEMA"], m["PARTICIONES"]), ("fpga", "nextor3", "2"))

    def test_marca_antigua_sin_seccion(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            antigua = ("MSX SD Maker\r\nVERSION=1.8.2\r\nMAQUINA=fpga\r\nSISTEMA=nextor214\r\nGRUPOS=mm\r\n"
                       "PARTICIONES=1\r\nOPCIONES=yenslash=1,bufinsert=0,dirk=,btm=0\r\n[ficheros]\r\n"
                       + "b" * 40 + " MM\\MM.COM\r\n")
            with open(os.path.join(tmp, "SDMAKER.INF"), "w", newline="") as f:
                f.write(antigua)
            m = actualizar.leer_marca(actualizar.Tarjeta(tmp))
            self.assertEqual(m["VERSION"], "1.8.2")
            self.assertEqual(m["ficheros"], {"MM/MM.COM": "b" * 40})
            self.assertEqual(m["autoexec"], ac.Cambios())


class Reordenar(Base):
    def test_filas(self):
        c = ac.Cambios(quitar=["mode 80"], path_quitar=["%1\\MM"], path_anadir=["%1\\JUEGOS"],
                       anadir=[("mode 80", "echo hola")])
        path, resto = self.base()
        filas = ac.filas(path, resto, c)
        self.assertEqual([(f["sec"], f["origen"], f["texto"], f["activa"]) for f in filas][:5],
                         [("path", "auto", "A:\\", True), ("path", "auto", "%1\\MM", False),
                          ("path", "propia", "%1\\JUEGOS", True), ("linea", "auto", "SET TIMEZONE=+02:00", True),
                          ("linea", "auto", "mode 80", False)])
        self.assertEqual(filas[5]["texto"], "echo hola")
        self.assertEqual(filas[5]["origen"], "propia")

    def test_anadir_detras_de_una_fila(self):
        path, resto = self.base()
        c = ac.Cambios()
        s = [f for f in ac.filas(path, resto, c) if f["texto"] == "mode 80"][0]["s"]
        i = ac.anadir_linea(c, resto, "echo uno", s)
        self.assertEqual(c.anadir, [("mode 80", "echo uno")])
        i2 = ac.anadir_linea(c, resto, "echo dos", s + 1)         # detras de la propia
        self.assertEqual((i, i2), (0, 1))
        self.assertEqual(c.anadir, [("mode 80", "echo uno"), ("mode 80", "echo dos")])
        ac.anadir_linea(c, resto, "echo fin")
        self.assertEqual(c.anadir[-1], ("$", "echo fin"))

    def test_mover(self):
        path, resto = self.base()
        c = ac.Cambios(anadir=[("mode 80", "echo uno"), ("mode 80", "echo dos")])
        self.assertEqual(ac.mover_linea(c, resto, 1, -1), 0)
        self.assertEqual(c.anadir, [("mode 80", "echo dos"), ("mode 80", "echo uno")])
        # la primera sube por encima de la linea automatica: cambia de ancla
        self.assertEqual(ac.mover_linea(c, resto, 0, -1), 0)
        self.assertEqual(c.anadir[0], ("SET TIMEZONE=+02:00", "echo dos"))
        # sube por encima del PATH: va al principio de todo
        c = ac.Cambios(anadir=[("path", "echo uno")])
        ac.mover_linea(c, resto, 0, -1)
        self.assertEqual(c.anadir, [("", "echo uno")])
        # baja hasta el final
        c = ac.Cambios(anadir=[(resto[-2], "echo uno")])
        ac.mover_linea(c, resto, 0, 1)
        self.assertEqual(c.anadir, [("$", "echo uno")])
        self.assertEqual(ac.mover_linea(c, resto, 0, 1), 0)         # ya no baja mas
        self.assertEqual(c.anadir, [("$", "echo uno")])

    def test_el_orden_de_filas_es_el_del_texto_final(self):
        path, resto = self.base()
        c = ac.Cambios(anadir=[("", "echo a"), ("path", "echo b"), ("mode 80", "echo c"), ("$", "echo d")])
        pintadas = [f["texto"] for f in ac.filas(path, resto, c) if f["sec"] == "linea"]
        finales = ac.componer(path, resto, c)
        self.assertEqual(pintadas, [x for x in finales if not x.startswith("PATH ")])

    def test_cambiar_y_quitar(self):
        c = ac.Cambios(anadir=[("$", "echo uno")], path_anadir=["%1\\X"])
        ac.cambiar_linea(c, 0, " echo cambiada ")
        self.assertEqual(c.anadir, [("$", "echo cambiada")])
        ac.quitar_linea(c, 0)
        ac.quitar_carpeta(c, 0)
        self.assertTrue(c.vacio())

    def test_alternar(self):
        c = ac.Cambios()
        ac.alternar_linea(c, "mode 80")
        ac.alternar_carpeta(c, "%1\\MM")
        self.assertEqual((c.quitar, c.path_quitar), (["mode 80"], ["%1\\MM"]))
        ac.alternar_linea(c, " MODE  80 ")
        ac.alternar_carpeta(c, "%1\\mm")
        self.assertTrue(c.vacio())


class Validar(Base):
    def test_no_ascii_se_rechaza_al_anadir(self):
        path, resto = self.base()
        c = ac.Cambios()
        with self.assertRaises(ValueError):
            ac.anadir_linea(c, resto, "echo ñandú")
        with self.assertRaises(ValueError):
            ac.anadir_carpeta(c, "%1\\ÑU")
        with self.assertRaises(ValueError):
            ac.anadir_carpeta(c, "%1\\A;B")
        with self.assertRaises(ValueError):
            ac.cambiar_linea(ac.Cambios(anadir=[("$", "x")]), 0, "é")
        self.assertTrue(c.vacio())
        self.assertIsNotNone(ac.valida_linea("echo é"))
        self.assertIsNotNone(ac.valida_linea("   "))
        self.assertIsNotNone(ac.valida_linea("a\tb"))
        self.assertIsNone(ac.valida_linea("echo bien"))

    def codigos(self, c, raiz=True):
        path, resto = self.base(("mm", "util"))
        return [k for k, _ in ac.avisos(path, resto, c, self.raiz if raiz else None)]

    def test_sin_avisos_con_lo_automatico(self):
        self.assertEqual(self.codigos(ac.Cambios()), [])

    def test_linea_larga(self):
        self.assertEqual(self.codigos(ac.Cambios(anadir=[("$", "echo " + "x" * 122)])), [])         # 127: cabe
        self.assertEqual(self.codigos(ac.Cambios(anadir=[("$", "echo " + "x" * 123)])), ["larga"])

    def test_path_largo(self):
        c = ac.Cambios(path_anadir=["%1\\" + "D" * 130, "%1\\" + "E" * 130])
        self.assertEqual(self.codigos(c), ["path_larga"])

    def test_orden_desconocida(self):
        c = ac.Cambios(anadir=[("$", "noexiste /x"), ("$", "echo hola"), ("$", "prog"), ("$", "LOTE a b"),
                               ("$", "@set A=1"), ("$", "%1\\MM\\MM.COM"), ("$", "MM")])
        self.assertEqual(self.codigos(c), ["orden"])        # solo noexiste
        self.assertEqual(self.codigos(c, raiz=False), [])

    def test_orden_con_la_carpeta_fuera_del_path(self):
        path, resto = self.base(("mm",))            # sin util en el PATH
        c = ac.Cambios(anadir=[("$", "prog")])
        self.assertEqual([k for k, _ in ac.avisos(path, resto, c, self.raiz)], ["orden"])
        c.path_anadir.append("%1\\UTIL")
        self.assertEqual(ac.avisos(path, resto, c, self.raiz), [])


class Deducir(Base):
    """actualizar.deducir_cambios: del AUTOEXEC de una tarjeta a los Cambios. Propiedad: componer(path, resto, cambios)
    da el AUTOEXEC de la tarjeta, salvo las lineas automaticas obsoletas y el orden interno de las automaticas."""

    def deduce(self, lineas, grupos=("mm", "util"), antigua=False):
        datos = (CRLF.join(lineas) + CRLF).encode("latin-1") + b"\x1a" if isinstance(lineas, list) else lineas
        path, resto = self.base(grupos)
        cambios, info = actualizar.deducir_cambios(datos, path, resto, None, antigua)
        return cambios, info, path, resto

    def final(self, cambios, path, resto):
        return ac.componer(path, resto, cambios)

    def test_el_de_ahora_no_da_cambios(self):
        for grupos in (("mm",), ("mm", "util"), ()):
            path, resto = self.base(grupos)
            c, info = actualizar.deducir_cambios(self.autoexec(None, grupos), path, resto)
            self.assertEqual((c, info), (ac.Cambios(), []))

    def test_autoexec_de_versiones_anteriores_no_da_cambios(self):
        """Los textos de v1.2, v1.5, v1.7.4 y v1.8.1 (3 particiones, nextor214, casi todos los programas)."""
        grupos = {"mm", "util", "wifi", "sofarun", "hub", "fonts"}
        raiz = contenido.arbol("nextor214", grupos, 3)
        path, resto = contenido.lineas_autoexec("nextor214", grupos, 3, raiz)
        v12 = VIEJO_1_2.split("\n")
        v15 = v12[:8] + ["set MGSDRV=%1\\UTIL\\MGSDRV.COM"] + v12[8:]
        for nombre, lineas in (("1.2", v12), ("1.5", v15)):
            datos = (CRLF.join(lineas) + CRLF).encode("ascii") + b"\x1a"
            c, info = actualizar.deducir_cambios(datos, path, resto, None, antigua=True)
            self.assertEqual((c, info), (ac.Cambios(), []), nombre)
        # la 1.2 no llevaba la linea de MGSDRV: sin marca no es que se quitara; con marca (1.8 en adelante), si
        datos = (CRLF.join(v12) + CRLF).encode("ascii") + b"\x1a"
        self.assertEqual(actualizar.deducir_cambios(datos, path, resto, None, antigua=False)[0].quitar,
                         ["set MGSDRV=%1\\UTIL\\MGSDRV.COM"])
        # y los de la tarjeta, aunque lleven lineas que ya no se escriben, solo pierden esas
        con_mas = v15[:-2] + ["mapdrv e: 4 1 0", "echo Maped Units C,D,E"] + v15[-2:]
        c, info = actualizar.deducir_cambios((CRLF.join(con_mas) + CRLF).encode("ascii") + b"\x1a", path, resto)
        self.assertEqual((c, info), (ac.Cambios(), []))

    def test_path_de_versiones_anteriores(self):
        """Sin marca, el PATH de otra version (sin RoboPlay, BIN en vez de UTILS en Nextor 3...) no da cambios; las
        carpetas que SD Maker no escribe nunca, si."""
        grupos = set(g[0] for g in contenido.GRUPOS)
        raiz = contenido.arbol("nextor3", grupos, 3)
        path, resto = contenido.lineas_autoexec("nextor3", grupos, 3, raiz)
        viejo = ["PATH A:\\;%1\\BIN;%1\\musica;%1\\SOFARUN;%1\\MM;%1\\UTIL;C:\\JUEGOS"] + resto
        datos = (CRLF.join(viejo) + CRLF).encode("ascii") + b"\x1a"
        c, info = actualizar.deducir_cambios(datos, path, resto, None, antigua=True)
        self.assertEqual(info, [])
        self.assertEqual((c.path_anadir, c.path_quitar), (["C:\\JUEGOS"], []))
        # con marca, lo mismo es cambio del usuario
        c, info = actualizar.deducir_cambios(datos, path, resto, None, antigua=False)
        self.assertNotEqual(c.path_quitar, [])

    def test_editado_a_mano_en_medio_y_al_final(self):
        L = ["PATH A:\\;%1\\UTIL;C:\\JUEGOS", "mode 80", "echo hola", "rem un comentario", "", ":etiqueta",
             'ALIAS .BAS = "BASIC "', 'ALIAS .ASC = "BASIC "', "SET TIMEZONE=+01:00", "set temp %1\\TMP",
             "set MM=%1\\MM", "echo Type MM to start Multi Mente", "echo FIN", "echo FIN2"]
        c, info, path, resto = self.deduce(L)
        self.assertEqual(info, [])
        self.assertEqual(c.path_quitar, ["%1\\MM"])
        self.assertEqual(c.path_anadir, ["C:\\JUEGOS"])
        self.assertEqual(c.quitar, ["SET TIMEZONE=+02:00"])
        self.assertEqual(c.anadir[0], ("mode 80", "echo hola"))
        self.assertEqual(c.anadir[4], ('ALIAS .ASC = "BASIC "', "SET TIMEZONE=+01:00"))
        self.assertEqual(c.anadir[-2:], [("$", "echo FIN"), ("$", "echo FIN2")])
        self.assertEqual(self.final(c, path, resto), L)

    def test_la_propiedad_con_lineas_propias_en_todos_los_sitios(self):
        L = ["echo antes", "PATH A:\\;%1\\MM;%1\\UTIL", "echo tras el path"] + MM[1:3] + ["echo medio", "", "rem x"] + MM[3:6] + [
            "echo otra"] + MM[6:] + ["echo FIN"]
        c, info, path, resto = self.deduce(L)
        self.assertEqual(info, [])
        self.assertEqual(c.anadir[0], ("", "echo antes"))
        self.assertEqual(c.anadir[1], ("path", "echo tras el path"))
        self.assertEqual(c.anadir[-1], ("$", "echo FIN"))
        self.assertEqual(self.final(c, path, resto), L)

    def test_el_resultado_se_vuelve_a_deducir_igual(self):
        c = ac.Cambios(quitar=["mode 80"], path_quitar=["%1\\MM"], path_anadir=["C:\\X"],
                       anadir=[("", "echo a"), ("path", "echo b"), ("set temp %1\\TMP", ""), ("$", "echo c")])
        path, resto = self.base(("mm", "util"))
        datos = contenido.autoexec("nextor214", {"mm", "util"}, 1, self.raiz, None, "fpga", True, c)
        c2, info = actualizar.deducir_cambios(datos, path, resto)
        self.assertEqual((c2, info), (c, []))

    def test_carpetas_del_path_unidad_y_mayusculas(self):
        L = ["path a:\\;A:\\util;%1\\mm;D:\\JUEGOS;d:\\juegos"] + MM[1:]
        c, info, path, resto = self.deduce(L)
        self.assertEqual((c.path_quitar, c.path_anadir), ([], ["D:\\JUEGOS"]))
        c, _, _, _ = self.deduce(["PATH %1\\MM"] + MM[1:])
        self.assertEqual(c.path_quitar, ["A:\\", "%1\\UTIL"])

    def test_sin_linea_path_se_quitan_todas(self):
        c, _, path, resto = self.deduce(MM[1:])
        self.assertEqual(c.path_quitar, ["A:\\", "%1\\MM", "%1\\UTIL"])
        self.assertEqual(self.final(c, path, resto), MM[1:])

    def test_segunda_linea_path_es_propia(self):
        L = MM[:1] + ["PATH %1\\OTRA"] + MM[1:]
        c, _, path, resto = self.deduce(L, grupos=("mm",))
        self.assertEqual(c.anadir, [("path", "PATH %1\\OTRA")])
        self.assertEqual(self.final(c, path, resto), L)

    def test_linea_automatica_quitada_y_linea_repetida(self):
        L = [x for x in MM if x != "set MM=%1\\MM"] + ["mode 80"]
        c, _, path, resto = self.deduce(L, grupos=("mm",))
        self.assertEqual(c.quitar, ["set MM=%1\\MM"])
        self.assertEqual(c.anadir, [("$", "mode 80")])         # la segunda es del usuario

    def test_sin_mayusculas_ni_blancos_de_mas_y_otros_finales_de_linea(self):
        texto = "PATH A:\\;%1\\MM\n  SET timezone=+02:00 \nMODE   80\r\n" + "\n".join(MM[3:]) + "\n"
        c, info, path, resto = self.deduce(texto.encode("ascii"), grupos=("mm",))
        self.assertEqual((c, info), (ac.Cambios(), []))

    def test_lo_que_va_tras_el_control_z_se_ignora(self):
        datos = (CRLF.join(MM) + CRLF).encode("ascii") + b"\x1a" + b"basura\r\n"
        c, info, _, _ = self.deduce(datos, grupos=("mm",))
        self.assertEqual((c, info), (ac.Cambios(), []))

    def test_no_ascii_se_deja_fuera_y_se_avisa(self):
        L = MM + ["echo \xf1and\xfa", "echo bien"]
        c, info, path, resto = self.deduce(L, grupos=("mm",))
        self.assertEqual([k for k, _ in info], ["invalida"])
        self.assertIn("echo", info[0][1])
        self.assertEqual(c.anadir, [("$", "echo bien")])
        c, info, _, _ = self.deduce(MM[:1] + ["PATH x", "echo \x01"] + MM[1:], grupos=("mm",))
        self.assertEqual([k for k, _ in info], ["invalida"])
        c, info, _, _ = self.deduce(["PATH A:\\;C:\\MIS JUEGOS"] + MM[1:], grupos=("mm",))
        self.assertEqual([k for k, _ in info], ["invalida"])
        self.assertEqual(c.path_anadir, [])

    def test_btm_con_etiquetas_y_goto(self):
        L = MM + ["if exist %1\\UTIL\\PROG.COM goto bien", "echo no esta", "goto fin", ":bien", "prog", ":fin", "end"]
        c, info, path, resto = self.deduce(L, grupos=("mm",))
        self.assertEqual(info, [])
        self.assertEqual([x[1] for x in c.anadir], L[len(MM):])
        self.assertEqual(self.final(c, path, resto), L)

    def test_vacio_y_solo_control_z(self):
        c, info, path, resto = self.deduce(b"\x1a", grupos=("mm",))
        self.assertEqual(c.path_quitar, ["A:\\", "%1\\MM"])
        self.assertEqual(c.quitar, MM[1:])
        self.assertEqual((c.anadir, info), ([], []))


VIEJO_1_2 = """PATH A:\\;%1\\BIN;%1\\SOFARUN;%1\\MM;%1\\UTIL;%1\\WIFI;%1\\hub
SET TIMEZONE=+02:00
mode 80
ALIAS .BAS = "BASIC "
ALIAS .ASC = "BASIC "
sntp pool.ntp.org /v
set temp %1\\TMP
set MM=%1\\MM
alias .ROM srom
alias .DSK sri
yenslash
SET FONT0808=%1\\FONTS\\ISO-LAT1.FNT
echo Type LOGIN to show system info (not for MSX1!)
echo Type DI for DIR with long filenames
echo Type SR to start Sofarun
echo Type MM to start Multi Mente
echo Type HUBG to start HUB Gui or HUB to CLI
echo Type FH to FileHunter Download
echo
echo Maped Units C,D
mapdrv c: 2 1 0
mapdrv d: 3 1 0"""


# ------------------------------------------------------------------ la ventana
def raiz_tk():
    import tkinter as tk
    try:
        r = tk.Tk()
    except tk.TclError:
        raise unittest.SkipTest("sin pantalla")
    r.withdraw()
    return r


class Ventana(Base):
    def setUp(self):
        super().setUp()
        self.tk = raiz_tk()
        self.addCleanup(self.tk.destroy)

    def abrir(self, cambios=None, ocm=False):
        from sdmaker import ventana_autoexec
        path, resto = self.base(("mm", "util"))
        return ventana_autoexec.DialogoAutoexec(self.tk, path, resto, self.raiz, cambios, "AUTOEXEC.BAT", ocm,
                                                bloquear=False)

    def fila(self, d, texto, origen=None):
        for iid, f in d.filas.items():
            if f["texto"] == texto and origen in (None, f["origen"]):
                return iid
        raise AssertionError(texto)

    def test_se_construye_y_pinta(self):
        d = self.abrir()
        self.assertEqual(d.cambios, ac.Cambios())
        self.assertEqual(d.vista.get("1.0", "end").strip().splitlines()[0], "PATH A:\\;%1\\MM;%1\\UTIL")
        self.assertEqual(d.avisos["text"], idioma.t("ae.sin_avisos"))
        d.top.destroy()

    def test_desactivar_y_activar_una_linea_y_una_carpeta(self):
        d = self.abrir()
        d.arbol.selection_set(self.fila(d, "mode 80"))
        d._botones()
        self.assertEqual(d.b_quitar["text"], idioma.t("ae.b_desactivar"))
        d._quitar()
        self.assertEqual(d.cambios.quitar, ["mode 80"])
        self.assertNotIn("mode 80", d.vista.get("1.0", "end"))
        self.assertEqual(d.b_quitar["text"], idioma.t("ae.b_activar"))
        d._alternar(self.fila(d, "%1\\UTIL"))
        self.assertEqual(d.cambios.path_quitar, ["%1\\UTIL"])
        self.assertEqual(d.vista.get("1.0", "end").strip().splitlines()[0], "PATH A:\\;%1\\MM")
        d._alternar(self.fila(d, "mode 80"))
        d._alternar(self.fila(d, "%1\\UTIL"))
        self.assertTrue(d.cambios.vacio())
        d.top.destroy()

    def test_anadir_editar_mover_y_quitar_una_linea_propia(self):
        from tkinter import simpledialog
        d = self.abrir()
        d.arbol.selection_set(self.fila(d, "mode 80"))
        with mock.patch.object(simpledialog, "askstring", return_value="echo hola"):
            d._anadir()
        self.assertEqual(d.cambios.anadir, [("mode 80", "echo hola")])
        self.assertEqual(d.arbol.selection(), (self.fila(d, "echo hola"),))
        with mock.patch.object(simpledialog, "askstring", return_value="echo adios"):
            d._editar()
        self.assertEqual(d.cambios.anadir, [("mode 80", "echo adios")])
        d._mover(1)
        self.assertEqual(d.cambios.anadir[0][0], 'ALIAS .BAS = "BASIC "')
        self.assertEqual(d.arbol.selection(), (self.fila(d, "echo adios"),))
        d._mover(-1)
        self.assertEqual(d.cambios.anadir[0][0], "mode 80")
        d._quitar()
        self.assertTrue(d.cambios.vacio())
        d.top.destroy()

    def test_anadir_pide_otra_vez_si_no_vale(self):
        from tkinter import messagebox, simpledialog
        d = self.abrir()
        with mock.patch.object(simpledialog, "askstring", side_effect=["echo ñ", "echo n"]), \
                mock.patch.object(messagebox, "showerror") as error:
            d._anadir()
        self.assertEqual(error.call_count, 1)
        self.assertEqual(d.cambios.anadir, [("$", "echo n")])
        d.top.destroy()

    def test_carpeta_del_path_y_avisos(self):
        from tkinter import simpledialog
        d = self.abrir()
        with mock.patch.object(simpledialog, "askstring", return_value="JUEGOS"):
            d._carpeta()
        self.assertEqual(d.cambios.path_anadir, ["%1\\JUEGOS"])
        self.assertTrue(d.vista.get("1.0", "end").startswith("PATH A:\\;%1\\MM;%1\\UTIL;%1\\JUEGOS"))
        with mock.patch.object(simpledialog, "askstring", return_value="noexiste"):
            d.arbol.selection_set(self.fila(d, "%1\\JUEGOS"))
            d._anadir()
        self.assertIn("noexiste", d.avisos["text"])
        d.top.destroy()

    def test_aceptar_cancelar_y_volver(self):
        from tkinter import messagebox
        d = self.abrir(ac.Cambios(quitar=["mode 80"], anadir=[("$", "echo fin")]))
        self.assertEqual(d.b_quitar["text"], idioma.t("ae.b_quitar"))
        with mock.patch.object(messagebox, "askyesno", return_value=True):
            d._volver()
        self.assertTrue(d.cambios.vacio())
        d._aceptar()
        self.assertEqual(d.resultado, ac.Cambios())
        d = self.abrir(ac.Cambios(quitar=["mode 80"]))
        d._quitar()
        d._cancelar()
        self.assertIsNone(d.resultado)

    def test_la_ventana_principal_pinta_el_boton(self):
        from tkinter import ttk
        from sdmaker import ventana
        v = ventana.Ventana.__new__(ventana.Ventana)
        v.b_autoexec = ttk.Button(self.tk)
        v.cambios = ac.Cambios()
        v._pintar_boton_autoexec()
        self.assertEqual(v.b_autoexec["text"], v._puntos("v.autoexec"))
        v.cambios = ac.Cambios(quitar=["mode 80"])
        v._pintar_boton_autoexec()
        self.assertEqual(v.b_autoexec["text"], v._puntos("v.autoexec_cambios"))


    def test_dialogo_actualizar_abre_el_editor_con_los_cambios_de_la_tarjeta(self):
        import tempfile
        from sdmaker import ventana_actualizar, ventana_autoexec
        c = ac.Cambios(anadir=[("$", "echo FIN")])
        with tempfile.TemporaryDirectory() as tmp:
            arbol = contenido.arbol("nextor214", {"mm"}, 1, None, None, None, c)
            actualizar.poner_marca(arbol, "fpga", "nextor214", {"mm"}, 1, None, c)
            volcar(arbol, tmp)
            d = ventana_actualizar.DialogoActualizar(self.tk, tmp, None, bloquear=False)
            fin = time.time() + 120
            while d.plan is None and time.time() < fin:
                self.tk.update()
                time.sleep(0.05)
            self.assertIsNotNone(d.plan)
            self.assertEqual(d.plan.cambios, c)
            self.assertIn("(", d.b_autoexec["text"])                 # «(con cambios)»
            self.assertIn("disabled", d.b_ok.state())               # nada que hacer todavia
            self.assertNotIn("disabled", d.b_autoexec.state())
            vistos = []

            def falso(padre, path, resto, raiz, cambios, nombre, ocm_, info=()):
                vistos.append((cambios, nombre, ocm_, path[0]))
                return ac.Cambios(quitar=["mode 80"])
            with mock.patch.object(ventana_autoexec, "abrir", falso):
                d._editar_autoexec()
            self.assertEqual(vistos, [(c, "AUTOEXEC.BAT", False, "A:\\")])
            self.assertEqual(d.plan.cambios, ac.Cambios(quitar=["mode 80"]))
            self.assertEqual(d.cambios_editados, d.plan.cambios)
            self.assertTrue(d.plan.hay_trabajo())
            self.assertNotIn("disabled", d.b_ok.state())
            d.top.destroy()


    def dialogo_con_autoexec_editado(self, tmp, linea):
        from sdmaker import ventana_actualizar
        arbol = contenido.arbol("nextor214", {"mm"}, 1)
        volcar(arbol, tmp)
        ruta = os.path.join(tmp, "AUTOEXEC.BAT")
        with open(ruta, "rb") as f:
            datos = f.read()
        with open(ruta, "wb") as f:
            f.write(datos.rstrip(b"\x1a") + linea + b"\r\n\x1a")
        d = ventana_actualizar.DialogoActualizar(self.tk, tmp, None, bloquear=False)
        fin = time.time() + 120
        while d.plan is None and time.time() < fin:
            self.tk.update()
            time.sleep(0.05)
        self.assertIsNotNone(d.plan)
        return d

    def test_dialogo_actualizar_avisa_de_que_ha_leido_el_autoexec(self):
        import tempfile
        from sdmaker import ventana_autoexec
        with tempfile.TemporaryDirectory() as tmp:
            d = self.dialogo_con_autoexec_editado(tmp, b"echo FINAL")
            self.assertTrue(d.plan.leido)
            self.assertEqual(d.nota_autoexec["text"], idioma.t("va.autoexec_leido"))
            self.assertIn("(", d.b_autoexec["text"])
            vistos = []

            def falso(padre, path, resto, raiz, cambios, nombre, ocm_, info=()):
                vistos.append((cambios, list(info)))
                return None
            with mock.patch.object(ventana_autoexec, "abrir", falso):
                d._editar_autoexec()
            self.assertEqual(vistos, [(ac.Cambios(anadir=[("$", "echo FINAL")]), [])])
            d.top.destroy()

    def test_dialogo_actualizar_con_no_ascii_avisa_y_el_editor_lleva_lo_leido(self):
        import tempfile
        from sdmaker import ventana_autoexec
        with tempfile.TemporaryDirectory() as tmp:
            d = self.dialogo_con_autoexec_editado(tmp, b"echo \xf1")
            self.assertFalse(d.plan.leido)
            self.assertIn("AUTOEXEC.NEW", d.nota_autoexec["text"])
            vistos = []

            def falso(padre, path, resto, raiz, cambios, nombre, ocm_, info=()):
                vistos.append((cambios, list(info)))
                return cambios          # Aceptar
            with mock.patch.object(ventana_autoexec, "abrir", falso):
                d._editar_autoexec()
            self.assertEqual(len(vistos[0][1]), 1)
            self.assertTrue(d.plan.leido)                   # al aceptar, se sustituye (con copia)
            self.assertEqual(d.nota_autoexec["text"], idioma.t("va.autoexec_leido"))
            d.top.destroy()


if __name__ == "__main__":
    unittest.main()
