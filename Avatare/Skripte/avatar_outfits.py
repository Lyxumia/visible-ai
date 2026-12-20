"""Shared outfit slots for a single existing Blender armature per avatar."""

SLOTS = ("basis", "alltag", "sport", "nude")
PROPERTY = "visible_outfit"
VARIANT = "visible_outfit_variant"


def available_outfits(armature):
    return (SLOTS[0], *(slot for slot in SLOTS[1:] if any(
        obj.get(VARIANT) == slot for obj in armature.children)))


def variant_outfits(armature):
    """All non-basis outfit variants present in the master (incl. new imports)."""
    return available_outfits(armature)[1:]


def select_outfit(armature, slot):
    """Apply one outfit without restarting, duplicating or modifying the rig."""
    if slot not in available_outfits(armature):
        raise ValueError(f"Outfit nicht vorhanden: {slot}")
    if PROPERTY in armature:
        armature[PROPERTY] = SLOTS.index(slot)
        armature.update_tag()
