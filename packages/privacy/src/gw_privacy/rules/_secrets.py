"""Secret and token formats with known prefixes, PEM private key blocks and password
assignments. Every value part has a bounded or possessive quantifier."""

from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import islice, pairwise
from typing import Final

from gw_privacy.rules._common import Candidate
from gw_privacy.types import Certainty, EntityType

RECOGNIZER_SECRET: Final = "rule.secret"  # noqa: S105 - recognizer id, not a secret

_TOKEN_CHAR: Final = r"[A-Za-z0-9_\-]"  # noqa: S105 - character class, not a token
#: Left boundary for prefixed tokens: not inside a longer identifier.
_LEFT: Final = r"(?<![A-Za-z0-9_\-])"
_RIGHT: Final = r"(?![A-Za-z0-9_\-])"

_PREFIXED: Final = re.compile(
    _LEFT
    + "(?:"
    # Provider API keys (sk-, sk-proj-, sk-ant-..., sk-svcacct-, sk-admin-).
    + r"sk-"
    + _TOKEN_CHAR
    + r"{20,1024}+"
    # GitHub tokens.
    + r"|gh[pousr]_[A-Za-z0-9]{30,255}+"
    + r"|github_pat_[A-Za-z0-9_]{22,255}+"
    # GitLab personal access tokens and Hugging Face tokens.
    + r"|glpat-[A-Za-z0-9_\-]{20,255}+"
    + r"|hf_[A-Za-z0-9]{30,255}+"
    # Google API keys.
    + r"|AIza[0-9A-Za-z_\-]{35}"
    # Slack tokens.
    + r"|xox[abprs]-[A-Za-z0-9\-]{10,255}+"
    # Stripe secret and restricted keys.
    + r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,255}+"
    # Gateway API keys of this product (gwk_<id>_<random>, also with environment).
    + r"|gwk_[A-Za-z0-9_\-]{30,200}+"
    # JSON Web Tokens: header and payload are base64url JSON objects.
    + r"|eyJ[A-Za-z0-9_\-]{5,4096}+\.eyJ[A-Za-z0-9_\-]{5,8192}+\.[A-Za-z0-9_\-]{0,4096}+"
    + ")"
    + _RIGHT
)
#: AWS access key ids (exact length, upper case).
_AWS: Final = re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])")
#: PEM private key blocks: header, body (base64 and header lines such as ``DEK-Info``) and the
#: END line if present. Without an END line the finding still covers the body.
_PEM_LABEL: Final = r"(?:[A-Z0-9]{1,20} ){0,3}PRIVATE KEY(?: BLOCK)?"
_PEM: Final = re.compile(
    r"-----BEGIN " + _PEM_LABEL + r"-----"
    r"(?:[A-Za-z0-9+/=:,\s]|-(?!----)){0,16384}+"
    r"(?:-----END " + _PEM_LABEL + r"-----)?"
)
#: Password and key assignments, also with a quoted key (JSON), a marker ("Passwort*",
#: "Passwort (neu)", "**Passwort**", "**Passwort:**"), a connecting word with or without
#: separator ("Das Passwort lautet: ...", "The password is ..."), a value on the next line after
#: a separator at the end of a line, a value in angle brackets or after an inline tag
#: ("<Sommer2026!>", "<code>...") and plural keywords ("Passwords:", only for password-like
#: values); the finding covers the value only. Password and key words may end a compound,
#: dotted or camelCase key (``Initialpasswort``, ``DB_PASSWORD``, ``spring.datasource.password``,
#: ``dbPassword``); the short words must stand alone (``OLDPWD``) or end a camelCase key
#: (``apiToken``, ``jwtSecret``). Which values count depends on the keyword and the layout, see
#: ``_assignment``.
_ASSIGNMENT: Final = re.compile(
    r"(?:(?P<plural>passwords|passw(?:\u00f6|oe)rter|kennw(?:\u00f6|oe)rter|passphrases)"
    r"|(?P<password>passwor[dt]|passwd|kennwort|passphrase)"
    r"|(?P<key>api[_\-]?key|access[_\-]?token|secret[_\-]?key|client[_\-]?secret)"
    r"|(?<![A-Za-z0-9])(?P<pwd>pwd|mot de passe|mdp)"
    r"|(?P<short>(?<![A-Za-z0-9])(?:secret|token|pw)|(?<=[a-z])(?-i:Token|Secret)))"
    r"[\"']?(?P<marker>\*{1,2}|[ \t]?\([^()\n]{1,24}\))?"
    r"(?:[ \t]{1,3}(?P<connector>lautet|lauten|ist|is|est)(?![A-Za-z0-9]))?"
    r"(?P<before>[ \t]{0,16})"
    r"(?(connector)(?P<optional>:=|=>|[:=])?|(?P<separator>:=|=>|[:=]))"
    r"(?P<emphasis>\*{1,2}|_{1,2})?"
    r"(?P<after>[ \t]{0,16})(?P<newline>\r?\n[ \t]{0,16})?"
    r"(?P<quote>[\"']?)(?P<angle><(?:(?:b|i|u|em|strong|code|kbd|samp|tt|mark|span)>)?)?"
    r"(?P<value>[^\s\"'<>]{1,128}+)",
    re.IGNORECASE,
)
#: Longest value; a value that reaches it continues and is never a mask or a word.
_MAX_VALUE: Final = 128
#: Shortest value that counts on its own.
_MIN_VALUE: Final = 6
#: Characters of code rather than of a credential (``token = tokens[i]``, ``secret: Dict[``).
_CODE_CHARS: Final = frozenset("()[]{},;`")
_DIGIT: Final = re.compile(r"\d")
_LETTER: Final = re.compile(r"[^\W\d_]")
#: A character that is no letter, digit, blank, hyphen, dot or apostrophe ("Sommer!26").
_SYMBOL: Final = re.compile(r"[^\w\s.\-'\u2019]")
#: Sentence punctuation after a value ("API-Key: hinterlegt.").
_TRAILING_PUNCTUATION: Final = ".,;:!?"
#: Punctuation that does not count toward the length of a value with a digit or symbol: a
#: trailing "!" or "?" does ("Hund1!" has six characters).
_LENGTH_PUNCTUATION: Final = ".,;:"
#: Punctuation that ends a sentence: the look-ahead after a status word stops there.
_SENTENCE_END: Final = ".!?;"
#: Brackets and quotation marks around a value ("(abgelaufen)", "`********`").
_PAIRS: Final = {
    "(": ")",
    "[": "]",
    "{": "}",
    "\u00ab": "\u00bb",
    "\u201e": "\u201c",
    "\u201c": "\u201d",
    "\u2018": "\u2019",
    "`": "`",
}
_CLOSING: Final = ")]}\u00bb\u201c\u201d\u2019`"
#: Characters of a masked value ("********", "xxxx-xxxx", "\u2022\u2022\u2022\u2022").
_MASK_CHARS: Final = frozenset("*\u2022\u25cf\u00b7#xX_-.=~+")
#: A count or a price after ``token`` ("Max. Token: 128000", "pro Token: 0.000015", "$10.00/1M",
#: "1000-2000"). Bounded, so that a long digit string stays a secret ("token: 48151623").
_NUMBER: Final = (
    r"(?:[0-9]{1,3}(?:[.,'\u2019][0-9]{3})*(?:[.,][0-9]{1,8})?|[0-9]{1,7}(?:[.,][0-9]{1,8})?)"
)
_CURRENCY: Final = r"(?:[$\u20ac\u00a3]|CHF|USD|EUR|Fr\.)"
_UNIT: Final = r"(?:/(?:1?[KkMm]|Mio\.?|[^\W\d_]{1,12}\.?))"
_QUANTITY: Final = r"[~\u2248]?" + _NUMBER + r"[KkMm]?"
_AMOUNT: Final = re.compile(
    _CURRENCY
    + r"?"
    + _QUANTITY
    + r"(?:[\-\u2013/]"
    + _QUANTITY
    + r")?"
    + _CURRENCY
    + r"?"
    + _UNIT
    + r"?"
)
#: A price with a currency ("$2.99/Monat", "36$/Jahr", "CHF 1'234.50"): no credential.
_PRICE: Final = re.compile(
    r"(?:"
    + _CURRENCY
    + r"[ \t]?"
    + _QUANTITY
    + r"|"
    + _QUANTITY
    + r"[ \t]?"
    + _CURRENCY
    + r")"
    + _UNIT
    + r"?"
)
#: A price also needs a decimal or thousands separator or a unit: "2026CHF" and "$1234567"
#: stay credentials.
_PRICE_MARK: Final = re.compile(r"[.,'\u2019][0-9]|/|[0-9][KkMm]")
#: Dates and times are no credentials after a status word ("abgelaufen am 01.12.2026"), unless a
#: linking word stands before them ("zurueckgesetzt auf 15.03.1985").
_DATE_TIME: Final = re.compile(
    r"\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2}(?:[T ]\d{1,2}:\d{2}(?::\d{2})?)?"
    r"|\d{1,2}:\d{2}(?::\d{2})?(?:Uhr|h)?"
)
#: Template values and references instead of a credential: "${DB_PASSWORD}", "{{passwort}}",
#: "[Passwort]", "%DB_PASSWORD%", "$DB_PASSWORD", "YOUR_API_KEY", "your-api-key-here",
#: "dein-schluessel", "my-password", "changeme", "!vault", "process.env.PROVIDER_API_KEY",
#: "os.environ.get(", a quoted command substitution ("$(cat /run/secrets/db_password)"). Names
#: with a digit are no template ("{Sommer2026}", "ADMIN_PASS_2026").
_PLACEHOLDER: Final = re.compile(
    r"\$\([^()\n]{1,100}\)"
    r"|\$\{[A-Za-z_][\w:.]{0,100}\}"
    r"|\$\{[A-Za-z_]\w{0,100}:?\?[^{}\s]{0,100}\}"
    r"|\$\{\{[ \t]?[\w.\-]{1,100}[ \t]?\}\}"
    r"|\{\{[ \t]?[A-Za-z_.\-]{1,60}[ \t]?\}\}"
    r"|\{[A-Za-z_][A-Za-z_.\-]{0,60}\}"
    r"|\[(?![a-z]{4}(?:-[a-z]{4}){3}\])[A-Za-z\u00c0-\u024f _\-]{1,60}\]"
    r"|%[A-Za-z_]{1,61}%"
    r"|\$[A-Z_]{1,61}"
    r"|(?:[A-Z]+_)*(?:API_?KEY|KEY|TOKEN|SECRET|PASSWORD|PASSWORT|PASS|PWD|CREDENTIALS?)"
    r"(?:_[A-Z]+)*"
    r"|(?i:(?:your|dein|deine|ihr|ihre)[\-_]?(?:api[\-_]?)?"
    r"(?:key|schl(?:ue|\u00fc)ssel|password|passwort|kennwort|token|secret)(?:[\-_](?:here|hier))?)"
    r"|(?i:(?:my|mein|meine)[\-_](?:api[\-_]?)?"
    r"(?:key|schl(?:ue|\u00fc)ssel|password|passwort|kennwort|token|secret)(?:[\-_](?:here|hier))?)"
    r"|(?i:(?:api[\-_]?key|key|password|passwort|token|secret|schl(?:ue|\u00fc)ssel)"
    r"[\-_](?:here|hier))"
    r"|(?i:(?:[a-z\-]{0,40}[\-_])?change[\-_]?(?:me|it|this)(?:[\-_][a-z\-]{0,40})?)"
    r"|!vault"
    r"|(?:os\.environ|os\.getenv|process\.env|import\.meta\.env|System\.getenv|getenv\(|ENV\["
    r"|env\(|Rails\.application\.credentials)\S{0,100}"
)
#: A shell or compose default ("${PG_PASS:-Sommer2026!}"): the default is decided as a value.
_DEFAULTED: Final = re.compile(r"\$\{[A-Za-z_]\w{0,100}:?[\-=]([^{}\s]{0,100})\}")
#: A keyword inside such a template ("${POSTGRES_PASSWORD:-postgres}").
_TEMPLATE_NAME: Final = re.compile(r"\$\{\w{0,100}\Z")
#: Code after a compound key or after "=>"/":=": member access, a call or index, an identifier
#: that ends a statement ("password.length", "form.value.password;", "os.Getenv(").
_CODE: Final = re.compile(
    r"[A-Za-z_$][\w$]*(?:(?:\.|::|->)[A-Za-z_$][\w$]*)+(?:[(\[].*)?[;,]?"
    r"|[A-Za-z_$][\w$]*(?:(?:\.|::|->)[A-Za-z_$][\w$]*)*[(\[].*"
    r"|[A-Za-z_$][\w$.]*[;,]"
)
#: The identifiers of a code value, before a call or an index.
_CODE_HEAD: Final = re.compile(r"[^(\[]*")
#: A character that code values with brackets do not contain ("Kq(7vT!m2Zx" is a password),
#: apart from the names of keyword arguments ("generate_password(length=16)").
_NON_CODE_SYMBOL: Final = re.compile(r"[^\w()\[\].,;$:>\-]")
_KEYWORD_ARGUMENT: Final = re.compile(r"(?<=[(,])[A-Za-z_]\w{0,40}=(?!=)")
#: Digits in brackets after a lower-case word that make a password ("hallo(123)", not "row[2]").
_WORD_DIGITS: Final = 3
#: Capitalized words joined by a dot or with a word in brackets ("Muster.Mann", "Kaffee(Pause)"):
#: a password, unless a code key stands before it (``_code_key``: "self.password =
#: Config.Password").
_CAPITAL_WORDS: Final = re.compile(
    r"[A-Z\u00c0-\u00de][a-z\u00df-\u00ff]{2,}"
    r"(?:\.[A-Z\u00c0-\u00de][a-z\u00df-\u00ff]{2,}|\([A-Z\u00c0-\u00de][a-z\u00df-\u00ff]{2,}\))"
)
#: A call on a dotted lower-case name, code also without a code context ("getpass.getpass()",
#: "secrets.token_hex(32)", "z.string().min(12,").
_CALL: Final = re.compile(r"[a-z_$][\w$]*(?:\.[a-z_$][\w$]*)+\(.*")
#: Validation rules in code ("required|string|min:12").
_RULE_STRING: Final = re.compile(r"[a-z_]+(?::[^|\s]+)?(?:\|[a-z_]+(?::[^|\s]+)?)+")
_RULE_WORDS: Final = frozenset(
    {"required", "string", "min", "max", "confirmed", "email", "nullable", "sometimes", "size"}
)
#: Words joined by hyphens, underscores or dots, without digits ("Header-basiert", ".env-Datei",
#: "Gross-").
_JOINED_WORDS: Final = re.compile(r"\.?[^\W\d_]+(?:[\-_.'\u2019][^\W\d_]+)*-?")
_JOINT: Final = re.compile(r"[\-_.'\u2019]")
#: Short words that make joined words a phrase ("generated-on-first-start").
_FUNCTION_WORDS: Final = frozenset(
    {"on", "at", "by", "in", "of", "to", "for", "the", "and", "or", "am", "im", "zu", "und"}
    | {"oder", "mit", "von", "per", "via", "le", "la", "de", "du", "et", "ou"}
)
#: App password format (xxxx-xxxx-xxxx-xxxx): a credential even after a key keyword. With
#: blanks ("abcd efgh ijkl mnop") only after an app keyword ("App-Passwort") and where no
#: further word follows ("App password: will work only when ..." is prose).
_APP_PASSWORD: Final = re.compile(r"[a-z]{4}(?:-[a-z]{4}){3}")
_APP_PASSWORD_BLANKS: Final = re.compile(r"[a-z]{4}(?: [a-z]{4}){3}(?!\w)(?![ \t]+[^\W\d_])")
_APP_KEYWORD: Final = re.compile(r"(?<![A-Za-z])app[\- ]?\Z", re.IGNORECASE)
_APP_PASSWORD_LENGTH: Final = 19
#: The next blank-separated word after a value on the same line.
_NEXT_WORD: Final = re.compile(r"[ \t]{1,16}(\S{1,64})")
#: Look-ahead after a status word, mask or template on the same line.
_LOOKAHEAD_TOKENS: Final = 10
_LOOKAHEAD_CHARS: Final = 160
_TOKEN: Final = re.compile(r"\S{1,128}+")
#: A symbol in a following token; slashes of paths ("infra/db") do not count.
_TOKEN_SYMBOL: Final = re.compile(r"[^\w\s.\-'\u2019/]")
#: E-mail addresses, numeric settings ("m=65536") and long digit runs in the look-ahead.
_EMAIL_LIKE: Final = re.compile(r"[^@\s]+@[\w.\-]+\.[A-Za-z]{2,}")
_NUMERIC_SETTING: Final = re.compile(r"[a-z_]{1,12}=[0-9.,]+")
_DIGIT_RUN: Final = re.compile(r"[0-9]{6,}")
#: Digit groups of a token: letters and two or more digit groups are a random or leet password
#: ("S3cr3t", "Xk7pQ9mZ2aBcDeFg"), unless the token is hexadecimal (a hash or commit id).
_DIGIT_GROUP: Final = re.compile(r"[0-9]+")
_HEX: Final = re.compile(r"[0-9a-f]+|[0-9A-F]+")
#: Words after which the next token is the new value ("zurueckgesetzt auf 482913", "reset, now
#: Summer2026").
_LINKING_WORDS: Final = frozenset(
    {"to", "auf", "zu", "en", "jetzt", "nun", "now", "neu", "new", "temporary", "initial"}
)
#: A token that ends with a password word links too ("Initialkennwort Start2026", "temporary
#: password Welcome2026").
_KEYWORD_END: Final = re.compile(r"(?:passwor[dt]|kennwort|passwd)\Z", re.IGNORECASE)
#: Labels with a colon after which the next token is the new value ("Neu: ...").
_LABEL_WORDS: Final = frozenset(
    {"neu", "neues", "new", "one", "temporary", "temp", "tempor\u00e4r", "temporaer", "initial"}
    | {"folgendes", "folgende", "lautet", "nouveau", "temporaire", "provisoire"}
)
#: List bullets: on the next line after a label the look-ahead runs on that line.
_BULLETS: Final = frozenset({"-", "*", "\u2022", "\u2013"})
#: Short status words that start the look-ahead like a status word ("Passwort: neu ...").
_SHORT_STATUS: Final = frozenset({"neu", "new", "now", "jetzt", "temp", "tmp"})
#: Labels in brackets that continue the look-ahead ("zurueckgesetzt (neu: Sommer2026!)").
_BRACKET_LABELS: Final = _LABEL_WORDS | _SHORT_STATUS
#: Identifiers in the look-ahead that mix letters, digits and symbols: a user, host, path, time,
#: ticket, device or length ("CONTOSO\\jsmith2", "\\\\fs01\\home$", "C:\\Users\\mm01",
#: "srv-app07:8443", "2026-12-01T08:00:00Z", "#SR-20261215-0042", "#prio2", "Ticket#4711",
#: "3C:22:FB:1A:9E:07", "target=CORP\\jdoe2", "14-character").
_ID_SHAPE: Final = re.compile(
    r"[A-Za-z][\w.\-]*\\[\w.\-$]+"
    r"|\\\\[\w.\-$\\]+"
    r"|[A-Za-z]:\\[\w.\-$\\]*"
    r"|(?=[\w.\-]*[\d.\-])[\w.\-]+:\d{2,5}"
    r"|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?(?:Z|[+\-]\d{2}:?\d{2})?"
    r"|#[A-Z]{1,5}-?\d[\w\-]*|#[a-z]{2,12}\d{1,2}"
    r"|(?:[Tt]icket|SR|INC|REQ|CHG|RITM|[Cc]ase)#\d+"
    r"|[0-9A-Fa-f]{2}(?:[:\-][0-9A-Fa-f]{2}){5}"
    r"|(?:user|target|by|host|account|src|dst|uid|sid|event)=\S+"
    r"|\d{1,3}-(?:stellig|stelliges|characters?|chars?|zeichen|digits?|caract\u00e8res)"
)
#: Code and assignments after a short word in the look-ahead ("per f(x)", "key=...").
_CODE_SIGN: Final = re.compile(r"[=()]")
#: After "ist"/"is" without a separator (``_bare_value``): adverbs before the value ("ist jetzt",
#: "is still", "ist ab sofort"), how many tokens are read, and an introducing word with a colon
#: ("ist folgendes:", "is now:", "is as follows:", "est le suivant :").
_ADVERBS: Final = frozenset(
    {"jetzt", "nun", "now", "still", "noch", "immer", "wieder", "weiterhin", "aktuell", "ab"}
    | {"sofort", "\u00fcbrigens", "uebrigens", "currently", "maintenant", "d\u00e9sormais"}
    | {"desormais", "toujours", "n\u00e4mlich", "naemlich", "eigentlich", "einfach", "simply"}
    | {"just", "actually"}
)
_ADVERB_TOKENS: Final = 4
_INTRODUCER: Final = re.compile(
    r"(?:(?:jetzt|nun|now|neu|new|folgendes|folgende|wie folgt|as follows|the following"
    r"|following|le suivant|la suivante|suivant|suivante|maintenant)[ \t]{0,2}){1,2}:",
    re.IGNORECASE,
)
_TOKEN_AT: Final = re.compile(r"[ \t]{0,16}+(\S{1,128}+)")
#: Words that may follow such a value: the sentence goes on without describing it ("ist
#: Start2026 und gilt bis Freitag", "is Welcome2026 until Friday").
_BARE_FOLLOWERS: Final = frozenset(
    {"if", "and", "und", "or", "oder", "but", "aber", "bitte", "please", "for", "f\u00fcr", "fuer"}
    | {"until", "bis", "so", "also", "then", "dann", "ok", "okay", "thanks", "danke", "et"}
    | {"merci", "btw"}
)
#: Technical adjectives after "ist"/"is" ("Base64-kodiert", "RS256-signed", "32-stellig",
#: "32-byte", "256bit"), hash and cipher names ("SHA256", "Argon2id", "AES-256") and hyphenated
#: adjectives ("2FA-protected", "ISO27001-konform"): no credential.
_TECH_TERM: Final = re.compile(
    r"[\w\-]*\d[\w\-]*-(?:signed|signiert|encoded|kodiert|codiert|stellig|bit|byte|bytes|chars?"
    r"|characters?|zeichen|digits?|random|hex|encrypted|verschl(?:\u00fc|ue)sselt|based|basiert"
    r"|hashed|gehasht)"
    r"|\d{1,4}(?:bit|bits|byte|bytes|chars?|zeichen|stellig|digits?)",
    re.IGNORECASE,
)
_HASH_NAME: Final = re.compile(
    r"sha[\-_]?(?:1|224|256|384|512)|sha3[\-_]?(?:224|256|384|512)|argon2(?:id|i|d)?"
    r"|pbkdf2(?:[\-_]sha(?:1|256|512))?|aes[\-_]?(?:128|192|256)(?:[\-_](?:gcm|cbc))?"
    r"|rsa[\-_]?\d{3,4}|[rhep]s(?:256|384|512)|ed25519|x25519|crc32|base64"
    r"|hmac[\-_]sha(?:1|256|512)",
    re.IGNORECASE,
)
_HYPHEN_ADJECTIVE: Final = re.compile(
    r"\d{1,3}[\-\u2013][^\W\d_]+|[\w\-]*\d[\w\-]*-[a-z\u00df-\u00ff]{3,}"
)
#: Words that are prose after a password keyword only in a phrase, quoted or in brackets: as the
#: only word they are a (weak) password ("Login: admin, Passwort: password").
_VALUE_WORDS: Final = frozenset({"passwort", "password", "kennwort", "passphrase"})
#: What may stand before the key of a label in a language file ("login.", "    "), and how far
#: back the start of the line is searched.
_KEY_PATH: Final = re.compile(r"[ \t]*[\w.\-]*")
_KEY_PATH_CHARS: Final = 128
#: A user name next to such a line: a credential block, not a language file ("user:
#: admin\npassword: Password"; "username: Benutzername" is a label).
_USER_FIELD: Final = re.compile(
    r"[ \t]*[\w.\-]*(?i:user|username|user_name|login|benutzer|benutzername|account)[\"']?"
    r"[ \t]*[:=][ \t]*[\"']?[a-z0-9]"
)
#: First words of quoted UI texts and validation messages ('"password": "Must be at least ...').
_PHRASE_STARTS: Final = frozenset(
    {"must", "at", "min", "max", "minimum", "maximum", "your", "paste", "the", "enter", "please"}
    | {"required", "should", "choose", "use", "type", "invalid", "wrong", "bitte", "muss", "mind"}
    | {"mindestens", "ihr", "dein", "deine", "geben", "eingeben", "\u00e4ndern", "aendern", "votre"}
    | {"veuillez", "saisissez", "saisir", "doit", "entrez"}
)
#: Length units of validation messages ('"Needs 12+ characters"', '"Nur 8 bis 64 Zeichen"') and
#: the decoration around a word of a quoted text.
_LENGTH_UNITS: Final = frozenset(
    {"zeichen", "characters", "character", "chars", "digits", "letters", "buchstaben", "stellen"}
    | {"ziffern", "caract\u00e8res", "caracteres"}
)
_WORD_DECORATION: Final = _TRAILING_PUNCTUATION + "()\"'\u00ab\u00bb"
#: Words of a rule or request that mark a UI text also later in it ('"Zu kurz - mindestens 12
#: Zeichen"', '"Too short (min. 12 characters)"'), unlike common words of a passphrase ('"Meet
#: me at the station 2026"').
_LATER_UI_WORDS: Final = frozenset(
    {"must", "min", "max", "required", "should", "invalid", "please", "bitte", "muss", "mind"}
    | {"mindestens", "eingeben", "veuillez", "saisissez", "saisir", "doit", "entrez"}
)
#: Words of a password rule after a count ('"Requires 1 uppercase letter and 1 number"').
_COUNT: Final = re.compile(r"\d{1,3}\+?")
_COUNTED_WORDS: Final = _LENGTH_UNITS | frozenset(
    {"letter", "number", "numbers", "digit", "symbol", "symbols", "uppercase", "lowercase"}
    | {"special", "sonderzeichen", "ziffer", "zahl", "zahlen", "buchstabe", "grossbuchstabe"}
    | {"grossbuchstaben", "kleinbuchstabe", "kleinbuchstaben", "chiffre", "chiffres"}
    | {"majuscule", "majuscules", "minuscule", "minuscules"}
)
#: An empty value in a template whose next line is the next field ("DB_PASSWORD=\nDB_PORT=5432",
#: "password =\nusername = noreply").
_NEXT_FIELD: Final = re.compile(
    r"(?:[A-Z][A-Z0-9_]*|[a-z][a-z0-9_]*(?:[.\-][a-z0-9_]+)*)[ \t]*=(?!=)"
)
#: Pagination cursors and secret object names before a camelCase Token/Secret ("nextPageToken",
#: "NextToken", "continuationToken", "existingSecret"): no keyword.
_CURSOR: Final = re.compile(
    r"(?:next|page|sync|continuation|cancellation|existing|resume|pagination|cursor)\Z",
    re.IGNORECASE,
)
_CURSOR_CHARS: Final = 12
#: The fixed start of a prefixed token; a placeholder repeats one character after it
#: ("glpat-xxxx...", "hf_XXXX...", "sk-proj-xxxx...").
_TOKEN_PREFIX: Final = re.compile(
    r"sk-(?:proj-)?|gh[pousr]_|github_pat_|glpat-|hf_|xox[abprs]-|[rs]k_(?:live|test)_|gwk_"
)
#: A file path after ``pwd`` (print working directory): "pwd: /home/anna/projekte".
_PATH: Final = re.compile(r"(?:~|[A-Za-z]:)?[/\\][\w.\-/\\]*")
_NON_BLANK_RUN: Final = re.compile(r"\S+")
#: Line and unit separators that the normalizer keeps (vertical tab, form feed, U+001C-001F,
#: NEL, U+2028/2029): the secret rule reads them as a line break or a blank.
_SEPARATORS: Final = re.compile("[\x0b\x0c\x1c-\x1f\x85\u2028\u2029]")
_SEPARATOR_TABLE: Final = str.maketrans(
    dict.fromkeys("\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029", "\n") | {"\x1f": " "}
)
#: Field delimiters of connection and query strings ("Token=...;Database=app"): only where
#: another field follows ("PW: Haus&Garten2026" is one value).
_DELIMITER: Final = re.compile(r"[;,&](?=[A-Za-z_][\w.\-]*=)")
#: Status and prose words after a password keyword ("Passwort: zurueckgesetzt", "Password:
#: changed"), lower case as compared after ``casefold``. Every other plain word stays a
#: HEURISTIC finding (people choose words as passwords, fail closed).
_PROSE_WORDS: Final = frozenset(
    {
        # German
        "zur\u00fcckgesetzt",
        "zurueckgesetzt",
        "zur\u00fccksetzen",
        "zuruecksetzen",
        "ge\u00e4ndert",
        "geaendert",
        "\u00e4ndern",
        "aendern",
        "abgelaufen",
        "erhalten",
        "vergessen",
        "aktiviert",
        "deaktiviert",
        "mindestens",
        "gesperrt",
        "entsperrt",
        "g\u00fcltig",
        "gueltig",
        "ung\u00fcltig",
        "ungueltig",
        "falsch",
        "korrekt",
        "richtig",
        "erforderlich",
        "notwendig",
        "ben\u00f6tigt",
        "benoetigt",
        "hinterlegt",
        "vorhanden",
        "gesetzt",
        "versendet",
        "verschickt",
        "gesendet",
        "separat",
        "getrennt",
        "ausstehend",
        "unbekannt",
        "beantragt",
        "angefordert",
        "verschl\u00fcsselt",
        "verschluesselt",
        "gespeichert",
        "generiert",
        "erstellt",
        "vergeben",
        "pers\u00f6nlich",
        "persoenlich",
        "tempor\u00e4r",
        "temporaer",
        "eingeben",
        "festlegen",
        "w\u00e4hlen",
        "waehlen",
        "mindestl\u00e4nge",
        "mindestlaenge",
        "anforderungen",
        "richtlinie",
        "sicher",
        "unsicher",
        "schwach",
        "identisch",
        "abweichend",
        "leider",
        "werden",
        "wurden",
        "m\u00fcssen",
        "muessen",
        "sollte",
        "sollten",
        "bereits",
        "korrigiert",
        "angepasst",
        "aktualisiert",
        "erneuert",
        "rotiert",
        "widerrufen",
        "gel\u00f6scht",
        "geloescht",
        "entfernt",
        "fehlend",
        "fehlerhaft",
        "abgelehnt",
        "akzeptiert",
        "best\u00e4tigt",
        "bestaetigt",
        "zugestellt",
        "mitgeteilt",
        "\u00fcbermittelt",
        "uebermittelt",
        "telefonisch",
        "m\u00fcndlich",
        "muendlich",
        "schriftlich",
        "beiliegend",
        "sp\u00e4ter",
        "spaeter",
        "ausgeblendet",
        "verborgen",
        "maskiert",
        "geschw\u00e4rzt",
        "geschwaerzt",
        "optional",
        "pflichtfeld",
        "folgendes",
        "folgende",
        "passwort",
        "password",
        "kennwort",
        "passphrase",
        "erfolgreich",
        "unver\u00e4ndert",
        "unveraendert",
        "entspricht",
        "standard",
        "example",
        "beispiel",
        "lieber",
        "aktiv",
        "inaktiv",
        "erneut",
        "nochmals",
        "zur\u00fccksetzung",
        "zuruecksetzung",
        "successfully",
        "successful",
        "reset",
        "expires",
        "expiring",
        "sample",
        "placeholder",
        "stimmt",
        "ung\u00fcltige",
        "ungueltige",
        "falsche",
        "verwenden",
        "aktuelles",
        "keines",
        "automatisch",
        "zuf\u00e4llig",
        "zufaellig",
        "benutzerdefiniert",
        "niemals",
        "bekannt",
        "mehrere",
        "should",
        "cannot",
        "contains",
        "medium",
        "excellent",
        "retype",
        "mismatch",
        "compromised",
        "breached",
        "leaked",
        "never",
        "choisissez",
        "faible",
        "robuste",
        "s\u00e9curis\u00e9",
        "securise",
        "personnel",
        "erron\u00e9",
        "errone",
        "enregistr\u00e9",
        "enregistre",
        "nouveau",
        "jamais",
        "komplex",
        "communiqu\u00e9",
        "communique",
        "geburtsdatum",
        "personalnummer",
        "vertraulich",
        "verlangt",
        "fehlgeschlagen",
        "veraltet",
        "kompromittiert",
        "mittel",
        "confidentiel",
        "bloqu\u00e9",
        "bloque",
        "verrouill\u00e9",
        "verrouille",
        "d\u00e9fini",
        "defini",
        "v\u00e9rifi\u00e9",
        "verifie",
        "g\u00e9n\u00e9r\u00e9",
        "genere",
        # English
        "changed",
        "expired",
        "required",
        "forgotten",
        "missing",
        "invalid",
        "incorrect",
        "correct",
        "updated",
        "enabled",
        "disabled",
        "locked",
        "unlocked",
        "hashed",
        "encrypted",
        "stored",
        "generated",
        "created",
        "assigned",
        "pending",
        "unknown",
        "provided",
        "received",
        "string",
        "number",
        "boolean",
        "integer",
        "hidden",
        "masked",
        "redacted",
        "protected",
        "minimum",
        "maximum",
        "length",
        "policy",
        "strength",
        "strong",
        "please",
        "change",
        "choose",
        "separately",
        "separate",
        "mandatory",
        "needed",
        "rotated",
        "revoked",
        "deleted",
        "removed",
        "rejected",
        "accepted",
        "confirmed",
        "verified",
        "unchanged",
        "supplied",
        "emailed",
        "shared",
        "secure",
        "insecure",
        "unique",
        "temporary",
        "default",
        # French
        "modifi\u00e9",
        "modifie",
        "oubli\u00e9",
        "oublie",
        "expir\u00e9",
        "expire",
        "requis",
        "obligatoire",
        "r\u00e9initialis\u00e9",
        "reinitialise",
        "invalide",
        "valide",
        "envoy\u00e9",
        "envoye",
        "inconnu",
        "chang\u00e9",
        "masqu\u00e9",
        "chiffr\u00e9",
        "temporaire",
        "longueur",
        "identique",
        "diff\u00e9rent",
        "different",
    }
)


