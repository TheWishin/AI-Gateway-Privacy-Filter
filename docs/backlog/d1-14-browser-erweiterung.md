# D1-14 Browser-Erweiterung als Hilfsmittel für chatgpt.com und claude.ai

Status: Entwurf, Entscheid des Owners offen (ADR-024) · Stand: Dezember 2026 · Bezug: `docs/konzeption/desktop-apps-durchsetzung.md`, ADR-024, `docs/backlog/release-d1-demo.md` Abschnitte 6, 8 und 9 · Annahmen sind mit **Annahme** markiert, Aussagen zu Browsern und Stores mit «zu verifizieren».

## 1. Einordnung: Hilfsmittel, keine Durchsetzung

Die Erweiterung ist ein **Hilfsmittel, keine Durchsetzung**. Sie unterstützt Nutzende, die freiwillig vor dem Senden in der Weboberfläche von chatgpt.com oder claude.ai prüfen wollen, was das Gateway aus ihrem Text machen würde. Sie ist keine Kontrolle:

1. Nutzende können sie deaktivieren, entfernen oder umgehen (anderer Browser, Desktop-App, Mobile App).
2. Sie verhindert nichts technisch auf Seiten des Herstellers. Das Stoppen des Sendens geschieht nur in der Oberfläche der Seite und ist nicht manipulationssicher.
3. Sie darf in Kundenunterlagen, Store-Beschreibung und Oberfläche nie als Schutzmassnahme oder Compliance-Nachweis dargestellt werden.

Die Erweiterung ist nicht für D1 zwingend. Sie ist ein Folgeticket (siehe Streichlinie).

## 2. Ticket

### D1-14 Browser-Erweiterung (Manifest V3) mit Vorschau über das lokale Gateway
- **Ziel:** Eine Manifest-V3-Erweiterung für chatgpt.com und claude.ai. Bevor Nutzende einen Prompt in der Weboberfläche des Herstellers senden, schickt der Background-Service-Worker den Text aus dem Eingabefeld an `POST /api/v1/privacy/preview` des lokalen Gateways. Ein Overlay zeigt Entscheid und Kategorien. Nutzende wählen «Text durch geprüfte Fassung ersetzen» (der transformierte Text) oder «Abbrechen». Bei Entscheid BLOCK wird das Senden in der Oberfläche gestoppt.
- **Bezug:** `docs/konzeption/desktop-apps-durchsetzung.md` Abschnitte 4.3 und 8; ADR-024; D1-08 Abnahme 5 (Vorschau); Invarianten INV-12, INV-13, INV-17, INV-19; Master §06 Vorschau.
- **Verzeichnisse:** `apps/extension/` (neu: `manifest.json`, `src/background/`, `src/content/`, `src/options/`, `src/shared/`), `tests/extension/` (Unit und Playwright gegen lokale Mock-Seite), `docs/runbooks/` (Installationshinweis). Kein Eingriff in `apps/gateway`.
- **Schnittstellen:** nutzt `POST /api/v1/privacy/preview` mit Bearer-Gateway-API-Schlüssel (Scope `privacy:preview`, D1-08/D1-09). Anfrage: `model` (freigegebener Alias) und `text`. Antwort: `decision`, `category_counts`, `transformed_text` (nicht bei BLOCK), optional `detector`. Fehlerhülle `{error:{code,message,request_id}}`. Es sind keine Änderungen an den eingefrorenen Verträgen nötig. Der Alias wird in den Optionen gewählt (**Annahme**; alternativ aus `GET /v1/models`).

#### Funktionsumfang

