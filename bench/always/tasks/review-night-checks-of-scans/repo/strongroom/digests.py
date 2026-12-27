"""Digests of files."""
import hashlib

from strongroom import config

BLOCK = 1024 * 1024


def of_file(path, algorithm=config.ALGORITHM):
    """The digest of a file as text. Reads it in blocks, since a map can have two gigabytes."""
    digest = hashlib.new(algorithm)
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(BLOCK), b""):
            digest.update(block)
    return digest.hexdigest()
