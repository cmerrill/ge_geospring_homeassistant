#include "rx_tap.h"
#include "esphome/core/hal.h"
#include "esphome/core/log.h"

#include <algorithm>
#include <cerrno>

#ifdef USE_RX_TAP_TCP
#include <fcntl.h>
#include <lwip/sockets.h>
#endif
#ifdef USE_RX_TAP_USB
#include <driver/usb_serial_jtag.h>
#endif

namespace esphome {
namespace rx_tap {

static const char *const TAG = "rx_tap";

void RxTap::setup() {
#ifdef USE_RX_TAP_USB
  // The logger is off (baud_rate: 0), so this driver owns the USB port.
  usb_serial_jtag_driver_config_t cfg{};
  cfg.rx_buffer_size = 256;
  cfg.tx_buffer_size = 4096;
  this->usb_ok_ = usb_serial_jtag_driver_install(&cfg) == ESP_OK;
  if (!this->usb_ok_) {
    ESP_LOGE(TAG, "USB Serial/JTAG driver install failed");
  }
#endif
#ifdef USE_RX_TAP_TCP
  this->listen_ = ::socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
  if (this->listen_ < 0) {
    ESP_LOGE(TAG, "socket() failed: %d", errno);
    this->mark_failed();
    return;
  }
  int one = 1;
  ::setsockopt(this->listen_, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
  struct sockaddr_in addr = {};
  addr.sin_family = AF_INET;
  addr.sin_addr.s_addr = htonl(INADDR_ANY);
  addr.sin_port = htons(this->tcp_port_);
  if (::bind(this->listen_, (struct sockaddr *) &addr, sizeof(addr)) < 0 || ::listen(this->listen_, 1) < 0) {
    ESP_LOGE(TAG, "bind/listen on port %u failed: %d", this->tcp_port_, errno);
    ::close(this->listen_);
    this->listen_ = -1;
    this->mark_failed();
    return;
  }
  ::fcntl(this->listen_, F_SETFL, ::fcntl(this->listen_, F_GETFL, 0) | O_NONBLOCK);
#endif
}

void RxTap::close_client_() {
#ifdef USE_RX_TAP_TCP
  if (this->client_ >= 0) {
    ::close(this->client_);
    this->client_ = -1;
    ESP_LOGI(TAG, "Client disconnected");
  }
#endif
}

void RxTap::send_tcp_(const uint8_t *data, size_t len) {
#ifdef USE_RX_TAP_TCP
  if (this->client_ < 0)
    return;
  size_t sent = 0;
  while (sent < len) {
    ssize_t w = ::send(this->client_, data + sent, len - sent, 0);
    if (w > 0) {
      sent += w;
    } else if (w < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
      this->dropped_ += len - sent;
      ESP_LOGW(TAG, "TCP send buffer full, dropped %u bytes", (unsigned) (len - sent));
      return;
    } else {
      this->close_client_();
      return;
    }
  }
#endif
}

void RxTap::send_usb_(const uint8_t *data, size_t len) {
#ifdef USE_RX_TAP_USB
  if (!this->usb_ok_)
    return;
  // Timeout 0: never block. With no host reading, the buffer fills and the
  // bytes are dropped.
  int w = usb_serial_jtag_write_bytes(data, len, 0);
  if (w < (int) len)
    this->dropped_ += len - std::max(w, 0);
#endif
}

void RxTap::loop() {
#ifdef USE_RX_TAP_TCP
  if (this->listen_ >= 0) {
    // Accept a new client. It replaces the current one.
    int c = ::accept(this->listen_, nullptr, nullptr);
    if (c >= 0) {
      this->close_client_();
      ::fcntl(c, F_SETFL, ::fcntl(c, F_GETFL, 0) | O_NONBLOCK);
      int one = 1;
      ::setsockopt(c, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
      this->client_ = c;
      ESP_LOGI(TAG, "Client connected");
    }
  }
  // Discard anything the client sends. Detect a closed connection.
  if (this->client_ >= 0) {
    uint8_t junk[64];
    ssize_t n = ::recv(this->client_, junk, sizeof(junk), 0);
    if (n == 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK)) {
      this->close_client_();
    }
  }
#endif

  // Drain the UART even with no reader, so the counter and LED stay live.
  size_t avail = this->available();
  while (avail > 0) {
    size_t len = std::min(avail, sizeof(this->buf_));
    if (!this->read_array(this->buf_, len))
      break;
    this->rx_bytes_ += len;
    this->rx_last_ms_ = millis();
    this->send_tcp_(this->buf_, len);
    this->send_usb_(this->buf_, len);
    avail = this->available();
  }
}

void RxTap::dump_config() {
  ESP_LOGCONFIG(TAG, "RX tap (receive-only):");
#ifdef USE_RX_TAP_TCP
  ESP_LOGCONFIG(TAG, "  TCP port: %u", this->tcp_port_);
#endif
#ifdef USE_RX_TAP_USB
  ESP_LOGCONFIG(TAG, "  USB: raw");
#endif
}

}  // namespace rx_tap
}  // namespace esphome
