"""Shared help for commands with compatibility spellings."""
import argparse


class ArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("epilog", "German spellings shown in help are legacy aliases.")
        super().__init__(*args, **kwargs)

    def add_argument(self, *args, value_aliases=None, **kwargs):
        if value_aliases:
            # argparse validates after conversion; handlers continue to receive the stored value.
            kwargs["type"] = lambda value: value_aliases.get(value, value)
            public = {stored: name for name, stored in value_aliases.items()}
            kwargs["metavar"] = "{" + ",".join(public.get(v, v) for v in kwargs["choices"]) + "}"
        elif args and args[0].startswith("--") and "dest" in kwargs and "metavar" not in kwargs:
            if kwargs.get("action") not in ("store_true", "store_false", "count") and "choices" not in kwargs:
                kwargs["metavar"] = args[0][2:].replace("-", "_").upper()
        return super().add_argument(*args, **kwargs)
