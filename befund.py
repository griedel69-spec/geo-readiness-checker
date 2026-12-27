"""
Kurz-Befund-Logik: macht aus den drei Signal-Ergebnissen (geo-radar-Module)
einen einheitlichen Befund für App-Anzeige, PDF und E-Mail.

Reine Funktionen ohne Streamlit/Netz — leicht testbar.
"""
from __future__ import annotations

from signals import compute_overall

AMPEL_FARBEN = {
    "GRÜN": "#27ae60",
    "GELB": "#e67e22",
    "ROT": "#c0392b",
    "UNBEKANNT": "#7f8c8d",
}

AMPEL_SYMBOL = {"GRÜN": "🟢", "GELB": "🟡", "ROT": "🔴", "UNBEKANNT": "⚪"}

SIGNAL_NAMEN = {
    "s1": "KI-Zugang (robots.txt)",
    "s2": "Strukturierte Betriebsdaten (Schema.org)",
    "s3": "Maschinenlesbarkeit der Startseite",
}

# Betriebstyp-Auswahl im Formular -> geo-radar-Schema-Prüftyp für Signal 2.
# geo-radar kennt zwei Prüftypen: "unterkunft" (erwartet eine Lodging-Entität,
# Hotel/BedAndBreakfast/…) und "ausflugsziel" (erwartet TouristAttraction,
# Museum, LocalBusiness, …). Nicht-Beherbergungen (Ausflugsziel/Sehenswürdig-
# keit, Tourismusverband/DMO oder „Sonstiges" wie ein Weg/Verein, z. B. der
# Johannesweg) würden gegen die Lodging-Liste geprüft sonst immer „keine
# Lodging-Entität" (Signal 2 ROT) melden — auch mit korrektem, nur anderstypigem
# Markup. Für die Gesamt-Ampel ist das seit der signalbewussten Regel ohnehin
# egal (Signal 2 ist kein Blocker), aber der Signal-2-Beleg wird damit für
# diese Betriebe ehrlich. "Sonstiges" fällt bewusst auf "ausflugsziel", weil
# es explizit keine der sieben Beherbergungs-Optionen ist und die Attraktions-
# Typenliste (inkl. LocalBusiness) die weitere, tolerantere ist.
# Einzige Quelle für die Betriebstyp-Auswahl: geo_checker_app.py baut daraus
# das Formular-Dropdown, schema_betriebstyp() liest dieselbe Liste. So können
# Label-Text und Mapping nicht auseinanderlaufen (ein Tippfehler bräche sonst
# still die Zuordnung) — abgesichert über test_befund.py.
BETRIEBSTYP_OPTIONEN = (
    "Hotel (3–4 Sterne)",
    "Hotel (5 Sterne / Luxus)",
    "Pension / Gasthof",
    "Ferienwohnung / Appartement",
    "Ferienhaus / Chalet",
    "Boutique Hotel",
    "Wellnesshotel",
    "Tourismusverband / DMO",
    "Ausflugsziel / Sehenswürdigkeit",
    "Sonstiges",
)

_NICHT_UNTERKUNFT_TYPEN = {
    "Ausflugsziel / Sehenswürdigkeit",
    "Tourismusverband / DMO",
    "Sonstiges",
}


def schema_betriebstyp(display_typ: str) -> str:
    """Formular-Betriebstyp -> geo-radar-Prüftyp ("unterkunft"|"ausflugsziel")."""
    if (display_typ or "").strip() in _NICHT_UNTERKUNFT_TYPEN:
        return "ausflugsziel"
    return "unterkunft"

