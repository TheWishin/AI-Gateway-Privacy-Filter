# Gateway AI 0.1.0-beta.1 (Beta)

Die Beta ist zum Testen mit erfundenen Daten gedacht, nicht für den produktiven Einsatz.

Gateway AI prüft Anfragen, die über Gateway AI laufen, bevor sie an einen KI-Anbieter gehen: Erkannte Angaben werden nach Regeln ersetzt oder geschwärzt, bestimmte Inhalte sperren die Anfrage. Die eigenen Apps und Webseiten der KI-Anbieter sind nicht abgedeckt. Die Erkennung ist nicht vollständig: Pseudonymisierte Texte können weiterhin personenbezogen sein.

## Starten

- macOS und Linux: im Terminal in diesem Ordner `sh starten.sh`
- Windows: Doppelklick auf `starten.cmd`

Sie brauchen nur das Programm [uv](https://docs.astral.sh/uv/getting-started/installation/). Beim ersten Start lädt uv Python und die nötigen Pakete aus dem Internet.

## Weiterlesen

- `LIESMICH.txt`: das Wichtigste in Kürze
- `TESTANLEITUNG.md`: die ganze Anleitung mit Beispielen, Problemen und Lösungen und den bekannten Grenzen

## Rückmeldung und Sicherheit

- Rückmeldungen: https://github.com/TheWishin/AI-Gateway-Privacy-Filter/issues/new?template=beta-rueckmeldung.yml
- Sicherheitsprobleme bitte nicht im Formular melden, sondern wie in https://github.com/TheWishin/AI-Gateway-Privacy-Filter/blob/main/SECURITY.md beschrieben.

Alle Rechte an Gateway AI vorbehalten. Sie dürfen diese Beta herunterladen und auf Ihren eigenen Rechnern mit erfundenen Daten testen. Weitere Rechte, zum Beispiel zur Weitergabe oder zum produktiven Einsatz, erteilt sie nicht.

Die Konsole enthält React, React DOM und Scheduler unter der MIT-Lizenz. Copyright-Vermerke und Lizenztexte stehen in `apps/web/dist/THIRD_PARTY_NOTICES.md`.