1. **Optionen:** Gateway-URL (Standard `http://127.0.0.1:8080`, konfigurierbar, nur Loopback per HTTP oder beliebiger Host per HTTPS; Prüfung mit dem URL-Parser, siehe unten), API-Schlüssel (einmalig eingeben), Modell-Alias. Schlüssel nur in `chrome.storage.session` oder im Arbeitsspeicher, nie in `chrome.storage.sync` und nie in `localStorage`. Nach Browserneustart muss der Schlüssel erneut eingegeben werden (**Annahme**, akzeptierter Komfortverlust).
2. **Content Script** (nur auf den beiden Hostmustern): erkennt das Eingabefeld und die Sendeaktion (Enter, Senden-Schaltfläche), hält das Senden an, liest den Text des Eingabefelds und übergibt ihn per Nachricht an den Service-Worker. Es hält keinen Text länger als nötig und schreibt keinen Text in Konsole oder Speicher.
3. **Service-Worker:** einziger Ort mit Netzwerkzugriff. Ruft die Vorschau auf, validiert die Antwort strikt, gibt nur `decision`, `category_counts` und `transformed_text` zurück. Timeout, Fehler, ungültige Antwort oder fehlender Schlüssel gelten als Fehler: Das Overlay meldet «Prüfung nicht möglich», und das Senden bleibt standardmässig gestoppt. Eine Option «Trotzdem senden» gibt es nur, wenn der Owner sie ausdrücklich entscheidet (offener Punkt). Dann ist sie ein eigens und deutlich beschrifteter Bypass, der nie als Standard gilt. Die Erweiterung ist ein Hilfsmittel, keine Kontrolle: Nutzende können sie ohnehin umgehen.
4. **Overlay** in einem geschlossenen Shadow Root (`mode: "closed"`): zeigt Entscheid (BLOCK, REDACT, PSEUDONYMIZE, ALLOW), Kategorien mit Anzahl, den transformierten Text als reinen Text (kein HTML) und die Schaltflächen «Text durch geprüfte Fassung ersetzen» und «Abbrechen». Bei BLOCK nur «Abbrechen». Ist der Text im Eingabefeld länger als das Limit der Vorschau (Antwort 413 oder maximale Länge überschritten), zeigt das Overlay den sichtbaren Zustand «Text zu lang», das Senden bleibt gestoppt, und es wird nichts abgeschnitten oder teilweise geprüft. Nach REDACT oder PSEUDONYMIZE enthält die Antwort des Herstellers die Platzhalter, die nicht zurückgesetzt werden; das Overlay weist darauf hin. Texte auf Deutsch (Schweiz).
5. **Ersetzen:** Der transformierte Text wird in das Eingabefeld geschrieben (über die vom Seitenframework akzeptierte Eingabeschnittstelle, nicht durch `innerHTML`). Das Senden löst danach der Nutzende selbst aus.
6. **Sichtbarer Fehler bei Seitenänderung:** Findet das Content Script Eingabefeld oder Sendeaktion nicht mehr (Aufbau der Herstellerseite geändert), zeigt es eine dauerhaft sichtbare Meldung «Erweiterung nicht aktiv: Seitenaufbau nicht erkannt» und das Symbol der Erweiterung wechselt in den Fehlerzustand. Es schweigt nie stillschweigend.
7. **Kein Telemetrie, kein Speichern:** keine Analytics, keine Fehlerberichte an Dritte, kein Speichern von Prompts oder Antworten, keine Protokollierung von Text.

#### Berechtigungen

| Berechtigung | Wert |
|---|---|
| `host_permissions` | `https://chatgpt.com/*`, `https://claude.ai/*`, die konfigurierte Gateway-URL (Standard `http://127.0.0.1:8080/*`); weitere Gateway-URLs nur über `optional_host_permissions` und Nutzerbestätigung |
| `permissions` | `storage` (für Optionen und `storage.session`); sonst nichts |
| Nicht angefordert | `tabs`, `webRequest`, `cookies`, `history`, `<all_urls>`, `scripting` auf anderen Hosts, `nativeMessaging` |
| `content_security_policy` | `extension_pages`: `script-src 'self'; object-src 'none'`; keine Inline-Skripte, kein `eval`, kein Remote-Code |

Erlaubte Gateway-URL: `http://127.0.0.1:<port>`, `http://[::1]:<port>`, `http://localhost:<port>` oder `https://<host>`. Die URL wird mit dem URL-Parser (`new URL`) zerlegt, nicht per Textvergleich oder regulärem Ausdruck. Abgelehnt werden: Angaben zu Benutzer oder Passwort in der URL (Userinfo), `http` mit einem anderen Host als genau `127.0.0.1`, `::1` oder `localhost` (also auch `localhost.evil.example` und `127.0.0.1.evil.example`) sowie alle anderen Schemata. Andere `http`-Ziele werden in den Optionen abgelehnt. Keine Weiterleitungen folgen (`redirect: "error"`).

#### Abnahme

