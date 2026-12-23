<p align="center">
  <img src="docs/img/portada.webp" width="100%" alt="Apuntador: registrador de entrenos con Raspberry Pi Zero W y pantalla e-ink">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Raspberry_Pi-Zero_W-1E7A62?style=flat-square&labelColor=111111&logo=raspberrypi&logoColor=white" alt="Raspberry Pi Zero W">
  <img src="https://img.shields.io/badge/Pantalla-tinta_electrónica-1E7A62?style=flat-square&labelColor=111111" alt="Pantalla de tinta electrónica">
  <img src="https://img.shields.io/badge/Python-3-1E7A62?style=flat-square&labelColor=111111&logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/licencia-no_comercial-1E7A62?style=flat-square&labelColor=111111" alt="Licencia no comercial">
</p>

<p align="center">
  <a href="docs/INSTALAR.md"><b>Instalar</b></a> &nbsp;&nbsp;│&nbsp;&nbsp;
  <a href="docs/CABLEADO.md"><b>Cablear</b></a> &nbsp;&nbsp;│&nbsp;&nbsp;
  <a href="docs/USAR.md"><b>Usar</b></a> &nbsp;&nbsp;│&nbsp;&nbsp;
  <a href="docs/PROBLEMAS.md"><b>Si algo falla</b></a>
</p>

**Registrador de entrenos autónomo con Raspberry Pi Zero W y pantalla de tinta electrónica.** Guarda cada serie en SQLite dentro de la tarjeta SD y sincroniza con Google Sheets por WiFi o por USB. Lo hice para apuntar entre series sin sacar el móvil.

<br>

<img src="docs/img/barra.png" width="100%" alt="">

## <img src="docs/img/n1.png" width="26" align="top" alt=""> Hardware

<img src="docs/img/aparato_botones.webp" align="right" width="42%" alt="Vista lateral con los cuatro botones">

| Pieza | Modelo | Conexión |
|:--|:--|:--|
| **Placa** | Raspberry Pi Zero W | |
| **Pantalla** | Waveshare 2.13" V4 | SPI |
| **Batería** | UPS Lite V1.3 (CW2015) | I²C `0x62` |
| **Botones** | 4 pulsadores a GND | GPIO |
| **Carcasa** | Impresa en 3D, 2 piezas | |

Los botones usan la resistencia interna de la Raspberry, así que **no llevan resistencias externas**.

<br clear="all">

| Botón | GPIO | Pin | Pulsación corta | Pulsación larga |
|:--|:-:|:-:|:--|:--|
| <kbd>▲</kbd> | 27 | 13 | Subir | Avance rápido |
| <kbd>▼</kbd> | 22 | 15 | Bajar | Avance rápido |
| <kbd>OK</kbd> | 13 | 33 | Aceptar | Guardar ya |
| <kbd>ATRÁS</kbd> | 19 | 35 | Volver | Salir |

Esquema completo en **[CABLEADO.md](docs/CABLEADO.md)**.

<br>

<img src="docs/img/barra.png" width="100%" alt="">

## <img src="docs/img/n2.png" width="26" align="top" alt=""> Interfaz

<img src="docs/img/pantalla_serie.png" align="right" width="42%" alt="Pantalla de una serie con kilos, repeticiones y RIR">

- **Refresco parcial** en cada pulsación y uno completo cada 10, para limpiar restos de imagen.
- **Antirrebote** de 40 ms por botón.
- **Reposo** de la pantalla a los 2 minutos sin uso.
- **Python 3** con Pillow y gpiozero, sin entorno gráfico.

<br clear="all">

<p align="center">
  <img src="docs/img/pantalla_descanso.png" width="32%" alt="Descanso entre series">
  <img src="docs/img/pantalla_diario.png" width="32%" alt="Diario: pasos del día">
  <img src="docs/img/pantalla_peso.png" width="32%" alt="Gráfica del peso corporal">
</p>

<p align="center"><b>Descanso</b> &nbsp;│&nbsp; <b>Diario</b> &nbsp;│&nbsp; <b>Métricas</b></p>

<br>

<img src="docs/img/barra.png" width="100%" alt="">

## <img src="docs/img/n3.png" width="26" align="top" alt=""> Sincronización

<p align="center">
  <img src="docs/img/flujo.png" width="100%" alt="El apuntador se comunica con Apps Script, y este con Google Sheets">
</p>

Todo va por `POST` con JSON a una aplicación web de Apps Script, siempre con la clave en `k`:

| Acción | Qué hace |
|:--|:--|
| `ping` | Comprueba la conexión y la clave |
| `push` | Sube lo pendiente |
| `pull` | Baja plan, historial, diario y semanas |

