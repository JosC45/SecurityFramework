# Especificación de Controles CIS — MVP Hardening Framework

## REGLA GENERAL PARA CLAUDE CODE

> Solo implementa los controles listados en este archivo.
> Si crees que falta un control importante, PREGUNTA antes de añadirlo.
> NO inventes IDs de controles ni valores. Si un valor dice "verificar", pregunta al usuario.

---

## Referencia base

- **Benchmark**: CIS Debian Linux 13 Benchmark **v1.0.0**
- **PDF de referencia**: `CIS_Debian_Linux_13_Benchmark_v1.0.0.pdf` (raíz del repo)
- **Alcance**: **Level 1 completo + controles Level 2 seleccionados.** El benchmark v1.0.0
  clasifica TODO auditd (6.2.x) como Level 2; como el diferenciador del framework es la
  auditoría por perfil de servidor, se incluyen los controles auditd necesarios (Level 2),
  documentados como tales. Otros L2 incluidos por pertenecer naturalmente a su familia:
  `1.1.1.7` (squashfs), `1.1.1.8` (udf), `5.4.1.2` (PASS_MIN_DAYS). El resto es Level 1.
- **Total MVP**: ~20-25 controles en generic, ~15 ajustados por perfil de servidor

> **Niveles (CIS):** L1 = seguridad base con bajo impacto operativo; L2 = defensa en
> profundidad, mayor impacto/coste (p.ej. auditd genera volumen de logs). Cada control L2
> incluido se marca con `(L2)` en las tablas de abajo.

> **NOTA IMPORTANTE (migración 12→13):** v1.0.0 adopta el nuevo formato CIS Linux,
> con una numeración distinta a la del CIS Debian 12. Este documento usa la
> numeración v1.0.0. Ver la tabla de mapeo abajo para trazabilidad en la tesis.

---

## Tabla de mapeo CIS Debian 12 → CIS Debian 13 v1.0.0 (para la tesis)

| Control | ID Debian 12 (antiguo) | ID Debian 13 v1.0.0 | Nota |
|---|---|---|---|
| Filesystems cramfs/freevxfs | 1.1.1.1 / 1.1.1.2 | 1.1.1.1 / 1.1.1.2 | sin cambio |
| Filesystem hfs | 1.1.1.4 | 1.1.1.3 | reordenado |
| Filesystem hfsplus | 1.1.1.5 | 1.1.1.4 | reordenado |
| Filesystem jffs2 | 1.1.1.3 | 1.1.1.5 | reordenado |
| Filesystem squashfs | 1.1.1.6 | 1.1.1.7 | reordenado |
| Filesystem udf | 1.1.1.7 | 1.1.1.8 | reordenado |
| Clientes nis/rsh/talk/telnet | 2.2.1–2.2.4 | 2.2.1–2.2.4 | sin cambio |
| xinetd | 2.1.1 | 2.1.20 | "services not in use" |
| openbsd-inetd | 2.1.2 | — | **eliminado** (no existe en v1.0.0) |
| Red sysctl | 3.x | 3.3.1.x (IPv4) | separa `all`/`default` |
| Disable IPv6 | 3.1.1 | — | **extensión del framework** (CIS solo "status identified", Manual) |
| Firewall ufw | 3.5.1.x | 4.1.x | nueva sección |
| Auditd | 4.1.x | 6.2.3.x | nueva sección |
| SSH | 5.2.x | 5.1.x | `Protocol 2` eliminado |
| login.defs (password aging) | 5.4.1–5.4.4 | 5.4.1.1–5.4.1.5 | PASS_MIN ahora Manual |
| pwquality minlen | 5.4.5 | 5.3.3.2.2 | |
| pwquality complexity | 5.4.6–5.4.9 | 5.3.3.2.3 | consolidado + Manual |
| Permisos passwd/group/shadow/gshadow | 6.1.2–6.1.5 | 7.1.1 / 7.1.3 / 7.1.5 / 7.1.7 | nueva sección |
| Duplicate UIDs | 6.2.1 | 7.2.5 | |

---

## Convención de variables

Cada control que varía entre `compatibility` y `hardening` se define así en `group_vars/all.yml`:

