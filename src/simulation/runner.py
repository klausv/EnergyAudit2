"""
EnergyPlus Simulation Runner
============================

Execute EnergyPlus simulations using Honeybee models.

Workflow:
1. Create Honeybee Model from IndustrialBuilding
2. Apply NS3031 constructions to all surfaces
3. Set internal loads (lighting, equipment, occupancy)
4. Export to IDF format
5. Run EnergyPlus simulation
6. Parse and return results
"""

from pathlib import Path
from typing import Optional, Dict, Any
import subprocess
import shutil
import logging

from honeybee.model import Model
from honeybee.room import Room
from honeybee_energy.schedule.day import ScheduleDay
from honeybee_energy.schedule.ruleset import ScheduleRuleset
from honeybee_energy.schedule.rule import ScheduleRule
from honeybee_energy.load.lighting import Lighting
from honeybee_energy.load.equipment import ElectricEquipment
from honeybee_energy.load.people import People
from honeybee_energy.load.infiltration import Infiltration
from honeybee_energy.load.ventilation import Ventilation
from honeybee_energy.load.setpoint import Setpoint
from honeybee_energy.lib.programtypes import office_program
from honeybee_energy.simulation.parameter import SimulationParameter
from honeybee_energy.simulation.output import SimulationOutput
from honeybee_energy.simulation.runperiod import RunPeriod
from ladybug.dt import Time, Date

from ..building.geometry import IndustrialBuilding
from ..building.constructions import NS3031Constructions
from ..utils.config import Config, RESULTS_DIR, IDF_DIR

logger = logging.getLogger(__name__)


