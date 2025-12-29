"""
Zone Configuration Module
==========================

Thermal zone definitions and basic program types using library defaults.
"""

from honeybee.room import Room
from honeybee_energy.lib.programtypes import office_program
from honeybee_energy.lib.schedules import always_on
from honeybee_energy.load.infiltration import Infiltration
from honeybee_energy.hvac.idealair import IdealAirSystem
from typing import Tuple


class ZoneConfiguration:
    """Configure thermal zones with basic properties."""
    
    def __init__(self):
        """Initialize zone configuration."""
        pass
    
    def configure_conditioned_zone(self, room: Room) -> Room:
        """Apply program type and HVAC to conditioned zone."""
        # Use library office program as baseline
        room.properties.energy.program_type = office_program
        
        # Add ideal air HVAC system with heat recovery
        hvac = IdealAirSystem(
            identifier=f'{room.identifier}_HVAC',
            sensible_heat_recovery=0.75,  # 75% heat recovery (TEK17)
            latent_heat_recovery=0.65
        )
        
        room.properties.energy.hvac = hvac
        
        return room
    
    def configure_attic_zone(self, room: Room) -> Room:
        """Configure unheated attic zone (no HVAC)."""
        # No HVAC for unheated space
        room.properties.energy.hvac = None
        
        return room
    
    def set_zone_adjacencies(self, conditioned: Room, attic: Room):
        """Set interior surface adjacencies between zones."""
        conditioned_ceiling = None
        attic_floor = None
        
        for face in conditioned.faces:
            if face.type.name == 'RoofCeiling':
                conditioned_ceiling = face
                break
        
        for face in attic.faces:
            if 'Floor' in face.identifier:
                attic_floor = face
                break
        
        if conditioned_ceiling and attic_floor:
            conditioned_ceiling.set_adjacency(attic_floor)


def configure_building_zones(conditioned_room: Room, attic_room: Room) -> Tuple[Room, Room]:
    """
    Configure all building zones.
    
    Parameters
    ----------
    conditioned_room : Room
        Main conditioned zone
    attic_room : Room
        Unheated attic zone
        
    Returns
    -------
    tuple of (Room, Room)
        Configured (conditioned_zone, attic_zone)
    """
    config = ZoneConfiguration()
    
    conditioned = config.configure_conditioned_zone(conditioned_room)
    attic = config.configure_attic_zone(attic_room)
    
    config.set_zone_adjacencies(conditioned, attic)
    
    return conditioned, attic
