#!/usr/bin/env python3
"""Genera el YAML ESPHome del panel (P4 o 'host' para capturas de pantalla).
Uso: gen_panel_yaml.py p4|host SALIDA.yaml
No contiene secretos: la clave del AP, api y OTA vienen de !secret."""
import sys
MODE, OUT = sys.argv[1], sys.argv[2]
HOST = MODE == "host"

# ---- iconos MDI (codepoints de @mdi/font 7.4.47)
IC = dict(home="\\U000F02DE", cube="\\U000F01A7", bulb="\\U000F0335", cctv="\\U000F07AE", lan="\\U000F0317", ac="\\U000F001B",
          drop="\\U000F058E", plug="\\U000F07E7", thermo="\\U000F050F", sun="\\U000F0599", night="\\U000F0594", pcloud="\\U000F0595",
          cloud="\\U000F0590", rain="\\U000F0597", pour="\\U000F0596", fog="\\U000F0591", wind="\\U000F059D", bolt="\\U000F0593",
          fan="\\U000F0210", snow="\\U000F0717", fire="\\U000F0238", minus="\\U000F0374", plus="\\U000F0415", power="\\U000F0425",
          lamp="\\U000F06B5", bulb_out="\\U000F0336", exp="\\U000F0F9B", imp="\\U000F0F9C", moon="\\U000F0F65", wifi="\\U000F05A9", motion="\\U000F0D91",
          router="\\U000F1087", sofa="\\U000F04B9", bed="\\U000F02E3", tv="\\U000F0502")
MDI = sorted(set(IC.values()))

def y(s, n=0):  # sangrado
    return "\n".join((" " * n + l if l.strip() else l) for l in s.split("\n"))

# ================================================================= cabecera comun
HEAD_COMMON = '''# Panel de la casa - Elecrow CrowPanel Advanced 10.1" (ESP32-P4, 1024x600).
# GENERADO por generator/gen_panel_yaml.py (no editar a mano). Sin secretos: usa !secret.
substitutions:
  ap_key: !secret ap_password
  orbit_selftest: "false"
  ha_url: "http://homeassistant.local:8123"
  bg: "0x14110F"
  card: "0x201B18"
  card2: "0x2E2723"
  line: "0x3A322D"
  text: "0xF4ECE3"
  muted: "0x9C9086"
  accent: "0xF2A65A"
  accent_dk: "0x2A1A08"
  ok: "0x7BD389"
  bad: "0xF0675C"
'''

HW_P4 = '''
esphome:
  name: panel-casa
  friendly_name: Panel Casa
  min_version: 2026.11.0

external_components:
  - source: {type: local, path: components}
    components: [orbit_view]

orbit_view:
  id: orbit
  frames: 24
  width: 1024
  height: 448
  selftest: ${orbit_selftest}

image:
  - file: mdi:cube-outline
    id: img_ph
    resize: 32x32
    type: RGB565

esp32:
  variant: esp32p4
  engineering_sample: true     # chip P4 v1.x (arranque: "chip revision: v1.3")
  cpu_frequency: 360MHz
  flash_size: 16MB
  framework:
    type: esp-idf
    advanced:
      execute_from_psram: true

psram:
  speed: 200MHz

# LDO3 2.5 V = PHY MIPI-DSI; LDO4 = 3.3 V (rail directo): codigo IDF de Elecrow Lesson07 y guia V1.2
esp_ldo:
  - channel: 3
    voltage: 2.5V
  - channel: 4
    voltage: passthrough

logger:
  level: INFO
  hardware_uart: UART0

ota:
  - platform: esphome
    password: !secret ota_password

# C6 por SDIO 4 bits, orden D0..D3 = 17,16,15,14 (V1.1-V1.3), igual que el log del firmware de fabrica
esp32_hosted:
  variant: esp32c6
  reset_pin: GPIO32
  cmd_pin: GPIO19
  clk_pin: GPIO18
  d0_pin: GPIO17
  d1_pin: GPIO16
  d2_pin: GPIO15
  d3_pin: GPIO14

wifi:
  ap:
    ssid: "Panel Casa"
    password: !secret ap_password
  power_save_mode: none
  on_connect:
    - lvgl.page.show: {id: pg_inicio, animation: FADE_IN, time: 200ms}
    - script.execute: {id: nav_paint, idx: 0}
  on_disconnect:
    - lvgl.page.show: pg_wifi

captive_portal:
improv_serial:

i2c:
  - id: bus_i2c
    sda: GPIO45
    scl: GPIO46
    frequency: 400kHz

# GPIO29 (alimentacion backlight) no se toca: la placa lo deja en alto (como el codigo de Elecrow)
output:
  - platform: ledc
    id: bk_pwm
    pin: GPIO31
    frequency: 30000Hz

light:
  - platform: monochromatic
    id: retroiluminacion
    name: Brillo pantalla
    output: bk_pwm
    default_transition_length: 300ms
    restore_mode: ALWAYS_ON

display:
  - platform: mipi_dsi
    id: pantalla
    model: CUSTOM                      # tiempos del codigo IDF de Elecrow para esta placa
    dimensions: {width: 1024, height: 600}
    lanes: 2
    lane_bit_rate: 900Mbps
    pclk_frequency: 51MHz
    hsync_pulse_width: 70
    hsync_back_porch: 160
    hsync_front_porch: 160
    vsync_pulse_width: 10
    vsync_back_porch: 23
    vsync_front_porch: 12
    color_order: RGB
    reset_pin: GPIO41
    init_sequence:
      - [0xB2, 0x10]
      - [0x80, 0x8B]
      - [0x81, 0x78]
      - [0x82, 0x84]
      - [0x83, 0x88]
      - [0x84, 0xA8]
      - [0x85, 0xE3]
      - [0x86, 0x88]
    update_interval: never
    auto_clear_enabled: false

touchscreen:
  - platform: gt911
    id: tactil
    i2c_id: bus_i2c
    reset_pin: GPIO40
    interrupt_pin: GPIO42
    on_touch:
      - script.execute: {id: set_brillo, nivel: 1.0}
    on_update:
      - lambda: |-
          // arrastre horizontal = girar la casa (con inercia en el intervalo de 33 ms); dos dedos = zoom
          static bool act = false; static float lx = 0, ld = 0; static uint32_t lt = 0;
          if (touches.empty() || lv_obj_get_screen(id(casa_view)) != lv_screen_active()) { act = false; id(orbit_touch) = false; ld = 0; return; }
          float x0 = touches[0].x, y0 = touches[0].y;
          if (touches.size() >= 2) {
            float dx = touches[1].x - x0, dy = touches[1].y - touches[0].y, d = sqrtf(dx * dx + dy * dy);
            if (ld > 20 && d > 20) {
              if (d / ld > 1.03f && id(orbit_set) == 0) { id(orbit_set) = 1; id(orbit_draw).execute(true); }
              else if (d / ld < 0.97f && id(orbit_set) == 1) { id(orbit_set) = 0; id(orbit_draw).execute(true); }
            }
            ld = d; act = false; id(orbit_touch) = false; return;
          }
          ld = 0;
          if (!act) { if (y0 < 456 && id(orbit)->ready()) { act = true; id(orbit_touch) = true; id(orbit_vel) = 0; lx = x0; lt = millis(); } return; }
          uint32_t now = millis(); float dt = (float) (now - lt); float df = (x0 - lx) * (id(orbit)->frame_count() / 1000.0f);
          lx = x0; lt = now;
          id(orbit_pos) += df;
          if (dt > 0) id(orbit_vel) = 0.6f * id(orbit_vel) + 0.4f * (df * 1000.0f / dt);
          id(orbit_draw).execute(false);
interval:
  - interval: 33ms     # inercia al soltar
    then:
      - lambda: |-
          if (id(orbit_touch) || fabsf(id(orbit_vel)) < 0.15f || lv_obj_get_screen(id(casa_view)) != lv_screen_active()) return;
          id(orbit_pos) += id(orbit_vel) * 0.033f; id(orbit_vel) *= 0.90f;
          id(orbit_draw).execute(false);
  - interval: 250ms    # carga / progreso / reintentos de los frames
    then:
      - lambda: |-
          static uint32_t last = 0, ok_at = 0; static bool shown_src = false, tested = false;
          auto* o = id(orbit); bool wifi_ok = wifi::global_wifi_component->is_connected();
          bool on_casa = lv_obj_get_screen(id(casa_view)) == lv_screen_active();
          if (wifi_ok && !o->loading()) {
            bool want = id(orbit_want) || (!o->ready() && (last == 0 || millis() - last > 15000)) || (o->ready() && millis() - ok_at > 1800000UL);
            if (want) { id(orbit_want) = false; last = millis(); id(orbit_load).execute(); }
          }
          if (o->ready() && !shown_src) { shown_src = true; ok_at = millis(); lv_image_set_src(id(lv_orbit), o->dsc()); id(orbit_draw).execute(true); }
          if (o->ready() && o->loading() == false && ok_at == 0) ok_at = millis();
          char b[72];
          if (o->loading()) { snprintf(b, sizeof(b), "Cargando la casa en 3D… %d%%", o->progress()); lv_bar_set_value(id(orbit_bar), o->progress(), LV_ANIM_OFF); lv_obj_remove_flag(id(orbit_bar), LV_OBJ_FLAG_HIDDEN); }
          else { lv_obj_add_flag(id(orbit_bar), LV_OBJ_FLAG_HIDDEN);
                 if (o->failed() && !o->ready()) snprintf(b, sizeof(b), "Sin conexión con la casa en 3D · reintentando");
                 else if (!o->ready()) snprintf(b, sizeof(b), "Esperando a la red…");
                 else snprintf(b, sizeof(b), "Arrastra para girar · pellizca o + / − para acercar"); }
          if (on_casa) lv_label_set_text(id(casa_cargando), b);
          if (o->ready() && !o->loading() && !tested && ${orbit_selftest}) { tested = true; id(orbit_test).execute(); }
  - interval: 5s     # red de seguridad: con WiFi nunca se queda en la pagina de configuracion
    then:
      - if:
          condition:
            and:
              - wifi.connected:
              - lvgl.page.is_showing: pg_wifi
          then:
            - lvgl.page.show: {id: pg_inicio, animation: FADE_IN, time: 200ms}
            - script.execute: {id: nav_paint, idx: 0}
  - interval: 30s
    then:
      - lambda: |-
          ESP_LOGI("salud", "heap interno libre=%u PSRAM libre=%u min_historico=%u",
                   (unsigned) heap_caps_get_free_size(MALLOC_CAP_INTERNAL), (unsigned) heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
                   (unsigned) heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT));
'''

