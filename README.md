# rdmo-plugins-radar

This repo implements several plugins to connect [RDMO](https://github.com/rdmorganiser/rdmo) with [RADAR](https://www.radar-service.eu/):

* `rdmo_radar.exports.RadarTemplateFrameworkExport`, which lets users download their RDMO datasets as RADAR-XML metadata files,
* `rdmo_radar.exports.RadarTemplateFrameworkExportProvider`, which pushes RDMO datasets to RADAR using a browser OAuth flow,
* `rdmo_radar.exports.RadarTemplateFrameworkCredentialsExportProvider`, which pushes them using local RADAR credentials,
* `rdmo_radar.imports.RadarTemplateFrameworkImport`, which lets users import RADAR-XML metadata files (exported from RADAR) into RDMO.

The direct export can use either an [OAuth 2.0](https://oauth.net/2/) authorization-code flow or RADAR's JSON
token endpoint, depending on the client registered by RADAR support.


Setup
-----

Python 3.12 or newer is required. These instructions use RDMO 2's project export/import interfaces. RDMO 3 frontend integration is deferred.

Install the plugin in your RDMO virtual environment using pip (directly from GitHub):

```bash
pip install git+https://github.com/rdmorganiser/rdmo-plugins-radar
```

Add the plugin package to `INSTALLED_APPS` so Django can discover its templates:

```python
INSTALLED_APPS += ['rdmo_radar']
```

For the `RadarTemplateFrameworkExport`, add the plugin to `PROJECT_EXPORTS` in `config/settings/local.py`:

```python
PROJECT_EXPORTS += [
    ('radar-xml', _('as RADAR XML'), 'rdmo_radar.exports.RadarTemplateFrameworkExport')
]
```

The optional `RADAR_SCHEMA_VERSION` setting selects the RDDM version for both built-in REST providers and
the bundled schema used to validate downloaded XML. Set it in `config/settings/local.py`.

```python
RADAR_SCHEMA_VERSION = '9.3'
```

`'9.3'` is the default and the only supported value in this release. Use a string. Unsupported values raise
a Django configuration error when the built-in export is prepared. RDMO imports accept RADAR XML through
the existing namespace-based parser.

For direct exports an *App* has to be registered with RADAR. Please contact RADAR support for the necessary steps.
Configure the OAuth callback as `redirect_uri`; the credentials provider derives the tenant root URL required by
RADAR from this value:

```python
RADAR_PROVIDER = {
    'authentication_mode': 'oauth',
    'oauth_token_auth_method': 'client_secret_basic',
    'radar_url': 'https://test.radar-service.eu',
    'client_id': '',
    'client_secret': '',
    'redirect_uri': 'https://rdmo.example.com/services/oauth/radar/callback/'
}
```

Optional export previews are configured separately from `RADAR_PROVIDER`:

```python
RADAR_PREVIEW_PAYLOAD = True
RADAR_PREVIEW_SOURCE_ANSWERS = True
RADAR_PREVIEW_MAPPING = True
```

All three settings default to `False` and can be enabled independently. Previews appear automatically for every
dataset when the dataset/workspace form opens, for both credentials and OAuth exports. You do not need to
select a dataset or workspace first. The built-in preview preparation sends no RADAR requests and saves no results.
Custom hooks must follow the [payload preparation contract](#custom-radar-request-payload).
Previews use the existing project-export permissions and do not depend on Django's `DEBUG` setting.

**Preview from current answers** appears above the dataset/workspace selection and export controls. It groups
each dataset's mapping warnings with collapsed JSON request, **RDMO Attributes and answers**, and field-mapping
panels. Warnings remain visible even when previews are disabled. Each answer has a compact bordered row:
the full Attribute URI is at the top left, and the answer appears below using RDMO's `Value.value_and_unit`
formatting for text, units, Options, booleans, dates, and file names. Option URIs and external IDs appear
indented below the answer. External IDs are displayed separately because `value_and_unit` does not include them.
Attribute and Option URIs use RDMO's `code-domain` and `code-options` styles, with the background confined to
the URI text. Coordinate badges appear at the top right only when `RADAR_DEBUG = True`; coordinates in the
field-mapping cards follow the same setting. Hover over a badge to see its native HTML title: `set_prefix`,
`set_index`, or `collection_index`, in that order. Accessible labels include the coordinate name and value.
An empty prefix is shown as `""`.
Rows contain Values available through that dataset's reader scope; shared answers outside it are omitted.
The separate field-mapping panel provides provenance. Providers can override `get_source_values(dataset)`
to customize the returned list of native RDMO Values.

`RADAR_PREVIEW_MAPPING` adds a separate **RADAR Field mapping** panel. It records actual mapping decisions,
the contributing answers with full Attribute and Option URIs and coordinates, and the verified output
location and value. Empty, skipped, and rejected attempts appear in their own top-level details block. Shared
project answers can appear here when they contributed to the mapping. Defaults and fields without
supplied provenance are labelled explicitly; matching text alone is never used to guess a source.
The built-in Template Framework and project mappings supply provenance. Custom mappings can opt in
as described under [mapping provenance](#mapping-provenance).

Each source-answer card lists its recorded RADAR
destinations below the Attribute URI. REST destinations use JSON dot notation with array indices, for
example `descriptiveMetadata.title` or `descriptiveMetadata.creators.creator[0].creatorName`. XML previews
show the actual XML destination paths. An answer contributing to multiple fields lists each destination.
Missing provenance is marked explicitly; source matching uses the individual Value identity, including
collection entries and snapshots, rather than guessing from Attribute paths or matching answer text.
`RADAR_PREVIEW_SOURCE_ANSWERS` enables these inline destinations; `RADAR_PREVIEW_MAPPING` controls only the
separate **RADAR Field mapping** panel.

Source cards also display recorded reasons for skipped, rejected or empty attempts. “No RADAR
output recorded for this answer” means that the trace supplies no emitted destination; it does
not by itself establish whether a mapping is unsupported or disabled. When tracing is unavailable,
the preview continues to say “RADAR field unavailable”.

The same settings apply to `radar-xml`: the payload panel shows the actual generated XML rather than
JSON. When any preview setting is enabled, the XML page lists every dataset, including valid files,
with its own warnings and enabled panels. Without preview settings, valid XML exports download directly
as before. **Download XML** (or **Download anyway** when warnings exist) and `?download=1` produce the
usual XML-only ZIP; previews and provenance are never added to the archive.

Previews are display-only and are not retained in the session. Reload the page after editing answers.
Export prepares a fresh payload, so timestamps and subsequently edited answers can differ. A failed panel
shows an error for its dataset without hiding other previews or preventing selection of another dataset.
Only the explicitly named Export action can submit a dataset; the former Preview button is removed.

For local catalog and mapping development, enable preview-only debug mode in your Django settings:

```python
RADAR_DEBUG = True
RADAR_PREVIEW_PAYLOAD = True
RADAR_PREVIEW_SOURCE_ANSWERS = True
```

`RADAR_DEBUG` defaults to `False` and is independent of Django's `DEBUG`. Both REST providers open the
dataset/workspace form directly, without authenticating or fetching RADAR workspaces. The form shows a
**Local RADAR debug mode** notice and a **Local workspace (debug)** choice. It uses real project answers,
the registered mapping, and existing export permissions. **Export to RADAR** is hidden, and export
submissions are rejected. Cancel remains available, and any preview setting enables automatic previews. The three
preview settings control their panels independently. Debug mode alone does not enable previews.
Custom preparation hooks still run for enabled previews; `RADAR_DEBUG` cannot prevent network calls made
inside them. They must follow the same payload preparation contract.

Use an existing credentials or OAuth registration, or register a project-level provider directly:

```python
PROJECT_EXPORTS += [
    (
        'radar-local',
        _('RADAR (local preview)'),
        'rdmo_radar.exports.RadarProjectCredentialsExportProvider',
    ),
]
```

With a directly registered provider, `RADAR_PROVIDER` can be empty or omitted in this mode. No fake
tokens or export results are created, and the local workspace exists only in the form, never in saved
workspace choices. Pending OAuth callbacks are cleared before any token exchange or request replay.
To resume real exports, disable `RADAR_DEBUG`, configure `RADAR_PROVIDER`, and reopen the export form
to authenticate and fetch actual workspaces.

The authentication modes are:

* `oauth`: use `RadarTemplateFrameworkExportProvider`, the browser authorization-code flow, and `redirect_uri`. This is the default
  for existing installations without an `authentication_mode` setting.
* `credentials`: use `RadarTemplateFrameworkCredentialsExportProvider`. Users enter a local RADAR username and password. RDMO sends
  them directly to the RADAR token endpoint and does not store them. The bearer token stays in the session
  during the export workflow and is removed on success, cancellation, or authentication failure. Metadata,
  permission, and upstream errors preserve the export form and selections. The token request derives
  `https://rdmo.example.com/` from `redirect_uri`.

For OAuth, `oauth_token_auth_method` controls how RDMO authenticates the client at RADAR's token endpoint:

* `client_secret_basic` sends the client ID and secret using HTTP Basic authentication and remains the default when
  the setting is omitted.
* `client_secret_post` sends the client ID, secret, authorization code, grant type, and redirect URI together as
  form-encoded POST data.

Only select `client_secret_post` when it matches the RADAR client registration. Never log either request body.

Select the provider class from the setting when adding it to `PROJECT_EXPORTS`:

```python
radar_provider_class = {
    'oauth': 'rdmo_radar.exports.RadarTemplateFrameworkExportProvider',
    'credentials': 'rdmo_radar.exports.RadarTemplateFrameworkCredentialsExportProvider',
}[RADAR_PROVIDER.get('authentication_mode', 'oauth')]

PROJECT_EXPORTS += [
    ('radar', _('directly to RADAR'), radar_provider_class)
]
```

For the `RadarTemplateFrameworkImport`, add the plugin to `PROJECT_IMPORTS` in `config/settings/local.py`:

```python
PROJECT_IMPORTS += [
    ('radar-xml', _('from RADAR XML'), 'rdmo_radar.imports.RadarTemplateFrameworkImport')
]
```


### Mapping selection

Select a mapping through an explicitly named adapter. Project-level and collection-based mappings can
coexist in one installation:

```python
PROJECT_EXPORTS += [
    ('radar-project-xml', _('as RADAR XML (project)'), 'rdmo_radar.exports.RadarProjectExport'),
    ('radar-tf-xml', _('as RADAR XML (Template Framework)'), 'rdmo_radar.exports.RadarTemplateFrameworkExport'),
]
```

The project mapping exports one record using `Project.title`, including projects without a catalog or
dataset Attributes. It leaves other metadata unset and reports missing required fields. It supplies no
import mapping or local result storage. The Template Framework mapping discovers entered dataset records,
preserves shared metadata and vocabulary mappings, and supports catalog-less flat markers. Empty dataset
collections produce no datasets. Nested records with the same local index have distinct selection keys.

For direct exports, select the corresponding registered class:

| Mapping | OAuth class | Credentials class |
| --- | --- | --- |
| Project | `rdmo_radar.exports.RadarProjectExportProvider` | `rdmo_radar.exports.RadarProjectCredentialsExportProvider` |
| Template Framework | `rdmo_radar.exports.RadarTemplateFrameworkExportProvider` | `rdmo_radar.exports.RadarTemplateFrameworkCredentialsExportProvider` |
| Legacy | `rdmo_radar.exports.RadarLegacyExportProvider` | `rdmo_radar.exports.RadarLegacyCredentialsExportProvider` |

For example:

```python
project_provider_class = {
    'oauth': 'rdmo_radar.exports.RadarProjectExportProvider',
    'credentials': 'rdmo_radar.exports.RadarProjectCredentialsExportProvider',
}[RADAR_PROVIDER.get('authentication_mode', 'oauth')]
PROJECT_EXPORTS += [('radar-project', _('directly to RADAR (project)'), project_provider_class)]
```

`RADAR_PROVIDER` configures authentication; the registered class selects the mapping.
The generic `RadarExport`, `RadarExportProvider`, `RadarCredentialsExportProvider`, and `RadarImport`
classes require an explicit `mapping` on a subclass. Service factories require `profile=`. They have no
implicit TF defaults. Use the named TF classes above for existing TF catalogs, including
`rdmo_radar.imports.RadarTemplateFrameworkImport` for XML imports. The project profile has no importer.

### Legacy mapping showcase

The packaged `rdmo_radar.mappings.legacy.LEGACY_MAPPING` re-expresses the original plugin's
export mapping through the current field strategies and shared XML/REST services. It retains
historical Attribute sources, first/last-answer rules, flat dataset markers, and result destinations.
Use `RadarLegacyExport`, `RadarLegacyExportProvider`, or `RadarLegacyCredentialsExportProvider`
to compare it with the Template Framework mapping. It has no importer.

See the [legacy mapping guide](docs/legacy-mapping.md) for side-by-side definitions, registration,
customization, and the documented corrections to the original implementation.

### Simple custom mapping

For a catalog with ordinary questions and no dataset collections, start with `RadarProjectExport`.
Write one function to read your Attributes and construct RADAR metadata. For this example, the catalog
defines Attributes with the URIs `https://example.org/terms/domain/research/title`,
`https://example.org/terms/domain/research/description`, and
`https://example.org/terms/domain/research/keywords`; its description question
explicitly asks for the dataset abstract, and its keywords question allows multiple text answers.
Save this complete example as `example_rdmo_plugin/exports.py` in an installed Python package:

```python
from dataclasses import replace

from rdmo_radar.exports import RadarProjectExport
from rdmo_radar.mappings.project import PROJECT_MAPPING
from rdmo_radar.metadata.types import Description, MappingResult, RadarMetadata


def read_metadata(context):
    description = context.get_text('https://example.org/terms/domain/research/description')
    return MappingResult(
        RadarMetadata(
            title=context.get_text('https://example.org/terms/domain/research/title') or context.project.title,
            descriptions=[Description(description)] if description else [],
            keywords=context.get_texts('https://example.org/terms/domain/research/keywords'),
        ),
        tuple(context.issues),
    )


class ExampleRadarExport(RadarProjectExport):
    mapping = replace(PROJECT_MAPPING, compute_metadata=read_metadata)
```

Register its dotted class path in your RDMO settings:

```python
from django.utils.translation import gettext_lazy as _

PROJECT_EXPORTS += [
    (
        'example-radar-xml',
        _('as RADAR XML (example-catalog)'),
        'example_rdmo_plugin.exports.ExampleRadarExport',
    ),
]
```

Questions and project Values refer to the same Attribute. For example, a Question with URI
`https://example.org/terms/questions/example-catalog/overview/metadata/title` can reference the Attribute
`https://example.org/terms/domain/research/title`; Values store answers through that Attribute's foreign
key. Another Question or catalog can reuse it. The Question URI identifies the questionnaire element,
while the Attribute URI is the shared domain reference. RDMO generates Attribute paths and URIs from
`key`, `parent`, and `uri_prefix`. Use existing shared Attributes when their meaning matches your field.
An Attribute path does not define a collection: that comes from catalog elements and Value coordinates.

The project exporter supplies one export record, prepared Value access, and the export workflow. You only
replace the metadata function. `Description` defaults to the RADAR `Abstract` type. The mapping uses your
explicitly chosen Attribute; it does not interpret `Project.description` as a dataset abstract. Missing
title answers fall back to `Project.title`. Incomplete metadata still produces warnings, and
`tuple(context.issues)` carries access diagnostics into the existing export presentation.

Full Attribute URIs are portable references between catalog exports and installations. Database IDs
identify installed Attribute objects. The convenience methods also accept an unambiguous path, so
`context.get_text('research/title')` remains shorthand for the example's full URI when no other prepared
Attribute shares that path. Their existing `path=` keyword is retained for compatibility with mappings.

The convenience methods accept a full Attribute URI, an unambiguous path, or an Attribute ID/model:

| Method | Use |
| --- | --- |
| `context.get_text(attribute)` | Read one text answer, or `None` when absent or conflicting. |
| `context.get_texts(attribute)` | Read distinct, nonempty text answers as a list. |
| `context.get_option(attribute, options)` | Translate a controlled answer using an explicit Option mapping. |
| `context.get_values(attribute)` | Read the underlying scoped RDMO Values when needed. |

For example, `context.get_option('research/language', {'https://example.org/options/language/en': 'eng'})`
uses a complete Option URI. If Attribute paths collide across namespaces, use the full Attribute URI;
ambiguous path access reports a mapping issue instead of combining answers.

The same metadata function can serve a direct export. Add this class to the example module:

```python
from rdmo_radar.exports import RadarProjectExportProvider


class ExampleRadarDirectExport(RadarProjectExportProvider):
    mapping = ExampleRadarExport.mapping
```

Register `example_rdmo_plugin.exports.ExampleRadarDirectExport` for OAuth exports. For credentials authentication,
use `RadarProjectCredentialsExportProvider` as the base class instead. Both use the same metadata function
and REST serializer; authentication remains configured through `RADAR_PROVIDER`. The project profile
supplies no local result storage or import mapping.

This preserves the original exporter's straightforward mapping style. It does not restore its specific
Template Framework field mappings: the named TF registrations use that profile. More advanced catalogs
can customize discovery, scoping, imports, and persistence through the existing
[profile contracts and factory overrides](docs/architecture.md#mapping-profiles-and-datasets).

### Typed metadata and Template Framework overrides

The December 2026 TF export selects project creators and publishers by responsibility.
Dataset owner, creator and curation answers no longer supply these fields by default.
Creator imports still write dataset creator answers, so re-export requires matching
project roles or a custom reader. Partner fallback for contributors is unchanged.
Rights-holder export and import use only `project/dataset/ipr/rightsholder`.
See [TF catalog requirements](docs/metadata-mapping.md#december-2026-catalog-requirements)
for the role Options, creation periods, keyword sources and additional identifiers.

Dataset language answers can contain names such as `Deutsch`, `English` or `Dänisch`, two-/three-letter
codes, or supported controlled Options. The initial 12-language selection and aliases are listed in the
[language mapping](docs/metadata-mapping.md#dataset-language). Exports normalize these inputs to RADAR's
controlled codes, for example `Deutsch` → XML `deu` / REST `DEU`. Unknown or conflicting answers produce
a mapping warning rather than choosing a language automatically.

GND keyword and ORCID/ROR entity identities are exported alongside clean labels in both REST and XML.
Free-text keyword strings remain supported. Custom mappings can also supply
`Keyword('Term', keyword_scheme='GND', value_uri='https://d-nb.info/gnd/4079154-3')`,
`Identifier(value, identifier_type, scheme_uri=...)` and
`Affiliation(name, identifier, identifier_scheme, scheme_uri=...)` from `rdmo_radar.metadata.types`.
Standard ORCID/ROR and GND keyword scheme URIs are supplied when omitted. Wikidata and terminology-service keywords retain available term URIs under the `Other` scheme.

All fields use the same configuration pattern. A `FieldMapping` holds independent reader and writer
callbacks keyed by canonical `RadarMetadata` field names. A reader receives `(context, *, target)`; a
writer receives `(context, value, *, target)`. Profiles supply Attributes, scopes, Option crosswalks,
grouping and import destinations. Reusable getters contain no TF Attribute defaults.

For example, replace publishers and language while retaining the other TF readers:

```python
from dataclasses import replace
from functools import partial

from rdmo_radar.exports import RadarTemplateFrameworkExport
from rdmo_radar.mappings.template_framework import TEMPLATE_FRAMEWORK_MAPPING
from rdmo_radar.mappings.template_framework.fields import TF_FIELDS
from rdmo_radar.metadata.builder import compute_metadata
from rdmo_radar.metadata.fields import Source, read_language, read_names

fields = replace(TF_FIELDS, readers={
    **TF_FIELDS.readers,
    'publishers': partial(
        read_names, source=Source('https://example.org/domain/research/publisher'),
    ),
    'language': partial(
        read_language, source=Source('https://example.org/domain/research/language'),
        option_map={'https://example.org/options/languages/de': 'deu'},
    ),
})


class LocalRadarExport(RadarTemplateFrameworkExport):
    mapping = replace(
        TEMPLATE_FRAMEWORK_MAPPING,
        compute_metadata=partial(compute_metadata, fields=fields),
    )
```

An absent or unsupported answer at the chosen source does not fall back to a TF Attribute.
`Source(..., scope='project')` explicitly selects shared project answers. For example, an installation
that deliberately treats coordination organisations as creators can bind `read_names` to
`Source('project/coordination/organization', scope='project')`. This does not establish affiliations
between those organisations and individual owners.

For grouped people and funding, use `PersonSources`, `AffiliationSources`, `IdentifierSource`,
`FundingSources`, and `GroupSpec` from `rdmo_radar.metadata.fields`. Selectors can be full Attribute
URIs, IDs, model instances, or unambiguous paths. Normalization functions are independent of Attribute
selection; getters accept normalizer callables where interpretation needs customization. A custom
Python function can replace any reader or writer.

To enable the optional data-management contributors and a confirmed resource-type source,
use the same profile registration pattern above with these readers:

```python
from rdmo_radar.mappings.template_framework.fields import read_contributors
from rdmo_radar.mappings.template_framework.vocabulary import XMLVocabulary
from rdmo_radar.metadata.fields import read_resource

fields = replace(TF_FIELDS, readers={
    **TF_FIELDS.readers,
    'resource': partial(
        read_resource,
        source=Source('project/dataset/description'),
        type_source=Source('https://example.org/domain/research/resource-kind'),
        option_map=XMLVocabulary.resource_type_general_options,
    ),
    'contributors': partial(read_contributors, include_data_management=True),
})
```

Replace the example type URI with an installed Attribute and configure its Option identities
in `option_map` when needed; exact canonical RADAR text is also accepted. The built-in
`RESOURCE_TYPE_PATH` remains `None` until a suitable TF Attribute is confirmed. Data-management
contributors are disabled by default; enabling them includes project staff on every exported
dataset, with one entry per selected role. Data steward, missing and unknown roles use Other
with a warning. See [mapping details](docs/metadata-mapping.md#optional-resource-classification-and-data-management-contributors)
for identity handling, role crosswalks and deduplication. These options do not add catalogue
Attributes, rewrite answers or change import destinations.

Export and import mappings are independent. Changing `fields.readers` does not change import destinations.
Import writers use explicit `Destination(attribute, Coordinates(...))` objects and their own canonical-to-Option
crosswalks. The TF profile continues to own its conservative merge and allocation rules. Unconfigured export
fields retain canonical defaults; populated import fields without writers produce warnings.

The [standalone custom profile](examples/custom_mapping.py) demonstrates discovery, nested groups, export,
import staging, result storage, and all four adapter registrations without TF configuration. Copy it into
your own plugin, configure its URIs and crosswalks, and register its classes through `PROJECT_EXPORTS` or
`PROJECT_IMPORTS`. Its limited example maps title, language, and creators; add callbacks for other fields.
See the [architecture contracts](docs/architecture.md#service-and-mapping-contracts) for the public interfaces.

This prototype changes the previous component-hook API: replace `dataset=`, `creators=`, `funding=` and
`language_path=` overrides with per-field callbacks. Replace generic class registrations with named TF/project
classes or explicitly configured subclasses. No catalog, database, or answer migration is needed.
All readers run on prepared answers without network requests or persistent changes because previews and
exports share them. Import writers stage unsaved Values for RDMO's preview/apply workflow.

### Custom RADAR request payload

`get_datasets()` returns the datasets to export as `ExportDataset` objects. Each describes which RDMO
answers will become one RADAR dataset: the project mapping exports the whole project as one dataset,
while the Template Framework mapping exports one dataset per dataset collection entry. Its `key` and
`label` supply the export form choices, and its `scope` identifies the source answers. RDMO provides the
Project, Values, and collection coordinates; `ExportDataset` belongs to this plugin. `get_payload(dataset)`
then builds the REST request for the selected dataset.

For direct REST exports, override `get_payload(dataset)` to define the complete request body.
You can keep the project-level dataset and export workflow without writing a metadata mapping.

`get_payload()` must be a side-effect-free preparation method. Previews may call it repeatedly for every
dataset whenever the form opens, including in `RADAR_DEBUG`; export submission prepares the selected
dataset's payload again. The hook must not make external requests, create files, or change persistent state.
Remote dataset creation belongs exclusively to the provider's submission workflow. Operation-local
provenance recording remains supported, and timestamps may differ between calls.

Save this example as `example_rdmo_plugin/exports.py`:

```python
import time

from rdmo_radar.exports import RadarProjectExportProvider
from rdmo_radar.schema import get_configured_radar_schema_version


class ExampleRadarExportProvider(RadarProjectExportProvider):
    def get_payload(self, dataset):
        context = self.get_context(dataset)
        timestamp = int(time.time() * 1000)
        return {
            'technicalMetadata': {
                'retentionPeriod': 10,
                'archiveDate': timestamp,
                'publishDate': timestamp,
                'responsibleEmail': self.request.user.email,
                'schema': {'key': 'RDDM', 'version': get_configured_radar_schema_version()},
            },
            'descriptiveMetadata': {
                'title': (
                    context.get_text('https://example.org/terms/domain/research/title')
                    or self.project.title
                ),
                'keywords': {
                    'keyword': [
                        {'value': keyword}
                        for keyword in context.get_texts('https://example.org/terms/domain/research/keywords')
                    ],
                },
            },
        }
```

Register the provider in your RDMO settings:

```python
from django.utils.translation import gettext_lazy as _

PROJECT_EXPORTS += [
    (
        'example-radar-direct',
        _('directly to RADAR (example-catalog)'),
        'example_rdmo_plugin.exports.ExampleRadarExportProvider',
    ),
]
```

For credentials authentication, use `RadarProjectCredentialsExportProvider` as the base class instead.
Both providers inherit authentication, workspace selection, session handling, and confirmed-result
handling; configure authentication through `RADAR_PROVIDER`. The project profile supplies one dataset
and intentionally disables local result storage. Advanced profiles can customize discovery and storage
independently of this payload hook.

`get_context(dataset)` returns a `ProjectReadContext`, which provides safe Attribute access to prepared
project Values within the selected profile's scope. When any preview setting is enabled, form display calls
the payload hook for every dataset. Source-answer previews use it to identify the actual output destinations.
OAuth saves the prepared request and replays it after authorization without calling the hook again.
Canceling clears the pending request. Dataset creation requires a complete saved export context, and a
confirmed RADAR ID remains available even if its local destination can no longer be recovered.

The returned dictionary goes directly to the REST transport. Supply the complete body, including
`technicalMetadata` and `descriptiveMetadata`; the plugin checks only that it is a JSON-serializable
dictionary. Preparation errors are shown before submission. Field mapping and technical defaults are
supplied by the default hook, when called, rather than after your override returns. To retain its defaults
and change a field, use this alternative implementation:

```python
def get_payload(self, dataset):
    context = self.get_context(dataset)
    payload = super().get_payload(dataset)
    payload['descriptiveMetadata']['title'] = (
        context.get_text('https://example.org/terms/domain/research/title')
        or self.project.title
    )
    return payload
```

Profile-derived mapping warnings are automatically disabled when `get_payload()` is overridden, so
the form does not report missing fields from a mapping you bypassed. Set `show_mapping_warnings = True`
on your subclass when those warnings still describe your payload, or `False` to disable them explicitly.
The default `None` selects this automatic behavior. You can also override `get_mapping_warnings()` to
provide your own diagnostics. Each warning dictionary includes `dataset_key` matching the dataset's `key`,
alongside `title`, `missing`, and `issues`, so warnings attach correctly even when dataset titles repeat.
Mapping warnings do not call payload hooks; automatic payload previews call and validate the same hook
used by export. With all preview settings disabled, ordinary form display does not call it.
Custom payloads do not inherit canonical completeness checks, and diagnostics from custom context reads
are available through `context.issues` for your own warning implementation.

This hook serves direct REST exports. Use a `RadarMetadata` mapping when the same interpretation should
also support XML export.

### Mapping provenance

Custom canonical mappings can record their decisions with the optional `target=` argument. The target
uses the corresponding `RadarMetadata` field name, with zero-based list indices. For example:

```python
def read_metadata(context):
    return MappingResult(
        RadarMetadata(
            title=context.get_text('https://example.org/terms/domain/research/title', target='title'),
            keywords=context.get_texts('https://example.org/terms/domain/research/keywords', target='keywords'),
        ),
        tuple(context.issues),
    )
```

Use the same `replace(PROJECT_MAPPING, compute_metadata=read_metadata)` registration shown above.
The prepared context records normalization, Option vocabulary conversion, duplicates, conflicts, and
missing answers only when mapping preview collection is enabled. `get_texts(..., target='keywords')`
records `keywords[0]`, `keywords[1]`, and so on. `get_option(..., target='language')` and
`get_identifier(..., target='creators[0].identifiers[0].value')` work the same way. For composed values
or explicit defaults, use `context.record_mapping(target, sources=(value,), value=result,
outcome='defaulted', reason='...')`; `value` in `sources` is a native RDMO Value. Labelled literals use
`MappingSource('Project.title', context.project.title)`. The factory attaches recorded attempts to
`MappingResult`; authors do not need to wrap the result differently.

Serializers bind canonical fields to JSON pointers or XML element/attribute paths and check them against
the actual generated output. A replaced or omitted value is shown as skipped. Fields without supplied
provenance are shown as untraced. An uninstrumented custom mapping or custom serializer reports
provenance as unavailable; it still exports normally. Existing mapping functions need no changes unless
their authors want to provide field provenance.

Automatic output coverage tracks scalar JSON leaves, including `null`. Empty objects (`{}`) and arrays
(`[]`) receive no automatic provenance rows; they remain visible in the raw payload preview.

A custom `get_payload()` override also reports provenance as unavailable by default, including overrides
that call `super()`. To supply it, override the optional companion hook explicitly. This complete provider
example records the exact Value used while preparing its payload:

```python
from rdmo_radar.exports import RadarProjectExportProvider
from rdmo_radar.metadata.types import MappingAttempt, MappingSource


class ExampleRadarExportProvider(RadarProjectExportProvider):
    def get_payload(self, dataset):
        context = self.get_context(dataset)
        attribute = 'https://example.org/terms/domain/research/title'
        answer = next((value for value in context.get_values(attribute)
                       if value.text and value.text.strip() and not value.option), None)
        title = answer.text.strip() if answer is not None else self.project.title
        sources = (MappingSource(attribute, answer),) if answer is not None else (
            MappingSource('Project.title', title),
        )
        payload = {
            'technicalMetadata': {'responsibleEmail': self.request.user.email},
            'descriptiveMetadata': {'title': title},
        }
        self._example_provenance = (MappingAttempt(
            field='title', sources=sources, value=title,
            outcome='mapped' if answer is not None else 'defaulted',
            reason='First nonempty text answer' if answer is not None else 'Project title fallback',
            output_path='/descriptiveMetadata/title', output_value=title,
        ),)
        return payload

    def get_payload_provenance(self, dataset, payload):
        return self._example_provenance
```

The companion hook returns `tuple[MappingAttempt, ...] | None`; it is called immediately after preparing
that dataset's payload, only for the mapping preview. Successful rows must identify their actual JSON
pointer and value. Invalid records show a panel error without changing the payload or blocking export;
uncovered output fields are marked untraced. Provenance is kept only for the current operation and is
never inserted into RADAR XML/JSON, saved in the OAuth session, or persisted to the project.


Usage
-----

The plugins appear as export/import options on the RDMO project overview.

The export provider fetches the available RADAR workspaces, and then lets the user choose
which dataset should be created in which workspace. The plugin creates a PENDING RADAR dataset using
`RADAR_SCHEMA_VERSION`.
Incomplete descriptive metadata is accepted at this stage and can be completed in the RADAR interface before the
dataset is archived or published. The actual data can also be uploaded through the RADAR interface.

The downloadable RADAR XML export validates each file against the bundled XSD for `RADAR_SCHEMA_VERSION`.
Valid exports download immediately. If required metadata is missing or the XML violates the schema,
RDMO shows the warnings per file and lets the user download the ZIP anyway for testing with RADAR. Only errors that
prevent XML generation block the download.

The exporter supports the DMP4NFDI 2.0.0 catalog and the 2026 Template Framework mapping, including
dataset collection labels, nested answers, DFG subject areas, creation methods, licenses, and
funding. An explicit dataset title takes precedence over its collection label. Mapping warnings
identify answers that need completion in RADAR. See [the mapping documentation](docs/metadata-mapping.md)
for supported fields and deferred decisions.

File/media formats do not determine RADAR resource type. Unless an explicit type source is configured,
users complete it in RADAR. RADAR XML import leaves the file-format field untouched when importing resource types.

Direct exports use an independent REST adapter, audited against populated public RADAR API responses.
See [the REST contract references](docs/radar-api-contract.md). The credentials provider uses a small HTTP
client with `RADAR_PROVIDER['request_timeout']` (default: 30 seconds) on each request. Metadata rejection
and missing workspace permissions are reported without requesting another login. Creation is never retried
automatically; if the outcome is uncertain, check RADAR for an existing draft before retrying.

OAuth continues to use RDMO's `OauthProviderMixin`. Its current transport does not expose timeout or
request-injection hooks and logs some upstream response bodies itself. Improving those hooks and logs,
and adding catalog-aware value scopes to RDMO core, are separate upstream follow-ups. Plugin-owned
error handlers log only HTTP status. The client uses standard Requests exceptions; adapters show translated
messages based on status and workflow. For a dataset export rejected with HTTP 422, RADAR's
`Validation exception:` message is shown as plain text, for example when a dataset name already exists.
Other exception text and raw response bodies are not displayed.

| HTTP status | User-facing behavior |
| --- | --- |
| 400 | Explain an invalid request; dataset exports show the metadata warning. |
| 401 | Request a new login with credentials; RDMO's OAuth mixin starts reauthorization. |
| 403 | Explain missing permissions or workspace access. |
| 404 | Explain that the resource or API endpoint was not found and suggest reloading the export page. |
| 422 | Show the dataset validation detail when available, otherwise the metadata warning. |
| 5xx | Explain a server error; dataset exports also advise checking for an existing draft before retrying. |

OAuth token-exchange failures retain the authorization error message. Other HTTP failures and malformed
responses retain a generic message. Failed dataset creation is never automatically retried, except for
RDMO's existing OAuth reauthorization behavior on 401.

The registered adapters assemble the services through small factories. XML export handles current projects
and snapshots; direct export separates payload preparation, the remote request, and confirmed-result storage.
OAuth callbacks use the registered mapping's persistence hook and captured dataset scope without preparing
project answers again. Both direct providers build
the dataset link from the RADAR instance used for creation. If creation succeeds but local storage fails, RDMO
shows the confirmed dataset link so users can inspect it before attempting another export.
When a profile omits storage, confirmed creation succeeds without writing RDMO Values.

Import retains RDMO's preview and checked-value save workflow; the mapping service stages unsaved Values.
`ProjectWriteContext` resolves Attributes and Options through RDMO's import API, merges existing answers,
and collects diagnostics while staging Values. `ProjectReadContext` provides scoped access to prepared
project Values for export mappings.
Template Framework imports resolve short Attribute and Option paths using the official default
`https://rdmorganiser.github.io/terms/` and RDMO's model URI builders. Full URIs resolve exactly. When an
official URI is absent, a unique installed-path match can supply a custom namespace; ambiguous matches
are reported without staging. This plugin default is independent of Django's `DEFAULT_URI_PREFIX` setting.
See [the architecture documentation](docs/architecture.md) for service customization and verification.

For diagnostics, RADAR administrators can use the API endpoints
`GET /radar/api/datasets/{id}/metadata/validate` and `GET /radar/api/schemas/{contractId}/RDDM/{version}`. The plugin does
not call either endpoint during a normal direct export because newly created drafts are intentionally allowed to be
incomplete.


OAuth troubleshooting
---------------------

If RADAR support identifies an `invalid_client` token-exchange failure after browser login, verify with them
that the client is enabled for the authorization-code endpoints below `/radar-backend/oauth/`, that the token
endpoint expects HTTP Basic client authentication, and that the configured secret belongs to that OAuth client.
Successful use of the separate `/radar/api/tokens` endpoint does not by itself confirm the OAuth registration.

RADAR must register the complete callback URL for every tenant, including the callback path and trailing slash:

```text
https://rdmo.example.com/services/oauth/radar/callback/
```

The callback must use the same scheme, hostname, and port as the RDMO instance where the export starts.
For a localhost debug server, configure a localhost callback and have RADAR register it, or start the export
on the deployment named in the configured callback. The plugin checks the callback origin before OAuth
authorization and shows a configuration error if it differs. Behind a reverse proxy, Django must see the
public request scheme and host for this check to succeed.

OAuth state and the pending export belong to the initiating browser session. A callback sent to another
deployment, or opened after the session expires, cannot resume that export. RDMO core's callback view
currently returns HTTP 500 when no provider has OAuth state in the session, before the plugin's callback
handler runs. Handling such incoming callbacks gracefully requires an upstream RDMO change; the plugin's
origin check prevents the localhost-to-staging redirect from being started.

Do not replace this callback with the tenant root URL. The callback view validates the OAuth state, exchanges the
authorization code, and resumes the pending export. When checking a deployed secret, compare its length and a
fingerprint rather than writing the secret itself to logs or command output.

## Acknowledgements

This plugin has been further developed during the Integration Phase of the [DMP4NFDI](https://dmp.services.base4nfdi.de/) project as
an Incubator in collaboration with the Research Data Repository ([RADAR](https://radar.products.fiz-karlsruhe.de/en))
for the RDMO clients of the [NFDI4Culture](https://nfdi4culture.de/) and [NFDI4Chem](https://nfdi4chem.de/) consortia.

DMP4NFDI is a Basic Service of [Base4NFDI](https://base4nfdi.de/), funded by the German Research Foundation (DFG) under project [521453681](https://gepris.dfg.de/gepris/projekt/521453681).
That project is part of the German National Research Data Infrastructure ([NFDI](https://www.nfdi.de/?lang=en)).
