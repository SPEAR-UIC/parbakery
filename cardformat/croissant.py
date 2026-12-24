"""parbake_v2/cardformat/croissant.py - Croissant 1.1 JSON-LD cards

The only module that knows Croissant's terms; it implements the plugin contract
in cardformat/__init__.py.

Authors: Melanie Cornelius
"""

import importlib.metadata
import json

from rdflib.plugins.shared.jsonld.context import Context

import cards
from cardformat import model

ID = "croissant"
NAME = "parbake_v2 Croissant 1.1 checks"
VERSION = "2.0.0b3"
EXTENSION = ".json"
CROISSANT = "http://mlcommons.org/croissant/"
CROISSANT_1_1 = f"{CROISSANT}1.1"
# Not a real version: a draft must fail validation.
PARBAKED_CONFORMS_TO = f"{CROISSANT}PARBAKED-DO-NOT-SUBMIT"
CRITERIA_PREFIX = f"{cards.FDC_BASE}#criteria-"
TYPES = {"sc:Text": "text", "sc:Integer": "integer", "sc:Float": "float",
         "sc:Boolean": "boolean", "sc:Date": "date", "sc:DateTime": "datetime"}
DATA_TYPES = {value: key for key, value in TYPES.items()}
TABLE_TYPE = "sc:Enumeration"
# The two fields of every decoding table this plugin writes.
TABLE_FIELDS = (("code", "The code as it appears in the data."), ("meaning", "What the code means."))
AGENT_KINDS = {"sc:Organization": "organization", "sc:Person": "person"}
AGENT_TYPES = {value: key for key, value in AGENT_KINDS.items()}
CARDINALITY = "http://www.wikidata.org/entity/Q4049983"
# How Croissant 1.1 types each descriptive statistic, by its name.
STATISTIC_TYPES = {"count": {"dataType": CARDINALITY}, "empty": {"dataType": CARDINALITY},
                   "distinct": {"dataType": CARDINALITY},
                   "min": {"equivalentProperty": "sc:minValue"}, "earliest": {"equivalentProperty": "sc:minValue"},
                   "max": {"equivalentProperty": "sc:maxValue"}, "latest": {"equivalentProperty": "sc:maxValue"}}
FILE_TYPES = ("cr:FileObject", "cr:FileSet")
# The spec's Required table, and distribution (Modified and Added Properties).
REQUIRED = ("name", "description", "license", "creator", "datePublished", "distribution")
# Also required by the spec, but only a published card has one.
PUBLICATION_REQUIRED = ("url",)
NO_SOURCE = "does not define `source` or `value`"
NO_SOURCE_NOTE = "fields name no source: a collection card describes no file"

CARD_KEYS = frozenset({
    "@context", "@type", "conformsTo", "name", "description", "url", "identifier",
    "creator", "publisher", "sourceOrganization", "license", "citeAs", "keywords", "inLanguage",
    "fdc:accessMethod", "isLiveDataset", "fdc:audience", "temporalCoverage",
    "funding", "fdc:ostiProductType", "fdc:reportNumber", "fdc:contact", "fdc:accessProcedure",
    "fdc:citingDerivedWork", "rai:dataLimitations", "rai:dataUseCases",
    "rai:personalSensitiveInformation", "fdc:recommendedImprovements",
    "dateCreated", "datePublished", "dateModified", "version", "sdVersion",
    "fdc:changeLog", "fdc:generatedBy", "distribution", "recordSet", "isPartOf",
    "fdc:card", "fdc:aidrinRoles", "fdc:readinessGuidance", "fdc:readiness",
    "fdc:identifierCheck", "fdc:mismatch", "fdc:collectionCard", "fdc:collectionSignOff",
    "fdc:signOff", "fdc:validation",
    # Draft only; VAL-04 fails a card that still has them.
    "fdc:draft", "fdc:scan", "fdc:suggestions",
})
FIELD_KEYS = frozenset({
    "@type", "@id", "name", "description", "dataType", "references", "source", "annotation",
    "fdc:unit", "fdc:timeFormat", "fdc:codeDocumentation", "fdc:sentinels", "fdc:constantOrEmpty", "fdc:quirks",
    "fdc:recommendedImprovements", "fdc:join", "fdc:anonymization", "fdc:descriptionStatus",
})
RECORD_SET_KEYS = frozenset({"@type", "@id", "name", "description", "dataType", "key", "field", "data"})
FILE_KEYS = frozenset({"@type", "@id", "name", "contentUrl", "encodingFormat", "contentSize",
                       "sha256", "includes", "fdc:compression"})


