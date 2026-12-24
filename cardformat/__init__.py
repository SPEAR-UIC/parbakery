"""parbake_v2/cardformat - the card model, and one plugin per card format

A plugin is a module with:

  ID                 the short name settings.CARD_FORMAT chooses it by
  NAME, VERSION      recorded for each run (VAL-02)
  EXTENSION          the card file's extension
  claims(text)       whether the card text is in this format
  read(text)         the card as a cardformat.model.Card; never judges, never raises on a missing key
  write(card)        the card as text; read(write(card)) gives the card back
  structure(text, publication)
                     what breaks the format's own rules (VAL-01); [] if nothing.
                     With publication, also what only a published card needs
  cross_check(path)  an outside validator's run as a model.ValidatorRun, or None; recorded, never required

Nothing outside a plugin knows a format's terms. A new format is a new module
listed in FORMATS; no FDC check changes.

Authors: Melanie Cornelius
"""

import settings
from cardformat import croissant

FORMATS = (croissant,)


class UnknownFormat(ValueError):
    """No plugin claims the card, or none has the name asked for."""


def plugin_named(name):
    """Return the plugin whose ID is name."""
    found = next((plugin for plugin in FORMATS if plugin.ID == name), None)
    if found is None:
        raise UnknownFormat(f"no card format plugin named {name}")
    return found


def plugin_for(text):
    """Return the plugin that claims the card text."""
    found = next((plugin for plugin in FORMATS if plugin.claims(text)), None)
    if found is None:
        raise UnknownFormat("no card format plugin claims this file")
    return found


def writer():
    """Return the plugin cards are written with: settings.CARD_FORMAT."""
    return plugin_named(settings.CARD_FORMAT)


def card_suffix(kind):
    """Return a card file's suffix: its kind (cards.CFDC and the rest) and the writer's extension."""
    return f"{kind}{writer().EXTENSION}"