def find_secrets(view: str) -> list[Candidate]:
    if _SEPARATORS.search(view) is not None:
        view = view.translate(_SEPARATOR_TABLE)  # same length, offsets stay valid
    found: list[Candidate] = []
    for match in _PREFIXED.finditer(view):
        token = match.group()
        if _is_sample_token(token):
            continue  # "glpat-xxxx...": the placeholder of a setup guide
        certainty = Certainty.CONFIRMED
        if token.startswith("sk-") and not _looks_random(token[3:]):
            certainty = Certainty.HEURISTIC  # fail closed: maybe a hyphenated word
        found.append(_candidate(match.start(), match.end(), certainty))
    found.extend(_candidate(m.start(), m.end()) for m in _AWS.finditer(view))
    for match in _PEM.finditer(view):
        start, end = match.span()
        while view[end - 1].isspace():  # the header itself ends with "-----"
            end -= 1
        found.append(_candidate(start, end))
    position = 0
    while (assigned := _ASSIGNMENT.search(view, position)) is not None:
        assignment = _assignment(assigned)
        if assignment is None:
            # Resume inside the rejected value: "token=abc;password=..." must not hide the
            # password behind the short keyword (keyword and separator come first, so the
            # position always advances).
            position = assigned.start("value")
        else:
            found.append(assignment)
            position = max(assigned.end(), assignment.end)
    return found


