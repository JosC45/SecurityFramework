# IMPLEMENT.md — Estado de implementación y contexto no documentado

> Última actualización: 2026-06-22
> Resumen del estado real del proyecto, decisiones tomadas y detalles de entorno
> que NO están en los otros documentos. Léelo antes de retomar el trabajo.

---

## 1. Estado global

| Componente | Estado |
|---|---|
| Fase 1 — estructura, CLI base, adapters | ✅ completa |
| Fase 2 — rol `common` (secciones 1–6 + firewall 4.1.x) | ✅ completa, validada con `--check` |
| Fase 3 — capa motor (runner/report_parser/main) | ✅ `dry-run` validado end-to-end |
| `apply` real sobre el host | ⏳ NUNCA ejecutado (solo `--check`) |
| Lynis en vivo | ⏳ no probado (lynis no instalado en el host) |

**Importante:** hasta ahora NADA se ha aplicado de verdad en la VM. Todo se validó con
`ansible-playbook --check` (modo simulación). El primer `apply` real requiere snapshot.

---

## 2. Decisiones clave (resumen; detalle en CLAUDE_CODE_INSTRUCTIONS.md → "DECISIONES TOMADAS")

1. **Rol base = `common`** (no `generic`). El perfil `generic` = ejecutar solo `common`.
2. **SO objetivo = Debian 13 (Trixie)**, benchmark **CIS Debian Linux 13 v1.0.0**
   (PDF en la raíz: `CIS_Debian_Linux_13_Benchmark_v1.0.0.pdf`).
3. **v1.0.0 reorganiza la numeración** respecto a Debian 12 (nuevo formato CIS Linux):
   SSH `5.2.x`→`5.1.x`, pwquality→`5.3.3.2.x`, login.defs→`5.4.1.x`, auditd `4.1.x`→`6.2.3.x`,
   permisos→`7.x`, firewall→`4.1.x`. Hay tabla de mapeo 12→13 en `CONTROLS_SPEC.md`.
4. **Alcance = Level 1 completo + Level 2 selectos.** Todo auditd (6.2.x) es L2 y se incluye
   por ser el diferenciador. Otros L2: squashfs (1.1.1.7), udf (1.1.1.8), PASS_MIN_DAYS (5.4.1.2).
5. **Lynis vía Ansible + fetch** (no SSH directo desde la CLI).
6. **Estado por control vía callback JSON** = `ansible.posix.json` (no es builtin).
7. **Eliminados** del benchmark v1.0.0: `Protocol 2` (SSH) y `openbsd-inetd`.
8. **Disable IPv6** = extensión del framework (`framework_disable_ipv6`), fuera de CIS.

---

## 3. Detalles de entorno (NO documentados en otros archivos)

- **Host de prueba:** `192.168.100.45`, Debian **13.5**, usuario **`hydra`** con sudo.
- **Auth:** por clave SSH (`~/.ssh/id_ed25519`, copiada con ssh-copy-id). NO se almacena
  contraseña en el repo. El inventory usa `ansible_user=hydra`.
- **Sudo (become):** el password se pasa de forma efímera en línea de comandos
  (`-e ansible_become_password=...`) o por env `HF_BECOME_PASS`. NUNCA a archivos.
  - En la CLI: `HF_BECOME_PASS=<pwd> python -m cli.main <cmd>` o se pide por prompt oculto.
- **venv:** `.venv/` en la raíz. Dependencia runtime: `click` (`requirements.txt`).
  - `pypdf` se instaló en el venv SOLO como herramienta para leer el benchmark (NO es
    dependencia del framework; no está en requirements.txt).
- **ansible-core 2.21.** Colecciones instaladas: **`ansible.posix`** (módulo `sysctl` +
  callback `json`), declarada en `ansible/requirements.yml`.
  - `community.general` NO está instalada → el callback `yaml` no existe; por eso
    `ansible.cfg` usa `stdout_callback = default`.
  - Por eso también el **firewall se hizo con comandos `ufw`** (el módulo `ufw` está en
    community.general, que se decidió NO instalar).

---

## 4. Particularidades de implementación (lo que sorprendería al retomar)

- **group_vars vive junto al inventario**: `ansible/inventory/group_vars/` (no en
  `ansible/group_vars/`), porque Ansible solo autocarga group_vars adyacente al inventario
  o al playbook.
