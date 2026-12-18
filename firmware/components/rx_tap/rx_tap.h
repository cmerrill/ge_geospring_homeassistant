#pragma once

#include "esphome/core/component.h"
#include "esphome/core/defines.h"
#include "esphome/components/uart/uart.h"

namespace esphome {
namespace rx_tap {

// Copies UART RX bytes, raw, to one TCP client and/or USB Serial/JTAG.
// A new TCP client replaces the old one. Never writes to the UART.
class RxTap : public Component, public uart::UARTDevice {
 public:
  void set_tcp_port(uint16_t port) { this->tcp_port_ = port; }
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::AFTER_WIFI; }

  bool has_client() const { return this->client_ >= 0; }
  uint32_t get_rx_bytes() const { return this->rx_bytes_; }
  uint32_t get_rx_last_ms() const { return this->rx_last_ms_; }
  uint32_t get_dropped() const { return this->dropped_; }

 protected:
  void send_tcp_(const uint8_t *data, size_t len);
  void send_usb_(const uint8_t *data, size_t len);
  void close_client_();

  uint16_t tcp_port_{0};
  int listen_{-1};
  int client_{-1};
  bool usb_ok_{false};
  uint32_t rx_bytes_{0};
  uint32_t rx_last_ms_{0};
  uint32_t dropped_{0};
  uint8_t buf_[512];
};

}  // namespace rx_tap
}  // namespace esphome
