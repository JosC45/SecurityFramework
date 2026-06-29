# TESIS.md — Documento maestro de la tesis

> **Documento incremental.** Aquí se acumulan, sesión a sesión, las indicaciones, decisiones,
> evidencias y detalles relevantes para la defensa de la tesis. No se borra; se agrega.
>
> Última actualización: 2026-06-29

---

## 1. Identificación del proyecto

- **Título de trabajo:** Framework de automatización de hardening basado en CIS Benchmarks
  para servidores Debian.
- **Tipo:** MVP / prototipo de tesis de pregrado (Ingeniería de Sistemas).
- **Naturaleza:** prototipo defendible ante jurado (no producto comercial).
- **Prioridad de diseño:** claridad y defensibilidad por encima de elegancia o features.

---

## 2. Problema y propuesta

El hardening manual de servidores según CIS es tedioso, propenso a error y difícil de
reproducir/auditar. La propuesta es un **framework que automatiza la aplicación y verificación
de controles CIS** sobre Debian, abstrayendo la complejidad de Ansible tras una CLI sencilla.

### Diferenciadores (lo que se defiende como aporte)
1. **Perfiles por tipo de servidor** (`generic`, `web_server`, `database_server`) que ajustan
   los controles aplicados (p. ej. el conjunto de reglas auditd de alto volumen).
2. **Niveles de enforcement** (`compatibility` vs `hardening`): permite endurecer de forma
   gradual sin romper compatibilidad, eligiendo entre valores relajados y estrictos.
3. **CLI en Python que abstrae Ansible**: el operador no necesita saber Ansible; ejecuta
   `dry-run`, `apply`, `audit`, `report` y obtiene un reporte estructurado por control.
4. **Verificación medible** con Lynis (índice de hardening antes/después).

---

## 3. Arquitectura (3 capas)

```
CLI Python (click, en cli/)        ← capa de presentación/orquestación
        ↓ subprocess
Roles Ansible (ansible/)           ← capa de ejecución (idempotente)
        ↓ SSH
Nodos remotos (Debian 13)          ← objetivo
```

