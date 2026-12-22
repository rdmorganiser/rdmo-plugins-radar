"""Free text, GND and provider terms with a concept URI."""

import re
from dataclasses import replace
from urllib.parse import urlsplit

from ..constants import SCHEME_URIS
from ..entities import normalized_answers
from ..normalization import NormalizedAnswer, normalize_answer
from ..pids import GND, scheme_name
from ..types import Identifier, Keyword


def _provider_term(text, external_id, scheme):
    label = text.strip()
    raw = external_id.strip() or label
    uri = None
    if scheme == 'Wikidata':
        match = re.fullmatch(r'(?:https?://(?:www\.)?wikidata\.org/(?:entity|wiki)/)?(Q[1-9]\d*)', raw, re.I)
        if match:
            uri = 'https://www.wikidata.org/entity/' + match[1].upper()
    elif not re.search(r'[\s<>]', raw):
        try:
            parsed = urlsplit(raw)
            if parsed.scheme in ('http', 'https') and parsed.hostname and parsed.username is None:
                uri = raw
        except ValueError:
            pass
    if uri:
        return NormalizedAnswer(label or uri, Identifier(uri, 'Other'))
    issues = ('Unsupported term identifier, retained as text',) if external_id else ()
    return NormalizedAnswer(label or raw, issues=issues)


def normalize_keyword_answer(text, external_id='', *, scheme=None):
    """Keyword labels may be GND URIs; unsupported or ambiguous text is preserved."""
    if scheme in ('Wikidata', 'Terminology'):
        return _provider_term(text, external_id, scheme)
    answer = normalize_answer(text, external_id, scheme=scheme, require_label=False)
    if any('conflict' in issue.lower() for issue in answer.issues) or (
        answer.identifier and answer.identifier.identifier_type != GND.name
    ):
        return replace(answer, label=(text or external_id or '').strip())
    if answer.identifier and not answer.label:
        return replace(answer, label=GND.as_uri(answer.identifier.value))
    return answer


def read_keywords(context, *, sources, target, normalizer=normalize_keyword_answer):
    keywords, seen = [], set()
    for source, scheme in sources:
        selected = source.context(context)
        path = source.attribute
        hint = scheme if normalizer in (normalize_keyword_answer, normalize_answer) else scheme_name(scheme)
        for value, answer in normalized_answers(
            selected, path, target, scheme=hint, normalizer=normalizer, skip_boolean=True,
        ):
            identifier = answer.identifier
            term = identifier and identifier.identifier_type == 'Other' and hint in ('Wikidata', 'Terminology')
            if identifier and not term and identifier.identifier_type != 'GND':
                selected.warn(target, path, 'Unsupported identifier for this keyword source')
                identifier = None
            identity = ('uri', identifier.value) if identifier else ('text', answer.label)
            if identity in seen:
                selected.record_mapping(
                    target,
                    sources=(value,),
                    outcome='skipped',
                    reason='Duplicate normalized text' if not identifier else 'Duplicate term URI',
                )
                continue
            seen.add(identity)
            # Keep untyped keywords as strings for existing mappings and callers.
            if identifier:
                if term:
                    keyword = Keyword(answer.label, 'Other', value_uri=identifier.value)
                    reason = f'{hint} provider keyword'
                else:
                    keyword = Keyword(
                        answer.label, 'GND', SCHEME_URIS['GND'], identifier.value, identifier.value.rsplit('/', 1)[-1]
                    )
                    reason = ('Detected GND resolver URL' if scheme_name(scheme) in (None, 'Other')
                              else 'GND provider keyword')
                for field in ('value', 'keyword_scheme', 'scheme_uri', 'value_uri', 'classification_code'):
                    if getattr(keyword, field) is None:
                        continue
                    selected.record_mapping(
                        f'{target}[{len(keywords)}].{field}',
                        sources=(value,),
                        value=getattr(keyword, field),
                        reason=reason,
                    )
            else:
                keyword = answer.label
                selected.record_mapping(
                    f'{target}[{len(keywords)}]', sources=(value,), value=keyword, reason='Normalized text'
                )
            keywords.append(keyword)
    if not keywords:
        context.record_empty_mapping(target, sources[0][0].attribute)
    return keywords
