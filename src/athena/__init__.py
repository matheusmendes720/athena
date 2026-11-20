"""Athena — RAG híbrido sobre o vault Obsidian, com memória por turno.

A definicao do produto vive em ``product.md`` (raiz do repo).
O indice de specs vive em ``docs/specs/00_INDEX.md``.

Este modulo nao importa nada de terceiros: o CLI (``athena.__main__``) e o
``doctor`` tem de funcionar sem ``aiogram`` e sem o vault montado.
"""

from __future__ import annotations

from .version import __version__

__all__ = ["__version__"]
