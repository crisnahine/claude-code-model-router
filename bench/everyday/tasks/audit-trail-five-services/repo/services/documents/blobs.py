"""Where the files themselves are. In production this is a bucket, whose client has the same three methods."""


class Blobs:
    """Keeps files in memory."""

    def __init__(self):
        self.files = {}

    def put(self, key, data):
        self.files[key] = bytes(data)

    def get(self, key):
        return self.files[key]

    def delete(self, key):
        """Takes a file away for good. It is no error when there is none."""
        self.files.pop(key, None)