GESAMT_KLARTEXT = {
    "GRÜN": "Ihr Betrieb ist für KI-Systeme technisch gut auffindbar. "
            "Jetzt lohnt der Feinschliff bei den Inhalten.",
    "GELB": "Dieser kostenlose Check prüft die technische Basis Ihrer Website "
            "(Signale 1–3: KI-Zugang, strukturierte Daten, Maschinenlesbarkeit). "
            "Für eine GRÜN-Bewertung ist der vollständige, kostenpflichtige "
            "GEO-Check nötig — er bewertet zusätzlich die für KI-Empfehlungen "
            "entscheidenden Signale: Google-Business-Profil, Bewertungen/"
            "Reputation und die Konsistenz Ihrer Kontaktdaten (NAP).",
    "ROT": "Mindestens ein Blocker verhindert, dass KI-Systeme Ihren Betrieb "
           "zuverlässig finden und empfehlen können. Das hat Vorrang — und "
           "GRÜN bestätigt ohnehin erst der vollständige, kostenpflichtige "
           "GEO-Check (inkl. Google-Profil, Reputation, NAP).",
    "UNBEKANNT": "Die Website war für die automatische Prüfung nicht erreichbar. "
                 "Es ist keine seriöse Aussage möglich — bitte später erneut prüfen.",
}

# Empfehlungs-Bibliothek je Signal und Status (Klartext, ohne Fachjargon).
_EMPFEHLUNGEN = {
    ("s1", "ROT"): "Geben Sie die gesperrten KI-Dienste in Ihrer robots.txt frei — "
                   "solange z. B. ChatGPT- oder Perplexity-Suchdienste blockiert sind, "
                   "kann Ihr Betrieb dort nicht empfohlen werden.",
    ("s1", "GELB"): "Prüfen Sie die robots.txt: einzelne KI-Dienste (Trainings-Bots) "
                    "sind gesperrt. Das wirkt langsam, aber dauerhaft auf Ihre Sichtbarkeit.",
    ("s1", "UNBEKANNT"): "Die robots.txt Ihrer Website war nicht abrufbar — bitte vom "
                         "Webentwickler prüfen lassen, ob ein Bot-Blocker aktiv ist.",
    # ("s2", "ROT") ist betriebstyp-abhängig — siehe _S2_ROT_EMPFEHLUNG unten.
    ("s2", "GELB"): "Ihre Schema.org-Daten sind vorhanden, aber unvollständig — "
                    "fehlende Kernfelder (z. B. Adresse, Telefon, Bild) ergänzen lassen.",
    ("s2", "UNBEKANNT"): "Die strukturierten Daten Ihrer Seite konnten nicht geprüft "
                         "werden — technischen Zustand vom Webentwickler klären lassen.",
    ("s3", "ROT"): "Ihre Startseite liefert KI-Crawlern praktisch keinen lesbaren Inhalt "
                   "(JavaScript-Baustelle). Wichtigste Inhalte müssen ins ausgelieferte HTML.",
    ("s3", "GELB"): "Stellen Sie sicher, dass Adresse, Telefon und die wichtigsten Inhalte "
                    "direkt im HTML der Startseite stehen — nicht erst nach Klicks oder Skripten.",
    ("s3", "UNBEKANNT"): "Die Startseite war für die automatische Prüfung nicht erreichbar — "
                         "Erreichbarkeit und Bot-Freigaben prüfen lassen.",
}

# Die Signal-2-ROT-Empfehlung hängt vom Betriebstyp ab: einem Hotel wird eine
# Lodging-Auszeichnung empfohlen, einem Ausflugsziel/TVB eine Attraktions-/
# Betriebs-Auszeichnung. Sonst stünde im Befund ein für den Betrieb falscher
# Vorschlag ("als Beherbergungsbetrieb" für einen Wanderweg). Beide Varianten
# rahmen Schema bewusst als größten Ausbau-Hebel (GELB -> GRÜN), nicht als
# ROT-Fix — Signal 2 löst seit der signalbewussten Ampel kein ROT mehr aus.
_S2_ROT_EMPFEHLUNG = {
    "unterkunft": "Lassen Sie eine Schema.org-Auszeichnung als Beherbergungsbetrieb "
                  "(z. B. Hotel, BedAndBreakfast) mit Name, Adresse, Telefon und Website "
                  "einbauen — der größte Ausbau-Hebel: Basis für Google Rich Results, "
                  "Voice und Knowledge Graph und ein sauberes Fundament für KI-Systeme.",
    "ausflugsziel": "Lassen Sie eine Schema.org-Auszeichnung passend zur Betriebsart "
                    "(z. B. TouristAttraction, Museum oder LocalBusiness) mit Name, Adresse, "
                    "Telefon und Website einbauen — der größte Ausbau-Hebel: Basis für Google "
                    "Rich Results, Voice und Knowledge Graph und ein sauberes Fundament für "
                    "KI-Systeme.",
}

