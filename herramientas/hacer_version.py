"""hacer_version.py — build/version.txt: los datos de version del .exe (la pestana Detalles de Windows) para PyInstaller
(--version-file). Lo llama construir_exe.bat. Un .exe sin estos datos parece mas sospechoso a los antivirus."""
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RAIZ)
from sdmaker import VERSION  # noqa: E402

n = tuple((list(int(x) for x in VERSION.split(".")) + [0, 0, 0, 0])[:4])
campos = [("CompanyName", "Papipapito"), ("FileDescription", "MSX SD Maker - prepara tarjetas SD para MSX"),
          ("FileVersion", VERSION), ("InternalName", "MSXsdmaker"), ("LegalCopyright", "Papipapito - GPLv3"),
          ("OriginalFilename", "MSXsdmaker.exe"), ("ProductName", "MSX SD Maker"), ("ProductVersion", VERSION),
          ("Comments", "https://github.com/Papipapito/SD_Maker")]
texto = """VSVersionInfo(
  ffi=FixedFileInfo(filevers=%r, prodvers=%r, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('0C0A04B0', [%s])]), VarFileInfo([VarStruct('Translation', [0x0C0A, 1200])])])
""" % (n, n, ", ".join("StringStruct(%r, %r)" % c for c in campos))
os.makedirs(os.path.join(RAIZ, "build"), exist_ok=True)
with open(os.path.join(RAIZ, "build", "version.txt"), "w", encoding="utf-8") as f:
    f.write(texto)
