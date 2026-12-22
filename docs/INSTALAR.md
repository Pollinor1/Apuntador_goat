# Instalar desde cero

Sigue las partes en orden.

## A · Las hojas de Google

El script espera dos hojas de cálculo con estas pestañas y columnas:

| Hoja | Pestaña | Datos desde | Columnas |
|---|---|---|---|
| Entrenos | `PLAN` | fila 4 | A sesión, B n.º, C ejercicio, D detalle, E series, F-H reps de cada serie, I nota (`RIR 2`), J Prime (`Sí`) |
| Entrenos | `REGISTRO` | fila 4 | A fecha, B sesión, C ejercicio, D serie, E kg, F reps, G RIR, H nota |
| Seguimiento | `INICIO` | celda C8 | Fecha en que empieza el seguimiento (lunes) |
| Seguimiento | `REGISTRO DIARIO` | fila 4 | A semana, B fecha, D tipo, E entreno, F peso, G pasos, I cardio, J agua, K-M sensaciones, N comida libre, O suplementos, P notas |
| Seguimiento | `REVISIÓN SEMANAL` | fila 4 | A semana, B del, C al, D-Q cálculos, R fotos, S reporte, T sensaciones, U ajustes |

## B · El puente (Apps Script)

1. Entra en <https://script.google.com> → **Nuevo proyecto** → llámalo `Apuntador`.
2. Borra lo que haya y pega `apps_script/Code.gs`.
3. Arriba del todo pon los ID de tus dos hojas. El ID es el texto largo de la dirección, entre `/d/` y `/edit`.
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
