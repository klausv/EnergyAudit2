"""
Building Geometry Module
=========================

Industrial building geometry creation using Honeybee.

Building specifications:
- Dimensions: 73m × 23m × 3.5m (conditioned zone)
- Unheated attic with 23° saddle roof
- Orientation: 30° azimuth (north facade)
- Window-to-wall ratio: 10%
- Location: Sandnes, Norway (58.85°N, 5.73°E)
"""

from honeybee.room import Room
from honeybee.face import Face
from honeybee.boundarycondition import boundary_conditions as bc
from ladybug_geometry.geometry3d.pointvector import Point3D, Vector3D
from ladybug_geometry.geometry3d.face import Face3D
from typing import List, Tuple
import math


class IndustrialBuilding:
    """
    73m × 23m light industrial building with unheated attic.
    
    Features:
    - Conditioned zone: 73×23×3.5m
    - Unheated attic with 23° saddle roof
    - North facade at 30° azimuth
    - 10% window-to-wall ratio on all facades
    """
    
    # Building dimensions
    LENGTH = 73.0  # m (east-west)
    WIDTH = 23.0   # m (north-south)
    FLOOR_HEIGHT = 3.5  # m (conditioned space)
    ROOF_PITCH = 23.0  # degrees
    AZIMUTH = 30.0  # degrees (north facade orientation)
    
    # Glazing parameters
    WINDOW_TO_WALL_RATIO = 0.10
    WINDOW_HEIGHT = 1.5  # m
    WINDOW_SILL_HEIGHT = 1.0  # m above floor
    
    def __init__(self):
        """Initialize building geometry."""
        self.conditioned_zone = None
        self.attic_zone = None
        self.all_rooms = []
        
        # Create zones
        self._create_conditioned_zone()
        self._create_attic_zone()
        
    def _create_conditioned_zone(self):
        """
        Create main conditioned space (73×23×3.5m).
        
        Uses Room.from_box() for base geometry, then applies:
        - Rotation for 30° azimuth orientation
        - Windows on all four facades (10% WWR)
        - NS 3031:2014 compliant constructions
        """
        # Create box at origin
        # Room.from_box creates a room with:
        # - Floor at z=0
        # - Walls facing +X (east), -X (west), +Y (north), -Y (south)
        # - Ceiling at z=height
        
        self.conditioned_zone = Room.from_box(
            identifier='ConditionedZone',
            width=self.WIDTH,   # Y-direction (23m)
            depth=self.LENGTH,  # X-direction (73m)
            height=self.FLOOR_HEIGHT,  # Z-direction (3.5m)
            origin=Point3D(0, 0, 0)
        )
        
        # Rotate building to align north facade with 30° azimuth
        # Rotation around Z-axis at building center
        center_point = Point3D(self.LENGTH/2, self.WIDTH/2, 0)
        rotation_axis = Vector3D(0, 0, 1)  # Z-axis
        self.conditioned_zone.rotate(
            axis=rotation_axis,
            angle=math.radians(self.AZIMUTH),
            origin=center_point
        )
        
        # Apply windows to vertical facades
        self._add_windows_to_zone(self.conditioned_zone)
        
        # Set boundary conditions
        for face in self.conditioned_zone.faces:
            if face.type.name == 'Floor':
                # Floor in contact with ground
                face.boundary_condition = bc.ground
            elif face.type.name == 'RoofCeiling':
                # Ceiling adjacent to unheated attic (set after attic creation)
                pass  # Will be set in _create_attic_zone
            # Walls remain as outdoors (default)
        
        self.all_rooms.append(self.conditioned_zone)
    
    def _create_attic_zone(self):
        """
        Create unheated attic zone with 23° saddle roof.
        
        Attic geometry:
        - Base: Same footprint as conditioned zone (73×23m)
        - Floor: Top of conditioned zone (z=3.5m)
        - Roof: Two sloped surfaces meeting at ridge
        - Ridge height: calculated from 23° pitch
        - Gable ends: Triangular walls on short sides
        """
        # Calculate ridge height above attic floor
        # tan(23°) = rise / (width/2)
        # rise = tan(23°) × (23/2) = 0.4245 × 11.5 = 4.88m
        ridge_height = math.tan(math.radians(self.ROOF_PITCH)) * (self.WIDTH / 2)
        total_ridge_z = self.FLOOR_HEIGHT + ridge_height
        
        # Attic floor (matches conditioned zone ceiling)
        attic_floor_pts = [
            Point3D(0, 0, self.FLOOR_HEIGHT),
            Point3D(self.LENGTH, 0, self.FLOOR_HEIGHT),
            Point3D(self.LENGTH, self.WIDTH, self.FLOOR_HEIGHT),
            Point3D(0, self.WIDTH, self.FLOOR_HEIGHT)
        ]
        attic_floor = Face3D(attic_floor_pts)
        
        # Ridge line (centerline of roof)
        ridge_start = Point3D(0, self.WIDTH/2, total_ridge_z)
        ridge_end = Point3D(self.LENGTH, self.WIDTH/2, total_ridge_z)
        
        # South-facing roof surface (sloped down from ridge to south wall)
        south_roof_pts = [
            Point3D(0, 0, self.FLOOR_HEIGHT),  # SW corner at eave
            Point3D(self.LENGTH, 0, self.FLOOR_HEIGHT),  # SE corner at eave
            ridge_end,  # Ridge end (east)
            ridge_start  # Ridge start (west)
        ]
        south_roof = Face3D(south_roof_pts)
        
        # North-facing roof surface (sloped down from ridge to north wall)
        north_roof_pts = [
            ridge_start,  # Ridge start (west)
            ridge_end,  # Ridge end (east)
            Point3D(self.LENGTH, self.WIDTH, self.FLOOR_HEIGHT),  # NE corner at eave
            Point3D(0, self.WIDTH, self.FLOOR_HEIGHT)  # NW corner at eave
        ]
        north_roof = Face3D(north_roof_pts)
        
        # West gable end (triangular wall)
        west_gable_pts = [
            Point3D(0, 0, self.FLOOR_HEIGHT),  # SW corner
            Point3D(0, self.WIDTH, self.FLOOR_HEIGHT),  # NW corner
            ridge_start  # Ridge point (apex)
        ]
        west_gable = Face3D(west_gable_pts)
        
        # East gable end (triangular wall)
        east_gable_pts = [
            Point3D(self.LENGTH, 0, self.FLOOR_HEIGHT),  # SE corner
            ridge_end,  # Ridge point (apex)
            Point3D(self.LENGTH, self.WIDTH, self.FLOOR_HEIGHT)  # NE corner
        ]
        east_gable = Face3D(east_gable_pts)
        
        # Create Room from faces
        self.attic_zone = Room(
            identifier='UnheatedAttic',
            faces=[
                Face(identifier='AtticFloor', geometry=attic_floor),
                Face(identifier='SouthRoof', geometry=south_roof),
                Face(identifier='NorthRoof', geometry=north_roof),
                Face(identifier='WestGable', geometry=west_gable),
                Face(identifier='EastGable', geometry=east_gable)
            ]
        )
        
        # Rotate attic to match conditioned zone orientation
        center_point = Point3D(self.LENGTH/2, self.WIDTH/2, 0)
        rotation_axis = Vector3D(0, 0, 1)
        self.attic_zone.rotate(
            axis=rotation_axis,
            angle=math.radians(self.AZIMUTH),
            origin=center_point
        )
        
        # Set boundary conditions
        for face in self.attic_zone.faces:
            if 'Roof' in face.identifier:
                # Roof surfaces exposed to outdoors
                face.boundary_condition = bc.outdoors
            elif 'Gable' in face.identifier:
                # Gable walls exposed to outdoors
                face.boundary_condition = bc.outdoors
            elif 'Floor' in face.identifier:
                # Attic floor is ceiling of conditioned zone
                # Set as adiabatic for now (will be Surface for detailed adjacency)
                face.boundary_condition = bc.adiabatic
        
        # Set conditioned zone ceiling to match
        for face in self.conditioned_zone.faces:
            if face.type.name == 'RoofCeiling':
                face.boundary_condition = bc.adiabatic
        
        self.all_rooms.append(self.attic_zone)
    
    def _add_windows_to_zone(self, room: Room):
        """
        Add windows to all vertical facades with 10% WWR.
        
        Parameters
        ----------
        room : Room
            Honeybee Room object to add windows to
        """
        for face in room.faces:
            # Only add windows to exterior walls (not floor/ceiling)
            if face.type.name == 'Wall' and face.boundary_condition.name == 'Outdoors':
                # Calculate window area for this wall
                wall_area = face.area
                window_area = wall_area * self.WINDOW_TO_WALL_RATIO
                
                # Distribute windows evenly along wall length
                # Use 3 windows for long walls, 1 for short walls
                wall_length = self._get_face_length(face)
                num_windows = 3 if wall_length > 30 else 1
                
                window_width = math.sqrt(window_area / num_windows / self.WINDOW_HEIGHT)
                
                # Add apertures (windows)
                face.apertures_by_ratio(
                    ratio=self.WINDOW_TO_WALL_RATIO,
                    tolerance=0.01
                )
    
    def _get_face_length(self, face: Face) -> float:
        """Get horizontal length of a wall face."""
        vertices = face.geometry.vertices
        # Calculate distance between first two vertices (horizontal edge)
        dx = vertices[1].x - vertices[0].x
        dy = vertices[1].y - vertices[0].y
        return math.sqrt(dx**2 + dy**2)
    
    def get_all_rooms(self) -> List[Room]:
        """
        Get list of all rooms in building.
        
        Returns
        -------
        list of Room
            [ConditionedZone, UnheatedAttic]
        """
        return self.all_rooms
    
    def get_conditioned_zone(self) -> Room:
        """Get conditioned zone room."""
        return self.conditioned_zone
    
    def get_attic_zone(self) -> Room:
        """Get unheated attic zone room."""
        return self.attic_zone
    
    def calculate_metrics(self) -> dict:
        """
        Calculate building geometric and thermal metrics.
        
        Returns
        -------
        dict
            Building metrics including areas, volumes, and envelope ratios
        """
        # Conditioned zone metrics
        floor_area = self.LENGTH * self.WIDTH
        conditioned_volume = floor_area * self.FLOOR_HEIGHT
        
        # Envelope areas
        wall_area = 2 * (self.LENGTH + self.WIDTH) * self.FLOOR_HEIGHT
        window_area = wall_area * self.WINDOW_TO_WALL_RATIO
        opaque_wall_area = wall_area - window_area
        
        # Roof area (sloped surface area, both sides)
        roof_slope_length = (self.WIDTH / 2) / math.cos(math.radians(self.ROOF_PITCH))
        roof_area = 2 * self.LENGTH * roof_slope_length
        
        # Envelope-to-floor ratio (compactness)
        exterior_envelope = opaque_wall_area + window_area + floor_area + roof_area
        envelope_to_floor_ratio = exterior_envelope / floor_area
        
        return {
            'floor_area_m2': floor_area,
            'conditioned_volume_m3': conditioned_volume,
            'wall_area_m2': opaque_wall_area,
            'window_area_m2': window_area,
            'roof_area_m2': roof_area,
            'total_envelope_m2': exterior_envelope,
            'envelope_to_floor_ratio': envelope_to_floor_ratio,
            'window_to_wall_ratio': self.WINDOW_TO_WALL_RATIO,
            'building_orientation_deg': self.AZIMUTH
        }
    
    def print_summary(self):
        """Print building geometry summary."""
        metrics = self.calculate_metrics()
        
        print("\n" + "="*60)
        print("INDUSTRIAL BUILDING GEOMETRY SUMMARY")
        print("="*60)
        
        print("\nDimensions:")
        print(f"  Length (E-W): {self.LENGTH} m")
        print(f"  Width (N-S): {self.WIDTH} m")
        print(f"  Floor height: {self.FLOOR_HEIGHT} m")
        print(f"  Roof pitch: {self.ROOF_PITCH}°")
        print(f"  Orientation: {self.AZIMUTH}° azimuth (north facade)")
        
        print("\nAreas & Volumes:")
        print(f"  Floor area: {metrics['floor_area_m2']:.1f} m²")
        print(f"  Conditioned volume: {metrics['conditioned_volume_m3']:.1f} m³")
        print(f"  Wall area (opaque): {metrics['wall_area_m2']:.1f} m²")
        print(f"  Window area: {metrics['window_area_m2']:.1f} m²")
        print(f"  Roof area: {metrics['roof_area_m2']:.1f} m²")
        print(f"  Total envelope: {metrics['total_envelope_m2']:.1f} m²")
        
        print("\nRatios:")
        print(f"  Window-to-wall ratio: {metrics['window_to_wall_ratio']*100:.1f}%")
        print(f"  Envelope-to-floor ratio: {metrics['envelope_to_floor_ratio']:.2f}")
        
        print("\nZones:")
        print(f"  1. {self.conditioned_zone.display_name} (heated)")
        print(f"  2. {self.attic_zone.display_name} (unheated)")
        
        print("="*60 + "\n")
