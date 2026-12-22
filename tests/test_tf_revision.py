"""Role-based TF exports, creation periods, terms and additional identifiers."""

from xml.etree import ElementTree

import pytest

from rdmo.options.models import Option
from rdmo.projects.models import Project

from rdmo_radar.exports.renderers import RadarExportRenderer
from rdmo_radar.exports.validation import get_radar_validation_errors
from rdmo_radar.factories import build_export_service
from rdmo_radar.mappings.template_framework import TEMPLATE_FRAMEWORK_MAPPING
from rdmo_radar.metadata.api import to_api_payload
from rdmo_radar.metadata.types import Identifier, Keyword
from rdmo_radar.metadata.xml import parse_xml, to_xml_payload

from .helpers import add_answer, add_partner_role, complete_metadata

ROR = 'https://ror.org/0387prb75'


@pytest.fixture
def project(db):
    return Project.objects.create(title='Mapping')


def mapped(project, index=0):
    service = build_export_service(project, profile=TEMPLATE_FRAMEWORK_MAPPING, collect_mapping=True)
    return service.mapping(service.reader(index))


@pytest.mark.parametrize(
    'text,expected',
    [
        ('2024', '2024'),
        ('29.02.2024', '2024'),
        ('2024-03-01', '2024'),
        ('01.2024-12.2024', '2024'),
        ('03.2024\u201306.2026', '2024-2026'),
        ('13.2024-03.2026', None),
        ('12.2025-11.2025', None),
        ('31.02.2024', None),
        ('invalid', None),
    ],
)
def test_creation_periods(project, text, expected):
    add_answer(project, 'project/dataset/creation_date', text)
    result = mapped(project)
    assert result.metadata.production_year == expected
    assert bool(result.issues) == (expected is None)


def test_datepicker_and_conflict(project):
    path = 'project/dataset/creation_date'
    add_answer(project, path, '2026-03-15T00:00:00Z', value_type='datetime')
    assert mapped(project).metadata.production_year == '2026'
    add_answer(project, path, '2025', collection_index=1)
    assert mapped(project).metadata.production_year is None


def test_replaced_sources_and_unrelated_roles(project):
    add_answer(project, 'project/dataset/owner/name', 'Owner', set_prefix='0')
    add_answer(project, 'project/dataset/creator/name', 'Creator', set_prefix='0')
    add_answer(project, 'project/dataset/curation/responsible_person/name', 'Publisher')
    other = Option.objects.create(uri_prefix='https://example.org', uri_path='crt06', text_lang1='Datenerfassung')
    publisher = Option.objects.create(uri_prefix='https://rdmo.nfdi4chem.de/terms', uri_path='dr09')
    add_answer(project, 'project/partner/name', 'Name')
    add_answer(project, 'project/partner/role', 'RADAR', option=other)
    add_answer(project, 'project/partner/role', 'Zenodo', option=publisher, collection_index=1)
    add_answer(project, 'project/partner/role', 'RADAR', option=publisher, set_index=2)
    result = mapped(project)
    assert result.metadata.creators == result.metadata.publishers == []
    assert any('repository text' in row.reason for row in result.provenance)


@pytest.mark.parametrize(
    'person,organization,identifier',
    [
        ('Jane', 'Institute', ROR),
        ('Jane', 'Institute', ''),
        ('Jane', '', ROR),
        ('', 'Institute', ROR),
        ('', 'Institute', ''),
        ('', '', ROR),
    ],
)
def test_partner_organizations(project, person, organization, identifier):
    add_partner_role(project)
    if person:
        add_answer(project, 'project/partner/given_name', person)
    add_answer(project, 'project/partner/ror', organization, external_id=identifier)
    result = mapped(project)
    if not organization:
        assert any('organization name' in issue.reason for issue in result.issues)
    if not (organization or person):
        assert result.metadata.creators == []
        return
    (creator,) = result.metadata.creators
    assert creator.name == (person or organization)
    if person:
        assert not creator.identifiers
        assert [a.name for a in creator.affiliations] == ([organization] if organization else [])
        if organization:
            assert creator.affiliations[0].identifier == (identifier or None)
    else:
        assert creator.name_type == 'Organizational'
        assert [item.value for item in creator.identifiers] == ([identifier] if identifier else [])


