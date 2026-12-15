# Konzept: Umgang mit den offiziellen Desktop- und Mobile-Apps von ChatGPT und Claude

Status: Entwurf, Entscheid des Owners offen · Stand: Dezember 2026 · Bezug: ADR-024 (Entwurf), Ticket D1-14 (`docs/backlog/d1-14-browser-erweiterung.md`), `docs/backlog/release-d1-demo.md` Abschnitt 9 · Rolle: Solution-Architekt, Team Gateway AI

> Dieses Dokument ist keine Rechtsberatung. Alle rechtlichen Aussagen sind Sachstand zur Orientierung und brauchen eine Prüfung durch eine Rechtsperson, bevor sie Grundlage einer Massnahme werden. Aussagen über Produkte Dritter sind nicht geprüft und mit «zu verifizieren» markiert. Annahmen sind mit **Annahme** markiert.

## 1. Zusammenfassung

Die offiziellen Desktop- und Mobile-Apps von ChatGPT und Claude sprechen direkt mit den Servern der Hersteller. Ihr Verkehr läuft nicht über Gateway AI und wird dort weder geprüft noch pseudonymisiert. Gateway AI kann diese Nutzung in D1 weder erkennen noch verhindern. Das ist eine Grenze des Produkts und muss gegenüber dem Auftraggeber und später gegenüber Kunden offen benannt werden.

Empfehlung (Details in Abschnitt 8):

1. Kein TLS-Abfangen (TLS-Inspection) im MVP.
2. Kombination aus Option (c) und Option (b): Desktop-Apps per Geräteverwaltung (MDM) einschränken oder sperren, den Gateway-eigenen Chat anbieten, und die Enterprise-Kontrollen der Hersteller ergänzend nutzen.
3. Die Browser-Erweiterung (D1-14) als Hilfsmittel für die Weboberflächen der Hersteller. Sie ist keine Durchsetzung.
4. Ein TLS-Proxy nur später, als eigens freigegebene Option mit Rechtsprüfung, Bedrohungsmodell und Pilot.
5. In D1 selbst gilt Option (e): nichts bauen, Grenze klar kommunizieren.

## 2. Ausgangslage und Problem

Gateway AI ist ein Gateway: Nutzende senden Text an das Gateway, dieses erkennt vertrauliche Inhalte, transformiert oder sperrt nach Richtlinie und leitet nur geprüften Text an den Anbieter weiter. Die Wirkung hängt davon ab, dass der Verkehr das Gateway passiert.

| Kanal | Passiert das Gateway? | Bemerkung |
|---|---|---|
| Gateway-eigener Chat und API | ja | Zielzustand |
| Weboberfläche der Hersteller im Browser | nein | Hilfsmittel D1-14 möglich, nicht erzwingbar |
| Desktop-App der Hersteller | nein | Gegenstand dieses Konzepts |
| Mobile App der Hersteller | nein | Gegenstand dieses Konzepts; auf privaten Geräten kaum steuerbar |
| Eingebaute KI-Funktionen in Drittprodukten | nein | ausserhalb dieses Konzepts |

Folgen: Mitarbeitende können vertrauliche Inhalte an die Hersteller senden, ohne dass Gateway AI davon weiss. Wer dem Kunden «Schutz bei der KI-Nutzung» verspricht, muss diese Lücke benennen. Das Produkt darf nicht den Eindruck erwecken, alle KI-Nutzung sei erfasst (siehe README, Abschnitt «Ist nicht»).

## 3. Anforderungen an eine Lösung

1. Sicherheitsinvarianten bleiben unberührt: keine Rohtexte in Logs, Audit und Metriken, kein Speichern von Inhalten, fail closed, feste Egress-Ziele.
2. Keine verdeckte Überwachung von Mitarbeitenden. Verhaltenskontrolle ist nicht Zweck (README: «Ein Werkzeug zur Überwachung von Mitarbeitenden» ist ausdrücklich nicht Teil des Produkts).
3. Verhältnismässiger Eingriff, transparent kommuniziert.
4. Aufwand und Betriebsrisiko passen zu einem MVP für Schweizer KMU.