def _assignment(match: re.Match[str]) -> Candidate | None:
    """Decide one assignment. A value with a digit or a symbol is CONFIRMED; a plain word is
    HEURISTIC after a password keyword (people choose words, fail closed). Not reported: masks,
    templates and references ("${DB_PASSWORD}"), prose after a key keyword, code, and a plain
    word that starts a phrase where prose is likely (compound key, marker, "=>", ":=", "ist",
    aligned blanks, next line). A status word, mask or template that starts the value does not
    hide a credential that follows ("Password: changed to Summer2026!"). Trailing sentence
    punctuation does not change the decision; the finding keeps it."""
    view = match.string
    start, end = match.span("value")
    value = match.group("value")
    if match.group("newline") and _NEXT_FIELD.match(view, start) is not None:
        return None  # an empty value in a template: the next line is the next field
    if match.group("short") is not None:
        return _short_assignment(match)
    if len(value) >= _MAX_VALUE:
        return _candidate(start, _run_end(view, end))  # continues: neither mask nor word
    if match.group("plural") is not None or _app_password_with_blanks(match):
        return _fixed_form(match)
    default = _template_default(match)
    if default is not None:
        return _candidate(start, end) if _default_counts(default) else None
    return _value_form(match)


def _fixed_form(match: re.Match[str]) -> Candidate | None:
    """Plural keywords and app passwords with blanks ("abcd efgh ijkl mnop"). Plural keywords
    head lists and policies, so only a password-like value counts ("Passwords: Summer2026!")."""
    start, end = match.span("value")
    if match.group("plural") is None:
        return _candidate(start, start + _APP_PASSWORD_LENGTH)
    return _candidate(start, end) if _token_kind(match.group("value")) is _STRONG else None


