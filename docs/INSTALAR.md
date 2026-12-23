# Instalar desde cero

Sigue las partes en orden.

## A · La hoja de Google

1. Descarga **[Plantilla_Apuntador.xlsx](../plantilla/Plantilla_Apuntador.xlsx)** (botón de descarga, arriba a la derecha).
2. Súbela a tu [Google Drive](https://drive.google.com) y ábrela.
3. **Archivo → Guardar como hoja de cálculo de Google.** Se crea una copia: usa esa y borra el `.xlsx`.
4. En la pestaña `INICIO`, pon el lunes en que empiezas (celda amarilla).
5. En la pestaña `PLAN`, cambia los ejercicios de ejemplo por los tuyos.
6. Copia el ID de la hoja. Es el texto largo de la dirección, entre `/d/` y `/edit`.

> [!IMPORTANT]
> No cambies el nombre de las pestañas ni el orden de las columnas. El script las busca por su posición.

<details>
<summary><b>Qué hay en cada pestaña</b></summary>

| Pestaña | Quién la rellena | Columnas |
|:--|:--|:--|
| `INICIO` | **Tú** | C8: el lunes en que empiezas |
| `PLAN` | **Tú** | A sesión, B n.º, C ejercicio, D detalle, E series, F-H reps de cada serie, I nota (`RIR 1-2`), J Prime (`Sí`) |
| `REGISTRO` | El apuntador | A fecha, B sesión, C ejercicio, D serie, E kg, F reps, G RIR, H nota |
| `REGISTRO DIARIO` | El apuntador | D tipo, E entreno, F peso, G pasos, I cardio, J agua, K-M sensaciones, N comida libre, O suplementos, P notas |
| `REVISIÓN SEMANAL` | El apuntador | R fotos, S reporte, T sensaciones, U ajustes |

Las columnas grises son cálculos. Los datos empiezan en la fila 4.

</details>

## B · El puente (Apps Script)

1. Entra en <https://script.google.com> → **Nuevo proyecto** → llámalo `Apuntador`.
2. Borra lo que haya y pega **[Code.gs](../apps_script/Code.gs)**.
3. En `SHEET_ENTRENO`, arriba del todo, pon el ID de tu hoja.
4. ⚙ **Configuración del proyecto** → **Propiedades del script** → **Añadir propiedad**. Nombre `TOKEN`, valor una clave larga inventada por ti.
5. **Implementar → Nueva implementación → Aplicación web**. Ejecutar como **Yo**, acceso **Cualquier persona**. Acepta los permisos.
6. Copia la URL que acaba en `/exec` y ábrela en el navegador. Debe salir `{"ok":true,...}`.

Si cambias el código: **Gestionar implementaciones → ✏ → Versión nueva**.

## C · La tarjeta SD

1. Abre **Raspberry Pi Imager**: Raspberry Pi Zero → **Raspberry Pi OS Lite (32-bit)**.
2. En los ajustes: nombre `apuntador`, usuario `pi`, tu contraseña, tu WiFi de **2,4 GHz**, zona Europe/Madrid y SSH activado.
3. Graba la tarjeta, sácala y vuelve a meterla.
4. Copia esta carpeta `apuntador` dentro de la unidad `bootfs`.

## D · El programa

1. Mete la SD en la Raspberry, enciéndela y espera 2 minutos.
2. Desde PowerShell:

   ```
   ssh pi@apuntador.local
   ```

3. Copia e instala:

   ```
   sudo cp -r /boot/firmware/apuntador ~/apuntador
   sudo chown -R pi ~/apuntador
   cd ~/apuntador
   sudo bash install/install.sh
   ```

4. Pon tu URL, tu clave y el modelo de pantalla:

   ```
   nano ~/apuntador/device/config.json
   ```

   Guardar: Ctrl+O y Enter. Salir: Ctrl+X.

5. `sudo reboot`. En unos 40 segundos sale el menú.

| Pone en la placa | `model` |
|---|---|
| V4 | `epd2in13_V4` |
| V3 | `epd2in13_V3` |
| V2 | `epd2in13_V2` |

## E · Actualizar un archivo

Con el aparato en **SINCRONIZAR**, desde el PC:

```
scp screens.py pi@apuntador.local:/home/pi/apuntador/device/screens.py
ssh -t pi@apuntador.local "sudo systemctl restart apuntador"
```

## F · Probarlo sin botones

```
sudo systemctl stop apuntador
cd ~/apuntador/device && sudo python3 app.py --teclado
```

`w` arriba, `s` abajo, `e` OK, `q` atrás. En mayúscula, pulsación larga. Ctrl+C para salir.