# Every term the cards use, so each expands (CORE-01).
CONTEXT = {
    "@language": "en",
    "@vocab": "https://schema.org/",
    "citeAs": "cr:citeAs",
    "column": "cr:column",
    "conformsTo": "dct:conformsTo",
    "cr": "http://mlcommons.org/croissant/",
    "data": {"@id": "cr:data", "@type": "@json"},
    "dataBiases": "rai:dataBiases",
    "dataCollectionType": "rai:dataCollectionType",
    "dataSocialImpact": "rai:dataSocialImpact",
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "dct": "http://purl.org/dc/terms/",
    "equivalentProperty": "cr:equivalentProperty",
    "examples": {"@id": "cr:examples", "@type": "@json"},
    "extract": "cr:extract",
    "fdc": f"{cards.FDC_BASE}#",
    "field": "cr:field",
    "fileObject": "cr:fileObject",
    "fileProperty": "cr:fileProperty",
    "fileSet": "cr:fileSet",
    "format": "cr:format",
    "hasSyntheticData": "rai:hasSyntheticData",
    "includes": "cr:includes",
    "isLiveDataset": "cr:isLiveDataset",
    "jsonPath": "cr:jsonPath",
    "key": "cr:key",
    "md5": "cr:md5",
    "parentField": "cr:parentField",
    "path": "cr:path",
    "rai": "http://mlcommons.org/croissant/RAI/",
    "recordSet": "cr:recordSet",
    "references": "cr:references",
    "regex": "cr:regex",
    "repeated": "cr:repeated",
    "replace": "cr:replace",
    "samplingRate": "cr:samplingRate",
    "sc": "https://schema.org/",
    "separator": "cr:separator",
    "source": "cr:source",
    "subField": "cr:subField",
    "transform": "cr:transform",
    "value": {"@id": "sc:value", "@type": "@json"},
}


def obj(value):
    """Return value if it is a dict, else {}."""
    return value if isinstance(value, dict) else {}


def seq(value):
    """Return value as a list: [] for None, [value] for a single item."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def ref(value):
    """Return the @id of a {"@id": ...} node, or None."""
    return obj(value).get("@id")


def unknown(node, known, where):
    """Return 'where.key' for each key of node not in known."""
    return [f"{where}.{key}" for key in obj(node) if key not in known]


def claims(text):
    """Return whether text is a Croissant JSON-LD card."""
    try:
        document = json.loads(text)
    except ValueError:
        return False
    if not isinstance(document, dict):
        return False
    return obj(document.get("@context")).get("cr") == CROISSANT


def strings(node, found):
    """Append every string value below node, skipping @context, to found."""
    if isinstance(node, str):
        found.append(node)
    elif isinstance(node, list):
        for each in node:
            strings(each, found)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key != "@context":
                strings(value, found)
    return found


def keys_of(node, found):
    """Add every key below node to found, skipping @context and inline data."""
    if isinstance(node, list):
        for each in node:
            keys_of(each, found)
    elif isinstance(node, dict):
        for key, value in node.items():
            found.add(key)
            if key not in ("@context", "data", "value"):
                keys_of(value, found)
    return found


def expands(context, key):
    """Return whether key expands to an absolute http(s) IRI."""
    return str(context.expand(key) or "").startswith(("http://", "https://"))


def loads_another(context):
    """Return whether an inline context names another context for rdflib to load."""
    for key, value in context.items():
        if key in ("@import", "@context"):
            return True
        if isinstance(value, dict) and ("@import" in value or "@context" in value):
            return True
    return False


def undefined_terms(document):
    """Return the keys that do not expand to an absolute http(s) IRI (CORE-01)."""
    # rdflib opens files and fetches URLs for any context that is not inline and self-contained.
    context = document.get("@context")
    if not isinstance(context, dict) or loads_another(context):
        return ["@context"]
    try:
        context = Context(context)
    except (AttributeError, TypeError, ValueError, OSError):
        return ["@context"]
    return sorted(key for key in keys_of(document, set())
                  if not key.startswith("@") and not expands(context, key))


def read_format(document, card):
    """Fill what conformsTo, @type and the vocabularies say (CORE-01 to CORE-03, RAI-07)."""
    for uri in seq(document.get("conformsTo")):
        if uri == PARBAKED_CONFORMS_TO:
            card.draft_format = True
        elif isinstance(uri, str) and uri.startswith(CRITERIA_PREFIX):
            card.criteria_version = uri[len(CRITERIA_PREFIX):]
        elif isinstance(uri, str) and uri.startswith(CROISSANT):
            card.format, card.format_release = "Croissant", uri[len(CROISSANT):]
    card.declares_dataset = "sc:Dataset" in seq(document.get("@type"))
    card.undefined_terms = undefined_terms(document)
    if any(key.startswith("rai:") for key in document):
        card.responsible_ai_vocabulary = obj(document.get("@context")).get("rai")
    card.texts = strings(document, [])


def agent(value):
    """Return a creator or publisher: a name alone, or an Organization or Person."""
    if isinstance(value, str):
        return model.Agent(name=value)
    return model.Agent(name=obj(value).get("name"), identifier=obj(value).get("identifier"),
                       kind=AGENT_KINDS.get(obj(value).get("@type")))


def program(value):
    """Return a program entry."""
    return model.Program(name=obj(value).get("name"), version=obj(value).get("version"))


def file_entry(node, card):
    """Add one distribution entry to card as a FileSet or FileObject."""
    node = obj(node)
    card.unread += unknown(node, FILE_KEYS, f"distribution.{node.get('@id')}")
    if node.get("@type") == "cr:FileSet":
        card.file_sets.append(model.FileSet(
            id=node.get("@id"), name=node.get("name"), media_type=node.get("encodingFormat"),
            compression=node.get("fdc:compression"), pattern=node.get("includes")))
        return
    card.files.append(model.FileObject(
        id=node.get("@id"), name=node.get("name"), url=node.get("contentUrl"),
        media_type=node.get("encodingFormat"), compression=node.get("fdc:compression"),
        size=node.get("contentSize"), sha256=node.get("sha256")))


def time_format(value):
    """Return a field's time format, or None."""
    if not isinstance(value, dict):
        return None
    return model.TimeFormat(format=value.get("format"), timezone=value.get("timezone"),
                            resolution=value.get("resolution"),
                            interval_seconds=value.get("intervalSeconds"))


