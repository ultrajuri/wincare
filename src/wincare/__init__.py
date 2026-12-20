"""WinCare – local, safety-oriented Windows software manager."""

__version__ = "0.2.0"

try:  # Written by packaging/stamp_version.py during CI builds.
    from ._build import BUILD_VERSION
except ImportError:
    BUILD_VERSION = __version__
