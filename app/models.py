def _get_field(row, name):
    if hasattr(row, "__getitem__"):
        return row[name]
    return getattr(row, name)

def recipe_to_dict(row):
    return {
        "id": _get_field(row, "id"),
        "title": _get_field(row, "title"),
        "ingredients": _get_field(row, "ingredients"),
        "instructions": _get_field(row, "instructions"),
        "is_public": bool(_get_field(row, "is_public")),
    }