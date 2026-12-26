def compare_years(required, supplied):
    if required is None or supplied is None:
        return "Review"
    if min(required, supplied) < 0:
        raise ValueError("Years cannot be negative")
    return "Meets minimum" if supplied >= required else "Below minimum"
