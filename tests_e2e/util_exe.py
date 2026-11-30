"""Lanza FiltroJunior.exe con el PATH limpio, como lo vería un comprador."""
from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import psutil

PATH_LIMPIO = r"C:\Windows\System32;C:\Windows;C:\Windows\System32\WindowsPowerShell\v1.0"
PIDS_LANZADOS: set[int] = set()
TIMEOUT_MAX = 120

_CONSERVAR = (
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "OS",
    "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "USERNAME", "USERDOMAIN",
    "TEMP", "TMP", "LOCALAPPDATA", "APPDATA", "PUBLIC", "ALLUSERSPROFILE",
    "COMPUTERNAME", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
    "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA", "SESSIONNAME",
)


def entorno_limpio(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    env = {k: os.environ[k] for k in _CONSERVAR if k in os.environ}
    env["PATH"] = PATH_LIMPIO
    env["NO_COLOR"] = "1"
    env["PYTHONUTF8"] = "1"
    if extra:
        env.update(extra)
    return env


def exe() -> Path:
    from conftest import DIR_EXE
    return DIR_EXE / "FiltroJunior.exe"


def cwd_exe() -> Path:
    from conftest import DIR_EXE
    return DIR_EXE


def _registrar(proc: subprocess.Popen) -> subprocess.Popen:
    if proc.pid:
        PIDS_LANZADOS.add(proc.pid)
    return proc


def matar_lanzados() -> None:
    vivos = list(PIDS_LANZADOS)
    for pid in vivos:
        try:
            p = psutil.Process(pid)
        except psutil.Error:
            PIDS_LANZADOS.discard(pid)
            continue
        try:
            for hijo in p.children(recursive=True):
                try:
                    hijo.kill()
                except psutil.Error:
                    pass
            p.kill()
        except psutil.Error:
            pass
        PIDS_LANZADOS.discard(pid)


def matar_por_nombre() -> None:
    """Último recurso: solo los FiltroJunior.exe que hayamos lanzado (por PID)."""
    matar_lanzados()


def lanzar(args: Sequence[str], *, extra_env: Optional[Dict[str, str]] = None,
           creacion: int = 0, binario: Optional[Path] = None,
           cwd: Optional[Path] = None) -> subprocess.Popen:
    comando = [str(binario or exe()), *[str(a) for a in args]]
    proc = subprocess.Popen(
        comando,
        cwd=str(cwd or cwd_exe()),
        env=entorno_limpio(extra_env),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        creationflags=creacion,
    )
    return _registrar(proc)


def _leer(stream, buf: List[str]) -> None:
    try:
        for linea in iter(stream.readline, b""):
            buf.append(linea.decode("utf-8", errors="replace"))
    except Exception:
        pass


def ejecutar(args: Sequence[str], timeout: int = TIMEOUT_MAX,
             extra_env: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
    """(código, stdout, stderr). Mata el proceso si supera `timeout`."""
    proc = lanzar(args, extra_env=extra_env)
    out_b: List[str] = []
    err_b: List[str] = []
    to = threading.Thread(target=_leer, args=(proc.stdout, out_b), daemon=True)
    te = threading.Thread(target=_leer, args=(proc.stderr, err_b), daemon=True)
    to.start()
    te.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
        to.join(2)
        te.join(2)
        PIDS_LANZADOS.discard(proc.pid or 0)
        return 124, "".join(out_b), "".join(err_b) + "\nFALLO (tiempo agotado)\n"
    to.join(2)
    te.join(2)
    PIDS_LANZADOS.discard(proc.pid or 0)
    return proc.returncode or 0, "".join(out_b), "".join(err_b)


def comprobar_sin_traceback(stdout: str, stderr: str) -> None:
    conjunto = stdout + "\n" + stderr
    if "Traceback" in conjunto:
        raise AssertionError("La salida contiene Traceback:\n" + conjunto[-4000:])
