"""Compact shared material slots and export the final rest mesh."""
import sys
from pathlib import Path
import bpy

def export(arm,gear,folder):
    import op_body
    me=gear.data
    other=bpy.data.meshes.get('Gear')
    if other and other!=me:
        other.name='Previous kit'
    me.name='Gear'
    for name in ('CutPattern','ProjectionOffset'):
        pattern=me.attributes.get(name)
        if pattern: me.attributes.remove(pattern)
    slots=list(me.materials)
    unique=list(dict.fromkeys(slots))
    indices=[unique.index(slots[p.material_index]) for p in me.polygons]
    me.materials.clear()
    for m in unique: me.materials.append(m)
    me.polygons.foreach_set('material_index',indices)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'operator.blend'))
    op_body.export(arm,str(folder/'operator.glb'))

if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).parent))
    folder=Path.cwd()/'build/blender/lot3'
    bpy.ops.wm.open_mainfile(filepath=str(folder/'operator.blend'))
    export(bpy.data.objects['Armature'],bpy.data.objects['Gear'],folder)
