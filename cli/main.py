"""Entry point del CLI del Hardening Framework.

Capa de motor: parsea y valida la entrada del usuario, delega la ejecución a
runner.py (ansible-playbook / Lynis) y el parseo/reporte a report_parser.py.

Subcomandos:
  dry-run  -> ansible-playbook --check --diff (no aplica cambios) + reporte
  apply    -> Lynis pre, ansible-playbook, Lynis post + reporte completo
  audit    -> ejecuta Lynis sobre el target y reporta el hardening index
  report   -> muestra el último reporte generado
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import click

from . import __version__, report_parser, runner

# --- Constantes de dominio (fuente: CONTROLS_SPEC.md / CLAUDE_CODE_INSTRUCTIONS.md) ---
SERVER_TYPES = ("generic", "web_server", "database_server")
ENFORCEMENT_LEVELS = ("compatibility", "hardening")

_REPO_ROOT = Path(__file__).resolve().parent.parent
ANSIBLE_DIR = _REPO_ROOT / "ansible"
DEFAULT_INVENTORY = ANSIBLE_DIR / "inventory" / "hosts.ini"
REPORTS_DIR = _REPO_ROOT / "reports"

SNAPSHOT_WARNING = (
    "ADVERTENCIA: este framework NO implementa rollback programático. "
    "Asegúrese de tener un snapshot de la VM antes de continuar."
)


def _hardening_options(func):
    """Decorador con las opciones compartidas por dry-run y apply."""
    func = click.option(
        "--server-type", type=click.Choice(SERVER_TYPES), default="generic",
        show_default=True, help="Perfil de servidor a aplicar.",
    )(func)
    func = click.option(
        "--enforcement-level", type=click.Choice(ENFORCEMENT_LEVELS),
        default="compatibility", show_default=True,
        help="Nivel de enforcement (relajado vs estricto CIS).",
    )(func)
    func = click.option(
        "--manage-firewall/--no-manage-firewall", default=False, show_default=True,
        help="Aplicar los controles de firewall CIS 4.1.x.",
    )(func)
    func = click.option(
        "--inventory", type=click.Path(exists=True, dir_okay=False, path_type=Path),
        default=DEFAULT_INVENTORY, show_default=True, help="Ruta del inventory de Ansible.",
    )(func)
    return func


def _become_option(func):
    return click.option(
        "--become-pass", "become_pass", envvar="HF_BECOME_PASS", default=None,
        help="Password de sudo (become). Si se omite, se solicita. Env: HF_BECOME_PASS.",
    )(func)


def _resolve_become(become_pass: str | None) -> str:
    """Obtiene el password de sudo: opción/env o prompt oculto. No se persiste."""
    if become_pass:
        return become_pass
    return click.prompt("Password de sudo (become)", hide_input=True)


def _emit_reports(parsed: dict, *, server_type, enforcement_level, manage_firewall,
                  dry_run, lynis_before=None, lynis_after=None) -> None:
    """Construye, escribe e imprime un reporte por host."""
    if not parsed["hosts"]:
        click.secho("No se ejecutó sobre ningún host (¿inventory/grupo vacío?).", fg="yellow")
        return
    for host in parsed["hosts"]:
        changes = parsed["changes_by_host"].get(host, [])
        report = report_parser.build_report(
            host=host, server_type=server_type, enforcement_level=enforcement_level,
            manage_firewall=manage_firewall, changes=changes,
            lynis_before=lynis_before, lynis_after=lynis_after, dry_run=dry_run,
        )
        path = report_parser.write_report(report, REPORTS_DIR)
        _print_summary(report, path)


def _print_summary(report: dict, path: Path) -> None:
    """Imprime el resumen del reporte en la terminal."""
    s = report["summary"]
    meta = report["metadata"]
    click.echo("")
    click.secho(f"Host: {meta['host']}  ({meta['mode']}, {meta['server_type']}/"
                f"{meta['enforcement_level']})", bold=True)
    click.echo(f"  Controles: changed={s['changed']} ok={s['ok']} "
               f"skipped={s['skipped']} failed={s['failed']}")
    ly = report["lynis"]
    if ly["score_before"] is not None or ly["score_after"] is not None:
        click.echo(f"  Lynis score: {ly['score_before']} -> {ly['score_after']}")
    if s["failed"]:
        click.secho(f"  ⚠ {s['failed']} control(es) con error — revise el reporte.", fg="red")
    click.echo(f"  Reporte: {path}")


def _parse_or_fail(completed) -> dict:
    """Parsea la salida JSON de ansible; si no es JSON, muestra el error y aborta."""
    try:
        return report_parser.parse_ansible(completed.stdout)
    except ValueError as exc:
        click.secho(str(exc), fg="red")
        if completed.stderr:
            click.echo(completed.stderr)
        raise click.ClickException("Fallo al ejecutar ansible-playbook (ver salida arriba).")


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="hardening-framework")
def cli() -> None:
    """Hardening Automation Framework — CIS Benchmarks para Debian 13."""


@cli.command("dry-run")
@_hardening_options
@_become_option
def dry_run(server_type, enforcement_level, manage_firewall, inventory, become_pass) -> None:
    """Simula el hardening sin aplicar cambios (ansible-playbook --check --diff)."""
    become = _resolve_become(become_pass)
    click.echo(f"[dry-run] {server_type}/{enforcement_level} firewall={manage_firewall}")
    completed = runner.run_harden(
        server_type=server_type, enforcement_level=enforcement_level,
        manage_firewall=manage_firewall, inventory=inventory, check=True,
        become_password=become,
    )
    parsed = _parse_or_fail(completed)
    _emit_reports(parsed, server_type=server_type, enforcement_level=enforcement_level,
                  manage_firewall=manage_firewall, dry_run=True)


@cli.command("apply")
@_hardening_options
@_become_option
@click.option("--yes", is_flag=True, help="Omite la confirmación de snapshot.")
@click.option("--no-lynis", is_flag=True, help="No ejecutar Lynis pre/post.")
def apply(server_type, enforcement_level, manage_firewall, inventory, become_pass,
          yes, no_lynis) -> None:
    """Aplica el hardening real sobre el/los nodo(s) del inventory."""
    click.secho(SNAPSHOT_WARNING, fg="yellow")
    if not yes:
        click.confirm("¿Continuar con la aplicación del hardening?", abort=True)
    become = _resolve_become(become_pass)

    lynis_before = lynis_after = None
    with tempfile.TemporaryDirectory(prefix="hf_lynis_") as tmp:
        if not no_lynis:
            lynis_before = _run_lynis(server_type, inventory, Path(tmp) / "pre", become)

        completed = runner.run_harden(
            server_type=server_type, enforcement_level=enforcement_level,
            manage_firewall=manage_firewall, inventory=inventory, check=False,
            become_password=become,
        )
        parsed = _parse_or_fail(completed)

        if not no_lynis:
            lynis_after = _run_lynis(server_type, inventory, Path(tmp) / "post", become)

        _emit_reports(parsed, server_type=server_type, enforcement_level=enforcement_level,
                      manage_firewall=manage_firewall, dry_run=False,
                      lynis_before=lynis_before, lynis_after=lynis_after)


@cli.command("audit")
@click.option("--server-type", type=click.Choice(SERVER_TYPES), default="generic",
              show_default=True, help="Grupo de hosts a auditar.")
@click.option("--inventory", type=click.Path(exists=True, dir_okay=False, path_type=Path),
              default=DEFAULT_INVENTORY, show_default=True, help="Ruta del inventory.")
@_become_option
def audit(server_type, inventory, become_pass) -> None:
    """Ejecuta una auditoría Lynis sobre el target (sin aplicar cambios)."""
    become = _resolve_become(become_pass)
    with tempfile.TemporaryDirectory(prefix="hf_lynis_") as tmp:
        result = _run_lynis(server_type, inventory, Path(tmp), become)
    if result is None:
        raise click.ClickException("No se pudo obtener el reporte de Lynis.")
    click.echo(f"Lynis hardening index: {result['hardening_index']}")
    click.echo(f"  warnings={result['warnings']} suggestions={result['suggestions']}")


@cli.command("report")
def report() -> None:
    """Muestra el último reporte generado (reports/<host>_<timestamp>/report.json)."""
    reports = sorted(REPORTS_DIR.glob("*/report.json"), key=lambda p: p.stat().st_mtime)
    if not reports:
        raise click.ClickException(f"No hay reportes en {REPORTS_DIR}.")
    latest = reports[-1]
    click.echo(f"Último reporte: {latest}")
    click.echo(latest.read_text())


def _run_lynis(server_type, inventory, dest: Path, become: str) -> dict | None:
    """Ejecuta Lynis vía Ansible y parsea el .dat traído. None si no se obtuvo."""
    dest.mkdir(parents=True, exist_ok=True)
    runner.run_lynis(server_type=server_type, inventory=inventory,
                     fetch_dest=dest, become_password=become)
    dat = next(dest.rglob("lynis-report.dat"), None)
    return report_parser.parse_lynis_dat(dat) if dat else None


if __name__ == "__main__":
    cli()
