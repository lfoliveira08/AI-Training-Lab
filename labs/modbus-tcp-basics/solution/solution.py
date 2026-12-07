"""Reference solution. Run server.py first (python ../server.py), then python solution.py"""
import socket
import struct

HOST, PORT = "127.0.0.1", 5020
UNIT_ID = 1


def build_mbap(transaction_id, pdu_length, unit_id=UNIT_ID):
    return struct.pack(">HHHB", transaction_id, 0, pdu_length + 1, unit_id)


def build_read_holding(transaction_id, start_addr, quantity):
    pdu = struct.pack(">BHH", 0x03, start_addr, quantity)
    return build_mbap(transaction_id, len(pdu)) + pdu


def build_write_single(transaction_id, addr, value):
    pdu = struct.pack(">BHH", 0x06, addr, value)
    return build_mbap(transaction_id, len(pdu)) + pdu


def send_request(frame):
    with socket.create_connection((HOST, PORT), timeout=3) as s:
        s.sendall(frame)
        return s.recv(260)


def parse_read_response(resp):
    fc = resp[7]
    if fc & 0x80:
        raise RuntimeError(f"exception: function 0x{fc:02x}, code 0x{resp[8]:02x}")
    count = resp[8]
    return list(struct.unpack(f">{count // 2}H", resp[9:9 + count]))


def main():
    resp = send_request(build_read_holding(1, 0, 3))
    print("raw read response:", resp.hex(" "))
    print("registers before:", parse_read_response(resp))

    req = build_write_single(2, 0, 9999)
    print("write request:   ", req.hex(" "))
    resp = send_request(req)
    print("write response:  ", resp.hex(" "))
    print("response echoes request:", resp[7:] == req[7:])

    resp = send_request(build_read_holding(3, 0, 3))
    print("registers after: ", parse_read_response(resp))
    print("-> changed with no credentials of any kind.")

    # Unsupported function 0x05 (Write Single Coil) -> exception
    pdu = struct.pack(">BHH", 0x05, 0, 0xFF00)
    resp = send_request(build_mbap(4, len(pdu)) + pdu)
    print("exception response:", resp.hex(" "),
          f"(function 0x{resp[7]:02x} = 0x05 | 0x80, code 0x{resp[8]:02x} = illegal function)")


if __name__ == "__main__":
    main()
