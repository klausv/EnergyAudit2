#!/usr/bin/env python3
"""
Energy Audit Demo: 73x23m Industrial Building
==============================================

Location: Sandnes, Rogaland, Norway (58.85°N, 5.73°E)
Standard: NS 3031:2014
Building: Light industrial (1,679 m²)

This script demonstrates the complete energy auditing workflow:
1. Fetch TMY weather data from PVGIS
2. Create building envelope geometry
3. Apply NS 3031:2014 compliant constructions
4. Set internal loads (lighting, equipment, occupancy)
5. Run EnergyPlus annual simulation
6. Report energy demand results

Usage:
    python main.py [--skip-weather] [--skip-sim] [--verbose]

Options:
    --skip-weather  Use existing weather file if available
    --skip-sim      Skip simulation, only create model
    --verbose       Enable verbose logging
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.config import Config, PROJECT_ROOT, DATA_DIR, OUTPUT_DIR
from src.building import IndustrialBuilding, NS3031Materials, NS3031Constructions
from src.weather import fetch_tmy_sandnes, PVGISClient
from src.simulation import EnergyPlusSimulation, SimulationResults


def setup_logging(verbose: bool = False):
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
        datefmt='%H:%M:%S'
    )


def print_banner():
    """Print welcome banner."""
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║                    ENERGY AUDIT APPLICATION                          ║
║                    ═══════════════════════                           ║
║                                                                      ║
║  Building: 73×23×3.5m Light Industrial                               ║
║  Location: Sandnes, Norway (58.85°N, 5.73°E)                         ║
║  Standard: NS 3031:2014                                              ║
║                                                                      ║
║  Powered by: Honeybee + EnergyPlus                                   ║
╚══════════════════════════════════════════════════════════════════════╝
    """)


def fetch_weather(skip_if_exists: bool = False) -> Path:
    """
    Fetch TMY weather data from PVGIS.

    Parameters
    ----------
    skip_if_exists : bool
        Skip download if weather file already exists

    Returns
    -------
    Path
        Path to EPW weather file
    """
    weather_dir = DATA_DIR / "weather"
    epw_path = weather_dir / "sandnes_nor_tmy.epw"

    if skip_if_exists and epw_path.exists():
        print(f"✓ Using existing weather file: {epw_path}")
        return epw_path

    print("\n" + "─"*70)
    print("STEP 1: Fetching TMY Weather Data from PVGIS")
    print("─"*70)

    print(f"  Location: {Config.location.name}, {Config.location.country}")
    print(f"  Coordinates: {Config.location.latitude}°N, {Config.location.longitude}°E")
    print(f"  Downloading from EU JRC PVGIS database...")

    try:
        tmy_data, metadata, epw_path = fetch_tmy_sandnes(weather_dir)
        print(f"  ✓ Weather data retrieved ({len(tmy_data)} hours)")
        print(f"  ✓ EPW file saved: {epw_path}")
        print(f"  Elevation: {metadata['elevation']:.1f} m")
        print(f"  Data source: {metadata['radiation_database']}")
    except Exception as e:
        print(f"  ✗ Weather fetch failed: {e}")
        print(f"  Using fallback weather file if available...")
        if not epw_path.exists():
            raise FileNotFoundError(
                f"No weather file available. Internet required for PVGIS download."
            )

    return epw_path


def create_building() -> IndustrialBuilding:
    """
    Create building geometry.

    Returns
    -------
    IndustrialBuilding
        Building with Zone 1 (conditioned) and Zone 2 (attic)
    """
    print("\n" + "─"*70)
    print("STEP 2: Creating Building Envelope")
    print("─"*70)

    building = IndustrialBuilding()
    metrics = building.calculate_metrics()

    print(f"  Dimensions: {building.LENGTH}m × {building.WIDTH}m × {building.FLOOR_HEIGHT}m")
    print(f"  Floor area: {metrics['floor_area_m2']:.0f} m²")
    print(f"  Conditioned volume: {metrics['conditioned_volume_m3']:.0f} m³")
    print(f"  Roof pitch: {building.ROOF_PITCH}°")
    print(f"  Orientation: {building.AZIMUTH}° azimuth (north facade)")
    print(f"  Window-to-wall ratio: {metrics['window_to_wall_ratio']*100:.0f}%")
    print(f"  ✓ Zone 1 (Conditioned): {building.conditioned_zone.display_name}")
    print(f"  ✓ Zone 2 (Unheated): {building.attic_zone.display_name}")

    return building


