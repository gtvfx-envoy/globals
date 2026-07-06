"""Runtime environment detection package."""
from ._runtime_detector import HostType, RuntimeDetector


def getCurrentHost() -> HostType:
    """Get the current Python host type.
    
    Returns:
        The detected HostType enumeration value.
    """
    return RuntimeDetector.detect()

