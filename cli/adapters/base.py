"""Contrato abstracto para adaptadores de distribución Linux."""

from abc import ABC, abstractmethod


class DistroAdapter(ABC):
    """Punto de extensión para soporte multi-distribución.

    MVP: solo DebianAdapter implementado.
    Futuro: RHELAdapter, UbuntuAdapter (si difiere de Debian).

    Esta clase define únicamente el contrato; no implementa lógica.
    """

    @abstractmethod
    def get_package_manager(self) -> str:
        """Retorna el gestor de paquetes (apt, dnf, yum)."""

    @abstractmethod
    def get_service_manager(self) -> str:
        """Retorna el gestor de servicios (systemd)."""

    @abstractmethod
    def get_lynis_install_cmd(self) -> str:
        """Comando para instalar Lynis si no está presente en el target."""

    @abstractmethod
    def get_config_paths(self) -> dict[str, str]:
        """Retorna rutas de archivos de configuración relevantes en la distro.

        Claves esperadas (según CONTROLS_SPEC.md):
        sshd_config, login_defs, pwquality, modprobe_blacklist, lynis_report.
        """

    @abstractmethod
    def validate_target(self) -> bool:
        """Verifica que el nodo objetivo es compatible con este adaptador."""
