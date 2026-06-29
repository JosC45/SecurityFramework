# Arquitectura del Framework — Referencia técnica para implementación

## Modelo de 3 capas

```
┌─────────────────────────────────────────────────┐
│  CAPA DE MOTOR (Python CLI)                     │
│  cli/main.py → runner.py → report_parser.py     │
│  Responsabilidad: interfaz de usuario,          │
│  orquestación, parseo de resultados             │
├─────────────────────────────────────────────────┤
│  CAPA DE DEFINICIÓN (YAML declarativo)          │
│  ansible/group_vars/ + ansible/roles/           │
│  Responsabilidad: qué controles aplicar,        │
│  con qué valores, a qué tipo de servidor        │
├─────────────────────────────────────────────────┤
│  CAPA DE EJECUCIÓN (Ansible + SSH)              │
│  ansible/playbooks/harden.yml + conexión SSH    │
│  Responsabilidad: aplicar los cambios en los    │
│  nodos remotos de forma idempotente             │
└─────────────────────────────────────────────────┘
```

---

## Estructura de directorios

```
hardening-framework/
│
├── CLAUDE_CODE_INSTRUCTIONS.md    # Instrucciones de desarrollo (este proyecto)
├── ARCHITECTURE.md                # Este archivo
├── CONTROLS_SPEC.md               # Especificación de controles CIS
├── README.md                      # Documentación de uso del framework
│
├── cli/                           # CAPA DE MOTOR — Python
│   ├── __init__.py
│   ├── main.py                    # Entry point del CLI
│   │                              # - Parsea argumentos: server_type, enforcement_level
│   │                              # - Comandos: dry-run, apply, audit, report
│   │                              # - Valida inputs antes de delegar
│   │
│   ├── runner.py                  # Orquestador de ejecución
│   │                              # - Construye el comando ansible-playbook con los
│   │                              #   parámetros correctos (extra-vars, inventory, tags)
│   │                              # - Invoca ansible-playbook via subprocess
│   │                              # - Invoca Lynis via subprocess (antes/después)
│   │                              # - Captura stdout/stderr y return codes
│   │                              # - Maneja errores de ejecución
│   │
│   ├── report_parser.py           # Parseo de resultados
│   │                              # - Parsea /var/log/lynis-report.dat (formato key=value)
│   │                              # - Extrae: hardening_index, warnings, suggestions
│   │                              # - Construye el JSON de reporte final
│   │                              # - Escribe el archivo en reports/
│   │
│   └── adapters/                  # Abstracción de distribución Linux
│       ├── __init__.py
│       ├── base.py                # Clase abstracta DistroAdapter
│       │                          # Define interfaz: get_package_manager(),
│       │                          # get_service_manager(), get_config_paths()
│       │                          # NO implementa lógica — solo contrato
│       │
│       └── debian.py              # DebianAdapter — única implementación en MVP
│                                  # Retorna: apt, systemd, paths específicos Debian 13
│                                  # Punto de extensión documentado para RHEL futuro
│
├── ansible/                       # CAPA DE DEFINICIÓN + EJECUCIÓN
│   ├── ansible.cfg                # Configuración de Ansible
│   │                              # - inventory path
│   │                              # - remote_user
│   │                              # - host_key_checking = False (entorno de lab)
│   │                              # - stdout_callback = yaml (legibilidad)
│   │                              # - retry_files_enabled = False
│   │
│   ├── playbooks/
│   │   └── harden.yml             # Playbook principal
│   │                              # - Recibe extra-vars: server_type, enforcement_level
│   │                              # - Incluye roles según server_type
│   │                              # - Orden de ejecución:
│   │                              #   1. filesystem (CIS 1.x)
│   │                              #   2. services (CIS 2.x)
│   │                              #   3. network (CIS 3.x) — respeta manage_firewall
│   │                              #   4. logging/auditd (CIS 4.x) — respeta server_type
│   │                              #   5. access/auth (CIS 5.x) — respeta enforcement_level
│   │                              #   6. maintenance (CIS 6.x)
│   │
│   ├── roles/
│   │   ├── common/                # Controles compartidos por TODOS los perfiles
│   │   │   ├── tasks/
│   │   │   │   ├── main.yml       # Include de todas las secciones
│   │   │   │   ├── filesystem.yml # CIS 1.x — disable unused filesystems
│   │   │   │   ├── services.yml   # CIS 2.x — disable unused services
│   │   │   │   ├── network.yml    # CIS 3.x — sysctl params, manage_firewall check
│   │   │   │   ├── logging.yml    # CIS 4.x — auditd rules (Grupo A siempre)
│   │   │   │   ├── access.yml     # CIS 5.x — SSH, PAM, password policy
│   │   │   │   └── maintenance.yml# CIS 6.x — permisos de archivos, cron
│   │   │   ├── handlers/
│   │   │   │   └── main.yml       # Handlers: restart sshd, restart auditd
│   │   │   ├── templates/
│   │   │   │   ├── sshd_config.j2
│   │   │   │   ├── audit.rules.j2
│   │   │   │   └── pwquality.conf.j2
│   │   │   └── defaults/
│   │   │       └── main.yml       # Defaults del rol (override por group_vars)
│   │   │
│   │   ├── web_server/            # Controles ADICIONALES para web_server
│   │   │   ├── tasks/
│   │   │   │   └── main.yml       # Auditd Grupo B (alto volumen) — SOLO aquí
│   │   │   └── templates/
│   │   │       └── audit_highvol.rules.j2
│   │   │
│   │   └── database_server/       # Ajustes para database_server
│   │       └── tasks/
│   │           └── main.yml       # Puede incluir ajustes específicos de DB
│   │                              # Auditd Grupo B EXCLUIDO (no se incluye)
│   │
│   └── inventory/
│       ├── hosts.ini              # Inventory con grupos: [web_server], [database_server], [generic]
│       │                          # El usuario edita este archivo con sus IPs/hostnames
│       │
│       └── group_vars/            # Adyacente al inventario (autocarga de Ansible)
│           ├── all.yml            # Variables globales y defaults
│           │                      # - enforcement_level: compatibility (default)
│           │                      # - manage_firewall: false (default)
│           │                      # - Variables compartidas con valores por nivel
│           │                      # - auditd_rules_common (Grupo A)
│           │                      # - auditd_rules_high_volume (Grupo B)
│           │
│           ├── web_server.yml     # Override para web_server
│           │                      # - auditd_rules: common + high_volume
│           │                      # - Ajustes específicos de servicios web
│           │
│           └── database_server.yml # Override para database_server
│                                  # - auditd_rules: solo common
│                                  # - Ajustes específicos de BD
│
├── reports/                       # OUTPUT — Reportes generados
│   └── <hostname>_<YYYYMMDD_HHMMSS>/
│       └── report.json            # Reporte de cambios + Lynis scores
│
└── requirements.txt               # Dependencias Python del CLI
```