```json
{ "k": "TU_CLAVE", "action": "push",
  "items": [{ "id": 1, "type": "ex", "date": "2026-12-23", "sesion": "TIRONES", "ejercicio": "Remo bajo",
              "series": [{ "serie": 1, "peso": 60, "reps": 10, "rir": 1 }] }] }
```

- **Idempotente:** repetir un `push` reescribe las mismas filas, no las duplica.
- **Tolerante a cortes:** lo pendiente espera en la tabla `outbox` hasta que la hoja lo confirma.
- **Sin WiFi:** por USB aparece como puerto serie (`g_serial`) y el PC hace de puente con `pc/pc_sync.py`.

> [!TIP]
> Al entrar en **APUNTAR**, `rfkill` apaga el WiFi para alargar la batería, y solo vuelve al sincronizar. El Bluetooth está siempre apagado.

<br>

<img src="docs/img/barra.png" width="100%" alt="">

## <img src="docs/img/n4.png" width="26" align="top" alt=""> Datos

Una base SQLite en la tarjeta SD:

| Tabla | Contenido |
|:--|:--|
| `sets` | Series: fecha, ejercicio, kg, reps y RIR |
| `log` | Copia de cada serie con su hora. **Nunca se borra** |
| `daily`, `weekly` | Diario y revisión semanal |
| `plan` | Plan descargado de la hoja |
| `outbox` | Cambios pendientes de subir |

<br>

<img src="docs/img/barra.png" width="100%" alt="">

## <img src="docs/img/n5.png" width="26" align="top" alt=""> Reparto en máquinas Prime

Son máquinas de discos con tres pines, cada uno con un perfil de resistencia distinto. El programa reparte el peso entre el centro y arriba, en pasos de 2,5 kg:

| Serie | Pin 1 · centro | Pin 3 · arriba |
|:-:|:-:|:-:|
| **1** | 75 % | 25 % |
| **2** | 50 % | 50 % |
| **3 y siguientes** | 25 % | 75 % |

Cada ejercicio puede tener su propio reparto en `SPLITS`, dentro de `device/prime.py`.

<br>

<img src="docs/img/barra.png" width="100%" alt="">

## <img src="docs/img/n6.png" width="26" align="top" alt=""> Instalación

> [!TIP]
> **Incluye la hoja lista para usar:** [Plantilla_Apuntador.xlsx](plantilla/Plantilla_Apuntador.xlsx). Súbela a tu Google Drive, conviértela en hoja de Google y rellena tu plan. Pasos en **[INSTALAR.md](docs/INSTALAR.md)**.

En una Raspberry Pi OS con SSH activado:

```bash
sudo apt install -y git
git clone https://github.com/Pollinor1/Apuntador_goat.git ~/apuntador
cd ~/apuntador
sudo bash install/install.sh
nano device/config.json      # URL del Apps Script, clave y modelo de pantalla
sudo reboot
```

El instalador activa SPI, I²C y el puerto serie por USB, y crea los servicios de `systemd`. La guía completa está en **[INSTALAR.md](docs/INSTALAR.md)**.

> [!IMPORTANT]
> La URL y la clave van **solo** en `device/config.json`. `.gitignore` impide que se suban aquí.

<details>
<summary><b>Estructura del código y pruebas</b></summary>

| Ruta | Contenido |
|:--|:--|
| `device/app.py`, `screens.py`, `ui.py` | Bucle principal, pantallas y dibujo |
| `device/db.py`, `stats.py` | SQLite y métricas |
| `device/sync.py`, `usblink.py`, `radio.py` | Sincronización, USB y WiFi |
| `device/prime.py` | Reparto de discos |
| `apps_script/Code.gs` | Puente con Google Sheets |
| `plantilla/` | Hoja de ejemplo para Google Sheets |
| `pc/pc_sync.py` | Puente por USB en el PC |

Las pruebas corren sin hardware, con hojas, pantalla y botones simulados. Necesitan Node y Python con `pyserial` y `gpiozero`:

```bash
bash tests/run_all.sh
```

</details>

---

**Versión para consola:** [Apuntador 3DS](https://github.com/Pollinor1/Apuntador_3ds_goat). Las capturas son del simulador, con datos de ejemplo.

**Licencia:** [PolyForm Noncommercial 1.0.0](LICENSE.md). Puedes usarlo, modificarlo y compartirlo sin fines comerciales si mantienes el aviso de autor. La librería de la pantalla es de Waveshare, y las fuentes DejaVu y Liberation llevan su licencia en `device/fonts/`.
