"""
PVGIS Weather Data Client
==========================

Fetch Typical Meteorological Year (TMY) data from PVGIS for Sandnes, Norway
and convert to EnergyPlus Weather (EPW) format.

PVGIS: Photovoltaic Geographical Information System (EU JRC)
Location: Sandnes, Norway (58.85°N, 5.73°E)
"""

import pandas as pd
import pvlib
from pathlib import Path
from typing import Tuple, Optional
import logging
import numpy as np

logger = logging.getLogger(__name__)


class PVGISClient:
    """Client for fetching weather data from PVGIS API."""
    
    DEFAULT_LAT = 58.85  # Sandnes, Norway
    DEFAULT_LON = 5.73
    DEFAULT_LOCATION = "Sandnes, Norway"
    
    def __init__(self, latitude: float = DEFAULT_LAT, longitude: float = DEFAULT_LON):
        """
        Initialize PVGIS client.
        
        Parameters
        ----------
        latitude : float
            Latitude in decimal degrees (default: Sandnes, Norway)
        longitude : float
            Longitude in decimal degrees (default: Sandnes, Norway)
        """
        self.latitude = latitude
        self.longitude = longitude
        self.location_name = self.DEFAULT_LOCATION
        self.tmy_data = None
        self.metadata = None
        
    def fetch_tmy(self) -> Tuple[pd.DataFrame, dict]:
        """
        Fetch Typical Meteorological Year data from PVGIS.
        
        Returns
        -------
        tmy_data : pd.DataFrame
            Hourly weather data for typical year
        metadata : dict
            Location and data source metadata
            
        Notes
        -----
        PVGIS TMY data includes:
        - T2m: Dry bulb temperature (°C)
        - RH: Relative humidity (%)
        - G(h): Global horizontal irradiance (W/m²)
        - Gb(n): Beam normal irradiance (W/m²)
        - Gd(h): Diffuse horizontal irradiance (W/m²)
        - WS10m: Wind speed at 10m (m/s)
        - WD10m: Wind direction at 10m (degrees)
        - SP: Surface pressure (Pa)
        """
        logger.info(f"Fetching TMY data from PVGIS for {self.location_name}")
        logger.info(f"Coordinates: {self.latitude}°N, {self.longitude}°E")
        
        try:
            # Fetch TMY data from PVGIS (API changed in pvlib 0.13.0)
            # Now returns (data, meta) instead of (data, months_selected, inputs, meta)
            data, meta = pvlib.iotools.get_pvgis_tmy(
                latitude=self.latitude,
                longitude=self.longitude,
                map_variables=True  # Map to pvlib standard names
            )

            self.tmy_data = data
            # Extract metadata from new structure
            inputs = meta.get('inputs', {})
            location = inputs.get('location', {})
            self.metadata = {
                'latitude': location.get('latitude', self.latitude),
                'longitude': location.get('longitude', self.longitude),
                'elevation': location.get('elevation', 10.0),
                'months_selected': meta.get('months_selected', []),
                'radiation_database': inputs.get('meteo_data', {}).get('radiation_db', 'PVGIS-SARAH2'),
                'meteo_database': inputs.get('meteo_data', {}).get('meteo_db', 'ERA5'),
                'location_name': self.location_name
            }
            
            logger.info(f"Successfully fetched {len(data)} hours of TMY data")
            logger.info(f"Elevation: {self.metadata['elevation']:.1f} m")
            logger.info(f"Radiation DB: {self.metadata['radiation_database']}")
            logger.info(f"Meteo DB: {self.metadata['meteo_database']}")
            
            return self.tmy_data, self.metadata
            
        except Exception as e:
            logger.error(f"Failed to fetch PVGIS TMY data: {e}")
            raise
    
    def save_epw(self, output_path: Path) -> Path:
        """
        Save weather data in EnergyPlus Weather (EPW) format.
        
        Parameters
        ----------
        output_path : Path
            Output file path for EPW file
            
        Returns
        -------
        Path
            Path to saved EPW file
            
        Notes
        -----
        EPW format is required for EnergyPlus/Honeybee energy simulations.
        This method converts PVGIS TMY data to EPW standard format.
        """
        if self.tmy_data is None:
            raise ValueError("No TMY data available. Call fetch_tmy() first.")
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Converting PVGIS data to EPW format")
        
        # Prepare EPW data from PVGIS TMY
        epw_data = pd.DataFrame(index=self.tmy_data.index)
        
        # Required EPW columns
        # EPW uses hours 1-24, not 0-23. PVGIS uses 0-23.
        # EPW hour 1 = 00:00-01:00, hour 24 = 23:00-24:00
        epw_data['year'] = self.tmy_data.index.year
        epw_data['month'] = self.tmy_data.index.month
        epw_data['day'] = self.tmy_data.index.day
        epw_data['hour'] = self.tmy_data.index.hour + 1  # Convert 0-23 to 1-24
        epw_data['minute'] = 0
        
        # Weather data fields
        epw_data['dry_bulb_temperature'] = self.tmy_data['temp_air']
        epw_data['dew_point_temperature'] = self._calculate_dewpoint(
            self.tmy_data['temp_air'], 
            self.tmy_data['relative_humidity']
        )
        epw_data['relative_humidity'] = self.tmy_data['relative_humidity']
        # PVGIS provides pressure in Pa, EPW format expects Pa (range 31000-120000)
        epw_data['atmospheric_pressure'] = self.tmy_data['pressure']
        
        # Radiation fields
        epw_data['global_horizontal_radiation'] = self.tmy_data['ghi']
        epw_data['direct_normal_radiation'] = self.tmy_data['dni']
        epw_data['diffuse_horizontal_radiation'] = self.tmy_data['dhi']
        
        # Wind fields
        epw_data['wind_direction'] = self.tmy_data['wind_direction']
        epw_data['wind_speed'] = self.tmy_data['wind_speed']
        
        # Additional required EPW fields
        epw_data['total_sky_cover'] = 5
        epw_data['opaque_sky_cover'] = 5
        epw_data['visibility'] = 25000
        epw_data['ceiling_height'] = 9999
        epw_data['present_weather_observation'] = 0
        epw_data['present_weather_codes'] = 0
        epw_data['precipitable_water'] = 0
        epw_data['aerosol_optical_depth'] = 0.0
        epw_data['snow_depth'] = 0
        epw_data['days_since_last_snowfall'] = 99
        epw_data['albedo'] = 0.2
        epw_data['liquid_precipitation_depth'] = 0
        epw_data['liquid_precipitation_quantity'] = 0
        
        # Write EPW file
        self._write_epw_file(output_path, epw_data)
        
        logger.info(f"EPW file saved to: {output_path}")
        return output_path
    
    def _calculate_dewpoint(self, temperature: pd.Series, relative_humidity: pd.Series) -> pd.Series:
        """Calculate dew point using Magnus-Tetens formula."""
        a = 17.27
        b = 237.7
        
        alpha = ((a * temperature) / (b + temperature)) + np.log(relative_humidity / 100.0)
        dewpoint = (b * alpha) / (a - alpha)
        
        return dewpoint
    
    def _write_epw_file(self, path: Path, data: pd.DataFrame):
        """Write EPW file with header and data in correct EnergyPlus format.

        EPW field order after data flags (35 fields total):
        1-4: Dry Bulb, Dew Point, RH, Pressure
        5-7: Extraterrestrial Horiz Rad, Extraterrestrial Direct Rad, Horiz IR
        8-10: GHI, DNI, DHI
        11-14: Illuminance (Global Horiz, Direct, Diffuse, Zenith Luminance)
        15-16: Wind Direction, Wind Speed
        17-20: Sky Cover (Total, Opaque), Visibility, Ceiling Height
        21-22: Present Weather (Observation, Codes)
        23-29: Precipitable Water, AOD, Snow Depth, Days Snow, Albedo, Precip Depth/Qty
        """
        with open(path, 'w') as f:
            # EPW header
            f.write(f"LOCATION,{self.metadata['location_name']},")
            f.write(f",,,{self.metadata['latitude']:.2f},{self.metadata['longitude']:.2f},")
            f.write(f"1.00,{self.metadata['elevation']:.1f}\n")

            f.write("DESIGN CONDITIONS,0\n")
            f.write("TYPICAL/EXTREME PERIODS,0\n")
            f.write("GROUND TEMPERATURES,0\n")
            f.write("HOLIDAYS/DAYLIGHT SAVINGS,No,0,0,0\n")
            f.write("COMMENTS 1,Generated from PVGIS TMY data\n")
            f.write(f"COMMENTS 2,Radiation DB: {self.metadata['radiation_database']}, ")
            f.write(f"Meteo DB: {self.metadata['meteo_database']}\n")
            f.write("DATA PERIODS,1,1,Data,Sunday,1/1,12/31\n")

            # Data rows - EPW format with correct field order
            for idx, row in data.iterrows():
                # Date/time fields
                line = f"{int(row['year'])},{int(row['month'])},{int(row['day'])},{int(row['hour'])},{int(row['minute'])},"
                # Data source flags
                line += "?9?9?9?9E0?9?9?9?9?9?9?9?9?9?9?9?9?9?9?9?9*9*9*9*9*9,"
                # Fields 1-4: Temperature, humidity, pressure
                line += f"{row['dry_bulb_temperature']:.1f},{row['dew_point_temperature']:.1f},"
                line += f"{row['relative_humidity']:.0f},{row['atmospheric_pressure']:.0f},"
                # Fields 5-7: Extraterrestrial radiation (9999=missing), Horizontal IR (estimate)
                line += "9999,9999,9999,"
                # Fields 8-10: GHI, DNI, DHI
                line += f"{row['global_horizontal_radiation']:.0f},{row['direct_normal_radiation']:.0f},"
                line += f"{row['diffuse_horizontal_radiation']:.0f},"
                # Fields 11-14: Illuminance (999999=missing for lux, 9999=missing for luminance)
                line += "999999,999999,999999,9999,"
                # Fields 15-16: Wind direction and speed
                line += f"{row['wind_direction']:.0f},{row['wind_speed']:.1f},"
                # Fields 17-18: Total and Opaque Sky Cover
                line += f"{row['total_sky_cover']:.0f},{row['opaque_sky_cover']:.0f},"
                # Fields 19-20: Visibility (km), Ceiling Height (m)
                line += f"{row['visibility']/1000:.1f},{row['ceiling_height']:.0f},"
                # Fields 21-22: Present Weather
                line += f"{int(row['present_weather_observation'])},{int(row['present_weather_codes'])},"
                # Fields 23-25: Precipitable Water, AOD, Snow Depth
                line += f"{row['precipitable_water']:.0f},{row['aerosol_optical_depth']:.3f},"
                line += f"{row['snow_depth']:.0f},"
                # Fields 26-29: Days Since Snow, Albedo, Liquid Precip
                line += f"{int(row['days_since_last_snowfall'])},{row['albedo']:.2f},"
                line += f"{row['liquid_precipitation_depth']:.1f},{row['liquid_precipitation_quantity']:.1f}\n"
                f.write(line)


def fetch_tmy_sandnes(output_dir: Optional[Path] = None) -> Tuple[pd.DataFrame, dict, Path]:
    """
    Fetch TMY data for Sandnes, Norway and save as EPW.
    
    Parameters
    ----------
    output_dir : Path, optional
        Directory to save EPW file (default: data/weather/)
        
    Returns
    -------
    tmy_data : pd.DataFrame
        Hourly weather data
    metadata : dict
        Location metadata
    epw_path : Path
        Path to saved EPW file
    """
    if output_dir is None:
        output_dir = Path("data/weather")
    
    client = PVGISClient()
    tmy_data, metadata = client.fetch_tmy()
    
    epw_path = output_dir / "sandnes_nor_tmy.epw"
    client.save_epw(epw_path)
    
    return tmy_data, metadata, epw_path


def save_epw(tmy_data: pd.DataFrame, metadata: dict, output_path: Path) -> Path:
    """Save TMY data to EPW format (compatibility function)."""
    client = PVGISClient()
    client.tmy_data = tmy_data
    client.metadata = metadata
    return client.save_epw(output_path)
