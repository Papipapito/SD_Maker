# SD_Maker — SD cards for the FPGA MSX machines

*[Castellano](LEEME.md)*

**MSX SD Maker** is a Windows and macOS app that gets an SD card ready for the FPGA MSX machines: an **MSXimus** (Tang Console 60K, Tang Mega 138K or Zynq), an **MSXnano** or a **Goa'uld** — and also for an **MSX Pico** and the **MSXBOOK / OneChipBook / 1chipMSX** (OCM-PLD):

- partitions it like Nextor's `FDISK`: FAT16 of 2 or 4 GB (up to 8), or one FAT32;
- copies the system: Nextor 2.1.4, Nextor 3.0 final, Nextor 3.0 beta 2 for legacy BIOS packs, or MSX-DOS;
- copies the programs: SofaRun, Multi Mente, utilities, UNAPI networking, music (the MoonBlaster Wave and MoonBlaster FM editors for the OPL4, RoboPlay and the MWM and VGM players)…, and the FPGA tools (`MXUPDATE`, which updates the MSXimus and MSXnano core from MSX-DOS, and `MTVOL`, which sets the OPL4 FM and Wave volume), and writes the `AUTOEXEC.BAT`;
- reads everything back and checks it by CRC. It can also write a card image instead of a card;
- (1.8) **Update card…** brings a card you already made up to date, without formatting and without deleting or
  overwriting anything of the user's: it shows the system and version the card carries and updates the system and
  programs through the mounted drive, with ordinary files. Files the user changed are left alone (they can be
  overwritten one by one, with a `.BAK` copy), configuration (`IA\ia.cfg`, `SOFARUN\*.INI`, `MM\MM.HIS`,
  `hub\CONFIG`…) is never touched and what is no longer used stays where it is. Each file is written to a temporary
  name, read back and compared before it takes its place. Also from the command line
  (`MSXsdmaker.py actualizar PATH`). On an MSXimus or MSXnano, changing Nextor needs the BIOS pack of that Nextor to be
  flashed; on an MSXBOOK only the DISK block of `OCM-BIOS.DAT` changes, in place. See section 12 of
  [`paquete/README.md`](paquete/README.md);
- (1.7) includes the final Nextor 3.0 system and a ROM/BIOS-pack creator. It can update an MSXnano or MSXimus
  Nextor 3 beta 2 pack while preserving all its other ROMs, or build a ROM from the official base kernel and a
  hardware-specific Nextor 3 driver;
