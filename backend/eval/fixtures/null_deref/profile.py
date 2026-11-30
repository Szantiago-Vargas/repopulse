def display_name(user: dict | None) -> str:
    """Return an upper-cased user name."""
    # BUG: user may be None -> TypeError
    return user["name"].upper()
