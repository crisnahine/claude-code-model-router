def sort_key(player):
    """Order players by score, best first, then by name."""
    return (-player["score"], player["name"])