```yaml
# Ejemplo de variable con dos niveles
cis_ssh_max_auth_tries:
  compatibility: 6
  hardening: 3

# En los tasks se accede así:
# {{ cis_ssh_max_auth_tries[enforcement_level] }}
```

Controles que NO varían entre niveles usan un valor fijo directo:

```yaml
cis_disable_cramfs: true  # Igual en ambos niveles
```

---

## SECCIÓN 1 — Filesystem Configuration (CIS 1.1.1.x)

**Comportamiento**: Igual en compatibility y hardening. Bajo riesgo de romper servicios.

| Control ID | Descripción | Implementación | Tags |
|---|---|---|---|
| 1.1.1.1 | Disable cramfs | blacklist en `/etc/modprobe.d/` | `cis_1.1.1.1` |
| 1.1.1.2 | Disable freevxfs | Blacklist en `/etc/modprobe.d/` | `cis_1.1.1.2` |
| 1.1.1.3 | Disable hfs | Blacklist en `/etc/modprobe.d/` | `cis_1.1.1.3` |
| 1.1.1.4 | Disable hfsplus | Blacklist en `/etc/modprobe.d/` | `cis_1.1.1.4` |
| 1.1.1.5 | Disable jffs2 | Blacklist en `/etc/modprobe.d/` | `cis_1.1.1.5` |
| 1.1.1.7 | Disable squashfs **(L2)** | Blacklist en `/etc/modprobe.d/` | `cis_1.1.1.7` |
| 1.1.1.8 | Disable udf **(L2)** | Blacklist en `/etc/modprobe.d/` | `cis_1.1.1.8` |

**Módulo Ansible**: `ansible.builtin.template` para crear archivo en
`/etc/modprobe.d/cis-disabled-filesystems.conf` con todas las líneas
`install <fs> /bin/false` + `blacklist <fs>`.

> **Cambio v1.0.0**: la remediación usa `install <fs> /bin/false` (antes `/bin/true`).
> Se mantiene UN solo archivo combinado (desviación menor y defendible vs. un
> archivo por módulo) por claridad/mantenibilidad.

---

## SECCIÓN 2 — Services (CIS 2.x)

**Comportamiento**: Igual en ambos niveles. Deshabilitar servicios/clientes no usados.

| Control ID | Descripción | Implementación | Tags |
|---|---|---|---|
| 2.1.20 | Ensure xinetd services are not in use | `apt purge xinetd` | `cis_2.1.20` |
| 2.2.1 | Ensure NIS client is not installed | `apt purge nis` | `cis_2.2.1` |
| 2.2.2 | Ensure rsh client is not installed | `apt purge rsh-client` | `cis_2.2.2` |
| 2.2.3 | Ensure talk client is not installed | `apt purge talk` | `cis_2.2.3` |
| 2.2.4 | Ensure telnet client is not installed | `apt purge telnet` | `cis_2.2.4` |

**Módulo Ansible**: `ansible.builtin.apt` con `state: absent` y `purge: true`.

> **Cambio v1.0.0**: `openbsd-inetd` ya no es un control del benchmark → eliminado.

---

## SECCIÓN 3 — Network Configuration (CIS 3.3.x)

**Comportamiento**: Los parámetros `sysctl` varían parcialmente entre niveles. Los
controles de firewall (Sección 4.1) se saltan si `manage_firewall: false`.

### 3.3.1.x — Parámetros de red IPv4 (sysctl)

v1.0.0 separa `conf.all` y `conf.default`. Para cumplir, se aplica el mismo valor a
ambas claves donde el benchmark define las dos.

| Control ID | Descripción | compatibility | hardening | Tags |
|---|---|---|---|---|
| 3.3.1.1 | IP forwarding deshabilitado | `net.ipv4.ip_forward: 0` | Igual | `cis_3.3.1.1` |
| 3.3.1.4 / 3.3.1.5 | No enviar ICMP redirects (all/default) | `send_redirects: 0` | Igual | `cis_3.3.1.4` |
| 3.3.1.7 | Ignorar ICMP echo broadcast | `icmp_echo_ignore_broadcasts: 1` | Igual | `cis_3.3.1.7` |
| 3.3.1.8 / 3.3.1.9 | No aceptar ICMP redirects (all/default) | `accept_redirects: 0` | Igual | `cis_3.3.1.8` |
| 3.3.1.10 / 3.3.1.11 | No aceptar secure ICMP redirects (all/default) | `secure_redirects: 0` | Igual | `cis_3.3.1.10` |
| 3.3.1.14 / 3.3.1.15 | No aceptar source routed (all/default) | `accept_source_route: 0` | Igual | `cis_3.3.1.14` |
| 3.3.1.16 / 3.3.1.17 | Registrar paquetes sospechosos (all/default) | `log_martians: 1` | Igual | `cis_3.3.1.16` |
| 3.3.1.18 | TCP SYN cookies | `tcp_syncookies: 1` | Igual | `cis_3.3.1.18` |

