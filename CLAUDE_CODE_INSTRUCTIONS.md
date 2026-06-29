# Instrucciones para Claude Code — Hardening Automation Framework MVP

## REGLAS DE COMPORTAMIENTO OBLIGATORIAS

### Antes de codificar CUALQUIER cosa

1. Lee TODOS los archivos de instrucciones del proyecto (`CLAUDE_CODE_INSTRUCTIONS.md`, `ARCHITECTURE.md`, `CONTROLS_SPEC.md`) completos antes de escribir la primera línea de código.
2. Si algo no está definido en estos documentos, **PREGUNTA al usuario antes de decidir**. No inventes valores, configuraciones ni nombres de controles CIS.
3. Nunca asumas que un control CIS tiene un valor específico si no está listado en `CONTROLS_SPEC.md`. Pregunta.

### Durante el desarrollo

- **NO alucines controles CIS.** Solo implementa los controles listados explícitamente en `CONTROLS_SPEC.md`. Si crees que falta un control importante, pregunta antes de añadirlo.
- **NO inventes paths de archivos de configuración de Linux.** Si no estás seguro de la ruta exacta de un archivo de configuración en Debian 13, pregunta o verifica.
- **NO cambies la estructura de directorios** definida en `ARCHITECTURE.md` sin preguntar primero.
- **NO añadas dependencias** (pip, ansible-galaxy, npm) sin preguntar primero y justificar por qué es necesaria.
- **NO implementes funcionalidades fuera del scope del MVP** (ver sección "Exclusiones explícitas" abajo).
- **Antes de cualquier cambio arquitectónico** (nueva capa, nuevo patrón, reestructuración de roles), explica qué quieres hacer y por qué, y espera confirmación.
- **Cada rol de Ansible debe tener tags** con el ID del control CIS que implementa (ej: `tags: ['cis_5.2.10']`).
- **Cada task debe tener un `name:` descriptivo** que incluya el ID del control CIS.

### Manejo de dudas

- Si una instrucción es ambigua → pregunta con opciones concretas ("¿prefieres A o B?").
- Si un control CIS tiene dependencias con otro control → señálalo antes de implementar.
- Si detectas un conflicto entre dos instrucciones de estos documentos → señálalo y pregunta cuál prevalece.

---

## CONTEXTO DEL PROYECTO

### Qué es

Un framework de automatización de hardening para servidores Linux (Debian 13) basado en CIS Benchmarks, con una CLI en Python como interfaz principal y roles de Ansible como motor de ejecución.

### Para qué es

Tesis de pregrado en Ingeniería de Sistemas. El MVP se debe completar en 3 semanas. No es un producto comercial — es un prototipo funcional que debe demostrar el concepto ante un jurado académico.

### Diferenciador técnico (esto es lo que justifica la tesis)

Los frameworks existentes (dev-sec.io, MindPointGroup) aplican CIS de forma uniforme. Este framework introduce:

1. **Perfiles por tipo de servidor** (`web_server`, `database_server`, `generic`) que adaptan qué controles se aplican y cómo (especialmente auditd).
2. **Niveles de enforcement** (`compatibility`, `hardening`) que varían los valores de los controles según tolerancia operativa.
3. **CLI Python** que abstrae la complejidad de Ansible para administradores no especializados en IaC.

---

## SCOPE DEL MVP — Lo que SÍ se construye

### Funcionalidades core

1. **Un perfil `generic`** con ~20-25 controles CIS Level 1 para Debian 13
2. **Perfil `web_server`** con ~15 controles ajustados (auditd completo: Grupo A + Grupo B)
3. **Perfil `database_server`** con ~15 controles ajustados (auditd reducido: solo Grupo A)
4. **Dos niveles de enforcement**: `compatibility` (valores relajados) y `hardening` (valores estrictos CIS)
5. **CLI Python** con los siguientes comandos:
   - Seleccionar `server_type` y `enforcement_level`
   - Ejecutar dry-run (invoca `ansible-playbook --check --diff`)
   - Ejecutar hardening real
   - Ejecutar Lynis antes/después y parsear resultados (`lynis-report.dat`)
   - Generar reporte JSON con changelog de cambios aplicados
6. **Integración Lynis**: ejecución antes y después del hardening, parseo del `.dat`, extracción de hardening index y hallazgos por categoría
7. **Reporte JSON** con: host, timestamp, server_type, enforcement_level, lynis_score_before, lynis_score_after, lista de cambios por control CIS (status: changed/ok/skipped)
8. **Flag `manage_firewall`**: booleano (default `false`) que controla si los controles de firewall (CIS sección 3.5.x) se aplican o se saltan

### Exclusiones explícitas — NO implementar

