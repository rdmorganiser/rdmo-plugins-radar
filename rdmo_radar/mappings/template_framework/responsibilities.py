"""Select project contacts by their own role and repository answers."""

from dataclasses import replace

from ...metadata.normalization import normalize_answer
from ...metadata.pids import ORCID, ROR
from ...metadata.types import Affiliation, PersonOrOrganization
from ...metadata.values import coordinates
from .crosswalks import DATA_MANAGEMENT_CREATOR, DATA_PUBLISHER, PARTNER_CREATOR

MANAGEMENT = 'project/data_management'
PARTNER = 'project/partner'


def _selected_groups(context, base, option, target):
    path = f'{base}/role'
    matches = {}
    roles = context.get_values(path)
    if not roles:
        context.record_empty_mapping(target, path)
    for role in roles:
        if not role.option or role.option.uri != option:
            reason = f'Role does not select this contact for {target}'
        elif option == DATA_PUBLISHER and 'radar' not in role.text.casefold():
            reason = 'Publisher repository text does not contain RADAR'
        else:
            matches.setdefault((role.set_prefix, role.set_index), []).append(role)
            continue
        context.record_mapping(target, sources=(role,), outcome='skipped', reason=reason)
    for position, answers in matches.items():
        yield context.group(*position), answers


def _organization_values(context, group):
    # The catalog puts the ROR on the enclosing institution, one level above its contacts.
    path = f'{PARTNER}/ror'
    position = coordinates(group)
    values = context.get_values(path)
    local = [value for value in values if coordinates(value) == position]
    return local or [value for value in values if coordinates(value) == position[:-1]]


def _entity(context, group, base, target, publisher):
    evidence = {}

    def warn(path, reason, values):
        context.warn(target, path, reason)
        context.record_mapping(target, sources=values, outcome='rejected', reason=reason)

    def answer(key, scheme=None, values=None):
        path = f'{base}/{key}'
        if values is None:
            values = group.get_values(path)
        values = [v for v in values if not v.option and (v.text.strip() or v.external_id)]
        answers = []
        for value in values:
            parsed = normalize_answer(value.text, value.external_id, scheme=scheme, require_label=False)
            for issue in parsed.issues:
                warn(path, issue, [value])
            answers.append(parsed)
        if not answers:
            return '', None
        if any(item != answers[0] for item in answers):
            warn(path, 'Conflicting entity answers', values)
            return '', None
        evidence[key] = values
        return answers[0].label, answers[0].identifier

    name, identity = answer('name')
    given = family = organization = ''
    ror = None
    if base == PARTNER:
        given, _ = answer('given_name')
        family, _ = answer('family_name')
        organization, ror = answer('ror', ROR, _organization_values(context, group))
    if identity and identity.identifier_type == 'ROR':
        organization, ror = name, identity
        evidence['ror'] = evidence.pop('name')
        name, identity = '', None
    person_name = ', '.join(part for part in (family, given) if part) or name
    _, orcid = answer('orcid', ORCID)
    if orcid and identity and orcid != identity:
        warn(f'{base}/orcid', 'Conflicting person identifiers', evidence['orcid'])
        identity = None
    else:
        identity = orcid or identity
    if person_name and not (given or family or identity) and ror and (not organization or organization == person_name):
        organization, person_name = person_name, ''
        evidence['ror'] = [*evidence['ror'], *evidence.pop('name')]
    if ror and not organization:
        warn(f'{base}/ror', 'ROR has no organization name', evidence['ror'])
    if identity and identity.identifier_type == 'ORCID':
        evidence.setdefault('orcid', evidence.get('name', []))
    if person_name:
        entity = PersonOrOrganization(person_name, given or None, family or None, 'Personal')
        if organization:
            if publisher:
                warn(f'{base}/ror', 'RADAR publisher cannot carry an affiliation', evidence.get('ror', ()))
            else:
                entity.affiliations.append(
                    Affiliation(organization, ror.value if ror else None, 'ROR' if ror else None)
                )
    elif organization:
        entity = PersonOrOrganization(organization, name_type='Organizational')
        identity = ror
        evidence['name'] = evidence['ror']
    else:
        return None, {}
    if identity and identity.identifier_type in ('ORCID', 'ROR'):
        entity.identifiers.append(identity)
    if given or family:
        evidence['name'] = evidence.get('given_name', []) + evidence.get('family_name', [])
    if publisher:
        entity = replace(entity, given_name=None, family_name=None, name_type=None)
    return entity, evidence


def _record(context, field, entity, evidence, roles):
    structured = 'given_name' in evidence or 'family_name' in evidence
    for key in ('name', 'given_name', 'family_name', 'name_type'):
        if value := getattr(entity, key):
            derived = key == 'name_type' or (key == 'name' and structured)
            sources = evidence.get(key, evidence['name'])
            context.record_mapping(
                f'{field}.{key}',
                sources=[*roles, *sources],
                value=value,
                outcome='defaulted' if derived else 'mapped',
                reason='Selected project role',
            )
    for key, items, attrs in (
        ('identifiers', entity.identifiers, ('value', 'identifier_type')),
        ('affiliations', entity.affiliations, ('name', 'identifier', 'identifier_scheme')),
    ):
        for index, item in enumerate(items):
            source = 'ror' if key == 'affiliations' else item.identifier_type.lower()
            for attr in attrs:
                if value := getattr(item, attr):
                    context.record_mapping(
                        f'{field}.{key}[{index}].{attr}',
                        sources=[*roles, *evidence.get(source, evidence['name'])],
                        value=value,
                        reason='Project contact identity',
                    )


def read_responsibilities(context, *, target):
    shared = context.shared()
    publisher = target == 'publishers'
    people = []
    for base, creator in ((MANAGEMENT, DATA_MANAGEMENT_CREATOR), (PARTNER, PARTNER_CREATOR)):
        option = DATA_PUBLISHER if publisher else creator
        for group, roles in _selected_groups(shared, base, option, target):
            person, evidence = _entity(shared, group, base, target, publisher)
            if not person:
                reason = 'Selected role has no usable person or organization name'
                context.warn(target, f'{base}/role', reason)
                context.record_mapping(target, sources=roles, outcome='rejected', reason=reason)
                continue
            duplicate = next(
                (
                    entry
                    for entry in people
                    if entry == person or any(identifier in entry.identifiers for identifier in person.identifiers)
                ),
                None,
            )
            if duplicate:
                if person != duplicate:
                    context.warn(target, f'{base}/role', 'Duplicate identity with differing details, first entry kept')
                context.record_mapping(target, sources=roles, outcome='skipped', reason='Duplicate project contact')
                continue
            _record(context, f'{target}[{len(people)}]', person, evidence, roles)
            people.append(person)
    return people
