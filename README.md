# Panel de Home Assistant para la CrowPanel Advanced 10.1" (ESP32-P4)

Firmware ESPHome + LVGL que convierte la **Elecrow CrowPanel Advanced 10.1" ESP32-P4** (1024×600) en un panel de pared para Home Assistant, más la configuración de Home Assistant que lo acompaña (aires por infrarrojos, modos, Alexa local y frases de voz en español).

Es el proyecto del vídeo de [@devknives](https://youtube.com/@devknives). Lo montó una IA a partir de un vídeo de mi casa y lo corregí yo. Está probado en **una** placa (V1.3); úsalo como punto de partida, no como producto.

## Qué hace el panel
- Inicio con hora, tiempo y temperatura de cada estancia.
- Aires (encender, modo, temperatura), luces, enchufes y deshumidificador.
- Modos: «Me voy», «He llegado», «Buenas noches», «Modo cine».
- Estado de la red y de las cámaras (solo estado, sin imagen).
- Casa en 3D que giras con el dedo: 24 JPEG por vista que renderiza tu servidor y que el panel decodifica con el **decodificador JPEG por hardware del P4** (unos 25 fps).

## Lo que más te puede ahorrar: la pantalla negra
Con presets de otras placas la pantalla **arranca sin errores y se queda en negro**. En esta placa hacen falta:
- **LDO4 en `passthrough`** (3,3 V) además de LDO3 a 2,5 V.
- Los tiempos MIPI-DSI del EK79007 de Elecrow (no los del Waveshare 7B).
- SDIO del C6 en orden D0..D3 = 17,16,15,14 (V1.1–V1.3; la V1.0 va al revés).

Todo el pinout comprobado y la historia del diagnóstico están en [`docs/pines-y-diagnostico.md`](docs/pines-y-diagnostico.md). Si tu pantalla sale negra, flashea primero [`esphome/panel-p4-diag.yaml`](esphome/panel-p4-diag.yaml): enseña rojo, verde, azul y blanco sin LVGL.

## Instalación
Necesitas ESPHome 2026.11 o posterior y la placa conectada por el USB-C marcado **UART**. Por el otro puerto se presenta como teclado y ratón y no se puede flashear.

```bash
git clone https://github.com/edunavajas/crowpanel-p4-home-assistant
cd crowpanel-p4-home-assistant/esphome
cp secrets.example.yaml secrets.yaml   # rellénalo
# cambia ha_url en panel-p4-wifi.yaml por la dirección de tu Home Assistant
esphome run panel-p4-wifi.yaml
```

Antes de flashear, guarda el firmware de fábrica:

```bash
esptool -p /dev/ttyUSB0 read-flash 0 0x1000000 fabrica.bin
```

Después, en Home Assistant: **Ajustes → Dispositivos → ESPHome**, añade el panel y activa **«Permitir acciones de Home Assistant»** (si no, los botones no hacen nada).

### Adáptalo a tu casa
Los nombres de entidades (`climate.aire_salon`, `light.bombilla_tele`…) son los míos. Edita las listas de [`generator/gen_panel_yaml.py`](generator/gen_panel_yaml.py) y regenera:

```bash
python3 generator/gen_panel_yaml.py p4 esphome/panel-p4.yaml
```

### La vista 3D
El panel descarga `${ha_url}/local/casa/render/orbit/<vista>_00.jpg … _23.jpg` (1024×448) y `orbit_z/` para el zoom, con las vistas `all`, `planta_baja`, `planta_primera` y `buhardilla_y_terraza`. Cualquier juego de imágenes con esos nombres en `config/www/casa/render/` sirve. El modelo 3D de mi casa **no** está en este repo (es el plano de mi casa).

## Home Assistant
En [`home-assistant/`](home-assistant/) tienes ejemplos para copiar:
- `packages/clima.yaml`: aires por infrarrojos con Broadlink + [SmartIR](https://github.com/smartHomeHub/SmartIR) y un «clima automático» que puedes apagar.
- `packages/prueba_ir.yaml`: probador de códigos IR. Si un aire no pita, prueba el siguiente código y fija el bueno con un toque.
- `packages/modos.yaml`: Me voy, He llegado, Buenas noches, Modo cine.
- `packages/alexa.yaml` + `alexa_entities.yaml` + `emulated_hue` en `configuration.example.yaml`: Alexa controla Home Assistant como si fuera un puente Philips Hue, sin nube ni skill. Di «Alexa, busca dispositivos».
- `packages/voz.yaml` + `custom_sentences/es/casa.yaml`: frases en español («tengo calor», «me voy», «enciende el aire a 23»).

## Carcasa
Elecrow publica el modelo 3D oficial (STEP) de la carcasa de esta placa en su [GitHub](https://github.com/Elecrow-RD/CrowPanel-Advanced-10.1inch-ESP32-P4-HMI-AI-Display-1024x600-IPS-Touch-Screen/tree/master/3D%20file). Son dos piezas (marco frontal y tapa trasera) que se unen con tornillos. Ver [`carcasa/README.md`](carcasa/README.md).

## Licencia
MIT. El hardware y el modelo de la carcasa son de Elecrow. La placa me la cedió Elecrow para el vídeo.