- ❌ Rocky Linux / RHEL / cualquier distro no-Debian
- ❌ Molecule / Testinfra (testing de roles)
- ❌ CI/CD pipeline (GitHub Actions, GitLab CI)
- ❌ OpenSCAP
- ❌ Perfil "balanced" (solo compatibility y hardening)
- ❌ Reporte HTML (solo JSON en el MVP)
- ❌ Parser personalizado de diff de Ansible (se usa `--check --diff` nativo)
- ❌ Detección automática de drift (sin cron ni daemon)
- ❌ Multi-distro real (solo DebianAdapter implementado)
- ❌ Interfaz web o GUI
- ❌ Base de datos para almacenar reportes
- ❌ Autenticación o control de acceso en la CLI

---

## STACK TECNOLÓGICO

| Herramienta | Versión objetivo      | Uso                                  |
| ----------- | --------------------- | ------------------------------------ |
| Python      | 3.11+                 | CLI (argparse o click)               |
| Ansible     | 2.15+ (ansible-core)  | Motor de ejecución de roles          |
| Lynis       | 3.x                   | Auditoría pre/post hardening         |
| Debian      | 13 (Trixie)           | SO objetivo de los nodos gestionados |
| Jinja2      | (incluido en Ansible) | Templates de configuración           |

### Dependencias Python permitidas

- `click` o `argparse` (CLI) — preferencia por `click` si se usa
- `subprocess` (invocar ansible-playbook y lynis)
- `json` (stdlib — reportes)
- `pathlib` (stdlib — manejo de paths)
- `datetime` (stdlib — timestamps)

### NO instalar sin preguntar

- Cualquier framework web (Flask, FastAPI, Django)
- ORMs o bases de datos
- Librerías de testing (pytest se puede usar para el CLI, pero preguntar primero)
- Ansible collections adicionales (usar solo `ansible.builtin` y `ansible.posix` si es necesario)

---

## CONVENCIONES DE CÓDIGO

### Python (CLI)

- Tipado con type hints en todas las funciones
- Docstrings en funciones públicas
- Snake_case para funciones y variables
- Manejo de errores explícito (no `except: pass`)
- Cada módulo tiene una responsabilidad clara (ver `ARCHITECTURE.md`)

### Ansible

- Cada task tiene `name:` descriptivo con ID de control CIS
- Tags obligatorios por control: `tags: ['cis_X.Y.Z']`
- Variables en `group_vars/`, nunca hardcoded en tasks
- Handlers para reinicio de servicios (sshd, auditd)
- Condicionales `when:` para manage_firewall y enforcement_level
- Modo idempotente: todos los tasks deben poder ejecutarse N veces sin efectos secundarios
- Usar módulos de Ansible (`ansible.builtin.lineinfile`, `ansible.builtin.template`, `ansible.builtin.copy`, `ansible.builtin.sysctl`) en vez de `shell`/`command` siempre que sea posible

### YAML

- 2 espacios de indentación
- Sin tabs
- Strings sin comillas a menos que contengan caracteres especiales
- Comentarios explicativos en `group_vars/` para cada variable

### HOST pruebas

-El host de prueba tiene la ip 192.168.100.45

## ORDEN DE IMPLEMENTACIÓN SUGERIDO

### Fase 1 — Estructura base (Día 1-2)

1. Crear estructura de directorios completa según `ARCHITECTURE.md`
2. Crear `ansible.cfg` con configuración básica
3. Crear `inventory/hosts.ini` con estructura de grupos (web_server, database_server, generic)
4. Crear `group_vars/all.yml` con variables comunes y defaults
5. Crear `group_vars/web_server.yml` y `group_vars/database_server.yml`
6. Crear CLI base con `main.py` (entry point, argumentos básicos)
7. Crear `DistroAdapter` base + `DebianAdapter` (puede ser minimal)

### Fase 2 — Roles de hardening (Día 3-8)

1. Rol `common` (base) — implementar controles CIS según `CONTROLS_SPEC.md`, sección por sección. El perfil `generic` consiste en ejecutar SOLO este rol.
2. Probar cada control individualmente con `--check` contra VM Debian 13
3. Rol `web_server` — extender `common` con auditd Grupo B
4. Rol `database_server` — `common` con auditd solo Grupo A (Grupo B excluido)
5. Implementar `manage_firewall` flag en los tasks de red
6. Implementar variación `compatibility` vs `hardening` en variables

### Fase 3 — CLI + Lynis + Reportes (Día 9-14)

1. CLI: comando de dry-run (invoca `ansible-playbook --check --diff`)
2. CLI: comando de apply (invoca `ansible-playbook`)
3. CLI: integración Lynis (ejecutar antes/después, parsear `.dat`)
4. CLI: generación de reporte JSON
5. Runner: manejo de errores y output al usuario

### Fase 4 — Integración y pruebas (Día 15-21)

1. Flujo completo: CLI → dry-run → apply → Lynis → reporte
2. Probar con ambos perfiles de servidor
3. Probar con ambos niveles de enforcement
4. Verificar idempotencia (ejecutar 2 veces, segunda vez debe dar todo `ok`)
5. Documentar cualquier control que no sea idempotente y por qué

