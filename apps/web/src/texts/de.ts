/**
 * German interface texts for Gateway AI, Demo D1.
 *
 * Sources: docs/ux/texte/*.de.json, docs/ux/texte/schreibregeln.md,
 * docs/ux/texte/glossar.md, docs/ux/screens/**, docs/backlog/release-d1-demo.md
 * section 7 (visible demo limits, quoted verbatim). New texts follow charter
 * section 12: Swiss spelling, Sie form, short sentences, no exclamation marks.
 *
 * Conventions:
 *   - Placeholders for values: {name} in snake_case, filled as plain text, never as HTML.
 *     Placeholders never carry input text, match text or provider error text.
 *   - Plural pairs end in _one and _other; {count} selects the form (SR-57).
 *   - Keys of decisions, categories and error codes equal the API values.
 *   - Privacy-engine placeholders such as [PERSON_1] are display text and never translated.
 *   - {categories} is a list built from categories.itemCount, joined with categories.separator.
 *   - The gateway API returns decisions in lower case ("block"); look them up with
 *     value.toUpperCase(). Entity keys equal EntityType of gw_privacy, provider and
 *     status keys equal the values of the control API (apps/gateway, schemas/control.py).
 *   - errors.reasons refines errors.codes by error.details.reason; a reason without an
 *     entry uses the text of its error code.
 */
