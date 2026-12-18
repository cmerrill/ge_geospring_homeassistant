"""Listen to a GEA3 line through a USB-UART adapter, decode it and log it.

    python tools/gea_sniff.py COM5                  # live capture, 230400 8N1
    python tools/gea_sniff.py COM5 --label pin4     # tag the log
    python tools/gea_sniff.py COM5 --changes-only   # hide ERD values that repeat
    python tools/gea_sniff.py socket://IP:6638      # probe firmware over Wi-Fi
    python tools/gea_sniff.py --from-file raw.bin   # decode an earlier raw capture
    python tools/gea_sniff.py --selftest            # check the decoder, no hardware

Needs pyserial (`pip install pyserial`). It is receive-only: it never writes
to the port. Wire the adapter RX and GND only. Never connect adapter TX.

Framing follows esphome-gea (`gea.cpp`):
    E2 DEST LEN SRC PAYLOAD... CRC_MSB CRC_LSB E3
E0 escapes the next byte. A lone E1 outside a frame is an ACK. The CRC is
CRC-16, polynomial 0x1021, seed 0x1021, over DEST..PAYLOAD (unescaped).
Address and ERD names are hints. Forum claims are marked with "?".

Writes two files in build/ (gitignored): a decoded text log and a raw binary
capture that --from-file can replay.
"""
import argparse
import datetime
import glob
import os
import re
import struct
import sys
import time
from collections import Counter

STX, ETX, ESC, ACK = 0xE2, 0xE3, 0xE0, 0xE1
SEED = 0x1021
RX_FRAME_MAX = 300

CMDS = {
    0xA0: "READ_REQ", 0xA1: "READ_RESP", 0xA2: "WRITE_REQ", 0xA3: "WRITE_RESP",
    0xA4: "SUBSCRIBE_ALL_REQ", 0xA5: "SUBSCRIBE_ALL_RESP", 0xA6: "PUBLICATION",
    0xA7: "PUBLICATION_ACK", 0xA8: "HOST_STARTUP", 0xF0: "GEA2_READ",
    0xF1: "GEA2_WRITE",
}

# Hints only. "?" marks a forum claim or a guess.
ADDRS = {
    0xC0: "heater main control?",
    0x6F: "CTA-2045 module?",
    0xBB: "esphome-gea default source",
    0xBF: "Wi-Fi module?",
    0xFF: "broadcast",
}


def addr_name(a):
    n = ADDRS.get(a)
    if n is None and 0xB0 <= a <= 0xBF:
        n = "Wi-Fi range 0xB_?"
    return "0x%02X%s" % (a, " (%s)" % n if n else "")


