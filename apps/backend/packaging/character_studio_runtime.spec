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

# PyInstaller's built-in torch hook already collects runtime Python modules and
# DLLs under torch/lib while excluding headers and linker inputs. Running
# collect_all("torch") here duplicates several GiB of CUDA libraries.

for package in (
    "accelerate",
    "diffusers",
    "gguf",
    "huggingface_hub",
    "invisible_watermark",
    "peft",
    "PIL",
    "safetensors",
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
# The torch hook and PyInstaller's dependency scanner can both add the same
# source DLL: once under torch/lib and once as a root-level loader alias. Torch
# registers its lib directory before importing native extensions, so retain the
# canonical copy and omit exact root aliases from the distributable.
torch_library_sources = {
    str(Path(source).resolve()).casefold()
    for destination, source, _ in analysis.binaries
    if Path(destination).parts[:2] == ("torch", "lib")
}
analysis.binaries = [
    entry
    for entry in analysis.binaries
    if not (len(Path(entry[0]).parts) == 1 and str(Path(entry[1]).resolve()).casefold() in torch_library_sources)
]
# cuSolverMg is the multi-GPU solver API. Character Studio runs one worker on
# one selected device, and no packaged binary imports this optional DLL.
analysis.binaries = [
    entry
    for entry in analysis.binaries
    if Path(entry[0]).name.casefold() != "cusolvermg64_11.dll"
]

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
