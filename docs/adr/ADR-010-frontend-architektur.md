# ADR-010: Frontend-Architektur: Einzelseiten-Anwendung mit Sitzung im Gateway

Status: Angenommen (Team), Phasentor 1 vom Owner am 15.12.2026 bestätigt · Stand: 15.12.2026 · Bezug: Master v0.2 §02 «Stack-Vorschlag», §07 «UX Acceptance»; Team Charter §5 H5, §12, §13; `docs/ux/ux-konzept.md` §6.1; `docs/architecture/architekturvalidierung.md` §11 (Kandidat 009); `docs/konzeption/phasentor-1-kriterien.md` G1-05

## Status

| Feld | Wert |
|---|---|
| Status | **Angenommen (Team)**; Phasentor 1 vom Owner am 15.12.2026 bestätigt |
| Datum des Entscheids | 15.12.2026 |
| Ticket | ARCH-01; Umsetzung D1-01, D1-11, D1-12 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (ein Prozess), ADR-002 (OIDC ab R1), ADR-023 (Demo-Anmeldung) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Frontend-Architekt |
| Beteiligte Fachrollen | Security Engineer, UX/Designsystem |
| Annahme durch | Chefarchitekt/PO |

## Kontext

Die Spezifikation schlägt React/TypeScript vor und nennt Next.js als Option. Die Oberfläche hält Rohtext nur im Arbeitsspeicher des Browsers, rendert nie HTML aus Antworten, lädt keine externen Skripte, Schriften oder Analysen und braucht CSP, CSRF-Schutz und sichere Cookies (§07). D1 läuft als ein Prozess (ADR-001, Charter §13).

## Entscheidungstreiber

1. Kleine Angriffsfläche: wenige Abhängigkeiten, kein Server-Rendering mit eigenem Laufzeitprozess.
2. Strikte CSP (`default-src 'self'`) ohne Inline-Skripte.
3. Eine Sitzung, die serverseitig im Gateway geprüft wird; kein Token im Browser-Speicher.
4. Lieferkette: 2026 gab es kompromittierte Releases im React-Umfeld (`docs/architecture/tech-stack-und-lizenzen.md`).

## Optionen

### Option A: Vite + React + TypeScript als Einzelseiten-Anwendung, vom Gateway ausgeliefert (gewählt)

Statischer Build, vom FastAPI-Prozess unter `/` ausgeliefert. Die API liegt im selben Ursprung. Die Sitzung ist ein `HttpOnly`-Cookie des Gateways, der CSRF-Token wird pro Sitzung ausgegeben.

### Option B: Next.js mit eigenem Node-Prozess als Backend-for-Frontend

Zweiter Laufzeitprozess, grössere Abhängigkeitsmenge, Server-Komponenten, die Rohtext verarbeiten könnten. Für D1 und MVP ohne Mehrwert.

### Option C: Serverseitig gerenderte Vorlagen ohne Build

Kleinste Lieferkette, aber schwächer bei zustandsreichen Ansichten (Vorschau, Richtlinieneditor) und Barrierefreiheit der Interaktionen.

## Trade-offs

| Kriterium | A | B | C |
|---|---|---|---|
| Ein Prozess (D1) | ja | nein | ja |
| Strikte CSP ohne Inline-Skripte | ja | aufwendig | ja |
| Abhängigkeiten | wenige | viele | sehr wenige |
| Interaktive Ansichten | gut | gut | mittel |

## Entscheid

Option A.

1. Abhängigkeiten zur Laufzeit nur `react` und `react-dom`. Build: `vite`, `@vitejs/plugin-react`, `typescript`. Tests: `vitest`, `@testing-library/react`, `jsdom`, Playwright für E2E. Kein Router-Paket: ein kleiner eigener Router auf Basis der History-API. Kein CSS-Framework: CSS mit den Tokens aus `docs/ux/designsystem/tokens-und-kontrastnachweis.md`.
2. Versionen exakt gepinnt, Lockfile eingecheckt, `npm ci` in CI; neue Pakete nur nach Review (Lieferkette).
3. Ausgelieferte Header: `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`, `Cache-Control: no-store` für API-Antworten, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.
4. Anmeldung: `POST /api/v1/auth/login` setzt das Sitzungs-Cookie und liefert den CSRF-Token im Antwortkörper; `GET /api/v1/me` liefert ihn erneut nach einem Neuladen; `POST /api/v1/auth/logout` beendet die Sitzung. Jede Mutation und jede Anfrage mit Rohtext sendet `X-CSRF-Token`.
5. Chatverlauf und Eingaben nur im React-Zustand; kein `localStorage`, `sessionStorage` oder IndexedDB für Inhalte. Antworten werden als Text dargestellt, nie als HTML.
6. Texte der Oberfläche liegen zentral in `apps/web/src/texts/de.ts` nach `docs/ux/texte/schreibregeln.md`; Englisch folgt in R1.

## Validierung

1. E2E-Test: kein Eintrag in Web Storage oder IndexedDB nach einem Chat (CL-07).
2. Header-Test auf CSP und `no-store`.
3. Komponententest: Antwort mit `<script>` erscheint als Text.

## Konsequenzen

1. Ab R1 ersetzt OIDC die Demo-Anmeldung; der Sitzungsmechanismus im Gateway bleibt.
2. Eine englische Oberfläche braucht eine zweite Textdatei, keine Architekturänderung.

## Quellen

Master v0.2 §02, §07; `docs/ux/ux-konzept.md`; `docs/architecture/tech-stack-und-lizenzen.md`.

## Offene Punkte und Entscheidungen für den Auftraggeber

Keine.

## Auswirkungen auf das Backlog

- D1-01 legt `apps/web` mit Vite an und baut die Oberfläche im Dockerfile.
- D1-10 liefert die Anmelderouten, D1-11 und D1-12 die Ansichten.