# Appetizer-Ebene für die KOSTENLOSEN Ausgaben (2.-Messung-Mail, Kurz-Befund-
# PDF, Live-App): benennt den wunden Punkt UND seine Folge für die KI-
# Sichtbarkeit, aber bewusst NICHT das Rezept. Das volle Rezept (_EMPFEHLUNGEN
# / _S2_ROT_EMPFEHLUNG) bleibt dem bezahlten Produkt vorbehalten — „gratis ≠
# bezahlt", dasselbe Prinzip wie bei den Destinations-Berichten (Mangel-
# kategorie gratis, Einzelwerte/Rezept nur in der bezahlten Karte).
_APPETIZER = {
    ("s1", "ROT"): "Ihre Seite sperrt derzeit KI-Dienste aus — ein Punkt, der "
                   "Ihre Auffindbarkeit in KI-Suchsystemen unmittelbar betrifft.",
    ("s1", "GELB"): "Beim Zugang für KI-Dienste ist noch nicht alles offen — "
                    "einzelne Systeme erreichen Ihre Inhalte derzeit nur "
                    "eingeschränkt.",
    ("s1", "UNBEKANNT"): "Ob alle KI-Dienste Zugang zu Ihrer Seite haben, ließ "
                         "sich im Schnelltest nicht abschließend klären.",
    ("s2", "ROT"): "Die Fakten Ihres Hauses liegen für KI-Systeme noch nicht in "
                   "der Form vor, die sie zuverlässig auslesen — der stärkste "
                   "Hebel, damit eine KI Ihr Haus korrekt erkennt und empfiehlt.",
    ("s2", "GELB"): "Ihre maschinenlesbaren Betriebsdaten sind angelegt, aber "
                    "noch lückenhaft — einzelne für die KI-Erkennung wichtige "
                    "Angaben fehlen.",
    ("s2", "UNBEKANNT"): "Ob Ihre Betriebsdaten für KI-Systeme sauber auslesbar "
                         "sind, ließ sich im Schnelltest nicht abschließend klären.",
    ("s3", "ROT"): "Ihre wichtigsten Inhalte sind für KI-Crawler praktisch nicht "
                   "greifbar — sie stehen nicht im ausgelieferten Seiteninhalt.",
    ("s3", "GELB"): "Ein Teil Ihrer wichtigsten Inhalte ist für KI-Crawler noch "
                    "nicht direkt greifbar.",
    ("s3", "UNBEKANNT"): "Wie gut KI-Crawler Ihre Startseite lesen können, ließ "
                         "sich im Schnelltest nicht abschließend klären.",
}


# On-site-Readiness-Haken (eigene Website, aus strukturierten Daten; kein
# Google-Call). Wie die Grundsignal-Appetizer: wunder Punkt + Folge, KEIN
# Rezept. Siehe onsite_readiness.py.
_APPETIZER_ONSITE = {
    "rating": "Auf Ihrer Website ist keine maschinenlesbare Bewertung "
              "hinterlegt — KI-Systeme können Ihre Gästezufriedenheit so nicht "
              "direkt aus Ihren eigenen Daten ablesen und seltener belegt "
              "empfehlen.",
    "nap": "Name, Adresse und Telefon liegen nicht als eine zusammengehörige, "
           "maschinenlesbare Betriebs-Identität vor — ein Risiko, dass "
           "KI-Systeme Ihren Betrieb verwechseln oder falsch verorten.",
}


