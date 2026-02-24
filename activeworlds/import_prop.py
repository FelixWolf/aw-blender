import bpy
import os
import math
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper
from bpy.types import Operator

from .awprop import AWProperties, AWProperty, CELL_SIZE


def createProp(prop, base_dir=None):
    """Create a prop in Blender based on the provided prop data.
    
    Args:
        prop: AWProperty instance containing prop information
        base_dir: Base directory for finding textures/models
    """
    position = (prop.x, -prop.z, prop.y)
    orientation = (prop.yaw, prop.tilt, prop.roll)
    if prop.objectType == AWProperty.TYPE_OBJECT:  # Assuming 0 indicates a simple cube prop
         # Create a cube mesh for the prop
        bpy.ops.object.empty_add(type='CUBE', location=position)
        obj = bpy.context.active_object
        obj.name = prop.name
        obj.rotation_euler = (
            orientation[0] / 360 * math.pi,  # Yaw
            orientation[1] / 360 * math.pi,  # Tilt
            orientation[2] / 360 * math.pi   # Roll
        )
         # Optionally, set custom properties or materials based on description/action/data
    
    elif prop.objectType == AWProperty.TYPE_CAMERA:  # Assuming 1 a camera prop
         # Create a camera for the prop
        bpy.ops.object.camera_add(location=position)
        obj = bpy.context.active_object
        obj.name = prop.name
        obj.rotation_euler = (
            orientation[0] / 360 * math.pi,  # Yaw
            orientation[1] / 360 * math.pi,  # Tilt
            orientation[2] / 360 * math.pi   # Roll
        )
    
    elif prop.objectType == AWProperty.TYPE_ZONE:  # Assuming 2 indicates a zone prop
         # Create an empty object to represent the zone
        bpy.ops.object.empty_add(type='CUBE', location=position)
        obj = bpy.context.active_object
        obj.name = prop.name
        obj.rotation_euler = (
            orientation[0] / 360 * math.pi,  # Yaw
            orientation[1] / 360 * math.pi,  # Tilt
            orientation[2] / 360 * math.pi   # Roll
        )
         # Optionally, set custom properties or materials based on description/action/data
    
    elif prop.objectType == AWProperty.TYPE_PARTICLE_EMITTER:  # Assuming 3 indicates a particle emitter prop
         # Create an empty object to represent the particle emitter
        bpy.ops.object.empty_add(type='PLAIN_AXES', location=position)
        obj = bpy.context.active_object
        obj.name = prop.name
        obj.rotation_euler = (
            orientation[0] / 360 * math.pi,  # Yaw
            orientation[1] / 360 * math.pi,  # Tilt
            orientation[2] / 360 * math.pi   # Roll
        )
         # Optionally, set up a particle system based on description/action/data
    
    elif prop.objectType == AWProperty.TYPE_MOVER:  # Assuming 4 indicates a mover prop
         # Create an empty object to represent the mover
        bpy.ops.object.empty_add(type='ARROWS', location=position)
        obj = bpy.context.active_object
        obj.name = prop.name
        obj.rotation_euler = (
            orientation[0] / 360 * math.pi,  # Yaw
            orientation[1] / 360 * math.pi,  # Tilt
            orientation[2] / 360 * math.pi   # Roll
        )
    
    else:
        # Unsupported object type, warn the user
        print(f"Warning: Unsupported prop object type {prop.objectType} for prop '{prop.name}'")


class IMPORT_OT_activeworlds_prop(Operator, ImportHelper):
    """Import an ActiveWorlds Propdump (.txt) file"""
    bl_idname = "import_scene.activeworlds_prop"
    bl_label = "Import ActiveWorlds Propdump"
    bl_options = {'REGISTER', 'UNDO'}
    
    # File filter for .txt files
    filename_ext = ".txt"
    filter_glob: StringProperty(default="*.txt", options={'HIDDEN'})
    
    # Cell bounds properties
    limit_import: bpy.props.BoolProperty(
        name="Limit import",
        description="Limit import to a specific cell range (X and Y coordinates)",
        default=False
    )
    min_cell_x: bpy.props.IntProperty(
        name="Min Cell X",
        description="Minimum cell X coordinate",
        default=-0x7fff
    )
    max_cell_x: bpy.props.IntProperty(
        name="Max Cell X",
        description="Maximum cell X coordinate",
        default=0x7fff
    )
    min_cell_y: bpy.props.IntProperty(
        name="Min Cell Y",
        description="Minimum cell Y coordinate",
        default=-0x7fff
    )
    max_cell_y: bpy.props.IntProperty(
        name="Max Cell Y",
        description="Maximum cell Y coordinate",
        default=0x7fff
    )
    
    def execute(self, context):
        """Execute the import operation."""
        filepath = self.filepath
        
        try:
            # Load prop data using AWProperties
            props = AWProperties.fromPropdump(filepath)
        
        except ValueError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        except Exception as e:
            self.report({'ERROR'}, f"Failed to load file: {e}")
            return {'CANCELLED'}
        
        if not props:
            self.report({'WARNING'}, "No valid property data found in file")
            return {'CANCELLED'}
        
        # Filter props by cell bounds if limit_import is enabled
        if self.limit_import:
            # Convert cell coordinates to unit bounds
            # Each cell is CELL_SIZE units, centered at cell_coord * CELL_SIZE
            min_unit_x = self.min_cell_x * CELL_SIZE - CELL_SIZE / 2
            max_unit_x = self.max_cell_x * CELL_SIZE + CELL_SIZE / 2
            min_unit_y = self.min_cell_y * CELL_SIZE - CELL_SIZE / 2
            max_unit_y = self.max_cell_y * CELL_SIZE + CELL_SIZE / 2
            
            props = [prop for prop in props 
                     if min_unit_x <= prop.x <= max_unit_x and 
                        min_unit_y <= prop.y <= max_unit_y]
            
            if not props:
                self.report({'WARNING'}, "No props found within the specified cell bounds")
                return {'CANCELLED'}
        
        base_dir = os.path.dirname(filepath)
        
        # Create props in Blender
        for i, prop_data in enumerate(props):
            print("Creating prop {} of {}".format(i + 1, len(props)))
            createProp(prop_data, base_dir)
        
        self.report({'INFO'}, f"Successfully imported {len(props)} prop(s)")
        return {'FINISHED'}


def menu_func_import(self, context):
    """Add import menu item."""
    self.layout.operator(IMPORT_OT_activeworlds_prop.bl_idname, 
                         text="ActiveWorlds Propdump (.txt)")


def register():
    """Register the import operator and menu."""
    bpy.utils.register_class(IMPORT_OT_activeworlds_prop)
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)


def unregister():
    """Unregister the import operator and menu."""
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    bpy.utils.unregister_class(IMPORT_OT_activeworlds_prop)
