def price(total):
    """What a customer pays: a tenth less above 100."""
    return total * 9 // 10 if total > 100 else total
