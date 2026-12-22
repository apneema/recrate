# PyInstaller recipe for the downloadable DJ Library (built by .github/workflows/release.yml).
# Run from the repo root:  pyinstaller packaging/djlib.spec
import sys
from PyInstaller.utils.hooks import collect_all

ROOT = SPECPATH + "/.."
datas = [(ROOT + "/static", "static"), (ROOT + "/nicotine_plugin", "nicotine_plugin"), (ROOT + "/VERSION", ".")]
binaries, hidden = [], ["grab"]
for pkg in ("pyrekordbox", "sqlcipher3", "mutagen", "rapidfuzz"):
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hidden += h
    except Exception:
        pass

WIN = sys.platform == "win32"
a = Analysis([ROOT + "/app.py"], pathex=[ROOT], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "IPython", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True,
          name="DJ Library" if WIN else "djlib-server",
          console=not WIN,                      # Windows: no black console window
          icon=ROOT + "/packaging/icon.ico" if WIN else None)
coll = COLLECT(exe, a.binaries, a.datas, name="DJ Library" if WIN else "djlib-server")