---

## Flujo de datos

```
USUARIO
  │
  ▼
CLI (main.py)
  │ Recibe: --server-type web_server --level hardening [--dry-run]
  │ Valida inputs
  │
  ▼
RUNNER (runner.py)
  │
  ├──► [1] Ejecuta Lynis (pre-hardening)
  │         $ lynis audit system --no-colors --quiet
  │         Guarda score inicial parseando /var/log/lynis-report.dat
  │
  ├──► [2] Construye comando Ansible
  │         $ ansible-playbook ansible/playbooks/harden.yml \
  │           -i ansible/inventory/hosts.ini \
  │           -e "server_type=web_server" \
  │           -e "enforcement_level=hardening" \
  │           [--check --diff]  ← si dry-run
  │
  ├──► [3] Ejecuta Ansible
  │         Captura output (stdout)
  │         Detecta errores (return code != 0)
  │
  ├──► [4] Ejecuta Lynis (post-hardening) — solo si NO fue dry-run
  │         Guarda score final
  │
  └──► [5] Delega a report_parser.py
            │
            ▼
      REPORT_PARSER (report_parser.py)
            │ Parsea lynis-report.dat (pre y post)
            │ Construye JSON de reporte
            │ Escribe en reports/<hostname>_<timestamp>/report.json
            │
            ▼
      OUTPUT AL USUARIO
            Muestra resumen en terminal:
            - Controles aplicados: N
            - Controles saltados: N
            - Lynis score: antes → después
            - Ruta del reporte: reports/...
```

