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


# Detection functions are defined ahead of `HostType` so each enum member
# can be bound directly to the callable that detects it. Adding a new host
# is then a single line in the enum body: NEW_HOST = ("new_host", _detectNewHost)
def _detectUnreal() -> bool:
    """Detect if running inside Unreal Engine."""
    try:
        import unreal  # type: ignore
        # AttributeError guards against API differences across engine
        # versions when accessing this basic Unreal API function.
        unreal.SystemLibrary.get_engine_version()
        return True
    except (ImportError, AttributeError):
        return False


def _detectMaya() -> bool:
    """Detect if running inside Autodesk Maya."""
    try:
        import maya  # type: ignore
        import maya.cmds  # type: ignore
        return True
    except ImportError:
        return False


def _detectMax() -> bool:
    """Detect if running inside Autodesk 3ds Max."""
    try:
        import pymxs  # type: ignore
        import pymxs.runtime  # type: ignore
        return True
    except ImportError:
        return False


def _detectHoudini() -> bool:
    """Detect if running inside SideFX Houdini."""
    try:
        import hou  # type: ignore
        return True
    except ImportError:
        return False


def _detectBlender() -> bool:
    """Detect if running inside Blender."""
    try:
        import bpy  # type: ignore
        return True
    except ImportError:
        return False


def _detectKrita() -> bool:
    """Detect if running inside Krita."""
    try:
        import krita  # type: ignore
        return True
    except ImportError:
        return False


class HostType(str, Enum):
    """Enumeration of supported Python host environments.

    Each member is a string, enabling direct case-insensitive comparison
    against string literals, and carries its own detection callable via
    the ``detector`` attribute, so data and behavior live in one place.

    Examples:
    - Comparing against a string literal::
        ```python
        RuntimeDetector.getCurrentHost() == "standalone"  # True
        ```

    - Comparing against another member::
        ```python
        RuntimeDetector.getCurrentHost() == HostType.STANDALONE  # True
        ```

    - Adding a new host: define a ``_detectNewHost() -> bool`` function
      above this class, then add one line to the member list below::
        ```python
        NEW_HOST = ("new_host", _detectNewHost)
        ```

    Note:
        Member declaration order defines detection priority: `detect()`
        checks members in the order they appear below.

    """

    def __new__(
            cls, 
            value: str, 
            detector: Optional[Callable[[], bool]] = None
            ) -> "HostType":
        obj = str.__new__(cls, value)
        obj._value_ = value
        obj.detector = detector # type: ignore
        return obj

    def __str__(self) -> str:
        return self.value

    def __eq__(self, other: object) -> bool:
        if isinstance(other, HostType):
            return self is other
        if isinstance(other, str):
            return self.value.lower() == other.lower()
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self.value)

    STANDALONE = ("standalone", None)
    UNREAL = ("unreal", _detectUnreal)
    MAYA = ("maya", _detectMaya)
    MAX = ("max", _detectMax)
    HOUDINI = ("houdini", _detectHoudini)
    BLENDER = ("blender", _detectBlender)
    KRITA = ("krita", _detectKrita)


class RuntimeDetector:
    """Detects the current Python runtime environment and host type.

    Iterates over `HostType` members in declaration order and calls each
    member's bound `detector` callable, caching the result for performance.
    """

    _detected_host: Optional[HostType] = None

    @classmethod
    def detect(cls) -> HostType:
        """Detect the current Python runtime environment.
        
        Returns:
            The detected host type. If no specific host is detected, 
            returns STANDALONE.
        """
        if cls._detected_host is not None:
            return cls._detected_host

        # Try each host's bound detection function, in declaration order
        for host_type in HostType:
            if host_type.detector is None: # type: ignore
                continue
            try:
                if host_type.detector(): # type: ignore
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
