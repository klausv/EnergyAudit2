"""
Integration Test for Parallel Module Implementation
====================================================

Tests the three independently developed modules:
1. Weather module (pvgis_client.py)
2. Materials module (materials.py + constructions.py)
3. Geometry module (geometry.py + zones.py)
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))


def test_weather_module():
    """Test weather module can be imported and initialized."""
    print("\n" + "="*60)
    print("TEST 1: Weather Module")
    print("="*60)
    
    from weather.pvgis_client import PVGISClient
    
    client = PVGISClient()
    print(f"✓ PVGISClient initialized")
    print(f"  Location: {client.location_name}")
    print(f"  Coordinates: {client.latitude}°N, {client.longitude}°E")
    
    # Note: Not fetching actual data to avoid API dependency in tests
    print(f"✓ Weather module ready (API fetch skipped in test)")
    
    return True


def test_materials_module():
    """Test materials and constructions modules."""
    print("\n" + "="*60)
    print("TEST 2: Materials Module")
    print("="*60)
    
    from building.materials import NS3031Materials
    from building.constructions import NS3031Constructions
    
    # Test materials
    materials = NS3031Materials()
    print(f"✓ NS3031Materials initialized")
    print(f"  Total materials: {len(materials.get_all_materials())}")
    
    # Test specific materials
    wall_insulation = materials.get_material('mineral_wool_wall')
    print(f"✓ Wall insulation: {wall_insulation.thickness*1000:.0f}mm, λ={wall_insulation.conductivity} W/mK")
    
    # Test constructions
    constructions = NS3031Constructions()
    print(f"✓ NS3031Constructions initialized")
    print(f"  Total constructions: {len(constructions.get_all_constructions())}")
    
    # Validate U-values
    wall_layers = ['aluminum_siding', 'air_gap_ventilated', 'wind_barrier',
                   'mineral_wool_wall', 'vapor_barrier', 'gypsum_board']
    wall_u = materials.calculate_u_value(wall_layers)
    wall_compliant = materials.validate_u_value(wall_u, 'wall')
    
    print(f"\n  Wall U-value: {wall_u:.3f} W/m²K")
    print(f"  NS 3031:2014 compliant: {'✓ YES' if wall_compliant else '✗ NO'}")
    
    roof_layers = ['roofing_membrane', 'plywood', 'mineral_wool_roof',
                   'vapor_barrier', 'steel_deck', 'gypsum_board']
    roof_u = materials.calculate_u_value(roof_layers)
    roof_compliant = materials.validate_u_value(roof_u, 'roof')
    
    print(f"  Roof U-value: {roof_u:.3f} W/m²K")
    print(f"  NS 3031:2014 compliant: {'✓ YES' if roof_compliant else '✗ NO'}")
    
    floor_layers = ['concrete_150mm', 'xps_floor', 'vapor_barrier', 'gravel_drainage']
    floor_u = materials.calculate_u_value(floor_layers)
    floor_compliant = materials.validate_u_value(floor_u, 'floor')
    
    print(f"  Floor U-value: {floor_u:.3f} W/m²K")
    print(f"  NS 3031:2014 compliant: {'✓ YES' if floor_compliant else '✗ NO'}")
    
    assert wall_compliant and roof_compliant and floor_compliant, "U-values not compliant!"
    
    return True


def test_geometry_module():
    """Test geometry and zones modules."""
    print("\n" + "="*60)
    print("TEST 3: Geometry Module")
    print("="*60)
    
    from building.geometry import IndustrialBuilding
    from building.zones import configure_building_zones
    
    # Create building
    building = IndustrialBuilding()
    print(f"✓ IndustrialBuilding created")
    
    # Check zones
    rooms = building.get_all_rooms()
    print(f"  Total zones: {len(rooms)}")
    print(f"  - {rooms[0].display_name}")
    print(f"  - {rooms[1].display_name}")
    
    # Get metrics
    metrics = building.calculate_metrics()
    print(f"\n  Floor area: {metrics['floor_area_m2']:.1f} m²")
    print(f"  Conditioned volume: {metrics['conditioned_volume_m3']:.1f} m³")
    print(f"  Window area: {metrics['window_area_m2']:.1f} m²")
    print(f"  WWR: {metrics['window_to_wall_ratio']*100:.1f}%")
    
    # Configure zones
    conditioned, attic = configure_building_zones(
        building.get_conditioned_zone(),
        building.get_attic_zone()
    )
    print(f"\n✓ Zones configured with loads and schedules")
    print(f"  Conditioned zone HVAC: {conditioned.properties.energy.hvac is not None}")
    print(f"  Attic zone HVAC: {attic.properties.energy.hvac is not None}")
    
    return True


def test_integration():
    """Test all three modules together."""
    print("\n" + "="*60)
    print("TEST 4: Integration Test")
    print("="*60)
    
    from weather.pvgis_client import PVGISClient
    from building.materials import NS3031Materials
    from building.constructions import NS3031Constructions
    from building.geometry import IndustrialBuilding
    from building.zones import configure_building_zones
    
    # Initialize all components
    weather = PVGISClient()
    materials = NS3031Materials()
    constructions = NS3031Constructions()
    building = IndustrialBuilding()
    
    print("✓ All modules initialized successfully")
    
    # Configure building
    conditioned, attic = configure_building_zones(
        building.get_conditioned_zone(),
        building.get_attic_zone()
    )
    
    # Apply constructions to building faces
    ext_wall = constructions.get_construction('external_wall')
    roof = constructions.get_construction('roof')
    floor = constructions.get_construction('floor_on_ground')
    
    for face in conditioned.faces:
        if face.type.name == 'Wall':
            face.properties.energy.construction = ext_wall
        elif face.type.name == 'Floor':
            face.properties.energy.construction = floor
        elif face.type.name == 'RoofCeiling':
            ceiling = constructions.get_construction('ceiling_to_attic')
            face.properties.energy.construction = ceiling
    
    print("✓ Constructions applied to building geometry")
    print("✓ Integration complete - all modules working together")
    
    return True


if __name__ == '__main__':
    print("\n" + "="*60)
    print("PARALLEL MODULE IMPLEMENTATION TEST SUITE")
    print("="*60)
    print("\nTesting three independently developed modules:")
    print("  1. Weather (pvgis_client.py)")
    print("  2. Materials (materials.py + constructions.py)")
    print("  3. Geometry (geometry.py + zones.py)")
    
    try:
        # Run tests
        test_weather_module()
        test_materials_module()
        test_geometry_module()
        test_integration()
        
        print("\n" + "="*60)
        print("ALL TESTS PASSED ✓")
        print("="*60)
        print("\nParallel implementation successful!")
        print("All three modules are functional and integrated.\n")
        
    except Exception as e:
        print(f"\n✗ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