def _template_default(match: re.Match[str]) -> str | None:
    """The default of a shell or compose template ("${PG_PASS:-Sommer2026!}"), also where the
    keyword is the name of the template ("${POSTGRES_PASSWORD:-postgres}"); else None."""
    view = match.string
    value = match.group("value")
    defaulted = _DEFAULTED.fullmatch(value.rstrip(_TRAILING_PUNCTUATION))
    if defaulted is not None:
        return defaulted.group(1)
    if (
        match.group("separator") == ":"
        and value[0] in "-="
        and _TEMPLATE_NAME.search(view, max(0, match.start() - 101), match.start()) is not None
    ):
        return value[1:].split("}")[0]
    return None


def _value_form(match: re.Match[str]) -> Candidate | None:
    """Empty form fields, templates and quoted phrases; then words and values."""
    view = match.string
    start, end = match.span("value")
    value = match.group("value")
    if match.group("newline") and value.endswith(":"):
        return None  # an empty form field followed by the next label
    trimmed = value.rstrip(_TRAILING_PUNCTUATION)
    resume = _template_end(match, trimmed)
    if resume is not None:
        look = resume != _NO_LOOK and _may_look_ahead(match)
        return _following(view, resume, "") if look else None
    quote = match.group("quote")
    if quote and not view.startswith(quote, end):
        decided, phrase = _quoted_phrase(view, start, end, quote)
        if decided:
            return phrase
    return _word_or_value(match, trimmed)


