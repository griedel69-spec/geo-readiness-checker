"""
On-site-Readiness-Flag — hier entwickelt (NICHT vendored).

Ergänzt die drei vendorten Grundsignale (signals/, Quelle geo-radar) um
on-site-Lesbarkeits-Haken, die ausschließlich aus den strukturierten Daten
der EIGENEN Website kommen — kein Google-/Places-Call, keine Kosten,
keine Änderung an der Ampel-Logik.

Genuin neu gegenüber den Grundsignalen:
  R1  Maschinenlesbare Bewertung (schema.org AggregateRating) vorhanden?
      -> Kein Grundsignal prüft das. Ob die eigene Gästezufriedenheit für
         KI-Systeme direkt aus den eigenen Daten ablesbar ist.

Mit erfasst, aber bewusst gegatet (siehe befund.onsite_appetizer):
  R2  Betriebs-Identität (Name + Adresse + Telefon) als EINE strukturierte
      Entität hinterlegt? -> Verwechslungs-Risiko. Überschneidet sich stark
         mit Signal 2 (Kernfelder address/telephone) und wird nur dann als
         Haken gezeigt, wenn Signal 2 die Daten nicht ohnehin schon flaggt.

Die BEZAHLTEN Signale bleiben unberührt: die echte Google-Reputation (S6)
und die quellenübergreifende NAP-Konsistenz (S4) misst dieses Modul NICHT.
Es liefert nur Appetizer-Haken (wunder Punkt + Folge, KEIN Rezept) aus der
on-site-Lesbarkeit.

"Null Halluzination": Ist die Startseite nicht erreichbar/parsbar, bleibt
`geprueft=False` und es wird NICHTS geflaggt — nie geraten.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

# signals-Paket zuerst importieren: dessen __init__ legt den signals/-Ordner
# in den sys.path, damit die vendorten Hilfsfunktionen (die sich gegenseitig
# als Top-Level-Module importieren) ladbar sind. Wir LESEN diese Helfer nur
# wieder — die vendorten Dateien bleiben unverändert.
import signals  # noqa: F401
from signal2_schema import (  # noqa: E402
    _fetch_html,
    _extract_ld_blocks,
    _flatten_entities,
    _str_nonempty,
)
from bs4 import BeautifulSoup  # noqa: E402


@dataclass
class OnsiteReadiness:
    """Ergebnis der on-site-Readiness-Prüfung.

    `rating_maschinenlesbar` / `nap_als_einheit` sind None, solange nicht
    geprüft werden konnte (Startseite nicht erreichbar) — dann wird nichts
    geflaggt.
    """
    geprueft: bool = False
    rating_maschinenlesbar: Optional[bool] = None
    nap_als_einheit: Optional[bool] = None
    beleg: dict = field(default_factory=dict)
    fehler: str = ""


def _hat_aggregate_rating(entity: dict) -> bool:
    """True, wenn die Entität eine auswertbare AggregateRating trägt
    (als verschachteltes Objekt oder selbst vom Typ AggregateRating)."""
    agg = entity.get("aggregateRating")
    if isinstance(agg, dict):
        if _str_nonempty(agg.get("ratingValue")) is not None:
            return True
    # Entität ist selbst eine AggregateRating (kommt bei flach ausgezeichneten
    # Datensätzen vor).
    typ = entity.get("@type")
    typen = typ if isinstance(typ, list) else [typ]
    if any(isinstance(t, str) and t.strip() == "AggregateRating" for t in typen):
        if _str_nonempty(entity.get("ratingValue")) is not None:
            return True
    return False


def _hat_adresse(entity: dict) -> bool:
    """Grobe, tolerante Adress-Erkennung auf EINER Entität (PostalAddress-
    Objekt mit Straße oder Ort, oder address als Fließtext)."""
    addr = entity.get("address")
    if isinstance(addr, dict):
        if _str_nonempty(addr.get("streetAddress")) or _str_nonempty(addr.get("addressLocality")):
            return True
    elif isinstance(addr, str) and _str_nonempty(addr):
        return True
    return False


def detektiere_readiness(entities: list[dict]) -> OnsiteReadiness:
    """Reine Auswertung der bereits geparsten JSON-LD-Entitäten — ohne Netz,
    leicht testbar. Setzt `geprueft=True`.

    - rating_maschinenlesbar: irgendeine Entität trägt eine AggregateRating.
    - nap_als_einheit: EINE Entität trägt Name UND Adresse UND Telefon
      gemeinsam (kohärente, maschinenlesbare Betriebs-Identität).
    """
    rating = any(_hat_aggregate_rating(e) for e in entities if isinstance(e, dict))

    nap = False
    nap_beleg = ""
    for e in entities:
        if not isinstance(e, dict):
            continue
        name = _str_nonempty(e.get("name"))
        tel = _str_nonempty(e.get("telephone"))
        if name and tel and _hat_adresse(e):
            nap = True
            typ = e.get("@type")
            nap_beleg = f"Name+Adresse+Telefon auf einer Entität (@type={typ})"
            break

    return OnsiteReadiness(
        geprueft=True,
        rating_maschinenlesbar=rating,
        nap_als_einheit=nap,
        beleg={
            "rating": "AggregateRating gefunden" if rating else "keine AggregateRating",
            "nap": nap_beleg or "keine Entität mit Name+Adresse+Telefon zusammen",
            "n_entities": len(entities),
        },
    )


def pruefe_onsite_readiness(
    domain: str,
    html: Optional[str] = None,
) -> OnsiteReadiness:
    """Holt (falls nötig) die Startseite und wertet ihre strukturierten Daten
    aus. Ein Netz-/Parse-Fehler ergibt `geprueft=False` (es wird nichts
    geflaggt), nie eine geratene Aussage.

    `html` kann übergeben werden, um einen zweiten Abruf zu sparen; sonst
    wird die Startseite einmal geladen (reiner HTTP-GET, keine bezahlte API).
    """
    if html is None:
        _url, html, _status, diagnose = _fetch_html(domain)
        if not html:
            return OnsiteReadiness(geprueft=False, fehler=diagnose or "Startseite nicht erreichbar")

    try:
        soup = BeautifulSoup(html, "html.parser")
        entities: list[dict] = []
        for parsed, _err in _extract_ld_blocks(soup):
            if parsed is not None:
                entities.extend(_flatten_entities(parsed))
    except Exception as exc:  # pragma: no cover - defensiv
        return OnsiteReadiness(geprueft=False, fehler=f"Parse-Fehler: {exc.__class__.__name__}")

    return detektiere_readiness(entities)