def crc16(data):
    crc = SEED
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def load_erd_table():
    """Parse erd_table.h from the pinned esphome-gea checkout, if present."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pat = os.path.join(root, "firmware", ".esphome", "external_components",
                       "*", "components", "gea", "erd_table.h")
    table = {}
    for path in glob.glob(pat):
        with open(path, encoding="utf8", errors="replace") as f:
            for m in re.finditer(
                    r'\{0x([0-9A-Fa-f]{4}),\s*"([^"]*)",\s*"([^"]*)",\s*"([^"]*)"\}',
                    f.read()):
                table[int(m.group(1), 16)] = (m.group(2), m.group(3))
        if table:
            break
    return table


ERDS = load_erd_table()


def hexs(b):
    return " ".join("%02X" % x for x in b)


def decode_value(erd, data):
    name, typ = ERDS.get(erd, (None, None))
    txt = hexs(data)
    if typ:
        widths = {"u8": 1, "i8": 1, "u16": 2, "i16": 2, "u32": 4, "i32": 4,
                  "enum": 1, "bool": 1}
        w = widths.get(typ)
        if w and len(data) == w:
            signed = typ.startswith("i")
            v = int.from_bytes(data, "big", signed=signed)
            txt = "%d (0x%s)" % (v, data.hex().upper())
        elif typ == "string" and data:
            s = bytes(data).split(b"\0")[0].decode("ascii", "replace")
            txt = '"%s"' % s
    return name, typ, txt


class FrameParser:
    """Same state machine as esphome-gea. Yields ('ack',) or ('frame', body)."""

    def __init__(self):
        self.state = "IDLE"
        self.buf = bytearray()

    def feed(self, byte):
        if self.state == "IDLE":
            if byte == STX:
                self.state = "IN"
                self.buf.clear()
            elif byte == ACK:
                return ("ack", None)
            return None
        if self.state == "IN":
            if byte == STX:  # resync
                self.buf.clear()
            elif byte == ETX:
                body = bytes(self.buf)
                self.state = "IDLE"
                self.buf.clear()
                return ("frame", body)
            elif len(self.buf) >= RX_FRAME_MAX:
                self.state = "IDLE"
                self.buf.clear()
                return ("overflow", None)
            elif byte == ESC:
                self.state = "ESC"
            else:
                self.buf.append(byte)
            return None
        self.buf.append(byte)  # ESC state
        self.state = "IN"
        return None


class Decoder:
    def __init__(self, changes_only=False):
        self.changes_only = changes_only
        self.last = {}  # (src, erd) -> data
        self.flows = Counter()  # (src, dest, cmdname) -> n
        self.erds_seen = {}  # erd -> last data
        self.addrs = Counter()
        self.acks = 0
        self.frames = 0
        self.crc_bad = 0
        self.len_bad = 0
        self.short = 0
        self.overflow = 0
        self.bytes = 0

    def describe(self, body):
        """Return (header_line, [detail lines])."""
        if len(body) < 6:
            self.short += 1
            return "SHORT frame (%d bytes): %s" % (len(body), hexs(body)), []
        dest, ln, src = body[0], body[1], body[2]
        payload = body[3:-2]
        rx_crc = (body[-2] << 8) | body[-1]
        ok = rx_crc == crc16(body[:-2])
        flags = []
        if not ok:
            self.crc_bad += 1
            flags.append("CRC BAD (got %04X, want %04X)" % (rx_crc, crc16(body[:-2])))
        if ln != len(body) + 2:
            self.len_bad += 1
            flags.append("LEN %d != %d" % (ln, len(body) + 2))
        self.frames += 1
        self.addrs[src] += 1
        self.addrs[dest] += 1
        cmd = payload[0]
        cname = CMDS.get(cmd, "CMD_0x%02X" % cmd)
        self.flows[(src, dest, cname)] += 1
        head = "%s -> %s  %s%s" % (addr_name(src), addr_name(dest), cname,
                                   ("  !! " + "; ".join(flags)) if flags else "")
        det = []
        p = payload
        try:
            if cmd == 0xA0 and len(p) >= 4:
                e = (p[2] << 8) | p[3]
                det.append("req_id=%d  read %s" % (p[1], self.erd_label(e)))
            elif cmd == 0xA1 and len(p) >= 6:
                e = (p[3] << 8) | p[4]
                res = p[2]
                if res:
                    det.append("req_id=%d  result=0x%02X (failed)  %s"
                               % (p[1], res, self.erd_label(e)))
                else:
                    size = p[5]
                    det.append("req_id=%d  %s" % (p[1], self.erd_value(src, e, p[6:6 + size])))
            elif cmd == 0xA2 and len(p) >= 5:
                e = (p[2] << 8) | p[3]
                det.append("req_id=%d  write %s" % (p[1], self.erd_value(src, e, p[5:5 + p[4]], False)))
            elif cmd == 0xA3 and len(p) >= 5:
                e = (p[3] << 8) | p[4]
                det.append("req_id=%d  result=0x%02X  %s" % (p[1], p[2], self.erd_label(e)))
            elif cmd == 0xA4 and len(p) >= 3:
                det.append("req_id=%d  type=0x%02X (%s)" % (
                    p[1], p[2], "add" if p[2] == 0 else "retain/keep-alive" if p[2] == 1 else "?"))
            elif cmd == 0xA5 and len(p) >= 3:
                det.append("req_id=%d  result=0x%02X%s" % (p[1], p[2], "" if p[2] == 0 else " (rejected)"))
            elif cmd == 0xA6 and len(p) >= 4:
                ctx, rid, n = p[1], p[2], p[3]
                det.append("context=%d req_id=%d  %d ERD(s)" % (ctx, rid, n))
                off = 4
                for _ in range(n):
                    if off + 3 > len(p):
                        det.append("  (truncated)")
                        break
                    e = (p[off] << 8) | p[off + 1]
                    size = p[off + 2]
                    data = p[off + 3:off + 3 + size]
                    off += 3 + size
                    line = self.erd_value(src, e, data)
                    if line:
                        det.append("  " + line)
            elif cmd == 0xA7 and len(p) >= 3:
                det.append("context=%d req_id=%d" % (p[1], p[2]))
            else:
                det.append("payload: " + hexs(p))
        except IndexError:
            det.append("payload (unparsed): " + hexs(p))
        return head, det

    def erd_label(self, e):
        n = ERDS.get(e, (None, None))[0]
        return "ERD 0x%04X%s" % (e, " %s" % n if n else "")

    def erd_value(self, src, e, data, track=True):
        name, typ, txt = decode_value(e, bytes(data))
        if track:
            self.erds_seen[e] = bytes(data)
            key = (src, e)
            same = self.last.get(key) == bytes(data)
            self.last[key] = bytes(data)
            if self.changes_only and same:
                return ""
        return "%s = %s%s" % (self.erd_label(e), txt, "  [%s]" % typ if typ else "")

    def summary(self):
        out = ["", "=== Summary ===",
               "bytes: %d   frames: %d   ACKs: %d   bad CRC: %d   bad LEN: %d   short: %d   overflow: %d"
               % (self.bytes, self.frames, self.acks, self.crc_bad, self.len_bad,
                  self.short, self.overflow)]
        if self.addrs:
            out.append("addresses seen: " + ", ".join(
                "%s x%d" % (addr_name(a), n) for a, n in sorted(self.addrs.items())))
        if self.flows:
            out.append("flows (src -> dest, command):")
            for (s, d, c), n in sorted(self.flows.items()):
                out.append("  0x%02X -> 0x%02X  %-20s x%d" % (s, d, c, n))
        if self.erds_seen:
            out.append("ERDs seen (%d):" % len(self.erds_seen))
            for e in sorted(self.erds_seen):
                _, _, txt = decode_value(e, self.erds_seen[e])
                out.append("  %s = %s" % (self.erd_label(e), txt))
        out.append("")
        out.append(verdict(self))
        return "\n".join(out)


def verdict(d):
    if d.bytes == 0:
        return ("VERDICT: no bytes received. Check wiring, the port, the baud rate "
                "and that the adapter RX is on the right pin (try the other of pins 4/5).")
    if d.frames == 0:
        return ("VERDICT: bytes but no valid frames. Check 230400 baud, 8N1, the voltage "
                "divider and logic polarity. Bytes that look bit-inverted mean the line is inverted.")
    seen = set(d.addrs)
    lines = []
    if 0xC0 in seen:
        lines.append("Frames involve 0xC0 (heater main control?). The heater's link is visible "
                     "on this pin. This is the result docs/accessory-port-test.md wants.")
    if 0x6F in seen:
        lines.append("Frames involve 0x6F (CTA-2045 module?). The module's traffic is visible.")
    if not lines:
        lines.append("Valid frames seen, but no 0xC0 or 0x6F. Read the address list above.")
    if d.crc_bad:
        lines.append("Some CRCs failed. That can mean noise, a wrong divider or mixed traffic.")
    return "VERDICT (a hint, not proof): " + " ".join(lines)


class Out:
    def __init__(self, path):
        self.f = open(path, "w", encoding="utf8") if path else None

    def p(self, s=""):
        print(s)
        if self.f:
            self.f.write(s + "\n")
            self.f.flush()

    def close(self):
        if self.f:
            self.f.close()


def run_stream(read_chunks, dec, out, raw_file=None):
    parser = FrameParser()
    t0 = time.time()
    try:
        for chunk in read_chunks():
            if raw_file and chunk:
                raw_file.write(chunk)
                raw_file.flush()
            for b in chunk:
                dec.bytes += 1
                ev = parser.feed(b)
                if not ev:
                    continue
                t = "+%8.3fs" % (time.time() - t0)
                if ev[0] == "ack":
                    dec.acks += 1
                    out.p("[%s] ACK (E1)" % t)
                elif ev[0] == "overflow":
                    dec.overflow += 1
                    out.p("[%s] frame too long, resynchronising" % t)
                else:
                    head, det = dec.describe(ev[1])
                    det = [x for x in det if x]
                    if dec.changes_only and not det and ev[1] and len(ev[1]) > 3 and ev[1][3] == 0xA6:
                        continue
                    out.p("[%s] %s" % (t, head))
                    for line in det:
                        out.p("            " + line)
                    out.p("            raw: E2 %s E3" % hexs(ev[1]))
    except KeyboardInterrupt:
        pass


def selftest():
    def frame(dest, src, payload):
        inner = bytes([dest, 7 + len(payload), src]) + bytes(payload)
        c = crc16(inner)
        inner += bytes([c >> 8, c & 0xFF])
        esc = bytearray()
        for b in inner:
            if 0xE0 <= b <= 0xE3:
                esc.append(ESC)
            esc.append(b)
        return bytes([STX]) + bytes(esc) + bytes([ETX])

    stream = b"\xE1"
    stream += frame(0xBB, 0xC0, [0xA6, 0x01, 0x07, 0x02,
                                 0x40, 0x24, 0x02, 0x00, 0x78,       # setpoint 120
                                 0x40, 0x20, 0x01, 0xE2])            # needs escaping
    stream += frame(0xC0, 0xBB, [0xA4, 0x05, 0x00])
    bad = bytearray(frame(0xBB, 0xC0, [0xA5, 0x05, 0x00]))
    bad[-3] ^= 0xFF
    stream += bytes(bad)
    dec = Decoder()
    out = Out(None)
    run_stream(lambda: [stream], dec, out)
    ok = (dec.frames == 3 and dec.acks == 1 and dec.crc_bad == 1
          and dec.erds_seen.get(0x4024) == b"\x00\x78"
          and dec.erds_seen.get(0x4020) == b"\xE2")
    out.p(dec.summary())
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("port", nargs="?",
                    help="serial port (COM5, /dev/ttyUSB0) or socket://IP:6638")
    ap.add_argument("--baud", type=int, default=230400, help="default 230400 (GEA3)")
    ap.add_argument("--label", default="", help="tag for the log, e.g. pin4 or idle")
    ap.add_argument("--changes-only", action="store_true",
                    help="hide ERD values that did not change since the last frame from that source")
    ap.add_argument("--from-file", help="decode a raw capture instead of a live port")
    ap.add_argument("--log-dir", default=None, help="default: build/ in the repo")
    ap.add_argument("--no-log", action="store_true", help="do not write files")
    ap.add_argument("--selftest", action="store_true", help="check the decoder and exit")
    a = ap.parse_args()

    if a.selftest:
        return selftest()
    if not a.port and not a.from_file:
        ap.error("give a serial port, or --from-file, or --selftest")

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    logdir = a.log_dir or os.path.join(root, "build")
    base = "gea-sniff-%s%s" % (stamp, ("-" + re.sub(r"\W+", "_", a.label)) if a.label else "")
    log_path = raw_path = None
    if not a.no_log and not a.from_file:
        os.makedirs(logdir, exist_ok=True)
        log_path = os.path.join(logdir, base + ".log")
        raw_path = os.path.join(logdir, base + ".bin")
    out = Out(log_path)
    dec = Decoder(a.changes_only)
    out.p("GEA3 sniff  %s  label=%r  source=%s  baud=%d  receive-only"
          % (datetime.datetime.now().isoformat(timespec="seconds"), a.label,
             a.from_file or a.port, a.baud))
    out.p("ERD names loaded: %d%s" % (len(ERDS), "" if ERDS else
          " (firmware/.esphome not built; names will be missing)"))
    if log_path:
        out.p("log: %s\nraw: %s\nCtrl-C to stop and print the summary.\n" % (log_path, raw_path))

    raw_f = open(raw_path, "wb") if raw_path else None
    rc = 0
    if a.from_file:
        with open(a.from_file, "rb") as f:
            data = f.read()
        run_stream(lambda: [data], dec, out)
    else:
        try:
            import serial
        except ImportError:
            print("pyserial is missing. Run: pip install pyserial", file=sys.stderr)
            return 2

        def chunks():
            # serial_for_url also takes socket://host:port (probe firmware).
            s = serial.serial_for_url(a.port, baudrate=a.baud, bytesize=8, parity="N",
                                      stopbits=1, timeout=0.2, do_not_open=True)
            # DTR/RTS off before opening: on the ESP32-C6 USB port these
            # lines reset the chip or select download mode.
            s.dtr = False
            s.rts = False
            s.open()
            with s:
                while True:
                    yield s.read(256)

        try:
            run_stream(chunks, dec, out, raw_f)
        except serial.SerialException as e:
            # Still print the summary: a dropped Wi-Fi link ends a capture.
            out.p("Serial error: %s" % e)
            rc = 2
    out.p(dec.summary())
    out.close()
    if raw_f:
        raw_f.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
