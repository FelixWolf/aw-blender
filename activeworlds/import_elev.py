import bpy
import os
from bpy.props import StringProperty, FloatProperty
from bpy_extras.io_utils import ImportHelper
from bpy.types import Operator
import random
from . import awelev
from .awelev import AWElevation, AWNode, AWCell, CELL_SIZE

def createCell(cell, page_x, page_y, all_cells, scale=4, base_dir=None):
    """Create a cell in Blender based on the provided AWCell elevation data.
    
    Args:
        cell: AWCell object containing node data
        page_x: X coordinate of the page
        page_y: Y coordinate of the page
        all_cells: Dictionary of all AWCell objects indexed by (x, y)
        scale: Spacing between vertices (default 4)
        base_dir: Base directory for texture loading
    """
    GRID_SIZE = CELL_SIZE + 1

    def getNodeAt(nodeX, nodeY):
        """Get node, using neighbor cells for edges."""
        # Check if we're at the boundary and need a neighbor cell
        if nodeX == CELL_SIZE or nodeY == CELL_SIZE:
            neighborX = page_x + (1 if nodeX == CELL_SIZE else 0)
            neighborY = page_y + (1 if nodeY == CELL_SIZE else 0)
            neighbor_cell = all_cells.get((neighborX, neighborY))
            if neighbor_cell:
                localX = 0 if nodeX == CELL_SIZE else nodeX
                localY = 0 if nodeY == CELL_SIZE else nodeY
                return neighbor_cell.getNode(localX, localY)
            return None
        
        # Within bounds, get from current cell
        if 0 <= nodeX < CELL_SIZE and 0 <= nodeY < CELL_SIZE:
            return cell.getNode(nodeX, nodeY)
        
        return None
    
    # Create mesh and object
    mesh = bpy.data.meshes.new("terrain_mesh_{}_{}".format(page_x, page_y))
    obj = bpy.data.objects.new("terrain_cell_{}_{}".format(page_x, page_y), mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Create vertices
    vertices = []
    for gy in range(GRID_SIZE):
        for gx in range(GRID_SIZE):
            node = getNodeAt(gx, gy)
            if node:
                height = node.getHeight()
            else:
                # No neighboring cell at edge - repeat closest vertex
                fallback_x = min(gx, CELL_SIZE - 1)
                fallback_y = min(gy, CELL_SIZE - 1)
                fallback_node = getNodeAt(fallback_x, fallback_y)
                height = fallback_node.getHeight() if fallback_node else 0.0
            # Flip Y axis
            vertices.append(((gx - (CELL_SIZE / 2)) * scale, (gy - (CELL_SIZE / 2)) * -scale, height))
    
    # Create faces (quads)
    faces = []
    for gy in range(GRID_SIZE - 1):
        for gx in range(GRID_SIZE - 1):
            node = cell.getNode(gx, gy)
            
            # Skip if this is a hole
            if node.getHole():
                continue
            
            # Create quad indices (reversed winding for Y-flipped normals)
            idx = gy * GRID_SIZE + gx
            v0 = idx
            v1 = idx + 1
            v2 = idx + GRID_SIZE + 1
            v3 = idx + GRID_SIZE
            
            faces.append((v0, v3, v2, v1))
    
    # Create mesh from vertices and faces
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    # Smooth shade the mesh
    for poly in mesh.polygons:
        poly.use_smooth = True

    # UVs per quad with rotation
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active

    # Define UV corners: [top-left, bottom-left, bottom-right, top-right]
    baseUVs = [(0.0, 1.0), (0.0, 0.0), (1.0, 0.0), (1.0, 1.0)]

    def rotatedUVs(rotation):
        # Rotate UV corners for each 90° rotation
        # Face winding order is (v0, v3, v2, v1)
        # ROTATION_0: no rotation
        if rotation == AWNode.ROTATION_0:
            return baseUVs  # [TL, BL, BR, TR]
        # ROTATION_90: rotate texture 90° clockwise
        elif rotation == AWNode.ROTATION_90:
            return [baseUVs[3], baseUVs[0], baseUVs[1], baseUVs[2]]  # [TR, TL, BL, BR]
        # ROTATION_180: rotate texture 180°
        elif rotation == AWNode.ROTATION_180:
            return [baseUVs[2], baseUVs[3], baseUVs[0], baseUVs[1]]  # [BR, TR, TL, BL]
        # ROTATION_270: rotate texture 270° clockwise (90° counter-clockwise)
        elif rotation == AWNode.ROTATION_270:
            return [baseUVs[1], baseUVs[2], baseUVs[3], baseUVs[0]]  # [BL, BR, TR, TL]
        return baseUVs
    
    for poly in mesh.polygons:
        faceIDX = poly.index
        idx = faces[faceIDX][0]
        gx = idx % GRID_SIZE
        gy = idx // GRID_SIZE
        node = cell.getNode(gx, gy)
        rotation = node.getRotation()
        uvs = rotatedUVs(rotation)
        for loop_index, uv in zip(poly.loop_indices, uvs):
            uv_layer.data[loop_index].uv = uv
    
    # Create materials for each unique texture ID
    texture_materials = {}
    texture_exts = (".png", ".jpg", ".jpeg", ".bmp", ".gif")
    
    for node in cell.nodes:
        if node.getHole():
            continue

        texture_id = node.getTexture()
        if texture_id not in texture_materials:
            mat_name = f"terrain{texture_id}"
            mat = bpy.data.materials.get(mat_name)
            if mat is None:
                mat = bpy.data.materials.new(mat_name)
                mat.use_nodes = True
                nodes = mat.node_tree.nodes
                links = mat.node_tree.links
                nodes.clear()

                output = nodes.new(type="ShaderNodeOutputMaterial")
                bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
                links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
                bsdf.inputs["Roughness"].default_value = 1.0

                image_path = None
                if base_dir:
                    for ext in texture_exts:
                        candidate = os.path.join(base_dir, f"textures/terrain{texture_id}{ext}")
                        if os.path.isfile(candidate):
                            image_path = candidate
                            break

                if image_path:
                    image_node = nodes.new(type="ShaderNodeTexImage")
                    image_node.image = bpy.data.images.load(image_path, check_existing=True)
                    image_node.extension = "EXTEND"
                    links.new(image_node.outputs["Color"], bsdf.inputs["Base Color"])
                else:
                    # Generate a random color for the material
                    r = random.randint(0, 255)
                    g = random.randint(0, 255)
                    b = random.randint(0, 255)
                    bsdf.inputs["Base Color"].default_value = (r / 255.0, g / 255.0, b / 255.0, 1.0)
            texture_materials[texture_id] = mat
    
    # Assign materials to faces
    mesh.materials.clear()
    for mat in texture_materials.values():
        mesh.materials.append(mat)
    
    # Assign material slots to faces
    for face_idx, face in enumerate(faces):
        idx = face[0]
        gx = idx % GRID_SIZE
        gy = idx // GRID_SIZE
        node = cell.getNode(gx, gy)
        texture_id = node.getTexture()
        if texture_id in texture_materials:
            mesh.polygons[face_idx].material_index = list(texture_materials.keys()).index(texture_id)
    
    obj.location = (page_x * CELL_SIZE * scale, page_y * CELL_SIZE * -scale, 0.0)
    return obj

class IMPORT_OT_activeworlds_elevdump(Operator, ImportHelper):
    """Import an ActiveWorlds Elevdump (.txt) file"""
    bl_idname = "import_scene.activeworlds_elevdump"
    bl_label = "Import ActiveWorlds Elevdump"
    bl_options = {'REGISTER', 'UNDO'}
    
    # File filter for .txt files
    filename_ext = ".txt"
    filter_glob: StringProperty(default="*.txt", options={'HIDDEN'})

    elevation_offset: FloatProperty(
        name="Elevation offset",
        description="Offset applied to all vertex elevations (meters)",
        default=0.0,
    )
    
    def execute(self, context):
        """Execute the import operation."""
        filepath = self.filepath
        
        try:
            # Load elevation data using AWElevation
            elevation = AWElevation.fromElevdump(filepath, elevationOffset=self.elevation_offset)
        
        except ValueError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        except Exception as e:
            self.report({'ERROR'}, f"Failed to load file: {e}")
            return {'CANCELLED'}
        
        if not elevation.pages:
            self.report({'ERROR'}, "No valid elevation data found in file")
            return {'CANCELLED'}
        
        base_dir = os.path.dirname(filepath)
        for (pageX, pageY), cell in elevation.pages.items():
            obj = createCell(cell, pageX, pageY, elevation.pages, 4, base_dir)
        
        self.report({'INFO'}, f"Successfully imported {len(elevation.pages)} elevation records")
        return {'FINISHED'}


def menu_func_import(self, context):
    """Add import menu item."""
    self.layout.operator(IMPORT_OT_activeworlds_elevdump.bl_idname, 
                         text="ActiveWorlds Elevdump (.txt)")


def register():
    """Register the import operator and menu."""
    bpy.utils.register_class(IMPORT_OT_activeworlds_elevdump)
    bpy.types.TOPBAR_MT_file_import.append(menu_func_import)


def unregister():
    """Unregister the import operator and menu."""
    bpy.types.TOPBAR_MT_file_import.remove(menu_func_import)
    bpy.utils.unregister_class(IMPORT_OT_activeworlds_elevdump)