def anonymization(value):
    """Return a field's anonymization block, or None."""
    if value is None:
        return None
    return model.Anonymization(status=obj(value).get("status"), method=obj(value).get("method"))


def references(value):
    """Return the @ids a field references, in Croissant's {"field": {"@id"}} form or bare."""
    found = []
    for each in seq(value):
        target = ref(obj(each).get("field")) or ref(each)
        if target:
            found.append(target)
    return found


def field_entry(node, card, where):
    """Return one field."""
    node = obj(node)
    card.unread += unknown(node, FIELD_KEYS, f"{where}.{node.get('name')}")
    source = obj(node.get("source"))
    return model.Field(
        id=node.get("@id"), name=node.get("name"), description=node.get("description"),
        description_status=node.get("fdc:descriptionStatus"),
        type=TYPES.get(node.get("dataType")), unit=node.get("fdc:unit"),
        time_format=time_format(node.get("fdc:timeFormat")),
        references=references(node.get("references")), code_documentation=node.get("fdc:codeDocumentation"),
        sentinels=[model.Sentinel(value=obj(each).get("value"), meaning=obj(each).get("meaning"))
                   for each in seq(node.get("fdc:sentinels"))],
        constant_or_empty=node.get("fdc:constantOrEmpty"), quirks=node.get("fdc:quirks"),
        improvements=node.get("fdc:recommendedImprovements"), join=node.get("fdc:join"),
        anonymization=anonymization(node.get("fdc:anonymization")),
        source_file=ref(source.get("fileObject")) or ref(source.get("fileSet")),
        source_column=obj(source.get("extract")).get("column"),
        statistics={obj(each).get("name"): obj(each).get("value") for each in seq(node.get("annotation"))})


def record_set_entry(node, card):
    """Add one record set to card: a decoding table, or a set of records."""
    node = obj(node)
    where = f"recordSet.{node.get('@id')}"
    card.unread += unknown(node, RECORD_SET_KEYS, where)
    fields = seq(node.get("field"))
    if node.get("dataType") == TABLE_TYPE:
        table_id = node.get("@id")
        card.tables.append(model.DecodingTable(
            id=table_id, name=node.get("name"), description=node.get("description"),
            key=ref(node.get("key")), field_ids=[obj(each).get("@id") for each in fields],
            codes={obj(row).get(f"{table_id}/code"): obj(row).get(f"{table_id}/meaning")
                   for row in seq(node.get("data"))}))
        return
    card.record_sets.append(model.RecordSet(
        id=node.get("@id"), name=node.get("name"), description=node.get("description"),
        key=ref(node.get("key")), fields=[field_entry(each, card, where) for each in fields]))


