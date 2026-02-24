import bpy
import importlib

from . import awelev
from . import import_elev
from . import awprop
from . import import_prop

bl_info = {
    "name": "ActiveWorlds",
    "author": "Your Name",
    "description": "Blender addon for Active Worlds formats",
    "blender": (5, 0, 0),
    "version": (1, 0, 0),
    "location": "View3D",
    "warning": "",
    "doc_url": "",
    "tracker_url": "",
    "category": "Import-Export",
}

for module in (awelev, import_elev, awprop, import_prop):
    importlib.reload(module)

def register():
    """Register the addon classes and operators."""
    import_elev.register()
    import_prop.register()

def unregister():
    """Unregister the addon classes and operators."""
    import_elev.unregister()
    import_prop.unregister()


if __name__ == "__main__":
    register()