---

## ROLLBACK

La estrategia de rollback es **snapshots de VM** — esto está fuera del scope del código del framework. El framework NO implementa rollback programático. Esto se documenta explícitamente como:

- Prerrequisito: el usuario debe tomar snapshot antes de ejecutar
- Limitación declarada: el framework está scoped a entornos virtualizados
- La CLI puede imprimir un WARNING al usuario antes de aplicar: "Asegúrese de tener un snapshot de la VM antes de continuar"

---

## NOTAS PARA CLAUDE CODE

- Este es un proyecto de tesis, no un producto. Prioriza **claridad y documentabilidad** sobre elegancia.
- Cada decisión de diseño debe ser explicable en una defensa oral ante un jurado.
- Si un control CIS es complejo de implementar y no está en `CONTROLS_SPEC.md`, NO lo implementes. Pregunta.
- Si encuentras que Ansible no puede hacer algo de forma idempotente con módulos builtin, pregunta antes de usar `shell`/`command`.
- Los comentarios en el código deben explicar el **por qué**, no el **qué** (el `name:` del task ya dice qué hace).

---

## DECISIONES TOMADAS (2026-06-22) — Resolución de ambigüedades

Estas decisiones resuelven conflictos/ambigüedades detectados entre los documentos. Son la fuente de verdad para implementación. (Notas completas: `~/Notes/hardening-framework-decisiones.md`.)

1. **Rol base = `common`** (NO `generic`). El "perfil `generic`" = ejecutar únicamente el rol `common` sin roles adicionales. Justificación: coherencia con el playbook y la estructura de `ARCHITECTURE.md`, y evita la colisión de nombre con `server_type: generic`.
2. **Lynis se ejecuta vía Ansible en el target** (no por SSH directo desde la CLI). Un play/task de Ansible asegura Lynis instalado (`DebianAdapter.get_lynis_install_cmd()`), corre `lynis audit system` y `runner.py` trae el `.dat` con `ansible.builtin.fetch`. Justificación: todo lo que toca el target pasa por la capa de ejecución; soporta multi-host y encaja con `reports/<hostname>_<timestamp>/`.
3. **Estado por control (`changes[]`) vía callback JSON nativo de Ansible.** `runner.py` invoca ansible con `ANSIBLE_STDOUT_CALLBACK=json` (env var por proceso, la terminal del usuario conserva el `yaml` de `ansible.cfg`). El mapeo control↔task usa el `name:`/`tags` con el ID CIS. Esto NO es el "parser de diff personalizado" excluido: se consume salida estructurada nativa.
4. **Control 4.1.9 = watch condicional `if exists`** sobre `/var/log/tallylog`, conservando el ID `cis_4.1.9` y documentando que en Debian 13 el bloqueo de cuentas usa `pam_faillock` (control heredado del benchmark). No se cambia a faillock por cuenta propia (sería salirse del spec).
5. **Fuente de verdad de IDs/valores de controles = `CONTROLS_SPEC.md`.** El ejemplo del reporte en `ARCHITECTURE.md` (que mapea `5.2.10`→MaxAuthTries) es ilustrativo; el valor correcto es `5.2.5`.
6. **CLI con `click`**, subcomandos `dry-run | apply | audit | report` y flags `--server-type` / `--enforcement-level`.
7. **SO objetivo = Debian 13 (Trixie)**, benchmark de referencia **CIS Debian Linux 13 v1.0.0** (PDF en la raíz del repo). v1.0.0 reestructura la numeración respecto a Debian 12; `CONTROLS_SPEC.md` usa los IDs de v1.0.0 e incluye una tabla de mapeo 12→13 para la tesis. Decisiones de la migración (todas confirmadas): se eliminan controles inexistentes en v1.0.0 (`Protocol 2`, `openbsd-inetd`); "deshabilitar IPv6" pasa a ser **extensión del framework** (`framework_disable_ipv6`, fuera de CIS); se mantienen los controles ahora *Manual* (pwquality complexity, PASS_MIN_DAYS); filesystems usan `install <fs> /bin/false`; el set de ~25 controles se conserva (solo remapeado, sin expandir).
8. **Alcance = Level 1 completo + Level 2 selectos.** v1.0.0 clasifica TODO auditd (6.2.x) como Level 2. Como la auditoría por perfil de servidor es el diferenciador del framework, se incluyen los controles auditd necesarios (L2), documentados como tales. Otros L2 incluidos por pertenecer a su familia: `1.1.1.7` (squashfs), `1.1.1.8` (udf), `5.4.1.2` (PASS_MIN_DAYS). Cada L2 va marcado `(L2)` en `CONTROLS_SPEC.md`. Las reglas auditd usan la sintaxis por syscall de v1.0.0 (watches `-w` deprecados) en `/etc/audit/rules.d/*.rules`.