def test_provider_terms_and_identifier_groups_in_both_outputs(project):
    base = 'project/research_question/keywords'
    add_answer(project, base, 'Shared')
    add_answer(project, base + '/wikidata', 'Water', external_id='Q283')
    add_answer(
        project, base + '/wikidata', 'Wasser', external_id='http://www.wikidata.org/entity/Q283', collection_index=1
    )
    add_answer(project, base + '/other', ' Shared ')
    add_answer(project, base + '/ts', 'Water', external_id='http://example.org/term/1')
    add_answer(project, base + '/ts', 'Text', collection_index=1)
    add_answer(project, 'project/dataset/metadata/search_keywords', 'Local')
    add_answer(project, 'project/dataset/metadata/search_keywords', '1', set_index=1, value_type='boolean')
    add_answer(project, 'project/dataset/creation_date', '01.2024-02.2026')
    alternate = 'project/dataset/alternate_identifier'
    add_answer(project, alternate + '/value', 'Local-1')
    add_answer(project, alternate + '/type', 'LocalKey')
    related = 'project/dataset/related_identifier'
    for index, relation in enumerate(('Cites', 'Cites', 'IsSupplementTo', 'Unknown')):
        add_answer(project, related + '/value', 'https://doi.org/10.1234/test', collection_index=index)
        add_answer(project, related + '/relation_type', relation, collection_index=index)
    result = mapped(project)
    data = result.metadata
    assert data.keywords == [
        'Shared',
        Keyword('Water', 'Other', value_uri='https://www.wikidata.org/entity/Q283'),
        Keyword('Water', 'Other', value_uri='http://example.org/term/1'),
        'Text',
        'Local',
    ]
    assert mapped(project, 1).metadata.keywords == data.keywords[:-1]
    assert data.alternate_identifiers == [Identifier('Local-1', 'LocalKey')]
    assert data.related_identifiers == [
        Identifier('https://doi.org/10.1234/test', 'DOI', role) for role in ('Cites', 'IsSupplementTo')
    ]
    assert any(row.reason == 'Inferred identifier type' for row in result.provenance)
    assert any(row.reason == 'Duplicate identifier' for row in result.provenance)
    assert any(issue.source == related + '/relation_type' for issue in result.issues)
    full = complete_metadata(
        keywords=data.keywords,
        production_year=data.production_year,
        alternate_identifiers=data.alternate_identifiers,
        related_identifiers=data.related_identifiers,
    )
    xml = RadarExportRenderer().render(to_xml_payload(full))
    assert get_radar_validation_errors(xml) == ()
    parsed = parse_xml(ElementTree.fromstring(xml))
    assert parsed.keywords == data.keywords
    assert parsed.related_identifiers == data.related_identifiers
    api = to_api_payload(full)
    assert api['productionYear'] == parsed.production_year == '2024-2026'
    assert api['keywords']['keyword'][1]['valueURI'] == data.keywords[1].value_uri
    assert api['alternateIdentifiers']['alternateIdentifier'][0]['alternateIdentifierType'] == 'LocalKey'
    assert api['relatedIdentifiers']['relatedIdentifier'][0]['relationType'] == 'CITES'


def test_repeated_identifiers_keep_group_type_relation_and_dataset(project):
    base = 'project/dataset/related_identifier'
    kind = Option.objects.create(uri_prefix='https://example.test', uri_path='identifier_type/isbn')
    relation = Option.objects.create(uri_prefix='https://example.test', uri_path='relation_type/cites')
    add_answer(project, base + '/value', '9783161484100', set_prefix='1', set_index=5)
    add_answer(project, base + '/type', '', option=kind, set_prefix='1', set_index=5)
    add_answer(project, base + '/relation_type', '', option=relation, set_prefix='1', set_index=5)
    add_answer(project, base + '/value', 'https://example.org/1', set_prefix='1', set_index=7)
    add_answer(project, base + '/relation_type', 'References', set_prefix='1', set_index=7)
    add_answer(project, base + '/value', 'urn:nbn:de:123', set_prefix='10', set_index=5)
    add_answer(project, base + '/relation_type', 'Describes', set_prefix='10', set_index=5)
    assert mapped(project, 1).metadata.related_identifiers == [
        Identifier('9783161484100', 'ISBN', 'Cites'),
        Identifier('https://example.org/1', 'URL', 'References'),
    ]
    assert mapped(project, 10).metadata.related_identifiers == [Identifier('urn:nbn:de:123', 'URN', 'Describes')]


def test_handle_resolver_and_incomplete_alternate_identifier(project):
    path = 'project/dataset/alternate_identifier/value'
    add_answer(project, path, 'https://hdl.handle.net/20.500.123/xyz')
    add_answer(project, path, 'Local-1', collection_index=1)
    result = mapped(project)
    assert result.metadata.alternate_identifiers == [Identifier('https://hdl.handle.net/20.500.123/xyz', 'Handle')]
    assert any(issue.source == 'project/dataset/alternate_identifier/type' for issue in result.issues)


def test_same_contact_is_deduplicated_within_each_role(project):
    publisher = Option.objects.create(uri_prefix='https://rdmo.nfdi4chem.de/terms', uri_path='dr09')
    for index in (1, 3):
        add_answer(project, 'project/partner/name', 'Jane', set_index=index)
        add_partner_role(project, set_index=index)
        add_answer(project, 'project/partner/role', 'RADAR', option=publisher, set_index=index, collection_index=1)
    result = mapped(project)
    assert [person.name for person in result.metadata.creators] == ['Jane']
    assert [person.name for person in result.metadata.publishers] == ['Jane']
    assert sum(row.reason == 'Duplicate project contact' for row in result.provenance) == 2