HW_HOST = '''
esphome:
  name: panel-ui-host
  on_boot:
    priority: -100
    then:
      - delay: 1500ms
      - lambda: |-
@@MOCK@@
host:
logger:
  level: INFO
display:
  - platform: sdl
    id: pantalla
    dimensions: {width: 1024, height: 600}
output:
  - platform: template
    id: bk_pwm
    type: float
    write_action:
      - lambda: ";"
light:
  - platform: monochromatic
    id: retroiluminacion
    name: Brillo pantalla
    output: bk_pwm
interval:
  - interval: 5s
    then:
      - lvgl.page.next:
      - lambda: |-
          static int n = 0;
          n++;
          id(nav_paint).execute(n % 6 == 0 ? 0 : (n % 6) - 1);
          ESP_LOGI("shot", "page %d", n % 6);
'''

API = '''
api:
  encryption:
    key: !secret api_key
  on_client_connected:
    - logger.log: {level: INFO, format: "API: Home Assistant conectado"}
  on_client_disconnected:
    - logger.log: {level: INFO, format: "API: Home Assistant desconectado"}

time:
  - platform: homeassistant
    id: ha_time
    on_time:
      - seconds: 0
        then:
          - script.execute: refresh_clock

http_request:
  verify_ssl: false
  timeout: 15s
'''
if HOST:
    API = '''
api:

time:
  - platform: homeassistant
    id: ha_time
    on_time:
      - seconds: 0
        then:
          - script.execute: refresh_clock

http_request:
  verify_ssl: false
  timeout: 15s
'''

# ================================================================= scripts
SCRIPTS = r'''
script:
  - id: set_brillo
    parameters: {nivel: float}
    then:
      - light.turn_on: {id: retroiluminacion, brightness: !lambda "return nivel;"}
  - id: refresh_clock
    then:
      - lvgl.label.update:
          id: lbl_hora
          text: !lambda 'return id(ha_time).now().strftime("%H:%M");'
      - lvgl.label.update:
          id: lbl_fecha
          text: !lambda |-
            static const char* dias[] = {"Domingo","Lunes","Martes","Miércoles","Jueves","Viernes","Sábado"};
            static const char* meses[] = {"enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"};
            auto t = id(ha_time).now();
            if (!t.is_valid()) return std::string("");
            char b[48]; snprintf(b, sizeof(b), "%s, %d de %s", dias[t.day_of_week - 1], t.day_of_month, meses[t.month - 1]);
            return std::string(b);
  - id: ha_call
    parameters: {servicio: string, entidad: string}
    then:
      - homeassistant.action:
          action: !lambda "return servicio;"
          data:
            entity_id: !lambda "return entidad;"
  - id: aire_temp
    parameters: {entidad: string, objetivo: float}
    then:
      - homeassistant.action:
          action: climate.set_temperature
          data:
            entity_id: !lambda "return entidad;"
            temperature: !lambda "return objetivo;"
  - id: aire_modo
    parameters: {entidad: string, modo: string}
    then:
      - homeassistant.action:
          action: climate.set_hvac_mode
          data:
            entity_id: !lambda "return entidad;"
            hvac_mode: !lambda "return modo;"
  - id: nav_paint
    parameters: {idx: int}
    then:
      - lambda: |-
          lv_obj_t* ic[5] = {id(nbi_0), id(nbi_1), id(nbi_2), id(nbi_3), id(nbi_4)};
          lv_obj_t* tx[5] = {id(nbt_0), id(nbt_1), id(nbt_2), id(nbt_3), id(nbt_4)};
          for (int i = 0; i < 5; i++) {
            lv_color_t c = lv_color_hex(i == idx ? ${accent} : ${muted});
            lv_obj_set_style_text_color(ic[i], c, 0);
            lv_obj_set_style_text_color(tx[i], c, 0);
          }
'''

