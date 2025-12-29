"""
Building Module
===============

Building envelope geometry, materials, and constructions.

Classes:
    IndustrialBuilding: 73x23m industrial building with attic
    NS3031Materials: Norwegian building code compliant materials
    NS3031Constructions: Wall/roof/floor construction assemblies
"""

from .geometry import IndustrialBuilding
from .materials import NS3031Materials
from .constructions import NS3031Constructions

__all__ = ["IndustrialBuilding", "NS3031Materials", "NS3031Constructions"]
