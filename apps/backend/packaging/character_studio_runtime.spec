# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata


backend_root = Path(SPECPATH).resolve().parent
entrypoint = backend_root / "packaging" / "runtime_entry.py"

datas = [
    (str(backend_root / "alembic.ini"), "."),
    (str(backend_root / "migrations"), "migrations"),
    (str(backend_root / "resources"), "resources"),
]
binaries = []
hiddenimports = (
    collect_submodules("migrations")
    + collect_submodules("uvicorn")
)
# Hugging Face's HTTP stack resolves the requests version through
# importlib.metadata while loading native pipelines.
datas += copy_metadata("requests", recursive=True)


for package in (
    "accelerate",
    "diffusers",
    "gguf",
    "huggingface_hub",
    "invisible_watermark",
    "peft",
    "PIL",
    "safetensors",
    "torch",
    "transformers",
):
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hiddenimports

analysis = Analysis(
    [str(entrypoint)],
    pathex=[str(backend_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest"],
    noarchive=False,
)

python_archive = PYZ(analysis.pure)

runtime = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="character-studio-runtime",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

bundle = COLLECT(
    runtime,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="character-studio-runtime",
)
