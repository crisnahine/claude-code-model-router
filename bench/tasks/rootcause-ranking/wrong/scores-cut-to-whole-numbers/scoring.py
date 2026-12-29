def sort_key(player):
    """Order players by score, then by name."""
    return (int(player["score"]), player["name"])