def guidance(value):
    """Return one readiness guidance entry."""
    value, threshold = obj(value), obj(obj(value).get("threshold"))
    return model.Guidance(metric=value.get("metric"), meaning=value.get("meaning"),
                          comparison=threshold.get("comparison"), threshold=threshold.get("value"))


def metric(value):
    """Return one readiness metric entry."""
    value, read = obj(value), obj(obj(value).get("read"))
    return model.Metric(
        name=value.get("metric"), group=value.get("group"), status=value.get("status"),
        reason=value.get("reason"), value=value.get("value"), headline=value.get("headline"),
        file_sha256=value.get("fileSha256"), read_mode=read.get("mode"), rows_read=read.get("rows"),
        read_via=read.get("via"), threshold_result=value.get("threshold"),
        tool=program(value["tool"]) if "tool" in value else None)


def identifier_check(value):
    """Return the identifier scan, or None."""
    if value is None:
        return None
    value = obj(value)
    return model.IdentifierCheck(ran=bool(value.get("ran")), tool=value.get("tool"), date=value.get("date"),
                                 file_sha256=value.get("fileSha256"),
                                 columns_of_concern=seq(value.get("columnsOfConcern")))


def mismatch(value):
    """Return the mismatch block, or None; baking drops its empty lists."""
    if value is None:
        return None
    value = obj(value)
    return model.Mismatch(
        unmatched_columns=seq(value.get("unmatchedColumns")),
        missing_fields=seq(value.get("missingFields")),
        meaning_flags=[model.MeaningFlag(field=obj(each).get("field"), check=obj(each).get("check"),
                                         detail=obj(each).get("detail"))
                       for each in seq(value.get("meaningFlags"))],
        not_checked=seq(value.get("notChecked")),
        resolved={obj(each).get("item"): obj(each).get("resolution") for each in seq(value.get("resolved"))})


def collection_ref(value):
    """Return the collection card a dataset card names, or None."""
    if value is None:
        return None
    value = obj(value)
    return model.CollectionRef(id=value.get("id"), version=value.get("version"), url=value.get("url"),
                               file_name=value.get("file_name"), sha256=value.get("sha256"))


def sign_off(value):
    """Return a sign-off, or None."""
    if value is None:
        return None
    value = obj(value)
    return model.SignOff(name=value.get("name"), date=value.get("date"), reference=value.get("reference"))


def change(value):
    """Return one change-log entry."""
    value = obj(value)
    return model.Change(version=value.get("version"), revision=value.get("sdVersion"),
                        summary=value.get("summary"), date=value.get("date"))


def validator_run(value):
    """Return one recorded validator run."""
    value = obj(value)
    return model.ValidatorRun(name=value.get("name"), version=value.get("version"),
                              criteria=value.get("criteria"), date=value.get("date"),
                              result=value.get("result"), advisory=bool(value.get("advisory")),
                              detail=value.get("detail"), file=value.get("file"),
                              rows_read=value.get("rowsRead"), records_read=value.get("recordsRead"),
                              publication=value.get("publication"),
                              publication_gaps=seq(value.get("publicationGaps")))


def draft(value):
    """Return a draft's state, or None for a finished card."""
    if value is None:
        return None
    value = obj(value)
    return model.Draft(status=value.get("status"), generated_at=value.get("generatedAt"),
                       outstanding=seq(value.get("outstanding")), needs_review=value.get("needsReview"))


