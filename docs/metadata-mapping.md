# RADAR 9.3 metadata mapping

The registered class selects a mapping profile. Explicit Template Framework classes
use the mapping described below; generic adapters require a configured profile. Explicit project classes export one record with `Project.title` and
leave other fields unset unless an installation supplies custom functions. They neither infer metadata
from `Project.description` nor write results to Template Framework Attributes. Missing publication fields
remain visible. See [mapping selection](../README.md#mapping-selection) and the
[profile contract](architecture.md#mapping-profiles-and-datasets).

The December 2026 export revision builds on the 27 October 2026 Template Framework workbook.
The source is `Mapping_radar-plugin_dmp-tf.xlsx - [neu]Mapping RADAR-RDMO-271026.csv`, reviewed on
2026-10-28. The original subject crosswalk and regression inputs remain:

- Workbook subject sheet `[neu]Mapping Fachgebiet`, implemented in `mappings/template_framework/crosswalks.py`.
- [DMP4NFDI 2.0.0 catalog](../tests/xml/dmp4nfdi_v2-0-0.xml)
- [Prototype project](<../tests/xml/RADAR Plugin Testprojekt.xml>)

The internal `RadarMetadata` model uses RDDM XML spellings, such as `Survey` and `IsCitedBy`.
Both XML downloads and direct exports use the same readers. REST enum spelling is converted only
by the API adapter. The reviewed crosswalks are Python code in `mappings/template_framework/crosswalks.py`; exports do
not parse spreadsheets or fetch vocabularies over the network.

## Answer scope and dataset discovery

RDMO collects dataset labels through collection pages, without requiring a separate question.
Both export paths discover datasets through `project/dataset/id` and `project/dataset/title`.
An explicit title takes precedence over the collection label. The collection label is never used
as a persistent identifier. If neither contains text, direct drafts receive `Dataset #N`; XML
reports the missing title. ZIP filenames use the resolved label and are sanitized and made unique.

Prepared Value access reads only the selected project/snapshot and follows the catalog's page and
questionset nesting, including non-collection questionsets. For example, dataset 0's description
can have prefix `0`, while its license has an empty prefix and set index 0. Project-level funding,
keywords, and subjects are shared across datasets. Prefixes are matched as complete components,
so dataset 1 never receives dataset 10's answers. Attributes absent from the catalog retain their
established flat layout (and the established nested creator layout).

Collection indices may be sparse. Multiple distinct scalar answers produce a mapping warning
instead of choosing an arbitrary value. Attribute paths must be unambiguous within prepared Values and
catalog placements; otherwise access reports a mapping issue and requires an exact URI or Attribute ID.
The Template Framework mapping retains path-based access and catalog-less flat dataset markers. No
dataset is invented when marker Values are absent.

Controlled mappings accept full Option URIs, with existing URI-path crosswalks retained for unambiguous
scoped answers. Options from distinct namespaces sharing a path are not silently conflated, even when
their mapped RADAR values agree. Translated labels do not identify vocabulary entries.
Text preserved alongside `Other` uses the option's current RDMO language and any supplied
free text. Supported person identifiers prefer `external_id` over provider display text.

Export datasets retain complete dataset coordinates, including parent collections. Two nested datasets
with index 3 under different parent entries have different selection keys and readers. The profile supplies
labels and existing RADAR URLs; adapters do not read Template Framework paths themselves. Result writes
use captured scalar coordinates and Attribute URIs when available. Ambiguous or non-scalar destinations
produce the existing storage-failure result page after confirmed creation rather than an arbitrary write.

## Implemented exports

| RADAR field | Source and behavior |
| --- | --- |
| Title | `project/dataset/title`, then the `project/dataset/id` collection label. |
| Identifier | Existing `project/dataset/data_publication_pid` support; scheme from recognized `project/dataset/pids/system` options, including the exact DMP4NFDI `pid03` (DOI) and `pid06` (Handle) Option URIs. Only `DOI`, `Handle`, and `RADAR` are accepted as primary types. A populated PID with a missing, conflicting, or unsupported scheme is omitted with diagnostics. A planned system without an existing publication PID is recorded as skipped, without a scheme rejection. No identifier is invented. |
| Production year | `project/dataset/creation_date`, reduced to one year or a year range. |
| Alternate identifiers | `project/dataset/alternate_identifier/value` and sibling `type`. |
| Related identifiers | `project/dataset/related_identifier/value`, sibling `type` and required `relation_type`. |
| Subject areas | `project/research_field/title`; all 48 catalog DFG options mapped using the subject sheet. Every explicitly listed category is emitted, with duplicate entries removed. `Other` retains the original label. The uncertain Materials Engineering entry stays `Other`; workbook “Veterinary” uses the schema spelling `Veterinary Medicine`. The stray Jurisprudence note on the Economics row does not override its explicit Economics mapping. |
| Resource | `project/dataset/description`. Optional `RESOURCE_TYPE_PATH` supplies a confirmed type source; its default is `None`. File/media formats never supply the resource type. Complete missing classifications in RADAR. |
| Data sources | `project/dataset/creation_methods`: observations → `Observation`; polls/surveys → `Survey`; laboratory/social/field experiments → `Trial`; remaining choices → `Other`. Preserve labels and free text. Unknown choices produce a warning and retain their text as `Other`. |
| Rights | `project/dataset/sharing/conditions`: CC-BY, CC-BY-NC, CC-BY-ND, CC-BY-SA, CC0, ODC-By, ODbL, and Other. Preserve additional text. Multiple distinct selections omit rights and report all selections for completion in RADAR. |
| Rights holders | Use only `project/dataset/ipr/rightsholder` for export and import. Preserve ORCID/ROR provider identities alongside names during export; import writes names and warns about unsupported identity data. |
| Publishers | Project contacts with the publisher role and RADAR in the repository answer. |
| Funding | Read name, grant-number, and programme fields grouped by answer coordinates. Split `project/funder/name` provider answers into funder name and identifier. Optional `project/funder/id/type` supplies an explicit identifier scheme; it never creates an identifier. `project/funder/id` remains a set marker. Existing programme-URL support remains available. |
| Keywords | Project free text, GND, Wikidata, other and terminology-service answers, then dataset search terms. See [keywords](#project-and-dataset-keywords). |
| Software | The explicit `dmp4nfdi/v2-0-0/ur00` usage-requirement choice with free text → software name and `Resource Viewing`. Optional confirmed name/version Attributes can be configured in the TF field mapping. No parsing of versions from names. Missing version is reported. |
| Creators | Project contacts selected by data collection roles. See the [role table](#december-2026-catalog-requirements). |
| Contributors | Prefer `project/contributor/*`, retaining `project/partner/*` as fallback. Read actual names, structured names, person/entity Options, ORCID, organisation and ROR affiliation fields, including SMP autocomplete answers. Accept explicit recognized RADAR roles; unknown/conflicting roles become `Other` with a warning. An optional data-management reader appends people with one entry per role. Responsibility labels never become names. |
| Language | `project/dataset/language`: recognized controlled Options, or supported language names/codes entered as text. Normalize to schema-valid ISO 639-3 codes; see the selection below. |
| Other established fields | Preserve acronym as additional title, geolocation region, and `project/dataset/method` processing text when available. |

`crosswalks.PID_SYSTEM_OPTIONS` accounts for all 19 DMP4NFDI planned-PID Options
using exact URIs: 18 specific schemes in canonical RADAR spelling, plus `None` for
the unspecific `other` choice. The primary reader filters this table to `DOI` and
`Handle`; its established vocabulary also supports `RADAR`. Other schemes are valid
in RADAR's related-identifier vocabulary, but this crosswalk alone does not establish
a related-identifier source or relation type. They remain invalid as primary types.

Existing primary PID values are checked against the bundled schema's two-component
`prefix/suffix` shape. Recognized HTTP(S) DOI resolver links (`doi.org`, `dx.doi.org`)
and Handle resolver links (`hdl.handle.net`) are normalized to bare identifiers for
their explicitly selected schemes. Encoded path characters are decoded before validation.
Malformed values, resolver links with queries/fragments, whitespace/control characters,
markup and values incompatible with the XSD are omitted with mapping diagnostics.
The primary identifier reader never infers a scheme and records normalization against the
original answer in provenance.

Partially answered funding references retain their award data for draft completion.
If a reference lacks a usable funder name, the reader records a mapping issue and the
completeness check lists the missing name with its funding-reference number in both
XML and REST previews. Such XML remains incomplete under the XSD until the name is supplied;
these diagnostics do not introduce a new export block or manufacture a funder name.

## December 2026 catalog requirements

The external catalog maintains the questions and Options. The [test catalog](../tests/xml/dmp4nfdi_v2-0-0.xml)
provides the questions and OptionSets for this mapping. The plugin reads their stored answers offline.

| Field | Role Attribute | Exact Option URI |
| --- | --- | --- |
| Creator | `project/data_management/role` | `https://dmp.service.base4nfdi.de/terms/options/dr06` |
| Creator | `project/partner/role` | `https://rdmo.nfdi4chem.de/terms/options/crt06` |
| Publisher | Either role Attribute | `https://rdmo.nfdi4chem.de/terms/options/dr09` |

For publishers, the additional text on that same selected Option must contain `RADAR` (case-insensitive).
A contact can qualify for both fields. Every dataset receives the project contacts in data management
then partner order. Exact duplicates and repeated identifiers within each field keep the first entry.
Differing details for the same identifier produce a warning.

Provide `project/data_management/name` or partner `given_name` and `family_name` in the same
group as the role. Partner `name` can supply an alternative name. Both groups support `orcid`.
Place `project/partner/ror` on the contact or its enclosing institution. Store the organization
label together with its identifier. A named organization supplies a creator affiliation when
a person is present and a standalone organization otherwise. An unnamed ROR produces a warning.
RADAR publishers cannot carry affiliations. The export keeps the person and reports the omission.

**Compatibility.** This replaces `project/dataset/owner/*`, `project/dataset/creator/*` and
`project/dataset/curation/responsible_person/name` as default creator and publisher sources.
Without qualifying roles these fields remain empty. Imports still write `project/dataset/creator/*`.
Imported creators require matching project responsibilities or a custom reader to appear on re-export.
Contributor selection stays independent.

**Creation date.** The test catalog uses a text question so users can enter a date, a year or a period.
Catalogs that collect single dates can use a date widget with a datetime value. The reader accepts
ISO dates, `DD.MM.YYYY`, `YYYY` and `MM.YYYY-MM.YYYY` with a hyphen or en dash. For example, `03.2024–06.2026` becomes
`2024-2026` and a period within 2026 becomes `2026`. Invalid or reversed dates and conflicting
years produce a warning and no production year.

**Additional identifiers.** The test catalog offers one alternate and one related identifier per dataset.
The `/type` questions and `project/dataset/related_identifier/relation_type` appear when their
corresponding `/value` is filled. The related type and relation questions use RADAR OptionSets.
Keep each identifier, type and relation in the same set and collection index. For multiple
entries repeat the whole set. Supply alternate types as case-sensitive free text or known Options.
Related types and relations accept the plugin's controlled Options or exact RADAR XML vocabulary
values such as `DOI` and `IsSupplementTo`. When the type is absent the reader recognizes DOI,
Handle, URL and URN formats. A relation is always explicit. Incomplete groups produce diagnostics,
and a related identifier needs a relation before it can export. Distinct relationships to a
single resource remain separate.

## Optional resource classification and data-management contributors

The reusable `read_resource(context, *, source, target, type_source=None, option_map=None)`
reads the description independently of its optional classification. The type source accepts
explicit Option identities or exact canonical text from the configured crosswalk, never
translated labels. Invalid/conflicting types preserve the description with diagnostics.
A type without a description is omitted with a diagnostic. No classification is guessed
from `project/dataset/format`. Set `RESOURCE_TYPE_PATH` in the TF field assembly once a
confirmed Attribute exists, or replace the resource callback with an explicitly configured
reader; [the README](../README.md#typed-metadata-and-template-framework-overrides) shows the pattern.

TF `read_contributors(..., include_data_management=False)` keeps the established contributor
and partner behavior by default. Explicitly setting `include_data_management=True` appends
named project-level data-management staff to every exported dataset. It reads only
`project/data_management/name`, `/orcid` and `/role`, joined through full coordinates and
catalog ancestry. Identifier-only entries never create people. Coordination staff and
`project/data_management/id/ror` do not establish additional creators or affiliations.

Exact DMP4NFDI role Option URIs `dr00`–`dr08` map to ProjectLeader, ProjectManager,
WorkPackageLeader, Other (Data steward), DataManager, DataCurator, DataCollector, Editor
and Other respectively. Data steward warns because RADAR has no equivalent. Unknown or
missing roles retain the person as Other with a warning. Several selected roles emit one
entry per distinct mapped role, in crosswalk order with Other last. Each entry retains its
own name/identity/role provenance and correct output index. Existing contributors retain
their current single-role conflict policy.
Role-specific warnings and rejected answers are recorded against the expanded role entry;
their indices follow that entry through contributor deduplication.

The generic `read_people` adds `repeat_roles=False` and `start_index=0`; these defaults
preserve its existing interface behavior. `PersonSources.role_warnings` optionally supplies
warnings keyed by exact Option URI during role expansion. Appended entries deduplicate
against existing entries by shared canonical identifier and role, or exact entry equality
when no identifiers exist. Existing details are retained; differences produce warnings,
not name-based merges. Equivalent name-only entries with differing roles remain separate.
Import destinations are unchanged.

Source-answer cards now show deduplicated empty/skipped/rejected notes from the exact
native answers used by the trace. Answers without a destination say “No RADAR output
recorded for this answer”; a missing trace does not imply a deliberately disabled mapping.
Disabled data-management mapping records an explicit skipped explanation. These notes
remain escaped, preview-only, and require no additional database queries.
Disabled-source notes inspect native prepared answers only when tracing is enabled;
they never resolve ambiguous unused Attribute paths or introduce mapping warnings.

## PID schemes and detection

`Source` selects an Attribute and scope. `IdentifierSource` additionally describes how to
interpret an identifier value. Its `scheme` accepts a reusable `PIDScheme` object, a
scheme-name string, or `None`; existing string mappings and controlled Option crosswalks
remain supported. For example:

```python
from rdmo_radar.metadata.fields import IdentifierSource
from rdmo_radar.metadata.pids import ORCID, ROR, detect_pid

person_id = IdentifierSource('your/catalog/person/orcid', scheme=ORCID)
organisation_id = IdentifierSource('your/catalog/organisation/id', scheme=ROR)
generic_id = IdentifierSource('your/catalog/entity/id')
explicit_only = IdentifierSource('your/catalog/entity/id', detect_scheme=False)

detection = detect_pid('Jane Doe (https://orcid.org/0000-0002-1825-0097).')
identifier = detection.identifier  # Identifier('0000-0002-1825-0097', 'ORCID')
```

The built-in `ORCID`, `ROR` and `GND` objects own resolver hosts, syntax, normalization
and canonical resolver URI conversion (`scheme.as_uri(value)`). Canonical ORCID values
remain bare IDs; ROR and GND values remain HTTPS resolver URIs. These checks do not
verify checksums, contact resolvers, or fetch names. Primary DOI/Handle/RADAR dataset
identifiers retain their independent normalization rules.

`detect_pid` only recognizes validated resolver URLs, not bare IDs or scheme namespace
URLs such as `https://d-nb.info/gnd/`. It returns URL matches with scheme, normalized
identifier and text offsets. Repeated equivalent URLs represent one identity. Multiple
distinct identities set `ambiguous=True` and make `identifier` return `None`.

Provider-answer readers reuse detection for plain URLs, surrounding text, HTML links,
and external IDs. Surrounding text supplies the label. In explicit identifier fields,
`detect_scheme=True` permits promotion when no scheme is supplied or `Other` is selected.
A specific scheme remains authoritative: a conflicting URL produces a warning. Unknown
or conflicting controlled scheme selections do not silently fall back to detection.
Bare IDs still need explicit scheme context. Scalar titles/descriptions are not scanned.
Existing injected normalization callbacks continue receiving string scheme names.

People, organisations and funders still require names. A GND-only keyword instead uses
its canonical URI as its value and includes GND scheme, term URI and classification code.
Unsupported keyword schemes and conflicting identities retain the original keyword text
with a warning. Ordinary free-text keywords export as XML `keywordScheme="Other"` and
REST `keywordScheme="OTHER"`; Other-only XML keywords import as plain text. Additional
vocabulary metadata remains typed. Existing malformed-value fallbacks for explicitly
typed people/affiliation identifiers remain; funding continues to omit invalid IDs.

Custom schemes subclass `PIDScheme` and implement `normalize(value) -> Identifier | None`.
Set `name`, `scheme_uri` and `resolver_hosts`; the optional `pattern` and `path_prefix`
class attributes support the base `_local_id` parser. Populate `Identifier.scheme_uri`
when a custom scheme needs that URI in output. Pass an instance to `IdentifierSource` or
to `detect_pid(text, schemes=(custom_scheme,))`; no global registration is required.
Custom normalization does not expand the schemes allowed by a RADAR field or its schema.

## Project and dataset keywords

The default reader combines `project/research_question/keywords` with its `/gnd`, `/wikidata`,
`/other` and `/ts` children, then reads `project/dataset/metadata/search_keywords`.
The test catalog offers optional, repeatable dataset search terms. Its separate planning question
stores a boolean under `project/dataset/metadata/search_keywords_planned`. Older boolean answers
are skipped by the keyword reader. The catalog also includes GND, Wikidata, terminology-service
and free-text questions in project scope. Install the `wikidata` and `ts4nfdi_entitysets` providers
for live lookup and configure the terminology provider with the entity set for your deployment.

Wikidata and terminology-service providers should store a label and concept URI in
`Value.text` and `Value.external_id`. Wikidata Q IDs resolve locally to canonical entity URIs.
Both sources export `Other` with `valueURI` where available and fall back to plain text.
No ontology lookup is performed.

Use `keyword_reader(dataset_sources=...)` to replace the dataset sources in a custom profile.
Each pair supplies a `Source` and a scheme (`None` for free text,
`GND` or `'GND'` for GND identifiers). For example, in a custom mapping module:

```python
from dataclasses import replace
from functools import partial

from rdmo_radar.mappings.template_framework import TEMPLATE_FRAMEWORK_MAPPING, compute_metadata
from rdmo_radar.mappings.template_framework.fields import TF_FIELDS, keyword_reader
from rdmo_radar.metadata.fields import Source
from rdmo_radar.metadata.pids import GND

FIELDS = replace(TF_FIELDS, readers={
    **TF_FIELDS.readers,
    'keywords': keyword_reader(dataset_sources=(
        (Source('your/catalog/dataset/keywords'), None),
        (Source('your/catalog/dataset/keywords/gnd'), GND),
    )),
})
MAPPING = replace(TEMPLATE_FRAMEWORK_MAPPING, compute_metadata=partial(compute_metadata, fields=FIELDS))
```

Use the actual Attribute selectors in place of the example paths; full URIs are also
supported. Configure the export with `MAPPING` as its mapping profile. `Source` defaults
to the current dataset scope, so dataset answers follow native catalog placement and
coordinates, including nested collections. Project keywords remain shared. Missing
dataset answers add nothing; answers from other datasets are excluded.

Both XML and REST export the combined list: project sources first, then dataset sources
in their configured order. The existing deduplication applies across all sources: free
text by trimmed label and identified terms by URI. The first occurrence wins. Distinct
identifiers with the same label remain separate. Mapping provenance retains the source
answers and records skipped duplicates. Import continues to write labels to the established project Attribute.

## Software sources

`mappings/template_framework/fields.py` reserves `SOFTWARE_NAME_PATH` and
`SOFTWARE_VERSION_PATH`, both initially `None` because no suitable TF Attributes have
been confirmed. Once available, set these to the correct Attribute paths. Setting only
the version path attaches explicit versions to the existing usage-requirement names;
setting a name path selects dedicated free-text names instead of usage requirements.
The software category remains `Resource Viewing` and can be changed in the field configuration.

The reusable reader accepts `source=Source(name_attribute)`, an optional
`version_source=version_attribute`, and an optional `option_map`. Without an Option map,
only plain-text names are accepted; with a map, only enabled requirement answers supply
names. Versions are read from the software entry's complete answer coordinates and related
catalog descendants. Use separate collection groups for separate software entries.
Multiple names in one group make the version association ambiguous; the reader preserves
the names, omits their versions, and reports the ambiguity. Missing or conflicting versions
also preserve names with completion warnings. A version-only answer never creates software.
Both XML and REST receive explicit mapped versions. Drafts without a version retain the
existing XSD warning because `softwareVersion` is required whenever software is emitted.

## Dataset language

`TF_FIELDS` explicitly binds `read_language` to `Source('project/dataset/language')` and the TF
Option crosswalk. The reusable signature is `read_language(context, *, source, option_map, target,
normalizer=normalize_language)`; it selects no Attribute or RDMO Options by default.
Replace its field callback to use a different source or normalizer; see the
[mapping override example](../README.md#typed-metadata-and-template-framework-overrides).
Missing or unsupported values at an overridden source do not enable fallback to the TF Attribute.
Import has its own writer and independently configured destinations/crosswalks.

The dataset language reader accepts this initial European selection from text answers, as well as
controlled Options with the listed `language/<ISO 639-1>` paths. Existing English/German Options retain
their behavior. Option identity is authoritative; arbitrary Option labels are not used as vocabulary keys.
Additional language names and aliases can be reviewed in the small static table in `metadata/languages.py`.

| German name | English name | ISO 639-1 input / Option suffix | Canonical XML code |
| --- | --- | --- | --- |
| Englisch | English | en | eng |
| Deutsch | German | de | deu |
| Französisch | French | fr | fra |
| Dänisch | Danish | da | dan |
| Niederländisch | Dutch | nl | nld |
| Schwedisch | Swedish | sv | swe |
| Finnisch | Finnish | fi | fin |
| Italienisch | Italian | it | ita |
| Spanisch | Spanish | es | spa |
| Portugiesisch | Portuguese | pt | por |
| Polnisch | Polish | pl | pol |
| Tschechisch | Czech | cs | ces |

Names and codes are matched after Unicode normalization, trimming and case folding. Common native names
and German ASCII spellings such as `Daenisch` and `Franzoesisch` are supported too. Canonical three-letter
codes are valid inputs. Bibliographic aliases `ger`, `fre`, `dut` and `cze` normalize to `deu`, `fra`, `nld`
and `ces`: the bundled RADAR XSD accepts the latter spellings, despite the `ger`/`fre` examples in the PDF.
The [Library of Congress code guidelines](https://www.loc.gov/aba/pcc/scs/documents/ISO-639-3-guidelines.pdf)
also distinguish those ISO 639-2/B aliases from ISO 639-3. REST receives the corresponding uppercase enum,
for example `Deutsch` → canonical/XML `deu` → REST `DEU`. RADAR owns the displayed language name.

Equivalent answers such as `Deutsch`, `de`, `ger` and a German Option agree on one language. Unsupported
answers, lists in one text field, or multiple different languages omit the scalar field with a mapping
warning. Blank or absent answers are omitted without a warning; the export language is not inferred from
the RDMO interface locale. Selection remains dataset/snapshot scoped and performs no remote lookup.
Import keeps its Option-based behavior, including the added `language/<ISO 639-1>` entries when installed;
no catalog Options or answer migrations are created automatically.

## Incompleteness and deferred decisions

The supplied catalog has no explicit dataset-title, creator-name, language, geolocation,
rights-holder-name, dataset-method, or funder-ID attribute. Missing answers cannot be manufactured
by the exporter. The prototype intentionally remains incomplete for publication.

Publication dates, description types, inferred contributor roles, processing interpretations
and ontology enrichment remain deferred. Project dates do not supply dataset production years.

## 27 October 2026 Attribute audit

This historical table records the October decisions. The [December revision](#december-2026-catalog-requirements)
supersedes its creator and publisher rules and extends keyword and identifier handling.

The CSV still marks several rows `n/a (2026)` and contains tentative comments. The approved update
supports the following optional source paths when installations supply them; it does not create domain
Attributes or parse the CSV at runtime. The domain-status column describes the checked-in reference
catalog snapshot, not every RDMO installation.

| CSV field | Source and status | Implementation decision |
| --- | --- | --- |
| Creator name / structured names | `project/dataset/owner/name`, `/given_name`, `/family_name`: absent | Prefer this source family when populated; retain legacy creator fields as fallback. |
| Creator institution | `project/coordination/organization`: present | Custom mapping only. It neither supplies automatic creators nor establishes their affiliations. |
| Creator identifier | CSV leaves `/orcid` and `/ror` children unspecified | Optional `project/dataset/owner/orcid` and `/ror` are plugin conventions. Provider identities in name answers are supported too. |
| Creator affiliation | `project/dataset/owner/organization/name` and `/identifier/value`, `/identifier/type`: absent | Read creator-linked names and explicit scheme/value pairs, including nested collections and intervening non-collection levels. |
| Publisher | `project/dataset/curation/responsible_person/name`: present | Text/provider names only. Existing Horizon Europe responsibility choices do not name entities; they produce a mapping issue. |
| Rights holder | `project/dataset/ipr/rightsholder`: absent | Sole export source and import destination. Do not substitute `project/dataset/ipr/owner/name`, which is used for a yes/no question. |
| GND keyword | `project/research_question/keywords/gnd`: present | Read alongside the established free-text Attribute. The Attribute supplies GND context for bare external IDs. Creatable free text stays free text. |
| Contributor | `project/contributor/person_or_entity`: present | This is a discriminator, not a name. Read sibling `name`, `given_name`, `family_name`, `orcid`, `organization`, `organization/ror` and SMP autocomplete fields. |
| Contributor role | CSV: `dmp/contributor/role`, absent; actual domain: `project/contributor/role`, present | Prefer actual domain semantics. Also accept the literal CSV alias when it shares the contributor's prepared catalog group. Match Option identities or exact canonical RADAR role text, never translated labels or task descriptions. |
| Description type | `project/dataset/description/type`: absent | Deferred, following the explicit CSV instruction not to choose a mapping. |
| Funder identifier/type | `project/funder/name`: present; `/id/type`: absent | Split label and external ID from the same answer; accept an explicit supported scheme. A marker, scheme alone or plain name never becomes an identifier. |
| Other source paths | Title, research field, resource description, licence, language, geolocation, creation methods, method, grant/programme fields | Retain established readers and crosswalks. Language remains optional when supplied by an installation. |
| Ambiguous interpretations | Format as resource type, datatype as source detail, re-used dataset URI without identifier/relation types | Deferred. Preserve the current incomplete-draft diagnostics instead of inventing required classifications. |

The reviewer's correction confirms that `project/dataset/sharing/rights_holder` in the original-plugin
column was an incorrect reference, not a supported legacy Attribute. It is neither read nor written.
If the correct IPR Attribute is not installed, export leaves rights holders unset and import reports
the missing destination without creating an Attribute or migrating existing answers.

For contributors, populated contributor names take priority over partner names.
Both populated families produce a warning. Ambiguous preferred Attribute
identities do not silently enable fallback. Names and identifiers remain associated through full answer
coordinates and catalog ancestry; matching numeric indices alone do not establish a relationship.

Known provider display decorations are removed before export. In particular, ROR's display URL is not
part of the organisation name, and GND identifier links or synonym decorations are not keyword labels.
`external_id` has precedence; its scheme must be established by an explicit field or recognized URI/link
format. Conflicting identifiers are omitted with diagnostics. A provider configured to store only an ID
cannot supply the mandatory entity name; the exporter reports this without looking it up remotely.

REST and XML use the same canonical identities and standard scheme URIs. `Other` becomes `OTHER` only
for REST controlled enums. Free-text affiliation schemes and URIs retain their spelling. RADAR accepts
one affiliation per creator/contributor; additional mapped affiliations remain in canonical metadata,
produce a warning, and are omitted from both outputs after the first.

Mapping issues carry a target, source attribute, and reason, but are never serialized into RADAR
metadata. XML shows mapping issues, missing required fields, and bundled-XSD validation errors
before allowing “Download anyway”. Only XML generation failures block download. The existing direct
export form shows incomplete fields and mapping issues; datasets can still be created as drafts.
Completing missing metadata in RADAR remains necessary before archival or publication.

Creator/contributor type provenance links ROR and ORCID inferences to their final identifier
evidence and person inferences from structured names to the corresponding name answers.
The established source-category default remains explicitly identified as a default without
answer evidence. Successful identifier traces record the final reconciled value once, with
all supporting sources; empty, skipped, and rejected reads remain available as diagnostics.
These tracing changes do not alter XML or REST identity values.

## Import compatibility and verification

RADAR XML import retains its merge behavior and warnings for unsupported fields. Resource types
are not imported into `project/dataset/format`; they produce an unsupported-mapping warning.
Export-only crosswalks are not reversed: a RADAR category can correspond to multiple DFG
subjects. Additional ODC license options are shared with the existing license vocabulary.

The XML parser preserves supported keyword and identifier attributes in canonical metadata. RDMO import
writes rights-holder names to the corrected `project/dataset/ipr/rightsholder` destination, retaining their
dataset and collection indices. Other label/name destinations remain unchanged. Import warns when GND
keyword identity, affiliation identity or rights-holder identity has no destination. Funder-ID import remains unsupported;
it never writes a persistent ID to `project/funder/id`. Publisher import remains unsupported. New export
paths retain the existing answer allocation and merge rules. Full identifier-preserving RDMO import is deferred.

Label-only import warnings also cover vocabulary details supplied without a keyword scheme and
affiliation schemes supplied without an identifier. Region-only import reports omitted coordinates
even when the only supplied coordinate is numeric zero. These presence checks retain partial award
data for draft completion; a funder identifier alone still does not establish a funding reference.

Import destinations retain known-prefix precedence through RDMO's import APIs. Explicit full URIs bypass
fallback. Ambiguous custom-prefix Attribute or Option resolution reports a mapping issue and stages no
Value for that destination. Merge checks and collection/index allocation use the selected Attribute's
answers; another namespace's answers cannot suppress or advance an import. Subject Option deduplication
also follows identity. Reusable field strategies and explicit application profiles now support independent catalog mappings;
TF destination policies remain confined to the TF profile.

Tests import the supplied catalog into an isolated database and load the prototype's values with
their original coordinates and options. They exercise both providers, XML validation/download,
subject and source vocabularies, licenses, nested datasets, funding groups, and snapshot isolation.
The expected prototype output contains two labeled datasets, the first dataset's description,
three source entries (`Survey`, `Trial`, `Trial`), its CC-BY license, and shared keywords, funding,
and the Ancient Cultures subject retained as `Other` with its label.

## Observed draft metadata and gaps

On 2026-10-08 the user reported successful creation and opening of a RADAR dataset and
supplied its [downloaded descriptive XML](../tests/xml/RADAR_DATASET_DESCRIPTIVE_METADATA.xml).
The live RDMO answers included Web scraping, which is absent from the older prototype
project snapshot. A separate regression scenario adds that option to dataset 0 without
changing the original fixture.

The document preserves the expected title, acronym as an additional title, all three
keywords, Ancient Cultures subject label, resource description, four creation methods,
CC-BY licence, and DFG funding name, award number, and programme title. Comparison with
the saved prototype plus the confirmed extra method found no clear loss in those fields.

| Gap in the downloaded document | Mapping or source limitation at observation time |
| --- | --- |
| Identifier and scheme | No populated dataset publication PID in the prototype; no identifier is invented. |
| Creators | The saved data management role is project manager, which does not establish a creator. |
| Publishers | The saved answers contain no qualifying RADAR publisher role. |
| Production year | The saved answers lack a dataset creation date. |
| Resource type | Intentionally unset pending an agreed source; file formats are not resource types. |
| Rights holders | No established rights-holder-name answers in the prototype. |

These are the missing publication fields reported by the plugin's canonical completeness
check. Successful draft creation does not make the downloaded XML complete under the
bundled XSD: it lacks the required identifier and resource-type attribute, among other
publication fields. The tests retain these warnings and allow draft XML download.

Other absent fields include contributors, typed descriptions, language, software,
processing, geolocation, version, publication year, alternate/related identifiers, and
related information. Funding has no award URL or persistent funder identifier here.
The saved project lacks the new identifier and date answers. Its data management role
does not qualify for either creator or publisher. The draft comparison runs offline. The
[contract notes](radar-api-contract.md#observed-authenticated-draft-export) distinguish
the live descriptive-value evidence from the independently specified REST contract.
