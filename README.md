<p align="center">
  <img src="docs/img/portada.webp" width="100%" alt="Apuntador. Entrena, pulsa, listo: el cuaderno de entrenos que no es un móvil">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Raspberry_Pi-Zero_W-1E7A62?style=flat-square&labelColor=111111&logo=raspberrypi&logoColor=white" alt="Raspberry Pi Zero W">
  <img src="https://img.shields.io/badge/Pantalla-tinta_electrónica-1E7A62?style=flat-square&labelColor=111111" alt="Pantalla de tinta electrónica">
  <img src="https://img.shields.io/badge/Python-3-1E7A62?style=flat-square&labelColor=111111&logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/licencia-no_comercial-1E7A62?style=flat-square&labelColor=111111" alt="Licencia no comercial">
</p>

<p align="center">
  <a href="docs/INSTALAR.md"><b>Instalar</b></a> ·
  <a href="docs/CABLEADO.md"><b>Cablear</b></a> ·
  <a href="docs/USAR.md"><b>Usar</b></a> ·
  <a href="docs/PROBLEMAS.md"><b>Si algo falla</b></a>
</p>

Quería apuntar mis entrenos sin sacar el móvil entre series. Así que monté un aparato que solo hace eso: eliges el ejercicio, pones kilos y repeticiones, y descansas.

### Cuatro botones y listo

<img src="docs/img/aparato_botones.webp" align="right" width="46%" alt="Vista lateral con los cuatro botones">

Están en el lateral: **subir, bajar, aceptar y atrás**. Si dejas uno pulsado, los números corren.

Todo se guarda en la tarjeta SD al momento, así que no depende del WiFi ni de tener cobertura en el gimnasio.

La carcasa está impresa en 3D en dos piezas, con la batería dentro. Cabe en la mano.

<br clear="all">

### Te dice qué toca

<img src="docs/img/pantalla_serie.png" align="left" width="46%" alt="Pantalla de una serie con kilos, repeticiones y RIR">

Abre la sesión siguiente y te da la orden directa: cuántas series, cuántas repeticiones y dónde parar.

En las máquinas **Prime** reparte el peso entre los pines y te dice qué discos poner en cada uno.

La tinta electrónica se lee bien con luz fuerte y casi no gasta.

<br clear="all">

### Y lleva la cuenta

<p align="center">
  <img src="docs/img/pantalla_descanso.png" width="32%" alt="Descanso entre series">
  <img src="docs/img/pantalla_diario.png" width="32%" alt="Diario: pasos del día">
  <img src="docs/img/pantalla_peso.png" width="32%" alt="Gráfica del peso corporal">
</p>

<p align="center"><em>Descanso, diario y evolución del peso</em></p>

### Cómo viajan los datos

<p align="center">
  <img src="docs/img/flujo.png" width="100%" alt="El apuntador se comunica con Apps Script, y este con Google Sheets">
</p>

El WiFi está apagado mientras entrenas, porque la batería duraba poco. Solo se enciende al pulsar **Sincronizar**: sube lo pendiente y baja el plan de la semana. También se puede por cable USB.

### Qué lleva dentro

| Pieza | Modelo |
|:--|:--|
| Placa | Raspberry Pi Zero W |
| Pantalla | Waveshare e-ink 2.13" V4 |
| Batería | UPS Lite V1.3 |
| Botones | 4 pulsadores de dos patas |
| Memoria | Tarjeta microSD |

### Móntate el tuyo

1. [Instala el programa](docs/INSTALAR.md) en la tarjeta SD y conecta tu hoja.
2. [Cablea los cuatro botones](docs/CABLEADO.md) siguiendo el esquema.
3. [Aprende los menús](docs/USAR.md) y a entrenar.

> [!IMPORTANT]
> Tu URL y tu clave van solo en `device/config.json`, dentro del aparato. `.gitignore` impide que se suban aquí.

<details>
<summary><b>Qué hay en cada carpeta</b></summary>

| Carpeta | Contenido |
|:--|:--|
| `device/` | El programa del aparato, en Python |
| `apps_script/` | El puente con Google Sheets |
| `install/` | Instalador y arranque automático |
| `pc/` | Sincronizar por cable USB |
| `tests/` | Pruebas: `bash tests/run_all.sh` |

</details>

---

¿Lo prefieres en una consola? Mira el [Apuntador 3DS](https://github.com/Pollinor1/Apuntador_3ds_goat). Capturas del simulador, con datos de ejemplo.

Licencia [PolyForm Noncommercial 1.0.0](LICENSE.md): puedes usarlo, modificarlo y compartirlo sin fines comerciales si mantienes el aviso de autor. La librería de la pantalla es de Waveshare y las fuentes DejaVu y Liberation llevan su licencia en `device/fonts/`.