def _template_end(match: re.Match[str], trimmed: str) -> int | None:
    """Where the look-ahead resumes after a template value ("[temporaeres Passwort]"),
    ``_NO_LOOK`` after a template that ends the decision ("${DB_PASSWORD}", "<password>"), or
    None for no template."""
    view = match.string
    start, end = match.span("value")
    closing = _bracketed_placeholder(view, start, match.group("value"))
    if closing is not None:
        return closing
    if _is_placeholder(trimmed):
        return end if trimmed.startswith("[") else _NO_LOOK
    if match.group("angle") == "<" and _JOINED_WORDS.fullmatch(trimmed.strip("*_")) is not None:
        return _NO_LOOK  # a template in angle brackets ("<password>", "<hier-einsetzen>")
    return None


def _word_or_value(match: re.Match[str], trimmed: str) -> Candidate | None:
    """After "ist"/"is" without a separator see ``_bare_value``. A mask, list bullet, label,
    status word or short status word starts the look-ahead, and so does another short word
    ("Passwort: von der IT auf Winter2026 zurueckgesetzt", "Password: was reset to ...");
    other short values are no credential; the rest goes to ``_value_decision``."""
    if _bare_connector(match):
        return _bare_value(match)
    end = match.end("value")
    value = match.group("value")
    unwrapped = _unwrap(trimmed)
    core = unwrapped.strip("*_").rstrip(_TRAILING_PUNCTUATION)
    long_enough = _long_enough(value, core)
    trigger = (
        value in _BULLETS
        or (bool(unwrapped) and _MASK_CHARS.issuperset(unwrapped))
        or (core.isalpha() and value.endswith(":"))  # the label of the next field
        or _is_status_word(match, trimmed, core)
        or (not long_enough and core.casefold() in _SHORT_STATUS)
    )
    if trigger:
        return _following(match.string, end, value) if _may_look_ahead(match) else None
    if not long_enough:
        if core.isalpha() and _may_look_ahead(match):
            return _following(match.string, end, value, after_word=True)
        return None
    return _value_decision(match, unwrapped, core)


def _may_look_ahead(match: re.Match[str]) -> bool:
    """The look-ahead runs neither inside quotes, nor on the next line (except after a list
    bullet: "Passwort:\\n- Sommer2026!"), nor after "ist"/"is" without a separator ("Das
    Passwort ist in 1Password gespeichert")."""
    next_line = bool(match.group("newline")) and match.group("value") not in _BULLETS
    return not match.group("quote") and not next_line and not _bare_connector(match)


def _is_status_word(match: re.Match[str], trimmed: str, core: str) -> bool:
    """A status or prose word ("geaendert", "siehe"). A password word alone is a (weak) value
    ("Login: admin, Passwort: password"); quoted, in brackets or before more words it is
    prose, and so is the translation of a key in a language file (``_label_translation``)."""
    if not _is_prose(core):
        return False
    return (
        core.casefold() not in _VALUE_WORDS
        or bool(match.group("quote"))
        or trimmed != core
        or _phrase_follows(match.string, match.end("value"))
        or _label_translation(match, core)
    )


def _label_translation(match: re.Match[str], core: str) -> bool:
    """A capitalized password word after a lower-case key that starts its line, alone or after
    a key path: a label in a language file ("login.password=Passwort", "    password: Kennwort").
    A key after other text ("Login: admin, Passwort: password"), written with capitals
    ("Passwort: password") or next to a user name ("user: admin\npassword: Password") keeps
    the value."""
    view = match.string
    keyword = match.group("password") or match.group("key") or match.group("pwd") or ""
    if not keyword.islower() or not core[0].isupper():
        return False
    window = max(0, match.start() - _KEY_PATH_CHARS)
    line_start = view.rfind("\n", window, match.start()) + 1
    if line_start == 0 and window > 0:
        return False  # bounded: a longer start of the line is no key path
    if _KEY_PATH.fullmatch(view, line_start, match.start()) is None:
        return False
    return not _user_next_to(view, line_start, match.end())


def _user_next_to(view: str, line_start: int, end: int) -> bool:
    """The line before or after the label line holds a user name (``_USER_FIELD``)."""
    lines = []
    if line_start > 0:
        window = max(0, line_start - 1 - _KEY_PATH_CHARS)
        previous = view.rfind("\n", window, line_start - 1) + 1
        if previous > 0 or window == 0:
            lines.append((previous, line_start - 1))
    stop = view.find("\n", end, end + _KEY_PATH_CHARS)
    if stop != -1:
        following = view.find("\n", stop + 1, stop + 1 + _KEY_PATH_CHARS)
        lines.append((stop + 1, len(view) if following == -1 else following))
    return any(_USER_FIELD.match(view, first, last) is not None for first, last in lines)


