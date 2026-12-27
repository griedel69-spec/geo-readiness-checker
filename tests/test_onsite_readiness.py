"""Tests für das On-site-Readiness-Flag (onsite_readiness.py) und seine
Einbindung in den Befund (befund.py). Reine Logik, kein Netz."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from onsite_readiness import detektiere_readiness, OnsiteReadiness   # noqa: E402
from befund import baue_befund, appetizer_hebel, onsite_appetizer    # noqa: E402


def _res(status, reason="Testgrund"):
    return SimpleNamespace(overall_status=status, reason=reason)


# ── detektiere_readiness: AggregateRating ──────────────────────────────────

def test_rating_verschachtelt_erkannt():
    ents = [{"@type": "Hotel", "name": "Hotel X",
             "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.8",
                                 "reviewCount": "120"}}]
    r = detektiere_readiness(ents)
    assert r.geprueft is True
    assert r.rating_maschinenlesbar is True

def test_rating_flach_als_eigene_entitaet_erkannt():
    ents = [{"@type": "AggregateRating", "ratingValue": "4.5"}]
    assert detektiere_readiness(ents).rating_maschinenlesbar is True

def test_rating_fehlt():
    ents = [{"@type": "Hotel", "name": "Hotel X"}]
    assert detektiere_readiness(ents).rating_maschinenlesbar is False

def test_rating_ohne_ratingvalue_zaehlt_nicht():
    ents = [{"@type": "Hotel", "aggregateRating": {"@type": "AggregateRating"}}]
    assert detektiere_readiness(ents).rating_maschinenlesbar is False


# ── detektiere_readiness: NAP als eine Entität ─────────────────────────────

def test_nap_vollstaendig_auf_einer_entitaet():
    ents = [{"@type": "Hotel", "name": "Hotel X", "telephone": "+43 512 123",
             "address": {"@type": "PostalAddress", "streetAddress": "Weg 1",
                         "addressLocality": "Innsbruck"}}]
    assert detektiere_readiness(ents).nap_als_einheit is True

def test_nap_adresse_als_fliesstext_genuegt():
    ents = [{"@type": "LocalBusiness", "name": "X", "telephone": "+43 1 2",
             "address": "Hauptstraße 1, 6020 Innsbruck"}]
    assert detektiere_readiness(ents).nap_als_einheit is True

def test_nap_unvollstaendig_wenn_telefon_fehlt():
    ents = [{"@type": "Hotel", "name": "Hotel X",
             "address": {"@type": "PostalAddress", "streetAddress": "Weg 1"}}]
    assert detektiere_readiness(ents).nap_als_einheit is False

def test_nap_nicht_erfuellt_wenn_felder_auf_verschiedenen_entitaeten():
    ents = [{"@type": "Hotel", "name": "Hotel X"},
            {"@type": "Organization", "telephone": "+43 1 2",
             "address": {"streetAddress": "Weg 1", "addressLocality": "Ort"}}]
    assert detektiere_readiness(ents).nap_als_einheit is False


# ── onsite_appetizer: Gating ───────────────────────────────────────────────

def test_appetizer_nichts_wenn_nicht_geprueft():
    assert onsite_appetizer(OnsiteReadiness(geprueft=False)) == []
    assert onsite_appetizer(None) == []

def test_appetizer_rating_haken_wenn_rating_fehlt():
    r = OnsiteReadiness(geprueft=True, rating_maschinenlesbar=False,
                        nap_als_einheit=True)
    hebel = onsite_appetizer(r, s2_status="GELB")
    assert len(hebel) == 1 and "Bewertung" in hebel[0]

def test_appetizer_nap_haken_nur_wenn_s2_gruen():
    r = OnsiteReadiness(geprueft=True, rating_maschinenlesbar=True,
                        nap_als_einheit=False)
    # Signal 2 flaggt die Daten schon -> kein doppelter NAP-Haken:
    assert onsite_appetizer(r, s2_status="GELB") == []
    # Signal 2 grün -> der NAP-Haken bringt echte Zusatzinfo:
    hebel = onsite_appetizer(r, s2_status="GRÜN")
    assert len(hebel) == 1 and "verwechseln" in hebel[0]

def test_appetizer_leer_wenn_alles_lesbar():
    r = OnsiteReadiness(geprueft=True, rating_maschinenlesbar=True,
                        nap_als_einheit=True)
    assert onsite_appetizer(r, s2_status="GRÜN") == []


# ── Einbindung in baue_befund / appetizer_hebel ────────────────────────────

def test_baue_befund_ohne_onsite_unveraendert():
    # Default onsite=None -> keine On-site-Haken, Rückwärtskompatibilität.
    b = baue_befund(_res("GRÜN"), _res("GRÜN"), _res("GRÜN"))
    assert b["onsite_hebel"] == []
    assert appetizer_hebel(b) == []

def test_baue_befund_mit_onsite_haengt_rating_haken_an():
    onsite = OnsiteReadiness(geprueft=True, rating_maschinenlesbar=False,
                             nap_als_einheit=True)
    b = baue_befund(_res("GRÜN"), _res("GRÜN"), _res("GRÜN"), onsite=onsite)
    assert len(b["onsite_hebel"]) == 1
    # appetizer_hebel reicht die On-site-Haken an App/PDF/Mail durch:
    assert b["onsite_hebel"][0] in appetizer_hebel(b)

def test_onsite_haken_folgen_nach_signal_haken():
    # Signal 1 ROT erzeugt einen Grundsignal-Haken; der On-site-Haken hängt
    # hinten an (Reihenfolge App/PDF/Mail).
    onsite = OnsiteReadiness(geprueft=True, rating_maschinenlesbar=False,
                             nap_als_einheit=True)
    b = baue_befund(_res("ROT"), _res("GRÜN"), _res("GRÜN"), onsite=onsite)
    hebel = appetizer_hebel(b)
    assert len(hebel) >= 2
    assert hebel[-1] == b["onsite_hebel"][0]