**Módulo Ansible**: `ansible.posix.sysctl` con `sysctl_set: true` y `reload: true`
(el módulo `sysctl` vive en la colección `ansible.posix`, no en `ansible.builtin`).

### Extensión del framework — Deshabilitar IPv6 (NO es control CIS v1.0.0)

v1.0.0 NO tiene un control automatizado "disable IPv6" (solo `3.1.1 Ensure IPv6
status is identified`, Manual). Se mantiene como **extensión propia del framework**,
documentada como "más allá de CIS", útil en el nivel `hardening`:

| Variable | compatibility | hardening |
|---|---|---|
| `framework_disable_ipv6` | 0 (NO deshabilita) | 1 (deshabilita) |

> Justificación de tesis: el control existía en CIS Debian 12 (3.1.1) y se conserva
> como opción del framework por valor operativo, declarándolo extensión fuera del
> benchmark v1.0.0.

### 4.1.x — Firewall (condicional a manage_firewall)

| Control ID | Descripción | Condición | Tags |
|---|---|---|---|
| 4.1.1 | Ensure ufw is installed | `when: manage_firewall \| bool` | `cis_4.1.1` |
| 4.1.2 | Ensure ufw service is configured (unmask+enable+active) | `when: manage_firewall \| bool` | `cis_4.1.2` |
| 4.1.3 | Ensure ufw incoming default deny | `when: manage_firewall \| bool` | `cis_4.1.3` |
| 4.1.4 | Ensure ufw outgoing default allow | `when: manage_firewall \| bool` | `cis_4.1.4` |
| 4.1.5 | Ensure ufw routed default deny | `when: manage_firewall \| bool` | `cis_4.1.5` |

**Implementación** (`tasks/firewall.yml`): comandos `ufw` (sin `community.general`),
dentro de un `block` con `when: manage_firewall | bool`. **Orden anti-lockout**: se
permite SSH (`ufw allow ... port 22`) ANTES de `ufw --force enable`, porque habilitar ufw
vacía las cadenas y cortaría la sesión (advertido por el benchmark). Las tareas de
configuración se gatean además a que ufw esté instalado (`ufw_status.rc == 0`) para que el
`--check` no falle cuando ufw aún no está presente.

**IMPORTANTE**: si `manage_firewall: false`, estos tasks se SALTAN (status: skipped) y
se reportan como tales en el JSON. No se omiten silenciosamente.

---

## SECCIÓN 4 — Logging and Auditing (CIS 6.2.3.x) — **TODO Level 2**

**Comportamiento**: Varía por TIPO DE SERVIDOR, no por nivel de enforcement.

> **Nota de alcance**: v1.0.0 clasifica toda la auditoría (6.2.x) como **Level 2**. Se
> incluye por ser el diferenciador del framework (auditd por perfil). Requiere `auditd`
> instalado y activo (6.2.1.1/6.2.1.2, también L2). Reglas en `/etc/audit/rules.d/*.rules`
> cargadas con `augenrules --load` (handler `restart auditd`).
> **Cambio v1.0.0**: la sintaxis de watches `-w <path> -p wa` está deprecada; las reglas de
> ficheros usan `-a always,exit -F arch=b64 -S all -F path=<f> -F perm=wa -k <key>`.

### Grupo A — Bajo volumen (TODOS los perfiles)