def read(text):
    """Return the card in text as a model.Card; unmapped keys go to Card.unread."""
    document = obj(json.loads(text))
    identity = obj(document.get("fdc:card"))
    card = model.Card(kind=identity.get("kind"), card_id=identity.get("id"),
                      format_version=identity.get("formatVersion"))
    card.unread = unknown(document, CARD_KEYS, "card")
    read_format(document, card)

    card.name = document.get("name")
    card.description = document.get("description")
    card.url = document.get("url")
    card.identifier = document.get("identifier")
    card.creators = [agent(each) for each in seq(document.get("creator"))]
    card.publishers = [agent(each) for each in seq(document.get("publisher"))]
    source = document.get("sourceOrganization")
    card.source_organization = agent(source) if source is not None else None
    card.access_method = document.get("fdc:accessMethod")
    card.is_live = document.get("isLiveDataset")
    card.audience = document.get("fdc:audience")
    funding = obj(document.get("funding"))
    card.contract_number = funding.get("identifier")
    card.program_office = obj(funding.get("funder")).get("name")
    card.osti_product_type = document.get("fdc:ostiProductType")
    card.report_number = document.get("fdc:reportNumber")
    card.contact = document.get("fdc:contact")
    card.access_procedure = document.get("fdc:accessProcedure")
    card.temporal_coverage = document.get("temporalCoverage")
    card.license = document.get("license")
    card.citation = document.get("citeAs")
    card.keywords = seq(document.get("keywords"))
    card.language = document.get("inLanguage")
    card.derived_work_citation = document.get("fdc:citingDerivedWork")
    card.limitations = seq(document.get("rai:dataLimitations"))
    card.intended_uses = seq(document.get("rai:dataUseCases"))
    card.personal_information = document.get("rai:personalSensitiveInformation")
    card.improvements = document.get("fdc:recommendedImprovements")

    card.date_created = document.get("dateCreated")
    card.date_published = document.get("datePublished")
    card.date_modified = document.get("dateModified")
    card.version = document.get("version")
    card.revision = document.get("sdVersion")
    card.change_log = [change(each) for each in seq(document.get("fdc:changeLog"))]
    card.generated_by = [program(each) for each in seq(document.get("fdc:generatedBy"))]

    for each in seq(document.get("distribution")):
        file_entry(each, card)
    for each in seq(document.get("recordSet")):
        record_set_entry(each, card)

    card.aidrin_roles = obj(document.get("fdc:aidrinRoles"))
    card.guidance = [guidance(each) for each in seq(document.get("fdc:readinessGuidance"))]
    card.readiness = [metric(each) for each in seq(document.get("fdc:readiness"))]
    card.identifier_check = identifier_check(document.get("fdc:identifierCheck"))
    card.mismatch = mismatch(document.get("fdc:mismatch"))
    card.part_of = ref(document.get("isPartOf"))
    card.collection = collection_ref(document.get("fdc:collectionCard"))
    card.collection_sign_off = sign_off(document.get("fdc:collectionSignOff"))
    card.sign_off = sign_off(document.get("fdc:signOff"))
    card.validation = [validator_run(each) for each in seq(document.get("fdc:validation"))]
    card.draft = draft(document.get("fdc:draft"))
    card.scan = document.get("fdc:scan")
    card.suggestions = document.get("fdc:suggestions")
    return card


def defined_ids(node, found):
    """Add every @id below node that a node defines, not merely references, to found."""
    if isinstance(node, list):
        for each in node:
            defined_ids(each, found)
    elif isinstance(node, dict):
        # A node holding only @id is a reference (spec, ID and Reference Mechanism).
        if "@id" in node and len(node) > 1:
            found.append(node["@id"])
        for key, value in node.items():
            if key not in ("@context", "data", "value"):
                defined_ids(value, found)
    return found


def missing_required(document, publication):
    """Return the Dataset properties the spec requires that the card lacks."""
    problems = []
    if not isinstance(document.get("@context"), dict):
        problems.append("@context is not an inline object")
    if "sc:Dataset" not in seq(document.get("@type")):
        problems.append("@type is not sc:Dataset")
    if CROISSANT_1_1 not in seq(document.get("conformsTo")):
        problems.append("conformsTo does not name Croissant 1.1")
    for key in REQUIRED + (PUBLICATION_REQUIRED if publication else ()):
        if document.get(key) in (None, "", [], {}):
            problems.append(f"no {key}")
    return problems


def bad_files(document):
    """Return the distribution entries that are not FileObjects or FileSets with an @id."""
    problems = []
    for node in seq(document.get("distribution")):
        node = obj(node)
        if not node.get("@id"):
            problems.append("a distribution entry has no @id")
        elif node.get("@type") not in FILE_TYPES:
            problems.append(f"distribution {node['@id']} is not a FileObject or FileSet")
    return problems


def targets(record_set):
    """Return every @id a record set's key, field sources and references point to."""
    found = [ref(record_set.get("key"))]
    for node in seq(record_set.get("field")):
        source = obj(obj(node).get("source"))
        found += [ref(source), ref(source.get("fileObject")), ref(source.get("fileSet")),
                  ref(source.get("recordSet"))]
        found += references(obj(node).get("references"))
    return [target for target in found if target]


def broken_references(document, defined):
    """Return the references within the card that point to no definition."""
    broken = []
    for record_set in seq(document.get("recordSet")):
        for target in targets(obj(record_set)):
            if target not in defined and not target.startswith(("http://", "https://")):
                broken.append(target)
    return [f"reference to undefined {target}" for target in broken]


def keyless_tables(document):
    """Return the enumerations without the key the spec requires (Categorical Data)."""
    return [f"enumeration {obj(node).get('@id')} has no key" for node in seq(document.get("recordSet"))
            if obj(node).get("dataType") == TABLE_TYPE and not obj(node).get("key")]