---

## Formato del reporte JSON

```json
{
  "metadata": {
    "host": "web01",
    "timestamp": "2026-06-22T14:30:00Z",
    "server_type": "web_server",
    "enforcement_level": "hardening",
    "manage_firewall": false,
    "framework_version": "0.1.0-mvp"
  },
  "lynis": {
    "score_before": 64,
    "score_after": 81,
    "warnings_before": 12,
    "warnings_after": 4,
    "suggestions_before": 45,
    "suggestions_after": 22
  },
  "changes": [
    {
      "control_id": "CIS-5.2.10",
      "description": "Set MaxAuthTries to 3",
      "status": "changed",
      "value_applied": 3
    },
    {
      "control_id": "CIS-1.1.1.1",
      "description": "Disable cramfs filesystem",
      "status": "ok"
    },
    {
      "control_id": "CIS-3.5.1",
      "description": "Configure firewall rules",
      "status": "skipped",
      "reason": "manage_firewall is false"
    }
  ]
}
```

---

## Cómo el playbook principal selecciona roles

```yaml
# ansible/playbooks/harden.yml
---
- name: CIS Hardening Framework
  hosts: "{{ server_type | default('generic') }}"
  become: true
  # enforcement_level: default en group_vars/all.yml, override con -e.
  # (No definirlo aquí como auto-referencia: causa recursión de plantilla.)

  roles:
    - role: common
    - role: web_server
      when: server_type == 'web_server'
    - role: database_server
      when: server_type == 'database_server'
```

---

## DistroAdapter — Patrón de extensibilidad

```python
# cli/adapters/base.py
from abc import ABC, abstractmethod

class DistroAdapter(ABC):
    """Punto de extensión para soporte multi-distribución.
    MVP: solo DebianAdapter implementado.
    Futuro: RHELAdapter, UbuntuAdapter (si difiere de Debian)."""

    @abstractmethod
    def get_package_manager(self) -> str:
        """Retorna el gestor de paquetes (apt, dnf, yum)."""
        pass

    @abstractmethod
    def get_service_manager(self) -> str:
        """Retorna el gestor de servicios (systemd)."""
        pass

    @abstractmethod
    def get_lynis_install_cmd(self) -> str:
        """Comando para instalar Lynis si no está presente."""
        pass

    @abstractmethod
    def validate_target(self) -> bool:
        """Verifica que el nodo objetivo es compatible."""
        pass
```

```python
# cli/adapters/debian.py
from .base import DistroAdapter

class DebianAdapter(DistroAdapter):
    def get_package_manager(self) -> str:
        return "apt"

    def get_service_manager(self) -> str:
        return "systemd"

    def get_lynis_install_cmd(self) -> str:
        return "apt-get install -y lynis"

    def validate_target(self) -> bool:
        # Verificar que /etc/debian_version existe
        # y que la versión es 13.x
        pass
```

---

## Decisiones de diseño documentadas (para defensa de tesis)

| Decisión | Justificación | Alternativa descartada |
|---|---|---|
| CLI Python sobre Ansible | Usabilidad para admins no especializados en IaC | Ejecutar ansible-playbook directamente (sin capa de abstracción) |
| Adapter pattern para distros | Extensibilidad sin reescritura | `if/else` por distro disperso en el código |
| Roles Ansible en vez de scripts bash | Idempotencia nativa, manejo de estado | Scripts bash (no idempotentes, difíciles de auditar) |
| Dos niveles de enforcement | Equilibrio entre seguridad y disponibilidad (OE3) | Un solo nivel estricto (rompe servicios) |
| Auditd por perfil de servidor | Evitar degradación de I/O en BD (decisión técnica no obvia) | Mismas reglas para todos (ignora impacto en rendimiento) |
| manage_firewall flag | Evitar cortar conectividad en producción | Aplicar reglas de firewall siempre (riesgo alto) |
| Snapshots de VM como rollback | Simplicidad, viable en 3 semanas | Rollback programático (complejidad fuera de scope) |
| JSON para reportes | Parseable + legible, reutilizable | HTML (más trabajo, menos reutilizable programáticamente) |