| Control ID | Descripción | Regla audit.rules | Tags |
|---|---|---|---|
| 6.2.3.4 | Cambios de fecha/hora | `-a always,exit -F arch=b64 -S adjtimex -S settimeofday -k time-change` + watch en `/etc/localtime` | `cis_6.2.3.4` |
| 6.2.3.12 | Cambios en `/etc/group` | Watch en `/etc/group` | `cis_6.2.3.12` |
| 6.2.3.13 | Cambios en `/etc/passwd` | Watch en `/etc/passwd` | `cis_6.2.3.13` |
| 6.2.3.14 | Cambios en `/etc/shadow`, `/etc/gshadow` | Watch en `/etc/shadow`, `/etc/gshadow` | `cis_6.2.3.14` |
| 6.2.3.15 | Cambios en `/etc/security/opasswd` | Watch en `/etc/security/opasswd` | `cis_6.2.3.15` |
| 6.2.3.5 | Cambios sethostname/setdomainname | `-a always,exit -F arch=b64 -S sethostname -S setdomainname -k system-locale` | `cis_6.2.3.5` |
| 6.2.3.6 | Cambios `/etc/issue`, `/etc/issue.net` | Watch en `/etc/issue`, `/etc/issue.net` | `cis_6.2.3.6` |
| 6.2.3.7 | Cambios `/etc/hosts`, `/etc/hostname` | Watch en `/etc/hosts`, `/etc/hostname` | `cis_6.2.3.7` |
| 6.2.3.1 | Cambios en sudoers | Watch en `/etc/sudoers`, `/etc/sudoers.d/` | `cis_6.2.3.1` |
| 6.2.3.23 | Login/logout events | Watch en `/var/log/faillog`, `/var/log/lastlog` | `cis_6.2.3.23` |
| 6.2.3.22 | Session initiation info | Watch en `/var/run/utmp`, `/var/log/wtmp`, `/var/log/btmp` | `cis_6.2.3.22` |
| 6.2.3.31 | Carga/descarga de módulos kernel | `-a always,exit -F arch=b64 -S init_module -S delete_module -k modules` + watch en `/etc/modprobe.d/` | `cis_6.2.3.31` |

> **Nota (faillock):** El antiguo 4.1.9 (DAC/tallylog) ya no aplica. En v1.0.0 el bloqueo
> de cuentas usa `pam_faillock` (5.3.2.2), de primera clase. Los cambios DAC de permisos
> están en el Grupo B (6.2.3.18–20).

### Grupo B — Alto volumen I/O (SOLO web_server, EXCLUIDO de database_server)

| Control ID | Descripción | Regla audit.rules | Tags |
|---|---|---|---|
| 6.2.3.18–20 | Cambios permisos/atributos (DAC) | `-a always,exit -F arch=b64 -S chmod -S fchmod -S fchmodat -S chown -S fchown -S lchown -S setxattr -k perm_mod` | `cis_6.2.3.18` |
| 6.2.3.11 | Accesos no autorizados (EACCES/EPERM) | `-a always,exit -F arch=b64 -S open -S truncate -S ftruncate -F exit=-EACCES -k access` | `cis_6.2.3.11` |
| 6.2.3.21 | Montajes | `-a always,exit -F arch=b64 -S mount -k mounts` | `cis_6.2.3.21` |
| 6.2.3.24 / 6.2.3.25 | Eliminación/renombrado de archivos | `-a always,exit -F arch=b64 -S unlink -S rename -S unlinkat -S renameat -k delete` | `cis_6.2.3.24` |

**Implementación**: usar template Jinja2 (`audit.rules.j2`) con condicionales:

```jinja2
# Grupo A — siempre incluido
{{ auditd_rules_common }}

# Grupo B — solo si el perfil lo incluye
{% if auditd_include_high_volume | default(false) %}
{{ auditd_rules_high_volume }}
{% endif %}
```

**Variables en group_vars:**

```yaml
# group_vars/web_server.yml
auditd_include_high_volume: true

# group_vars/database_server.yml
auditd_include_high_volume: false
```

**Handler**: `restart auditd` después de cambiar reglas.

---

## SECCIÓN 5 — Access, Authentication and Authorization (CIS 5.x)

**Comportamiento**: Varía entre compatibility y hardening. Sección con MÁS diferencias.

### 5.1.x — SSH Server Configuration