# ================================================================= zoom / desplazamiento de la imagen 3D (local, sin red)
if not HOST:
    SCRIPTS += r'''
  - id: orbit_load
    then:
      - lambda: |-
          static const char* v[4] = {"all", "planta_baja", "planta_primera", "buhardilla_y_terraza"};
          std::string base = "${ha_url}/local/casa/render/";
          id(orbit)->load(base + "orbit/" + v[id(orbit_vi)] + "_", base + "orbit_z/" + v[id(orbit_vi)] + "_");
  - id: orbit_draw
    parameters: {force: bool}
    then:
      - lambda: |-
          if (!id(orbit)->ready()) return;
          int n = id(orbit)->frame_count();
          int idx = ((int) lroundf(id(orbit_pos)) % n + n) % n;
          if (!force && idx == id(orbit_shown)) return;
          if (id(orbit)->show(id(orbit_set), idx) >= 0) { id(orbit_shown) = idx; lv_obj_invalidate(id(lv_orbit)); }
  - id: casa_reset
    then:
      - lambda: |-
          id(orbit_pos) = 0; id(orbit_vel) = 0; id(orbit_set) = 0;
      - script.execute: {id: orbit_draw, force: true}
  - id: casa_zoom
    parameters: {mas: bool}
    then:
      - lambda: |-
          id(orbit_set) = mas ? 1 : 0;
      - script.execute: {id: orbit_draw, force: true}
  - id: orbit_test
    then:
      - lvgl.page.show: pg_casa
      - delay: 1s
      - lambda: |-
          auto* o = id(orbit); int n = o->frame_count();
          for (int set = 0; set < 2; set++) {
            int frames = 0; int64_t t0 = esp_timer_get_time();
            for (int pass = 0; pass < 2; pass++) for (int i = 0; i < n; i++) {
              if (o->show(set, i) < 0) continue;
              lv_obj_invalidate(id(lv_orbit)); lv_refr_now(nullptr); frames++;
            }
            float ms = (esp_timer_get_time() - t0) / 1000.0f;
            ESP_LOGI("orbit", "AUTOTEST extremo a extremo (decodificar + refrescar LVGL), juego %d: %d frames en %.0f ms => %.1f fps (%.1f ms/frame)", set, frames, ms, frames * 1000.0f / ms, ms / frames);
          }
      - lvgl.page.show: pg_inicio
'''
else:
    SCRIPTS += r'''
  - id: casa_reset
    then:
      - lambda: ";"
  - id: casa_zoom
    parameters: {mas: bool}
    then:
      - lambda: ";"
'''

GLOBALS = '''
globals:
  - {id: orbit_pos, type: float, initial_value: '0'}
  - {id: orbit_vel, type: float, initial_value: '0'}
  - {id: orbit_set, type: int, initial_value: '0'}      # 0 = vista normal, 1 = zoom (camara mas cercana)
  - {id: orbit_vi, type: int, initial_value: '0'}       # 0 toda, 1 baja, 2 primera, 3 buhardilla
  - {id: orbit_shown, type: int, initial_value: '-1'}
  - {id: orbit_touch, type: bool, initial_value: 'false'}
  - {id: orbit_want, type: bool, initial_value: 'false'}
'''

# ================================================================= datos de HA
def fmt_lambda(var="x"):
    return ""

AC = [("salon", "climate.aire_salon", "Salón alto"), ("dorm", "climate.aire_dormitorio", "Dormitorio")]
SENS = ""
TXT = ""
BIN = ""
# pintar_aire: una funcion por aire
paint = r'''
  - id: pintar_aire
    parameters: {cual: int}
    then:
      - lambda: |-
          std::string m = cual == 0 ? id(salon_modo).state : id(dorm_modo).state;
          float t = cual == 0 ? id(salon_obj).state : id(dorm_obj).state;
          float a = cual == 0 ? id(salon_act).state : id(dorm_act).state;
          lv_obj_t* arc = cual == 0 ? id(salon_arc) : id(dorm_arc);
          lv_obj_t* lt = cual == 0 ? id(salon_lbl_t) : id(dorm_lbl_t);
          lv_obj_t* lm = cual == 0 ? id(salon_lbl_m) : id(dorm_lbl_m);
          lv_obj_t* la = cual == 0 ? id(salon_lbl_a) : id(dorm_lbl_a);
          lv_obj_t* card = cual == 0 ? id(salon_card) : id(dorm_card);
          lv_obj_t* chips[4] = {cual == 0 ? id(salon_c0) : id(dorm_c0), cual == 0 ? id(salon_c1) : id(dorm_c1),
                                cual == 0 ? id(salon_c2) : id(dorm_c2), cual == 0 ? id(salon_c3) : id(dorm_c3)};
          lv_obj_t* pw = cual == 0 ? id(salon_pw) : id(dorm_pw);
          const char* modes[4] = {"cool", "heat", "dry", "fan_only"};
          auto comma = [](char* s) { for (; *s; s++) if (*s == '.') *s = ','; };
          char b[24];
          ESP_LOGI("ha", "aire %d modo=%s objetivo=%.0f actual=%.1f", cual, m.c_str(), t, a);
          bool off = (m == "off");
          bool gone = !(m == "off" || m == "cool" || m == "heat" || m == "dry" || m == "fan_only");
          if (isnan(t)) lv_label_set_text(lt, "--"); else { snprintf(b, sizeof(b), "%.0f°", t); lv_label_set_text(lt, b); if (!isnan(t)) lv_arc_set_value(arc, (int) t); }
          if (!isnan(a)) { snprintf(b, sizeof(b), "%.1f°", a); comma(b); lv_label_set_text(la, b); } else lv_label_set_text(la, "--");
          std::string txt = gone ? "Sin conexión" : off ? "Apagado" : m == "cool" ? "Frío" : m == "heat" ? "Calor" : m == "dry" ? "Seco" : "Ventilador";
          lv_label_set_text(lm, txt.c_str());
          uint32_t col = ${card};
          if (m == "cool") col = 0x1B2A33; else if (m == "heat") col = 0x33211A; else if (m == "dry") col = 0x1D2B26; else if (m == "fan_only") col = 0x262626;
          lv_obj_set_style_bg_color(card, lv_color_hex(col), 0);
          bool live = !off && !gone;
          lv_obj_set_style_arc_color(arc, lv_color_hex(live ? ${accent} : 0x5A5048), LV_PART_INDICATOR);
          lv_obj_set_style_text_color(lt, lv_color_hex(live ? ${text} : ${muted}), 0);
          lv_obj_set_style_text_color(lm, lv_color_hex(live ? ${accent} : ${muted}), 0);
          for (int i = 0; i < 4; i++) { if (m == modes[i]) lv_obj_add_state(chips[i], LV_STATE_CHECKED); else lv_obj_remove_state(chips[i], LV_STATE_CHECKED); }
          if (live) lv_obj_add_state(pw, LV_STATE_CHECKED); else lv_obj_remove_state(pw, LV_STATE_CHECKED);
'''
SCRIPTS += paint
SCRIPTS += r'''
  - id: pintar_deshum
    then:
      - lambda: |-
          std::string s = id(st_t7).state; bool on = (s == "on"); bool gone = (s == "unavailable" || s == "unknown" || s == "");
          float h = id(hum_deshum).state; char b[64];
          if (isnan(h)) snprintf(b, sizeof(b), "Humedad · %s", gone ? "No disponible" : on ? "Encendido" : "Apagado");
          else snprintf(b, sizeof(b), "%.0f%% · %s", h, gone ? "No disponible" : on ? "Encendido" : "Apagado");
          lv_label_set_text(id(t7_st), b);
          lv_bar_set_value(id(t7_bar), isnan(h) ? 0 : (int) h, LV_ANIM_OFF);
          lv_obj_set_style_bg_color(id(t7_bar), lv_color_hex(on ? 0x8A5A25 : gone ? 0x2A2420 : ${line}), LV_PART_MAIN);
          lv_obj_set_style_bg_color(id(t7_bar), lv_color_hex(on ? ${accent_dk} : ${muted}), LV_PART_INDICATOR);
'''