## 4. Optionen

### 4.1 Option (a): TLS-abfangender Forward-Proxy

Beschreibung: Ein Proxy im Netz oder auf dem Gerät entschlüsselt den Verkehr zu den Herstellern. Eine Firmen-Root-CA wird per MDM auf den Geräten als vertrauenswürdig verteilt. Der Proxy leitet erkannte Anfragetexte an die Prüfung des Gateways und lässt nur Geprüftes passieren.

| Aspekt | Einschätzung |
|---|---|
| Vorteile | Deckt in der Theorie alle Clients ab, auch Apps. Keine Verhaltensänderung der Nutzenden nötig, wenn es funktioniert. |
| Certificate Pinning | Apps können Zertifikate festschreiben (Pinning) und den Verkehr dann ablehnen, statt ihn zu entschlüsseln. Ob und wo die Apps pinnen, ist zu verifizieren und kann sich mit jeder Version ändern. |
| Undokumentierte, wechselnde Protokolle | Die App-Schnittstellen sind nicht für Dritte dokumentiert und ändern sich ohne Vorwarnung. Ein Parser für Anfragetexte bricht dann still oder verlangt laufende Pflege. |
| Streaming und WebSockets | Antworten kommen als Datenstrom. Der Gateway-Grundsatz «Antwort vollständig puffern und prüfen» (D1: `stream:false`) passt nicht dazu. Prüfen im Strom ist ein eigenes, ungelöstes Thema (nach MVP). |
| Zentraler Abfangpunkt als Sicherheitsrisiko | Wer die Firmen-Root-CA und den Proxy kontrolliert, kann den gesamten Verkehr der Geräte mitlesen: Zugangsdaten, Gesundheits- und Bankportale. Ein einziger Kompromiss wiegt schwer. Das widerspricht dem Grundsatz, dass das Gateway Rohtexte nicht hält. |
| Performance | Zusätzliche Latenz, Last durch Entschlüsselung, Ausfallpunkt. Fail closed bedeutet: Proxy-Ausfall legt die KI-Nutzung lahm. |
| Recht und Mitarbeitendenvertretung | Entschlüsselung privater und beruflicher Kommunikation ist ein erheblicher Eingriff (Abschnitt 6). Erfordert Information, Verhältnismässigkeitsprüfung und je nach Land Mitwirkung. |
| Aufwand | hoch: Proxy, CA-Verwaltung, MDM-Rollout, Ausnahmelisten, Parser-Pflege, Betriebs- und Notfallkonzept. **Annahme:** mehrere Personenmonate, nicht gemessen. |
| Risiko | hoch (Sicherheit, Recht, Betrieb, Vertrauen der Belegschaft) |

### 4.2 Option (b): Enterprise-Kontrollen der Hersteller (ergänzend)

Beschreibung: Business- oder Enterprise-Tarife der Hersteller bieten typischerweise zentrale Verwaltung. Das Gateway ersetzt sie nicht, sie ergänzen es. Alle konkreten Funktionen unten sind **zu verifizieren**, weil sie sich je Hersteller, Tarif und Zeitpunkt unterscheiden.

| Kontrolle (generisch) | Nutzen | Stand |
|---|---|---|
| Single Sign-on (SSO) und erzwungene Firmenkonten | Firmenkonten statt privater Konten, zentrale Sperre bei Austritt | zu verifizieren |
| Domain-Verifizierung und Verwaltung der Konten der eigenen Domain | Private Konten mit Firmen-E-Mail erkennen und überführen | zu verifizieren |
| Aufbewahrung und Löschung (Retention) | Kürzere oder keine Aufbewahrung von Gesprächen | zu verifizieren |
| Vertragliche Zusicherungen (kein Training mit Kundendaten, Auftragsbearbeitung) | Datenschutzrechtliche Grundlage | zu verifizieren, rechtliche Prüfung erforderlich |
| Admin-Einstellungen (Funktionen, Konnektoren, Datei-Uploads abschalten) | Verkleinert die Angriffsfläche | zu verifizieren |
| Audit- oder Compliance-Schnittstellen | Nachvollziehbarkeit auf Herstellerseite | zu verifizieren |

