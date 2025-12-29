"""
Configuration Module
====================

Project-wide configuration and constants.
"""

from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import os


# Project paths
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "output"
WEATHER_DIR = DATA_DIR / "weather"
MATERIALS_DIR = DATA_DIR / "materials"
IDF_DIR = OUTPUT_DIR / "idf"
RESULTS_DIR = OUTPUT_DIR / "results"


@dataclass
class BuildingConfig:
    """Building envelope configuration"""

    # Dimensions (meters)
    length: float = 73.0
    width: float = 23.0
    height: float = 3.5

    # Roof
    roof_tilt: float = 23.0  # degrees

    # Orientation (azimuth angles in degrees)
    orientation: float = 30.0  # North facade azimuth

    # Calculated properties
    @property
    def floor_area(self) -> float:
        """Floor area in m²"""
        return self.length * self.width

    @property
    def volume(self) -> float:
        """Volume in m³"""
        return self.floor_area * self.height

    @property
    def facade_azimuths(self) -> dict:
        """Azimuth angles for each facade"""
        return {
            "north": self.orientation,          # 30°
            "east": self.orientation + 90,      # 120°
            "south": self.orientation + 180,    # 210°
            "west": self.orientation + 270,     # 300°
        }


@dataclass
class NS3031Config:
    """Norwegian building code NS 3031:2014 requirements"""

    # U-values (W/m²K)
    u_wall: float = 0.20
    u_roof: float = 0.22
    u_floor: float = 0.30
    u_window: float = 1.2

    # TODO: Add thermal bridge Ψ-values (W/mK) for:
    #   - Wall/floor junction (Ψ ≈ 0.05-0.10)
    #   - Wall/roof junction (Ψ ≈ 0.05-0.10)
    #   - Window perimeter (Ψ ≈ 0.03-0.05)
    #   - Corners (Ψ ≈ 0.03-0.05)
    #   Thermal bridges can add 10-30% to heat loss in well-insulated buildings

    # Construction thicknesses (meters)
    thickness_wall: float = 0.20
    thickness_roof: float = 0.20
    thickness_floor: float = 0.30

    # Window-to-wall ratio
    wwr: float = 0.10  # 10%

    # Air tightness
    infiltration_ach: float = 1.5  # ACH @ 50 Pa


@dataclass
class InternalLoadsConfig:
    """Internal loads for light industrial building"""

    # Power densities (W/m²)
    lighting: float = 11.0
    equipment: float = 15.0

    # Occupancy (persons/m²)
    occupancy_density: float = 0.05

    # Air tightness
    infiltration_ach: float = 1.5  # ACH @ 50 Pa

    # Schedule (hours)
    schedule_start: int = 6   # 06:00
    schedule_end: int = 18    # 18:00
    weekdays_only: bool = True


@dataclass
class HVACConfig:
    """NS 3031:2014 HVAC configuration for occupied industrial building.

    Reference: NS 3031:2014 Table A.2 (Normerte brukerdata)

    Norwegian standard specifies for occupied buildings:
    - Heating setpoint: 21°C (standard occupied temperature)
    - Cooling setpoint: 26°C (summer comfort limit)
    - Setback: 15°C (unoccupied/night)

    Note: 17°C is for heavy industrial with significant physical activity.
    For normal occupied workspaces, 21°C is the standard.
    """

    # Temperature setpoints (°C) - NS 3031:2014 Table A.2
    heating_setpoint: float = 21.0      # Standard occupied temperature
    heating_setback: float = 15.0       # Unoccupied/night setback
    cooling_setpoint: float = 26.0      # Summer max temperature
    cooling_setback: float = 30.0       # No active cooling when unoccupied

    # Ventilation rates - NS 3031:2014 Table A.3
    # For industrial: 7 l/s per person + 0.7 l/s per m²
    ventilation_per_person: float = 7.0     # l/s per person
    ventilation_per_area: float = 0.7       # l/s per m²

    # Heat recovery efficiency (typical for Norwegian buildings)
    heat_recovery_efficiency: float = 0.80  # 80% sensible heat recovery

    # System efficiency factors
    heating_efficiency: float = 0.95        # Condensing boiler/heat pump
    cooling_cop: float = 3.0                # Cooling COP if needed


@dataclass
class LocationConfig:
    """Location configuration for Sandnes, Norway"""

    name: str = "Sandnes"
    country: str = "Norway"
    latitude: float = 58.85
    longitude: float = 5.73
    timezone: str = "Europe/Oslo"
    elevation: float = 10.0  # meters above sea level


@dataclass
class EnergyPlusConfig:
    """EnergyPlus simulation configuration"""

    # Installation path (WSL)
    install_path: str = "/home/klaus/EnergyPlus-25-2-0"

    # Simulation parameters
    timestep: int = 4  # timesteps per hour
    run_period_start: tuple = (1, 1)   # Jan 1
    run_period_end: tuple = (12, 31)   # Dec 31

    @property
    def energyplus_exe(self) -> str:
        """Path to EnergyPlus executable"""
        return os.path.join(self.install_path, "energyplus")

    def verify_installation(self) -> bool:
        """Check if EnergyPlus is installed"""
        return os.path.exists(self.energyplus_exe)


class Config:
    """Main configuration class combining all configs"""

    building = BuildingConfig()
    ns3031 = NS3031Config()
    internal_loads = InternalLoadsConfig()
    hvac = HVACConfig()
    location = LocationConfig()
    energyplus = EnergyPlusConfig()

    @classmethod
    def summary(cls) -> str:
        """Return configuration summary"""
        return f"""
Energy Audit Configuration
==========================
Location: {cls.location.name}, {cls.location.country}
         ({cls.location.latitude}°N, {cls.location.longitude}°E)

Building:
  Dimensions: {cls.building.length}m × {cls.building.width}m × {cls.building.height}m
  Floor Area: {cls.building.floor_area:.0f} m²
  Volume: {cls.building.volume:.0f} m³
  Orientation: {cls.building.orientation}° (north facade)
  Roof Tilt: {cls.building.roof_tilt}°

NS 3031:2014 Requirements:
  Wall U-value: {cls.ns3031.u_wall} W/m²K
  Roof U-value: {cls.ns3031.u_roof} W/m²K
  Floor U-value: {cls.ns3031.u_floor} W/m²K
  Window U-value: {cls.ns3031.u_window} W/m²K
  WWR: {cls.ns3031.wwr*100:.0f}%

Internal Loads:
  Lighting: {cls.internal_loads.lighting} W/m²
  Equipment: {cls.internal_loads.equipment} W/m²
  Occupancy: {cls.internal_loads.occupancy_density} person/m²
"""


if __name__ == "__main__":
    print(Config.summary())
