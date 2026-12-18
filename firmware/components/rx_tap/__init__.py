"""rx_tap: copy UART RX bytes, raw, to a TCP client and/or the native USB port.

Receive-only. It never writes to the UART. Data from a TCP client is read
and discarded.

  tcp_port: 6638   one TCP client at a time (needs wifi)
  usb: true        raw bytes on USB Serial/JTAG (needs logger baud_rate: 0,
                   so log text does not mix into the stream)
"""
import esphome.codegen as cg
import esphome.config_validation as cv
import esphome.final_validate as fv
from esphome.components import uart
from esphome.const import CONF_BAUD_RATE, CONF_ID

CONF_TCP_PORT = "tcp_port"
CONF_USB = "usb"

DEPENDENCIES = ["uart"]

rx_tap_ns = cg.esphome_ns.namespace("rx_tap")
RxTap = rx_tap_ns.class_("RxTap", cg.Component, uart.UARTDevice)


def _need_output(config):
    if CONF_TCP_PORT not in config and not config[CONF_USB]:
        raise cv.Invalid("Set tcp_port, usb: true, or both")
    return config


CONFIG_SCHEMA = cv.All(
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(RxTap),
            cv.Optional(CONF_TCP_PORT): cv.port,
            cv.Optional(CONF_USB, default=False): cv.boolean,
        }
    )
    .extend(cv.COMPONENT_SCHEMA)
    .extend(uart.UART_DEVICE_SCHEMA),
    _need_output,
)


def _final_validate(config):
    full = fv.full_config.get()
    if CONF_TCP_PORT in config and "wifi" not in full:
        raise cv.Invalid("tcp_port needs wifi")
    if config[CONF_USB] and full.get("logger", {}).get(CONF_BAUD_RATE, 1) != 0:
        raise cv.Invalid("usb: true needs logger baud_rate: 0 (logs would mix into the stream)")


FINAL_VALIDATE_SCHEMA = _final_validate


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await uart.register_uart_device(var, config)
    if CONF_TCP_PORT in config:
        cg.add_define("USE_RX_TAP_TCP")
        cg.add(var.set_tcp_port(config[CONF_TCP_PORT]))
    if config[CONF_USB]:
        cg.add_define("USE_RX_TAP_USB")
