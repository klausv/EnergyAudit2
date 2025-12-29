"""Complete Building Setup Example - All Three Modules Integrated"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from weather.pvgis_client import PVGISClient
from building.materials import NS3031Materials
from building.constructions import NS3031Constructions
from building.geometry import IndustrialBuilding
from building.zones import configure_building_zones


def main():
    print("\n" + "="*70)
    print("ENERGY AUDIT 2.0 - Complete Building Setup")
    print("="*70)
    
    # Weather
    print("\n[1/6] Weather data client...")
    weather = PVGISClient()
    print(f"  ✓ Location: {weather.location_name} ({weather.latitude}°N, {weather.longitude}°E)")
    
    # Materials
    print("\n[2/6] Materials library...")
    materials = NS3031Materials()
    print(f"  ✓ Loaded {len(materials.get_all_materials())} materials")
    
    # Constructions
    print("\n[3/6] Construction assemblies...")
    constructions = NS3031Constructions()
    print(f"  ✓ Created {len(constructions.get_all_constructions())} assemblies")
    
    # Show U-values using material keys
    wall_u = materials.calculate_u_value([
        'aluminum_siding', 'air_gap_ventilated', 'wind_barrier',
        'mineral_wool_wall', 'vapor_barrier', 'gypsum_board'
    ])
    roof_u = materials.calculate_u_value([
        'roofing_membrane', 'plywood', 'mineral_wool_roof',
        'vapor_barrier', 'steel_deck', 'gypsum_board'
    ])
    floor_u = materials.calculate_u_value([
        'concrete_150mm', 'xps_floor', 'vapor_barrier', 'gravel_drainage'
    ])
    
    print(f"\n  NS 3031:2014 Compliance:")
    print(f"    Wall:  U={wall_u:.3f} W/m²K (limit: 0.18) {'✓ PASS' if wall_u <= 0.18 else '✗ FAIL'}")
    print(f"    Roof:  U={roof_u:.3f} W/m²K (limit: 0.13) {'✓ PASS' if roof_u <= 0.13 else '✗ FAIL'}")
    print(f"    Floor: U={floor_u:.3f} W/m²K (limit: 0.15) {'✓ PASS' if floor_u <= 0.15 else '✗ FAIL'}")
    
    # Geometry
    print("\n[4/6] Building geometry...")
    building = IndustrialBuilding()
    metrics = building.calculate_metrics()
    print(f"  ✓ Created {building.LENGTH}×{building.WIDTH}×{building.FLOOR_HEIGHT}m building")
    print(f"    Floor area: {metrics['floor_area_m2']:.0f} m²")
    print(f"    Volume: {metrics['conditioned_volume_m3']:.0f} m³")
    print(f"    Windows: {metrics['window_area_m2']:.1f} m² ({metrics['window_to_wall_ratio']*100:.0f}% WWR)")
    
    # Zones
    print("\n[5/6] Thermal zones...")
    conditioned, attic = configure_building_zones(
        building.get_conditioned_zone(),
        building.get_attic_zone()
    )
    print(f"  ✓ {conditioned.display_name} (heated, {conditioned.properties.energy.hvac is not None})")
    print(f"  ✓ {attic.display_name} (unheated buffer)")
    
    # Apply constructions
    print("\n[6/6] Applying constructions...")
    ext_wall = constructions.get_construction('external_wall')
    floor = constructions.get_construction('floor_on_ground')
    
    count = 0
    for face in conditioned.faces:
        if face.type.name == 'Wall':
            face.properties.energy.construction = ext_wall
            count += 1
        elif face.type.name == 'Floor':
            face.properties.energy.construction = floor
            count += 1
    print(f"  ✓ Applied to {count} surfaces")
    
    # Summary
    print("\n" + "="*70)
    print("✓ SETUP COMPLETE - All Three Modules Integrated")
    print("="*70)
    print(f"\nBuilding: {metrics['floor_area_m2']:.0f} m² industrial facility in Sandnes, Norway")
    print(f"Compliance: NS 3031:2014 {'✓ COMPLIANT' if all([wall_u <= 0.18, roof_u <= 0.13, floor_u <= 0.15]) else '✗ NON-COMPLIANT'}")
    print(f"\nModules Ready:")
    print(f"  [1] Weather - PVGIS TMY data fetcher")
    print(f"  [2] Materials - {len(materials.get_all_materials())} code-compliant materials")
    print(f"  [3] Geometry - {len(building.get_all_rooms())} thermal zones")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
