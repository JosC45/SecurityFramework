"""Orquestación de ejecución: invoca ansible-playbook y Lynis vía subprocess.

Usa el callback JSON de Ansible (ansible.posix.json) para capturar el resultado
estructurado por control. La salida (stdout) es JSON; se delega su parseo a
report_parser. La contraseña de sudo (become) se pasa de forma efímera por
extra-var; nunca se persiste en disco.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = _REPO_ROOT / "ansible"
HARDEN_PLAYBOOK = ANSIBLE_DIR / "playbooks" / "harden.yml"
LYNIS_PLAYBOOK = ANSIBLE_DIR / "playbooks" / "lynis.yml"


class AnsibleNotFoundError(RuntimeError):
    """ansible-playbook no está en el PATH."""


def _base_env() -> dict[str, str]:
    """Entorno con el callback JSON activado (no toca el ansible.cfg del usuario)."""
    env = os.environ.copy()
    env["ANSIBLE_STDOUT_CALLBACK"] = "ansible.posix.json"
    return env


def _become_args(become_password: str | None) -> list[str]:
    return ["-e", f"ansible_become_password={become_password}"] if become_password else []


def build_harden_command(
    *,
    server_type: str,
    enforcement_level: str,
    manage_firewall: bool,
    inventory: Path,
    check: bool,
    become_password: str | None = None,
) -> list[str]:
    """Construye el comando ansible-playbook para el playbook de hardening."""
    cmd = [
        "ansible-playbook",
        str(HARDEN_PLAYBOOK),
        "-i",
        str(inventory),
        "-e",
        f"server_type={server_type}",
        "-e",
        f"enforcement_level={enforcement_level}",
        "-e",
        f"manage_firewall={str(manage_firewall).lower()}",
    ]
    cmd += _become_args(become_password)
    if check:
        cmd += ["--check", "--diff"]
    return cmd


def run_harden(
    *,
    server_type: str,
    enforcement_level: str,
    manage_firewall: bool,
    inventory: Path,
    check: bool,
    become_password: str | None = None,
) -> subprocess.CompletedProcess:
    """Ejecuta el playbook de hardening (dry-run si check=True). No lanza en rc!=0."""
    cmd = build_harden_command(
        server_type=server_type,
        enforcement_level=enforcement_level,
        manage_firewall=manage_firewall,
        inventory=inventory,
        check=check,
        become_password=become_password,
    )
    return _run(cmd)


def run_lynis(
    *,
    server_type: str,
    inventory: Path,
    fetch_dest: Path,
    become_password: str | None = None,
) -> subprocess.CompletedProcess:
    """Ejecuta Lynis en el target (vía Ansible) y trae el .dat a fetch_dest."""
    cmd = [
        "ansible-playbook",
        str(LYNIS_PLAYBOOK),
        "-i",
        str(inventory),
        "-e",
        f"server_type={server_type}",
        "-e",
        f"lynis_fetch_dest={fetch_dest}",
    ]
    cmd += _become_args(become_password)
    return _run(cmd)


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    """Ejecuta el comando en el dir de ansible capturando stdout/stderr."""
    try:
        return subprocess.run(
            cmd,
            cwd=str(ANSIBLE_DIR),
            env=_base_env(),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AnsibleNotFoundError(
            "No se encontró 'ansible-playbook'. Active el venv / instálelo (ansible-core)."
        ) from exc
