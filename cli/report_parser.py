"""Parseo de resultados y construcción del reporte JSON.

Dos fuentes:
- Salida del callback JSON de ansible-playbook (estado por control).
- /var/log/lynis-report.dat del target (hardening index, warnings, suggestions).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import __version__

# Extrae el ID CIS del 'name' del task (p.ej. "CIS 5.1.17 | ..." -> "5.1.17",
# "CIS 1.1.1.x | ..." -> "1.1.1.x"). Las tareas sin "CIS ..." (Gathering Facts,
# handlers, placeholders de perfil) se omiten del changelog.
_CIS_RE = re.compile(r"CIS\s+([0-9][0-9A-Za-z.\/]*)")


def parse_ansible(stdout: str) -> dict:
    """Parsea la salida del callback JSON de ansible-playbook.

    Returns:
        dict con 'hosts' (lista), 'changes_by_host' ({host: [cambios]}) y 'stats'.

    Raises:
        ValueError: si la salida no es JSON válido (ansible falló antes de ejecutar).
    """
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"La salida de ansible no es JSON válido: {exc}") from exc

    changes_by_host: dict[str, list[dict]] = {}
    for play in data.get("plays", []):
        for task in play.get("tasks", []):
            name = task.get("task", {}).get("name", "")
            match = _CIS_RE.search(name)
            if not match:
                continue
            control_id = "CIS-" + match.group(1)
            description = name.split("|", 1)[1].strip() if "|" in name else name
            for host, result in task.get("hosts", {}).items():
                changes_by_host.setdefault(host, []).append(
                    _classify(control_id, description, result)
                )

    stats = data.get("stats", {})
    hosts = sorted(changes_by_host.keys() or stats.keys())
    return {"hosts": hosts, "changes_by_host": changes_by_host, "stats": stats}


def _classify(control_id: str, description: str, result: dict) -> dict:
    """Convierte el resultado de un host en una entrada de changelog."""
    entry: dict = {"control_id": control_id, "description": description}
    if result.get("skipped") or result.get("skip_reason"):
        entry["status"] = "skipped"
        if result.get("skip_reason"):
            entry["reason"] = result["skip_reason"]
    elif result.get("failed"):
        entry["status"] = "failed"
        if result.get("msg"):
            entry["reason"] = result["msg"]
    elif result.get("changed"):
        entry["status"] = "changed"
    else:
        entry["status"] = "ok"
    return entry


def parse_lynis_dat(path: str | Path) -> dict | None:
    """Parsea /var/log/lynis-report.dat (formato key=value).

    Returns:
        dict con hardening_index, warnings, suggestions; o None si no existe.
    """
    path = Path(path)
    if not path.is_file():
        return None
    hardening_index: int | None = None
    warnings = 0
    suggestions = 0
    for line in path.read_text(errors="replace").splitlines():
        if line.startswith("hardening_index="):
            try:
                hardening_index = int(line.split("=", 1)[1].strip())
            except ValueError:
                pass
        elif line.startswith("warning[]="):
            warnings += 1
        elif line.startswith("suggestion[]="):
            suggestions += 1
    return {
        "hardening_index": hardening_index,
        "warnings": warnings,
        "suggestions": suggestions,
    }


def build_report(
    *,
    host: str,
    server_type: str,
    enforcement_level: str,
    manage_firewall: bool,
    changes: list[dict],
    lynis_before: dict | None = None,
    lynis_after: dict | None = None,
    dry_run: bool = False,
) -> dict:
    """Construye el diccionario de reporte final."""
    lb = lynis_before or {}
    la = lynis_after or {}
    return {
        "metadata": {
            "host": host,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "server_type": server_type,
            "enforcement_level": enforcement_level,
            "manage_firewall": manage_firewall,
            "mode": "dry-run" if dry_run else "apply",
            "framework_version": __version__,
        },
        "lynis": {
            "score_before": lb.get("hardening_index"),
            "score_after": la.get("hardening_index"),
            "warnings_before": lb.get("warnings"),
            "warnings_after": la.get("warnings"),
            "suggestions_before": lb.get("suggestions"),
            "suggestions_after": la.get("suggestions"),
        },
        "summary": _summarize(changes),
        "changes": changes,
    }


def _summarize(changes: list[dict]) -> dict:
    """Cuenta los cambios por estado."""
    summary = {"changed": 0, "ok": 0, "skipped": 0, "failed": 0}
    for change in changes:
        summary[change["status"]] = summary.get(change["status"], 0) + 1
    return summary


def write_report(report: dict, reports_root: str | Path) -> Path:
    """Escribe el reporte en reports/<host>_<YYYYMMDD_HHMMSS>/report.json."""
    reports_root = Path(reports_root)
    host = report["metadata"]["host"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = reports_root / f"{host}_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "report.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    return out_path