def _app_password_with_blanks(match: re.Match[str]) -> bool:
    """ "Gmail App-Passwort: abcd efgh ijkl mnop": four groups of four letters after an app
    password keyword."""
    view = match.string
    keyword = match.start()
    return (
        match.group("password") is not None
        and _APP_KEYWORD.search(view, max(0, keyword - 4), keyword) is not None
        and _APP_PASSWORD_BLANKS.match(view, match.start("value")) is not None
    )


def _short_assignment(match: re.Match[str]) -> Candidate | None:
    """Short keywords: the value up to the next field ("Token=...;Database=app"). A camelCase
    cursor or object name is no keyword ("nextPageToken", "existingSecret"), and a technical
    adjective or hash name after "ist"/"is" is no value ("Das Token ist Base64-kodiert", "The
    session token is HMAC-SHA256 signed")."""
    view = match.string
    keyword = match.group("short")
    keyword_start = match.start()
    start = match.start("value")
    value = match.group("value")
    camel = keyword_start > 0 and view[keyword_start - 1].islower()
    if camel and _CURSOR.search(view, max(0, keyword_start - _CURSOR_CHARS), keyword_start):
        return None
    head = _DELIMITER.split(value, maxsplit=1)[0]
    core = _unwrap(head.rstrip(_TRAILING_PUNCTUATION)).strip("*_").rstrip(_TRAILING_PUNCTUATION)
    if (
        not core
        or not _long_enough(head, core)
        or _MASK_CHARS.issuperset(core)
        or _is_placeholder(core)
        or not _short_value_counts(keyword, core)
        or (_bare_connector(match) and _technical(core))
    ):
        return None
    end = start + len(head)
    return _candidate(start, _run_end(view, end) if len(head) >= _MAX_VALUE else end)


def _value_decision(match: re.Match[str], unwrapped: str, core: str) -> Candidate | None:
    """A value of at least six characters that is no mask, template or status word. A plain
    word or joined words count as prose where the layout suggests it twice, or once and more
    words follow on the line after ":" or a connecting word ("1Password: Benutzerfreundlich,
    gute Teamverwaltung"); as the only word after "DB_PASSWORD=", "WLAN-Passwort:" or "Das
    WLAN-Passwort ist:", before the arguments of a command ("PGPASSWORD=Kaffeetasse psql -h
    db") and in aligned files ("db_password         = Kaffeetasse") they stay a finding."""
    view = match.string
    start, end = match.span("value")
    before = view[match.start() - 1] if match.start() > 0 else " "
    compound = before.isalnum() or before in "_.-"
    # A marker or a bold label ("**Passwort:**") is a form or glossary layout: one signal.
    marker = match.group("marker") is not None or match.group("emphasis") is not None
    separator = match.group("separator") or match.group("optional")
    arrow = separator in (":=", "=>")
    quote = match.group("quote")
    # Aligned blanks are a table in prose, but not in a config file with "_" or "." keys or
    # around a quoted word ('db_password         = "Kaffeetasse"').
    aligned = (len(match.group("before")) > 3 or len(match.group("after")) > 3) and not (
        before in "_." or (quote and view.startswith(quote, end))
    )
    # A connecting word with a separator is prose where the sentence goes on ("Ein gutes
    # Passwort ist: einzigartig, lang und zufaellig."), not before the end of the line.
    connector = (match.group("connector") or "").casefold() in ("ist", "is", "est")
    more = _NEXT_WORD.match(view, end) is not None
    # "1Password" is a product name, "=>" and ":=" are code or arrows in prose: two signals.
    signals = (
        compound
        + before.isdigit()
        + marker
        + 2 * arrow
        + (connector and more)
        + aligned
        + bool(match.group("newline"))
    )
    # More words after "=" are the arguments of a command ("PGPASSWORD=Kaffeetasse psql -h db",
    # "--password=Kaffeetasse shop"), and so is a word with ":", "/" or "." in it.
    following = _next_word(view, end)
    phrase = (
        following is not None
        and separator != "="
        and not any(char in following.rstrip(_TRAILING_PUNCTUATION) for char in ":/.")
    )
    word_context = signals >= 2 or (signals == 1 and phrase)
    if core.isalpha():
        if match.group("key") is not None or word_context:
            return None
        if more and _KEYWORD_END.search(core) is not None:
            return None  # a description: "DB_PASSWORD     = Datenbankpasswort (Pflicht)"
        if (compound or marker) and match.group("value").endswith(";"):
            return None  # an identifier that ends a statement: "this.userPassword = userPassword;"
        return _candidate(start, end, Certainty.HEURISTIC)
    if _not_a_credential(match, unwrapped, core, compound or marker or arrow, word_context):
        return None
    return _candidate(start, end)


def _bare_connector(match: re.Match[str]) -> bool:
    """ "ist", "is" or "est" without a separator ("The password is ...")."""
    connector = (match.group("connector") or "").casefold()
    return connector in ("ist", "is", "est") and not match.group("optional")


def _bare_value(match: re.Match[str]) -> Candidate | None:
    """The value after "ist", "is" or "est" without a separator, where prose is likely ("Das
    Passwort ist in 1Password gespeichert"). Adverbs before it ("ist jetzt", "is still", "ist ab
    sofort") and an introducing word with a colon ("ist folgendes:", "is now:") are skipped;
    the token that follows is decided by ``_bare_counts``."""
    view = match.string
    position = match.start("value")
    introducer = _INTRODUCER.match(view, position)
    if introducer is not None:
        position = introducer.end()
    for index in range(_ADVERB_TOKENS):
        token = _TOKEN_AT.match(view, position)
        if token is None:
            return None
        if token.group(1).rstrip(_TRAILING_PUNCTUATION).casefold() not in _ADVERBS:
            # The value itself ends before a closing quote ('is "Summer2026"').
            same = index == 0 and introducer is None
            start, end = match.span("value") if same else token.span(1)
            return _candidate(start, end) if _bare_counts(view, start, end) else None
        position = token.end()
    return None


def _bare_counts(view: str, start: int, end: int) -> bool:
    """A token after "ist"/"is" that mixes letters, digits and a symbol ("Summer2026!"), or
    letters and digits where no further word continues the sentence ("Your new password is
    Welcome2026", "ist Start2026 - bitte ...", not "is Office365 compatible"). Technical
    adjectives ("12-stellig", "Base64-kodiert", "2FA-protected") and hash names ("SHA256",
    "Argon2id") are no credential."""
    token = view[start:end]
    kind = _token_kind(token)
    if kind is None:
        return False
    core = token.strip("\"'").rstrip(_TRAILING_PUNCTUATION)
    if _technical(core):
        return False
    if kind is _STRONG:
        return True
    if _LETTER.search(core) is None or _HYPHEN_ADJECTIVE.fullmatch(core) is not None:
        return False
    following = _NEXT_WORD.match(view, end)
    if following is None:
        return True
    word = following.group(1).rstrip(_TRAILING_PUNCTUATION).casefold()
    return not word[:1].isalpha() or word in _BARE_FOLLOWERS


def _technical(core: str) -> bool:
    """A technical adjective ("RS256-signed") or a hash or cipher name ("HMAC-SHA256")."""
    return _TECH_TERM.fullmatch(core) is not None or _HASH_NAME.fullmatch(core) is not None


def _next_word(view: str, end: int) -> str | None:
    """The word that follows the value on the same line ("Empfangstheke, Stand jeweils
    montags"), or None; a label ("Benutzer:"), an assignment or a bracket is no word."""
    word = _NEXT_WORD.match(view, end)
    if word is None:
        return None
    text = word.group(1)
    return text if text[0].isalpha() and not text.endswith(":") and "=" not in text else None


def _phrase_follows(view: str, end: int) -> bool:
    """Another word follows the value on the same line (``_next_word``)."""
    return _next_word(view, end) is not None


def _long_enough(value: str, core: str) -> bool:
    """At least six characters; with a digit or symbol, a trailing "!" or "?" and decoration
    count too ("Hund1!", "**4711**")."""
    if len(core) >= _MIN_VALUE:
        return True
    marked = _DIGIT.search(core) is not None or _SYMBOL.search(core) is not None
    return marked and len(value.rstrip(_LENGTH_PUNCTUATION)) >= _MIN_VALUE


def _default_counts(default: str) -> bool:
    """The default of "${NAME:-default}" counts like a value with a digit or symbol."""
    core = default.rstrip(_TRAILING_PUNCTUATION)
    marked = _DIGIT.search(core) is not None or _SYMBOL.search(core) is not None
    return marked and _long_enough(default, core) and not _is_placeholder(core)


def _is_placeholder(value: str) -> bool:
    return _PLACEHOLDER.fullmatch(value) is not None


