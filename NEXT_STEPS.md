# NEXT_STEPS.md — Pasos a seguir y validaciones restantes

> Última actualización: 2026-06-29
> Estado: las 7 secciones APLICADAS de verdad en generic/compatibility (sin failed),
> idempotencia verificada, Lynis 64→68, login SSH verificado tras access y firewall.
> Ver `IMPLEMENT.md`, `TESIS.md` y los artefactos en `reports/`.

---

## ★ PRÓXIMA SESIÓN (PRIORIDAD 1) — Probar el nivel `hardening` tras RESTAURAR el host

Decisión del usuario (2026-06-29): la siguiente prueba es **aplicar en nivel `hardening`**,
pero PRIMERO **restaurar el host a su configuración anterior** (volver al estado pre-hardening)
para medir un "antes/después" limpio en el nivel estricto.

**Pasos en orden:**
1. **Restaurar el host** desde el backup rsync del USB (`/mnt/usb/debian-backup`, en
   `/dev/sdb1` del propio host). Recordar las limitaciones (es copia de archivos, no snapshot):
   ```bash
   # En el host, con cuidado: --delete borra lo que no esté en el backup.
   sudo rsync -aAXv --delete /mnt/usb/debian-backup/etc/ /etc/
   sudo systemctl daemon-reload
   ```
   - OJO: esto NO desinstala paquetes añadidos (ufw, lynis). Para un "antes" 100% limpio,
     además: `sudo ufw disable` (y opcionalmente `sudo apt purge ufw lynis`), borrar
     `/etc/sysctl.d/60-cis-hardening.conf`, `/etc/modprobe.d/cis-disabled-filesystems.conf`,
     `/etc/audit/rules.d/50-cis-hardening.rules`, `/etc/ssh/sshd_config.d/60-cis-hardening.conf`
     y recargar (`sysctl --system`, `augenrules --load`, `systemctl reload ssh`).
   - VALORAR tomar un snapshot real de la VM en el hipervisor antes, si está disponible
     (rollback atómico y booteable, superior al rsync).
   - Reboot recomendado tras restaurar para asentar sysctl/módulos.
2. **Lynis baseline** (debería volver a ~64): `audit` o playbook a `reports/`.
3. **Apply en hardening**, sección por sección con el mismo patrón (dry-run→guardar→apply→
   idempotencia→verificar), CON 2ª sesión SSH de respaldo en access/firewall:
   ```bash
   ... -e enforcement_level=hardening ...
   ```
   - DIFERENCIAS clave de hardening vs compatibility a vigilar:
     * IPv6 se DESHABILITA (framework_disable_ipv6=1). Nuestra conexión es IPv4 => sin lockout,
       pero confirmar que nada dependa de IPv6.
     * SSH/login.defs/pwquality con umbrales más estrictos (revisar el diff antes de aplicar).
4. **Lynis post-hardening** y comparativa (se espera delta > +4).
5. Documentar el antes/después de ambos niveles en `TESIS.md` (diferenciador de enforcement).

---

## 0. Antes de retomar
- Activar el venv: `source .venv/bin/activate`.
- Confirmar conexión: `ssh -i ~/.ssh/id_ed25519 hydra@192.168.100.45 'echo ok'`.
- Estado actual del host: hardening en **compatibility** YA aplicado (7 secciones). Si se va a
  probar hardening, primero restaurar (ver sección ★ arriba).

---

## 1. PRIORITARIO — Probar el flujo real (requiere tocar el host)

### 1.1 Tomar snapshot de la VM (manual, fuera del framework)
Es la estrategia de rollback declarada. Hacerlo ANTES de cualquier `apply`.