def onsite_appetizer(readiness, s2_status: str | None = None) -> list:
    """Appetizer-Haken aus der On-site-Readiness (eigene Website). Nur wenn
    tatsächlich geprüft wurde (sonst nichts — „Null Halluzination").

    Der Bewertungs-Haken ist genuin neu (kein Grundsignal prüft eine
    AggregateRating). Der NAP-Haken überschneidet sich mit Signal 2 und wird
    nur gezeigt, wenn Signal 2 die Betriebsdaten nicht ohnehin schon flaggt
    (s2_status == "GRÜN") — sonst stünde zweimal derselbe wunde Punkt da."""
    if readiness is None or not getattr(readiness, "geprueft", False):
        return []
    out = []
    if readiness.rating_maschinenlesbar is False:
        out.append(_APPETIZER_ONSITE["rating"])
    if readiness.nap_als_einheit is False and (s2_status == "GRÜN"):
        out.append(_APPETIZER_ONSITE["nap"])
    return out


def appetizer_hebel(befund: dict) -> list:
    """Appetizer-Zeilen (wunder Punkt + Folge, KEIN Rezept) je nicht-grünem
    Signal, in Signalreihenfolge — für die kostenlosen Ausgaben. Gegenstück zu
    ``befund["empfehlungen"]`` (dem vollen Rezept), das dem bezahlten Produkt
    vorbehalten bleibt. Die On-site-Readiness-Haken (eigene Website) hängen
    hinten an, damit App, PDF und Mail deckungsgleich bleiben."""
    out = []
    for s in befund["signale"]:
        t = _APPETIZER.get((s["key"], s["status"]))
        if t:
            out.append(t)
    out.extend(befund.get("onsite_hebel", []))
    return out


def baue_befund(s1, s2, s3, betriebstyp: str = "unterkunft", onsite=None) -> dict:
    """
    Nimmt RobotsResult, SchemaResult, RenderingResult und liefert ein
    einheitliches Befund-Dict für Anzeige, PDF und Mail.

    betriebstyp ("unterkunft"|"ausflugsziel") steuert nur die Formulierung der
    Signal-2-ROT-Empfehlung (Lodging- vs. Attraktions-Auszeichnung); er wird
    über befund.schema_betriebstyp() aus dem Formular-Typ abgeleitet.

    onsite (OnsiteReadiness | None): optionale On-site-Readiness-Prüfung der
    eigenen Website (onsite_readiness.pruefe_onsite_readiness). Reines
    Pass-through — baue_befund bleibt netz-frei. None (Default) => Verhalten
    unverändert gegenüber vor dieser Erweiterung.
    """
    signale = []
    for key, res in (("s1", s1), ("s2", s2), ("s3", s3)):
        signale.append({
            "key": key,
            "name": SIGNAL_NAMEN[key],
            "status": res.overall_status,
            "grund": res.reason or "",
        })

    overall = compute_overall([s["status"] for s in signale])

    s2_status = next((s["status"] for s in signale if s["key"] == "s2"), None)
    onsite_hebel = onsite_appetizer(onsite, s2_status)

    empfehlungen = []
    for s in signale:
        if s["key"] == "s2" and s["status"] == "ROT":
            e = _S2_ROT_EMPFEHLUNG.get(betriebstyp, _S2_ROT_EMPFEHLUNG["unterkunft"])
        else:
            e = _EMPFEHLUNGEN.get((s["key"], s["status"]))
        if e:
            empfehlungen.append(e)

    return {
        "overall": overall,
        "farbe": AMPEL_FARBEN[overall],
        "symbol": AMPEL_SYMBOL[overall],
        "klartext": GESAMT_KLARTEXT[overall],
        "signale": signale,
        "empfehlungen": empfehlungen,
        "onsite_hebel": onsite_hebel,
        "verkaufsbruecke": overall in ("GELB", "ROT"),
    }


def signal_kurzzeile(befund: dict) -> str:
    """Kompakte Einzeiler-Darstellung, z. B. für Google Sheets / Mail-Betreff."""
    return " | ".join(f"S{i+1} {s['status']}" for i, s in enumerate(befund["signale"]))
