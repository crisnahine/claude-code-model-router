"""Money is whole pence."""


def text(pence):
    return f"£{pence // 100}.{pence % 100:02d}"