sens = '''
sensor:
  - platform: homeassistant
    id: t_ext
    entity_id: sensor.temperatura_exterior
    on_value:
      - logger.log: {level: INFO, format: "HA estado recibido: temperatura exterior=%.1f", args: ['x']}
      - lvgl.label.update: {id: lbl_ext, text: !lambda 'char b[16]; snprintf(b, sizeof(b), "%.0f°", x); return std::string(b);'}
  - platform: homeassistant
    id: t_int
    entity_id: sensor.temperatura_interior_media
    on_value:
      - lvgl.label.update: {id: lbl_int, text: !lambda 'char b[40]; snprintf(b, sizeof(b), "Dentro %.1f°", x); for (char* p = b; *p; p++) if (*p == 46) *p = 44; return std::string(b);'}
'''
for k, ent, nm in AC:
    i = 0 if k == "salon" else 1
    sens += f'''  - platform: homeassistant
    id: {k}_obj
    entity_id: {ent}
    attribute: temperature
    on_value: [{{script.execute: {{id: pintar_aire, cual: {i}}}}}]
  - platform: homeassistant
    id: {k}_act
    entity_id: {ent}
    attribute: current_temperature
    on_value: [{{script.execute: {{id: pintar_aire, cual: {i}}}}}]
'''
sens += '''  - platform: homeassistant
    id: hum_deshum
    entity_id: humidifier.deshumidificador
    attribute: current_humidity
    on_value:
      - script.execute: pintar_deshum
  - platform: wifi_signal
    id: senal
    name: Señal WiFi panel
    update_interval: 60s
'''
if not HOST:
    sens += '''    on_value:
      - lvgl.label.update: {id: red_info, text: !lambda 'char b[48]; snprintf(b, sizeof(b), "Señal WiFi del panel: %.0f dBm", x); return std::string(b);'}
'''
else:
    sens = sens.replace('''  - platform: wifi_signal
    id: senal
    name: Señal WiFi panel
    update_interval: 60s
''', '')

# tiles de luces/enchufes
TILES = [  # idx, nombre, tipo, icono_on, icono_off, servicio, entidad, x, y, w, texto_on, texto_off
    (0, "PC", "Bombilla", "bulb", "bulbo", "light.toggle", "light.bombilla_pc", 24, 86, 180, "Encendida", "Apagada"),
    (1, "Tele", "Bombilla", "bulb", "bulbo", "light.toggle", "light.bombilla_tele", 214, 86, 180, "Encendida", "Apagada"),
    (2, "Cama", "Bombilla", "bulb", "bulbo", "light.toggle", "light.bombilla_cama", 404, 86, 180, "Encendida", "Apagada"),
    (3, "Bombilla", "Entrada", "bulb", "bulbo", "light.toggle", "light.bombilla_entrada", 612, 86, 180, "Encendida", "Apagada"),
    (4, "Lámpara", "Entrada", "lamp", "lamp", "switch.toggle", "switch.lampara_recibidor", 802, 86, 180, "Encendida", "Apagada"),
    (5, "Lámpara", "Salita", "lamp", "lamp", "switch.toggle", "switch.lampara_salita", 642, 302, 290, "Encendida", "Apagada"),
    (6, "Regleta", "Enchufe", "plug", "plug", "switch.toggle", "switch.regleta_salon", 24, 302, 290, "Encendida", "Apagada"),
    (7, "Deshumidificador", "Humedad", "drop", "drop", "humidifier.toggle", "humidifier.deshumidificador", 324, 302, 290, "Encendido", "Apagado"),
]
ROOMS = [("Dormitorio y despacho", 24, 62), ("Recibidor", 612, 62), ("Salón alto", 24, 278), ("Salita", 642, 278)]
txt = '''
text_sensor:
'''
for k, ent, nm in AC:
    i = 0 if k == "salon" else 1
    txt += f'''  - platform: homeassistant
    id: {k}_modo
    entity_id: {ent}
    on_value: [{{script.execute: {{id: pintar_aire, cual: {i}}}}}]
'''
tile_upd = r'''
          lv_obj_t* t = id(t@I@); lv_obj_t* ic = id(t@I@_ic); lv_obj_t* st = id(t@I@_st); lv_obj_t* nm = id(t@I@_nm);
          bool on = (x == "on"); bool gone = (x == "unavailable" || x == "unknown");
          uint32_t fg = on ? ${accent_dk} : gone ? 0x6B5F55 : ${text};
          lv_obj_set_style_bg_color(t, lv_color_hex(on ? ${accent} : gone ? 0x1A1614 : ${card}), 0);
          lv_obj_set_style_text_color(ic, lv_color_hex(fg), 0);
          lv_obj_set_style_text_color(nm, lv_color_hex(fg), 0);
          lv_obj_set_style_text_color(st, lv_color_hex(on ? ${accent_dk} : gone ? 0x8F8378 : ${muted}), 0);
          lv_label_set_text(ic, on ? "@ION@" : "@IOFF@");
          @STATE@'''
