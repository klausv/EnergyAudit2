"""
Building Materials Library
===========================

Material definitions for energy simulation.

Target U-values (including surface resistances):
- External walls: 0.20 W/m²K (R = 5.00 m²K/W)
- Roof: 0.22 W/m²K (R = 4.55 m²K/W)
- Floor against ground: 0.30 W/m²K (R = 3.33 m²K/W)
- Windows: 1.2 W/m²K
"""

from honeybee_energy.material.opaque import EnergyMaterial, EnergyMaterialNoMass
from typing import Dict


class NS3031Materials:
    """
    Material library compliant with NS 3031:2014 building code.
    
    Provides pre-calculated materials for achieving required U-values
    in walls, roofs, and floors for Norwegian climate conditions.
    """
    
    def __init__(self):
        """Initialize material library with NS 3031:2014 compliant materials."""
        self.materials = self._create_materials()
    
    def _create_materials(self) -> Dict[str, EnergyMaterial]:
        """
        Create material library.
        
        Returns
        -------
        dict
            Dictionary of material name -> EnergyMaterial
        """
        materials = {}
        
        # ===== STRUCTURAL MATERIALS =====

        # Concrete (structural, high thermal mass)
        materials['concrete_200mm'] = EnergyMaterial(
            identifier='Concrete_200mm',
            thickness=0.20,  # 200mm
            conductivity=1.7,  # W/mK (normal weight concrete)
            density=2300,  # kg/m³
            specific_heat=880,  # J/kgK
            roughness='MediumRough'
        )
        
        materials['concrete_150mm'] = EnergyMaterial(
            identifier='Concrete_150mm',
            thickness=0.15,  # 150mm
            conductivity=1.7,
            density=2300,
            specific_heat=880,
            roughness='MediumRough'
        )
        
        # Steel deck (roof structure)
        materials['steel_deck'] = EnergyMaterial(
            identifier='SteelDeck_1mm',
            thickness=0.001,  # 1mm
            conductivity=45.0,  # W/mK (steel)
            density=7800,  # kg/m³
            specific_heat=500,  # J/kgK
            roughness='Smooth'
        )
        
        # ===== INSULATION MATERIALS =====
        # Thicknesses calculated to achieve target U-values INCLUDING
        # EnergyPlus surface resistances (Rsi=0.13, Rse=0.04 m²K/W)

        # Mineral wool for walls (achieving U=0.20 W/m²K)
        # R_total = 1/0.20 = 5.00 m²K/W
        # R_surfaces = 0.17 m²K/W, R_other_layers ≈ 0.15 m²K/W
        # R_insulation = 5.00 - 0.17 - 0.15 = 4.68 m²K/W
        # λ = 0.035 W/mK → thickness = 4.68 × 0.035 = 0.164m ≈ 165mm
        materials['mineral_wool_wall'] = EnergyMaterial(
            identifier='MineralWool_Wall_165mm',
            thickness=0.165,  # 165mm for U=0.20 W/m²K
            conductivity=0.035,  # W/mK (good quality mineral wool)
            density=50,  # kg/m³
            specific_heat=840,  # J/kgK
            roughness='Rough'
        )

        # Mineral wool for roof (achieving U=0.22 W/m²K)
        # R_total = 1/0.22 = 4.55 m²K/W
        # R_surfaces = 0.17 m²K/W, R_other_layers ≈ 0.25 m²K/W
        # R_insulation = 4.55 - 0.17 - 0.25 = 4.13 m²K/W
        # λ = 0.035 W/mK → thickness = 4.13 × 0.035 = 0.145m ≈ 150mm (rounded up)
        materials['mineral_wool_roof'] = EnergyMaterial(
            identifier='MineralWool_Roof_150mm',
            thickness=0.150,  # 150mm for U≈0.22 W/m²K
            conductivity=0.035,  # W/mK
            density=50,  # kg/m³
            specific_heat=840,  # J/kgK
            roughness='Rough'
        )

        # XPS foam for floor (achieving U=0.30 W/m²K)
        # R_total = 1/0.30 = 3.33 m²K/W
        # R_surfaces = 0.13 m²K/W (ground contact, interior only)
        # R_other_layers ≈ 0.25 m²K/W (concrete, vapor barrier, gravel)
        # R_insulation = 3.33 - 0.13 - 0.25 = 2.95 m²K/W
        # λ = 0.030 W/mK → thickness = 2.95 × 0.030 = 0.089m ≈ 90mm
        materials['xps_floor'] = EnergyMaterial(
            identifier='XPS_Floor_90mm',
            thickness=0.090,  # 90mm extruded polystyrene for U=0.30 W/m²K
            conductivity=0.030,  # W/mK (XPS has better moisture resistance)
            density=35,  # kg/m³
            specific_heat=1400,  # J/kgK
            roughness='Smooth'
        )
        
        # ===== CLADDING & FINISHES =====
        
        # Aluminum siding (external cladding)
        materials['aluminum_siding'] = EnergyMaterial(
            identifier='AluminumSiding_3mm',
            thickness=0.003,  # 3mm
            conductivity=160.0,  # W/mK (aluminum)
            density=2700,  # kg/m³
            specific_heat=880,  # J/kgK
            roughness='Smooth'
        )
        
        # Gypsum board (interior finish)
        materials['gypsum_board'] = EnergyMaterial(
            identifier='GypsumBoard_13mm',
            thickness=0.013,  # 13mm (standard 1/2")
            conductivity=0.16,  # W/mK
            density=800,  # kg/m³
            specific_heat=1090,  # J/kgK
            roughness='Smooth'
        )
        
        # Plywood sheathing (structural)
        materials['plywood'] = EnergyMaterial(
            identifier='Plywood_12mm',
            thickness=0.012,  # 12mm
            conductivity=0.13,  # W/mK
            density=540,  # kg/m³
            specific_heat=1210,  # J/kgK
            roughness='MediumRough'
        )
        
        # ===== MEMBRANE & BARRIER LAYERS =====
        
        # Vapor barrier (polyethylene sheet)
        materials['vapor_barrier'] = EnergyMaterial(
            identifier='VaporBarrier_0.2mm',
            thickness=0.0002,  # 0.2mm
            conductivity=0.33,  # W/mK (polyethylene)
            density=920,  # kg/m³
            specific_heat=1800,  # J/kgK
            roughness='Smooth'
        )
        
        # Wind barrier membrane (breathable)
        materials['wind_barrier'] = EnergyMaterial(
            identifier='WindBarrier_0.5mm',
            thickness=0.0005,  # 0.5mm
            conductivity=0.17,  # W/mK
            density=130,  # kg/m³
            specific_heat=1500,  # J/kgK
            roughness='Smooth'
        )
        
        # Roofing membrane (waterproofing)
        materials['roofing_membrane'] = EnergyMaterial(
            identifier='RoofingMembrane_4mm',
            thickness=0.004,  # 4mm
            conductivity=0.23,  # W/mK (bitumen-based)
            density=1100,  # kg/m³
            specific_heat=1000,  # J/kgK
            roughness='Rough'
        )
        
        # ===== AIR GAPS (for ventilated facades/roofs) =====
        
        # Ventilated air gap (25mm) - modeled as no-mass material
        materials['air_gap_ventilated'] = EnergyMaterialNoMass(
            identifier='AirGap_Ventilated_25mm',
            r_value=0.18,  # m²K/W (ventilated cavity, limited R-value)
            roughness='Rough'
        )
        
        # Closed air gap (50mm) - higher R-value
        materials['air_gap_closed'] = EnergyMaterialNoMass(
            identifier='AirGap_Closed_50mm',
            r_value=0.17,  # m²K/W (unventilated cavity)
            roughness='Smooth'
        )
        
        # ===== GROUND CONTACT =====
        
        # Gravel drainage layer
        materials['gravel_drainage'] = EnergyMaterial(
            identifier='Gravel_100mm',
            thickness=0.10,  # 100mm
            conductivity=2.0,  # W/mK (compacted gravel)
            density=1840,  # kg/m³
            specific_heat=840,  # J/kgK
            roughness='Rough'
        )
        
        return materials
    
    def get_material(self, name: str) -> EnergyMaterial:
        """
        Get material by name or identifier.

        Parameters
        ----------
        name : str
            Material key or identifier

        Returns
        -------
        EnergyMaterial
            Honeybee energy material object
        """
        # Try direct key lookup first
        if name in self.materials:
            return self.materials[name]

        # Try to find by identifier
        for key, material in self.materials.items():
            if material.identifier == name:
                return material

        raise KeyError(f"Material '{name}' not found. Available: {list(self.materials.keys())}")
    
    def get_all_materials(self) -> Dict[str, EnergyMaterial]:
        """Get all materials in library."""
        return self.materials
    
    def calculate_u_value(self, material_layers: list) -> float:
        """
        Calculate U-value for a construction assembly.
        
        Parameters
        ----------
        material_layers : list of str
            List of material names (ordered from exterior to interior)
            
        Returns
        -------
        float
            U-value (W/m²K)
            
        Notes
        -----
        U = 1 / (Rsi + ΣR_materials + Rse)
        where:
        - Rsi = 0.13 m²K/W (interior surface resistance)
        - Rse = 0.04 m²K/W (exterior surface resistance)
        - ΣR_materials = sum of thermal resistances (thickness/conductivity)
        """
        R_si = 0.13  # Interior surface resistance
        R_se = 0.04  # Exterior surface resistance
        
        R_materials = 0.0
        for layer_name in material_layers:
            material = self.get_material(layer_name)
            
            if isinstance(material, EnergyMaterialNoMass):
                R_materials += material.r_value
            else:
                # R = thickness / conductivity
                R_materials += material.thickness / material.conductivity
        
        R_total = R_si + R_materials + R_se
        U_value = 1.0 / R_total
        
        return U_value
    
    @staticmethod
    def validate_u_value(u_value: float, element_type: str) -> bool:
        """
        Validate U-value against NS 3031:2014 requirements.
        
        Parameters
        ----------
        u_value : float
            Calculated U-value (W/m²K)
        element_type : str
            One of: 'wall', 'roof', 'floor', 'window'
            
        Returns
        -------
        bool
            True if compliant with code
        """
        requirements = {
            'wall': 0.20,
            'roof': 0.22,
            'floor': 0.30,
            'window': 1.2
        }
        
        if element_type not in requirements:
            raise ValueError(f"Unknown element type '{element_type}'. Use: {list(requirements.keys())}")
        
        max_u = requirements[element_type]
        # Allow 1% tolerance for rounding errors in material calculations
        tolerance = 0.01
        is_compliant = u_value <= max_u * (1 + tolerance)

        return is_compliant