1. Auf der Mock-Seite: Text mit synthetischer E-Mail-Adresse (example.com) und Name wird vor dem Senden geprüft. Das Overlay zeigt Entscheid und Kategorien. «Text durch geprüfte Fassung ersetzen» schreibt den transformierten Text ins Eingabefeld. «Abbrechen» lässt den Text unverändert und sendet nicht.
2. Entscheid BLOCK stoppt das Senden in der Mock-Oberfläche. Es gibt keine Ersetzen-Schaltfläche.
3. Gateway nicht erreichbar, falscher Schlüssel (401), Limit (429), Text zu lang (413), ungültige Antwort, Zeitüberschreitung: sichtbare Fehlermeldung, kein stilles Senden, kein Text in Fehlermeldung oder Konsole.
4. Seitenstruktur der Mock-Seite geändert (Eingabefeld fehlt): sichtbare Meldung nach Punkt 6 oben.
5. Der Schlüssel liegt nach der Eingabe nirgends ausser in `chrome.storage.session` oder im Speicher des Service-Workers. Test: `storage.sync` und `storage.local` enthalten ihn nicht.
6. Beim Laden und im Betrieb keine Netzwerkanfragen ausser an das konfigurierte Gateway. Keine externen Skripte, Schriften oder Bilder.
7. Die Berechtigungsliste des gebauten Pakets entspricht der Tabelle oben. Test vergleicht `manifest.json` mit einer festen Erwartung.
8. Der Verhaltenshinweis «Hilfsmittel, keine Durchsetzung» erscheint in den Optionen und in der Beschreibung.
9. Keine echten Herstellerseiten in der CI. Nur synthetische Daten. Schlüsselformate in Tests werden zur Laufzeit zusammengesetzt.

#### Tests

- **Logik-Unit-Tests** (reine Funktionen, ohne Browser): URL-Validierung (Loopback, https, Ablehnung anderer Ziele; Randfälle wie `http://localhost.evil.example`, `http://127.0.0.1.evil.example`, `http://user:pw@127.0.0.1`, `http://127.0.0.1@evil.example`, Gross- und Kleinschreibung, fehlender Port, `ftp:`), Antwortvalidierung (strikt, unbekannte Felder, fehlendes `transformed_text` bei BLOCK), Abbildung Entscheid auf Overlay-Zustand, Fehlerklassifizierung ohne Text, Prüfung dass kein Text in Fehlerobjekten oder `toString` erscheint.
- **Playwright** gegen eine lokale Mock-Seite, die ein Eingabefeld (contenteditable und Textarea) und eine Senden-Schaltfläche nachbildet, mit geladener Erweiterung und einem lokalen Mock-Gateway auf zufälligem freiem Port. Fälle: ALLOW, REDACT, PSEUDONYMIZE, BLOCK, Fehlerfälle, geänderte Seitenstruktur, Overlay in geschlossenem Shadow Root (Seitenskript kommt nicht an das Overlay), Eingabe von Skript-Text wird als Text dargestellt.
- **Nie** gegen chatgpt.com oder claude.ai in der CI. Manuelle Probe gegen die echten Seiten nur mit synthetischen Daten und nur vom Team (zu verifizieren, ob die Nutzungsbedingungen der Hersteller automatisierte Zugriffe erlauben; die Erweiterung automatisiert nichts, sie liest nur das Eingabefeld des Nutzenden).

#### Sicherheitsreview (Prüfpunkte)

| Nr. | Punkt | Frage oder Anforderung |
|---|---|---|
| S1 | Berechtigungen | Nur die Tabelle oben. Keine breiteren Hostmuster. Prüfung bei jedem Build. |
| S2 | Nachrichten und Absenderprüfung | Zwischen Content Script und Service-Worker nur `runtime.sendMessage`; der Service-Worker prüft `sender.id` (eigene Erweiterung) und `sender.url` (nur die zwei Hostmuster), akzeptiert nur ein festes Nachrichtenschema, kein `externally_connectable`. |
| S3 | Schlüsselbehandlung | `storage.session` oder Speicher, kein `sync`, kein `local`, nie im Content Script, nie an die Seite, nie in Logs. Das Content Script erhält den Schlüssel nie. |
| S4 | DOM-Injektion | Overlay nur mit `textContent`, kein `innerHTML` mit Fremdtext. Geschlossener Shadow Root. Stile in der Erweiterung, keine Fremdstile. Schutz vor Seitenskripten, die Ereignisse fälschen (`isTrusted` prüfen). |
| S5 | Text der Seite als Eingabe | Der Inhalt des Eingabefelds ist nicht vertrauenswürdig. Die Antwort des Gateways wird strikt validiert und nie als HTML interpretiert. |
| S6 | CSP | Wie in der Tabelle. Kein Remote-Code, kein `eval`. |
| S7 | Updatekanal | Bis zur Freigabe: manuelle Installation aus einem Build des Repositories (entpackt), kein Auto-Update. Spätere Verteilung über Stores oder Firmenrichtlinie ist ein eigener Entscheid (zu verifizieren: Richtlinien und Prüfverfahren der Stores, Signierung). |
| S8 | Store-Richtlinien | Zweckbindung der Berechtigungen, Datenschutzerklärung, keine versteckte Datenübertragung, Angabe zur Datenerhebung (zu verifizieren). |
| S9 | Netzwerk | Nur das konfigurierte Gateway, `credentials: "omit"`, kein Folgen von Weiterleitungen, Zeitlimit, keine Wiederholung ohne Nutzeraktion. |
| S10 | Daten | Kein Speichern von Text, keine Telemetrie, kein Text in Fehlern. Rohtext bleibt im Arbeitsspeicher von Seite und Service-Worker und wird nach der Antwort verworfen (INV-13, INV-17). |
| S11 | Loopback-Risiko | Andere lokale Programme oder Webseiten könnten den lokalen Port ansprechen. Das Gateway verlangt den Bearer-Schlüssel. CORS und Origin-Prüfung des Gateways müssen Anfragen der Erweiterung zulassen und fremde Webseiten nicht (offen, siehe Abhängigkeiten). |
| S12 | Stoppen des Sendens | Beschreibt nur Komfort, kein Sicherheitsversprechen. Die Texte der Erweiterung dürfen nichts Gegenteiliges aussagen. |