for (i, nm, kind, ion, ioff, svc, ent, tx, ty, tw, ton, toff) in TILES:
    icon_on = IC[ion]; icon_off = IC["bulb_out"] if ioff == "bulbo" else IC[ioff]
    if i != 7:
        state = 'lv_label_set_text(st, "%s · %s");' % (kind, '" + std::string(gone ? "No disponible" : on ? "%s" : "%s") + "' % (ton, toff)) if False else 'lv_label_set_text(st, gone ? "%s · No disponible" : on ? "%s · %s" : "%s · %s");' % (kind, kind, ton, kind, toff)
    else:
        state = 'id(pintar_deshum).execute();'
    body = tile_upd.replace("@I@", str(i)).replace("@STATE@", state).replace("@ION@", icon_on).replace("@IOFF@", icon_off)
    txt += f'''  - platform: homeassistant
    id: st_t{i}
    entity_id: {ent}
    on_value:
      - lambda: |-{body}
'''
txt += '''  - platform: homeassistant
    id: tiempo
    entity_id: weather.forecast_casa
    on_value:
      - lambda: |-
          std::string ic = "\\U000F0590", tx = x;
          if (x == "sunny") { ic = "\\U000F0599"; tx = "Soleado"; }
          else if (x == "clear-night") { ic = "\\U000F0594"; tx = "Despejado"; }
          else if (x == "partlycloudy") { ic = "\\U000F0595"; tx = "Nubes y claros"; }
          else if (x == "cloudy") { ic = "\\U000F0590"; tx = "Nublado"; }
          else if (x == "rainy") { ic = "\\U000F0597"; tx = "Lluvia"; }
          else if (x == "pouring") { ic = "\\U000F0596"; tx = "Lluvia fuerte"; }
          else if (x == "fog") { ic = "\\U000F0591"; tx = "Niebla"; }
          else if (x == "windy" || x == "windy-variant") { ic = "\\U000F059D"; tx = "Viento"; }
          else if (x == "lightning" || x == "lightning-rainy") { ic = "\\U000F0593"; tx = "Tormenta"; }
          lv_label_set_text(id(lbl_wicon), ic.c_str());
          lv_label_set_text(id(lbl_tiempo), tx.c_str());
  - platform: homeassistant
    id: temporada
    entity_id: sensor.temporada_efectiva
'''
if not HOST:
    txt += '''  - platform: wifi_info
    ip_address:
      name: IP panel
      id: ip_panel
'''

# binarios: noche, red, camaras
NET = [("n_router", "binary_sensor.router_zte", "Router ZTE", "router"), ("n_mesh1", "binary_sensor.mesh_tenda_1", "Mesh .21", "wifi"),
       ("n_mesh2", "binary_sensor.mesh_tenda_2", "Mesh .37", "wifi"), ("n_mesh3", "binary_sensor.mesh_tenda_3", "Mesh .38", "wifi"),
       ("n_bl1", "binary_sensor.broadlink_salon", "Broadlink salón", "lan"), ("n_bl2", "binary_sensor.broadlink_dormitorio", "Broadlink dormitorio", "lan"),
       ("n_cam", "binary_sensor.camara_terraza_red", "Cámara terraza", "cctv"), ("n_cam2", "binary_sensor.camara_entrada_red", "Cámara entrada", "cctv"),
       ("n_cam3", "binary_sensor.camara_estudio_red", "Cámara arriba", "cctv"), ("n_pl1", "binary_sensor.enchufe_xiaomi_red", "Enchufe salón", "plug"),
       ("n_pl2", "binary_sensor.enchufe_meross_red", "Enchufe salita", "plug"), ("n_pl3", "binary_sensor.enchufe_tapo_red", "Enchufe entrada", "plug")]
bins = '''
binary_sensor:
  - platform: homeassistant
    id: hb_noche
    entity_id: input_boolean.modo_noche
'''
for i, (bid, ent, nm, ic) in enumerate(NET):
    bins += f'''  - platform: homeassistant
    id: {bid}
    entity_id: {ent}
    trigger_on_initial_state: true
    on_state:
      - lambda: |-
          lv_obj_set_style_bg_color(id(rd{i}), lv_color_hex(x ? ${{ok}} : ${{bad}}), 0);
          lv_label_set_text(id(rs{i}), x ? "En línea" : "Sin conexión");
          lv_obj_set_style_text_color(id(rs{i}), lv_color_hex(x ? ${{muted}} : ${{bad}}), 0);
'''
CAMS = [("cam1", "Cámara terraza", "Imou · exterior", "binary_sensor.camara_terraza_red", "binary_sensor.camara_terraza_movimiento"),
        ("cam2", "Cámara entrada", "Tapo · puerta", "binary_sensor.camara_entrada_red", None),
        ("cam3", "Cámara arriba", "Tapo · planta superior", "binary_sensor.camara_estudio_red", "binary_sensor.camara_estudio_movimiento")]
for (cid, nm, sub, net, mov) in CAMS:
    onmov = '(id(c_%s_mov).state ? "Movimiento detectado" : "Sin movimiento")' % cid if mov else '"Sin sensor de movimiento"'
    bins += f'''  - platform: homeassistant
    id: c_{cid}_net
    entity_id: {net}
    trigger_on_initial_state: true
    on_state:
      - lambda: |-
          lv_obj_set_style_text_color(id({cid}_ic), lv_color_hex(x ? ${{text}} : 0x5A5048), 0);
          lv_obj_set_style_bg_color(id({cid}_dot), lv_color_hex(x ? ${{ok}} : ${{bad}}), 0);
          lv_label_set_text(id({cid}_s), x ? "En línea" : "Sin conexión");
          lv_obj_set_style_text_color(id({cid}_s), lv_color_hex(x ? ${{text}} : ${{bad}}), 0);
          lv_label_set_text(id({cid}_m), x ? {onmov} : "Sin datos de movimiento");
          lv_obj_set_style_text_color(id({cid}_m), lv_color_hex(${{muted}}), 0);
'''
    if mov:
        bins += f'''  - platform: homeassistant
    id: c_{cid}_mov
    entity_id: {mov}
    trigger_on_initial_state: true
    on_state:
      - lambda: |-
          if (!id(c_{cid}_net).state) {{ lv_label_set_text(id({cid}_m), "Sin datos de movimiento"); lv_obj_set_style_text_color(id({cid}_m), lv_color_hex(${{muted}}), 0); }}
          else {{ lv_label_set_text(id({cid}_m), x ? "Movimiento detectado" : "Sin movimiento"); lv_obj_set_style_text_color(id({cid}_m), lv_color_hex(x ? ${{accent}} : ${{muted}}), 0); }}
'''

# ================================================================= imagen 3D
IMG = '' if not HOST else '''
image:
  - platform: online_image
    id: img_casa
    url: "${ha_url}/local/casa/render/casa_all_1024.png"
    format: PNG
    type: RGB565
    resize: 1024x470
    update_interval: 120s
    on_download_finished:
      - lvgl.image.update: {id: lv_orbit, src: img_casa}
'''

