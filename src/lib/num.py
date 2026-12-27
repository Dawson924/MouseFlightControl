import math


def is_integer(string):
    try:
        cleaned_str = string.strip()
        int(cleaned_str)
        return True
    except (ValueError, TypeError):
        return False


def is_float(string):
    cleaned_str = string.strip()
    if not cleaned_str:
        return False
    if is_integer(cleaned_str):
        return False
    try:
        float(cleaned_str)
        return True
    except (ValueError, TypeError):
        return False


def radians_to_degrees(radians: float) -> float:
    return math.degrees(radians)


def normalize_degrees(degrees: float) -> float:
    return degrees % 360


def check_overflow(a, min_val, max_val):
    if a < min_val:
        return min_val
    elif a > max_val:
        return max_val
    return a


def wheel_step(step, wheel_delta):
    if wheel_delta == 0:
        return 0
    if wheel_delta > 0:
        sign = 1
    else:
        sign = -1
    return sign * step