#### Risiken

| Nr. | Risiko | Gegenmassnahme |
|---|---|---|
| R1 | Herstellerseiten ändern ihren Aufbau, die Erweiterung bricht | Sichtbare Fehlermeldung, Selektoren an einer Stelle, Mock-Seite als Vertrag, Pflegeaufwand einplanen |
| R2 | Nutzende halten die Erweiterung für eine Kontrolle | Wortlaut «Hilfsmittel, keine Durchsetzung» überall |
| R3 | Nutzungsbedingungen der Hersteller berühren das Lesen von Eingabefeldern | zu verifizieren, rechtliche Prüfung |
| R4 | Schlüssel in Browser gestohlen | Kurzlebiger Schlüssel mit Scope `privacy:preview` und Ablauf, nur Vorschau, Widerruf im Gateway |
| R5 | Erweiterung erzeugt falsches Sicherheitsgefühl bei Fehlern der Erkennung | Hinweis im Overlay: Erkennung ist nicht lückenlos |
| R6 | Wartung der Browserunterschiede | Nur Chromium-basierte Browser im ersten Schritt (zu verifizieren: Firefox und Safari später) |

- **Aufwand:** über L, rund 6 bis 8 h inkl. Tests und Review (**Annahme**, nicht gemessen), ohne laufende Pflege der Selektoren; aufteilen empfohlen (L ist höchstens 6 h, siehe `docs/backlog/release-d1-demo.md`). Vorschlag: D1-14a Optionen, URL-Validierung, Service-Worker und Antwortvalidierung mit Unit-Tests; D1-14b Content Script, Overlay, Mock-Seite und Playwright-Tests.
- **Abhängig:** D1-08 (Vorschau-Endpunkt akzeptiert Gateway-API-Schlüssel mit Scope `privacy:preview`, gemäss Entwurf), D1-09 (Schlüsselverwaltung), D1-10 oder D1-12 zum Erzeugen des Schlüssels. Offen: Zulässige Origin der Erweiterung am Gateway (CORS). **Annahme:** Das Gateway erlaubt Anfragen mit `chrome-extension://`-Origin nur, wenn der Bearer-Schlüssel gültig ist. Falls D1-08 dies nicht vorsieht, ist ein eigener Ticketpunkt nötig, oder der Service-Worker ruft ohne Origin-Bindung auf, weil Hintergrundanfragen der Erweiterung nicht durch CORS blockiert werden, wenn `host_permissions` gesetzt sind (zu verifizieren).
- **Branch:** `feat/d1-14-browser-extension`

## 3. Streichlinie

Reihenfolge, in der bei Verzug gestrichen wird:

1. Firefox und Safari (nicht im ersten Schritt vorgesehen).
2. Optionaler Hostzugriff für weitere Gateway-URLs über `optional_host_permissions`.
3. Playwright-Fälle für beide Eingabefeldarten: ein Eingabefeldtyp genügt.
4. Overlay-Feinschliff (Tastaturbedienung, Fokusführung nur das Nötigste, Barrierefreiheit bleibt Pflicht).
5. Die gesamte Erweiterung. Sie ist ein Hilfsmittel und nicht Teil der Pflichtkriterien von D1. Die Grenze wird dann nur kommuniziert (Option E in ADR-024).

Nicht streichbar, sobald die Erweiterung gebaut wird: Berechtigungsminimum, Schlüsselbehandlung, kein Speichern von Text, sichtbarer Fehler, Absenderprüfung.
