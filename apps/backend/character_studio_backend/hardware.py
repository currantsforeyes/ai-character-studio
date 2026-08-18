"""Read-only local hardware and CUDA capability detection."""

from __future__ import annotations

import ctypes
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from typing import Literal

from .schemas import GpuInfo, HardwareResponse


def _run_command(command: list[str], timeout: float = 2.0) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            command,
            capture_output=True,
            check=False,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _memory_total_mb() -> int | None:
    if os.name == "nt":
        try:
            installed_kb = ctypes.c_ulonglong()
            if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(installed_kb)):
                return int(installed_kb.value // 1024)
        except (AttributeError, OSError):
            pass

    try:
        page_count = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return int(page_count * page_size // (1024 * 1024))
    except (AttributeError, OSError, ValueError):
        return None


def _parse_memory(value: str) -> int | None:
    match = re.search(r"\d+(?:\.\d+)?", value)
    if not match:
        return None
    try:
        return int(float(match.group(0)))
    except ValueError:
        return None


def _detect_gpus(nvidia_smi: str | None) -> tuple[list[GpuInfo], str | None]:
    if not nvidia_smi:
        return [], None

    query = _run_command(
        [
            nvidia_smi,
            "--query-gpu=name,memory.total,memory.free,driver_version",
            "--format=csv,noheader,nounits",
        ]
    )
    gpus: list[GpuInfo] = []
    if query and query.returncode == 0:
        for line in query.stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if not parts or not parts[0]:
                continue
            gpus.append(
                GpuInfo(
                    name=parts[0],
                    memory_total_mb=_parse_memory(parts[1]) if len(parts) > 1 else None,
                    memory_free_mb=_parse_memory(parts[2]) if len(parts) > 2 else None,
                    driver_version=parts[3] if len(parts) > 3 and parts[3] else None,
                    cuda_version=None,
                )
            )

    details = _run_command([nvidia_smi])
    cuda_version: str | None = None
    if details and details.returncode == 0:
        match = re.search(r"CUDA Version:\s*([0-9.]+)", details.stdout)
        if match:
            cuda_version = match.group(1)

    if cuda_version:
        gpus = [gpu.model_copy(update={"cuda_version": cuda_version}) for gpu in gpus]
    return gpus, cuda_version


def _detect_nvcc() -> tuple[bool, str | None]:
    nvcc = shutil.which("nvcc")
    if not nvcc:
        return False, None
    result = _run_command([nvcc, "--version"])
    if not result or result.returncode != 0:
        return True, None
    match = re.search(r"release\s+([0-9.]+)", result.stdout)
    return True, match.group(1) if match else None


class HardwareDetector:
    """Collect local capabilities without changing machine state."""

    def detect(self) -> HardwareResponse:
        nvidia_smi = shutil.which("nvidia-smi")
        gpus, cuda_version = _detect_gpus(nvidia_smi)
        nvcc_available, nvcc_version = _detect_nvcc()
        torch_available = importlib.util.find_spec("torch") is not None
        torch_cuda_available: bool | None = None
        if torch_available:
            try:
                import torch

                torch_cuda_available = bool(torch.cuda.is_available())
            except Exception:
                torch_cuda_available = False

        cuda_available = bool(gpus) and (cuda_version is not None or torch_cuda_available is not False)
        if torch_cuda_available is True or cuda_available:
            recommended_execution: Literal["cpu", "cuda", "unknown"] = "cuda"
        elif os.cpu_count():
            recommended_execution = "cpu"
        else:
            recommended_execution = "unknown"

        return HardwareResponse(
            platform=platform.system() or "unknown",
            platform_release=platform.release() or None,
            python_version=platform.python_version() or sys.version.split()[0],
            cpu_name=platform.processor() or platform.machine() or "unknown",
            cpu_count=os.cpu_count() or 0,
            memory_total_mb=_memory_total_mb(),
            gpu_available=bool(gpus),
            gpus=gpus,
            nvidia_smi_available=nvidia_smi is not None,
            cuda_available=cuda_available,
            cuda_version=cuda_version,
            nvcc_available=nvcc_available,
            nvcc_version=nvcc_version,
            torch_available=torch_available,
            torch_cuda_available=torch_cuda_available,
            recommended_execution=recommended_execution,
            detected_at=datetime.now(timezone.utc),
        )