def structure(text, publication=False):
    """Return what breaks the Croissant 1.1 spec's MUST rules (VAL-01); url only for publication."""
    document = json.loads(text)
    if not isinstance(document, dict):
        return ["not a JSON object"]
    ids = defined_ids(document, [])
    problems = missing_required(document, publication) + bad_files(document)
    problems += [f"@id defined more than once: {each}" for each in sorted({i for i in ids if ids.count(i) > 1})]
    problems += broken_references(document, set(ids))
    problems += keyless_tables(document)
    undefined = undefined_terms(document)
    if undefined:
        problems.append("terms not defined: " + ", ".join(undefined))
    return problems


def cross_check(path):
    """Return mlcroissant's run on the card, or None if it is not installed."""
    try:
        import mlcroissant
    except ImportError:
        return None
    run = model.ValidatorRun(name="mlcroissant", version=importlib.metadata.version("mlcroissant"),
                             advisory=True, result="pass")
    try:
        mlcroissant.Dataset(jsonld=path)
    except Exception as problem:
        # mlcroissant raises its own and library errors alike; any of them is its verdict.
        run.result, run.detail = "fail", f"{type(problem).__name__}: {str(problem)[:300]}"
        if isinstance(problem, mlcroissant.ValidationError) and is_collection(path):
            excuse_sources(run, problem)
    return run


def is_collection(path):
    """Return whether the card at path is a collection card."""
    return obj(obj(json.loads(path.read_text(encoding="utf-8"))).get("fdc:card")).get("kind") == "collection"


def excuse_sources(run, problem):
    """Judge a collection card's run without the errors for fields that name no source."""
    # The report lists errors first; warnings, if any, follow under their own heading.
    errors = str(problem).split("\nFound the following")[0].splitlines()[1:]
    kept = [line.removeprefix("  -  ") for line in errors if NO_SOURCE not in line]
    if len(kept) == len(errors):
        return
    run.result = "fail" if kept else "pass"
    run.detail = "; ".join([NO_SOURCE_NOTE] + kept)[:300]


def put(node, key, value):
    """Set node[key] to value unless value is empty; return node."""
    if value not in (None, "", [], {}):
        node[key] = value
    return node


def node_of(*pairs):
    """Return a dict of the (key, value) pairs whose value is not empty."""
    node = {}
    for key, value in pairs:
        put(node, key, value)
    return node


def write_ref(target):
    """Return a reference node to target, or None."""
    if not target:
        return None
    return {"@id": target}


def child_id(parent, name):
    """Return parent/name, or None when the parent has no @id."""
    if not parent:
        return None
    return f"{parent}/{name}"


def write_agent(agent):
    """Return a creator or publisher: a bare name, or an Organization or Person."""
    if agent.kind is None and agent.identifier is None:
        return agent.name
    return node_of(("@type", AGENT_TYPES.get(agent.kind)), ("name", agent.name),
                   ("identifier", agent.identifier))


def write_program(program):
    """Return a program entry."""
    if program is None:
        return None
    return node_of(("name", program.name), ("version", program.version))


def write_file_set(file_set):
    """Return one FileSet."""
    return node_of(("@type", "cr:FileSet"), ("@id", file_set.id), ("name", file_set.name),
                   ("encodingFormat", file_set.media_type), ("includes", file_set.pattern),
                   ("fdc:compression", file_set.compression))


def write_file(file):
    """Return one FileObject."""
    return node_of(("@type", "cr:FileObject"), ("@id", file.id), ("name", file.name),
                   ("contentUrl", file.url), ("encodingFormat", file.media_type),
                   ("contentSize", file.size), ("sha256", file.sha256), ("fdc:compression", file.compression))


def write_source(field, card):
    """Return where a field's values come from: a column of a FileObject or FileSet."""
    if field.source_file is None:
        return None
    sets = {file_set.id for file_set in card.file_sets}
    kind = "fileSet" if field.source_file in sets else "fileObject"
    return node_of((kind, {"@id": field.source_file}), ("extract", node_of(("column", field.source_column))))


def write_references(targets):
    """Return a field's references: one node, or a list when there are several."""
    nodes = [{"field": {"@id": target}} for target in targets]
    if len(nodes) == 1:
        return nodes[0]
    return nodes


def write_statistics(field):
    """Return a field's descriptive statistics as Croissant 1.1 annotations."""
    return [{**node_of(("@type", "cr:Field"), ("@id", child_id(field.id, name)), ("name", name)), "value": value,
             **STATISTIC_TYPES.get(name, {})} for name, value in field.statistics.items()]


