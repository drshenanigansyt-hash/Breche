"""Update only the authored swing direction of doors in an existing Pavillon level."""
import json
from pathlib import Path
import unreal

ROOT = Path(__file__).resolve().parents[2]
DUMP = ROOT / "build" / "ue_src" / "pavillon" / "pavillon.json"
MAP = "/Game/Breche/Maps/Pavillon"


def main():
    doors = json.loads(DUMP.read_text(encoding="utf-8"))["doors"]
    editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not editor.load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    door_class = unreal.load_class(None, "/Script/Breche.BrecheDoor")
    if not door_class:
        raise RuntimeError("Cannot load BrecheDoor")
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    placed = {a.get_actor_label(): a for a in actors.get_all_level_actors()
              if a.get_class() == door_class}
    expected = {f"Porte_{index}": door for index, door in enumerate(doors)}
    if not expected or set(placed) != set(expected):
        raise RuntimeError("Door labels no longer match the source export; no level changes made")
    fixes = []
    for label, door in expected.items():
        actor = placed[label]
        x, y, z = door["xf"][9:12]
        actual = actor.get_actor_location()
        wanted = unreal.Vector(x * 100, z * 100, y * 100)
        if (actual - wanted).length() > 5.0:
            raise RuntimeError(f"Door placement mismatch for {label}; no level changes made")
        swing = -1.0 if float(door["swing"]) < 0.0 else 1.0
        if actor.get_editor_property("swing") != swing:
            fixes.append((actor, swing))
    for actor, swing in fixes:
        actor.set_editor_property("swing", swing)
    if fixes and not editor.save_current_level():
        raise RuntimeError("Unable to save Pavillon")
    unreal.log(f"BRECHE doors: checked {len(expected)}, changed {len(fixes)}")


if __name__ == "__main__":
    main()
