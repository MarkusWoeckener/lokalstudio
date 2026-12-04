"""Read English and legacy plan fields without discarding conflicting settings."""


def rename_fields(data, names):
    result = dict(data)
    for old, new in names.items():
        if old in result and old != new:
            value = result.pop(old)
            if new in result and result[new] != value:
                raise ValueError(f"Conflicting values for {old} and {new}.")
            result[new] = value
    return result