- (unreleased) can add the [OCM BIOS menu](https://github.com/Papipapito/OCM-BIOS-menu) to the MSX2+ OCM BIOS images:
  an SD browser for ROM/DSK/ZIP files with File-Hunter, opened with G at power-on (manual) or at every boot
  (automatic);
- (1.6) lets each OCM BIOS use its own compatible 16 KB Extra, Music and Option ROM modules, selected from the pack
  or from an external file;
- (1.5.2) includes Z80BENCH 1.5.1, with memory-speed tests and Z380 support;
- (1.9.0) **Edit AUTOEXEC…** shows the lines SD Maker generates for what is ticked, each with a checkbox to remove
  it, and the `PATH` folders one by one. You can add your own lines (after the selected row), move them up and down,
  and add folders to the `PATH`. It shows the final text and warns about non-ASCII characters, lines over 127
  characters, a `PATH` over 255 and commands that do not exist on the card. The changes are kept in `ajustes.json`
  and in the card's `SDMAKER.INF` (`[autoexec]` section), and **Update card** respects them: the `AUTOEXEC` is updated
  with them, with no `AUTOEXEC.NEW`, and the same button there lets you change them on the card; on an already made card (or one with a hand-edited `AUTOEXEC`) it reads its `AUTOEXEC` and keeps what you added or removed, with a copy of the old one. See the AUTOEXEC
  section of [`paquete/README.md`](paquete/README.md);
- (1.8.2) patches SofaRun to show long file names: a one-column list with each file's long name and size, on the
  80-column screen with Nextor 2.1 or 3.0 (patch from [SofaRun_LFN](https://github.com/Papipapito/SofaRun_LFN); see
  `parches/sofarun-nombres-largos/`); since 1.9.1 it no longer stops with "Out of TPA memory" on machines with a
  little less memory, such as the turbo R GT;
- (1.5) sets up Multi Mente so that RETURN opens each file with its program (VGM/VGZ with VGMPlay 1.4; MFM, MWM, MID and the AdLib formats with RoboPlay; ROM, DSK and ZIP with SofaRun…) and shows long file names (Multi Mente 2.07A+ RC5 with the long-file-name patch from [MultiMente_LFN](https://github.com/Papipapito/MultiMente_LFN); see `parches/mm-nombres-largos/`);
- for the MSXBOOK, OneChipBook and 1chipMSX it builds the `OCM-BIOS.DAT` BIOS images from KdL's OCM-SDBIOS Pack, with
  the same options as his `make-sdb.cmd` plus per-BIOS selection of compatible 16 KB Extra, Music and Option ROM
  modules. The pack is not included (its BIOS images hold third-party system ROMs): the
  user drops it, as downloaded, in the `OCM-SDBIOS` folder next to the program.

**Download** the ZIP for your system from the [latest release](https://github.com/Papipapito/SD_Maker/releases/latest), unzip it and run `MSXsdmaker.exe` on Windows or `MSXsdmaker.app` on macOS. How to use it: [paquete/README.md](paquete/README.md) (English) · [paquete/LEEME.md](paquete/LEEME.md) (castellano). The program speaks Spanish and English (Idioma / Language, at the top right).

OCM-SDBIOS 3.8.4 is supported and tested with its final Nextor 3.0 kernel. Its main OCM-EXTRA 3.1.1 utilities are
already included in that pack, so a separate EXTRA pack is not required.

## Contents

| | |
|---|---|
| `MSXsdmaker.py`, `sdmaker/` | The program (Python 3 + tkinter) |
| `sd/` | What goes to the card ([sd/LEEME.md](sd/LEEME.md)) |
| `paquete/` | The guide, licences and screenshots that go with the `.exe` |
| `pruebas/` | Image tests with tools that are not ours (`sfdisk`, `fsck.fat`, `mtools`) |
| `herramientas/` | `hacer_huellas.py`: generates `sdmaker/huellas.py` (the known versions of every card file) from the git history |
| `construir_exe.bat` | Builds `dist\MSXsdmaker\MSXsdmaker.exe` (plus its `_internal` folder) with PyInstaller, with `sd/` inside |
| `construir_macos.sh` | Builds the native `dist/MSXsdmaker.app` bundle and the macOS ZIP |
| `hacer_zip.py`, `hacer_zip_macos.py` | Build the Windows and macOS release ZIPs |
| `publicar_paquete.py` | Copies the `.exe` and the guide to the `MSXsdmaker/` folder of each machine's repository |
| `MSXimusZboot.py`, `zynq/` | **MSXimusZboot** (beta), a separate small program: it prepares the install microSD (TF1) of an MSXimus Z, with the signed `BOOT.bin` from msx.barcelona ([zynq/LEEME.md](zynq/LEEME.md), Spanish). Built binaries are in the [MSXimus Z release](https://github.com/Papipapito/MSXimus_Z/releases/latest) |

## Build and test

```bat
construir_exe.bat
python hacer_zip.py
```

```bash
PYTHON_BIN=.venv-macos/bin/python ./construir_macos.sh
```

```bash
python MSXsdmaker.py imagen test.img --tamano 1800M --sistema nextor3
bash pruebas/probar_imagenes.sh
python pruebas/probar_ocm.py "PATH TO KdL's PACK"
```

"Update card" (writes no disks: it uses temporary folders):

```bash
python -m unittest pruebas.probar_actualizar          # without the git history (as in CI)
python -m unittest pruebas.probar_actualizar_tags     # only with the git tags: cards from earlier versions
python herramientas/hacer_huellas.py                  # regenerates sdmaker/huellas.py after changing anything in sd/
```

`sdmaker/huellas.py` holds the sha1 of every version each `sd/` file has had (from the git history);
`probar_actualizar` fails if any `sd/` file is missing from it.

## Licences

MSX SD Maker is by Albert (Papipapito), under the GPL v3 ([LICENSE](LICENSE)).

Most of `sd/` is third-party MSX software (Nextor, MSX-DOS, SofaRun, Multi Mente, the UNAPI tools…). Each file belongs to its author and is included under the responsibility of this project's author. Authors and licences, including the Nextor licence, are in [paquete/LICENCIAS.md](paquete/LICENCIAS.md). If you are the author of any of these files and would rather it were not included, open an issue and it will be removed.

## macOS safety

The macOS app lists physical, external, removable media through `diskutil`, explicitly excludes every physical store
used by the macOS root volume, and accepts only 512-byte-sector devices. Just before writing it validates the selected
device again, unmounts it, asks for administrator rights and writes through `/dev/rdiskN`; the GUI itself never runs as
root. The Windows code path is unchanged. Linux still supports card images but not direct card writing.