- **cli/**: `main.py` (subcomandos), `runner.py` (invoca ansible-playbook/Lynis por subprocess,
  callback JSON), `report_parser.py` (parsea salida → reporte JSON por control),
  `adapters/debian.py`.
- **ansible/**: rol `common` (las 7 secciones de control), roles de perfil
  (`web_server`/`database_server`), playbooks `harden.yml` y `lynis.yml`, `group_vars`.
- **Credenciales:** acceso por clave SSH; el password de sudo (become) se pasa de forma
  efímera (env `HF_BECOME_PASS` o prompt), nunca se persiste.

---

## 4. Alcance y marco de referencia

- **SO objetivo:** Debian 13 (Trixie).
- **Benchmark:** CIS Debian Linux 13 Benchmark **v1.0.0** (PDF en la raíz del repo).
- **Alcance de controles:** **Level 1 completo + Level 2 selectos.** Todo auditd (6.2.3.x) es
  L2 y se incluye por ser el diferenciador; otros L2 incluidos: squashfs (1.1.1.7),
  udf (1.1.1.8), PASS_MIN_DAYS (5.4.1.2).
- **Las 7 secciones de control implementadas:**
  1. Filesystems (1.1.1.x) — deshabilitar módulos de FS no usados.
  2. Services (2.1.20, 2.2.x) — purgar servicios/clientes inseguros.
  3. Network (3.3.1.x) — sysctl de red + extensión de framework (IPv6).
  4. Logging/auditd (6.2.3.x, L2) — reglas de auditoría por syscall.
  5. Access (5.1.x SSH, 5.3.3.2.x pwquality, 5.4.1.x login.defs).
  6. Maintenance (7.1.x permisos, 7.2.5 UIDs duplicados).
  7. Firewall (4.1.x) — ufw, opcional vía `manage_firewall`.

### Exclusiones explícitas (fuera de alcance del MVP)
Rocky/RHEL y multi-distro real, Molecule/Testinfra, CI/CD, OpenSCAP, perfil "balanced",
reporte HTML, detección de drift, GUI/web, base de datos, autenticación en la CLI, rollback
programático. (Lynis sugiere además fail2ban, password de GRUB, antimalware, USB guard,
libpam-tmpdir, needrestart — todo fuera de alcance declarado.)

---

## 5. Validación empírica (evidencia para el jurado)

### 5.1 Entorno de prueba
- Host: VM Debian **13.5 (Trixie)**, IP `192.168.100.45`, usuario `hydra` (sudo), acceso por
  clave SSH.
- Respaldo: copia `rsync` del sistema raíz a un USB real (`/dev/sdb1`), verificada íntegra
  (conteos de archivos y `md5sum` idénticos al sistema vivo). Limitación documentada: es copia
  a nivel de archivos, no snapshot booteable.

### 5.2 Metodología de aplicación (patrón por sección)
Para cada sección se siguió un flujo controlado y reproducible:
1. `--check --diff` (simulación) → se guarda el artefacto.
2. Revisión del diff y análisis de riesgo (en especial lockout SSH).
3. `apply` real → se guarda el artefacto.
4. **2ª corrida** para verificar **idempotencia** (`changed=0`).
5. Verificación independiente en el host (estado efectivo, no solo "Ansible dijo OK").

Todos los artefactos quedan en `reports/` (dry-run, apply, idempotencia, verificación).

### 5.3 Resultado del primer ciclo completo (nivel `compatibility`, perfil `generic`) — 2026-06-29
- **Las 7 secciones aplicadas, `failed=0`** en todas.
- **Idempotencia** verificada en todas (2ª corrida `changed=0`).
- **SSH sin lockout**: login verificado con conexión nueva tras `access` y tras `firewall`.
- **Firewall ufw**: de inexistente → activo (deny incoming, allow outgoing, 22/tcp permitido).
- **auditd**: de 0 reglas → 21 reglas (Grupo A) activas en kernel.

### 5.4 Medición con Lynis (antes/después)
| Métrica | Antes (baseline) | Después | Δ |
|---|---|---|---|
| hardening_index | 64 | 68 | +4 |
| warnings | 1 | 1 | 0 |
| suggestions | 48 | 46 | −2 |

- **Sugerencias resueltas por el hardening (dentro de alcance):** `ACCT-9630` (auditd con
  ruleset vacío → resuelto por la sección logging) y `AUTH-9286` (password aging → resuelto por
  access).
- **Interpretación honesta del delta modesto (defendible):**
  1. Se aplicó nivel `compatibility` (relajado por diseño); `hardening` daría más.
  2. Lynis evalúa una superficie mucho mayor que el alcance del MVP; las sugerencias restantes
     son ítems fuera de alcance declarado.
  3. Algunos controles (módulos deshabilitados, ciertos sysctl) terminan de asentarse tras
     reboot.
- **Conclusión para defensa:** el valor no está en el número absoluto del índice, sino en la
  automatización reproducible, idempotente y verificable de controles CIS concretos.
- Artefacto: `reports/LYNIS-COMPARATIVA_*.txt`.

---

## 6. Hallazgos técnicos relevantes (demuestran rigor de validación)

- **Bug de idempotencia encontrado y corregido (firewall 4.1.5):** la guarda de "deny routed"
  buscaba la cadena `deny (routed)` en `ufw status verbose`, pero ufw muestra
  `disabled (routed)` cuando `net.ipv4.ip_forward=0` (que fija la propia sección network),
  aunque `DEFAULT_FORWARD_POLICY="DROP"` esté correctamente puesto. Resultado: la tarea se
  reejecutaba en cada corrida. **Fix:** la guarda ahora reconoce ambos estados como conformes.
  Validado: 3ª corrida `changed=0`. → *Evidencia de que la verificación de idempotencia detecta
  defectos reales, no es decorativa.*
- **auditd con reglas por syscall** (v1.0.0 deprecó los watches `-w`); carga con
  `augenrules --load` mediante handler atado a `notify` (idempotente: no recarga si el archivo
  de reglas no cambia).
- **SSH endurecido por drop-in** (`/etc/ssh/sshd_config.d/`), con validación `sshd -t` antes de
  recargar y `reload` (SIGHUP) que no corta sesiones → estrategia anti-lockout.
- **Firewall con orden anti-lockout**: se permite `22/tcp` ANTES de `ufw --force enable`; además
  ufw permite conexiones `ESTABLISHED,RELATED`, por lo que la sesión activa nunca se corta.

---

## 7. Decisiones de diseño registradas
(Detalle completo en `CLAUDE_CODE_INSTRUCTIONS.md → "DECISIONES TOMADAS"` y en `IMPLEMENT.md`.)
Resumen: rol base `common`; Debian 13 + CIS v1.0.0; alcance L1 + L2 selectos; Lynis vía Ansible;
estado por control vía callback `ansible.posix.json`; CLI con `click`; firewall con comandos
`ufw` (sin community.general); IPv6 como extensión propia fuera de CIS.
**Decisión 2026-06-29:** el primer ciclo de apply real se hizo en nivel `compatibility`; el
siguiente se hará en `hardening` tras restaurar el host (ver `NEXT_STEPS.md`).

---

## 8. Pendiente para cerrar la tesis (se irá tachando)
- [ ] Ciclo de apply real en nivel **`hardening`** (tras restaurar el host) + comparativa Lynis.
- [ ] Validar perfiles **web_server / database_server** vía inventory real (Grupo B de auditd).
- [ ] Implementar `validate_target()` (verificación de SO Debian 13 al inicio de la CLI).
- [ ] **README.md** (guía de uso: instalación, inventory, comandos, ejemplo de reporte).
- [ ] Redacción formal: marco teórico (CIS, hardening, Ansible), metodología, resultados,
      conclusiones; capturas/artefactos de `reports/` como anexos.

---

## 9. Bitácora de sesiones (resumen)
- **2026-06-22:** Implementación de las 7 secciones + CLI (Fases 1–3). Migración a Debian 13 /
  CIS v1.0.0. Todo validado con `--check` (nada aplicado aún).
- **2026-06-29:** Verificación del backup. Primer ciclo de **apply real completo** en
  generic/compatibility (7 secciones, sin failed), idempotencia verificada, bug de firewall
  4.1.5 corregido, Lynis 64→68 con comparativa. Login SSH verificado sin lockout.
