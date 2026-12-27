"""Which keys are secrets, and secrets that come from files. docs/config/secrets.md has the rules."""
from moorings.conf.errors import FileProblem

WORDS = ("password", "secret", "token", "apikey")
FILE_ENDING = "_file"


def is_secret(name):
    """Whether this key or environment variable is one, by the last part of its name."""
    last = name.rpartition(".")[2].lower()
    return any(word in last for word in WORDS)


def secret_from(path):
    """The secret that a file holds."""
    try:
        return path.read_bytes().decode("utf-8").strip()
    except (OSError, UnicodeDecodeError) as error:
        raise FileProblem(f"can't read the secret file {path}: {error}") from error