def _bracketed_placeholder(view: str, start: int, value: str) -> int | None:
    """End of a placeholder with blanks ("[temporaeres Passwort]", "{{ neues Passwort }}"),
    or None."""
    if value[0] not in "[{" or value.endswith(("]", "}")):
        return None
    limit = min(len(view), start + 64)
    stop = view.find("\n", start, limit)
    segment = view[start : limit if stop == -1 else stop]
    closing = segment.find("]" if value[0] == "[" else "}")
    if closing == -1:
        return None
    if _is_placeholder(segment[: closing + 1]):
        return start + closing + 1
    if segment.startswith("{{") and segment[closing : closing + 2] == "}}":
        return start + closing + 2
    return None


def _run_end(view: str, position: int) -> int:
    """End of the unbroken run of non-blank characters at ``position``."""
    run = _NON_BLANK_RUN.match(view, position)
    return position if run is None else run.end()


def _not_a_credential(
    match: re.Match[str], unwrapped: str, core: str, code_context: bool, word_context: bool
) -> bool:
    """Values with a digit or a symbol that are code, rules, prices, paths or joined words."""
    if not match.group("quote") and (
        (code_context and _is_code(match, unwrapped)) or _is_call(unwrapped)
    ):
        return True  # "password.length", "form.value.password;", "os.Getenv(", "getpass.getpass()"
    if (
        # "required|string|min:12"
        (
            _RULE_STRING.fullmatch(core) is not None
            and any(part.split(":")[0] in _RULE_WORDS for part in core.split("|"))
        )
        # "1Password: $2.99/Monat"
        or (_PRICE.fullmatch(core) is not None and _PRICE_MARK.search(core) is not None)
        # "pwd: /home/anna/projekte"
        or (match.group("pwd") is not None and _is_path(core))
    ):
        return True
    if _DIGIT.search(core) is not None or _JOINED_WORDS.fullmatch(core) is None:
        return False
    if _APP_PASSWORD.fullmatch(core) is not None:
        return False  # "abcd-efgh-ijkl-mnop"
    # Words joined by hyphens: prose after a key keyword ("Header-basiert"), in a phrase
    # ("Einmalpasswort: SMS-TAN oder Authenticator-App", "generated-on-first-start") or after a
    # connecting word without separator ("Das Passwort lautet case-sensitive").
    without_separator = not (match.group("separator") or match.group("optional"))
    return (
        match.group("key") is not None
        or word_context
        or without_separator
        or any(part in _FUNCTION_WORDS for part in _JOINT.split(core.casefold()))
    )


def _is_code(match: re.Match[str], unwrapped: str) -> bool:
    """Member access, a call or an index whose identifiers have no digit ("password.length",
    "getpass.getpass()"); "Max.Muster2026" and "Xk7(pQ9!mZ" are credentials, and so are
    capitalized words ("Muster.Mann", "Kaffee(Pause)") unless a code key stands before them
    (``_code_key``). With a digit, only a statement with member access is code ("Edit1.Text;").
    Brackets see ``_code_brackets``."""
    if _CODE.fullmatch(unwrapped) is None:
        return False
    value = match.group("value")
    if _CAPITAL_WORDS.fullmatch(value.rstrip(".,!?")) is not None and not _code_key(match):
        return False
    if "(" in value or "[" in value:
        return _code_brackets(match.string, match.end("value"), value)
    head = _CODE_HEAD.match(unwrapped)
    identifiers = "" if head is None else head.group()
    if _DIGIT.search(identifiers) is None:
        return True
    return value.endswith(";") and ("." in identifiers or "->" in identifiers)


def _code_key(match: re.Match[str]) -> bool:
    """A key written as code: before "=>" or ":=", or an identifier key with blanks around the
    separator ("self.password = Config.Password"); a properties or .env line
    ("spring.datasource.password=Muster.Mann") and a prose key ("WLAN-Passwort: Sommer.Sonne")
    are not."""
    view = match.string
    before = view[match.start() - 1] if match.start() > 0 else " "
    separator = match.group("separator") or match.group("optional")
    spaced = bool(match.group("before") or match.group("after"))
    return separator in (":=", "=>") or ((before.isalnum() or before in "_.") and spaced)


def _code_brackets(view: str, end: int, value: str) -> bool:
    """A call or an index ("tokens[i]", "Hash::make($request-", "os.Getenv(" before a quoted
    argument) rather than a password with a bracket ("Kq(7vT!m2Zx", "Haus(Garten)2026",
    "Hallo(123)"): identifiers without digits and only characters of code, and either the first
    brackets close at the end of the value (before ";", "," or a chain of members, calls and
    indexes), or a bracket stays open and closes later on the line after a blank, quote or angle
    bracket. Digits alone in the brackets are a password after a word ("Fussball(1990)",
    "Garten[2026]"), not after an identifier ("row[2]", "token_hex(32)")."""
    if _NON_CODE_SYMBOL.search(_KEYWORD_ARGUMENT.sub("", value)) is not None:
        return False
    head = _CODE_HEAD.match(value)
    identifiers = "" if head is None else head.group()
    if _DIGIT.search(identifiers) is not None:
        return value.endswith(";") and ("." in identifiers or "->" in identifiers)
    close = _closing_bracket(value, len(identifiers))
    if close is None:  # the call goes on after a blank or quote: 'os.Getenv("DB_PASSWORD")'
        limit = min(len(view), end + _MAX_VALUE)
        stop = view.find("\n", end, limit)
        line = view[end : limit if stop == -1 else stop]
        return line[:1] in (" ", "\t", '"', "'", "<", ">") and (")" in line or "]" in line)
    rest = value[close + 1 :]
    if rest.startswith((".", "(", "[", "::", "->")):
        return True  # "Joi.string().min(8),", "rows[0][1]"
    inner = value[len(identifiers) + 1 : close]
    # "Haus(Garten)2026" goes on after the brackets.
    return rest in ("", ";", ",") and not (
        inner.isdigit() and _word_with_digits(identifiers, inner)
    )


def _closing_bracket(value: str, start: int) -> int | None:
    """Index of the bracket that closes the bracket at ``start``, or None if it stays open."""
    depth = 0
    for index in range(start, len(value)):
        if value[index] in "([":
            depth += 1
        elif value[index] in ")]":
            depth -= 1
            if depth == 0:
                return index
    return None


def _word_with_digits(identifiers: str, digits: str) -> bool:
    """A word before digits in brackets ("Hallo(123)", "Fussball(1990)"): letters only, no
    inner capital, and a capital first letter or at least three digits ("row[2]" is code)."""
    return (
        identifiers.isalpha()
        and identifiers[1:].islower()
        and (identifiers[0].isupper() or len(digits) >= _WORD_DIGITS)
    )


def _is_call(unwrapped: str) -> bool:
    """A call on a dotted lower-case name without digits ("secrets.token_hex(32)")."""
    if _CALL.fullmatch(unwrapped) is None:
        return False
    return _DIGIT.search(unwrapped.split("(", 1)[0]) is None


def _is_path(core: str) -> bool:
    """A path with at least two separators, a home or drive prefix, or without digits."""
    if _PATH.fullmatch(core) is None:
        return False
    separators = core.count("/") + core.count("\\")
    return separators >= 2 or core[0] == "~" or core[1:2] == ":" or _DIGIT.search(core) is None


def _quoted_phrase(view: str, start: int, end: int, quote: str) -> tuple[bool, Candidate | None]:
    """A quoted value with blanks ('"password": "Correct Horse Battery Staple"'): the whole
    phrase up to the closing quote on the same line. With a digit or a symbol it is CONFIRMED;
    plain words are HEURISTIC if the first word alone would count (at least six letters). UI
    texts and validation messages are no credential ('"password": "Must be at least 12
    characters"'), unless a word mixes letters, digits and a symbol ('"Bitte Sommer2026!
    verwenden"'). Returns whether the phrase decides the assignment, and the finding."""
    limit = min(len(view), start + _MAX_VALUE)
    close = view.find(quote, end, limit)
    newline = view.find("\n", end, limit)
    if close == -1 or (newline != -1 and newline < close):
        return False, None
    phrase = view[start:close].rstrip()
    if (
        _is_placeholder(phrase)
        or _MASK_CHARS.issuperset(phrase.replace(" ", ""))
        or (_ui_phrase(phrase) and not any(_token_kind(word) is _STRONG for word in phrase.split()))
    ):
        return True, None
    if _DIGIT.search(phrase) is not None or _SYMBOL.search(phrase.rstrip(_TRAILING_PUNCTUATION)):
        return True, _candidate(start, start + len(phrase))
    if len(view[start:end].rstrip(_TRAILING_PUNCTUATION)) >= _MIN_VALUE:
        return True, _candidate(start, start + len(phrase), Certainty.HEURISTIC)
    return False, None


