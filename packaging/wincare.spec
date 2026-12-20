# PyInstaller build definition for the portable Windows app.
#
# onedir instead of onefile: a onefile bundle unpacks itself into %TEMP% at
# every start, a pattern antivirus heuristics frequently flag. UPX is disabled
# for the same reason. Run from the repository root:
#   python packaging/stamp_version.py
#   python packaging/make_assets.py
#   python -m PyInstaller --noconfirm --clean packaging/wincare.spec
from pathlib import Path

root = Path(SPECPATH).parent  # noqa: F821 - provided by PyInstaller

analysis = Analysis(  # noqa: F821
    [str(root / "src" / "wincare" / "__main__.py")],
    pathex=[str(root / "src")],
    datas=[(str(root / "src" / "wincare" / "web"), "wincare/web")],
    excludes=["tkinter", "unittest", "pydoc", "doctest", "lib2to3", "idlelib", "test"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(analysis.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="WinCare",
    console=False,
    upx=False,
    icon=str(root / "build" / "wincare.ico"),
    version=str(root / "build" / "version_info.txt"),
)
COLLECT(  # noqa: F821
    exe,
    analysis.binaries,
    analysis.datas,
    upx=False,
    name="WinCare",
)