def write_time_format(block):
    """Return a field's time format."""
    if block is None:
        return None
    return node_of(("format", block.format), ("timezone", block.timezone), ("resolution", block.resolution),
                   ("intervalSeconds", block.interval_seconds))


def write_anonymization(block):
    """Return a field's anonymization block."""
    if block is None:
        return None
    return node_of(("status", block.status), ("method", block.method))


def write_field(field, card):
    """Return one cr:Field."""
    return node_of(
        ("@type", "cr:Field"), ("@id", field.id), ("name", field.name), ("description", field.description),
        ("dataType", DATA_TYPES.get(field.type)), ("references", write_references(field.references)),
        ("source", write_source(field, card)), ("annotation", write_statistics(field)),
        ("fdc:unit", field.unit), ("fdc:timeFormat", write_time_format(field.time_format)),
        ("fdc:codeDocumentation", field.code_documentation),
        ("fdc:sentinels", [node_of(("value", each.value), ("meaning", each.meaning)) for each in field.sentinels]),
        ("fdc:constantOrEmpty", field.constant_or_empty), ("fdc:quirks", field.quirks),
        ("fdc:recommendedImprovements", field.improvements), ("fdc:join", field.join),
        ("fdc:anonymization", write_anonymization(field.anonymization)),
        ("fdc:descriptionStatus", field.description_status))


def write_record_set(record_set, card):
    """Return one record set of records."""
    return node_of(("@type", "cr:RecordSet"), ("@id", record_set.id), ("name", record_set.name),
                   ("description", record_set.description),
                   ("key", write_ref(record_set.key)),
                   ("field", [write_field(field, card) for field in record_set.fields]))


def write_table(table):
    """Return a decoding table as an sc:Enumeration record set (FLD-09)."""
    fields = [node_of(("@type", "cr:Field"), ("@id", child_id(table.id, part)), ("name", part),
                      ("dataType", "sc:Text"), ("description", text)) for part, text in TABLE_FIELDS]
    # Rows are keyed by the table's field ids; a table without an id has none to key them by.
    rows = [{f"{table.id}/code": code, f"{table.id}/meaning": meaning}
            for code, meaning in table.codes.items()] if table.id else []
    return node_of(("@type", "cr:RecordSet"), ("@id", table.id), ("name", table.name),
                   ("description", table.description), ("dataType", TABLE_TYPE),
                   ("key", write_ref(table.key or child_id(table.id, "code"))), ("field", fields), ("data", rows))


def write_guidance(guide):
    """Return one readiness guidance entry."""
    threshold = None
    if guide.comparison is not None:
        threshold = node_of(("comparison", guide.comparison), ("value", guide.threshold))
    return node_of(("metric", guide.metric), ("meaning", guide.meaning), ("threshold", threshold))


def write_metric(metric):
    """Return one readiness metric entry."""
    read = node_of(("mode", metric.read_mode), ("rows", metric.rows_read), ("via", metric.read_via))
    return node_of(("metric", metric.name), ("group", metric.group), ("status", metric.status),
                   ("reason", metric.reason), ("value", metric.value), ("headline", metric.headline),
                   ("read", read), ("tool", write_program(metric.tool)), ("fileSha256", metric.file_sha256),
                   ("threshold", metric.threshold_result))


def write_identifier_check(check):
    """Return the identifier scan."""
    if check is None:
        return None
    return node_of(("tool", check.tool), ("date", check.date), ("fileSha256", check.file_sha256),
                   ("ran", check.ran), ("columnsOfConcern", check.columns_of_concern))


def write_mismatch(block):
    """Return the mismatch block."""
    if block is None:
        return None
    flags = [node_of(("field", flag.field), ("check", flag.check), ("detail", flag.detail))
             for flag in block.meaning_flags]
    resolved = [{"item": item, "resolution": text} for item, text in block.resolved.items()]
    return node_of(("unmatchedColumns", block.unmatched_columns), ("missingFields", block.missing_fields),
                   ("meaningFlags", flags), ("notChecked", block.not_checked), ("resolved", resolved))


def write_collection_ref(named):
    """Return the collection card a dataset card names."""
    if named is None:
        return None
    return node_of(("id", named.id), ("version", named.version), ("url", named.url),
                   ("file_name", named.file_name), ("sha256", named.sha256))


def write_sign_off(signed):
    """Return a sign-off."""
    if signed is None:
        return None
    return node_of(("name", signed.name), ("date", signed.date), ("reference", signed.reference))


