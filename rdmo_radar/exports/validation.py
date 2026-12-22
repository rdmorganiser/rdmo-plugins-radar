import re
from functools import cache

from django.utils.translation import gettext_lazy as _

import xmlschema

from rdmo_radar.schema import (
    SCHEMA_DIRECTORY,
    SCHEMA_ENTRY_POINTS,
    get_configured_radar_schema_version,
    require_radar_schema_version,
)

REQUIRED_FIELD_LABELS = {
    'identifier': _('Identifier'),
    'identifier.identifierType': _('Identifier type'),
    'creators.creator': _('Creator'),
    'title': _('Title'),
    'publishers.publisher': _('Publisher'),
    'productionYear': _('Production year'),
    'subjectAreas.subjectArea': _('Subject area'),
    'resource.value': _('Resource description'),
    'resource.resourceType': _('Resource type'),
    'rights.controlledRights': _('Rights'),
    'rightsHolders.rightsHolder': _('Rights holder'),
}


def required_field_label(path):
    funding = re.fullmatch(r'fundingReferences\.fundingReference\[(\d+)\]\.funderName', path)
    if funding:
        return _('Funder name (funding reference %(number)s)') % {'number': int(funding[1]) + 1}
    return REQUIRED_FIELD_LABELS.get(path, path)


def get_radar_schema(*, schema_version: str | None = None):
    if schema_version is None:
        version = get_configured_radar_schema_version()
    else:
        version = require_radar_schema_version(schema_version)
    return _load_radar_schema(version)


@cache
def _load_radar_schema(version: str):
    return xmlschema.XMLSchema(
        str(SCHEMA_ENTRY_POINTS[version]),
        locations={
            'http://purl.org/dc/terms/': str(SCHEMA_DIRECTORY / 'dcterms.xsd'),
            'http://purl.org/dc/elements/1.1/': str(SCHEMA_DIRECTORY / 'dc.xsd'),
            'http://purl.org/dc/dcmitype/': str(SCHEMA_DIRECTORY / 'dcmitype.xsd'),
            'http://www.w3.org/XML/1998/namespace': str(SCHEMA_DIRECTORY / 'xml.xsd')
        },
        allow='local'
    )


def get_radar_validation_errors(xml_data, *, schema_version: str | None = None) -> tuple[str, ...]:
    """Return the unique RDDM schema violations found in an XML document."""
    schema = get_radar_schema(schema_version=schema_version)
    reasons = (error.reason for error in schema.iter_errors(xml_data))
    return tuple(dict.fromkeys(reason for reason in reasons if reason))


def validate_radar_xml(xml_data):
    """Return the first RDDM schema violation, retained for compatibility."""
    return next(iter(get_radar_validation_errors(xml_data)), None)
