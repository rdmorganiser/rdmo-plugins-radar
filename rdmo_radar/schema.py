"""Supported RADAR metadata schema versions and their bundled XSDs."""

from pathlib import Path

DEFAULT_RADAR_SCHEMA_VERSION = '9.3'
SCHEMA_DIRECTORY = Path(__file__).resolve().parent / 'schemas'
SCHEMA_ENTRY_POINTS = {
    DEFAULT_RADAR_SCHEMA_VERSION: SCHEMA_DIRECTORY / 'RadarDataset.xsd',
}


def require_radar_schema_version(version: object) -> str:
    if not isinstance(version, str) or version not in SCHEMA_ENTRY_POINTS:
        supported_versions = ', '.join(repr(value) for value in SCHEMA_ENTRY_POINTS)
        raise ValueError(f'Unsupported RADAR schema version {version!r}. Supported versions are {supported_versions}.')
    return version


def get_configured_radar_schema_version() -> str:
    """Resolve the export target from Django settings when preparing an operation."""
    from django.conf import settings
    from django.core.exceptions import ImproperlyConfigured

    version = getattr(settings, 'RADAR_SCHEMA_VERSION', DEFAULT_RADAR_SCHEMA_VERSION)
    try:
        return require_radar_schema_version(version)
    except ValueError as error:
        raise ImproperlyConfigured(f'Invalid RADAR_SCHEMA_VERSION. {error}') from error
