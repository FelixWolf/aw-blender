CELL_SIZE = 128

class AWNode:
    TEXTURE_MASK = 0b0000000111111111

    ROTATION_0 = 0
    ROTATION_90 = 1
    ROTATION_180 = 2
    ROTATION_270 = 3
    ROTATION_MASK = 0b1100000000000000
    ROTATION_SHIFT = 14

    #TODO: Verify this
    HOLE = 0b1111111111111110

    def __init__(self, parent, height=0, textureID=0):
        self.parent = parent
        self.height = height
        self.textureID = textureID
    
    def setHeight(self, height, raw=False):
        height = min(max(height, -327.67), 327.67)
        if raw:
            self.height = height
        else:
            self.height = height - self.parent.elevationOffset
    
    def getHeight(self, raw=False):
        if raw:
            return self.height
        else:
            return self.parent.elevationOffset + self.height
    
    def getHole(self):
        return self.textureID == AWNode.HOLE
    
    def setHole(self, isHole):
        if isHole:
            self.textureID = AWNode.HOLE
        else:
            self.textureID = 0

    def setTexture(self, textureID, raw = False):
        if raw:
            self.textureID = textureID
        else:
            self.textureID = (textureID & AWNode.TEXTURE_MASK)
    
    def getTexture(self, raw = False):
        if raw:
            return self.textureID
        else:
            return self.textureID & AWNode.TEXTURE_MASK
    
    def setRotation(self, rotationFlag):
        self.textureID = (self.textureID & ~AWNode.ROTATION_MASK) | ((rotationFlag << AWNode.ROTATION_SHIFT) & AWNode.ROTATION_MASK)
    
    def getRotation(self):
        return (self.textureID & AWNode.ROTATION_MASK) >> AWNode.ROTATION_SHIFT


class AWCell:
    def __init__(self, parent, x, y):
        self.parent = parent
        self.x = x
        self.y = y
        self.nodes = [AWNode(self) for _ in range(CELL_SIZE * CELL_SIZE)]

    @property
    def elevationOffset(self):
        return self.parent.elevationOffset

    def getNode(self, nodeX, nodeY):
        if 0 <= nodeX < CELL_SIZE and 0 <= nodeY < CELL_SIZE:
            idx = nodeY * CELL_SIZE + nodeX
            return self.nodes[idx]
        else:
            raise ValueError(f"Node coordinates ({nodeX}, {nodeY}) out of bounds for cell size {CELL_SIZE}")

    def setNode(self, nodeX, nodeY, textures, heights, nodeRadius = 1):
        """
            Set a block of nodes based on a radius.
            nodeRadius is half-width, so diameter = radius * 2
            heights and textures should be lists of size (diameter * diameter)
        """

        if type(heights) == int:
            heights = [heights] * (nodeRadius * nodeRadius * 4)
        
        if type(textures) == int:
            textures = [textures] * (nodeRadius * nodeRadius * 4)
        
        if nodeRadius != 1:
            if len(heights) == 1:
                heights = heights * (nodeRadius * nodeRadius * 4)
            if len(textures) == 1:
                textures = textures * (nodeRadius * nodeRadius * 4)

        nodeDiameter = nodeRadius * 2
        
        # Copy the node data (potentially multi-point with diameter) into the cell at the appropriate offset
        for dy in range(nodeDiameter):
            for dx in range(nodeDiameter):
                # Verify the destination is within cell bounds
                grid_x = nodeX + dx
                grid_y = nodeY + dy
                if 0 <= grid_x < CELL_SIZE and 0 <= grid_y < CELL_SIZE:
                    src_idx = dy * nodeDiameter + dx
                    node = self.getNode(grid_x, grid_y)
                    node.setHeight(heights[src_idx], raw = True)
                    node.setTexture(textures[src_idx], raw = True)


class AWElevation:
    def __init__(self, elevationOffset=0.0):
        self.elevationOffset = elevationOffset
        self.pages = {}

    def getPage(self, pageX, pageY):
        """Get a page (cell) at the given coordinates."""
        return self.pages.get((pageX, pageY))

    def createPage(self, pageX, pageY):
        """Create a new page (cell) at the given coordinates."""
        page = AWCell(self, pageX, pageY)
        self.pages[(pageX, pageY)] = page
        return page

    @classmethod
    def fromElevdump(cls, cellData, elevationOffset=0.0):
        """
            Create an AWElevation instance from elevdump data.

            cellData can be a list of lines, a file path, or a file-like object.
            elevationOffset is added to all heights to allow for scaling or adjustment.
        """

        lines = None
        if type(cellData) == list:
            lines = cellData
        
        elif type(cellData) == str:
            with open(cellData, 'r') as f:
                lines = f.readlines()
        
        elif hasattr(cellData, 'readlines'):
            lines = cellData.readlines()
        
        # Check first line for elevdump version
        if not lines or not lines[0].strip().startswith("elevdump version 2"):
            raise ValueError("Invalid elevdump file: first line must be 'elevdump version 2'")
        
        self = cls(elevationOffset=elevationOffset)
        # Parse elevation data
        for i, line in enumerate(lines[1:], start=2):
            line = line.strip()
            if not line:
                continue
            
            try:
                values = list(map(int, line.split()))
            
            except ValueError as e:
                raise ValueError(f"Line {i}: invalid integer values - {e}")
        
            if len(values) < 7:
                raise ValueError(f"Line {i}: expected at least 7 integers, got {len(values)}")
            
            pageX, pageY, nodeX, nodeY, nodeRadius, numTextures, numHeights = values[:7]
            
            # Calculate the actual diameter from radius (radius is half-width)
            nodeDiameter = nodeRadius * 2
            nodeSize = nodeDiameter * nodeDiameter
            
            # Verify we have the correct amount of texture and height data
            if len(values) < 7 + numTextures + numHeights:
                raise ValueError(f"Line {i}: expected {7 + numTextures + numHeights} values, got {len(values)}")
            
            if not ((numTextures == 1 or numTextures == nodeSize) and (numHeights == 1 or numHeights == nodeSize)):
                raise ValueError(f"Line {i}: expected 1 or {nodeSize} textures and heights for radius {nodeRadius}, got {numTextures} and {numHeights}")

            textures = values[7:7+numTextures]
            heights = [i / 100 for i in values[7+numTextures:7+numTextures+numHeights]]
            
            # If only 1 texture/height provided, repeat it to fill the nodeDiameter*nodeDiameter grid
            
            page = self.getPage(pageX, pageY)
            if page is None:
                page = self.createPage(pageX, pageY)
            
            # Set the node data using the radius-based method
            page.setNode(nodeX, nodeY, textures, heights, nodeRadius)
        
        return self

if __name__ == "__main__":
    # Example usage:
    elev = AWElevation.fromElevdump("elevdump.txt", elevationOffset=10.0)