- **Filesystems (1.1.1.x):** un solo archivo `/etc/modprobe.d/cis-disabled-filesystems.conf`
  con `install <fs> /bin/false` + `blacklist <fs>` (v1.0.0 usa `/bin/false`, no `/bin/true`).
- **Network (3.3.1.x):** `ansible.posix.sysctl`, escribe en `/etc/sysctl.d/60-cis-hardening.conf`,
  aplica `conf.all` y `conf.default` donde el benchmark lo exige.
- **auditd (6.2.x, L2):**
  - Reglas en `group_vars/all.yml` (`auditd_rules_common` = Grupo A, `auditd_rules_high_volume`
    = Grupo B), renderizadas por `audit.rules.j2` → `/etc/audit/rules.d/50-cis-hardening.rules`.
  - **Grupo B se activa por flag** `auditd_include_high_volume` (true en web_server.yml,
    false en database_server.yml). NO hay tasks de auditd en los roles de perfil.
  - v1.0.0 usa **reglas por syscall** (los watches `-w` están deprecados).
  - Handler `load audit rules` usa `augenrules --load` (auditd NO admite `systemctl restart`).
  - auditd YA estaba instalado/activo en el host de prueba.
- **SSH (5.1.x):** se usa un **drop-in** `/etc/ssh/sshd_config.d/60-cis-hardening.conf`.
  - El host NO traía la línea `Include /etc/ssh/sshd_config.d/*.conf`; el rol la asegura al
    inicio del `sshd_config` (precedencia: "primer valor gana").
  - Handler: `validate sshd config` (`sshd -t`) → `reload sshd` (SIGHUP, no corta sesiones).
    Si `sshd -t` falla, NO se recarga (anti-lockout).
- **login.defs / pwquality / inactive:** se usan `lineinfile` (no template) para no pisar
  archivos y coincidir con el grep de la auditoría. `INACTIVE` va en `/etc/default/useradd`
  (NO en login.defs).
- **Firewall (4.1.x):** comandos `ufw` en `tasks/firewall.yml`, dentro de `block` gateado por
  `manage_firewall`. **Orden anti-lockout** (permite 22/tcp antes de `ufw --force enable`).
  La config se gatea a `ufw_status.rc == 0` para que `--check` no falle si ufw no está instalado.
- **Valores corregidos respecto al spec heredado del D12** (benchmark-driven):
  - `ClientAliveCountMax` hardening `0 → 3` (v1.0.0 exige > 0; 0 desactiva el timeout).
  - Los valores `compatibility` son relajados POR DISEÑO y pueden NO cumplir el umbral CIS
    estricto (p.ej. MaxAuthTries 6, LoginGraceTime 120, PASS_MAX 365); `hardening` sí cumple.

---

## 5. Capa motor (CLI) — cómo funciona

- `cli/runner.py`: invoca `ansible-playbook` (harden y lynis) por subprocess con
  `ANSIBLE_STDOUT_CALLBACK=ansible.posix.json`. No persiste credenciales.
- `cli/report_parser.py`: parsea el JSON de Ansible → `changes[]` (control_id extraído del
  `name` del task con regex `CIS <id>`), parsea `lynis-report.dat`, escribe
  `reports/<host>_<YYYYMMDD_HHMMSS>/report.json` (metadata + lynis + summary + changes).
- `cli/main.py`: subcomandos `dry-run | apply | audit | report`.
- **Ejecutar dry-run:**
  `HF_BECOME_PASS=Drone55 .venv/bin/python -m cli.main dry-run --server-type generic --enforcement-level hardening`
- **Limitación conocida del reporte:** los controles de loop/template se reportan a nivel de
  task (un `control_id` por task, p.ej. `CIS-1.1.1.x`), no uno por subcontrol. El motivo de
  skip de firewall sale como "Conditional result was False" (genérico).

---

## 6. Cómo validar (todo en --check, sin tocar el host)

```bash
cd ansible
# dry-run de una sección
ansible-playbook playbooks/harden.yml -e server_type=generic \
  -e ansible_become_password=<pwd> --check --diff --tags <filesystem|services|network|logging|access|maintenance|firewall>
# run completo (un nivel)
ansible-playbook playbooks/harden.yml -e server_type=generic -e enforcement_level=hardening \
  -e ansible_become_password=<pwd> --check
# vía CLI (genera report.json)
HF_BECOME_PASS=<pwd> ../.venv/bin/python -m ../cli.main dry-run --server-type generic
```
