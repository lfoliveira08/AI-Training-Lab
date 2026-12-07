"""Modbus TCP by hand. Fill in the TODOs, then run:  python starter.py
(Start server.py in another terminal first.)  Localhost only.
"""
import socket
import struct

HOST, PORT = "127.0.0.1", 5020
UNIT_ID = 1


def build_mbap(transaction_id, pdu_length, unit_id=UNIT_ID):
    """Return the 7-byte MBAP header.
    Fields (big-endian): transaction ID (2), protocol ID = 0 (2),
    length (2) = unit ID byte + PDU bytes, unit ID (1).
    """
    # TODO 1: return struct.pack(">HHHB", ...)
    raise NotImplementedError


def build_read_holding(transaction_id, start_addr, quantity):
    """Function 0x03. PDU = function code (1) + start address (2) + quantity (2)."""
    # TODO 2: build the PDU with struct.pack(">BHH", ...), then prepend the MBAP header
    raise NotImplementedError


def build_write_single(transaction_id, addr, value):
    """Function 0x06. PDU = function code (1) + register address (2) + value (2)."""
    # TODO 3: same idea as TODO 2 with function code 0x06
    raise NotImplementedError


def send_request(frame):
    """Open a TCP connection, send the frame, return the raw response bytes."""
    with socket.create_connection((HOST, PORT), timeout=3) as s:
        s.sendall(frame)
        return s.recv(260)


def parse_read_response(resp):
    """Return the list of register values from a 0x03 response.
    Layout: MBAP (7) + function (1) + byte count (1) + data (byte count).
    If the function byte has the high bit set (0x80 | fc) it is an exception.
    """
    # TODO 4: check for exception, then unpack byte_count // 2 big-endian uint16 values
    raise NotImplementedError


def main():
    # Step A: read registers 0..2
    resp = send_request(build_read_holding(1, 0, 3))
    print("raw read response:", resp.hex(" "))
    print("registers before:", parse_read_response(resp))

    # TODO 5: write value 9999 to register 0 using build_write_single, print the raw response.
    #         Compare it with your request. What does a 0x06 reply contain?

    # TODO 6: read registers 0..2 again and print them. Did the value change?
    #         Note: you never supplied a username, password, or token.

    # TODO 7: send a function code the server does not support (e.g. 0x05 or 0x2B)
    #         and decode the exception response (function byte | 0x80, then a code).


if __name__ == "__main__":
    main()
