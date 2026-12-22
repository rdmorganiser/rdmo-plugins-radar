"""Dataset creation periods and additional identifiers from the TF catalog."""

import re
from collections import defaultdict
from datetime import date, datetime
from urllib.parse import urlsplit

from ...metadata.types import Identifier
from ...metadata.values import coordinates
from .crosswalks import PID_SYSTEM_OPTIONS
from .vocabulary import XMLVocabulary

CREATION_DATE = 'project/dataset/creation_date'


def _year(answer):
    text = answer.text.strip()
    if answer.option:
        raise ValueError
    if isinstance(answer.value, date):
        return f'{answer.value.year:04d}'
    if re.fullmatch(r'[0-9]{4}', text):
        return f'{date(int(text), 1, 1).year:04d}'
    period = re.fullmatch(r'(\d{2})\.(\d{4})\s*[-\u2013]\s*(\d{2})\.(\d{4})', text)
    if period:
        month1, year1, month2, year2 = map(int, period.groups())
        if date(year1, month1, 1) > date(year2, month2, 1):
            raise ValueError
        return f'{year1:04d}' if year1 == year2 else f'{year1:04d}-{year2:04d}'
    day = datetime.strptime(text, '%d.%m.%Y').date() if '.' in text else date.fromisoformat(text)
    return f'{day.year:04d}'


def read_production_year(context, *, target):
    answers = [v for v in context.get_values(CREATION_DATE) if v.text.strip()]
    if not answers:
        context.record_empty_mapping(target, CREATION_DATE)
        return None
    try:
        years = {_year(answer) for answer in answers}
    except ValueError:
        years = set()
    if len(years) != 1:
        reason = 'Invalid or conflicting creation dates or periods'
        context.warn(target, CREATION_DATE, reason)
        context.record_mapping(target, sources=answers, outcome='rejected', reason=reason)
        return None
    year = years.pop()
    context.record_mapping(target, sources=answers, value=year, reason='Year or range from creation date')
    return year


def _infer_type(value):
    if re.fullmatch(r'10\.\d{4,9}/\S+', value):
        return 'DOI'
    if re.fullmatch(r'urn:[a-z0-9][a-z0-9-]+:\S+', value, re.I):
        return 'URN'
    if re.fullmatch(r'\d+(?:\.\d+)*/\S+', value):
        return 'Handle'
    try:
        uri = urlsplit(value)
        if uri.scheme not in ('http', 'https') or not uri.hostname or uri.username is not None:
            return None
        if uri.hostname in ('doi.org', 'dx.doi.org'):
            return 'DOI' if re.fullmatch(r'/10\.\d{4,9}/\S+', uri.path) else None
        if uri.hostname == 'hdl.handle.net':
            return 'Handle' if re.fullmatch(r'/[^/]+/.+', uri.path) else None
        return 'URL'
    except ValueError:
        return None


def _choice(context, path, answers, options, *, free=False):
    mapped = context.map_options(path, options, values=answers)
    choices = {option if answer.option else answer.text.strip() for answer, option in zip(answers, mapped, strict=True)}
    if len(choices) == 1:
        choice = choices.pop()
        if free or choice in options.values():
            return choice
    return None


def read_identifiers(context, *, target, related=False):
    base = 'project/dataset/related_identifier' if related else 'project/dataset/alternate_identifier'
    fields = ('value', 'type', 'relation_type') if related else ('value', 'type')
    groups = defaultdict(lambda: {key: [] for key in fields})
    for key in fields:
        for answer in context.get_values(f'{base}/{key}'):
            if answer.option or answer.text.strip() or answer.external_id:
                groups[coordinates(answer), answer.collection_index][key].append(answer)
    if not groups:
        context.record_empty_mapping(target, f'{base}/value')
    options = {
        **XMLVocabulary.related_identifier_type_options,
        **{uri: name for uri, name in PID_SYSTEM_OPTIONS.items() if name},
    }
    if not related:
        options.update(XMLVocabulary.identifier_type_options)
    result = []
    for group in groups.values():
        answers = [answer for items in group.values() for answer in items]
        values = {(v.external_id or v.text).strip() if not v.option else None for v in group['value']}
        value = values.pop() if len(values) == 1 else None
        kind = (
            _choice(context, f'{base}/type', group['type'], options, free=not related)
            if group['type']
            else (_infer_type(value) if value else None)
        )
        relation = (
            _choice(context, f'{base}/relation_type', group['relation_type'], XMLVocabulary.relation_type_options)
            if related
            else None
        )
        if not value or re.search(r'[\s<>]', value):
            problem = 'value'
        elif not kind:
            problem = 'type'
        elif related and not relation:
            problem = 'relation_type'
        else:
            problem = None
        if problem:
            reason = f'Missing, unsupported or conflicting identifier {problem}'
            context.warn(target, f'{base}/{problem}', reason, value)
            context.record_mapping(target, sources=answers, outcome='rejected', reason=reason)
            continue
        item = Identifier(value, kind, relation)
        if item in result:
            context.record_mapping(target, sources=answers, outcome='skipped', reason='Duplicate identifier')
            continue
        field = f'{target}[{len(result)}]'
        result.append(item)
        context.record_mapping(f'{field}.value', sources=group['value'], value=value, reason='Identifier value')
        context.record_mapping(
            f'{field}.identifier_type',
            sources=group['type'] or group['value'],
            value=kind,
            reason='Explicit identifier type' if group['type'] else 'Inferred identifier type',
        )
        if related:
            context.record_mapping(
                f'{field}.relation_type', sources=group['relation_type'], value=relation, reason='Explicit relation'
            )
    return result
