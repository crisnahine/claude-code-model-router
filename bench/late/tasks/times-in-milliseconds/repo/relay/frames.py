"""Frames for the label printers in the depots. Their firmware reads: kind, time (seconds, 32 bits), time to live (seconds, 16 bits)."""
import struct

FRAME = struct.Struct(">BIH")


def pack(kind, at, ttl=120):
    return FRAME.pack(kind, int(at), min(int(ttl), 0xFFFF))


def unpack(raw):
    """`(kind, at, ttl)`."""
    return FRAME.unpack(raw)
