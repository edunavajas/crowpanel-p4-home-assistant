# Panel P4: Elecrow CrowPanel Advanced 10.1" (ESP32-P4), pines confirmados

Placa observada: P4 chip v1.3 (placa V1.1/V1.2/V1.3, mismo circuito), 16 MB flash (Winbond W25Q128, id ba/4018),
32 MB PSRAM hex 200 MHz, C6 por SDIO. V2.0 usa otro P4 (v3.2) y V1.0 tiene el orden SDIO invertido: no es este caso.

| Funcion | Valor | Fuentes |
|---|---|---|
| LDO3 | 2.5 V (PHY MIPI-DSI) | guia Elecrow V1.2, YAML Elecrow, esp32.ie |
| LDO4 | 3.3 V (rail directo, `passthrough` en ESPHome) | codigo IDF Elecrow Lesson07 + guia V1.2 ("no omitir"); el firmware de fabrica llama al LDO con 0 (bypass). El YAML ESPHome de Elecrow dice 2.5 V: descartado |
| Pantalla | EK79007 1024x600, 2 lineas, 900 Mbps, pclk 51 MHz, hsync 70/160/160, vsync 10/23/12, init B2=0x10 + 80..86, reset GPIO41 (el preset Waveshare 7B daba pantalla negra) | log fabrica ("Install EK79007"), YAML Elecrow, lamiskin#156 |
| Backlight | GPIO31 PWM 30 kHz activo en alto (MT9201 EN). GPIO29 (alimentacion backlight) NO se toca: sin conducir la placa lo deja en alto (leido 1), igual que el codigo de Elecrow | guia Elecrow, YAML Elecrow, fintros |
| Tactil GT911 | I2C SDA45 SCL46 400 kHz, RST40, INT42, dir. 0x5D | guia Elecrow, YAML Elecrow, esp32.ie, lamiskin |
| C6 SDIO 4 bits | CLK18 CMD19 D0=17 D1=16 D2=15 D3=14, reset (EN) GPIO32 | log de arranque de fabrica, YAML Elecrow, guia Elecrow. fintros usa D0=14..D3=17 (V1.0): NO sirve aqui |
| UART logs | UART0, puerto USB con CH340 | observado |
| Descarga | el CH340 entra solo en modo descarga (RTS/DTR), sin botones | observado |

Copia de seguridad de fabrica: backups/p4-factory-flash-{a,b}.bin (16 MiB, identicas, ver p4-factory-flash.sha256).
Los .bin no se versionan. Restaurar: `esptool -p /dev/ttyUSB0 write-flash 0 backups/p4-factory-flash-a.bin`.
El C6 trae firmware esp-hosted mas antiguo que el host (aviso "major version mismatch"); el WiFi/AP funciona igualmente.

## Historia del diagnostico (pantalla negra)
Firmware 1 (preset Waveshare 7B, sin LDO4): pantalla negra aunque todo "iniciaba" sin error. Firmware de diagnostico
(`esphome/panel-p4-diag.yaml`, sin LVGL, LDO4 + tiempos de Elecrow): se vieron los colores. Es decir, la causa estaba
en LDO4 y/o en los tiempos DSI (no se aislo cual de los dos por separado).

## Configuracion final
- `panel-server/gen_panel_yaml.py p4 esphome/panel-p4.yaml` genera el YAML (`host` genera la variante para capturas).
- `esphome/panel-p4-wifi.yaml` incluye el anterior y anade la red `panel_wifi_ssid` / `panel_wifi_password` (de `secrets.yaml`);
  el AP "Panel Casa" queda como respaldo. `ha_url` es una substitution.
- Pagina de arranque con nombre del AP, clave y 192.168.4.1 hasta que haya WiFi; despues pasa sola a Inicio (evento + comprobacion cada 5 s).
- HA: la entrada ESPHome se anadio por IP (no hubo descubrimiento zeroconf) y se activo `allow_service_calls`.
  `scripts/sync_extras.py` ejecutado como script no hace nada (no llama a `main()`); se hicieron esos dos pasos a mano.
- Los `binary_sensor` de HA necesitan `trigger_on_initial_state: true`, si no no pintan hasta que cambian.
- Nota: `logger.log` por defecto es nivel DEBUG; para verlo con logger INFO hay que poner `level: INFO`.

## 3D que gira (orbita)
- `scripts/render_panel.py` (lo lanza el timer casa-render cada ~2 min): camino rapido = leer estados de HA (solo lectura), hash de los
  que dibuja el visor y salir (0,12 s medido, antes 74 s). Solo si algo cambio renderiza, con una sola pagina de Chromium, `nice 15`
  e `ionice` en idle: PNG (800x392, 1024x470) como maximo cada 2 min, y el juego de orbita (4 vistas x 24 angulos x 2 camaras,
  JPEG 1024x448 en `web/render/orbit/` y `orbit_z/`) como maximo cada 30 min si hubo cambio, y siempre cada 6 h. El token llega a la
  pagina por `localStorage` (add_init_script), nunca en una URL ni en un log; los errores se limpian de token.
- Panel: componente local `esphome/components/orbit_view` (se copia a `esphome/components/`): descarga los 48 JPEG de la vista
  actual a PSRAM, decodifica con el decodificador JPEG por hardware del P4 (`esp_driver_jpeg`) a un unico buffer RGB565 que LVGL
  muestra. Arrastre horizontal = girar con inercia; +/- o pellizco = camara cercana; los botones de planta cambian de vista (el juego
  anterior se libera al terminar la carga del nuevo; si falla se conserva). Barra de progreso en la precarga.
  El decodificador entrega los bytes de cada pixel invertidos respecto a LVGL (comprobado con pixeles de referencia): se corrige por
  software. No hay inclinacion vertical (una sola elevacion de 40 grados).
- Medido en el panel (autotest temporal): decodificacion HW 4,7 ms/frame; con intercambio de bytes 20,7 ms; decodificar + refrescar
  LVGL = 39,4 ms/frame = 25,4 fps. Precarga de 2 x 24 frames de la vista completa: PSRAM libre 26,9 MB tras cargarla.
- Fotos de las camaras: no. Cualquier URL de `/local` es publica en la LAN y la API de camaras de HA exige un token que habria que
  darle al panel; sin crear credenciales nuevas no hay canal seguro, asi que la pagina de camaras muestra solo estado.