# ================================================================= fuentes
FONTS = '''
font:
  - {file: "gfonts://Inter@500", id: f14, size: 14, glyphsets: [GF_Latin_Core]}
  - {file: "gfonts://Inter@500", id: f18, size: 18, glyphsets: [GF_Latin_Core]}
  - {file: "gfonts://Inter@600", id: f22, size: 22, glyphsets: [GF_Latin_Core]}
  - {file: "gfonts://Inter@700", id: f30, size: 30, glyphsets: [GF_Latin_Core]}
  - {file: "gfonts://Inter@700", id: f44, size: 44, glyphs: "0123456789°-,. %"}
  - {file: "gfonts://Inter@300", id: f110, size: 110, glyphs: "0123456789:-"}
  - {file: "https://github.com/Templarian/MaterialDesign-Webfont/raw/v7.4.47/fonts/materialdesignicons-webfont.ttf", id: m28, size: 28, glyphs: [@G@]}
  - {file: "https://github.com/Templarian/MaterialDesign-Webfont/raw/v7.4.47/fonts/materialdesignicons-webfont.ttf", id: m40, size: 40, glyphs: [@G@]}
  - {file: "https://github.com/Templarian/MaterialDesign-Webfont/raw/v7.4.47/fonts/materialdesignicons-webfont.ttf", id: m64, size: 64, glyphs: [@G@]}
'''.replace("@G@", ", ".join('"%s"' % g for g in MDI))

# ================================================================= LVGL
def navbtn(i, key, label, page, icon):
    return f'''      - button:
          id: nb_{i}
          x: {i*204+2}
          y: 2
          width: 200
          height: 76
          bg_opa: TRANSP
          shadow_width: 0
          border_width: 0
          pressed: {{bg_opa: 20%, bg_color: "${{accent}}"}}
          widgets:
            - label: {{id: nbi_{i}, align: TOP_MID, y: 0, text: "{IC[icon]}", text_font: m28, text_color: "${{muted}}"}}
            - label: {{id: nbt_{i}, align: BOTTOM_MID, y: -1, text: "{label}", text_font: f14, text_color: "${{muted}}"}}
          on_click:
            - lvgl.page.show: {{id: {page}, animation: FADE_IN, time: 200ms}}
            - script.execute: {{id: nav_paint, idx: {i}}}
'''
NAV = [("Inicio", "pg_inicio", "home"), ("Casa 3D", "pg_casa", "cube"), ("Luces", "pg_luces", "bulb"), ("Cámaras", "pg_camaras", "cctv"), ("Red", "pg_red", "lan")]
dock = "".join(navbtn(i, n[0], n[0], n[1], n[2]) for i, n in enumerate(NAV))
# el dock se pinta a la altura 520..600 de la capa superior

def ac_card(k, ent, nm, x, idx):
    return f'''        - obj:
            id: {k}_card
            styles: tarjeta
            scrollable: false
            x: {x}
            y: 164
            width: 480
            height: 270
            widgets:
              - label: {{x: 0, y: 2, text: "{IC['ac']}", text_font: m28, text_color: "${{accent}}"}}
              - label: {{x: 40, y: 0, text: "{nm}", text_font: f22}}
              - label: {{id: {k}_lbl_m, x: 40, y: 28, text: "Sin conexión", text_font: f14, text_color: "${{muted}}"}}
              - button: {{id: {k}_pw, x: 396, y: 0, width: 56, height: 56, radius: 28, bg_color: "${{card2}}", checkable: true,
                         widgets: [{{label: {{align: CENTER, text: "{IC['power']}", text_font: m28}}}}],
                         on_click: [{{script.execute: {{id: ha_call, servicio: climate.turn_off, entidad: {ent}}}}}]}}
              - arc:
                  id: {k}_arc
                  x: 0
                  y: 62
                  width: 160
                  height: 160
                  min_value: 16
                  max_value: 31
                  value: 22
                  arc_width: 14
                  arc_color: "${{line}}"
                  indicator: {{arc_width: 14, arc_color: "${{accent}}"}}
                  knob: {{bg_color: 0xFFFFFF, pad_all: 2}}
                  on_release:
                    - script.execute: {{id: aire_temp, entidad: {ent}, objetivo: !lambda 'return (float) lv_arc_get_value(id({k}_arc));'}}
              - label: {{id: {k}_lbl_t, x: 0, y: 112, width: 160, text: "--", text_font: f44, text_align: CENTER}}
              - label: {{x: 0, y: 92, width: 160, text: "objetivo", text_font: f14, text_color: "${{muted}}", text_align: CENTER}}
              - label: {{x: 176, y: 58, text: "Ahora en la sala", text_font: f14, text_color: "${{muted}}"}}
              - label: {{id: {k}_lbl_a, x: 176, y: 74, text: "--", text_font: f30}}
              - button: {{x: 176, y: 116, width: 134, height: 56, widgets: [{{label: {{align: CENTER, text: "{IC['minus']}", text_font: m28}}}}],
                         on_click: [{{script.execute: {{id: aire_temp, entidad: {ent}, objetivo: !lambda 'float v = id({k}_obj).state; return isnan(v) ? 24.0f : fmaxf(16.0f, v - 1.0f);'}}}}]}}
              - button: {{x: 318, y: 116, width: 134, height: 56, widgets: [{{label: {{align: CENTER, text: "{IC['plus']}", text_font: m28}}}}],
                         on_click: [{{script.execute: {{id: aire_temp, entidad: {ent}, objetivo: !lambda 'float v = id({k}_obj).state; return isnan(v) ? 24.0f : fminf(31.0f, v + 1.0f);'}}}}]}}
''' + "".join(f'''              - button: {{id: {k}_c{j}, x: {176 + j*72}, y: 180, width: 62, height: 56, checkable: true, widgets: [{{label: {{align: CENTER, text: "{IC[ic]}", text_font: m28}}}}],
                         on_click: [{{script.execute: {{id: aire_modo, entidad: {ent}, modo: {md}}}}}]}}
''' for j, (ic, md) in enumerate([("snow", "cool"), ("fire", "heat"), ("drop", "dry"), ("fan", "fan_only")]))

def scene(x, label, icon, ent):
    return f"""        - button:
            x: {x}
            y: 446
            width: 320
            height: 64
            widgets:
              - label: {{align: LEFT_MID, x: 26, text: "{IC[icon]}", text_font: m28, text_color: "${{accent}}"}}
              - label: {{align: CENTER, x: 14, text: "{label}", text_font: f22}}
            on_click: [{{script.execute: {{id: ha_call, servicio: script.turn_on, entidad: {ent}}}}}]
"""

