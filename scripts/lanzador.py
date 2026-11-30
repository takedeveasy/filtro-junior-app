"""Punto de entrada del ejecutable (PyInstaller): sin argumentos abre el panel; con argumentos funciona como `filtro`."""

from filtro_junior.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
