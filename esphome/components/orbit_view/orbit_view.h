#pragma once
// Frames de orbita JPEG precargados en PSRAM y decodificados con el decodificador JPEG por HARDWARE del ESP32-P4
// (esp_driver_jpeg) sobre un unico buffer RGB565 que LVGL muestra como imagen.
#include "esphome/core/component.h"
#include <atomic>
#include <string>
#include <vector>
extern "C" {
#include "driver/jpeg_decode.h"
}
#include "lvgl.h"

namespace esphome::orbit_view {

struct Frame {
  uint8_t *data{nullptr};
  uint32_t size{0};
};
using FrameSet = std::vector<Frame>;

class OrbitView : public Component {
 public:
  void setup() override;
  void loop() override;
  float get_setup_priority() const override { return setup_priority::LATE; }
  void set_frames(int n) { this->n_ = n; }
  void set_size(int w, int h) { this->w_ = w; this->h_ = h; }
  void set_selftest(bool v) { this->selftest_ = v; }
  void set_bgr(bool v) { this->bgr_ = v; }

  // Descarga (en una tarea) los 2 juegos de frames: <prefix0>NN.jpg (normal) y <prefix1>NN.jpg (zoom). El juego anterior se
  // conserva hasta que el nuevo esta completo; si falla se queda el anterior.
  void load(const std::string &prefix0, const std::string &prefix1);
  bool loading() const { return this->loading_.load(); }
  bool ready() const { return this->ready_; }
  bool failed() const { return this->failed_.load(); }
  int progress() const;  // 0..100
  int frame_count() const { return this->n_; }
  // Decodifica el frame idx del juego (0 normal, 1 zoom) en el buffer; devuelve microsegundos o -1.
  int show(int set, int idx);
  const lv_image_dsc_t *dsc() const { return &this->dsc_; }
  uint32_t last_decode_us() const { return this->last_us_; }

 protected:
  static void task_(void *arg);
  bool download_(const std::string &url, Frame &out);
  void free_set_(FrameSet &s);
  void self_test_();

  int n_{24}, w_{1024}, h_{448};
  bool selftest_{false}, bgr_{false}, ready_{false};
  jpeg_decoder_handle_t dec_{nullptr};
  uint8_t *out_{nullptr};
  size_t out_size_{0};
  lv_image_dsc_t dsc_{};
  FrameSet cur_[2], pend_[2];
  std::string p0_, p1_;
  std::atomic<bool> loading_{false}, failed_{false}, done_{false};
  std::atomic<int> got_{0};
  uint32_t last_us_{0};
  bool test_done_{false};
};

}  // namespace esphome::orbit_view