export const de = {
  app: {
    name: "Gateway AI",
    documentTitle: "{page} | Gateway AI",
    documentTitleWithError: "Fehler: {page} | Gateway AI",
    skipToContent: "Zum Inhalt springen",
    version: "Version {version}",
    coverageNote:
      "Gateway AI prüft nur Anfragen, die über dieses Gateway laufen. Die eigenen Apps der Anbieter sind nicht abgedeckt.",
  },

  demo: {
    label: "Demo",
    notice:
      "Dies ist eine Demo, kein Produktivsystem. Verwenden Sie nur erfundene Testdaten. Die Erkennung ist nicht lückenlos.",
    regionLabel: "Hinweis zur Demo",
  },

  nav: {
    label: "Hauptnavigation",
    playground: "Ausprobieren",
    overview: "Übersicht",
    policy: "Richtlinie",
    providers: "Anbieter",
    keys: "API-Schlüssel",
    audit: "Protokoll",
    signOut: "Abmelden",
    signOutLoading: "Wird abgemeldet",
    signedInAs: "Angemeldet als {name}",
    demoAdmin: "Demo-Administrator",
    tenant: "Mandant: {tenant}",
    roles: { one: "Rolle: {roles}", other: "Rollen: {roles}" },
    roleLabels: {
      tenant_owner: "Mandanteninhaber",
      policy_admin: "Richtlinienverwaltung",
      policy_approver: "Richtlinienfreigabe",
      auditor: "Revision",
      member: "Mitglied",
    },
    access: "Lokaler Demo-Zugang",
    statusLabel: "Sitzung",
    currentPage: "Aktuelle Seite",
    menuOpen: "Menü öffnen",
    menuClose: "Menü schliessen",
  },

  common: {
    button: {
      save: "Speichern",
      cancel: "Abbrechen",
      back: "Zurück",
      close: "Schliessen",
      confirm: "Bestätigen",
      continue: "Weiter",
      edit: "Bearbeiten",
      create: "Erstellen",
      add: "Hinzufügen",
      remove: "Entfernen",
      discard: "Verwerfen",
      copy: "Kopieren",
      retry: "Erneut versuchen",
      reload: "Seite neu laden",
      showDetails: "Details anzeigen",
      hideDetails: "Details ausblenden",
      loadMore: "Weitere {count} laden",
      applyFilters: "Filter anwenden",
      resetFilters: "Filter zurücksetzen",
      toPlayground: "Zu «Ausprobieren»",
      signInAgain: "Neu anmelden",
    },
    notice: {
      saved: "Die Änderungen sind gespeichert.",
      saveFailed:
        "Die Änderungen wurden nicht gespeichert. Ihre Eingaben stehen noch im Formular. Versuchen Sie es erneut.",
      copied: "In die Zwischenablage kopiert. Andere Programme auf Ihrem Gerät können die Zwischenablage lesen.",
      copyFailed: "Der Text wurde nicht kopiert. Markieren Sie den Text und kopieren Sie ihn über die Tastatur.",
      changedElsewhere:
        "Dieser Eintrag wurde inzwischen an anderer Stelle geändert. Laden Sie die Seite neu und tragen Sie Ihre Änderung erneut ein.",
      dismiss: "Hinweis schliessen",
    },
    confirm: {
      discardTitle: "Änderungen verwerfen?",
      discardBody: "Ihre Änderungen sind noch nicht gespeichert. Wenn Sie die Seite verlassen, gehen sie verloren.",
      discardAction: "Änderungen verwerfen",
      discardStay: "Weiter bearbeiten",
    },
    form: {
      required: "(Pflichtfeld)",
      optional: "(optional)",
      errorPrefix: "Fehler:",
      errorSummaryTitle_one: "{count} Angabe fehlt oder ist ungültig",
      errorSummaryTitle_other: "{count} Angaben fehlen oder sind ungültig",
      errorSummaryBody:
        "Ihre Eingaben sind erhalten geblieben. Korrigieren Sie die markierten Felder und speichern Sie erneut.",
      fieldEmpty: "Dieses Feld ist leer. Tragen Sie einen Wert ein.",
      fieldTooLong: "Die Eingabe ist zu lang. Erlaubt sind höchstens {max} Zeichen.",
      charactersUsed: "{count} von {max} Zeichen",
    },
    list: {
      count_one: "{count} Eintrag",
      count_other: "{count} Einträge",
      allLoaded: "Alle Einträge sind geladen.",
      sortAscending: "Aufsteigend sortiert",
      sortDescending: "Absteigend sortiert",
      sortBy: "Nach {column} sortieren",
    },
    value: {
      yes: "Ja",
      no: "Nein",
      none: "keine",
      all: "alle",
      notAvailable: "nicht verfügbar",
    },
    time: {
      localZone: "Zeiten in Ortszeit ({timezone})",
      updatedAt: "Stand: {datetime}",
    },
  },

  states: {
    loading: {
      page: "Die Seite wird geladen.",
      data: "Die Daten werden geladen.",
      saving: "Die Änderungen werden gespeichert.",
      slow: "Das Laden dauert länger als üblich. Sie können warten oder die Seite neu laden.",
    },
    loadFailed: {
      title: "Die Daten konnten nicht geladen werden",
      body: "Es wurde nichts verändert. Versuchen Sie es erneut. Bleibt der Fehler bestehen, nennen Sie die Referenz der Person, die das Gateway betreibt.",
    },
    empty: {
      title: "Hier gibt es noch keine Einträge",
      body: "Sobald ein Eintrag angelegt ist, erscheint er in dieser Liste.",
    },
    emptyFilter: {
      title: "Keine Einträge für diese Filter",
      body: "Mit den gewählten Filtern gibt es keine Einträge. Ändern Sie die Filter oder setzen Sie sie zurück.",
    },
    notFound: {
      title: "Seite nicht gefunden",
      body: "Diese Seite gibt es nicht. Es wurde nichts verändert. Prüfen Sie die Adresse oder öffnen Sie «Ausprobieren».",
      action: "Zu «Ausprobieren»",
    },
    sessionExpired: {
      title: "Ihre Sitzung ist nicht mehr gültig.",
      body: "Ihr Entwurf bleibt sichtbar, bis Sie sich neu anmelden. Danach ist der Verlauf gelöscht. Es wurde nichts an das Modell übermittelt.",
      action: "Kopieren Sie Ihren Entwurf bei Bedarf und melden Sie sich neu an.",
    },
  },

  /** Decision of the local check. Keys equal the API values. */
  decisions: {
    heading: "Entscheidung",
    BLOCK: {
      status: "Gesperrt",
      action: "Sperren",
      description:
        "Die Anfrage wird nicht an das Modell übermittelt. Eine einzige gesperrte Angabe genügt dafür.",
    },
    REDACT: {
      status: "Geschwärzt",
      action: "Schwärzen",
      description:
        "Die erkannte Angabe wird vor dem Versand durch [REDACTED] ersetzt. Das Modell erhält den Originalwert nicht.",
    },
    PSEUDONYMIZE: {
      status: "Ersetzt",
      action: "Ersetzen",
      description:
        "Die erkannte Angabe wird vor dem Versand durch einen nummerierten Platzhalter wie [PERSON_1] ersetzt. Der Text kann trotzdem personenbezogen bleiben.",
    },
    ALLOW: {
      status: "Unverändert",
      action: "Zulassen",
      description:
        "Der Text wird unverändert übermittelt. Das gilt, wenn nichts erkannt wurde oder die Richtlinie für die erkannte Kategorie «Zulassen» vorsieht.",
    },
    order:
      "Treffen mehrere Regeln zu, gilt die strengste: Sperren vor Schwärzen, Schwärzen vor Ersetzen, Ersetzen vor Zulassen.",
    singleBlock: "Eine einzige gesperrte Angabe sperrt die ganze Anfrage.",
    /** Status word for log entries that ended with an error instead of a decision. */
    error: "Fehler",
  },

  /** The 8 data classes, shown as categories. Keys equal the API values. */
  categories: {
    heading: "Kategorie",
    itemCount: "{name}: {count}",
    separator: ", ",
    noneDetected: "Keine Angaben erkannt",
    noneDetectedHint:
      "Die Prüfung hat nichts erkannt, das die Richtlinie betrifft. Das heisst nicht, dass der Text keine Personendaten oder vertraulichen Inhalte enthält.",
    noneReported: "Die Kategorien wurden nicht mitgeteilt.",
    SECRET: {
      label: "Zugangsdaten und Schlüssel",
      description:
        "Angaben, mit denen man sich bei einem System anmelden oder es nutzen kann, zum Beispiel Passwörter, Zugangs-Token und private Schlüssel.",
      example: "«Das Passwort lautet Demo-Passwort-0000.» oder ein Zugangs-Token, hier gekürzt: «demo_token_…»",
      defaultRule: "Standardregel: Die Anfrage wird gesperrt.",
      demoNote: "",
    },
    HIGH_RISK: {
      label: "Besonders schützenswerte Angaben",
      description:
        "Angaben zu Gesundheit, Sozialhilfe, Strafverfahren oder biometrischen Merkmalen einer Person. Solche Angaben können eine Person auch ohne Namen erkennbar machen.",
      example: "«Lukas Beispiel ist seit März nach einer Operation krankgeschrieben.»",
      defaultRule: "Standardregel: Die Anfrage wird gesperrt.",
      demoNote: "Im Demo nur mit lokalem Modell erkannt, zum Beispiel Angaben zur Gesundheit.",
    },
    CH_ID: {
      label: "Behördliche Identifikatoren",
      description: "Nummern, die eine Behörde einer Person zuteilt, zum Beispiel die AHV-Nummer.",
      example: "Die erfundene AHV-Nummer 756.1234.5678.97",
      defaultRule: "Standardregel: Die Anfrage wird gesperrt.",
      demoNote: "",
    },
    FINANCIAL: {
      label: "Finanzangaben",
      description: "Konto- und Zahlungsangaben wie IBAN oder Kartennummer.",
      example: "Die erfundene IBAN CH35 0000 0123 4567 8901 2 oder die öffentliche Testkartennummer 4111 1111 1111 1111",
      defaultRule: "Standardregel: Die Angabe wird geschwärzt.",
      demoNote: "",
    },
    CONTACT: {
      label: "Kontaktangaben",
      description:
        "Angaben, über die man eine Person oder ein Gerät erreicht: E-Mail-Adresse, Telefonnummer oder IP-Adresse.",
      example: "anna.beispiel@example.com, 044 123 45 67, 192.0.2.10",
      defaultRule: "Standardregel: Die Angabe wird durch einen Platzhalter ersetzt.",
      demoNote: "Postadressen werden im Demo nicht erkannt.",
    },
    PERSON: {
      label: "Personennamen",
      description: "Vor- und Nachnamen von Menschen. Namen werden nicht in jedem Fall erkannt.",
      example: "Anna Beispiel, Lukas Beispiel",
      defaultRule: "Standardregel: Die Angabe wird durch einen Platzhalter ersetzt.",
      demoNote:
        "Ohne lokales Modell nur über eine einfache Namenserkennung geprüft. Viele Namen werden nicht gefunden.",
    },
    CONFIDENTIAL: {
      label: "Vertrauliche Geschäftsinformationen",
      description:
        "Vertraulichkeitsvermerke wie «VERTRAULICH» oder «INTERN» und Begriffe, die in der Richtlinie als vertraulich eingetragen sind.",
      example: "«VERTRAULICH: Angebot für Projekt NORDLICHT-DEMO»",
      defaultRule: "Standardregel: Bei einem Treffer wird die Anfrage gesperrt.",
      demoNote: "",
    },
    UNKNOWN: {
      label: "Nicht einordenbarer Inhalt",
      description: "Das lokale Modell hat ein Risiko gemeldet, das sich keiner Kategorie zuordnen lässt.",
      example: "",
      defaultRule: "Standardregel: Die Anfrage wird gesperrt.",
      demoNote: "Im Demo immer gesperrt. Ohne lokales Modell kommt diese Kategorie nicht vor.",
    },
  },

  /**
   * Detection types within the categories. Keys equal EntityType of gw_privacy
   * (policy schema_version 2); category is the data class (ENTITY_DATA_CLASS).
   */
  entities: {
    heading: "Erkennungstyp",
    SECRET: {
      label: "Zugangsdaten",
      category: "SECRET",
      description: "Passwörter, API-Schlüssel, Zugangs-Token und private Schlüssel.",
    },
    HIGH_RISK: {
      label: "Besonders schützenswerte Angabe",
      category: "HIGH_RISK",
      description: "Zum Beispiel eine Angabe zur Gesundheit einer Person. Im Demo nur mit lokalem Modell erkannt.",
    },
    CH_AHV: {
      label: "AHV-Nummer",
      category: "CH_ID",
      description: "Schweizer Sozialversicherungsnummer mit 13 Ziffern, beginnend mit 756.",
    },
    IBAN: {
      label: "IBAN",
      category: "FINANCIAL",
      description: "Internationale Kontonummer, zum Beispiel die erfundene IBAN CH35 0000 0123 4567 8901 2.",
    },
    PAYMENT_CARD: {
      label: "Kartennummer",
      category: "FINANCIAL",
      description: "Nummer einer Kredit- oder Debitkarte.",
    },
    EMAIL: {
      label: "E-Mail-Adresse",
      category: "CONTACT",
      description: "Adresse für E-Mails, zum Beispiel anna.beispiel@example.com.",
    },
    PHONE: {
      label: "Telefonnummer",
      category: "CONTACT",
      description: "Schweizer oder internationale Telefonnummer, zum Beispiel 044 123 45 67.",
    },
    ADDRESS: {
      label: "Postadresse",
      category: "CONTACT",
      description: "Strasse, Hausnummer, Postleitzahl und Ort. Im Demo nicht erkannt.",
    },
    IP_ADDRESS: {
      label: "IP-Adresse",
      category: "CONTACT",
      description: "Adresse eines Geräts im Netzwerk, zum Beispiel 192.0.2.10.",
    },
    PERSON: {
      label: "Personenname",
      category: "PERSON",
      description: "Vor- und Nachname eines Menschen, zum Beispiel Anna Beispiel.",
    },
    CONFIDENTIAL: {
      label: "Vertraulichkeitsvermerk oder eigener Begriff",
      category: "CONFIDENTIAL",
      description:
        "Vermerk wie «VERTRAULICH», «STRENG VERTRAULICH», «INTERN» oder «CONFIDENTIAL» oder ein Begriff, den die Richtlinie als vertraulich führt.",
    },
  },

  placeholders: {
    explainButton: "Platzhalter erklären",
    title: "Was bedeuten die Platzhalter?",
    what: "Angaben in eckigen Klammern wie [PERSON_1] oder [REDACTED] sind Platzhalter. Das Modell hat an diesen Stellen nicht den Originalwert erhalten.",
    numbering:
      "Die Nummern zählen je Art der Angabe in der Reihenfolge des ersten Auftretens. Gleiche Nummer bedeutet gleiche Angabe innerhalb einer Anfrage.",
    perRequest:
      "Platzhalter gelten nur für eine Anfrage. In einer anderen Anfrage kann dieselbe Nummer für eine andere Angabe stehen.",
    existingSkipped:
      "Steht ein Platzhalter wie [PERSON_1] schon in Ihrem Text, vergibt das Gateway diese Nummer nicht noch einmal.",
    noRestore: "Platzhalter wie [PERSON_1] werden in der Antwort nicht zurückübersetzt.",
    noRestoreDetail:
      "Die Originalwerte werden nicht gespeichert und nicht automatisch wieder eingesetzt. Ersetzen Sie die Platzhalter bei Bedarf selbst.",
    pseudonymizedNote: "Auch ersetzte Texte können Rückschlüsse auf Personen zulassen.",
    redacted:
      "[REDACTED] steht für eine geschwärzte Angabe. Geschwärzte Stellen tragen keine Nummer. Das Modell erfährt nicht, ob zwei geschwärzte Stellen gleich waren.",
    unknown:
      "[UNBEKANNT] steht in der Antwort dort, wo das Modell einen Platzhalter verwendet hat, den das Gateway nicht vergeben hat.",
    /** Names of the placeholder types. Keys equal the type inside a placeholder (PLACEHOLDER_LABEL). */
    types: {
      PERSON: "Personenname",
      EMAIL: "E-Mail-Adresse",
      PHONE: "Telefonnummer",
      ADDRESS: "Postadresse",
      IP: "IP-Adresse",
      IBAN: "IBAN",
      CARD: "Kartennummer",
      AHV: "AHV-Nummer",
      CONFIDENTIAL: "Vertrauliche Angabe",
      SECRET: "Zugangsdaten",
      HIGH_RISK: "Besonders schützenswerte Angabe",
    },
    accessibleName: "Platzhalter {name} {number}",
    accessibleNameRedacted: "Geschwärzte Angabe",
    accessibleNameUnknown: "Unbekannter Platzhalter",
  },

  detection: {
    label: "Erkennung",
    rules:
      "Feste Regeln erkennen E-Mail-Adressen, Telefonnummern, IBAN, AHV-Nummern, Kartennummern, Zugangsdaten, IP-Adressen, Vertraulichkeitsvermerke und eigene Begriffe.",
    heuristic: {
      badge: "Einfache Namenserkennung",
      status:
        "Namen: einfache Heuristik. Lokales Modell nicht aktiv. Angaben zu Gesundheit und anderen besonders schützenswerten Themen werden nicht erkannt.",
      explain:
        "Die einfache Namenserkennung findet einen Namen nur nach einer Anrede oder einem Titel, zum Beispiel «Frau», «Herr» oder «Dr.», oder nach einem Vornamen aus einer kurzen eingebauten Liste. Sie übersieht viele Namen und meldet auch Wörter, die keine Namen sind.",
    },
    model: {
      badge: "Lokales Modell",
      status: "Lokales Modell aktiv: {model}.",
      explain:
        "Das lokale Modell läuft im Gateway. Es schlägt Treffer nur vor. Entschieden wird nach der Richtlinie. Einen Treffer der festen Regeln kann das Modell nicht aufheben.",
    },
    limit: "Die Erkennung ist nicht lückenlos. Prüfen Sie Ihren Text vor dem Senden selbst.",
    source: {
      heading: "Erkannt durch",
      rule: "Feste Regel",
      model: "Lokales Modell",
      heuristic: "Einfache Namenserkennung",
    },
  },

  /** Area "Ausprobieren". */
  playground: {
    title: "Ausprobieren",
    intro: "Die Vorschau prüft den Text lokal. Erst «Senden» übermittelt ihn an das gewählte Modell.",
    input: {
      label: "Ihre Nachricht",
      keyboardHint: "Eingabetaste: neue Zeile. Strg+Eingabe oder Cmd+Eingabe: senden.",
      empty: "Schreiben Sie zuerst eine Nachricht.",
      sizeCounter: "{used} von {max} Zeichen belegt, Verlauf und Entwurf zusammen",
      sizeWarning: "Der Platz für diese Anfrage ist bald aufgebraucht. Kürzen Sie den Text oder leeren Sie den Verlauf.",
      sizeExceeded:
        "Der Text ist zu lang für eine Anfrage. Kürzen Sie ihn oder leeren Sie den Verlauf. Es wurde nichts übermittelt.",
      messageLimit:
        "Dieser Verlauf hat die höchste Anzahl Nachrichten erreicht. Leeren Sie den Verlauf, um weiterzuschreiben.",
      busy: "Eine Anfrage läuft. Bis zur Antwort können Sie nichts Weiteres senden und das Modell nicht wechseln.",
      readonlyWhileRunning: "Wird geprüft. Sie können den Text nach dem Ergebnis wieder bearbeiten.",
    },
    model: {
      label: "Modell",
      emptyOption: "Modell wählen",
      required: "Wählen Sie ein Modell. Erst danach können Sie senden.",
      option: "{model} ({provider})",
      demoProvider:
        "Anbieter: Demo-Anbieter. Die Antwort wird im Gateway simuliert, ohne Verbindung zu einem Anbieter.",
      externalProvider:
        "Anbieter: {provider}. Der geprüfte Text wird an diesen Anbieter übermittelt. Nur mit synthetischen Daten verwenden.",
      loading: "Die Modelle werden geladen.",
      loadFailed: "Die Modelle konnten nicht geladen werden. Es wurde nichts verändert.",
      routeExternal:
        "Externe Route. Der geprüfte Text wird an einen externen Anbieter übermittelt. Nur mit synthetischen Daten verwenden.",
      routeLocal: "Lokale Route. Der geprüfte Text bleibt auf dem Inferenzserver des Gateways.",
      noneTitle: "Kein Modell verfügbar",
      noneBody:
        "Ohne Modell können Sie keine Nachricht senden. Prüfen Sie im Bereich «Anbieter», ob der Demo-Anbieter aktiv ist.",
      reload: "Liste neu laden",
      switchTitle: "Modell wechseln?",
      switchBody:
        "Der Wechsel entfernt den bisherigen Verlauf. Er lässt sich nicht wiederherstellen. Ihr Entwurf im Eingabefeld bleibt erhalten.",
      switchAction: "Modell wechseln",
      switchKeep: "Modell behalten",
    },
    actions: {
      preview: "Vorschau anzeigen",
      previewLoading: "Vorschau wird erstellt",
      send: "Senden",
      sendLoading: "Wird gesendet",
      stopWaiting: "Warten beenden",
      editText: "Text bearbeiten",
    },
    /** Preview "Das geht an den Anbieter" (local check without provider call). */
    preview: {
      title: "Das geht an den Anbieter",
      ownTextTitle: "Ihr Text",
      ownTextHint: "aus dem Eingabefeld, ohne Markierung",
      sentTextTitle: "Das geht an den Anbieter",
      emptyTitle: "Noch keine Vorschau",
      emptyBody: "Wählen Sie «Vorschau anzeigen», um den Text so zu sehen, wie ihn der Anbieter bekäme.",
      loading: "Die lokale Prüfung läuft. Es wird nichts an das Modell gesendet.",
      slow: "Die Prüfung dauert länger als üblich. Sie können warten oder das Warten beenden.",
      stopped: "Sie warten nicht mehr auf die Vorschau. Es wurde nichts an das Modell gesendet.",
      done: "Vorschau erstellt. Es wurde nichts gesendet.",
      noHits:
        "Die lokale Prüfung hat keine Angaben erkannt, die ersetzt oder geschwärzt würden. Der Text ginge unverändert an den Anbieter.",
      blocked:
        "Dieser Text würde nicht gesendet, weil die Richtlinie diese Art von Inhalt sperrt. Erkannt: {categories}.",
      blockedNoCategories:
        "Dieser Text würde nicht gesendet. Die Prüfung nennt keine Kategorie. Mögliche Ursache sind Abschnitte, die sich nicht vollständig prüfen lassen.",
      blockedAction:
        "Entfernen oder verallgemeinern Sie die betroffenen Angaben und starten Sie die Vorschau erneut.",
      blockedHint: "Ein Text, der gesperrt würde, wird nicht in veränderter Form angezeigt.",
      legendReplaced: "Ersetzt durch einen nummerierten Platzhalter: {count}",
      legendRedacted: "Geschwärzt mit [REDACTED]: {count}",
      categoriesTitle: "Erkannt nach Kategorie",
      recheck: "Beim Senden wird der Text erneut geprüft. Das Ergebnis kann von dieser Vorschau abweichen.",
      staleText: "Sie haben den Text seit der Vorschau geändert. Das frühere Ergebnis wird nicht mehr angezeigt.",
      staleModel: "Sie haben das Modell seit der Vorschau gewechselt. Das frühere Ergebnis wird nicht mehr angezeigt.",
      restart: "Vorschau neu starten",
      status: {
        checked: "Geprüft",
        noHits: "Geprüft, keine Treffer",
        blocked: "Würde gesperrt",
        stale: "Veraltet",
      },
    },
    /** Request states: checking, processing, response, blocked, error. */
    status: {
      regionLabel: "Status der Anfrage",
      checking: {
        label: "Wird geprüft",
        body: "Lokale Prüfung läuft. Es wurde noch nichts übermittelt.",
      },
      processing: {
        label: "Wird verarbeitet",
        body: "Die geprüfte Anfrage wurde übermittelt. Das Modell {model} erstellt die Antwort.",
      },
      /** Use while no status channel tells checking and processing apart. */
      checkingProcessing: "Lokale Prüfung und Verarbeitung laufen.",
      response: {
        label: "Antwort",
        body: "Antwort erhalten.",
      },
      blocked: {
        label: "Gesperrt",
        body: "Anfrage gesperrt. Es wurde nichts an das Modell übermittelt.",
      },
      error: {
        label: "Fehler",
        body: "Die Anfrage wurde nicht abgeschlossen. Die Meldung nennt den nächsten Schritt.",
      },
      elapsed: "Laufzeit: {duration}",
      wholeResponse: "Die Antwort erscheint als Ganzes, sobald sie vollständig vorliegt und geprüft ist.",
      stillRunning: "Die Anfrage läuft noch. Sie müssen nichts tun.",
      stopped:
        "Sie warten nicht mehr auf die Antwort. Ob die Anfrage bereits übermittelt wurde, ist nicht bekannt. Ihr Text steht weiterhin im Eingabefeld.",
    },
    /** Block card for 403 POLICY_BLOCKED. No bypass action exists. */
    blocked: {
      heading: "Gesperrte Anfrage",
      title: "Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.",
      body: "Die lokale Prüfung hat erkannt: {categories}. Es wurde nichts an das Modell übermittelt.",
      action: "Entfernen Sie die betroffenen Angaben und senden Sie den Text erneut.",
      noValues: "Diese Meldung nennt nur Kategorien und Anzahl, nie die erkannten Angaben selbst.",
      draftKept: "Ihr Text bleibt im Eingabefeld.",
      notInHistory: "Die gesperrte Nachricht wird bei der nächsten Anfrage nicht mitgesendet.",
      statusAnnouncement: "Anfrage gesperrt. Es wurde nichts an das Modell übermittelt.",
    },
    /** Answer withheld because the response check blocked it (stage output). */
    withheld: {
      title: "Antwort zurückgehalten: Die Antwort des Modells enthielt Inhalte, die die Richtlinie sperrt.",
      body: "Erkannt in der Antwort: {categories}. Ihre geprüfte Anfrage wurde an das Modell übermittelt. Das lässt sich nicht rückgängig machen. Die Antwort wird nicht angezeigt.",
      bodyNoCategories:
        "Ihre geprüfte Anfrage wurde an das Modell übermittelt. Das lässt sich nicht rückgängig machen. Die Antwort wird nicht angezeigt.",
      action: "Formulieren Sie Ihre Frage neu. Erneutes Senden löst eine neue Prüfung aus.",
      statusAnnouncement: "Antwort zurückgehalten. Die Antwort des Modells wird nicht angezeigt.",
    },
    result: {
      decision: "Entscheidung: {decision}",
      policyVersion: "Richtlinienversion: {version}",
      reference: "Referenz: {request_id}",
      transformed: "Vor dem Versand ersetzt oder geschwärzt: {categories}.",
      transformedNone: "Vor dem Versand wurde nichts ersetzt oder geschwärzt. Die Erkennung ist nicht lückenlos.",
    },
    /** Privacy summary of a completed request (input and output check). */
    summary: {
      title: "Prüfung dieser Anfrage",
      input: "Ihre Anfrage",
      output: "Antwort des Modells",
      none: "Keine Angaben erkannt",
      outputNote:
        "Auch die Antwort wird geprüft. Angaben, die die Richtlinie betreffen, werden ersetzt oder geschwärzt, bevor Sie sie sehen.",
    },
    response: {
      title: "Antwort",
      ownLabel: "Sie, {time}",
      label: "Modell {model}, {time}",
      demoNote: "Simulierte Antwort des Demo-Anbieters. Es wurde nichts an einen externen Anbieter versendet.",
      plainText:
        "Die Antwort wird als reiner Text angezeigt. Webadressen erscheinen als Text, nicht als Link. Bilder werden nicht geladen.",
      placeholdersHint: "Die Antwort enthält Platzhalter. Die Originalwerte werden nicht wieder eingesetzt.",
      /** Shown below an answer with finish_reason "length". */
      truncated: "Gekürzt: Die Antwort hat das Längenlimit erreicht.",
      copy: "Antwort kopieren",
      copied: "Antwort kopiert. Andere Programme auf Ihrem Gerät können die Zwischenablage lesen.",
    },
    /** The history lives only in the memory of this browser tab. */
    history: {
      title: "Verlauf",
      noticeLabel: "Hinweis zum Verlauf",
      memoryOnly:
        "Der Verlauf liegt nur im Arbeitsspeicher dieses Browser-Tabs. Er wird weder im Browser noch auf dem Server dauerhaft gespeichert.",
      reloadClears:
        "Neuladen, Schliessen des Tabs oder Abmelden löscht den Verlauf. Er lässt sich nicht wiederherstellen.",
      deviceOriginals:
        "Originaltexte können trotzdem auf Ihrem Gerät vorhanden sein, zum Beispiel in der Zwischenablage oder in Ursprungsdateien.",
      emptyTitle: "Noch keine Nachricht",
      emptyBody: "Nach «Senden» erscheinen hier Ihre Nachricht und die Antwort.",
      clear: "Verlauf leeren",
      clearTitle: "Verlauf leeren?",
      clearBody:
        "Alle Nachrichten in diesem Browser-Tab werden entfernt. Das lässt sich nicht rückgängig machen. Kopieren Sie vorher, was Sie noch brauchen.",
      clearAction: "Verlauf leeren",
      cleared: "Der Verlauf ist geleert.",
      alreadyEmpty: "Der Verlauf ist bereits leer.",
    },
  },

  /** Area "Übersicht": aggregated figures only. */
  overview: {
    title: "Übersicht",
    intro: "Zusammengefasste Zahlen zu den Anfragen über dieses Gateway.",
    aggregateNote:
      "Die Übersicht zeigt nur zusammengefasste Werte. Sie enthält keine Texte aus Anfragen oder Antworten und keine Angaben zu einzelnen Personen.",
    period: "Zeitraum: {period}",
    periodToday: "Heute",
    periodLast7Days: "Letzte 7 Tage",
    periodSinceStart: "Seit dem Start des Gateways",
    metrics: {
      requests: "Anfragen",
      blocked: "Gesperrte Anfragen",
      blockRate: "Sperrquote",
      blockRateHint: "Anteil der gesperrten Anfragen an allen Anfragen.",
      byDecision: "Anfragen nach Entscheidung",
      errors: "Anfragen mit Fehler",
      tokensIn: "Tokens in Anfragen",
      tokensOut: "Tokens in Antworten",
      tokensHint: "Tokens sind Textbausteine. Modelle messen damit die Länge eines Textes.",
      byRoute: "Anfragen nach Modellroute",
      byDay: "Anfragen pro Tag",
    },
    categoriesTitle: "Erkannte Kategorien",
    categoriesHint: "Anzahl erkannter Angaben je Kategorie, über alle Anfragen zusammengezählt.",
    categoriesEmpty: "Im gewählten Zeitraum wurden keine Angaben erkannt.",
    categoriesCount: "Anzahl",
    providersEmpty: "Es sind keine Anbieter konfiguriert. Öffnen Sie «Anbieter», um den Stand zu prüfen.",
    providersTitle: "Anbieterstatus",
    tableCaption: "Kennzahlen als Tabelle",
    emptyTitle: "Noch keine Anfragen",
    emptyBody: "Senden Sie im Bereich «Ausprobieren» einen erfundenen Text. Danach erscheinen hier die Zahlen.",
    emptyAction: "Zu «Ausprobieren»",
    loading: "Die Kennzahlen werden geladen.",
    loadFailed:
      "Die Kennzahlen konnten nicht geladen werden. Die Prüfung im Gateway ist davon nicht betroffen. Laden Sie die Seite neu.",
  },

  /** Area "Richtlinie": action per category, custom terms, versions. */
  policy: {
    title: "Richtlinie",
    intro: "Die Richtlinie legt fest, was mit erkannten Angaben geschieht. Jede Änderung wird eine neue Version.",
    demoNote: "Änderungen gelten ab der nächsten Anfrage. Eine zweite Freigabe gibt es im Demo nicht.",
    activeVersion: "Aktive Version: {version}",
    activeSince: "Aktiv seit {datetime}",
    loading: "Die Richtlinie wird geladen.",
    loadFailed: "Die Richtlinie konnte nicht geladen werden. Die aktive Version gilt weiterhin. Laden Sie die Seite neu.",
    noActive: "Es ist keine Richtlinie aktiv. Ohne aktive Richtlinie sendet das Gateway keine Anfragen an den Anbieter.",
    classes: {
      title: "Aktion je Kategorie",
      intro: "Wählen Sie für jede Kategorie, was mit erkannten Angaben geschieht.",
      column: {
        category: "Kategorie",
        activeVersion: "Aktive Version",
        newVersion: "Neue Version",
        change: "Änderung",
      },
      actionSelectLabel: "Aktion für {name}",
      actionsHelp: "Was bedeuten die Aktionen?",
      onlyChanges: "Nur Änderungen zeigen",
      choosePlaceholder: "Bitte wählen",
      notSet: "keine Regel",
    },
    minimum: {
      label: "Mindestregel, nicht änderbar",
      help: "Diese Regel gilt für alle Organisationen. Sie lässt sich nicht abschwächen.",
      summary:
        "Zugangsdaten und Schlüssel, behördliche Identifikatoren und besonders schützenswerte Angaben werden immer gesperrt.",
    },
    unknownFixed: "Im Demo immer gesperrt, nicht änderbar.",
    order:
      "Treffen mehrere Regeln zu, gilt die strengste: Sperren vor Schwärzen, Schwärzen vor Ersetzen, Ersetzen vor Zulassen. Eine einzige gesperrte Angabe sperrt die ganze Anfrage.",
    change: {
      unchanged: "Unverändert",
      stricter: "Verschärft",
      relaxed: "Gelockert",
      minimum: "Mindestregel",
    },
    relaxedNote_one:
      "Diese Version lockert {count} Einstellung. Im Betrieb müsste eine zweite Person sie freigeben. Im Demo können Sie sie selbst aktivieren.",
    relaxedNote_other:
      "Diese Version lockert {count} Einstellungen. Im Betrieb müsste eine zweite Person sie freigeben. Im Demo können Sie sie selbst aktivieren.",
    terms: {
      title: "Eigene Begriffe",
      intro: "Wörter, die das Gateway als vertrauliche Geschäftsinformation erkennt, zum Beispiel interne Projektnamen.",
      action: "Was bei einem Treffer geschieht, legt die Aktion der Kategorie «Vertrauliche Geschäftsinformationen» fest.",
      fieldLabel: "Neuer Begriff",
      fieldHint: "Ein Wort oder eine Wortgruppe mit {min} bis {max} Zeichen.",
      limitHint: "Höchstens {max} eigene Begriffe pro Version.",
      add: "Begriff hinzufügen",
      remove: "Entfernen",
      removeLabel: "Begriff {name} entfernen",
      listLabel: "Eingetragene Begriffe",
      count_one: "{count} eigener Begriff",
      count_other: "{count} eigene Begriffe",
      empty: "Noch keine eigenen Begriffe. Tragen Sie zum Beispiel einen erfundenen Projektnamen ein.",
      errorEmpty: "Das Feld ist leer. Tragen Sie einen Begriff ein.",
      errorTooShort: "Der Begriff ist zu kurz. Er braucht mindestens {min} Zeichen.",
      errorTooLong: "Der Begriff ist zu lang. Erlaubt sind höchstens {max} Zeichen.",
      errorTooMany:
        "Die Liste ist voll. Es sind höchstens {max} eigene Begriffe möglich. Entfernen Sie zuerst einen Begriff.",
      errorDuplicate: "Diesen Begriff gibt es schon in der Liste.",
      privacyNote: "Eigene Begriffe erscheinen nicht im Protokoll und nicht in Fehlermeldungen.",
    },
    draft: {
      newVersion: "Neue Version anlegen",
      basedOn: "Neue Version auf Basis von Version {version}",
      save: "Als neue Version speichern",
      saveLoading: "Wird gespeichert",
      unsaved: "Nicht gespeichert",
      saved: "Version {version} ist gespeichert. Aktiv wird sie erst, wenn Sie sie aktivieren.",
      noChange: "Die neue Version entspricht der aktiven Version {version}. Ändern Sie mindestens eine Einstellung.",
      discard: "Änderungen verwerfen",
    },
    versions: {
      title: "Versionen",
      column: {
        version: "Version",
        status: "Status",
        created: "Erstellt",
        actions: "Aktion",
      },
      status: {
        draft: "Entwurf",
        active: "Aktiv",
        superseded: "Abgelöst",
      },
      versionLabel: "Version {version}",
      activate: "Version aktivieren",
      activateLabel: "Version {version} aktivieren",
      activateLoading: "Wird aktiviert",
      reactivate: "Erneut aktivieren",
      activateTitle: "Version {version} aktivieren?",
      activateBody:
        "Ab der nächsten Anfrage gilt Version {version}. Die bisher aktive Version {active_version} bleibt in der Liste und lässt sich wieder aktivieren.",
      activated: "Version {version} ist aktiv. Sie gilt ab der nächsten Anfrage.",
      empty: "Es gibt erst eine Version. Ändern Sie eine Einstellung und speichern Sie sie als neue Version.",
    },
    errors: {
      minimumViolation:
        "Für {name} gilt die Mindestregel «Sperren». Die Version wurde nicht gespeichert. Die Seite hat «Sperren» für {name} wieder eingesetzt, Ihre übrigen Änderungen bleiben erhalten. Speichern Sie erneut.",
      missingAction: "Für {name} fehlt eine Aktion. Wählen Sie eine Aktion aus der Liste.",
      saveSummary: "Die Version wurde nicht gespeichert. Korrigieren Sie die markierten Angaben.",
      networkOnSave:
        "Keine Verbindung zum Gateway. Ob die Version gespeichert wurde, ist nicht bekannt. Laden Sie die Seite neu und prüfen Sie die Liste der Versionen, bevor Sie erneut speichern.",
      activateFailed:
        "Version {version} wurde nicht aktiviert. Die bisher aktive Version gilt weiterhin. Laden Sie die Seite neu und versuchen Sie es erneut.",
      fieldInvalid: "Das Gateway hat diese Aktion abgelehnt. Wählen Sie eine andere Aktion.",
      termInvalid: "Das Gateway hat diesen Begriff abgelehnt. Passen Sie ihn an oder entfernen Sie ihn.",
      fourEyes:
        "Version {version} lockert die aktive Richtlinie. Das Gateway hat die Aktivierung abgelehnt, weil sie eine zweite Person freigeben müsste. Die bisher aktive Version gilt weiterhin.",
    },
  },

  /** Area "Anbieter". */
  providers: {
    title: "Anbieter",
    intro: "An diese Anbieter kann das Gateway geprüfte Anfragen senden. Standard im Demo ist der Demo-Anbieter.",
    coverage: "Die Web- und Handy-Apps der Anbieter laufen nicht über Gateway AI.",
    realTitle: "Echte Anbieter",
    enabledLabel: "{provider} aktivieren",
    model: {
      label: "Modell-ID",
      hint: "Tragen Sie die Modell-ID so ein, wie sie im Konto des Anbieters steht. Erlaubt sind Buchstaben, Ziffern und die Zeichen . _ : / -.",
      envHint: "Leer lassen, wenn das Modell in der Konfiguration des Gateways steht ({setting}).",
      invalid:
        "Die Modell-ID ist nicht gültig. Erlaubt sind Buchstaben, Ziffern und die Zeichen . _ : / -, höchstens 128 Zeichen.",
    },
    errors: {
      conflictTitle: "Die Konfiguration konnte nicht gespeichert werden.",
      conflictBody:
        "Für diesen Anbieter besteht schon eine Konfiguration, die das Gateway nicht überschreibt. Es wurde nichts geändert. Laden Sie die Seite neu und prüfen Sie den Stand.",
    },
    loading: "Die Anbieter werden geladen.",
    loadFailed: "Die Anbieter konnten nicht geladen werden. Ihre Einstellungen sind unverändert. Laden Sie die Seite neu.",
    column: {
      provider: "Anbieter",
      model: "Modell",
      region: "Region",
      status: "Status",
      key: "Anbieterschlüssel",
      note: "Hinweis",
    },
    regionHint: "Region, in der der Anbieter nach eigener Angabe verarbeitet.",
    /** Display names. Keys equal ProviderConfig.name of the control API. */
    names: {
      demo: "Demo-Anbieter",
      openai: "OpenAI",
      anthropic: "Anthropic",
      gemini: "Google Gemini",
    },
    demo: {
      name: "Demo-Anbieter",
      description: "Simulation im Gateway. Es wird nichts versendet.",
      detail:
        "Der Demo-Anbieter antwortet ohne Netzwerkverbindung. Auf denselben Text antwortet er immer gleich und nennt die Platzhalter, die er erhalten hat. So sehen Sie, was bei einem Anbieter ankäme.",
      keyNotNeeded: "nicht nötig",
    },
    external: {
      syntheticOnly: "Nur mit synthetischen Daten verwenden.",
      syntheticExplain:
        "Synthetische Daten sind erfundene Testdaten ohne Bezug zu echten Personen, Kunden oder Geschäften.",
      transmitted: "Der geprüfte Text wird an diesen Anbieter übermittelt.",
    },
    /** Keys equal ProviderConfig.status of the control API. */
    status: {
      approved: "Aktiv",
      pending_review: "Nicht freigeschaltet",
      disabled: "Deaktiviert",
    },
    enablement: {
      byConfig: "Echte Anbieter werden in der Konfiguration des Gateways freigeschaltet, nicht in dieser Oberfläche.",
      setting: "Einstellung in der Konfiguration: {setting}",
      enabled: "Echte Anbieter sind in der Konfiguration freigeschaltet.",
      notEnabled:
        "Echte Anbieter sind in der Konfiguration nicht freigeschaltet. Anfragen an diese Anbieter sind nicht möglich.",
    },
    /** Provider key: write-only, never displayed again. */
    key: {
      set: "hinterlegt",
      notSet: "nicht hinterlegt",
      statusSet: "Schlüssel hinterlegt",
      statusNotSet: "Kein Schlüssel hinterlegt",
      label: "Anbieterschlüssel für {provider}",
      hint: "Sie erstellen den Schlüssel im Konto des Anbieters. Nach dem Speichern zeigt das Gateway nur noch «hinterlegt», nie den Schlüssel selbst.",
      writeOnly: "Der Schlüssel lässt sich speichern oder ersetzen, aber nicht mehr anzeigen.",
      memoryOnly:
        "Das Gateway hält den Schlüssel nur im Arbeitsspeicher, nicht in der Datenbank. Ein hier eingegebener Schlüssel gilt bis zum nächsten Neustart des Gateways.",
      notShown: "Der Schlüssel erscheint nicht in Antworten und nicht im Protokoll.",
      save: "Speichern",
      saveLoading: "Wird gespeichert",
      replaceHint: "Der bisherige Schlüssel wird überschrieben und lässt sich nicht zurückholen.",
      saved: "Der Schlüssel ist hinterlegt. Er wird nicht mehr angezeigt.",
      reenter: "Fügen Sie den Schlüssel erneut ein.",
      errorEmpty: "Das Feld ist leer. Fügen Sie den Schlüssel ein.",
      errorLength:
        "Der Schlüssel ist zu kurz oder zu lang. Erlaubt sind {min} bis {max} Zeichen. Kopieren Sie ihn vollständig aus dem Konto des Anbieters.",
    },
  },

  /** Area "API-Schlüssel" (gateway keys for applications). */
  keys: {
    title: "API-Schlüssel",
    intro: "Mit einem API-Schlüssel nutzen Anwendungen das Gateway über die API. Er wird nur einmal angezeigt.",
    noteLabel: "Hinweis zu API-Schlüsseln",
    storageNote:
      "Das Gateway speichert von jedem Schlüssel nur die Kurzkennung und einen Prüfwert. Den vollständigen Schlüssel kann danach niemand mehr anzeigen.",
    warning:
      "Behandeln Sie API-Schlüssel wie Passwörter. Fügen Sie sie nie in Nachrichten, Tickets oder Dokumente ein.",
    usageHint: "Ihre Anwendung sendet den Schlüssel bei jeder Anfrage im Header «Authorization».",
    serviceAccount: "Servicekonto: {name}",
    serviceAccountHint: "Ein Servicekonto steht für eine Anwendung. Ihm gehören die API-Schlüssel dieser Anwendung.",
    prefixHint:
      "Die Kurzkennung ist der Anfang des Schlüssels. Mit ihr erkennen Sie einen Schlüssel wieder. Für die Anmeldung reicht sie nicht.",
    loading: "Die Schlüssel werden geladen.",
    loadFailed: "Die Schlüssel konnten nicht geladen werden. Es wurde nichts verändert. Laden Sie die Seite neu.",
    emptyTitle: "Noch kein API-Schlüssel",
    emptyBody: "Erstellen Sie einen Schlüssel, um das Gateway aus einer Anwendung zu nutzen.",
    emptyServiceAccounts:
      "Es gibt noch kein Servicekonto. Ohne Servicekonto lassen sich keine Schlüssel erstellen. Nennen Sie das der Person, die das Gateway betreibt.",
    create: {
      title: "Neuer Schlüssel",
      expiresLabel: "Gültigkeit in Tagen",
      expiresHint: "Ganze Zahl von {min} bis {max}. Danach ist der Schlüssel ungültig.",
      expiresInvalid: "Geben Sie eine ganze Zahl von {min} bis {max} ein.",
      button: "Schlüssel erstellen",
      loading: "Wird erstellt",
    },
    /** One-time display right after creation. */
    reveal: {
      title: "Schlüssel erstellt",
      lead: "Nur jetzt sichtbar.",
      body: "Kopieren Sie den Schlüssel und legen Sie ihn an einem sicheren Ort ab, zum Beispiel in einem Passwortmanager. Nach dem Schliessen kann ihn niemand mehr anzeigen.",
      lost: "Geht der Schlüssel verloren, erstellen Sie einen neuen und widerrufen Sie den alten.",
      keyLabel: "Ihr neuer API-Schlüssel",
      prefixLabel: "Kurzkennung",
      validUntil: "Gültig bis {date}",
      copy: "Schlüssel kopieren",
      copied: "Schlüssel kopiert. Andere Programme auf Ihrem Gerät können die Zwischenablage lesen.",
      clipboardHint: "Leeren Sie die Zwischenablage, nachdem Sie den Schlüssel eingefügt haben.",
      confirm: "Ich habe den Schlüssel an einem sicheren Ort abgelegt.",
      confirmRequired:
        "Bestätigen Sie zuerst, dass Sie den Schlüssel abgelegt haben. Danach können Sie den Dialog schliessen.",
      close: "Schliessen",
      closeConfirmTitle: "Dialog schliessen?",
      closeConfirmBody: "Der Schlüssel wird danach nie wieder angezeigt.",
      closeConfirmAction: "Endgültig schliessen",
      closeConfirmStay: "Zurück zum Schlüssel",
    },
    column: {
      prefix: "Kurzkennung",
      serviceAccount: "Servicekonto",
      created: "Erstellt",
      expires: "Gültig bis",
      status: "Status",
      actions: "Aktion",
    },
    status: {
      active: "Aktiv",
      expired: "Abgelaufen",
      revoked: "Widerrufen",
    },
    revokedAt: "Widerrufen am {date}",
    expiredAt: "Abgelaufen am {date}",
    revoke: {
      button: "Widerrufen",
      buttonLabel: "Schlüssel {prefix} widerrufen",
      title: "Schlüssel {prefix} widerrufen?",
      body: "Anwendungen mit diesem Schlüssel können ab sofort keine Anfragen mehr senden. Der Widerruf lässt sich nicht rückgängig machen.",
      confirm: "Endgültig widerrufen",
      loading: "Wird widerrufen",
      done: "Schlüssel widerrufen. Anfragen mit diesem Schlüssel werden ab sofort abgelehnt.",
      noAction: "Keine Aktion möglich. Anfragen mit diesem Schlüssel werden abgelehnt.",
    },
  },

  /** Area "Protokoll": metadata only, never content. */
  audit: {
    title: "Protokoll",
    metadataOnly:
      "Das Protokoll enthält nur Metadaten. Texte aus Anfragen und Antworten und erkannte Angaben werden nicht gespeichert. Sie erscheinen deshalb hier nicht.",
    timezone: "Zeiten in Ortszeit ({timezone})",
    tableCaption: "Protokolleinträge, neueste zuerst",
    column: {
      time: "Zeit",
      decision: "Entscheidung",
      route: "Modellroute",
      policyVersion: "Richtlinienversion",
      requestId: "Referenz (Request-ID)",
      status: "Status",
    },
    routeHint: "Modellroute: Modell und Anbieter, über die die Anfrage lief.",
    requestIdHint:
      "Die Referenz enthält keine Inhalte. Mit ihr finden Sie einen Eintrag wieder, zum Beispiel zu einer Fehlermeldung.",
    versionValue: "Version {version}",
    dispatched: "übermittelt",
    notTransmitted: "nicht übermittelt",
    /** Keys equal AuditEvent.status of the control API. */
    status: {
      started: "Gestartet",
      succeeded: "Abgeschlossen",
      blocked: "Gesperrt",
      failed: "Fehlgeschlagen",
    },
    filter: {
      title: "Einträge filtern",
      decision: "Entscheidung",
      allDecisions: "Alle Entscheidungen",
      stream: "Bereich",
      event: "Ereignis",
      allEvents: "Alle Ereignisse",
    },
    /** Keys equal the AuditEvent.stream values of the control API. */
    streams: {
      request: "Anfragen",
      admin: "Anmeldung und Verwaltung",
    },
    adminTableCaption: "Einträge zu Anmeldung und Verwaltung, neueste zuerst",
    adminColumn: {
      time: "Zeit",
      event: "Ereignis",
      requestId: "Referenz (Request-ID)",
    },
    /**
     * Keys equal AuditEvent.event_type of the admin stream. The catalogue is open: a type
     * without a label here is shown with its technical name.
     */
    eventType: {
      "session.created": "Angemeldet",
      "session.revoked": "Sitzung beendet",
      "auth.login_failed": "Anmeldung fehlgeschlagen",
      "policy.created": "Richtlinie erstellt",
      "policy.activated": "Richtlinie aktiviert",
      "api_key.created": "API-Schlüssel erstellt",
      "api_key.revoked": "API-Schlüssel widerrufen",
      "provider_config.created": "Anbieter eingerichtet",
      "provider_config.updated": "Anbieter geändert",
      "audit.read": "Protokoll angezeigt",
    },
    /** Keys equal AuditEvent.reason (closed list of the control API). */
    reason: {
      logout: "Abmeldung",
      replaced: "Ersetzt durch neue Anmeldung",
      invalid_credentials: "Passwort ungültig",
    },
    loadMore: "Weitere {count} laden",
    allLoaded: "Alle Einträge sind geladen.",
    loading: "Die Einträge werden geladen.",
    loadFailed: "Das Protokoll konnte nicht geladen werden. Es wurde nichts verändert. Laden Sie die Seite neu.",
    emptyTitle: "Noch keine Einträge",
    emptyBody: "Sobald eine Anfrage über das Gateway läuft, erscheint hier ein Eintrag.",
    emptyAction: "Zu «Ausprobieren»",
    emptyFilter: "Für diesen Filter gibt es keine Einträge. Wählen Sie «Alle Entscheidungen».",
    emptyAdminBody: "Sobald sich jemand anmeldet oder eine Einstellung ändert, erscheint hier ein Eintrag.",
    emptyEventFilter: "Für diesen Filter gibt es keine Einträge. Wählen Sie «Alle Ereignisse».",
    /** Page without rows but with a next cursor: the server has not scanned every entry yet. */
    searchMoreTitle: "Bisher keine Treffer",
    searchMoreBody:
      "In den bisher durchsuchten Einträgen gibt es keinen Treffer. Ältere Einträge sind noch nicht durchsucht. Wählen Sie «Weiter suchen».",
    searchMore: "Weiter suchen",
  },

  /** Area "Anmeldung": local demo administrator. */
  login: {
    title: "Anmelden",
    heading: "Anmelden bei Gateway AI",
    demoAccess: "Lokaler Demo-Zugang. Kein Single Sign-on.",
    intro:
      "Melden Sie sich mit dem Passwort des Demo-Administrators an. Das Passwort erhalten Sie von der Person, die das Gateway betreibt.",
    passwordLabel: "Passwort",
    submit: "Anmelden",
    submitLoading: "Wird angemeldet",
    failed: "Die Anmeldung ist fehlgeschlagen. Prüfen Sie das Passwort und versuchen Sie es erneut.",
    passwordEmpty: "Das Feld ist leer. Geben Sie das Passwort ein.",
    tooManyAttempts_one: "Zu viele Anmeldeversuche. Versuchen Sie es in {count} Sekunde erneut.",
    tooManyAttempts_other: "Zu viele Anmeldeversuche. Versuchen Sie es in {count} Sekunden erneut.",
    signedOut: "Sie sind abgemeldet. Der Verlauf ist gelöscht.",
    sessionExpired: "Ihre Sitzung ist abgelaufen. Melden Sie sich erneut an. Der Verlauf ist gelöscht.",
    aboutTitle: "Was Gateway AI tut",
    aboutBody:
      "Gateway AI prüft Ihre Texte, bevor sie an ein KI-Modell gehen, und ersetzt erkannte Personendaten durch Platzhalter. Die Erkennung ist nicht lückenlos.",
    aboutCoverage:
      "Gateway AI prüft nur Anfragen, die über dieses Gateway laufen. Die eigenen Apps der Anbieter sind nicht abgedeckt.",
  },

  /**
   * Maker and links to the website of LeLu KLG: footer line of the sign-in window and the
   * dialog «Über Gateway AI» in the sidebar. The addresses are fixed in components/About.tsx.
   */
  about: {
    title: "Über Gateway AI",
    maker: "Gateway AI von LeLu KLG",
    links: {
      site: "lelu.one",
      imprint: "Impressum",
      privacy: "Datenschutz",
    },
    newWindow: "Öffnet in einem neuen Fenster.",
  },

  /**
   * Error texts. The interface never shows error.message of the server or
   * provider texts, only these texts plus the reference (SR-23, SR-24).
   */
  errors: {
    /** The 10 error codes of the specification, section 06. */
    codes: {
      INVALID_REQUEST: {
        title: "Die Anfrage ist nicht gültig.",
        body: "Das Gateway hat die Anfrage abgelehnt, weil Aufbau oder Angaben nicht dem erwarteten Format entsprechen. Es wurde nichts geändert und nichts an das Modell übermittelt.",
        action: "Prüfen Sie Ihre Eingabe und senden Sie sie erneut. Bleibt die Meldung bestehen, laden Sie die Seite neu.",
      },
      UNAUTHENTICATED: {
        title: "Sie sind nicht angemeldet.",
        body: "Das Gateway konnte Ihre Anmeldung nicht bestätigen, zum Beispiel weil die Sitzung abgelaufen ist. Es wurde nichts geändert und nichts an das Modell übermittelt.",
        action: "Melden Sie sich neu an.",
      },
      FORBIDDEN: {
        title: "Diese Aktion ist nicht erlaubt.",
        body: "Das Gateway hat die Aktion abgelehnt. Es wurde nichts geändert und nichts an das Modell übermittelt.",
        action:
          "Laden Sie die Seite neu und versuchen Sie es erneut. Bleibt die Meldung bestehen, melden Sie sich ab und wieder an.",
      },
      POLICY_BLOCKED: {
        title: "Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.",
        body: "Die lokale Prüfung hat Angaben erkannt, die die Richtlinie sperrt. Es wurde nichts an das Modell übermittelt.",
        action: "Entfernen Sie die betroffenen Angaben und senden Sie den Text erneut.",
      },
      NOT_FOUND: {
        title: "Der Eintrag wurde nicht gefunden.",
        body: "Unter dieser Adresse gibt es keinen Eintrag. Es wurde nichts verändert.",
        action: "Prüfen Sie die Adresse oder gehen Sie zurück zur Übersicht.",
      },
      PAYLOAD_TOO_LARGE: {
        title: "Der Text ist zu lang.",
        body: "Text und Verlauf überschreiten zusammen die zulässige Grösse. Es wurde nichts an das Modell übermittelt.",
        action: "Kürzen Sie den Text oder leeren Sie den Verlauf.",
      },
      RATE_LIMITED: {
        title: "Zu viele Anfragen in kurzer Zeit.",
        body: "Das Anfragelimit ist erreicht. Es wurde nichts an das Modell übermittelt.",
        action: "Warten Sie einen Moment und versuchen Sie es dann erneut.",
        retryIn_one: "Versuchen Sie es in {count} Sekunde erneut.",
        retryIn_other: "Versuchen Sie es in {count} Sekunden erneut.",
      },
      PROVIDER_ERROR: {
        title: "Das Modell hat keine verwertbare Antwort geliefert.",
        body: "Beim Anbieter ist ein Fehler aufgetreten. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. Es wird keine Antwort angezeigt.",
        action:
          "Senden Sie die Nachricht erneut oder wählen Sie ein anderes Modell. Erneutes Senden kann eine zweite Übermittlung auslösen. Bei Modellen mit Denkphase kann das Limit schon beim Denken aufgebraucht sein.",
      },
      PRIVACY_UNAVAILABLE: {
        title: "Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar.",
        body: "Ohne abgeschlossene Prüfung gibt das Gateway nichts weiter. Ihre Anfrage wurde deshalb nicht an das Modell übermittelt.",
        action:
          "Versuchen Sie es später erneut. Bleibt die Meldung bestehen, nennen Sie die Referenz der Person, die das Gateway betreibt.",
      },
      PROVIDER_TIMEOUT: {
        title: "Das Modell hat nicht rechtzeitig geantwortet.",
        body: "Die Wartezeit für die Antwort des Anbieters ist abgelaufen. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. Es wird keine Antwort angezeigt.",
        action:
          "Senden Sie die Nachricht erneut oder wählen Sie ein anderes Modell. Erneutes Senden kann eine zweite Übermittlung auslösen.",
      },
    },
    /** Errors without a server answer, or with a code this interface does not know. */
    client: {
      network: {
        title: "Keine Verbindung zum Gateway.",
        body: "Das Gateway hat nicht geantwortet. Ob Ihre Anfrage angekommen ist, ist nicht bekannt.",
        action: "Prüfen Sie Ihre Netzwerkverbindung und senden Sie die Nachricht erneut.",
      },
      offline: {
        title: "Ihr Gerät ist offline.",
        body: "Ohne Netzwerkverbindung wird nichts gesendet. Ihr Text bleibt im Eingabefeld.",
        action: "Stellen Sie die Verbindung wieder her und senden Sie die Nachricht dann.",
      },
      timeout: {
        title: "Die Antwort des Gateways ist ausgeblieben.",
        body: "Die Oberfläche hat das Warten beendet. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt.",
        action: "Senden Sie die Nachricht bei Bedarf erneut.",
      },
      unknown: {
        title: "Die Anfrage konnte nicht verarbeitet werden.",
        body: "Das Gateway hat einen Fehler gemeldet, den diese Oberfläche nicht kennt.",
        action:
          "Versuchen Sie es erneut. Bleibt die Meldung bestehen, nennen Sie die Referenz der Person, die das Gateway betreibt.",
      },
      render: {
        title: "Die Seite kann nicht angezeigt werden.",
        body: "In der Oberfläche ist ein Fehler aufgetreten. Es wurden keine Inhalte an einen Fehlerdienst gesendet.",
        action: "Laden Sie die Seite neu. Der Verlauf dieses Tabs wird dabei gelöscht.",
      },
    },
    /** Refinements by error.details.reason (ErrorReason of the gateway). */
    reasons: {
      NOT_ANALYZABLE: {
        title: "Nicht gesendet: Der Text konnte nicht abschliessend geprüft werden.",
        body: "Mögliche Ursachen sind die Länge, kodierte Abschnitte oder ungewöhnliche Zeichen. Es wurde nichts an das Modell übermittelt.",
        action: "Kürzen Sie den Text und senden Sie ihn erneut.",
      },
      NO_ACTIVE_POLICY: {
        title: "Nicht gesendet: Es ist keine Richtlinie aktiv.",
        body: "Ohne aktive Richtlinie gibt das Gateway nichts weiter. Ihre Anfrage wurde deshalb nicht an das Modell übermittelt.",
        action: "Aktivieren Sie im Bereich «Richtlinie» eine Version und senden Sie den Text erneut.",
      },
      PLATFORM_MINIMUM_VIOLATION: {
        title: "Nicht gespeichert: Die Version schwächt eine Mindestregel ab.",
        body: "Zugangsdaten und Schlüssel, behördliche Identifikatoren und besonders schützenswerte Angaben werden immer gesperrt. Diese Regeln lassen sich nicht ändern.",
        action: "Setzen Sie diese Kategorien auf «Sperren» und speichern Sie erneut.",
      },
      MODEL_NOT_APPROVED: {
        title: "Dieses Modell steht nicht zur Verfügung.",
        body: "Das gewählte Modell ist in diesem Gateway nicht freigeschaltet. Es wurde nichts an das Modell übermittelt.",
        action: "Laden Sie die Liste der Modelle neu und wählen Sie ein anderes Modell.",
      },
      CSRF_CHECK_FAILED: {
        title: "Die Sicherheitsprüfung der Sitzung ist fehlgeschlagen.",
        body: "Das Gateway konnte nicht bestätigen, dass die Aktion von dieser Seite stammt. Es wurde nichts geändert.",
        action: "Laden Sie die Seite neu und versuchen Sie es erneut.",
      },
      LIMIT_EXCEEDED: {
        title: "Eine Angabe überschreitet ein Limit.",
        body: "Eine Eingabe ist zu lang oder eine Liste hat zu viele Einträge. Es wurde nichts geändert und nichts an das Modell übermittelt.",
        action: "Kürzen Sie die Eingabe und versuchen Sie es erneut.",
      },
      UNSUPPORTED_FEATURE: {
        title: "Diese Funktion gibt es im Demo nicht.",
        body: "Die Anfrage verlangt eine Funktion, die das Demo nicht unterstützt. Es wurde nichts an das Modell übermittelt.",
        action: "Senden Sie die Anfrage ohne diese Funktion erneut.",
      },
      PROVIDER_RATE_LIMITED: {
        title: "Der Anbieter nimmt zurzeit keine weiteren Anfragen an.",
        body: "Das Anfragelimit beim Anbieter ist erreicht. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. Es wird keine Antwort angezeigt.",
        action: "Warten Sie einen Moment und senden Sie die Nachricht erneut oder wählen Sie ein anderes Modell.",
      },
      REAL_PROVIDERS_DISABLED: {
        title: "Nicht gesendet: Echte Anbieter sind nicht freigeschaltet.",
        body: "Echte Anbieter werden in der Konfiguration des Gateways freigeschaltet. Es wurde nichts an einen Anbieter übermittelt.",
        action: "Wählen Sie ein Modell des Demo-Anbieters.",
      },
    },
    /** Dispatch state, named whenever a request is affected (SR-21). */
    dispatch: {
      notSent: "Es wurde nichts an das Modell übermittelt.",
      maybeSent: "Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt.",
      unknown: "Ob Ihre Anfrage bereits an das Modell übermittelt wurde, ist nicht bekannt.",
    },
    /** Faults of the gateway itself, where the text of the code would be wrong about sending. */
    gateway: {
      /** 503 or 500 after the model call: the answer is withheld. */
      outputCheckFailed: {
        title: "Antwort zurückgehalten: Der Vorgang konnte nicht abgeschlossen werden.",
        body: "Ihre geprüfte Anfrage wurde bereits an das Modell übermittelt. Das lässt sich nicht rückgängig machen. Die Antwort wird nicht angezeigt.",
        action:
          "Senden Sie die Nachricht nur bei Bedarf erneut. Das kann eine zweite Übermittlung auslösen. Erscheint die Meldung wiederholt, nennen Sie die Referenz der Person, die das Gateway betreibt.",
      },
      /** The same without a statement whether the request was sent. */
      unclear: {
        title: "Die Anfrage konnte nicht verarbeitet werden.",
        body: "Im Gateway ist ein unerwarteter Fehler aufgetreten. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt.",
        action:
          "Senden Sie die Nachricht nur bei Bedarf erneut. Das kann eine zweite Übermittlung auslösen. Erscheint die Meldung wiederholt, nennen Sie die Referenz der Person, die das Gateway betreibt.",
      },
    },
    reference: "Referenz: {request_id}",
    referenceCopy: "Referenz kopieren",
    referenceCopied: "Referenz kopiert.",
    referenceHint:
      "Die Referenz enthält keine Inhalte Ihrer Nachricht. Geben Sie nur die Referenz weiter, nicht den Text.",
    noReference: "Es liegt keine Referenz vor, weil keine Antwort des Gateways eingegangen ist. Notieren Sie die Uhrzeit.",
    retryConfirm: {
      title: "Nachricht erneut senden?",
      body: "Die vorherige Anfrage wurde möglicherweise bereits übermittelt. Erneutes Senden löst eine neue Prüfung und eine zweite Übermittlung aus.",
      confirm: "Erneut senden",
      cancel: "Abbrechen",
    },
  },
} as const;

export type DeTexts = typeof de;
