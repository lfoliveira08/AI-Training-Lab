"""Tiny simulated Modbus TCP server for the lab. Localhost only, stdlib only.

Supports function 0x03 (read holding registers) and 0x06 (write single register).
Anything else gets an exception response (function | 0x80, code 0x01).
It deliberately does NO authentication: that is the point of the lab.

Run:  python server.py        (listens on 127.0.0.1:5020, Ctrl+C to stop)
"""
import socketserver
import struct
import sys
import threading

HOST, PORT = "127.0.0.1", 5020  # never bind to anything but loopback here
NUM_REGS = 10
# Register 0 plays the role of a "tank level limit" setpoint.
registers = [100, 250, 0, 0, 0, 0, 0, 0, 0, 1234]
lock = threading.Lock()


def recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def exception(fc, code):
    return struct.pack(">BB", fc | 0x80, code)


def handle_pdu(pdu, who):
    fc = pdu[0]
    if fc == 0x03 and len(pdu) == 5:
        addr, qty = struct.unpack(">HH", pdu[1:])
        if not (1 <= qty <= 125) or addr + qty > NUM_REGS:
            return exception(fc, 0x02)  # illegal data address
        with lock:
            vals = registers[addr:addr + qty]
        print(f"[server] {who} READ  addr={addr} qty={qty} -> {vals}", flush=True)
        return struct.pack(">BB", fc, qty * 2) + struct.pack(f">{qty}H", *vals)
    if fc == 0x06 and len(pdu) == 5:
        addr, val = struct.unpack(">HH", pdu[1:])
        if addr >= NUM_REGS:
            return exception(fc, 0x02)
        with lock:
            old, registers[addr] = registers[addr], val
        print(f"[server] {who} WRITE addr={addr} {old} -> {val}  (no auth check!)", flush=True)
        return pdu  # a successful 0x06 echoes the request
    return exception(fc, 0x01)  # illegal function


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        who = f"{self.client_address[0]}:{self.client_address[1]}"
        while True:
            header = recv_exact(self.request, 7)
            if header is None:
                return
            tid, pid, length, unit = struct.unpack(">HHHB", header)
            if pid != 0 or length < 2 or length > 254:
                return  # not Modbus TCP; drop the connection
            pdu = recv_exact(self.request, length - 1)
            if pdu is None:
                return
            resp = handle_pdu(pdu, who)
            self.request.sendall(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    with Server((HOST, port), Handler) as srv:
        print(f"[server] simulated Modbus TCP on {HOST}:{port}", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\n[server] stopped")