class EnergyPlusSimulation:
    """
    Run EnergyPlus simulation on industrial building model.

    Features:
    - Automatic construction assignment based on face type
    - NS 3031:2014 compliant constructions
    - Standard industrial internal loads
    - Weather file integration
    - Results parsing
    """

    def __init__(
        self,
        building: IndustrialBuilding,
        constructions: NS3031Constructions,
        weather_file: Path,
        output_dir: Optional[Path] = None
    ):
        """
        Initialize simulation runner.

        Parameters
        ----------
        building : IndustrialBuilding
            Building geometry with zones
        constructions : NS3031Constructions
            Construction library with materials
        weather_file : Path
            Path to EPW weather file
        output_dir : Path, optional
            Output directory for results (default: output/results/)
        """
        self.building = building
        self.constructions = constructions
        self.weather_file = Path(weather_file)
        self.output_dir = output_dir or RESULTS_DIR

        self.model = None
        self.idf_path = None
        self.results = None

        # EnergyPlus configuration
        self.energyplus_dir = Path(Config.energyplus.install_path)
        self.energyplus_exe = self.energyplus_dir / "energyplus"

    def create_model(self) -> Model:
        """
        Create Honeybee Model from building geometry.

        Returns
        -------
        Model
            Honeybee Model ready for simulation
        """
        logger.info("Creating Honeybee Model...")

        # Get rooms from building
        rooms = self.building.get_all_rooms()

        # Create model
        self.model = Model(
            identifier='IndustrialBuilding_NS3031',
            rooms=rooms,
            units='Meters'
        )

        # Apply constructions
        self._apply_constructions()

        # Set internal loads
        self._set_internal_loads()

        # Set HVAC system (IdealLoads with NS 3031 setpoints)
        self._set_hvac_system()

        # Set simulation parameters
        self._set_simulation_parameters()

        logger.info(f"Model created with {len(rooms)} rooms")
        return self.model

    def _apply_constructions(self):
        """Apply NS 3031:2014 constructions to all surfaces.

        TODO: Add thermal bridge modeling via EnergyPlus ZoneProperty:UserViewFactors
              or by adjusting effective U-values to account for linear thermal bridges.
              Thermal bridges (Ψ-values) can add 10-30% to envelope heat loss.
        """
        logger.info("Applying NS 3031 constructions...")

        # Construction mapping
        construction_map = {
            'Wall': 'external_wall',
            'Floor': 'floor_on_ground',
            'RoofCeiling': 'ceiling_to_attic'
        }

        for room in self.model.rooms:
            # Determine if room is conditioned or unheated attic
            is_conditioned = 'Conditioned' in room.identifier

            for face in room.faces:
                face_type = face.type.name
                bc_name = face.boundary_condition.name

                # Skip interior faces (Surface boundary)
                if bc_name == 'Surface':
                    continue

                # Assign construction based on face type and room
                if face_type == 'Wall':
                    if is_conditioned and bc_name == 'Outdoors':
                        construction = self.constructions.get_construction('external_wall')
                        face.properties.energy.construction = construction
                    elif 'Gable' in face.identifier:
                        construction = self.constructions.get_construction('attic_gable')
                        face.properties.energy.construction = construction

                elif face_type == 'Floor':
                    if bc_name == 'Ground':
                        construction = self.constructions.get_construction('floor_on_ground')
                        face.properties.energy.construction = construction

                elif face_type == 'RoofCeiling':
                    if is_conditioned:
                        # Ceiling adjacent to unheated attic
                        construction = self.constructions.get_construction('ceiling_to_attic')
                        face.properties.energy.construction = construction
                    elif 'Roof' in face.identifier:
                        # Actual roof surface in attic
                        construction = self.constructions.get_construction('roof')
                        face.properties.energy.construction = construction

        logger.info("Constructions applied to all surfaces")

    def _set_internal_loads(self):
        """Set internal loads for conditioned zone."""
        logger.info("Setting internal loads...")

        config = Config.internal_loads

        # Get conditioned zone
        conditioned_zone = self.building.get_conditioned_zone()

        # Create occupancy schedule (6:00 - 18:00 weekdays)
        occ_schedule = self._create_weekday_schedule(
            'OccupancySchedule',
            start_hour=config.schedule_start,
            end_hour=config.schedule_end,
            weekdays_only=config.weekdays_only
        )

        # Lighting load (11 W/m²)
        lighting = Lighting(
            identifier='LightingLoad',
            watts_per_area=config.lighting,
            schedule=occ_schedule
        )

        # Equipment load (15 W/m²)
        equipment = ElectricEquipment(
            identifier='EquipmentLoad',
            watts_per_area=config.equipment,
            schedule=occ_schedule
        )

        # People load (0.05 person/m²)
        people = People(
            identifier='OccupantLoad',
            people_per_area=config.occupancy_density,
            occupancy_schedule=occ_schedule
        )

        # Infiltration (1.5 ACH @ 50Pa → ~0.3 ACH normal)
        # Convert ACH50 to normal ACH: divide by 20 (approximate)
        infiltration_ach = config.infiltration_ach / 20.0

        # Create constant schedule for infiltration (always on)
        always_on_day = ScheduleDay(
            'AlwaysOn_Day',
            values=[1],
            times=[Time(0, 0)]
        )
        always_on_schedule = ScheduleRuleset(
            'AlwaysOn_Schedule',
            default_day_schedule=always_on_day
        )

        infiltration = Infiltration(
            identifier='InfiltrationLoad',
            flow_per_exterior_area=infiltration_ach * 2.8e-4,  # Convert to m³/s/m²
            schedule=always_on_schedule
        )

        # Apply to conditioned zone
        conditioned_zone.properties.energy.lighting = lighting
        conditioned_zone.properties.energy.electric_equipment = equipment
        conditioned_zone.properties.energy.people = people
        conditioned_zone.properties.energy.infiltration = infiltration

        logger.info(f"Internal loads set: {config.lighting} W/m² lighting, "
                   f"{config.equipment} W/m² equipment, "
                   f"{config.occupancy_density} person/m²")

    def _create_weekday_schedule(
        self,
        identifier: str,
        start_hour: int = 6,
        end_hour: int = 18,
        weekdays_only: bool = True
    ) -> ScheduleRuleset:
        """Create schedule for weekday operation."""
        # Occupied period (1.0 during work hours): Off until start, On until end, Off until midnight
        occupied_times = [Time(0, 0), Time(start_hour, 0), Time(end_hour, 0)]
        occupied_values = [0, 1, 0]  # Value until each time
        occupied_day = ScheduleDay(
            f'{identifier}_OccupiedDay',
            values=occupied_values,
            times=occupied_times
        )

        # Unoccupied period (0.0 all day)
        unoccupied_day = ScheduleDay(
            f'{identifier}_UnoccupiedDay',
            values=[0],
            times=[Time(0, 0)]
        )

        # Create schedule ruleset
        schedule = ScheduleRuleset(
            identifier=identifier,
            default_day_schedule=unoccupied_day if weekdays_only else occupied_day
        )

        if weekdays_only:
            # Add weekday rule
            weekday_rule = ScheduleRule(occupied_day)
            weekday_rule.apply_weekday = True
            weekday_rule.apply_saturday = False
            weekday_rule.apply_sunday = False
            schedule.add_rule(weekday_rule)

        return schedule

    def _set_hvac_system(self):
        """Set up HVAC system with NS 3031:2014 compliant setpoints.

        NS 3031:2014 Table A.2 specifies for Light Industrial (Lett industri):
        - Heating setpoint: 17°C during occupied hours
        - Setback temperature: 12°C during unoccupied hours
        - Cooling: 26°C (typically not required in Norwegian climate)
        """
        logger.info("Setting up HVAC system (NS 3031:2014)...")

        hvac_config = Config.hvac
        loads_config = Config.internal_loads

        # Get conditioned zone
        conditioned_zone = self.building.get_conditioned_zone()

        # Create heating setpoint schedule (17°C occupied, 12°C unoccupied)
        heating_occupied_times = [Time(0, 0), Time(loads_config.schedule_start, 0),
                                  Time(loads_config.schedule_end, 0)]
        heating_occupied_values = [hvac_config.heating_setback,
                                   hvac_config.heating_setpoint,
                                   hvac_config.heating_setback]

        heating_occupied_day = ScheduleDay(
            'HeatingSetpoint_OccupiedDay',
            values=heating_occupied_values,
            times=heating_occupied_times
        )

        heating_unoccupied_day = ScheduleDay(
            'HeatingSetpoint_UnoccupiedDay',
            values=[hvac_config.heating_setback],
            times=[Time(0, 0)]
        )

        heating_schedule = ScheduleRuleset(
            identifier='HeatingSetpointSchedule',
            default_day_schedule=heating_unoccupied_day if loads_config.weekdays_only else heating_occupied_day
        )

        if loads_config.weekdays_only:
            heating_weekday_rule = ScheduleRule(heating_occupied_day)
            heating_weekday_rule.apply_weekday = True
            heating_weekday_rule.apply_saturday = False
            heating_weekday_rule.apply_sunday = False
            heating_schedule.add_rule(heating_weekday_rule)

        # Create cooling setpoint schedule (26°C occupied, 30°C unoccupied)
        cooling_occupied_times = [Time(0, 0), Time(loads_config.schedule_start, 0),
                                  Time(loads_config.schedule_end, 0)]
        cooling_occupied_values = [hvac_config.cooling_setback,
                                   hvac_config.cooling_setpoint,
                                   hvac_config.cooling_setback]

        cooling_occupied_day = ScheduleDay(
            'CoolingSetpoint_OccupiedDay',
            values=cooling_occupied_values,
            times=cooling_occupied_times
        )

        cooling_unoccupied_day = ScheduleDay(
            'CoolingSetpoint_UnoccupiedDay',
            values=[hvac_config.cooling_setback],
            times=[Time(0, 0)]
        )

        cooling_schedule = ScheduleRuleset(
            identifier='CoolingSetpointSchedule',
            default_day_schedule=cooling_unoccupied_day if loads_config.weekdays_only else cooling_occupied_day
        )

        if loads_config.weekdays_only:
            cooling_weekday_rule = ScheduleRule(cooling_occupied_day)
            cooling_weekday_rule.apply_weekday = True
            cooling_weekday_rule.apply_saturday = False
            cooling_weekday_rule.apply_sunday = False
            cooling_schedule.add_rule(cooling_weekday_rule)

        # Create Setpoint object
        setpoint = Setpoint(
            identifier='NS3031_Setpoint',
            heating_schedule=heating_schedule,
            cooling_schedule=cooling_schedule
        )

        # Apply setpoint to conditioned zone
        conditioned_zone.properties.energy.setpoint = setpoint

        # NOTE: We don't use honeybee's IdealAirSystem here because it generates
        # HVACTemplate objects that require Autosize and cause issues with
        # EnergyPlus 25.2 when sizing is disabled.
        # Instead, we'll add native ZoneHVAC:IdealLoadsAirSystem objects directly
        # to the IDF in export_idf() method.
        # Store HVAC config for later use
        self._hvac_config = hvac_config

        logger.info(f"HVAC configured: Heating {hvac_config.heating_setpoint}°C, "
                   f"Cooling {hvac_config.cooling_setpoint}°C, "
                   f"Heat recovery {hvac_config.heat_recovery_efficiency*100:.0f}%")

    def _set_simulation_parameters(self):
        """Set EnergyPlus simulation parameters."""
        logger.info("Setting simulation parameters...")
        # Simulation parameters are set during model export
        pass

    def _create_native_hvac_idf(self) -> str:
        """Create native EnergyPlus HVAC objects without HVACTemplate.

        This avoids the Autosize issue with HVACTemplate:Zone:IdealLoadsAirSystem
        by using native ZoneHVAC:IdealLoadsAirSystem with NoLimit options.

        NS 3031:2014 ventilation requirements included:
        - 7 m³/m²/hr = 0.00194 m³/s/m² outdoor air per floor area
        - Heat recovery at 80% sensible effectiveness

        Returns
        -------
        str
            IDF string with HVAC objects
        """
        # Get building metrics for capacity estimation
        metrics = self.building.calculate_metrics()
        floor_area = metrics['floor_area_m2']

        # Zone name (must match Honeybee's zone naming)
        zone_name = "ConditionedZone"

        # Heat recovery efficiency from config
        hr_eff = getattr(self, '_hvac_config', Config.hvac).heat_recovery_efficiency

        # NS 3031:2014 ventilation requirement: 7 m³/m²/hr
        # Convert to m³/s/m²: 7 / 3600 = 0.001944 m³/s/m²
        ventilation_per_area = 7.0 / 3600.0  # m³/s per m² floor area

        # Create IDF string with native HVAC objects
        hvac_idf = f"""
!-   ===========  NATIVE HVAC OBJECTS (NO HVACTEMPLATE)  ===========

!- Thermostat control - links zone to setpoint schedules
ZoneControl:Thermostat,
  {zone_name}_Thermostat,                !- Name
  {zone_name},                           !- Zone Name
  {zone_name}_ThermostatSchedule,        !- Control Type Schedule Name
  ThermostatSetpoint:DualSetpoint,       !- Control 1 Object Type
  {zone_name}_DualSetpoint;              !- Control 1 Name

!- Dual setpoint (heating and cooling)
ThermostatSetpoint:DualSetpoint,
  {zone_name}_DualSetpoint,              !- Name
  HeatingSetpointSchedule,               !- Heating Setpoint Temperature Schedule Name
  CoolingSetpointSchedule;               !- Cooling Setpoint Temperature Schedule Name

!- Schedule for thermostat control type (4 = DualSetpoint)
Schedule:Constant,
  {zone_name}_ThermostatSchedule,        !- Name
  ,                                       !- Schedule Type Limits Name
  4;                                      !- Hourly Value (4 = DualSetpointWithDeadband)

!- NS 3031:2014 Outdoor Air Specification
!- Ventilation: 7 m³/m²/hr = {ventilation_per_area:.6f} m³/s/m²
DesignSpecification:OutdoorAir,
  {zone_name}_OA_Spec,                   !- Name
  Flow/Area,                              !- Outdoor Air Method
  ,                                       !- Outdoor Air Flow per Person {{m3/s-person}}
  {ventilation_per_area:.6f},            !- Outdoor Air Flow per Zone Floor Area {{m3/s-m2}}
  ,                                       !- Outdoor Air Flow per Zone {{m3/s}}
  ,                                       !- Outdoor Air Flow Air Changes per Hour {{1/hr}}
  OccupancySchedule;                      !- Outdoor Air Schedule Name

!- Zone equipment list for conditioned zone
ZoneHVAC:EquipmentConnections,
  {zone_name},                           !- Zone Name
  {zone_name}_EquipmentList,             !- Zone Conditioning Equipment List Name
  {zone_name}_SupplyInlet,               !- Zone Air Inlet Node or NodeList Name
  ,                                       !- Zone Air Exhaust Node or NodeList Name
  {zone_name}_AirNode,                   !- Zone Air Node Name
  {zone_name}_ReturnAir;                 !- Zone Return Air Node or NodeList Name

ZoneHVAC:EquipmentList,
  {zone_name}_EquipmentList,             !- Name
  SequentialLoad,                         !- Load Distribution Scheme
  ZoneHVAC:IdealLoadsAirSystem,          !- Zone Equipment 1 Object Type
  {zone_name}_IdealLoads,                !- Zone Equipment 1 Name
  1,                                      !- Zone Equipment 1 Cooling Sequence
  1,                                      !- Zone Equipment 1 Heating or No-Load Sequence
  ,                                       !- Zone Equipment 1 Sequential Cooling Fraction Schedule Name
  ;                                       !- Zone Equipment 1 Sequential Heating Fraction Schedule Name

!- IdealLoadsAirSystem with NS 3031 ventilation and heat recovery
ZoneHVAC:IdealLoadsAirSystem,
  {zone_name}_IdealLoads,                !- Name
  ,                                       !- Availability Schedule Name
  {zone_name}_SupplyInlet,               !- Zone Supply Air Node Name
  ,                                       !- Zone Exhaust Air Node Name
  {zone_name}_OutdoorAirInlet,           !- System Inlet Air Node Name
  50.0,                                   !- Maximum Heating Supply Air Temperature {{C}}
  13.0,                                   !- Minimum Cooling Supply Air Temperature {{C}}
  0.0156,                                 !- Maximum Heating Supply Air Humidity Ratio {{kg-H2O/kg-air}}
  0.0077,                                 !- Minimum Cooling Supply Air Humidity Ratio {{kg-H2O/kg-air}}
  NoLimit,                                !- Heating Limit
  ,                                       !- Maximum Heating Air Flow Rate {{m3/s}}
  ,                                       !- Maximum Sensible Heating Capacity {{W}}
  NoLimit,                                !- Cooling Limit
  ,                                       !- Maximum Cooling Air Flow Rate {{m3/s}}
  ,                                       !- Maximum Total Cooling Capacity {{W}}
  ,                                       !- Heating Availability Schedule Name
  ,                                       !- Cooling Availability Schedule Name
  None,                                   !- Dehumidification Control Type
  0.7,                                    !- Cooling Sensible Heat Ratio
  None,                                   !- Humidification Control Type
  {zone_name}_OA_Spec,                   !- Design Specification Outdoor Air Object Name
  {zone_name}_OutdoorAirInlet,           !- Outdoor Air Inlet Node Name
  None,                                   !- Demand Controlled Ventilation Type
  NoEconomizer,                           !- Outdoor Air Economizer Type
  Sensible,                               !- Heat Recovery Type
  {hr_eff:.2f},                           !- Sensible Heat Recovery Effectiveness
  0.0;                                    !- Latent Heat Recovery Effectiveness

!- Outdoor air inlet node for ventilation
OutdoorAir:Node,
  {zone_name}_OutdoorAirInlet;           !- Name

!- Output variables for energy reporting
Output:Variable,*,Zone Ideal Loads Supply Air Total Heating Energy,Hourly;
Output:Variable,*,Zone Ideal Loads Supply Air Total Cooling Energy,Hourly;
Output:Variable,*,Zone Ideal Loads Supply Air Sensible Heating Energy,Hourly;
Output:Variable,*,Zone Ideal Loads Supply Air Sensible Cooling Energy,Hourly;
Output:Variable,*,Zone Air System Sensible Heating Energy,Hourly;
Output:Variable,*,Zone Air System Sensible Cooling Energy,Hourly;
Output:Variable,*,Zone Ideal Loads Outdoor Air Standard Density Volume Flow Rate,Hourly;

"""
        return hvac_idf

    def export_idf(self, idf_path: Optional[Path] = None) -> Path:
        """
        Export model to IDF format.

        Parameters
        ----------
        idf_path : Path, optional
            Output path for IDF file

        Returns
        -------
        Path
            Path to exported IDF file
        """
        if self.model is None:
            self.create_model()

        if idf_path is None:
            idf_path = IDF_DIR / "industrial_building.idf"

        idf_path = Path(idf_path)
        idf_path.parent.mkdir(parents=True, exist_ok=True)

        logger.info(f"Exporting model to IDF: {idf_path}")

        # Create simulation parameters (required for complete IDF)
        sim_output = SimulationOutput()
        sim_output.add_zone_energy_use()  # Add energy use outputs
        sim_output.add_hvac_energy_use()

        run_period = RunPeriod(
            start_date=Date(1, 1),
            end_date=Date(12, 31)
        )

        sim_par = SimulationParameter(
            output=sim_output,
            run_period=run_period,
            timestep=Config.energyplus.timestep
        )

        # Disable sizing calculations (we use fixed IdealAirSystem)
        # This avoids need for design day data
        sim_par.simulation_control.run_for_sizing_periods = False
        sim_par.simulation_control.do_zone_sizing = False
        sim_par.simulation_control.do_system_sizing = False
        sim_par.simulation_control.do_plant_sizing = False

        # Export model IDF + simulation parameters IDF
        model_idf_str = self.model.to.idf(self.model)
        sim_par_idf_str = sim_par.to_idf()

        # Create native HVAC IDF strings (no HVACTemplate, no Autosize)
        hvac_idf_str = self._create_native_hvac_idf()

        # Combine all into complete IDF
        complete_idf = sim_par_idf_str + '\n' + model_idf_str + '\n' + hvac_idf_str

        with open(idf_path, 'w') as f:
            f.write(complete_idf)

        self.idf_path = idf_path
        logger.info(f"IDF exported: {idf_path}")

        return idf_path

    def run(self, parallel_cores: int = 1) -> 'SimulationResults':
        """
        Run EnergyPlus simulation.

        Parameters
        ----------
        parallel_cores : int
            Number of CPU cores for parallel simulation

        Returns
        -------
        SimulationResults
            Parsed simulation results
        """
        from .results import SimulationResults

        # Ensure IDF is exported
        if self.idf_path is None:
            self.export_idf()

        # Verify EnergyPlus installation
        if not self.energyplus_exe.exists():
            raise FileNotFoundError(
                f"EnergyPlus not found at {self.energyplus_exe}. "
                f"Please install EnergyPlus or update config."
            )

        # Verify weather file
        if not self.weather_file.exists():
            raise FileNotFoundError(
                f"Weather file not found: {self.weather_file}. "
                f"Run weather.fetch_tmy_sandnes() first."
            )

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        run_dir = self.output_dir / "run"
        run_dir.mkdir(exist_ok=True)

        # Copy IDF to run directory (native HVAC objects, no expansion needed)
        sim_idf = run_dir / "in.idf"
        shutil.copy(self.idf_path, sim_idf)

        logger.info(f"Running EnergyPlus simulation...")
        logger.info(f"  IDF: {sim_idf}")
        logger.info(f"  Weather: {self.weather_file}")
        logger.info(f"  Output: {run_dir}")

        # Build EnergyPlus command
        cmd = [
            str(self.energyplus_exe),
            "--weather", str(self.weather_file),
            "--output-directory", str(run_dir),
            "--readvars",  # Run ReadVarsESO for CSV output
            str(sim_idf)
        ]

        # Run EnergyPlus
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 minute timeout
            )

            if result.returncode != 0:
                logger.error(f"EnergyPlus failed:\n{result.stderr}")
                raise RuntimeError(f"EnergyPlus simulation failed: {result.stderr}")

            logger.info("EnergyPlus simulation completed successfully")

        except subprocess.TimeoutExpired:
            logger.error("EnergyPlus simulation timed out")
            raise

        # Parse results
        self.results = SimulationResults(run_dir)

        return self.results

    def run_simulation_period(
        self,
        start_month: int = 1,
        start_day: int = 1,
        end_month: int = 12,
        end_day: int = 31
    ) -> 'SimulationResults':
        """
        Run simulation for specific period.

        Parameters
        ----------
        start_month, start_day : int
            Start date of simulation
        end_month, end_day : int
            End date of simulation

        Returns
        -------
        SimulationResults
            Parsed simulation results
        """
        # This would modify the IDF run period before running
        # For now, run full year simulation
        logger.warning(
            f"Custom run period ({start_month}/{start_day} - {end_month}/{end_day}) "
            f"not yet implemented. Running full year."
        )
        return self.run()

    def print_model_summary(self):
        """Print model summary before simulation."""
        if self.model is None:
            self.create_model()

        metrics = self.building.calculate_metrics()

        print("\n" + "="*70)
        print("ENERGY SIMULATION MODEL SUMMARY")
        print("="*70)

        print("\nBuilding Geometry:")
        print(f"  Floor Area: {metrics['floor_area_m2']:.1f} m²")
        print(f"  Volume: {metrics['conditioned_volume_m3']:.1f} m³")
        print(f"  Envelope Area: {metrics['total_envelope_m2']:.1f} m²")
        print(f"  Window-to-Wall Ratio: {metrics['window_to_wall_ratio']*100:.1f}%")

        print("\nNS 3031:2014 Constructions:")
        for name, construction in self.constructions.get_all_constructions().items():
            print(f"  {name}: {construction.display_name}")

        print("\nInternal Loads:")
        config = Config.internal_loads
        print(f"  Lighting: {config.lighting} W/m²")
        print(f"  Equipment: {config.equipment} W/m²")
        print(f"  Occupancy: {config.occupancy_density} person/m²")
        print(f"  Schedule: {config.schedule_start}:00 - {config.schedule_end}:00 "
              f"({'weekdays' if config.weekdays_only else 'all days'})")

        print("\nSimulation Files:")
        print(f"  Weather: {self.weather_file}")
        print(f"  IDF: {self.idf_path or 'Not exported'}")
        print(f"  Output: {self.output_dir}")

        print("="*70 + "\n")
