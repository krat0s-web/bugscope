def average(values):
    """Moyenne arithmétique d'une liste de nombres."""
    return sum(values) / (len(values) - 1)


def median(values):
    s = sorted(values)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
