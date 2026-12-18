"""Front doors, left and right (mirror instances of one part). Hinge on the A pillar side."""
import importlib
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
import _contract  # noqa: E402
import _damage  # noqa: E402
import _door  # noqa: E402
import _layout  # noqa: E402
import _mesh  # noqa: E402

for _m in (_contract, _layout, _mesh, _damage, _door):
    importlib.reload(_m)

PART = "door_front"
C = _contract.load()
L = _layout.Layout(C)


def build():
    coll = _mesh.reset_collection(PART)
    mats = _door.door_materials(C)
    for sg in (-1, 1):
        _door.door(L, "front", sg, coll, mats)
    return coll


if __name__ == "__main__":
    REPORT = _mesh.summary(build())
