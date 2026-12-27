class OarlistError(Exception):
    """Something that the person at the keyboard can put right. The text is for them."""


class NotFound(OarlistError):
    """There is no such member or club."""
