"""Native Blender regression for issue #20, using synthetic mesh data.

Run from the checkout, with the manifest's colorama wheel available:
  blender -b --factory-startup --python-exit-code 1 -P tests/render_layer_attributes.py
"""

import ctypes
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import blender
from blender.source.external.structs.mesh_data import CMeshData
from blender.source.external.structs.mesh_data_mesh_set_info import CMeshDataMeshSetInfo
from blender.source.importing.i_mesh import MeshConverter


def check_case(name, slots, expected, special_names):
    count = sum(size for _, _, size in slots)
    mesh = bpy.data.meshes.new(name)
    verts = [(face * 2 + x, y, 0) for face in range(count) for x, y in
             ((0, 0), (1, 0), (0, 1))]
    faces = [(3 * f, 3 * f + 1, 3 * f + 2) for f in range(count)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    sets = (CMeshDataMeshSetInfo * len(slots))()
    for i, (kind, layer_name, size) in enumerate(slots):
        sets[i].mesh_slot_type = kind
        sets[i].mesh_slot_name = layer_name
        sets[i].size = size
    data = CMeshData()
    data.mesh_sets = ctypes.cast(sets, ctypes.POINTER(CMeshDataMeshSetInfo))
    data.mesh_sets_size = len(slots)
    try:
        MeshConverter._create_polygon_layer_attributes(mesh, data)
        layers = mesh.heio_mesh.render_layers
        assert [layer.name for layer in layers] == [
            "Opaque", "Transparent", "PunchThrough", *special_names]
        attr = mesh.attributes["HEIORenderLayer"]
        assert attr.domain == 'FACE' and attr.data_type == 'INT'
        actual = [face.value for face in attr.data]
        assert actual == expected, (actual, expected)
        print(f"PASS {name}: {actual}")
    finally:
        bpy.data.meshes.remove(mesh)


CASES = [
    ("opaque", [(0, "", 2)], [0, 0], []),
    ("transparent", [(1, "", 1)], [1], []),
    ("punchthrough", [(2, "", 3)], [2, 2, 2], []),
    ("mixed builtins", [(1, "", 2), (0, "", 1), (2, "", 1)], [1, 1, 0, 2], []),
    ("special only", [(3, "a", 2), (3, "b", 1), (3, "a", 1)], [3, 3, 4, 3], ["a", "b"]),
    ("special then builtin", [(3, "a", 1), (0, "", 1), (2, "", 2)], [3, 0, 2, 2], ["a"]),
    ("builtin then special", [(0, "", 1), (3, "a", 1), (1, "", 1), (3, "b", 1), (3, "a", 1)], [0, 3, 1, 4, 3], ["a", "b"]),
]


def main():
    blender.register()
    failed = []
    for case in CASES:
        try:
            check_case(*case)
        except Exception as exc:
            failed.append(case[0])
            print(f"FAIL {case[0]}: {type(exc).__name__}: {exc}")
    print(f"{len(CASES) - len(failed)}/{len(CASES)} passed")
    assert not failed, failed


if __name__ == "__main__":
    main()