def tile(i, nm, kind, ion, ioff, svc, ent, x, yy, w, ton, toff):
    extra = ""
    if i == 7:
        extra = f"""              - bar: {{id: t7_bar, x: 0, y: 134, width: {w-28}, height: 12, radius: 6, min_value: 0, max_value: 100, value: 0, bg_color: "${{line}}", indicator: {{bg_color: "${{muted}}"}}}}
"""
    icon = IC["bulb_out"] if ioff == "bulbo" else IC[ioff]
    return f"""        - button:
            id: t{i}
            x: {x}
            y: {yy}
            width: {w}
            height: 170
            radius: 22
            bg_color: "${{card}}"
            shadow_width: 24
            shadow_opa: 30%
            shadow_ofs_y: 6
            shadow_color: 0x000000
            widgets:
              - label: {{id: t{i}_ic, x: 0, y: 0, text: "{icon}", text_font: m40, text_color: "${{text}}"}}
              - label: {{id: t{i}_nm, x: 0, y: 66, text: "{nm}", text_font: f22, text_color: "${{text}}"}}
              - label: {{id: t{i}_st, x: 0, y: 102, text: "{kind}", text_font: f14, text_color: "${{muted}}"}}
{extra}            on_click: [{{script.execute: {{id: ha_call, servicio: {svc}, entidad: {ent}}}}}]
"""

def netpill(i, nm, ic):
    col, row = i % 3, i // 3
    x, yy = 24 + col * 330, 72 + row * 104
    return f"""        - obj:
            styles: tarjeta
            scrollable: false
            x: {x}
            y: {yy}
            width: 314
            height: 92
            pad_all: 0
            widgets:
              - obj: {{id: rd{i}, x: 22, y: 37, width: 18, height: 18, radius: 9, bg_color: "${{muted}}", border_width: 0}}
              - label: {{x: 58, y: 16, text: "{nm}", text_font: f22}}
              - label: {{id: rs{i}, x: 58, y: 52, text: "Sin datos", text_font: f14, text_color: "${{muted}}"}}
"""

def camcard(i, cid, nm, sub, mov):
    x = 24 + i * 330
    return f"""        - obj:
            styles: tarjeta
            scrollable: false
            x: {x}
            y: 72
            width: 314
            height: 372
            widgets:
              - label: {{id: {cid}_ic, x: 0, y: 4, text: "{IC['cctv']}", text_font: m64, text_color: "${{muted}}"}}
              - obj: {{id: {cid}_dot, x: 264, y: 12, width: 18, height: 18, radius: 9, bg_color: "${{muted}}", border_width: 0}}
              - label: {{x: 0, y: 112, text: "{nm}", text_font: f30}}
              - label: {{x: 0, y: 156, text: "{sub}", text_font: f18, text_color: "${{muted}}"}}
              - obj: {{x: 0, y: 214, width: 258, height: 2, bg_color: "${{line}}", border_width: 0, radius: 1}}
              - label: {{id: {cid}_s, x: 0, y: 240, text: "Sin datos", text_font: f22}}
              - label: {{id: {cid}_m, x: 0, y: 284, text: "{'Sin datos de movimiento' if mov else 'Sin sensor de movimiento'}", text_font: f18, text_color: "${{muted}}"}}
"""

PAGES = f'''
  pages:
    - id: pg_wifi
      on_load:
        - lvgl.widget.hide: dock
      on_unload:
        - lvgl.widget.show: dock
      widgets:
        - label: {{x: 56, y: 44, text: "{IC['wifi']}", text_font: m64, text_color: "${{accent}}"}}
        - label: {{x: 140, y: 56, text: "Panel de la casa", text_font: f30}}
        - label: {{x: 56, y: 150, text: "Todavía sin WiFi. Para configurarlo:", text_font: f22, text_color: "${{muted}}"}}
        - obj:
            styles: tarjeta
            scrollable: false
            x: 56
            y: 200
            width: 912
            height: 300
            widgets:
              - label: {{x: 8, y: 8, text: "1   Conecta el móvil a la red WiFi", text_font: f22, text_color: "${{muted}}"}}
              - label: {{x: 8, y: 40, text: "Panel Casa", text_font: f30, text_color: "${{accent}}"}}
              - label: {{x: 8, y: 100, text: "2   Introduce la clave", text_font: f22, text_color: "${{muted}}"}}
              - label: {{x: 8, y: 132, text: "${{ap_key}}", text_font: f30, text_color: "${{accent}}"}}
              - label: {{x: 8, y: 192, text: "3   Abre en el navegador", text_font: f22, text_color: "${{muted}}"}}
              - label: {{x: 8, y: 224, text: "192.168.4.1", text_font: f30, text_color: "${{accent}}"}}
        - label: {{x: 56, y: 524, text: "y elige tu WiFi de casa (2,4 GHz).", text_font: f18, text_color: "${{muted}}"}}

    # ------------------------------------------------------------ INICIO
    - id: pg_inicio
      widgets:
        - label: {{id: lbl_hora, x: 24, y: 6, text: "--:--", text_font: f110, text_color: "${{text}}"}}
        - label: {{id: lbl_fecha, x: 30, y: 128, text: "", text_font: f22, text_color: "${{muted}}"}}
        - obj:
            styles: tarjeta
            scrollable: false
            x: 600
            y: 20
            width: 400
            height: 132
            widgets:
              - label: {{id: lbl_wicon, x: 0, y: 4, text: "{IC['cloud']}", text_font: m64, text_color: "${{accent}}"}}
              - label: {{id: lbl_ext, x: 92, y: 0, text: "--°", text_font: f44}}
              - label: {{id: lbl_tiempo, x: 92, y: 54, text: "", text_font: f18, text_color: "${{muted}}"}}
              - label: {{id: lbl_int, x: 0, y: 84, text: "", text_font: f14, text_color: "${{muted}}"}}
{ac_card('salon', 'climate.aire_salon', 'Salón alto', 24, 0)}{ac_card('dorm', 'climate.aire_dormitorio', 'Dormitorio', 520, 1)}{scene(24, 'Me voy', 'exp', 'script.modo_fuera')}{scene(352, 'He llegado', 'imp', 'script.modo_casa')}{scene(680, 'Buenas noches', 'moon', 'script.buenas_noches')}
    # ------------------------------------------------------------ CASA 3D
    - id: pg_casa
      widgets:
        - obj:
            id: casa_view
            x: 0
            y: 0
            width: 1024
            height: 456
            bg_opa: TRANSP
            border_width: 0
            radius: 0
            pad_all: 0
            scrollable: false
            widgets:
              - image: {{id: lv_orbit, x: 0, y: 4, src: img_casa}}
        - bar: {{id: orbit_bar, x: 24, y: 450, width: 976, height: 6, radius: 3, min_value: 0, max_value: 100, value: 0, bg_color: "${{line}}", indicator: {{bg_color: "${{accent}}"}}}}
        - label: {{id: casa_cargando, x: 24, y: 16, text: "Cargando la casa en 3D…", text_font: f14, text_color: "${{text}}", bg_color: "${{card}}", bg_opa: 85%, pad_all: 10, radius: 14}}
        - button: {{x: 948, y: 16, width: 56, height: 56, radius: 28, bg_color: "${{card}}", bg_opa: 88%, widgets: [{{label: {{align: CENTER, text: "{IC['plus']}", text_font: m28}}}}], on_click: [{{script.execute: {{id: casa_zoom, mas: true}}}}]}}
        - button: {{x: 948, y: 80, width: 56, height: 56, radius: 28, bg_color: "${{card}}", bg_opa: 88%, widgets: [{{label: {{align: CENTER, text: "{IC['minus']}", text_font: m28}}}}], on_click: [{{script.execute: {{id: casa_zoom, mas: false}}}}]}}
        - button: {{x: 948, y: 144, width: 56, height: 56, radius: 28, bg_color: "${{card}}", bg_opa: 88%, widgets: [{{label: {{align: CENTER, text: "{IC['home']}", text_font: m28}}}}], on_click: [{{script.execute: casa_reset}}]}}
        - buttonmatrix:
            id: pisos
            x: 24
            y: 462
            width: 976
            height: 56
            bg_opa: TRANSP
            border_width: 0
            pad_all: 0
            pad_column: 10
            items: {{bg_color: "${{card}}", text_color: "${{text}}", text_font: f18, radius: 28, checked: {{bg_color: "${{accent}}", text_color: "${{accent_dk}}"}}}}
            one_checked: true
            rows:
              - buttons:
@@FLOORS@@
    # ------------------------------------------------------------ LUCES
    - id: pg_luces
      widgets:
        - label: {{x: 28, y: 14, text: "Luces y enchufes", text_font: f30}}
{"".join('        - label: {x: %d, y: %d, text: "%s", text_font: f18, text_color: "${muted}"}' % (rx, ry, rn) + chr(10) for rn, rx, ry in ROOMS)}{"".join(tile(*t) for t in TILES)}
    # ------------------------------------------------------------ CAMARAS
    - id: pg_camaras
      widgets:
        - label: {{x: 28, y: 20, text: "Cámaras", text_font: f30}}
{"".join(camcard(i, *c[:3], c[4]) for i, c in enumerate(CAMS))}        - label: {{x: 28, y: 462, text: "Estado y movimiento. Las imágenes se ven en la app de Home Assistant.", text_font: f14, text_color: "${{muted}}"}}

    # ------------------------------------------------------------ RED
    - id: pg_red
      widgets:
        - label: {{x: 28, y: 20, text: "Red y aparatos", text_font: f30}}
{"".join(netpill(i, n[2], n[3]) for i, n in enumerate(NET))}        - label: {{id: red_info, x: 28, y: 492, text: "", text_font: f14, text_color: "${{muted}}"}}
'''
floors = [("Toda la casa", "all"), ("Planta baja", "planta_baja"), ("Primera", "planta_primera"), ("Buhardilla", "buhardilla_y_terraza")]
fl = "".join('                  - {text: "%s", control: {checkable: true%s}, on_click: [{lambda: \'id(orbit_vi) = %d; id(orbit_want) = true; id(orbit_pos) = 0; id(orbit_set) = 0;\'}]}\n' % (t, ", checked: true" if i == 0 else "", i) for i, (t, f) in enumerate(floors))
PAGES = PAGES.replace("@@FLOORS@@\n", fl).replace("src: img_casa}}", "src: img_casa}}") if HOST else PAGES.replace("@@FLOORS@@\n", fl).replace("src: img_casa}", "src: img_ph}")