Vorteile: Wenig Eigenaufwand, vom Hersteller gepflegt, vertraglich verankerbar. Nachteile: Kostet Lizenzen (siehe internes Dokument, nicht im Repo), wirkt nicht auf den Inhalt vor dem Versand, bindet an Herstellerfunktionen, die sich ändern. Die Daten gehen weiterhin ungeprüft zum Hersteller. Risiko: mittel; Fehleinschätzung, man sei «damit geschützt».

### 4.3 Option (c): Desktop-Apps einschränken oder sperren, eigene Oberfläche anbieten

Beschreibung: Per MDM oder Netzwerkrichtlinie wird die Installation der Desktop-Apps untersagt oder die Nutzung auf freigegebene Firmenkonten eingeschränkt. Als Ersatz stehen der Gateway-eigene Chat und die Browser-Erweiterung (D1-14) bereit.

| Aspekt | Einschätzung |
|---|---|
| Vorteile | Kein Abfangen von Verschlüsselung. Wirkt auf verwaltete Geräte, ist verständlich und gut kommunizierbar. Kleiner Eingriff in die Privatsphäre. |
| Nachteile | Nur auf verwalteten Geräten wirksam. Private Geräte, Mobilgeräte und Mobilfunk bleiben offen. Netzwerksperren auf Domain-Ebene treffen auch die Weboberfläche der Hersteller und sind mit Ausweichen (privates Netz) umgehbar. Nutzen müssen den Ersatz akzeptieren, sonst entsteht Schatten-IT. |
| Aufwand | niedrig bis mittel. Voraussetzung ist ein vorhandenes MDM beim Kunden (**Annahme:** bei vielen KMU nicht vorhanden). |
| Risiko | niedrig bis mittel (Akzeptanz, Umgehung) |

### 4.4 Option (d): Endpunkt-DLP-Agenten von Drittanbietern

Beschreibung: Agenten auf dem Gerät erfassen Eingaben oder Zwischenablage. Ausserhalb des Umfangs von Gateway AI. Der Kunde kann solche Produkte selbst einsetzen. Gateway AI baut und empfiehlt sie nicht und hat kein Urteil über Wirksamkeit und Rechtslage. Sie sind ein tiefer Eingriff in die Persönlichkeit und fallen in dieselbe rechtliche Prüfung wie Option (a). Aufwand für uns: keiner. Risiko: Abgrenzung (Kunden könnten glauben, wir lieferten dies mit).

### 4.5 Option (e): In D1 nichts tun, Grenze klar kommunizieren

Beschreibung: Keine technische Massnahme. In Demo, Dokumentation und Kundengesprächen steht ausdrücklich, dass die offiziellen Apps nicht abgedeckt sind. Aufwand: nur Text. Vorteil: ehrlich, kein neues Risiko. Nachteil: keine Wirkung auf die Lücke. Risiko: niedrig technisch, aber Reputations- und Erwartungsrisiko, wenn die Grenze untergeht.

## 5. Vergleich

| Kriterium | (a) TLS-Proxy | (b) Herstellerkontrollen | (c) Sperren und Ersatz | (d) Endpunkt-DLP | (e) Nichts, kommunizieren |
|---|---|---|---|---|---|
| Wirkt auf Desktop-Apps | theoretisch ja | indirekt | ja, nur verwaltete Geräte | ja | nein |
| Wirkt auf Mobile Apps | nur im Firmennetz | indirekt | kaum | je nach Produkt | nein |
| Prüft Inhalt vor Versand | ja, fragil | nein | über Ersatz ja | produktabhängig | nein |
| Eingriff in Privatsphäre | sehr hoch | gering | gering bis mittel | hoch | keiner |
| Neues Sicherheitsrisiko | hoch (zentraler Abfangpunkt) | gering | gering | mittel | keines |
| Rechtsaufwand | hoch | mittel | mittel | hoch | niedrig |
| Eigenaufwand | hoch | niedrig | niedrig bis mittel | keiner (ausserhalb) | niedrig |
| Pflegeaufwand durch App-Änderungen | hoch | mittel | niedrig | beim Drittanbieter | keiner |
| Für MVP geeignet | nein | ja (ergänzend) | ja | nicht im Umfang | ja (D1) |

