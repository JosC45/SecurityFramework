"""DebianAdapter — única implementación del MVP (Debian 13 Trixie)."""

from .base import DistroAdapter


class DebianAdapter(DistroAdapter):
    """Adaptador para Debian 13. Punto de extensión documentado para RHEL futuro."""

    def get_package_manager(self) -> str:
        """Retorna el gestor de paquetes de Debian."""
        return "apt"

    def get_service_manager(self) -> str:
        """Retorna el gestor de servicios de Debian 13."""
        return "systemd"

    def get_lynis_install_cmd(self) -> str:
        """Comando para instalar Lynis vía apt."""
        return "apt-get install -y lynis"

    def get_config_paths(self) -> dict[str, str]:
        """Rutas de configuración en Debian 13 (fuente: CONTROLS_SPEC.md)."""
        return {
            "sshd_config": "/etc/ssh/sshd_config",
            "login_defs": "/etc/login.defs",
            "pwquality": "/etc/security/pwquality.conf",
            "modprobe_blacklist": "/etc/modprobe.d/cis-disabled-filesystems.conf",
            "lynis_report": "/var/log/lynis-report.dat",
        }

    def validate_target(self) -> bool:
        """Verifica que el nodo objetivo es Debian 13.

        La comprobación real (existencia de /etc/debian_version y versión 13.x)
        se ejecuta sobre el nodo remoto y se integra en Fase 3, donde la CLI ya
        dispone del canal de ejecución (Ansible). En Fase 1 esta verificación
        aún no se realiza contra el remoto.
        """
        raise NotImplementedError(
            "validate_target se implementa en Fase 3 (verificación contra el nodo remoto)."
        )
