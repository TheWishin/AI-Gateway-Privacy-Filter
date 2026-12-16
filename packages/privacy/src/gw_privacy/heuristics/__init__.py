"""Name heuristic detector (ticket D1-06, owner: team C). Frozen signature (D1-02).

Pure, no network. Default detector when no local model is configured.

Rules (docs/design/recognizers/names/person-name.md section 6, extended for D1):

1. Salutation (``Herr``, ``Frau``, ``Hr.``, ``Mme``, ``Signora``, ``Mr`` ...), optional titles
   (``Dr.``, ``Prof.``, ``med.`` ...), then one or two name tokens (three for compound first
   names). Salutation and titles stay outside the span.
2. A first name from a built-in list of common de/fr/it/en first names followed by a capitalised
   surname token (``Anna Muster``).
3. A greeting or thanks (``Hallo``, ``Liebe``, ``Dear``, ``Merci`` ...) followed by a listed first
   name, surname optional (``Hoi Peter,``).
4. A closing formula (``Freundliche Grüsse``, ``Best regards`` ...) followed by a comma or a line
   break and a name line (``Gruss, Anna Muster``).

Name tokens start with an upper-case letter and contain only letters, combining marks and inner
``-`` or apostrophes followed by an upper-case letter. Stop words (months, weekdays, pronouns,
articles, salutations, role nouns, common nouns that follow names) never count as name tokens,
so German noun capitalisation alone never triggers a finding. Tokens that touch an e-mail
address, a placeholder such as ``[PERSON_1]``, a URL or digits are never part of a name.

The scan runs on an analysis view (the invisible characters of the normalizer removed, each code
point NFKC normalized) with an index map back to the original, so spans always refer to the
original text. Like the rule scanner, it reads a text with separators (control characters,
Hangul fillers) in several readings (``gw_privacy.normalize._readings``): the text itself, with
every separator as a blank and joined inside words only, so that a separator can neither split
nor glue a name (ADR-015 N2). A name of a further reading that runs over a white space
separator which that reading joined or read as a blank, and across which no word continues, is
dropped where the text itself already has a name: the original shows a line break there. One
left-to-right pass per reading with bounded look-ahead: linear time, no backtracking.

Known limits (shown in the UI as "einfache Heuristik"): no lower-case names, no lone first or
last names without trigger, no spaced-out letters, no health or other high-risk topics.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Final

from gw_privacy.normalize._chars import is_removable
from gw_privacy.normalize._readings import (
    BLANK,
    CASE,
    TEXT,
    Excerpt,
    Reading,
    SpanIndex,
    excerpts,
    readings,
)
from gw_privacy.types import (
    Certainty,
    ClassificationContext,
    DetectionResult,
    DetectionStatus,
    EntityType,
    Finding,
    Source,
)

#: Recognizer id of every heuristic finding.
RECOGNIZER_ID: Final = "heuristic.name"

_MAX_TITLES: Final = 4
_MAX_PARTICLES: Final = 2


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


_TRIGGERS: Final = _words(
    # de, ch
    "Herr Herrn Frau Hr. Hrn. Fr. Dr. Dr Prof. Prof HERR HERRN FRAU "
    # fr
    "Monsieur Madame Mademoiselle Mme Mme. Mlle Mlle. M. Maître Dre Pr. MONSIEUR MADAME "
    # it
    "Signor Signora Signorina Sig. Sig.ra Sig.na Dott. Dott.ssa Avv. Ing. Prof.ssa Arch. "
    "SIGNOR SIGNORA "
    # en
    "Mr Mr. Mrs Mrs. Ms Ms. Miss Mx Mx. Sir"
)
_TITLES: Final = _words(
    "Dr. Dr Prof. Prof Pr. DR. PROF. med. dent. vet. phil. iur. jur. rer. nat. oec. pol. pharm. "
    "theol. h.c. lic. Dipl.-Ing. Ing. Mag. Doktor Professor Professorin Präsident Präsidentin "
    "Direktor Direktorin Pfarrer Pfarrerin Minister Ministerin Bundesrat Bundesrätin "
    "Regierungsrat Regierungsrätin Nationalrat Nationalrätin Ständerat Ständerätin Stadtrat "
    "Stadträtin Gemeinderat Gemeinderätin Stadtpräsident Stadtpräsidentin Gemeindepräsident "
    "Gemeindepräsidentin Botschafter Botschafterin Richter Richterin Anwalt Anwältin Notar "
    "Notarin Kollege Kollegin Vorsitzende Vorsitzender Ober Dott. Dott.ssa Avv. Arch. Prof.ssa "
    "Geom. Rag. docteur professeur Maître Dre"
)
#: Particles that may start a surname ("Frau van der Berg", "Herr De Luca"), case-insensitive.
_LEADING_PARTICLES: Final = _words("von vom van de di da du del della dos zu ten")
#: Particles allowed in second position or after a listed first name ("Luzia von Allmen").
_PARTICLES: Final = _LEADING_PARTICLES | _words("der den des la")
#: Last word of greetings and thanks; a listed first name must follow (case-insensitive).
_GREETINGS: Final = _words(
    "hallo hoi hi hey hello liebe lieber liebes dear bonjour bonsoir salut coucou cher chère "
    "chers chères ciao buongiorno buonasera salve gentile gentilissima gentilissimo caro cara "
    "grüezi servus moin danke merci thanks grazie"
)
#: Last word of closing formulas ("Freundliche Grüsse", "Best regards"), case-insensitive.
#: Casefolding maps the German sharp s to "ss", so both spellings match.
_CLOSINGS: Final = _words(
    "gruss grüsse grüssen grüessli regards salutations saluti cordialement sincerely cheers"
)
#: Possessive between closing and name ("Liebe Grüsse, Ihre Anna").
_POSSESSIVES: Final = _words("ihr ihre dein deine euer eure your votre ton ta")

#: Common first names (no full names). Ambiguous words (months, virtues, nouns) are left out.
_FIRST_NAMES: Final = _words(
    # de, ch (female)
    "Andrea Angela Anja Anke Anna Annette Antje Astrid Barbara Beatrice Bettina Birgit Brigitte "
    "Carina Carla Carmen Caroline Charlotte Christa Christina Christine Claudia Cornelia Daniela "
    "Denise Doris Edith Elena Elisabeth Elke Ella Emma Esther Eva Franziska Frieda Gabriela "
    "Gabriele Gertrud Gisela Hanna Hannah Heidi Helen Helena Helene Ilse Ines Inge Ingrid Irene "
    "Isabel Isabelle Jacqueline Jana Janine Jasmin Jessica Johanna Judith Julia Juliane Karin "
    "Katharina Katja Kerstin Klara Ladina Lara Laura Lea Lena Leonie Lina Lisa Livia Luisa Luzia "
    "Magdalena Maja Manuela Mara Maria Marianne Marina Marion Marlene Martha Martina Mia Michaela "
    "Mila Miriam Monika Nadia Nadine Nadja Natalie Nicole Nina Noemi Nora Olivia Petra Pia "
    "Regina Regula Renate Rita Ruth Sabine Sandra Sara Sarah Seraina Silvia Simone Sofia Sonja "
    "Sophie Stefanie Susanne Svenja Tamara Tanja Theresa Ursula Ute Valentina Vanessa Vera "
    "Verena Vreni Yvonne Zoe "
    # de, ch (male)
    "Adrian Alexander Andreas Anton Armin Beat Benedikt Benjamin Bernd Bernhard Bruno Carl "
    "Christian Christoph Daniel David Dieter Dominik Elias Emil Erich Fabian Felix Florian Flurin "
    "Franz Fritz Georg Gerhard Gian Gregor Günter Hans Harald Heinz Helmut Herbert Hugo Ivan "
    "Jakob Jan Jonas Josef Jürgen Karl Klaus Konrad Kurt Lars Leon Lorenz Lukas Manfred Marcel "
    "Markus Martin Mathias Matthias Max Michael Moritz Nico Niklas Noah Oliver Oskar Pascal "
    "Patrick Paul Peter Philipp Rainer Ralf Reto Robert Roger Roland Rolf Ruedi Rudolf Samuel "
    "Sebastian Simon Stefan Stephan Sven Thomas Tim Tobias Tom Udo Ueli Ulrich Urs Valentin "
    "Walter Werner Wolfgang "
    # fr
    "Agnès Alain Alexandre Amélie Anaïs André Antoine Arnaud Aurélie Benoît Bernard Camille "
    "Catherine Cécile Cédric Céline Chantal Charles Chloé Christophe Clément Corinne Damien "
    "Denis Didier Dominique Élise Élodie Émilie Éric Étienne Fabienne Fabrice Florent François "
    "Françoise Frédéric Gaëlle Georges Gérard Guillaume Hélène Henri Inès Jacques Jean Jérôme "
    "Joël Julien Juliette Laurent Léa Louis Louise Luc Lucas Manon Marc Margaux Marie Mathieu "
    "Mathilde Maxime Michel Monique Nathalie Nicolas Olivier Pascale Philippe Pierre Quentin "
    "Raphaël Rémy Renée Sandrine Sébastien Serge Stéphane Sylvie Théo Thibault Thierry Valérie "
    "Véronique Vincent Virginie Xavier Yves "
    # it
    "Alberto Alessandra Alessandro Alessia Angelo Antonella Antonio Carlo Caterina Chiara "
    "Claudio Cristina Daniele Davide Elisa Emanuele Enrico Fabio Fabrizio Federica Federico "
    "Francesca Francesco Giacomo Gianluca Giorgia Giorgio Giovanna Giovanni Giulia Giuseppe "
    "Ilaria Lorenzo Luca Lucia Luigi Marco Mario Massimo Matteo Mattia Michele Monica Nicola "
    "Paola Paolo Pietro Riccardo Roberto Salvatore Sergio Simona Stefania Stefano Teresa "
    "Tommaso Valeria Vittoria "
    # en
    "Abigail Adam Alice Amanda Amy Andrew Anthony Ashley Brian Chloe Christopher Edward Eleanor "
    "Elizabeth Emily Ethan Evelyn George Harry Henry Isabella Jack Jacob James Jane Jennifer "
    "John Jonathan Joseph Joshua Julie Karen Kate Katherine Kevin Lauren Liam Linda Lucy "
    "Margaret Mary Matthew Megan Michelle Nancy Nathan Nicholas Owen Patricia Rachel Rebecca "
    "Richard Ryan Scott Sophia Stephanie Stephen Steven Susan Timothy William"
)

_STOPWORDS: Final = _words(
    # months
    "januar jänner februar märz april mai juni juli august september oktober november "
    "dezember january february march may june july october december janvier février mars "
    "avril juin juillet août septembre octobre novembre décembre gennaio febbraio marzo aprile "
    "maggio giugno luglio agosto settembre ottobre dicembre "
    # weekdays, times, holidays
    "montag dienstag mittwoch donnerstag freitag samstag sonntag sonnabend monday tuesday "
    "wednesday thursday friday saturday sunday lundi mardi mercredi jeudi vendredi samedi "
    "dimanche lunedì martedì mercoledì giovedì venerdì sabato domenica heute morgen gestern "
    "abend nacht mittag vormittag nachmittag today tomorrow yesterday tag woche monat jahr uhr "
    "himmelfahrt ostern pfingsten weihnachten "
    # pronouns
    "ich du er sie es wir ihr ihnen ihre ihrer ihrem ihren ihres sein seine mein meine dein "
    "deine unser unsere euer eure mir mich dir dich uns euch man jemand niemand alle allen "
    "me my you your yours he him his she her it its we us our they them their everyone "
    "je moi tu toi il elle nous vous ils elles votre vos notre nos mon ma mes ton ta tes son "
    "sa ses io lui lei noi voi loro suo sua vostro vostra nostro nostra mio mia "
    # articles, conjunctions, prepositions, function words
    "der die das den dem des ein eine einen einem einer eines dies diese dieser dieses hier "
    "dort wer was wann wo warum wie ist sind war nicht kein keine ja nein auch noch schon nur "
    "so als wenn dass ob und oder aber sowie mit von für am im in zu zum zur bei nach vor auf "
    "aus bis per namens the an this that there here who what when where why how is are was be "
    "not no yes all any some from of by as if and or but with for to at on le la les un une "
    "ce cette qui que quoi est sont pas non oui aussi très et ou mais avec pour lo gli chi che "
    "sono anche molto con da di "
    # greetings, closings, salutations, titles
    "hallo hoi hi hey hello liebe lieber dear bonjour salut ciao buongiorno gentile grüezi "
    "danke merci thanks grazie gruss grüsse grüssen regards salutations saluti cordialement "
    "sincerely bitte please guten sehr geehrte geehrter herren damen sir madam madame monsieur "
    "mademoiselle signora signore signor signorina dr prof gott mama papa "
    # roles, organisations and nouns that often follow a name in German
    "team kollegen kolleginnen kunde kundin kunden kundschaft mitarbeiter mitarbeiterin "
    "mitarbeitende abteilung buchhaltung geschäftsleitung leitung verwaltung personal support "
    "service firma gmbh ag sa sàrl sarl srl ltd inc llc kg co ceo cfo cto hr ok stellvertreter "
    "stellvertreterin assistent assistentin sekretariat büro chef chefin customer client "
    "cliente staff office bescheid dank rechnung rechnungen unterlagen bericht termin antwort "
    "auskunft zugang recht nachricht offerte vertrag dokument dokumente e-mail mail brief info "
    "informationen frage fragen hilfe schön prima alles gute strasse weg gasse platz road "
    "street avenue rue via"
)
#: Words that are never name tokens (stop words, salutations, titles, greetings, closings).
_NOT_NAMES: Final = (
    _STOPWORDS
    | _GREETINGS
    | _CLOSINGS
    | frozenset(word.casefold().rstrip(".") for word in _TRIGGERS | _TITLES)
)

#: Readings of a text with separators that can show a name the text itself hides.
_NAME_READINGS: Final = frozenset({TEXT, BLANK, CASE})
_LINE_BREAKS: Final = frozenset("\n\r\x0b\x0c\x85\N{LINE SEPARATOR}\N{PARAGRAPH SEPARATOR}")
_OPENING: Final = frozenset("([{«‹\"'„“‚‘¿¡")
_CLOSING: Final = frozenset(".,;:!?)]}»›\"'“”’…")
#: Characters that mark e-mail addresses, placeholders, URLs or markup.
_BLOCKING: Final = frozenset("@[]{}<>/\\|_=#~^*+$%&")
_APOSTROPHES: Final = "'’"
#: French and Italian elisions before a name ("d'Anna", "L'Avv."); "D'" belongs to surnames.
_ELISIONS: Final = ("l'", "d'", "l’", "d’", "L'", "L’")
_CHUNK: Final = re.compile(r"\S+")


@dataclass(frozen=True, slots=True)
class _Mode:
    """How a name is collected after a trigger."""

    caps: bool  # all-caps name tokens allowed ("HERR PETER MUSTER", "Mme DUBOIS")
    leading_particles: bool  # "Frau van der Berg"
    leading_initial: bool  # "Frau K. Muster"
    first_name_required: bool
    same_line: bool  # the name starts on the trigger's line
    min_parts: int


_AFTER_SALUTATION: Final = _Mode(
    caps=True,
    leading_particles=True,
    leading_initial=True,
    first_name_required=False,
    same_line=True,
    min_parts=1,
)
_SIGNATURE: Final = _Mode(
    caps=True,
    leading_particles=True,
    leading_initial=False,
    first_name_required=False,
    same_line=False,
    min_parts=1,
)
_GREETING: Final = _Mode(
    caps=False,
    leading_particles=False,
    leading_initial=False,
    first_name_required=True,
    same_line=True,
    min_parts=1,
)
_FIRST_NAME: Final = _Mode(
    caps=False,
    leading_particles=False,
    leading_initial=False,
    first_name_required=True,
    same_line=True,
    min_parts=2,
)


@dataclass(frozen=True, slots=True)
class _Token:
    start: int  # view offset of the core
    end: int  # view offset after the core
    core: str  # token without surrounding punctuation and elision
    tail: str  # trailing punctuation removed from the token
    blocked: bool  # e-mail, placeholder, URL, digits or markup: never part of a name
    line_break: bool  # the whitespace before the token contains a line break


@dataclass(slots=True)
class _Span:
    position: int  # next token to read
    start: int = -1  # view offsets of the name collected so far
    end: int = -1
    parts: int = 0
    words: list[str] = field(default_factory=list)
    done: bool = False  # punctuation or a possessive ended the name


class HeuristicDetector:
    """Recognizes names after a salutation or title, or after a built-in synthetic first name.

    Returns findings with ``source=HEURISTIC``, ``certainty=HEURISTIC``, entity ``PERSON``.
    Never returns flags (health and other high-risk topics need the local model).
    """

    @property
    def label(self) -> str:
        return "heuristic"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        try:
            findings = _detect(text)
        except Exception:  # noqa: BLE001 - port contract: never raise, fail closed
            return DetectionResult.incomplete("HEURISTIC_FAULT", detector=self.label)
        return DetectionResult(
            status=DetectionStatus.COMPLETE, findings=findings, detector=self.label
        )


def _detect(text: str) -> tuple[Finding, ...]:
    first, *others = readings(text)
    findings = _detect_reading(first.text)
    variants = [reading for reading in others if reading.kinds & _NAME_READINGS]
    if not variants:
        return findings
    names = SpanIndex((EntityType.PERSON, item.start, item.end) for item in findings)
    collected = list(findings)
    for reading in variants:
        collected.extend(
            finding
            for finding in _variant_names(reading, text)
            if not (
                reading.spans_separating_break(finding.start, finding.end)
                and names.overlaps(EntityType.PERSON, finding.start, finding.end)
            )
        )
    return _merged(tuple(collected))


def _variant_names(reading: Reading, text: str) -> tuple[Finding, ...]:
    """Names of a further reading; it has the length of ``text``, so its offsets are original
    offsets. Scanned in the lines around the separators it changed where possible."""
    parts = excerpts(text, reading)
    if parts is not None:
        found = _excerpt_names(reading, parts, len(text))
        if found is not None:
            return found
    return _detect_reading(reading.text)


def _excerpt_names(
    reading: Reading, parts: tuple[Excerpt, ...], size: int
) -> tuple[Finding, ...] | None:
    """Names of ``reading`` in its excerpts; ``None`` if one may continue outside them."""
    found: list[Finding] = []
    for part in parts:
        for finding in _detect_reading(reading.text[part.start : part.end]):
            start, end = finding.start + part.start, finding.end + part.start
            if not part.reports(start, end):
                continue
            if part.touches_edge(start, end, size):
                return None
            found.append(replace(finding, start=start, end=end))
    return tuple(found)


def _merged(findings: tuple[Finding, ...]) -> tuple[Finding, ...]:
    """Sorted and disjoint: overlapping spans of the readings become one covering span."""
    merged: list[Finding] = []
    for finding in sorted(findings, key=lambda item: (item.start, item.end)):
        if merged and finding.start < merged[-1].end:
            if finding.end > merged[-1].end:
                merged[-1] = replace(merged[-1], end=finding.end)
            continue
        merged.append(finding)
    return tuple(merged)


def _detect_reading(text: str) -> tuple[Finding, ...]:
    view, index = _analysis_view(text)
    tokens = _tokenize(view)
    findings: list[Finding] = []
    position = 0
    while position < len(tokens):
        match = _match_at(tokens, position)
        if match is None:
            position += 1
            continue
        start, end, following = match
        findings.append(
            Finding(
                entity=EntityType.PERSON,
                start=index[start],
                end=index[end - 1] + 1,
                source=Source.HEURISTIC,
                certainty=Certainty.HEURISTIC,
                recognizer=RECOGNIZER_ID,
            )
        )
        # Consumed tokens are never read again as triggers.
        position = max(following, position + 1)
    return tuple(findings)


def _analysis_view(text: str) -> tuple[str, list[int]]:
    """Invisible characters removed (the same set as the normalizer: zero-width and bidi
    characters, variation selectors, Hangul fillers, control characters other than tab, line
    feed and carriage return), each code point NFKC normalized on its own.

    ``index[i]`` is the original code point offset of ``view[i]``.
    """
    chars: list[str] = []
    index: list[int] = []
    for offset, char in enumerate(text):
        if is_removable(char):
            continue
        if char.isascii():
            chars.append(char)
            index.append(offset)
        else:
            for normalized in unicodedata.normalize("NFKC", char):
                chars.append(normalized)
                index.append(offset)
    return "".join(chars), index


def _tokenize(view: str) -> list[_Token]:
    tokens: list[_Token] = []
    previous_end = 0
    for chunk_match in _CHUNK.finditer(view):
        chunk_start, chunk_end = chunk_match.span()
        chunk = chunk_match.group(0)
        line_break = any(char in _LINE_BREAKS for char in view[previous_end:chunk_start])
        previous_end = chunk_end
        blocked = any(char in _BLOCKING or char.isdigit() for char in chunk)
        lead = 0
        while lead < len(chunk) and chunk[lead] in _OPENING:
            lead += 1
        for elision in _ELISIONS:
            if chunk.startswith(elision, lead) and len(chunk) > lead + len(elision):
                lead += len(elision)
                break
        end = len(chunk)
        while end > lead and chunk[end - 1] in _CLOSING:
            end -= 1
        tokens.append(
            _Token(
                start=chunk_start + lead,
                end=chunk_start + end,
                core=chunk[lead:end],
                tail=chunk[end:],
                blocked=blocked,
                line_break=line_break,
            )
        )
    return tokens


def _match_at(tokens: list[_Token], position: int) -> tuple[int, int, int] | None:
    """Try the four rules at ``position``. Returns (view start, view end, next position)."""
    token = tokens[position]
    if token.blocked or not token.core:
        return None
    rest = _vocabulary_match(token, _TRIGGERS)
    if rest is not None:
        return None if rest else _after_salutation(tokens, position + 1)
    key = token.core.casefold()
    if key in _CLOSINGS:
        return _after_closing(tokens, position)
    if key in _GREETINGS and token.tail in ("", ","):
        return _collect(tokens, position + 1, _GREETING)
    if _is_first_name(token.core):
        return _collect(tokens, position, _FIRST_NAME)
    return None


def _after_salutation(tokens: list[_Token], position: int) -> tuple[int, int, int] | None:
    titles = 0
    while position < len(tokens) and titles < _MAX_TITLES:
        token = tokens[position]
        rest = None if token.blocked else _vocabulary_match(token, _TITLES)
        if rest is None:
            break
        if rest:  # "Frau Doktor," has no name
            return None
        position += 1
        titles += 1
    return _collect(tokens, position, _AFTER_SALUTATION)


def _after_closing(tokens: list[_Token], position: int) -> tuple[int, int, int] | None:
    token = tokens[position]
    following = position + 1
    if following >= len(tokens):
        return None
    nxt = tokens[following]
    if "," not in token.tail and not nxt.line_break:
        # "Gruss Anna" without comma: only a listed first name counts.
        return None if token.tail else _collect(tokens, following, _GREETING)
    if nxt.core.casefold() in _POSSESSIVES and not nxt.tail and not nxt.blocked:
        following += 1
    return _collect(tokens, following, _SIGNATURE)


def _vocabulary_match(token: _Token, vocabulary: frozenset[str]) -> str | None:
    """Remaining tail if the token is in ``vocabulary`` (abbreviation period consumed)."""
    if token.tail.startswith(".") and token.core + "." in vocabulary:
        return token.tail[1:]
    if token.core in vocabulary:
        return token.tail
    return None


def _collect(tokens: list[_Token], position: int, mode: _Mode) -> tuple[int, int, int] | None:
    """Collect ``[particles] word|initial [initial] [particles] [word] [word]``."""
    span = _Span(position)
    if mode.leading_particles and not _take_leading_particles(tokens, span, mode):
        return None
    if not _take_first(tokens, span, mode):
        return None
    _take_middle_initial(tokens, span, mode)
    _take_inner_particles(tokens, span, mode)
    # A third token only after two listed first names ("Hans Peter Muster").
    if (
        _take_word(tokens, span, mode)
        and len(span.words) == 2
        and all(_is_first_name(word) for word in span.words)
    ):
        _take_word(tokens, span, mode)
    if span.parts < mode.min_parts:
        return None
    return (span.start, span.end, span.position)


def _take_leading_particles(tokens: list[_Token], span: _Span, mode: _Mode) -> bool:
    """Consume leading particles; False if particles are not followed by a name word."""
    position = span.position
    particles = 0
    while particles < _MAX_PARTICLES and position < len(tokens):
        token = tokens[position]
        if token.blocked or token.tail or (token.line_break and (particles or mode.same_line)):
            break
        allowed = _PARTICLES if particles else _LEADING_PARTICLES
        if token.core.casefold() not in allowed:
            break
        particles += 1
        position += 1
    if particles == 0:
        return True
    if not _word(tokens, position, mode.caps, same_line=True)[0]:
        return False
    span.start = tokens[span.position].start
    span.position = position
    return True


def _take_first(tokens: list[_Token], span: _Span, mode: _Mode) -> bool:
    if span.position >= len(tokens):
        return False
    token = tokens[span.position]
    same_line = span.start >= 0 or mode.same_line
    if (
        mode.leading_initial
        and span.start < 0
        and _is_initial_at(tokens, span.position)
        and not (same_line and token.line_break)
    ):
        span.start, span.end, span.parts = token.start, token.end + 1, 1
        span.position += 1
        span.done = bool(token.tail[1:])
        return True
    length, stop = _word(tokens, span.position, mode.caps, same_line=same_line)
    if length == 0:
        return False
    if mode.first_name_required and not _is_first_name(token.core[:length]):
        return False
    if span.start < 0:
        span.start = token.start
    _append(span, token, length, stop)
    return True


def _take_middle_initial(tokens: list[_Token], span: _Span, mode: _Mode) -> None:
    """Initial between two parts ("Oliver J. Smith"), only when a name word follows."""
    if span.done or not _is_initial_at(tokens, span.position):
        return
    token = tokens[span.position]
    if token.tail == "." and _word(tokens, span.position + 1, mode.caps, same_line=True)[0]:
        span.end = token.end + 1
        span.parts += 1
        span.position += 1


def _take_inner_particles(tokens: list[_Token], span: _Span, mode: _Mode) -> None:
    """Particles after a listed first name ("Luzia von Allmen"), only before a name word."""
    if span.done or not span.words or not _is_first_name(span.words[0]):
        return
    position = span.position
    particles = 0
    while particles < _MAX_PARTICLES and position < len(tokens):
        token = tokens[position]
        if token.blocked or token.tail or token.line_break:
            break
        if token.core.casefold() not in _PARTICLES:
            break
        particles += 1
        position += 1
    if particles and _word(tokens, position, mode.caps, same_line=True)[0]:
        span.position = position


def _take_word(tokens: list[_Token], span: _Span, mode: _Mode) -> bool:
    if span.done:
        return False
    length, stop = _word(tokens, span.position, mode.caps, same_line=True)
    if length == 0:
        return False
    _append(span, tokens[span.position], length, stop)
    return True


def _append(span: _Span, token: _Token, length: int, stop: bool) -> None:
    span.words.append(token.core[:length])
    span.end = token.start + length
    span.parts += 1
    span.position += 1
    span.done = stop


def _word(tokens: list[_Token], position: int, caps: bool, *, same_line: bool) -> tuple[int, bool]:
    """(length of the name word at ``position``, name ends after it); (0, False) if none."""
    if position >= len(tokens):
        return (0, False)
    token = tokens[position]
    if token.blocked or (same_line and token.line_break):
        return (0, False)
    length = _name_shape(token.core)
    if length == 0:
        return (0, False)
    word = token.core[:length]
    if word.isupper() and not caps:
        return (0, False)
    if any(part in _NOT_NAMES for part in word.casefold().split("-")):
        return (0, False)
    return (length, bool(token.tail) or length < len(token.core))


def _name_shape(core: str) -> int:
    """Length of the capitalised name word that spans ``core`` (minus a possessive 's), or 0."""
    size = len(core)
    if size < 2 or not (core[0].isalpha() and core[0].isupper()):
        return 0
    position = 1
    while position < size and _is_name_char(core, position):
        position += 1
    if position == size:
        return size
    if position >= 2 and core[position] in _APOSTROPHES and core[position + 1 :] in ("s", "S"):
        return position  # "Baker's" -> "Baker"
    return 0


def _is_name_char(core: str, position: int) -> bool:
    char = core[position]
    if char.isalpha() or unicodedata.category(char).startswith("M"):
        return True
    joiner = char == "-" or char in _APOSTROPHES
    return joiner and position + 1 < len(core) and core[position + 1].isupper()


def _is_initial_at(tokens: list[_Token], position: int) -> bool:
    if position >= len(tokens):
        return False
    token = tokens[position]
    return (
        not token.blocked
        and len(token.core) == 1
        and token.core.isalpha()
        and token.core.isupper()
        and token.tail.startswith(".")
    )


def _is_first_name(word: str) -> bool:
    if word.isupper():
        word = "-".join(part.capitalize() for part in word.split("-"))
    if word in _FIRST_NAMES:
        return True
    parts = word.split("-")
    return len(parts) > 1 and all(part in _FIRST_NAMES for part in parts)