| Control ID | Descripción | compatibility | hardening | Tags |
|---|---|---|---|---|
| 5.1.1 | Permisos de /etc/ssh/sshd_config | `0600` | `0600` | `cis_5.1.1` |
| 5.1.15 | SSH LogLevel | `INFO` | `VERBOSE` | `cis_5.1.15` |
| 5.1.17 | SSH MaxAuthTries | `6` | `3` | `cis_5.1.17` |
| 5.1.11 | SSH IgnoreRhosts | `yes` | `yes` | `cis_5.1.11` |
| 5.1.10 | SSH HostbasedAuthentication | `no` | `no` | `cis_5.1.10` |
| 5.1.21 | SSH PermitRootLogin | `prohibit-password` | `no` | `cis_5.1.21` |
| 5.1.20 | SSH PermitEmptyPasswords | `no` | `no` | `cis_5.1.20` |
| 5.1.22 | SSH PermitUserEnvironment | `no` | `no` | `cis_5.1.22` |
| 5.1.14 | SSH LoginGraceTime | `120` (2 min) | `60` (1 min) | `cis_5.1.14` |
| 5.1.7 | SSH ClientAliveInterval / ClientAliveCountMax (CIS: ambos > 0) | `600` / `3` | `15` / `3` | `cis_5.1.7` |
| 5.1.5 | SSH Banner | `/etc/issue.net` | `/etc/issue.net` | `cis_5.1.5` |

> **Cambio v1.0.0**: el control `Protocol 2` (antiguo 5.2.2) se elimina; `Protocol` es
> obsoleto en OpenSSH moderno (Debian 13 trae OpenSSH 10.x). `PermitRootLogin` usa el
> valor canónico `prohibit-password` (antes alias `without-password`).

**Implementación**: template `sshd_config.j2` con variables parametrizadas.

**Handler**: `restart sshd` — CUIDADO: puede cortar la sesión SSH activa. El handler debe
usar `async`/`poll` o esperar a que sshd vuelva, para no perder la conexión.

### 5.4.1.x — Password aging (/etc/login.defs)

| Control ID | Descripción | compatibility | hardening | Tags |
|---|---|---|---|---|
| 5.4.1.1 | Password expiration (PASS_MAX_DAYS) | `365` | `90` | `cis_5.4.1.1` |
| 5.4.1.2 | Min days between changes (PASS_MIN_DAYS) — *Manual, **(L2)*** | `1` | `7` | `cis_5.4.1.2` |
| 5.4.1.3 | Password warn age (PASS_WARN_AGE) | `7` | `7` | `cis_5.4.1.3` |
| 5.4.1.5 | Inactive password lock (INACTIVE) | `60` | `30` | `cis_5.4.1.5` |

**Archivo**: `/etc/login.defs` — usar `ansible.builtin.lineinfile`.

### 5.3.3.2.x — Password quality (pam_pwquality)

| Control ID | Descripción | compatibility | hardening | Tags |
|---|---|---|---|---|
| 5.3.3.2.2 | minlen | `8` | `14` | `cis_5.3.3.2.2` |
| 5.3.3.2.3 | complexity (dcredit/ucredit/lcredit/ocredit) — *Manual, consolidado* | `-1` c/u | `-1` c/u | `cis_5.3.3.2.3` |

**Archivo**: `/etc/security/pwquality.conf` — usar template.

> **Cambio v1.0.0**: la complejidad (dígitos/mayúsculas/minúsculas/especiales) se
> consolida en un único control `5.3.3.2.3` clasificado como *Manual*. Se sigue aplicando.

---

## SECCIÓN 4 — System Maintenance (CIS 7.x)

**Comportamiento**: Igual en ambos niveles.

| Control ID | Descripción | Implementación | Tags |
|---|---|---|---|
| 7.1.1 | Permisos de /etc/passwd | `mode: 0644, owner: root, group: root` | `cis_7.1.1` |
| 7.1.5 | Permisos de /etc/shadow | `mode: 0640, owner: root, group: shadow` | `cis_7.1.5` |
| 7.1.3 | Permisos de /etc/group | `mode: 0644, owner: root, group: root` | `cis_7.1.3` |
| 7.1.7 | Permisos de /etc/gshadow | `mode: 0640, owner: root, group: shadow` | `cis_7.1.7` |
| 7.2.5 | Ensure no duplicate UIDs | Script de auditoría (report-only) | `cis_7.2.5` |