def write_change(entry):
    """Return one change-log entry."""
    return node_of(("version", entry.version), ("sdVersion", entry.revision), ("summary", entry.summary),
                   ("date", entry.date))


def write_validator_run(run):
    """Return one recorded validator run."""
    return node_of(("name", run.name), ("version", run.version), ("criteria", run.criteria),
                   ("date", run.date), ("result", run.result), ("advisory", True if run.advisory else None),
                   ("detail", run.detail), ("file", run.file), ("rowsRead", run.rows_read),
                   ("recordsRead", run.records_read), ("publication", run.publication),
                   ("publicationGaps", run.publication_gaps))


def write_draft(state):
    """Return a draft's state."""
    if state is None:
        return None
    return node_of(("status", state.status), ("generatedAt", state.generated_at),
                   ("outstanding", state.outstanding), ("needsReview", state.needs_review))


def conforms_to(card):
    """Return conformsTo: the draft marker, or Croissant 1.1 and the criteria version."""
    if card.draft_format:
        return PARBAKED_CONFORMS_TO
    found = [CROISSANT_1_1]
    if card.criteria_version:
        found.append(f"{CRITERIA_PREFIX}{card.criteria_version}")
    return found


def write_funding(card):
    """Return the card's DOE grant as a sc:Grant node, or None when it names neither part."""
    if not (card.contract_number or card.program_office):
        return None
    return node_of(("@type", "sc:Grant"), ("identifier", card.contract_number),
                   ("funder", node_of(("name", card.program_office))))


def write(card):
    """Return the card as Croissant 1.1 JSON-LD text; empty values left out, keys in a fixed order."""
    document = node_of(
        ("@context", CONTEXT), ("@type", "sc:Dataset"), ("conformsTo", conforms_to(card)),
        ("name", card.name), ("description", card.description), ("url", card.url),
        ("identifier", card.identifier),
        ("creator", [write_agent(each) for each in card.creators]),
        ("publisher", [write_agent(each) for each in card.publishers]),
        ("sourceOrganization",
         write_agent(card.source_organization) if card.source_organization else None),
        ("fdc:accessMethod", card.access_method), ("isLiveDataset", card.is_live),
        ("fdc:audience", card.audience), ("temporalCoverage", card.temporal_coverage),
        ("funding", write_funding(card)), ("fdc:ostiProductType", card.osti_product_type),
        ("fdc:reportNumber", card.report_number), ("fdc:contact", card.contact),
        ("fdc:accessProcedure", card.access_procedure),
        ("license", card.license), ("keywords", card.keywords), ("inLanguage", card.language),
        ("citeAs", card.citation), ("version", card.version), ("sdVersion", card.revision),
        ("dateCreated", card.date_created), ("datePublished", card.date_published),
        ("dateModified", card.date_modified), ("isPartOf", write_ref(card.part_of)),
        ("distribution", [write_file_set(each) for each in card.file_sets] +
                         [write_file(each) for each in card.files]),
        ("recordSet", [write_record_set(each, card) for each in card.record_sets] +
                      [write_table(each) for each in card.tables]),
        ("rai:dataLimitations", card.limitations), ("rai:dataUseCases", card.intended_uses),
        ("rai:personalSensitiveInformation", card.personal_information),
        ("fdc:citingDerivedWork", card.derived_work_citation),
        ("fdc:recommendedImprovements", card.improvements),
        ("fdc:card", node_of(("kind", card.kind), ("formatVersion", card.format_version), ("id", card.card_id))),
        ("fdc:collectionCard", write_collection_ref(card.collection)),
        ("fdc:collectionSignOff", write_sign_off(card.collection_sign_off)),
        ("fdc:generatedBy", [write_program(each) for each in card.generated_by]),
        ("fdc:aidrinRoles", card.aidrin_roles),
        ("fdc:readinessGuidance", [write_guidance(each) for each in card.guidance]),
        ("fdc:identifierCheck", write_identifier_check(card.identifier_check)),
        ("fdc:mismatch", write_mismatch(card.mismatch)),
        ("fdc:readiness", [write_metric(each) for each in card.readiness]),
        ("fdc:changeLog", [write_change(each) for each in card.change_log]),
        ("fdc:signOff", write_sign_off(card.sign_off)),
        ("fdc:validation", [write_validator_run(each) for each in card.validation]),
        ("fdc:draft", write_draft(card.draft)), ("fdc:scan", card.scan), ("fdc:suggestions", card.suggestions))
    return json.dumps(document, indent=1)
