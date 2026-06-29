"""Adaptadores de distribución Linux.

Patrón de extensibilidad: DistroAdapter define el contrato; en el MVP solo
DebianAdapter está implementado. Punto de extensión para RHEL/Ubuntu futuros.
"""

from .base import DistroAdapter
from .debian import DebianAdapter

__all__ = ["DistroAdapter", "DebianAdapter"]