## 6. Rechtlicher Rahmen (Orientierung, rechtliche Prüfung erforderlich)

Dies ist Sachstand zur Vorbereitung, keine Rechtsberatung. Eine Rechtsperson prüft, bevor eine Massnahme eingeführt wird.

| Norm | Kern (verkürzt) | Folge für die Optionen |
|---|---|---|
| Schweizer Datenschutzgesetz (nDSG): Transparenz, Verhältnismässigkeit, Zweckbindung | Bearbeitung nach Treu und Glauben, erkennbar, auf das Nötige beschränkt, nur für den angegebenen Zweck | Mitarbeitende müssen wissen, was geprüft wird und wozu. Abfangen von allem ist selten verhältnismässig, wenn eine mildere Massnahme das Ziel erreicht. Zweck «Schutz vertraulicher Daten» darf nicht still zur Leistungskontrolle werden. |
| Art. 328b OR | Arbeitgeber dürfen Daten über Arbeitnehmende nur bearbeiten, soweit sie deren Eignung für das Arbeitsverhältnis betreffen oder zur Durchführung des Arbeitsvertrags nötig sind | Zeigt, dass Inhaltsprüfung von Mitarbeitendenkommunikation eng begrenzt sein muss. Option (a) und (d) sind hier besonders heikel. |
| ArGV 3 Art. 26 | Überwachungs- und Kontrollsysteme, die das Verhalten der Arbeitnehmenden am Arbeitsplatz überwachen sollen, sind unzulässig. Systeme für andere Zwecke sind nur zulässig, wenn sie Gesundheit und Bewegungsfreiheit nicht beeinträchtigen und verhältnismässig und entsprechend gestaltet sind | Das System muss auf Datenschutz ausgerichtet sein, nicht auf Verhaltenskontrolle. Keine Personenauswertung, keine Rohtexte. Gestaltungsfragen (Aggregation, Zugriffsrechte, Löschfristen) gehören in die Prüfung. |
| Information und Mitwirkung | Die Belegschaft ist vor Einführung zu informieren. Eine Mitarbeitendenvertretung ist nach dem Mitwirkungsgesetz bei Fragen des Gesundheitsschutzes anzuhören (Details prüfen) | Vor jeder Einführung: Information, Reglement zur KI-Nutzung, Anhörung der Vertretung, falls vorhanden. |
| Kunden im EU-Raum: DSGVO und betriebliche Mitbestimmung | Rechtsgrundlage, Informationspflichten, Datenschutz-Folgenabschätzung bei hohem Risiko. In einzelnen Ländern Mitbestimmung des Betriebsrats bei technischen Kontrolleinrichtungen (Landesrecht, zu verifizieren) | Für EU-Kunden gesonderte Prüfung. Option (a) wird dort voraussichtlich mitbestimmungspflichtig. |

Anmerkung zu Option (a): Die Entschlüsselung des gesamten Herstellerverkehrs trifft auch private Inhalte, die Mitarbeitende am Gerät eingeben. Das macht Ausnahmen (Bank, Gesundheit, Privatkonten) und eine klare Regel zum Privatgebrauch nötig. **Annahme:** Ohne Rechtsprüfung und Information der Belegschaft ist Option (a) nicht einführbar.

## 7. Risiken der Empfehlung

