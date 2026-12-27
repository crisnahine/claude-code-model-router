import os


def replace(path, text):
    """Write a file so that it is there as a whole or not at all."""
    fresh = path.with_name(path.name + ".new")
    fresh.write_text(text)
    os.replace(fresh, path)