### 1.2 Probar Lynis en vivo (instala lynis = un cambio)  ✅ HECHO (2026-06-28)
- El código está hecho (`ansible/playbooks/lynis.yml`, `cli/runner.run_lynis`).
- ~~Lynis NO está instalado en el host~~ → YA instalado por el playbook (apt).
- Validado: `HF_BECOME_PASS=<pwd> python -m cli.main audit --server-type generic` → OK.
- **Baseline pre-hardening capturado** en `reports/lynis-baseline_20260628_233327/`:
  Lynis 3.1.4, Debian 13 trixie, **hardening_index=64**, warnings=1 (PKGS-7392), suggestions=48.
- Este es el "antes"; el `apply` debe subir el index y eliminar sugerencias cubiertas
  (login.defs hashing rounds, pwquality/pam, password aging, sysctl/auditd).

### 1.3 Primer `apply` real
- ✅ HECHO para `filesystem` (2026-06-29): apply changed=1, idempotencia 2ª corrida changed=0,
  archivo `/etc/modprobe.d/cis-disabled-filesystems.conf` creado (root:root 644), los 7 fs
  bloqueados (modprobe => install /bin/false). Verificación en
  `reports/apply-filesystem-VERIFICACION_20260629_000446.txt`.
- ✅ HECHO para `network` (2026-06-29): apply changed=2, idempotencia changed=0, 13 sysctl IPv4
  en vivo, IPv6 disable=0 por diseño (nivel compatibility). Verif:
  `reports/apply-network-VERIFICACION_20260629_002624.txt`.
- **DECISIÓN (2026-06-29): el apply real del MVP se hace en nivel `compatibility`.** Por eso
  filesystem/network NO se reaplican. (En hardening cambiarían IPv6, SSH, password aging.)
- ✅ HECHO para `maintenance` (2026-06-29): el host YA cumplía (changed=0), permisos
  passwd/group 644, shadow/gshadow 640 root:shadow, sin UIDs duplicados. Verif:
  `reports/apply-maintenance-VERIFICACION_*.txt`.
- ✅ HECHO para `logging` (2026-06-29): apply changed=2, idempotencia changed=0 (handler
  notify-gated, NO recarga si no cambia), 21 reglas Grupo A activas en kernel (auditctl -l),
  Grupo B ausente. Verif: `reports/apply-logging-VERIFICACION_*.txt`.
- ✅ HECHO para `services` (2026-06-29): host ya cumplía (changed=0), ninguno de los 5
  paquetes (xinetd/nis/rsh-client/talk/telnet) instalado. Verif:
  `reports/apply-services-VERIFICACION_*.txt`.
- ✅ HECHO para `access` (2026-06-29): apply changed=6, idempotencia changed=0, sshd -t OK,
  LOGIN verificado con conexión SSH nueva (hydra por clave). Drop-in no toca
  PasswordAuth/PubkeyAuth/Port → sin riesgo de lockout. Verif:
  `reports/apply-access-VERIFICACION_*.txt`.
- ✅ HECHO para `firewall` (2026-06-29): apply changed=7, LOGIN verificado con firewall
  activo (22/tcp ALLOW IN), ufw active+enabled, deny incoming. Se encontró y CORRIGIÓ un bug
  de idempotencia en 4.1.5 (guarda no reconocía 'disabled (routed)' con ip_forward=0); tras el
  fix la 3ª corrida da changed=0. Verif: `reports/apply-firewall-VERIFICACION_*.txt`.
- ✅✅ TODAS LAS 7 SECCIONES APLICADAS Y VERIFICADAS (compatibility/generic), sin un solo failed.
- Empezar por una sección de bajo riesgo para ganar confianza, p.ej. filesystems:
  ```bash
  cd ansible
  ansible-playbook playbooks/harden.yml -e server_type=generic \
    -e ansible_become_password=<pwd> --tags filesystem
  ```
- **CUIDADO con SSH (sección access) y firewall**: aunque hay protecciones (`sshd -t` antes de
  reload; permitir 22/tcp antes de `ufw enable`), hacerlo con snapshot y, si es posible, con
  una segunda sesión SSH abierta de respaldo.