LVGL = f'''
lvgl:
  displays: [pantalla]
{"" if HOST else "  touchscreens: [tactil]"}
  buffer_size: 25%
  log_level: WARN
  bg_color: "${{bg}}"
  default_font: f18
  text_color: "${{text}}"
  on_idle:
    - timeout: 120s
      then:
        - lambda: |-
            // atenuar, nunca apagar
            id(set_brillo).execute(id(hb_noche).state ? 0.12f : 0.4f);
  theme:
    button:
      bg_color: "${{card2}}"
      radius: 16
      border_width: 0
      shadow_width: 0
      text_color: "${{text}}"
      pressed: {{bg_color: "${{accent}}", text_color: "${{accent_dk}}"}}
      checked: {{bg_color: "${{accent}}", text_color: "${{accent_dk}}"}}
    label:
      text_color: "${{text}}"
  style_definitions:
    - id: tarjeta
      bg_color: "${{card}}"
      bg_opa: COVER
      radius: 22
      border_width: 0
      pad_all: 14
      shadow_width: 24
      shadow_opa: 30%
      shadow_ofs_y: 6
      shadow_color: 0x000000
  top_layer:
    widgets:
      - obj:
          id: dock
          x: 0
          y: 520
          width: 1024
          height: 80
          bg_color: 0x0E0B09
          bg_opa: COVER
          border_width: 0
          radius: 0
          pad_all: 0
          widgets:
@@DOCK@@
{PAGES}
'''
dock_in = "\n".join(("          " + l if l.strip() else l) for l in dock.split("\n")).rstrip("\n")
LVGL = LVGL.replace("@@DOCK@@", dock_in)

MOCK = '''          id(t_ext).publish_state(14.2); id(t_int).publish_state(20.2);
          id(salon_obj).publish_state(23); id(salon_act).publish_state(21.6); id(salon_modo).publish_state("cool");
          id(dorm_obj).publish_state(21); id(dorm_act).publish_state(19.4); id(dorm_modo).publish_state("off");
          id(tiempo).publish_state("partlycloudy");
          const char* ts[8] = {"on","off","on","off","off","unavailable","on","on"};
          id(st_t0).publish_state(ts[0]); id(st_t1).publish_state(ts[1]); id(st_t2).publish_state(ts[2]); id(st_t3).publish_state(ts[3]);
          id(st_t4).publish_state(ts[4]); id(hum_deshum).publish_state(64); id(st_t5).publish_state(ts[5]); id(st_t6).publish_state(ts[6]); id(st_t7).publish_state(ts[7]);
          id(n_router).publish_state(true); id(n_mesh1).publish_state(true); id(n_mesh2).publish_state(true); id(n_mesh3).publish_state(false);
          id(n_bl1).publish_state(true); id(n_bl2).publish_state(true); id(n_cam).publish_state(true); id(n_cam2).publish_state(true);
          id(n_cam3).publish_state(true); id(n_pl1).publish_state(true); id(n_pl2).publish_state(true); id(n_pl3).publish_state(false);
          id(c_cam1_net).publish_state(true); id(c_cam2_net).publish_state(true); id(c_cam3_net).publish_state(false);
          lv_label_set_text(id(lbl_hora), "19:42"); lv_label_set_text(id(lbl_fecha), "Miércoles, 2 de diciembre"); lv_label_set_text(id(red_info), "Señal WiFi del panel: -52 dBm");
          id(c_cam1_mov).publish_state(false); id(c_cam3_mov).publish_state(true);'''

body = HEAD_COMMON + GLOBALS + (HW_HOST.replace("@@MOCK@@", MOCK) if HOST else HW_P4) + API + SCRIPTS + sens + txt + bins + IMG + FONTS + LVGL
open(OUT, "w").write(body)
