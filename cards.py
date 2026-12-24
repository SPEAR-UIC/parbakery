"""parbake_v2/cards.py - names and markers shared by every card, drafted or baked, in any format

The bakery imports these; change them and both sides change. What only one card
format knows lives in its plugin (cardformat/). See FORMAT.md.

Authors: Melanie Cornelius
"""

FORMAT_VERSION = 1

# The report defining the criteria (CORE-03), and the fdc: prefix (CORE-01).
FDC_BASE = ("https://www.alcf.anl.gov/publications/"
            "alcf-dataset-documentation-procedure-and-ai-readiness-procedure-and-usage-study")
CRITERIA_VERSION = "1.0"
FDC_CRITERIA = f"{FDC_BASE}#criteria-{CRITERIA_VERSION}"

# A card file is <stem><kind><extension>: the extension is the card format plugin's
# (cardformat.card_suffix). Its Markdown is <stem><kind>.md.
CFDC_DRAFT = ".par.cfdc"
CFDC = ".cfdc"
DFDC_DRAFT = ".par.dfdc"
DFDC = ".dfdc"
MARKDOWN = ".md"
CFDC_DRAFT_MARKDOWN_SUFFIX = CFDC_DRAFT + MARKDOWN
CFDC_MARKDOWN_SUFFIX = CFDC + MARKDOWN
DFDC_DRAFT_MARKDOWN_SUFFIX = DFDC_DRAFT + MARKDOWN
DFDC_MARKDOWN_SUFFIX = DFDC + MARKDOWN

# Matched by the bakery and present in written drafts: do not reword.
BANNER = ("PAR-BAKED. MACHINE GENERATED. NOT REVIEWED BY A HUMAN. "
          "DO NOT CITE. DO NOT SUBMIT. DO NOT PUBLISH.")
FIELD_PLACEHOLDER = "NOT REVIEWED -- a human must write this description."
# No date column, so no span to derive: the bakery replaces this with a person's answer (CORE-15).
NO_TIME_SPAN = "its time span is not determined."

# Anonymization status (RAI-01, RAI-02), and how it is shown to a person.
ANONYMIZATION_STATUSES = {"not identifying": "not identifying",
                          "anonymized": "anonymized",
                          "pseudonymized": "pseudonymized (consistent replacement)",
                          "identifying": "identifying, released as is"}
NEEDS_METHOD = frozenset({"anonymized", "pseudonymized"})
# Time resolution (FLD-08); a fixed interval also states its length in seconds.
TIME_RESOLUTIONS = ("event-driven", "fixed interval")
