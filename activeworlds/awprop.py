import time

CELL_SIZE = 128

class AWProperty:
    TYPE_OBJECT = 0
    TYPE_CAMERA = 1
    TYPE_ZONE = 2
    TYPE_PARTICLE_EMITTER = 3
    TYPE_MOVER = 4

    def __init__(self, citizenID = 1, createdTS = None,
                       position = None, orientation = None,
                       objectType = 0, name = None, description = None,
                       action = None, data = None):
        self.citizenID = citizenID
        self.createdTS = createdTS if createdTS is not None else time.time()
        self.position = position if position is not None else (0.0, 0.0, 0.0)
        self.orientation = orientation if orientation is not None else (0.0, 0.0, 0.0)
        self.objectType = objectType or AWProperty.TYPE_OBJECT
        self.name = name or ""
        self.description = description or ""
        self.action = action or ""
        self.data = data or b""
    
    @property
    def x(self):
        return self.position[0]
    
    @x.setter
    def x(self, value):
        self.position = (value, self.position[1], self.position[2])

    @property
    def y(self):
        return self.position[1]
    
    @y.setter
    def y(self, value):
        self.position = (self.position[0], value, self.position[2])
    
    @property
    def z(self):
        return self.position[2]
    
    @z.setter
    def z(self, value):
        self.position = (self.position[0], self.position[1], value)

    @property
    def yaw(self):
        return self.orientation[1]
    
    @yaw.setter
    def yaw(self, value):
        self.orientation = (self.orientation[0], value, self.orientation[2])
    
    @property
    def tilt(self):
        return self.orientation[0]
    
    @tilt.setter
    def tilt(self, value):
        self.orientation = (value, self.orientation[1], self.orientation[2])
    
    @property
    def roll(self):
        return self.orientation[2]
    
    @roll.setter
    def roll(self, value):
        self.orientation = (self.orientation[0], self.orientation[1], value)


class AWProperties:
    def __init__(self):
        self.properties = []

    def add_property(self, prop):
        self.properties.append(prop)

    def remove_property(self, property):
        if property in self.properties:
            self.properties.remove(property)
        else:
            raise ValueError("Property not found in properties list")
    
    def __iter__(self):
        return iter(self.properties)
    
    def __len__(self):
        return len(self.properties)
    
    def __getitem__(self, index):
        return self.properties[index]

    @classmethod
    def fromPropdump(cls, cellData):
        lines = None
        if type(cellData) == list:
            lines = cellData
        
        elif type(cellData) == str:
            with open(cellData, 'rb') as f:
                lines = f.readlines()
        
        elif hasattr(cellData, 'readlines'):
            lines = cellData.readlines()
        
        # Check first line for propdump version
        if not lines or not lines[0].strip().startswith(b"propdump version "):
            raise ValueError("Invalid propdump data: first line must be 'propdump version X'")
        
        # Extract version number and validate
        version = int(lines[0].strip().split()[-1])
        if version < 3:
            raise ValueError(f"Unsupported propdump version: {version}")
        
        self = cls()
        for i, line in enumerate(lines[1:], start=2):
            line = line.strip()
            if not line:
                continue
            
            parts = line.split(maxsplit=13)
            if len(parts) < 13:
                raise ValueError(f"Line {i}: expected at least 13 integers, got {len(parts)}")

            try:
                header = list(map(lambda x: int(x.decode()), parts[:13]))
            except ValueError as e:
                raise ValueError(f"Line {i}: invalid data - {e}")
            
            if version >= 4:
                (citizenID, createdTS, posX, posY, posZ, tilt, yaw, roll,
                 objType, nameLen, descLen, actionLen, dataLen) = header
                offset = 13
            else:
                (citizenID, createdTS, posX, posY, posZ, tilt, yaw, roll,
                 nameLen, descLen, actionLen) = header
                offset = 11

            remainder = parts[offset] if len(parts) > offset else ""

            # Normalize encoded newlines in propdump text
            remainder = remainder.replace(b"\x80\x7f", b"\r\n").replace(b"\x7f", b"\n")

            data_hex_len = dataLen * 2 if version >= 4 else 0
            total_len = nameLen + descLen + actionLen + data_hex_len
            if total_len > len(remainder):
                raise ValueError(f"Line {i}: data length mismatch (expected {total_len}, got {len(remainder)})")

            nameEnd = nameLen
            descEnd = nameEnd + descLen
            actionEnd = descEnd + actionLen
            dataEnd = actionEnd + data_hex_len

            name = remainder[:nameEnd]
            description = remainder[nameEnd:descEnd]
            action = remainder[descEnd:actionEnd]
            data_hex = remainder[actionEnd:dataEnd]

            try:
                data = bytes.fromhex(data_hex.decode()) if data_hex else b""
            except ValueError as e:
                raise ValueError(f"Line {i}: invalid hex data - {e}")

            prop = AWProperty(
                citizenID=citizenID,
                createdTS=createdTS,
                position=(posX / 1000, posY / 1000, posZ / 1000),
                orientation=(tilt / 100, yaw / 100, roll / 100),
                objectType=objType,
                name=name.decode('utf-8' if version == 5 else 'cp1252'),
                description=description.decode('utf-8' if version == 5 else 'cp1252'),
                action=action.decode('utf-8' if version == 5 else 'cp1252'),
                data=data
            )
            self.add_property(prop)
        
        return self

if __name__ == "__main__":
    # Example usage
    properties = AWProperties.fromPropdump("propdump.txt")
    for i, prop in enumerate(properties.properties):
        print(f"Property ID: {i}, Name: {prop.name}, Position: {prop.position}, orientation: {prop.orientation}")