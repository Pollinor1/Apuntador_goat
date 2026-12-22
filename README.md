# Apuntador

Aparato de bolsillo con 4 botones para apuntar entrenos sin el móvil. Raspberry Pi Zero W, pantalla de tinta electrónica y batería. Guarda todo en la tarjeta SD y lo sincroniza con Google Sheets cuando tú quieras.

![El apuntador montado en su carcasa](docs/img/aparato_frente.jpg)

## Qué hace

- **Entrenar:** eliges sesión y ejercicio y apuntas kg, reps y RIR. Te enseña lo que hiciste la última vez y cuenta el descanso.
- **Máquinas Prime:** calcula qué discos van en cada pin.
- **Diario y revisión semanal:** peso, pasos, cardio, agua y sensaciones.
- **Métricas:** peso, volumen semanal y fuerza por ejercicio.
- **Funciona sin internet.** El WiFi solo se enciende al sincronizar.

## Cómo es

Carcasa impresa en 3D en dos piezas, con los cuatro botones en el lateral, dos a cada lado, y la batería dentro.

![Vista lateral con los cuatro botones](docs/img/aparato_botones.jpg)

![Pantallas del aparato](docs/img/pantallas.png)

*Pantallas del simulador, con datos de ejemplo.*

## Tutoriales

1. [Instalar desde cero](docs/INSTALAR.md)
2. [Cablear los botones](docs/CABLEADO.md)
3. [Usarlo cada día](docs/USAR.md)
4. [Si algo falla](docs/PROBLEMAS.md)

## Cómo se conecta

```
Raspberry  ──WiFi o USB──►  Apps Script  ──►  Hoja de entrenos + hoja de seguimiento
```

## Carpetas

| Carpeta | Qué hay |
|---|---|
| `device/` | Programa del aparato (Python) |
| `apps_script/` | Puente con Google Sheets |
| `install/` | Instalador y servicios |
| `pc/` | Sincronizar por cable USB |
| `tests/` | Pruebas: `bash tests/run_all.sh` |

## Tus datos no van aquí

La URL y la clave viven en `device/config.json`, solo en tu aparato. `.gitignore` impide subirlo, junto con las bases de datos. Este repositorio trae únicamente ejemplos.

La librería de la pantalla (`device/vendor/`) es de Waveshare. Las fuentes DejaVu y Liberation llevan su licencia en `device/fonts/`.

## Licencia

[PolyForm Noncommercial 1.0.0](LICENSE.md): puedes usarlo, modificarlo y compartirlo sin fines comerciales si mantienes el aviso de autor. Las piezas de terceros conservan su propia licencia.
