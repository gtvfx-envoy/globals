"""Runtime environment detector for different Python hosts.

This module provides a flexible system to detect which Python host 
the code is running in (e.g., standalone, Unreal, 3ds Max, Maya, etc.).
"""

__all__ = [
    "HostType",
    "RuntimeDetector",
    ]

from enum import Enum
from typing import Callable, Optional
import logging

logger = logging.getLogger(__name__)


class HostType:
    """Enumeration of supported Python hosts."""
    value: str
    
    def __init__(self, value: str):
        self.value = value
    
    def __str__(self) -> str:
        return self.value
    
    def __eq__(self, other: object) -> bool:
        if isinstance(other, str):
            return self.value.lower() == other.lower()
        if isinstance(other, HostType):
            return self.value == other.value
        return False
    
    def __hash__(self) -> int:
        return hash(self.value)
    
    # Class variables for each host type
    STANDALONE = None  # type: ignore
    UNREAL = None  # type: ignore
    MAYA = None  # type: ignore
    MAX = None  # type: ignore
    HOUDINI = None  # type: ignore
    BLENDER = None  # type: ignore
    KRITA = None  # type: ignore


# Initialize the class variables after the class is defined
HostType.STANDALONE = HostType("standalone")
HostType.UNREAL = HostType("unreal")
HostType.MAYA = HostType("maya")
HostType.MAX = HostType("max")
HostType.HOUDINI = HostType("houdini")
HostType.BLENDER = HostType("blender")
HostType.KRITA = HostType("krita")


class RuntimeDetector:
    """Detects the current Python runtime environment and host type.
    
    Uses a registry pattern to allow registration of detection functions
    for different hosts. The detection is performed once at import time
    and cached for performance.
    """
    
    _registry: dict[HostType, Callable[[], bool]] = {}
    _detected_host: Optional[HostType] = None
    
    @classmethod
    def register(cls, host_type: HostType) -> Callable[[Callable[[], bool]], Callable[[], bool]]:
        """Decorator to register a detection function for a specific host type.
        
        Args:
            host_type: The host type to register detection for
            
        Returns:
            A decorator that registers the decorated function
        """
        def decorator(detection_func: Callable[[], bool]) -> Callable[[], bool]:
            cls._registry[host_type] = detection_func
            return detection_func
        return decorator
    
    @classmethod
    def detect(cls) -> HostType:
        """Detect the current Python runtime environment.
        
        Returns:
            The detected host type. If no specific host is detected, 
            returns STANDALONE.
        """
        if cls._detected_host is not None:
            return cls._detected_host
            
        # Try each registered detection function
        for host_type, detection_func in cls._registry.items():
            try:
                if detection_func():
                    cls._detected_host = host_type
                    logger.debug(f"Detected host: {host_type.value}")
                    return host_type
            except Exception as e:
                logger.debug(f"Detection failed for {host_type.value}: {e}")
        
        # Default to standalone if no specific host detected
        cls._detected_host = HostType.STANDALONE
        logger.debug("Detected host: standalone")
        return cls._detected_host
    
    @classmethod
    def getCurrentHost(cls) -> HostType:
        """Get the currently detected host type.
        
        Returns:
            The detected host type, performing detection if not already done.
        """
        if cls._detected_host is None:
            return cls.detect()
        return cls._detected_host
    
    @classmethod
    def isHost(cls, host_type: HostType) -> bool:
        """Check if the current environment matches a specific host type.
        
        Args:
            host_type: The host type to check for
            
        Returns:
            True if the current environment matches the specified host type
        """
        return cls.detect() == host_type


# Register default detection functions using decorators
@RuntimeDetector.register(HostType.UNREAL)
def _detectUnreal() -> bool:
    """Detect if running inside Unreal Engine."""
    try:
        import unreal  # type: ignore
        # Try to access a basic Unreal API function
        unreal.SystemLibrary.get_engine_version()
        return True
    except Exception:
        return False


@RuntimeDetector.register(HostType.MAYA)
def _detectMaya() -> bool:
    """Detect if running inside Autodesk Maya."""
    try:
        import maya  # type: ignore
        import maya.cmds  # type: ignore
        return True
    except ImportError:
        return False


@RuntimeDetector.register(HostType.MAX)
def _detectMax() -> bool:
    """Detect if running inside Autodesk 3ds Max."""
    try:
        import pymxs  # type: ignore
        import pymxs.runtime  # type: ignore
        return True
    except ImportError:
        return False


@RuntimeDetector.register(HostType.HOUDINI)
def _detectHoudini() -> bool:
    """Detect if running inside SideFX Houdini."""
    try:
        import hou  # type: ignore
        return True
    except ImportError:
        return False


@RuntimeDetector.register(HostType.BLENDER)
def _detectBlender() -> bool:
    """Detect if running inside Blender."""
    try:
        import bpy  # type: ignore
        return True
    except ImportError:
        return False


@RuntimeDetector.register(HostType.KRITA)
def _detectKrita() -> bool:
    """Detect if running inside Krita."""
    try:
        import krita  # type: ignore
        return True
    except ImportError:
        return False