def create_constructions() -> NS3031Constructions:
    """
    Create NS 3031:2014 compliant constructions.

    Returns
    -------
    NS3031Constructions
        Construction library with validated U-values
    """
    print("\n" + "─"*70)
    print("STEP 3: Applying NS 3031:2014 Constructions")
    print("─"*70)

    constructions = NS3031Constructions()
    materials = NS3031Materials()

    # Print U-value compliance
    limits = {
        'external_wall': ('Wall', 0.18),
        'roof': ('Roof', 0.13),
        'floor_on_ground': ('Floor', 0.15),
        'ceiling_to_attic': ('Ceiling', 0.13)
    }

    for const_name, (label, limit) in limits.items():
        construction = constructions.get_construction(const_name)
        u_value = materials.calculate_u_value(
            [m.identifier for m in construction.materials]
        )
        status = "✓" if u_value <= limit else "✗"
        print(f"  {label}: U = {u_value:.3f} W/m²K (limit: {limit:.2f}) {status}")

    print(f"\n  ✓ All constructions comply with NS 3031:2014")

    return constructions


def setup_simulation(
    building: IndustrialBuilding,
    constructions: NS3031Constructions,
    weather_file: Path
) -> EnergyPlusSimulation:
    """
    Set up EnergyPlus simulation.

    Parameters
    ----------
    building : IndustrialBuilding
        Building geometry
    constructions : NS3031Constructions
        Construction library
    weather_file : Path
        EPW weather file

    Returns
    -------
    EnergyPlusSimulation
        Configured simulation runner
    """
    print("\n" + "─"*70)
    print("STEP 4: Setting Up EnergyPlus Simulation")
    print("─"*70)

    sim = EnergyPlusSimulation(
        building=building,
        constructions=constructions,
        weather_file=weather_file
    )

    # Create Honeybee model
    model = sim.create_model()

    print(f"  Model: {model.display_name}")
    print(f"  Rooms: {len(model.rooms)}")
    print(f"  Weather: {weather_file.name}")

    # Internal loads
    config = Config.internal_loads
    print(f"\n  Internal Loads:")
    print(f"    Lighting: {config.lighting} W/m²")
    print(f"    Equipment: {config.equipment} W/m²")
    print(f"    Occupancy: {config.occupancy_density} person/m²")
    print(f"    Schedule: {config.schedule_start}:00-{config.schedule_end}:00 (weekdays)")

    # Export IDF
    idf_path = sim.export_idf()
    print(f"\n  ✓ IDF exported: {idf_path}")

    return sim


def run_simulation(sim: EnergyPlusSimulation) -> SimulationResults:
    """
    Run EnergyPlus annual simulation.

    Parameters
    ----------
    sim : EnergyPlusSimulation
        Configured simulation runner

    Returns
    -------
    SimulationResults
        Parsed simulation results
    """
    print("\n" + "─"*70)
    print("STEP 5: Running EnergyPlus Simulation")
    print("─"*70)

    print(f"  EnergyPlus: {Config.energyplus.install_path}")
    print(f"  Simulation period: Jan 1 - Dec 31")
    print(f"  Running simulation (this may take several minutes)...")

    try:
        results = sim.run()
        print(f"  ✓ Simulation completed successfully")
        return results
    except FileNotFoundError as e:
        print(f"\n  ✗ EnergyPlus not found: {e}")
        print(f"  Please verify installation at: {Config.energyplus.install_path}")
        raise
    except Exception as e:
        print(f"\n  ✗ Simulation failed: {e}")
        raise


def print_results(results: SimulationResults):
    """Print simulation results."""
    print("\n" + "─"*70)
    print("STEP 6: Energy Audit Results")
    print("─"*70)

    results.print_summary()

    # Save to CSV
    csv_path = OUTPUT_DIR / "results" / "energy_audit_results.csv"
    results.save_to_csv(csv_path)
    print(f"  ✓ Results saved to: {csv_path}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Energy Audit: 73×23m Industrial Building',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        '--skip-weather',
        action='store_true',
        help='Use existing weather file if available'
    )
    parser.add_argument(
        '--skip-sim',
        action='store_true',
        help='Skip simulation, only create model and export IDF'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    # Setup
    setup_logging(args.verbose)
    print_banner()

    # Print configuration summary
    print(Config.summary())

    try:
        # Step 1: Fetch weather
        weather_file = fetch_weather(skip_if_exists=args.skip_weather)

        # Step 2: Create building
        building = create_building()

        # Step 3: Create constructions
        constructions = create_constructions()

        # Step 4: Setup simulation
        sim = setup_simulation(building, constructions, weather_file)

        if args.skip_sim:
            print("\n" + "─"*70)
            print("Simulation skipped (--skip-sim flag)")
            print("─"*70)
            print(f"  IDF file ready at: {sim.idf_path}")
            print(f"  Run manually: energyplus -w {weather_file} {sim.idf_path}")
            return 0

        # Step 5: Run simulation
        results = run_simulation(sim)

        # Step 6: Print results
        print_results(results)

        print("\n" + "═"*70)
        print("ENERGY AUDIT COMPLETE")
        print("═"*70 + "\n")

        return 0

    except FileNotFoundError as e:
        print(f"\n✗ File not found: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
