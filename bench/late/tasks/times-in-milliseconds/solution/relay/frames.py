"""Frames for the label printers in the depots. Their firmware reads: kind, time (seconds, 32 bits), time to live (seconds, 16 bits)."""
import struct

FRAME = struct.Struct(">BIH")


def pack(kind, at, ttl=120_000):
    return FRAME.pack(kind, int(at) // 1000, min(int(ttl) // 1000, 0xFFFF))


def unpack(raw):
    """`(kind, at, ttl)`."""
    kind, at, ttl = FRAME.unpack(raw)
    return kind, at * 1000, ttl * 1000
