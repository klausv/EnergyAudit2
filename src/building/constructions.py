"""
Construction Assemblies
=======================

Construction assemblies using NS3031Materials to achieve target U-values.

Target U-values (including surface resistances):
- External walls: U = 0.20 W/m²K
- Roof: U = 0.22 W/m²K
- Floor on ground: U = 0.30 W/m²K
- Interior partitions
"""

from honeybee_energy.construction.opaque import OpaqueConstruction
from .materials import NS3031Materials
from typing import Dict


class NS3031Constructions:
    """
    Construction assembly library compliant with NS 3031:2014.
    
    Provides pre-designed construction assemblies for Norwegian building code
    compliance in light industrial buildings.
    """
    
    def __init__(self):
        """Initialize construction library."""
        self.materials = NS3031Materials()
        self.constructions = self._create_constructions()
    
    def _create_constructions(self) -> Dict[str, OpaqueConstruction]:
        """
        Create construction assembly library.
        
        Returns
        -------
        dict
            Dictionary of construction name -> OpaqueConstruction
        """
        constructions = {}
        
        # ===== EXTERNAL WALL CONSTRUCTION =====
        # Target: U = 0.20 W/m²K
        # Assembly (exterior to interior):
        # 1. Aluminum siding (3mm)
        # 2. Ventilated air gap (25mm)
        # 3. Wind barrier (0.5mm)
        # 4. Mineral wool insulation (200mm) - PRIMARY THERMAL BARRIER
        # 5. Vapor barrier (0.2mm)
        # 6. Gypsum board (13mm)
        
        wall_layers = [
            self.materials.get_material('aluminum_siding'),
            self.materials.get_material('air_gap_ventilated'),
            self.materials.get_material('wind_barrier'),
            self.materials.get_material('mineral_wool_wall'),
            self.materials.get_material('vapor_barrier'),
            self.materials.get_material('gypsum_board')
        ]
        
        constructions['external_wall'] = OpaqueConstruction(
            identifier='ExternalWall_NS3031',
            materials=wall_layers
        )
        
        # Calculate and validate U-value
        wall_u = self.materials.calculate_u_value([
            'aluminum_siding',
            'air_gap_ventilated',
            'wind_barrier',
            'mineral_wool_wall',
            'vapor_barrier',
            'gypsum_board'
        ])
        assert self.materials.validate_u_value(wall_u, 'wall'), \
            f"Wall U-value {wall_u:.3f} exceeds limit 0.20 W/m²K"
        
        # ===== ROOF CONSTRUCTION =====
        # Target: U = 0.22 W/m²K
        # Assembly (exterior to interior):
        # 1. Roofing membrane (4mm waterproofing)
        # 2. Plywood deck (12mm)
        # 3. Mineral wool insulation (270mm) - PRIMARY THERMAL BARRIER
        # 4. Vapor barrier (0.2mm)
        # 5. Steel deck (1mm structural)
        # 6. Gypsum board (13mm ceiling finish)
        
        roof_layers = [
            self.materials.get_material('roofing_membrane'),
            self.materials.get_material('plywood'),
            self.materials.get_material('mineral_wool_roof'),
            self.materials.get_material('vapor_barrier'),
            self.materials.get_material('steel_deck'),
            self.materials.get_material('gypsum_board')
        ]
        
        constructions['roof'] = OpaqueConstruction(
            identifier='Roof_NS3031',
            materials=roof_layers
        )
        
        # Validate roof U-value
        roof_u = self.materials.calculate_u_value([
            'roofing_membrane',
            'plywood',
            'mineral_wool_roof',
            'vapor_barrier',
            'steel_deck',
            'gypsum_board'
        ])
        assert self.materials.validate_u_value(roof_u, 'roof'), \
            f"Roof U-value {roof_u:.3f} exceeds limit 0.22 W/m²K"
        
        # ===== FLOOR ON GROUND CONSTRUCTION =====
        # Target: U = 0.30 W/m²K
        # Assembly (top to bottom):
        # 1. Concrete slab (150mm structural + thermal mass)
        # 2. XPS insulation (200mm) - PRIMARY THERMAL BARRIER
        # 3. Vapor barrier (0.2mm moisture protection)
        # 4. Gravel drainage layer (100mm)
        
        floor_layers = [
            self.materials.get_material('concrete_150mm'),
            self.materials.get_material('xps_floor'),
            self.materials.get_material('vapor_barrier'),
            self.materials.get_material('gravel_drainage')
        ]
        
        constructions['floor_on_ground'] = OpaqueConstruction(
            identifier='FloorOnGround_NS3031',
            materials=floor_layers
        )
        
        # Validate floor U-value
        floor_u = self.materials.calculate_u_value([
            'concrete_150mm',
            'xps_floor',
            'vapor_barrier',
            'gravel_drainage'
        ])
        assert self.materials.validate_u_value(floor_u, 'floor'), \
            f"Floor U-value {floor_u:.3f} exceeds limit 0.30 W/m²K"
        
        # ===== INTERIOR PARTITION WALL =====
        # Lightweight construction for interior divisions
        # Assembly:
        # 1. Gypsum board (13mm)
        # 2. Air gap (closed, 50mm)
        # 3. Gypsum board (13mm)
        
        partition_layers = [
            self.materials.get_material('gypsum_board'),
            self.materials.get_material('air_gap_closed'),
            self.materials.get_material('gypsum_board')
        ]
        
        constructions['interior_partition'] = OpaqueConstruction(
            identifier='InteriorPartition',
            materials=partition_layers
        )
        
        # ===== CEILING TO UNHEATED ATTIC =====
        # Separates conditioned space from unheated attic
        # Target: U = 0.22 W/m²K (same as roof requirement)
        # Assembly (top to bottom):
        # 1. Plywood (12mm attic floor)
        # 2. Mineral wool insulation (270mm)
        # 3. Vapor barrier (0.2mm)
        # 4. Gypsum board (13mm ceiling)
        
        ceiling_layers = [
            self.materials.get_material('plywood'),
            self.materials.get_material('mineral_wool_roof'),
            self.materials.get_material('vapor_barrier'),
            self.materials.get_material('gypsum_board')
        ]
        
        constructions['ceiling_to_attic'] = OpaqueConstruction(
            identifier='CeilingToAttic_NS3031',
            materials=ceiling_layers
        )
        
        # Validate ceiling U-value
        ceiling_u = self.materials.calculate_u_value([
            'plywood',
            'mineral_wool_roof',
            'vapor_barrier',
            'gypsum_board'
        ])
        assert self.materials.validate_u_value(ceiling_u, 'roof'), \
            f"Ceiling U-value {ceiling_u:.3f} exceeds limit 0.22 W/m²K"
        
        # ===== ATTIC GABLE WALL =====
        # Uninsulated gable end walls in unheated attic
        # Assembly:
        # 1. Aluminum siding (3mm)
        # 2. Air gap (25mm ventilated)
        # 3. Plywood sheathing (12mm)
        
        gable_layers = [
            self.materials.get_material('aluminum_siding'),
            self.materials.get_material('air_gap_ventilated'),
            self.materials.get_material('plywood')
        ]
        
        constructions['attic_gable'] = OpaqueConstruction(
            identifier='AtticGable',
            materials=gable_layers
        )
        
        return constructions
    
    def get_construction(self, name: str) -> OpaqueConstruction:
        """
        Get construction assembly by name.
        
        Parameters
        ----------
        name : str
            Construction identifier
            
        Returns
        -------
        OpaqueConstruction
            Honeybee construction object
        """
        if name not in self.constructions:
            raise KeyError(
                f"Construction '{name}' not found. "
                f"Available: {list(self.constructions.keys())}"
            )
        return self.constructions[name]
    
    def get_all_constructions(self) -> Dict[str, OpaqueConstruction]:
        """Get all constructions in library."""
        return self.constructions
    
    def print_construction_summary(self, name: str):
        """
        Print detailed summary of construction assembly.
        
        Parameters
        ----------
        name : str
            Construction identifier
        """
        construction = self.get_construction(name)
        
        print(f"\n{'='*60}")
        print(f"Construction: {construction.display_name}")
        print(f"{'='*60}")
        
        print("\nLayer stack (exterior → interior):")
        print(f"{'Layer':<30} {'Thickness':<12} {'λ (W/mK)':<12}")
        print(f"{'-'*54}")
        
        total_thickness = 0.0
        for i, material in enumerate(construction.materials, 1):
            if hasattr(material, 'thickness'):
                thickness_mm = material.thickness * 1000
                total_thickness += material.thickness
                conductivity = material.conductivity
                print(f"{i}. {material.display_name:<27} "
                      f"{thickness_mm:>6.1f} mm   "
                      f"{conductivity:>6.3f}")
            else:
                # No-mass material
                print(f"{i}. {material.display_name:<27} "
                      f"{'(R-value)':>10}   "
                      f"{material.r_value:>6.3f} m²K/W")
        
        print(f"{'-'*54}")
        print(f"Total thickness: {total_thickness*1000:.1f} mm")
        
        # Calculate U-value
        material_names = [m.identifier.replace('_', ' ').lower() 
                         for m in construction.materials]
        u_value = self.materials.calculate_u_value(
            [m.identifier for m in construction.materials]
        )
        
        print(f"\nThermal performance:")
        print(f"  U-value: {u_value:.3f} W/m²K")
        print(f"  R-value: {1/u_value:.3f} m²K/W")
        
        # Check compliance
        element_types = {
            'ExternalWall': 'wall',
            'Roof': 'roof',
            'FloorOnGround': 'floor',
            'CeilingToAttic': 'roof'
        }
        
        for key, element_type in element_types.items():
            if key in construction.identifier:
                is_compliant = self.materials.validate_u_value(u_value, element_type)
                status = "✓ COMPLIANT" if is_compliant else "✗ NON-COMPLIANT"
                limit = {
                    'wall': 0.20,
                    'roof': 0.22,
                    'floor': 0.30
                }[element_type]
                print(f"  NS 3031:2014: {status} (limit: {limit:.2f} W/m²K)")
                break
        
        print(f"{'='*60}\n")


# Convenience function for quick access
def create_ns3031_constructions() -> NS3031Constructions:
    """Create and return NS 3031:2014 construction library."""
    return NS3031Constructions()
