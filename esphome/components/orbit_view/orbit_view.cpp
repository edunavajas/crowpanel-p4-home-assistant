#include "orbit_view.h"
#include "esphome/core/log.h"
#include "esp_http_client.h"
#include "esp_timer.h"
#include "esp_heap_caps.h"
#include <cstring>
#include <algorithm>

namespace esphome::orbit_view {
static const char *const TAG = "orbit";

void OrbitView::setup() {
  jpeg_decode_engine_cfg_t ecfg = {.intr_priority = 0, .timeout_ms = 200};
  esp_err_t e = jpeg_new_decoder_engine(&ecfg, &this->dec_);
  if (e != ESP_OK) {
    ESP_LOGE(TAG, "jpeg_new_decoder_engine fallo: %s", esp_err_to_name(e));
    this->mark_failed();
    return;
  }
  jpeg_decode_memory_alloc_cfg_t mc = {.buffer_direction = JPEG_DEC_ALLOC_OUTPUT_BUFFER};
  this->out_ = (uint8_t *) jpeg_alloc_decoder_mem((size_t) this->w_ * this->h_ * 2, &mc, &this->out_size_);
  if (this->out_ == nullptr) {
    ESP_LOGE(TAG, "sin memoria para el buffer de salida");
    this->mark_failed();
    return;
  }
  memset(this->out_, 0, this->out_size_);
  memset(&this->dsc_, 0, sizeof(this->dsc_));
  this->dsc_.header.magic = LV_IMAGE_HEADER_MAGIC;
  this->dsc_.header.cf = LV_COLOR_FORMAT_RGB565;
  this->dsc_.header.w = this->w_;
  this->dsc_.header.h = this->h_;
  this->dsc_.header.stride = this->w_ * 2;
  this->dsc_.data_size = (uint32_t) this->w_ * this->h_ * 2;
  this->dsc_.data = this->out_;
  ESP_LOGI(TAG, "decodificador JPEG hardware listo, buffer %ux%u RGB565 (%u KB)", this->w_, this->h_, (unsigned) (this->out_size_ / 1024));
}

void OrbitView::free_set_(FrameSet &s) {
  for (auto &f : s)
    if (f.data) heap_caps_free(f.data);
  s.clear();
}

int OrbitView::progress() const {
  int total = this->n_ * 2;
  return total ? std::min(100, this->got_.load() * 100 / total) : 0;
}

void OrbitView::load(const std::string &prefix0, const std::string &prefix1) {
  if (this->is_failed() || this->loading_.exchange(true)) return;
  this->p0_ = prefix0;
  this->p1_ = prefix1;
  this->got_ = 0;
  this->failed_ = false;
  this->done_ = false;
  if (xTaskCreate(&OrbitView::task_, "orbit_dl", 8192, this, 2, nullptr) != pdPASS) this->loading_ = false;
}

void OrbitView::task_(void *arg) {
  auto *self = static_cast<OrbitView *>(arg);
  bool ok = true;
  for (int s = 0; s < 2 && ok; s++) {
    self->pend_[s].clear();
    for (int i = 0; i < self->n_ && ok; i++) {
      char num[16];
      snprintf(num, sizeof(num), "%02d.jpg", i);
      Frame f;
      ok = self->download_((s == 0 ? self->p0_ : self->p1_) + num, f);
      if (ok) {
        self->pend_[s].push_back(f);
        self->got_++;
      }
    }
  }
  if (!ok) {
    for (auto &s : self->pend_) self->free_set_(s);
    self->failed_ = true;
  }
  self->done_ = true;
  vTaskDelete(nullptr);
}

bool OrbitView::download_(const std::string &url, Frame &out) {
  esp_http_client_config_t cfg = {};
  cfg.url = url.c_str();
  cfg.timeout_ms = 8000;
  cfg.buffer_size = 2048;
  esp_http_client_handle_t c = esp_http_client_init(&cfg);
  if (!c) return false;
  bool ok = false;
  if (esp_http_client_open(c, 0) == ESP_OK) {
    int len = esp_http_client_fetch_headers(c);
    int st = esp_http_client_get_status_code(c);
    if (st == 200 && len > 0 && len < 600000) {
      jpeg_decode_memory_alloc_cfg_t mc = {.buffer_direction = JPEG_DEC_ALLOC_INPUT_BUFFER};
      size_t asz = 0;
      uint8_t *buf = (uint8_t *) jpeg_alloc_decoder_mem(len, &mc, &asz);
      if (buf) {
        int got = 0;
        while (got < len) {
          int r = esp_http_client_read(c, (char *) buf + got, len - got);
          if (r <= 0) break;
          got += r;
        }
        if (got == len) {
          out.data = buf;
          out.size = len;
          ok = true;
        } else {
          heap_caps_free(buf);
        }
      }
    }
  }
  esp_http_client_close(c);
  esp_http_client_cleanup(c);
  return ok;
}

int OrbitView::show(int set, int idx) {
  if (this->dec_ == nullptr || set < 0 || set > 1) return -1;
  auto &fs = this->cur_[set];
  if (idx < 0 || idx >= (int) fs.size()) return -1;
  jpeg_decode_cfg_t dc = {};
  dc.output_format = JPEG_DECODE_OUT_FORMAT_RGB565;
  dc.rgb_order = this->bgr_ ? JPEG_DEC_RGB_ELEMENT_ORDER_BGR : JPEG_DEC_RGB_ELEMENT_ORDER_RGB;
  dc.conv_std = JPEG_YUV_RGB_CONV_STD_BT601;
  uint32_t outsz = 0;
  int64_t t0 = esp_timer_get_time();
  esp_err_t e = jpeg_decoder_process(this->dec_, &dc, fs[idx].data, fs[idx].size, this->out_, this->out_size_, &outsz);
  if (e == ESP_OK) {
    // El decodificador entrega las palabras RGB565 con los bytes invertidos respecto a lo que lee LVGL (comprobado con
    // pixeles de referencia): se intercambian los dos bytes de cada pixel.
    uint32_t *w32 = (uint32_t *) this->out_;
    size_t n32 = ((size_t) this->w_ * this->h_) / 2;
    for (size_t i = 0; i < n32; i++) {
      uint32_t v = w32[i];
      w32[i] = ((v & 0x00FF00FFu) << 8) | ((v >> 8) & 0x00FF00FFu);
    }
  }
  this->last_us_ = (uint32_t) (esp_timer_get_time() - t0);
  if (e != ESP_OK) {
    ESP_LOGW(TAG, "decodificacion fallo: %s", esp_err_to_name(e));
    return -1;
  }
  return (int) this->last_us_;
}

void OrbitView::loop() {
  if (this->done_.load()) {  // intercambio en el hilo principal
    this->done_ = false;
    if (!this->failed_.load()) {
      for (int s = 0; s < 2; s++) {
        this->free_set_(this->cur_[s]);
        this->cur_[s] = std::move(this->pend_[s]);
        this->pend_[s].clear();
      }
      this->ready_ = true;
      ESP_LOGI(TAG, "juego de frames cargado: 2 x %d, PSRAM libre %u KB", this->n_,
               (unsigned) (heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
    } else {
      ESP_LOGW(TAG, "carga de frames fallida (se conserva el juego anterior)");
    }
    this->loading_ = false;
    if (this->selftest_ && this->ready_ && !this->test_done_) this->self_test_();
  }
}

void OrbitView::self_test_() {
  this->test_done_ = true;
  uint64_t tot = 0; uint32_t mn = 1u << 30, mx = 0; int n = 0;
  for (int pass = 0; pass < 3; pass++)
    for (int i = 0; i < (int) this->cur_[0].size(); i++) {
      int us = this->show(0, i);
      if (us < 0) continue;
      tot += us; mn = std::min<uint32_t>(mn, us); mx = std::max<uint32_t>(mx, us); n++;
    }
  if (!n) { ESP_LOGE(TAG, "AUTOTEST: ninguna decodificacion valida"); return; }
  ESP_LOGI(TAG, "AUTOTEST decodificacion HW %dx%d: %d frames, min=%u us, media=%u us, max=%u us => %.1f fps (solo decodificar)",
           this->w_, this->h_, n, mn, (unsigned) (tot / n), mx, 1e6f * n / (float) tot);
  this->show(0, 0);
  const uint16_t *px = (const uint16_t *) this->out_;
  ESP_LOGI(TAG, "AUTOTEST pixeles frame0 (tras intercambio de bytes, comparar con R-high): (480,56)=0x%04x (640,368)=0x%04x (700,200)=0x%04x (400,150)=0x%04x bgr=%d", px[56 * this->w_ + 480],
           px[368 * this->w_ + 640], px[200 * this->w_ + 700], px[150 * this->w_ + 400], (int) this->bgr_);
}

}  // namespace esphome::orbit_view