- Flujo completo vía CLI (Lynis pre → harden → Lynis post → reporte con scores):
  ```bash
  HF_BECOME_PASS=<pwd> python -m cli.main apply --server-type generic --enforcement-level hardening
  ```
- Confirmar en `reports/<host>_<ts>/report.json` que `lynis.score_before/after` se rellenan.

### 1.4 Verificar IDEMPOTENCIA (requisito del MVP)
- Ejecutar `apply` una 2ª vez: todo debe quedar en `ok` (changed=0), salvo lo no idempotente.
- Documentar cualquier control no idempotente y por qué.
  - VERIFICADO 2026-06-29: el handler `augenrules --load` SÍ es idempotente en la práctica
    porque está atado al `notify` del template de reglas: si el archivo no cambia, el handler
    no se dispara (2ª corrida de logging = changed=0). Solo recarga cuando las reglas cambian.
  - Pendiente confirmar el comportamiento de `ufw --force enable` cuando se aplique firewall.

---

## 2. Validaciones de perfil pendientes
- Probar el perfil **web_server** de verdad: mover el host al grupo `[web_server]` del
  inventory (o añadir un 2º host) y confirmar que auditd incluye el **Grupo B**.
- Probar **database_server**: confirmar que auditd NO incluye el Grupo B.
  (La lógica ya se validó forzando el flag; falta probarla vía el grupo real del inventory.)

---

## 3. Mejoras/pulido (deuda técnica conocida)
- **Reporte JSON:**
  - El motivo de skip de firewall sale genérico ("Conditional result was False"). Si se quiere
    el texto "manage_firewall is false", añadir skip reasons explícitos.
  - Granularidad: los tasks de loop/template reportan un `control_id` por task
    (p.ej. `CIS-1.1.1.x`), no uno por subcontrol. Evaluar si el jurado requiere mayor detalle.
- **validate_target() (cli/adapters/debian.py):** está como `NotImplementedError`. Implementar
  la verificación real contra el remoto (existe `/etc/debian_version` y versión 13.x) en el
  arranque de la CLI (era "Fase 3").
- **README.md:** no existe aún; está en la estructura de ARCHITECTURE.md. Escribir guía de uso
  (instalación, inventory, comandos, ejemplo de reporte).
- **Manejo de errores en runner:** si `ansible-playbook` devuelve rc!=0 con fallos reales,
  revisar que el reporte/salida al usuario sea claro (hoy se parsea el JSON igualmente).

---

## 4. Pruebas/QA sugeridas (si se aprueba añadir pytest)
- `pytest` para `report_parser.py` (parse_ansible, parse_lynis_dat, build_report) con fixtures
  de salida JSON y un `.dat` de ejemplo. NOTA: añadir pytest requiere preguntar (regla del
  proyecto sobre dependencias).

---

## 5. Fuera de alcance del MVP (NO hacer salvo que se pida)
Rocky/RHEL, Molecule/Testinfra, CI/CD, OpenSCAP, perfil "balanced", reporte HTML,
detección de drift, multi-distro real, GUI/web, base de datos, auth en la CLI, rollback
programático. (Ver "Exclusiones explícitas" en CLAUDE_CODE_INSTRUCTIONS.md.)

---

## 6. Checklist rápido para cerrar el MVP
- [x] Backup (rsync a USB) verificado íntegro. (2026-06-29)
- [x] `apply` real de las 7 secciones en generic/compatibility, sin failed. (2026-06-29)
- [x] Lynis pre/post con scores reales (64 -> 68). Comparativa en reports/LYNIS-COMPARATIVA_*.
- [x] Idempotencia verificada (2ª corrida = ok) en todas las secciones; bug 4.1.5 corregido.
- [x] Firewall real con `manage_firewall=true` aplicado y login verificado (sin lockout).
- [ ] (Opcional) `apply` en nivel `hardening` y/o medición tras reboot (delta Lynis mayor).
- [ ] Perfiles web_server / database_server probados vía inventory real.
- [ ] `validate_target()` implementado.
- [ ] README.md de uso.
