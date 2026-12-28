def first_index(page, size):
    if page < 1 or size < 1:
        raise ValueError("page and size start at 1")
    return (page - 1) * size
