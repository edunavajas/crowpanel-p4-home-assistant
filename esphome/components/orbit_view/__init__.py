import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import esp32
from esphome.const import CONF_ID

CODEOWNERS = []
DEPENDENCIES = ["esp32", "network"]

orbit_ns = cg.esphome_ns.namespace("orbit_view")
OrbitView = orbit_ns.class_("OrbitView", cg.Component)

CONF_FRAMES = "frames"
CONF_WIDTH = "width"
CONF_HEIGHT = "height"
CONF_SELFTEST = "selftest"
CONF_BGR = "bgr"

CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(OrbitView),
        cv.Optional(CONF_FRAMES, default=24): cv.int_range(4, 72),
        cv.Optional(CONF_WIDTH, default=1024): cv.int_range(16, 2048),
        cv.Optional(CONF_HEIGHT, default=448): cv.int_range(16, 1024),
        cv.Optional(CONF_SELFTEST, default=False): cv.boolean,
        cv.Optional(CONF_BGR, default=False): cv.boolean,
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_frames(config[CONF_FRAMES]))
    cg.add(var.set_size(config[CONF_WIDTH], config[CONF_HEIGHT]))
    cg.add(var.set_selftest(config[CONF_SELFTEST]))
    cg.add(var.set_bgr(config[CONF_BGR]))
    esp32.include_builtin_idf_component("esp_driver_jpeg")
    esp32.include_builtin_idf_component("esp_http_client")
