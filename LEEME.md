# SD_Maker — tarjetas SD para los MSX en FPGA

*[English](README.md)*

**MSX SD Maker** prepara tarjetas SD para los MSX en FPGA, **MSXimus** (60K, 138K, Zynq), **MSXnano** y **Goa'uld**, y también para la **MSX Pico** y el **MSXBOOK / OneChipBook / 1chipMSX** (OCM-PLD): las particiona, las formatea, copia el sistema y deja una estructura de programas con su `AUTOEXEC.BAT`.

## Uso

Se reparte en un ZIP para Windows y otro para macOS, en las [releases](https://github.com/Papipapito/SD_Maker/releases/latest): descomprimir y ejecutar `MSXsdmaker.exe` o abrir `MSXsdmaker.app`. Pide permisos de administrador sólo al empezar a escribir la tarjeta entera.

1. **Tarjeta**: solo aparecen lectores SD/MMC y memorias USB extraíbles, nunca el disco del sistema. Se ve el tamaño y las particiones que tiene ahora.
2. **Particiones**:
   - FAT16 de 2 GB o de 4 GB, tantas como quepan (hasta 8, las que ve el menú del MSXimus). Opcionalmente, una última con lo que sobre.
   - O una FAT32 con toda la tarjeta. Nextor 2.1.4 y 3.0 no leen FAT32: sirve para el menú del MSXimus (ROM y DSK) y la MSX Pico, no para arrancar MSX-DOS.
3. **Sistema** en la partición 1: Nextor 2.1.4, Nextor 3.0 final, Nextor 3.0 beta 2 para BIOS antiguas, MSX-DOS básico (`MSXDOS2.SYS` + `COMMAND2.COM`, y los de MSX-DOS 1) o ninguno.
4. **Programas**: SofaRun, Multi Mente, UTIL, WiFi/UNAPI, fuentes, música (los editores MoonBlaster Wave y MoonBlaster FM, de OPL4, RoboPlay y los reproductores de MWM y VGM), HUB, IA, mapper e indev, y las herramientas FPGA (`FPGA\MXUPDATE.COM`, que actualiza el core del MSXimus 60K/138K y del MSXnano, y `FPGA\MTVOL.COM`, que fija el volumen del FM y del Wave del OPL4). Se crean también `FHUNT` y `TMP` (el menú no puede crear carpetas) y `SAVES` y `SETTINGS` de SofaRun.

El `AUTOEXEC.BAT` se genera con lo elegido: `PATH`, alias de SofaRun y una línea `mapdrv c: 2 1 0` por cada partición de más (C: a H:, y la octava en B:, porque MSX-DOS no pasa de H:). Con Nextor 3 (1.1) lleva además las opciones del recuadro: `YENSLASH ON` (la orden interna de COMMAND3.COM desde la beta 2; el `yenslash` a secas solo diría el estado), `SET BUFINSERT=ON`, `SET DIRK=0` y, si se elige, se llama `AUTOEXEC.BTM`. Desde la 1.1, una tarjeta más pequeña que una partición entera (las de "2 GB") lleva una sola con todo, y la imagen pregunta siempre el tamaño (1800M por defecto: cabe en cualquier tarjeta de 2 GB).

Al acabar se relee todo lo escrito: la tabla de particiones y cada fichero por CRC.

**Actualizar tarjeta** (SD Maker 1.8): el botón **Actualizar tarjeta…** pone al día una tarjeta ya hecha, sin
formatear y sin borrar ni pisar nada del usuario. Enseña el sistema y la versión que lleva, y actualiza el sistema y
los programas por la unidad montada, con ficheros normales: lo que ha cambiado el usuario se deja (se puede pisar
fichero a fichero, con copia `.BAK`), la configuración (`IA\ia.cfg`, `SOFARUN\*.INI`, `MM\MM.HIS`, `hub\CONFIG`…)
nunca se toca y lo que ya no se usa se queda donde está. Cada fichero se escribe a un temporal, se relee y se compara
antes de ocupar su sitio. También por la línea de órdenes (`MSXsdmaker.py actualizar RUTA`). En MSXimus y MSXnano,
cambiar de Nextor exige tener flasheado el pack de BIOS de ese Nextor; en MSXBOOK cambia solo el bloque DISK de
`OCM-BIOS.DAT`, en su sitio. Ver el apartado 12 de [`paquete/LEEME.md`](paquete/LEEME.md).

**Editar AUTOEXEC** (SD Maker 1.9.0): el botón **Editar AUTOEXEC…** (en la ventana principal, bajo las opciones de
Nextor 3) abre las líneas que genera SD Maker con lo que hay marcado: cada una con su casilla para quitarla, y las
carpetas del `PATH` una a una. Se pueden añadir líneas propias (detrás de la fila elegida), subirlas y bajarlas, y añadir
carpetas al `PATH`. Enseña el texto final y avisa de caracteres que no son ASCII, de líneas de más de 127 caracteres, de
un `PATH` de más de 255 y de órdenes que no existen en la tarjeta. Los cambios se guardan en `ajustes.json` y en el
`SDMAKER.INF` de la tarjeta (sección `[autoexec]`), y **Actualizar tarjeta** los respeta: el `AUTOEXEC` se actualiza con
ellos, sin `AUTOEXEC.NEW`, y el mismo botón ahí permite cambiarlos en la tarjeta; en una tarjeta ya hecha (o con el `AUTOEXEC` editado a mano) lee su `AUTOEXEC` y conserva lo que hayas añadido o quitado, con copia del anterior. Ver el apartado del AUTOEXEC de
[`paquete/LEEME.md`](paquete/LEEME.md).

**Castellano e inglés** (SD Maker 1.7.4): selector **Idioma / Language** en la ventana; textos en
`sdmaker/textos_es.py` y `textos_en.py`, el idioma se guarda en `ajustes.json` (en `%APPDATA%\MSXsdmaker`, o
`~/Library/Application Support/MSXsdmaker` en macOS). Lo que se escribe en la tarjeta no cambia con el idioma.

**SofaRun con nombres largos** (SD Maker 1.8.2): `SOFARUN\SR.COM` lleva el parche de
[SofaRun_LFN](https://github.com/Papipapito/SofaRun_LFN): lista en una columna con el nombre largo y el tamaño, en
80 columnas con Nextor 2.1 o 3.0; ver `parches/sofarun-nombres-largos/LEEME.md`. **Actualizar tarjeta** lo cambia
en las tarjetas que llevan el `SR.COM` anterior. Desde la 1.9.1 ya no se para con «Out of TPA memory» en
máquinas con algo menos de memoria, como el turbo R GT.

**Multi Mente 2.07A+ RC5 con nombres largos** (SD Maker 1.7.3): `MM\` lleva la RC5 con el parche de
[MultiMente_LFN](https://github.com/Papipapito/MultiMente_LFN); ver `parches/mm-nombres-largos/LEEME.md`.

**Packs MSXnano/MSXimus y herramientas Nextor** (SD Maker 1.7.2): **Crear o personalizar pack BIOS…** abre el mapa
completo de 512 KB y permite sustituir por separado BIOS, SubROM, kanji, red y logo desde un archivo o File-Hunter.
Las 26 herramientas de Nextor 3 final se copian siempre en `UTILS` —incluido `EMUFILE.COM`— y esa carpeta entra en
el `PATH`, aunque no se elija el grupo general de utilidades.

**OCM-SDBIOS 3.8.4** (SD Maker 1.7.1): probado con Nextor 3.0 final y con las 219 BIOS que publica KdL. El editor de
módulos busca y descarga ROMs bajo petición mediante la API de File-Hunter; SD Maker no incluye esos binarios.
OCM-EXTRA 3.1.1 no hace falta por separado: SDBIOS 3.8.4 ya contiene sus utilidades MSX principales.

**Nextor 3.0 final y creador de ROM** (SD Maker 1.7): el botón **Crear ROM Nextor 3…** actualiza un pack BIOS de
MSXnano o MSXimus con Nextor 3 beta 2 conservando todas sus otras ROM y su driver, o crea una ROM avanzada a partir
del kernel base oficial y el driver Nextor 3 específico del hardware. Después de actualizar y grabar el pack se debe
elegir **Nextor 3.0 final**; con los packs antiguos se mantiene la opción **Nextor 3.0 beta 2**.

**Menú de la SD en el OCM** (SD Maker 1.9.3): las BIOS MSX2+ del MSXBOOK/OneChipBook/1chipMSX pueden llevar el menú de
[OCM BIOS menu](https://github.com/Papipapito/OCM-BIOS-menu) 1.3 (navegador de ROM/DSK, ZIP y File-Hunter), **manual** (con
la G al encender) o **automático** (en cada arranque). Va dentro del programa como parche (`sdmaker/ocm_menu_datos.py`,
solo los bytes del menú) y `ocm.poner_menu` lo aplica sobre la `MSX2PMUS.ROM` del pack del usuario. En la línea de
órdenes: `menu-manual`, `menu-auto` o `sin-menu` en la receta de `--bios`.

**BIOS OCM por módulos** (SD Maker 1.6): cada BIOS del MSXBOOK/OneChipBook/1chipMSX puede llevar sus propias ROM de
extensión de 16 KB en los bloques Extra, Music y Option, elegidas del pack o desde un archivo externo.

**Z80BENCH 1.5.1** (SD Maker 1.5.2): incluye las pruebas de velocidad de memoria con F5 y soporte para Z380.

**Música y Multi Mente** (1.5): MoonBlaster FM, RoboPlay y MUSPLAY en `musica\`, y VGMPlay 1.4 delante del de SofaRun en el PATH. En Multi Mente, RETURN abre cada fichero con su programa (`MM\MMRET.DAT`, del que el programa quita al hacer la tarjeta las líneas cuyo programa no va) y la lista y File info enseñan los nombres largos (Multi Mente 2.07A+ RC5 con el parche de [MultiMente_LFN](https://github.com/Papipapito/MultiMente_LFN); ver `parches/mm-nombres-largos/`).

**MSXBOOK, OneChipBook y 1chipMSX** (1.4): con el OCM-SDBIOS Pack de KdL, que el usuario deja tal cual (el `.7z`) en la
carpeta `OCM-SDBIOS` junto al programa; no va en este repositorio porque sus BIOS llevan ROMs de sistema con derechos
de terceros. El programa (`sdmaker/ocm.py`) monta las BIOS como `make-sdb.cmd` (MSX2+, turboR, MSX2, MSX1, OCM-PLD
3.0-3.3.3 y vacía; Nextor 2.1.4, Nextor 3 o MegaSDHC; teclado, logo, WiFi y Extra-ROM), una principal y hasta diez de
reserva, y copia sistema, `HELP` y `UTILS` como `sdcreate.cmd`. `OCM-BIOS.DAT` queda el primero de la raíz, en el cluster
2 y contiguo: la IPL del OCM solo lee FAT16 en la primera partición, busca el fichero en la raíz y lo lee de un tirón.

Al abrirse mira en GitHub la última release de SD_Maker (`sdmaker/novedades.py`); si es mayor que la suya, lo dice y ofrece abrir la página de descarga. `python MSXsdmaker.py version` enseña las dos.

🚨 La primera vez, pruébalo con una tarjeta que no tenga nada que importe: borra la tarjeta entera.

## Cómo reparte la tarjeta

Igual que el `FDISK` de Nextor (`kernel/bank5/fdisk2.c`): partición 1 primaria, activa y en el sector 1; las demás lógicas dentro de una extendida, cada una con su EBR. Geometría FAT16 idéntica a la suya (cluster de 2 a 64 KB, como mucho 65.524 clusters, 512 entradas de raíz). La FAT32 empieza en el sector 8192 con los datos alineados a 4 MB.

## Contenido

Sale de `sd/` y va dentro de la aplicación empaquetada: `base/`, `nextor-2.1.4/`, `nextor-3.0.0/`, `nextor-3.0.0-beta2/` y `extras/` (SOFARUN, hub, mapper, IA e indev de la SD de la MSX Pico, y FPGA con MXUPDATE.COM y MTVOL.COM); [`sd/LEEME.md`](sd/LEEME.md) explica cada carpeta. Para cambiar lo que se copia, se cambian esas carpetas y se vuelve a construir.

Casi todo lo de `sd/` es de terceros (Nextor, MSX-DOS, SofaRun, Multi Mente, las herramientas UNAPI...) y va bajo la responsabilidad del autor de este proyecto: autores y licencias en [`paquete/LICENCIAS.md`](paquete/LICENCIAS.md), con la licencia de Nextor. El programa es GPL v3 ([`LICENSE`](LICENSE)).

Aparte de SD Maker, el repositorio lleva **MSXimusZboot** (beta): un programa pequeño que prepara la microSD de instalación (TF1) de una MSXimus Z con el `BOOT.bin` firmado de msx.barcelona. Está en `MSXimusZboot.py` y `zynq/` ([`zynq/LEEME.md`](zynq/LEEME.md)); ya construido, en la [release de la MSXimus Z](https://github.com/Papipapito/MSXimus_Z/releases/latest).

## Construir y probar

```bat
construir_exe.bat
```

En Windows, `construir_exe.bat` hace `dist\MSXsdmaker\MSXsdmaker.exe` con su carpeta `_internal` (desde la 1.9.2 no es un solo fichero: el de un solo fichero se descomprimía en la carpeta temporal y Defender lo tomaba por un virus). En macOS, `construir_macos.sh` hace `dist/MSXsdmaker.app` y su ZIP. Los dos llevan una copia interna de `sd/` y el paquete añade también la carpeta externa para poder personalizar su contenido.

Línea de órdenes (con Python), útil para probar con imágenes:

```bash
python MSXsdmaker.py imagen prueba.img --tamano 8G --esquema fat16-2g --n 3 --sistema nextor214 --programas todos
```

Pruebas en WSL con herramientas ajenas al programa (`sfdisk`, `fsck.fat`, `mtools`):

```bash
bash pruebas/probar_imagenes.sh
```

Nueve casos: 3×200 MB, 2×2 GB con sobrante y Nextor 3, 2×4 GB con sobrante, FAT32 de 16 GB, MSX-DOS, vacía, 8 particiones, las opciones de Nextor 3 y una imagen de 1800 MB. En cada uno, la partición 1 se extrae y se compara con un árbol hecho con `cp`.

«Actualizar tarjeta» (no escribe discos: usa carpetas temporales):

```bash
python -m unittest pruebas.probar_actualizar          # sin la historia de git (como en CI)
python -m unittest pruebas.probar_actualizar_tags     # solo con las tags de git: tarjetas de versiones anteriores
python herramientas/hacer_huellas.py                  # regenera sdmaker/huellas.py tras cambiar algo en sd/
```

`sdmaker/huellas.py` guarda el sha1 de todas las versiones que ha tenido cada fichero de `sd/` (de la historia de
git); `probar_actualizar` falla si algún fichero de `sd/` no está.

MSXBOOK (con Python de Windows y el pack de KdL):

```bash
python pruebas/probar_ocm.py "RUTA DEL PACK"
```

Con el pack descomprimido compara cada combinación de opciones con todas las BIOS que KdL trae hechas en `sdbios-*`
(las de Nextor y MegaSDHC salen idénticas). Luego hace cinco tarjetas y comprueba cada una con `pruebas/ipl_ocm.py`, que
lee la imagen como la IPL del OCM, además de las BIOS de reserva, el sistema, `HELP` y `UTILS`.

## Paquete para los repos de las máquinas

```bash
python publicar_paquete.py ../MSXimus_zynq ../MSXimus
```

Copia a la carpeta `MSXsdmaker/` de cada repo el `.exe` (antes, `construir_exe.bat`), las instrucciones, `LICENCIAS.md` y las capturas de `paquete/`, y el código en `fuente/`. No hace commit.

## Seguridad en macOS

La aplicación enumera con `diskutil` sólo medios físicos, externos y extraíbles de 512 bytes por sector. Excluye de
forma explícita todos los discos físicos de los que depende el volumen raíz de macOS, y vuelve a comprobar identidad y
tamaño justo antes de borrar. Desmonta la tarjeta, pide autorización de administrador para la operación y escribe por
`/dev/rdiskN`; la ventana nunca se ejecuta como root. La ruta de Windows no cambia. En Linux se pueden crear imágenes,
pero todavía no escribir la tarjeta directamente.