def _ui_phrase(phrase: str) -> bool:
    """A UI text: it starts with a typical first word, or with a status or prose word followed
    by a lower-case word ("Required field", "Choose a strong password"), or a later word is a
    typical UI word or a length unit ("Zu kurz - mindestens 12 Zeichen", "Needs 12+
    characters"), or a count stands before a word of a password rule ("1 uppercase letter")."""
    words = phrase.split()
    first = words[0].rstrip(_TRAILING_PUNCTUATION).casefold()
    if first in _PHRASE_STARTS:
        return True
    if first in _PROSE_WORDS and any(word[:1].islower() for word in words[1:]):
        return True
    stripped = [word.strip(_WORD_DECORATION).casefold() for word in words]
    if any(word in _LATER_UI_WORDS or word in _LENGTH_UNITS for word in stripped[1:]):
        return True
    pairs = pairwise(stripped)
    return any(_COUNT.fullmatch(count) and word in _COUNTED_WORDS for count, word in pairs)


#: A template after which no look-ahead runs (see ``_template_end``).
_NO_LOOK: Final = -1
#: Kinds of a token in the look-ahead.
_STRONG: Final = "strong"  # letters, digits and a symbol, or leet: "Sommer2026!", "S3cr3t"
_PLAIN: Final = "plain"  # digits without a symbol: "INC0012345", "482913", "15.03.1985"


def _following(
    view: str, position: int, trigger: str, *, after_word: bool = False
) -> Candidate | None:
    """A credential after a status word, mask, template or short word (``trigger``) on the same
    line ("Passwort: zurueckgesetzt auf Start2026!", "Password: reset, temporary one is
    Xk7=pQ9!"). A token with letters, digits and a symbol (or a leet word) counts anywhere
    before "|" or a remark in brackets; a token with digits only right after a linking word
    ("auf", "to", "now", "Initialkennwort") or a label ("Neu:", "(neu:"), so ticket numbers, user
    and host names stay prose ("Password: changed by admin01"). After a short word that is no
    status word (``after_word``: "von", "wurde", "per") code and dates do not count. Another
    field ("Benutzer:") ends the look-ahead; after the end of the sentence only a label
    continues ("Password: reset. New one: Summer2026!"). A status word at the end of the line
    may have the credential on the next line."""
    limit = min(len(view), position + _LOOKAHEAD_CHARS)
    stop = view.find("\n", position, limit)  # bounded: no quadratic search on long lines
    tokens = _TOKEN.finditer(view, position, limit if stop == -1 else stop)
    if trigger and trigger[-1] in _SENTENCE_END:
        return _labelled(tokens)
    word = trigger.rstrip(_TRAILING_PUNCTUATION).casefold()
    linked = trigger.endswith(":") or word in _SHORT_STATUS
    seen = False
    for token in islice(tokens, _LOOKAHEAD_TOKENS):
        seen = True
        text = token.group()
        if text[0] == "(" and text[1:].rstrip(":").casefold() in _BRACKET_LABELS:
            linked = True  # "zurueckgesetzt (neu: Sommer2026!)"
            continue
        kind = _token_kind(text, after_word=after_word)
        if text[0] in "(|":
            # The next table cell or a remark in brackets ends the look-ahead ("in 1Password
            # (ask Sarah)"); a credential in brackets counts ("zurueckgesetzt (Sommer2026!)").
            strong = text[0] == "(" and kind is _STRONG
            return _candidate(token.start(), token.end()) if strong else None
        if kind is _STRONG or (kind is _PLAIN and linked):
            return _candidate(token.start(), token.end())
        if text[-1] == ":":
            word = text[:-1].casefold()
            if word not in _LABEL_WORDS and word not in _LINKING_WORDS and not _is_prose(word):
                return None  # the next field starts ("Passwort: ok, Benutzer: anna01")
            linked = True  # "Neu: ...", "neu gesetzt: ..."
            continue
        linked = text.casefold() in _LINKING_WORDS or _KEYWORD_END.search(text) is not None
        if text[-1] in _SENTENCE_END:
            return _labelled(tokens)
    return _next_line(view, stop) if trigger and not seen else None


def _labelled(tokens: Iterator[re.Match[str]]) -> Candidate | None:
    """The token after a label within the next three tokens ("New one: Summer2026!")."""
    for _, token in zip(range(3), tokens, strict=False):
        if _is_label(token.group()):
            value = next(tokens, None)
            if value is not None and _token_kind(value.group()) is not None:
                return _candidate(value.start(), value.end())
            return None
    return None


def _next_line(view: str, stop: int) -> Candidate | None:
    """A credential as the first token of the next line ("Passwort: geaendert\\nSommer2026!");
    ticket numbers there stay prose."""
    if stop == -1:
        return None
    token = _TOKEN.search(view, stop + 1, min(len(view), stop + 1 + _LOOKAHEAD_CHARS))
    if token is None or "\n" in view[stop + 1 : token.start()]:
        return None
    return _candidate(token.start(), token.end()) if _token_kind(token.group()) is _STRONG else None


def _is_label(token: str) -> bool:
    return token.endswith(":") and token[:-1].casefold() in _LABEL_WORDS


def _token_kind(token: str, *, after_word: bool = False) -> str | None:
    """_STRONG, _PLAIN or None for a token in the look-ahead. E-mail addresses, URLs, prices,
    amounts, numeric settings, templates and identifiers (``_ID_SHAPE``) are None, and so are
    code and dates ``after_word``; letters with two or more digit groups are _STRONG
    ("S3cr3t")."""
    if _DIGIT.search(token) is None:
        return None  # fast path: most tokens are words
    core = _unwrap(token.strip("\"'").rstrip(_LENGTH_PUNCTUATION)).strip("\"'*_")
    date = _DATE_TIME.fullmatch(core) is not None
    if (
        len(core) < _MIN_VALUE
        or "://" in core
        or _EMAIL_LIKE.fullmatch(core)
        or _NUMERIC_SETTING.fullmatch(core)
        or _is_placeholder(core)
        or _ID_SHAPE.fullmatch(core)
        # "Passwort: von 01.01.2026 ...", "Password: per f(x)=..."
        or (after_word and (date or _CODE_SIGN.search(core) is not None))
    ):
        return None
    if date or _DIGIT_RUN.fullmatch(core):
        return _PLAIN
    if _AMOUNT.fullmatch(core) or _PRICE.fullmatch(core):
        return None
    if _TOKEN_SYMBOL.search(core) is None:
        return _STRONG if _mixed(core) else _PLAIN
    return _STRONG if _LETTER.search(core) is not None else None


def _mixed(core: str) -> bool:
    """Letters with two or more digit groups and nothing else ("S3cr3t"); identifiers have one
    digit group ("INC0012345", "iPhone15", "Argon2id"), hashes are hexadecimal."""
    return (
        core.isascii()
        and core.isalnum()
        and len(_DIGIT_GROUP.findall(core)) >= 2
        and _HEX.fullmatch(core) is None
    )


def _unwrap(value: str) -> str:
    """Remove one pair of brackets or quotation marks around the value, or an unmatched
    closing or opening one ("(abgelaufen)", "`********`", "abgelaufen)")."""
    if len(value) >= 2 and _PAIRS.get(value[0]) == value[-1]:
        return value[1:-1]
    if value and value[-1] in _CLOSING:
        value = value[:-1]
    if value and value[0] in _PAIRS:
        value = value[1:]
    return value


def _is_prose(word: str) -> bool:
    return word.isalpha() and word.casefold() in _PROSE_WORDS


def _short_value_counts(keyword: str, core: str) -> bool:
    """The short keywords are also words and variable names ("PW" is a car in Swiss German,
    ``token = tokens[i]``): their value needs a digit and no code characters, and a count, price
    or range after ``token`` is no secret ("Max. Token: 128000", "$10.00/1M")."""
    if _DIGIT.search(core) is None or not _CODE_CHARS.isdisjoint(core):
        return False
    return not (keyword.casefold() == "token" and _AMOUNT.fullmatch(core))


def _is_sample_token(token: str) -> bool:
    """A prefixed token whose body is one repeated character: a placeholder of a setup guide
    ("glpat-xxxx...", "API_KEY=sk-xxxx..."), never a key."""
    prefix = _TOKEN_PREFIX.match(token)
    body = "" if prefix is None else token[prefix.end() :]
    return len(set(body.casefold()) - set("-_")) == 1


def _looks_random(body: str) -> bool:
    """Separate keys from hyphenated words such as ``sk-learn-...``: a digit or a long body
    (random keys without digits are rare but possible). Others are HEURISTIC findings."""
    return any(char.isdigit() for char in body) or len(body) >= 32


def _candidate(start: int, end: int, certainty: Certainty = Certainty.CONFIRMED) -> Candidate:
    return Candidate(start, end, EntityType.SECRET, certainty, RECOGNIZER_SECRET)