**Módulo Ansible**: `ansible.builtin.file` con `owner`, `group`, `mode`.

---

## Resumen de controles por perfil

| Perfil | Controles de Sección 1-3 | Sección 4 (auditd) | Sección 5-6 | Total aprox. |
|---|---|---|---|---|
| generic | Todos los listados arriba | Grupo A | Todos | ~20-22 |
| web_server | Igual que generic | Grupo A + Grupo B | Igual | ~24-26 |
| database_server | Igual que generic | Solo Grupo A | Igual | ~20-22 |

---

## Variables YAML completas — Referencia para group_vars/all.yml

```yaml
# ================================================
# HARDENING FRAMEWORK — Variables globales
# ================================================

# --- Control de ejecución ---
enforcement_level: compatibility    # opciones: compatibility, hardening
manage_firewall: false              # true = aplica reglas CIS de firewall (4.1.x)
server_type: generic                # opciones: generic, web_server, database_server

# --- SSH (CIS 5.1.x) ---
cis_ssh_log_level:                  # 5.1.15
  compatibility: "INFO"
  hardening: "VERBOSE"
cis_ssh_max_auth_tries:            # 5.1.17
  compatibility: 6
  hardening: 3
cis_ssh_permit_root_login:         # 5.1.21
  compatibility: "prohibit-password"
  hardening: "no"
cis_ssh_login_grace_time:          # 5.1.14
  compatibility: 120
  hardening: 60
cis_ssh_client_alive_interval:     # 5.1.7
  compatibility: 600
  hardening: 300
cis_ssh_client_alive_count_max:    # 5.1.7
  compatibility: 3
  hardening: 0

# --- Password aging (CIS 5.4.1.x — /etc/login.defs) ---
cis_pass_max_days:                 # 5.4.1.1
  compatibility: 365
  hardening: 90
cis_pass_min_days:                 # 5.4.1.2 (Manual)
  compatibility: 1
  hardening: 7
cis_pass_warn_age: 7               # 5.4.1.3 (igual en ambos)
cis_pass_inactive:                 # 5.4.1.5
  compatibility: 60
  hardening: 30

# --- PAM pwquality (CIS 5.3.3.2.x) ---
cis_pwquality_minlen:              # 5.3.3.2.2
  compatibility: 8
  hardening: 14
cis_pwquality_dcredit: -1          # 5.3.3.2.3 (Manual, consolidado)
cis_pwquality_ucredit: -1
cis_pwquality_lcredit: -1
cis_pwquality_ocredit: -1

# --- Network (CIS 3.3.1.x — sysctl IPv4) ---
cis_ip_forward: 0                  # 3.3.1.1
cis_send_redirects: 0              # 3.3.1.4 / 3.3.1.5
cis_accept_source_route: 0         # 3.3.1.14 / 3.3.1.15
cis_accept_redirects: 0            # 3.3.1.8 / 3.3.1.9
cis_secure_redirects: 0            # 3.3.1.10 / 3.3.1.11
cis_log_martians: 1                # 3.3.1.16 / 3.3.1.17
cis_icmp_echo_ignore_broadcasts: 1 # 3.3.1.7
cis_tcp_syncookies: 1              # 3.3.1.18

# --- Extensión del framework (NO CIS v1.0.0): deshabilitar IPv6 ---
framework_disable_ipv6:
  compatibility: 0                  # NO deshabilita
  hardening: 1                      # deshabilita

# --- Auditd (CIS 6.2.3.x) ---
auditd_include_high_volume: false   # Override en web_server.yml → true

# --- Filesystems (CIS 1.1.1.x) ---
cis_disabled_filesystems:
  - cramfs                          # 1.1.1.1
  - freevxfs                        # 1.1.1.2
  - hfs                             # 1.1.1.3
  - hfsplus                         # 1.1.1.4
  - jffs2                           # 1.1.1.5
  - squashfs                        # 1.1.1.7
  - udf                             # 1.1.1.8

# --- Services (CIS 2.x) ---
cis_removed_packages:
  - xinetd                          # 2.1.20
  - nis                             # 2.2.1
  - rsh-client                      # 2.2.2
  - talk                            # 2.2.3
  - telnet                          # 2.2.4
```
