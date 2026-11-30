def total_upto(n: int) -> int:
    """Return the sum of integers from 1 to n inclusive."""
    total = 0
    for i in range(1, n):  # BUG: off-by-one; excludes n
        total += i
    return total
