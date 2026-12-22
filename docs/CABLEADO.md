# Cablear los botones

Hazlo todo con la Raspberry **apagada**. Son 4 pulsadores de dos patas. Cada uno une un pin GPIO con GND y no hacen falta resistencias.

![Esquema de los botones](img/Esquema_botones.png)

| Botón | GPIO | Pin físico | GND |
|---|---|---|---|
| ARRIBA | 27 | 13 | pin 25 |
| ABAJO | 22 | 15 | pin 25 |
| OK | 13 | 33 | pin 39 |
| ATRÁS | 19 | 35 | pin 39 |

![Cabecera de 40 pines](img/Esquema_pines.png)

## Pantalla y batería

- **Pantalla:** Waveshare 2.13" e-Paper HAT V4. Se enchufa en los 40 pines, con el pin 1 en la esquina marcada.
- **Batería:** UPS Lite V1.3. Va por debajo y usa los primeros pines.

## Probar los botones

```
sudo systemctl stop apuntador
cd ~/apuntador/device && python3 probar_botones.py
```

Al terminar: `sudo systemctl start apuntador`.

Los pines se cambian en `config.json`, en `"buttons"`.
