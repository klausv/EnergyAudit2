"""
EnergyPlus Simulation Results Parser
====================================

Parse and analyze EnergyPlus output files.

Output files parsed:
- eplusout.csv: Timestep results
- eplusout.sql: SQLite database with all outputs
- eplusout.htm: HTML summary report
- eplustbl.htm: Table output (monthly/annual summaries)
"""

from pathlib import Path
from typing import Optional, Dict, Any, List
import pandas as pd
import logging
import csv
import re

logger = logging.getLogger(__name__)


class SimulationResults:
    """
    Parse and analyze EnergyPlus simulation results.

    Attributes
    ----------
    run_dir : Path
        Directory containing EnergyPlus output files
    heating_demand : float
        Annual heating demand (kWh/m²)
    cooling_demand : float
        Annual cooling demand (kWh/m²)
    total_energy : float
        Total annual energy use (kWh/m²)
    monthly_data : pd.DataFrame
        Monthly energy breakdown
    """

    def __init__(self, run_dir: Path):
        """
        Initialize results parser.

        Parameters
        ----------
        run_dir : Path
            Directory containing EnergyPlus output files
        """
        self.run_dir = Path(run_dir)
        self.floor_area = 1679.0  # 73m × 23m

        # Results placeholders
        self.heating_demand = 0.0
        self.cooling_demand = 0.0
        self.total_energy = 0.0
        self.lighting_energy = 0.0
        self.equipment_energy = 0.0

        self.hourly_data = None
        self.monthly_data = None
        self.annual_summary = None

        # Parse results
        self._parse_results()

    def _parse_results(self):
        """Parse all available output files."""
        logger.info(f"Parsing results from: {self.run_dir}")

        # Try different parsing methods
        csv_file = self.run_dir / "eplusout.csv"
        sql_file = self.run_dir / "eplusout.sql"
        htm_file = self.run_dir / "eplustbl.htm"

        if csv_file.exists():
            self._parse_csv(csv_file)
        elif sql_file.exists():
            self._parse_sql(sql_file)
        elif htm_file.exists():
            self._parse_html_tables(htm_file)
        else:
            logger.warning("No output files found. Results will be empty.")

    def _parse_csv(self, csv_path: Path):
        """Parse CSV output file."""
        logger.info(f"Parsing CSV: {csv_path}")

        try:
            df = pd.read_csv(csv_path)
            self.hourly_data = df

            # Look for heating/cooling columns (use Ideal Loads Total to avoid double-counting)
            heating_cols = [c for c in df.columns
                           if 'Ideal Loads' in c and 'Total Heating' in c]
            cooling_cols = [c for c in df.columns
                           if 'Ideal Loads' in c and 'Total Cooling' in c]
            lighting_cols = [c for c in df.columns if 'Lights' in c and 'Energy' in c]
            equipment_cols = [c for c in df.columns if 'Equipment' in c and 'Energy' in c]

            # Sum annual values (J to kWh)
            j_to_kwh = 1 / 3.6e6

            if heating_cols:
                self.heating_demand = df[heating_cols].sum().sum() * j_to_kwh
            if cooling_cols:
                self.cooling_demand = df[cooling_cols].sum().sum() * j_to_kwh
            if lighting_cols:
                self.lighting_energy = df[lighting_cols].sum().sum() * j_to_kwh
            if equipment_cols:
                self.equipment_energy = df[equipment_cols].sum().sum() * j_to_kwh

            # Total energy
            self.total_energy = (
                self.heating_demand +
                self.cooling_demand +
                self.lighting_energy +
                self.equipment_energy
            )

            # Normalize to kWh/m²
            self.heating_demand /= self.floor_area
            self.cooling_demand /= self.floor_area
            self.lighting_energy /= self.floor_area
            self.equipment_energy /= self.floor_area
            self.total_energy /= self.floor_area

            logger.info("CSV parsing complete")

        except Exception as e:
            logger.error(f"CSV parsing failed: {e}")

    def _parse_sql(self, sql_path: Path):
        """Parse SQLite output file."""
        logger.info(f"Parsing SQL: {sql_path}")

        try:
            import sqlite3
            conn = sqlite3.connect(str(sql_path))

            # Query annual building performance
            query = """
                SELECT Value, Units, RowName, ColumnName
                FROM TabularDataWithStrings
                WHERE TableName = 'End Uses'
            """
            df = pd.read_sql_query(query, conn)
            conn.close()

            # Extract key values
            for _, row in df.iterrows():
                value = float(row['Value']) if row['Value'] else 0.0
                col_name = row['ColumnName']
                row_name = row['RowName']

                if 'Heating' in col_name:
                    self.heating_demand += value
                elif 'Cooling' in col_name:
                    self.cooling_demand += value
                elif 'Interior Lighting' in row_name:
                    self.lighting_energy += value
                elif 'Electric Equipment' in row_name or 'Plug Loads' in row_name:
                    self.equipment_energy += value

            # Normalize to kWh/m²
            self.heating_demand /= self.floor_area
            self.cooling_demand /= self.floor_area
            self.lighting_energy /= self.floor_area
            self.equipment_energy /= self.floor_area
            self.total_energy = (
                self.heating_demand +
                self.cooling_demand +
                self.lighting_energy +
                self.equipment_energy
            )

            logger.info("SQL parsing complete")

        except Exception as e:
            logger.error(f"SQL parsing failed: {e}")

    def _parse_html_tables(self, htm_path: Path):
        """Parse HTML table output."""
        logger.info(f"Parsing HTML: {htm_path}")

        try:
            with open(htm_path, 'r') as f:
                content = f.read()

            # Extract values using regex (simplified)
            heating_match = re.search(
                r'District Heating.*?(\d+\.?\d*)\s*GJ',
                content, re.DOTALL
            )
            cooling_match = re.search(
                r'District Cooling.*?(\d+\.?\d*)\s*GJ',
                content, re.DOTALL
            )

            gj_to_kwh = 277.778  # 1 GJ = 277.778 kWh

            if heating_match:
                self.heating_demand = float(heating_match.group(1)) * gj_to_kwh / self.floor_area
            if cooling_match:
                self.cooling_demand = float(cooling_match.group(1)) * gj_to_kwh / self.floor_area

            self.total_energy = self.heating_demand + self.cooling_demand

            logger.info("HTML parsing complete")

        except Exception as e:
            logger.error(f"HTML parsing failed: {e}")

    def get_monthly_breakdown(self) -> pd.DataFrame:
        """
        Get monthly energy breakdown.

        Returns
        -------
        pd.DataFrame
            Monthly heating, cooling, lighting, equipment
        """
        if self.hourly_data is None:
            return pd.DataFrame()

        # Aggregate hourly to monthly
        df = self.hourly_data.copy()

        # Extract month from datetime column if exists
        date_col = df.columns[0]  # Usually Date/Time column
        try:
            df['Month'] = pd.to_datetime(df[date_col]).dt.month
        except:
            # Generate month from row index (8760 hours / 12 months)
            hours_per_month = [744, 672, 744, 720, 744, 720, 744, 744, 720, 744, 720, 744]
            month_labels = []
            for month, hours in enumerate(hours_per_month, 1):
                month_labels.extend([month] * hours)
            df['Month'] = month_labels[:len(df)]

        # Sum by month
        monthly = df.groupby('Month').sum(numeric_only=True)
        self.monthly_data = monthly

        return monthly

    def get_peak_demands(self) -> Dict[str, float]:
        """
        Get peak heating and cooling demands.

        Returns
        -------
        dict
            Peak demands in kW/m²
        """
        if self.hourly_data is None:
            return {'heating_peak': 0.0, 'cooling_peak': 0.0}

        heating_cols = [c for c in self.hourly_data.columns if 'Heating' in c and 'Rate' in c]
        cooling_cols = [c for c in self.hourly_data.columns if 'Cooling' in c and 'Rate' in c]

        heating_peak = 0.0
        cooling_peak = 0.0

        if heating_cols:
            heating_peak = self.hourly_data[heating_cols].max().max() / self.floor_area
        if cooling_cols:
            cooling_peak = self.hourly_data[cooling_cols].max().max() / self.floor_area

        return {
            'heating_peak_kW_m2': heating_peak,
            'cooling_peak_kW_m2': cooling_peak
        }

    def save_to_csv(self, output_path: Path):
        """
        Save results summary to CSV.

        Parameters
        ----------
        output_path : Path
            Output CSV file path
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            'Metric': [
                'Annual Heating Demand',
                'Annual Cooling Demand',
                'Annual Lighting Energy',
                'Annual Equipment Energy',
                'Total Annual Energy',
                'Floor Area'
            ],
            'Value': [
                self.heating_demand,
                self.cooling_demand,
                self.lighting_energy,
                self.equipment_energy,
                self.total_energy,
                self.floor_area
            ],
            'Unit': [
                'kWh/m²',
                'kWh/m²',
                'kWh/m²',
                'kWh/m²',
                'kWh/m²',
                'm²'
            ]
        }

        df = pd.DataFrame(data)
        df.to_csv(output_path, index=False)
        logger.info(f"Results saved to: {output_path}")

    def print_summary(self):
        """Print results summary to console."""
        print("\n" + "="*70)
        print("ENERGY SIMULATION RESULTS - NS 3031:2014 Light Industrial Building")
        print("="*70)

        print("\nBuilding:")
        print(f"  Floor Area: {self.floor_area:.0f} m²")
        print(f"  Location: Sandnes, Norway (58.85°N, 5.73°E)")

        print("\nAnnual Energy Demand:")
        print(f"  Heating:   {self.heating_demand:>8.1f} kWh/m²/year")
        print(f"  Cooling:   {self.cooling_demand:>8.1f} kWh/m²/year")
        print(f"  Lighting:  {self.lighting_energy:>8.1f} kWh/m²/year")
        print(f"  Equipment: {self.equipment_energy:>8.1f} kWh/m²/year")
        print(f"  {'─'*35}")
        print(f"  TOTAL:     {self.total_energy:>8.1f} kWh/m²/year")

        # Energy performance indicator
        print("\nEnergy Performance:")
        if self.total_energy < 80:
            rating = "A (Excellent)"
        elif self.total_energy < 100:
            rating = "B (Good)"
        elif self.total_energy < 130:
            rating = "C (Average)"
        elif self.total_energy < 160:
            rating = "D (Below Average)"
        else:
            rating = "E-G (Poor)"
        print(f"  Energy Rating: {rating}")

        # Peak demands
        peaks = self.get_peak_demands()
        if peaks['heating_peak_kW_m2'] > 0:
            print(f"\nPeak Demands:")
            print(f"  Heating Peak: {peaks['heating_peak_kW_m2']:.3f} kW/m²")
            print(f"  Cooling Peak: {peaks['cooling_peak_kW_m2']:.3f} kW/m²")

        print("="*70 + "\n")

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert results to dictionary.

        Returns
        -------
        dict
            Results as dictionary
        """
        return {
            'floor_area_m2': self.floor_area,
            'heating_demand_kWh_m2': self.heating_demand,
            'cooling_demand_kWh_m2': self.cooling_demand,
            'lighting_energy_kWh_m2': self.lighting_energy,
            'equipment_energy_kWh_m2': self.equipment_energy,
            'total_energy_kWh_m2': self.total_energy,
            'peak_demands': self.get_peak_demands()
        }


def load_results(run_dir: Path) -> SimulationResults:
    """
    Load simulation results from directory.

    Parameters
    ----------
    run_dir : Path
        Directory containing EnergyPlus output

    Returns
    -------
    SimulationResults
        Parsed results
    """
    return SimulationResults(run_dir)
