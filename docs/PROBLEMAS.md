# Si algo falla

| Qué ves | Qué hacer |
|---|---|
| Pantalla en blanco | Revisa `model` en `config.json` y que esté bien enchufada |
| Pantalla del revés | Pon `"rotate": 180` |
| `Clave incorrecta` | `token` no coincide con la propiedad `TOKEN` del script |
| `respuesta rara del servidor` | Publica una **versión nueva** de la implementación |
| `sin conexión` | WiFi de 2,4 GHz y cerca del router. Pulsa ▲ para repetir |
| La fecha está mal | Corrígela al entrar en Entrenar o sincroniza |
| `La fecha … no está en el registro diario` | Esa fecha no existe en la hoja de seguimiento |
| No entra por SSH | El aparato tiene que estar en SINCRONIZAR |

Ver qué hace el programa:

```
journalctl -u apuntador -n 40 --no-pager
```
