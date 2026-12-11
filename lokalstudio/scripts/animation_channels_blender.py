"""Selectively replace animated properties in a working scene copy."""


def clear_channels(owner, fields):
    """Keep other channels, including their NLA timing and shared actions."""
    anim = owner.animation_data
    if not anim:
        return
    for driver in list(anim.drivers):
        if driver.data_path in fields:
            anim.drivers.remove(driver)
    bindings = [anim]
    for track in anim.nla_tracks:
        pending = list(track.strips)
        while pending:
            strip = pending.pop()
            pending.extend(strip.strips)
            if strip.type == "CLIP":
                bindings.append(strip)
    for binding in bindings:
        if not binding.action or not binding.action_slot:
            continue
        slot_id = binding.action_slot.identifier
        action = binding.action.copy()
        binding.action = action
        binding.action_slot = action.slots[slot_id]
        for layer in action.layers:
            for strip in layer.strips:
                channels = strip.channelbag(binding.action_slot)
                if channels:
                    for curve in list(channels.fcurves):
                        if curve.data_path in fields:
                            channels.fcurves.remove(curve)
