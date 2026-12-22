# Usarlo cada día

![Pantallas](img/pantallas.png)

| Botón | Corto | Largo |
|---|---|---|
| ▲ ▼ | Subir o bajar | Moverse rápido |
| OK | Aceptar, siguiente campo | Guardar ya |
| ATRÁS | Volver | Salir |

## Al encender

- **APUNTAR:** apaga WiFi y Bluetooth para gastar menos. Todo se guarda en la SD.
- **SINCRONIZAR:** enciende el WiFi, sube lo pendiente y baja el plan.
- **APAGAR:** espera a que se apague la luz antes de cortar la batería.

## Entrenar

1. **APUNTAR → Entrenar** y confirma la fecha.
2. Elige sesión. Ya viene marcada la siguiente.
3. Elige ejercicio y pon kg, reps y RIR. OK pasa de uno a otro.
4. Descansa. Cualquier botón corta el descanso.
5. **Terminar sesión** enseña el resumen.

En las máquinas Prime salen los kg y los discos de cada pin.

## Diario y revisión semanal

Responde a las preguntas y guarda al final. La revisión calcula las medias sola y prepara el texto del reporte.

## Sincronizar

- **Por WiFi:** menú de inicio → **SINCRONIZAR**. Ha terminado cuando pone `OK · subidos N`. Hazlo al menos una vez por semana para bajar las series y el RIR nuevos.
- **Por USB:** instala Python y `pip install pyserial` en el PC. Crea `pc/pc_config.json` con `{ "url": "TU-URL-/exec" }` y ejecuta `python pc_sync.py --watch`.