| Nr. | Risiko | Gegenmassnahme |
|---|---|---|
| R1 | Mitarbeitende nutzen weiter private Apps auf privaten Geräten | Klare Richtlinie, Schulung, Ersatz anbieten, Restrisiko offen ausweisen |
| R2 | Kunden verstehen die Browser-Erweiterung als Kontrolle | Wortlaut «Hilfsmittel, keine Durchsetzung» in Produkt, Store-Beschreibung und Unterlagen |
| R3 | Herstellerfunktionen (b) ändern sich oder sind anders als angenommen | Alle Angaben «zu verifizieren», Prüfung vor jeder Kundenzusage |
| R4 | MDM beim Kunden fehlt | Option (c) entfällt dort, nur (b) und (e) bleiben, Grenze benennen |
| R5 | Sperre trifft legitime Nutzung und erzeugt Schatten-IT | Ersatz zuerst bereitstellen, Ausnahmen regeln |

## 8. Empfehlung und Entscheidungstabelle

Empfehlung: Kein TLS-Abfangen im MVP. Umsetzung von (c) plus (b), die Browser-Erweiterung D1-14 als Hilfsmittel. Ein TLS-Proxy (a) frühestens als eigener, vom Owner freigegebener Schritt mit Rechtsprüfung, Bedrohungsmodell und Pilot. In D1 gilt (e).

| Option | Empfehlung MVP | Begründung | Voraussetzung für eine spätere Neubeurteilung |
|---|---|---|---|
| (a) TLS-Proxy | nein | Sicherheitsrisiko des Abfangpunkts, Pinning und Protokolle ungewiss, hoher Rechts- und Betriebsaufwand | Rechtsprüfung, Bedrohungsmodell, Pilot mit einem Kunden mit MDM und Mitwirkung der Vertretung |
| (b) Herstellerkontrollen | ja, ergänzend | Geringer Aufwand, vertraglich verankerbar | Prüfung der tatsächlichen Funktionen (zu verifizieren) |
| (c) Sperren und Ersatz | ja, wo MDM vorhanden | Kleiner Eingriff, klar kommunizierbar | Eigener Chat und Erweiterung benutzbar |
| (d) Endpunkt-DLP | ausserhalb des Umfangs | Anderes Produktfeld | Nur auf Kundenwunsch, als Partnerthema |
| (e) Nichts, Grenze nennen | ja für D1 | Ehrlich, ohne neues Risiko | – |

Für die Demo gilt die Formulierung: «Gateway AI schützt Anfragen, die über das Gateway laufen. Die offiziellen Apps der Hersteller laufen daran vorbei. Dafür gibt es organisatorische Massnahmen und ein Hilfsmittel, aber keine technische Durchsetzung.»

## 9. Offene Fragen an den Owner

| Nr. | Frage | Empfehlung |
|---|---|---|
| 1 | Wird ADR-024 so angenommen (kein TLS-Abfangen im MVP)? | ja |
| 2 | Soll D1-14 als Hilfsmittel gebaut werden, und wenn ja in D1 oder nach der Demo? | nach der Demo, ausser Zeit bleibt (siehe Streichlinie in D1-14) |
| 3 | Wie verbindlich ist die Aussage «keine Durchsetzung» in Kundenunterlagen zu verankern? | ausdrücklich, auf der ersten Seite |
| 4 | Wer prüft rechtlich (Rechtsperson, Zeitpunkt, Budget)? | vor Pilot, nicht erst danach |
| 5 | Soll ein TLS-Proxy als spätere Option offen gehalten werden? | ja, nur mit eigenem Freigabeschritt |
| 6 | Gibt es Pilotkunden mit MDM und Mitarbeitendenvertretung? | zu klären |
| 7 | Welche Herstellerkontrollen (b) sind für den Pilotkunden vertraglich verfügbar? | zu verifizieren |
| 8 | Wie wird mit Mobile Apps und privaten Geräten umgegangen (nur Richtlinie)? | nur Richtlinie, Restrisiko ausweisen |

## 10. Quellen

Keine externen Quellen geprüft. Alle Aussagen zu Funktionen der Hersteller sind UNVERIFIZIERT (Modellwissen) und zu verifizieren. Rechtliche Normen sind nach Titel genannt und von einer Rechtsperson gegen den aktuellen Gesetzestext zu prüfen.
