# Kapazitäts- und Dimensionierungsleitfaden

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §08 «Initiale technische Ziele», §08 «Local AI Deployment», §03 «Lokaler KI-Classifier», §06 «Fehlervertrag», §10 T11/T16/T18

Kein produktiver Betrieb ohne Freigabe. Dieser Leitfaden bereitet die Dimensionierung von Pilot und Ausbau vor; er ist kein Kapazitätsnachweis. Er enthält keine Kosten und keine Hardwarepreise (siehe internes Dokument, nicht im Repo). Alle Beispielwerte sind synthetisch.

Grundlage: `docs/architecture/skalierbarkeit-und-kapazitaet.md` (im Folgenden «SCL») und `docs/architecture/lokale-ki-architektur.md` («LAI»). Abgrenzung: Topologie und Varianten in `bereitstellungsvarianten.md`, Container-Grenzwerte in `compose.reference.yaml`.

## 1. Kennzeichnung der Zahlen

| Kennzeichen | Bedeutung | Regel |
|---|---|---|
| **G** | gemessen (Quelle) | Nur Werte, die SCL oder LAI als eigene Messung ausweisen. Es gibt **keine** Inferenzmessung auf Referenzhardware; die Spike-Umgebung ist ein CPU-Container ohne GPU (`spikes/local-ai/SETUP.md`). |
| **A** | Annahme | Alles andere, auch Werte aus Drittquellen (zum Beispiel publizierte Tokens/s) und jede Rechnung, in die eine Annahme eingeht. |

Gemessene Eingaben, die dieser Leitfaden verwendet: Tokens je KiB 190–334 je nach Sprache und Korpus (G, SCL [S13] und LAI [Q20], Qwen3-Tokenizer); Ausgabetokens 13 je Hülle und 16.4 je Entität (G, SCL [S13]); CPU des Privacy-Kerns 0.5 ms bei 2 KiB, 2.0 ms bei 8 KiB (G, SCL [S14], virtuelle CPU, keine Referenzhardware). Die Planungswerte darüber (300 Tokens je KiB, 17 und 19 Ausgabetokens) sind bewusst konservativ und deshalb **A**.

Geltungsbereich Demo D1 (Charter Abschnitt 13): ein Prozess, Ollama mit Default-Parallelität, kein Lasttest. Messungen im Demo sind kein Kapazitätsnachweis und fliessen nicht in diesen Leitfaden ein.

## 2. Eingangsgrössen

| ID | Symbol | Bedeutung | Startwert | Kennz. | Herkunft |
|---|---|---|---|---|---|
| E-01 | M | Mitarbeitende im Einzugsbereich | je Referenzgrösse | A | Discovery (§01) |
| E-02 | a | Anteil aktiver Nutzender je Arbeitstag | 0.40 (hoch 0.60) | A | SCL ANN-02 |
| E-03 | r | Anfragen je aktive Person und Tag | 12 (hoch 20) | A | SCL ANN-03 |
| E-04 | f_api | Zuschlag API-Verkehr von Servicekonten | 1.3 | A | SCL ANN-04 |
| E-05 | p_h | Anteil der Spitzenstunde am Tag | 0.15 | A | SCL ANN-05 |
| E-06 | k_s | Spitzenfaktor innerhalb der Spitzenstunde (Minutenspitzen) | 2.0 | A | neu in diesem Leitfaden |
| E-07 | B, Mix | Textlänge inklusive Verlauf: 0.5 / 2 / 8 KiB mit 40 / 35 / 25 % | siehe Spalte | A | SCL 3.3, Klassen M bis XL konservativ als 8 KiB gerechnet |
| E-08 | B_out, ρ_out | Antwortgrösse, Entitäten je KiB der Antwort | 2 KiB, 2 | A | SCL ANN-20 |
| E-09 | τ | Tokens je KiB | 300 | A (gestützt auf G 190–334) | SCL ANN-07 |
| E-10 | P_sys | Systemprompt und Schema je Aufruf | 500 Tokens | A | SCL ANN-08 |
| E-11 | O_0, o_e | Ausgabetokens je Hülle, je Entität | 17, 19 | A (gestützt auf G 13, 16.4) | SCL ANN-09 |
| E-12 | ρ_in | eindeutige Entitäten je KiB Eingabe | 5 | A | SCL ANN-10 |
| E-13 | C, ü | Chunk-Kern, Überlappung | 4 KiB, 0.25 KiB | A | SCL ANN-11 |
| E-14 | v_pp, v_gen | Klassifizierer-Durchsatz je Strom (Eingabe, Ausgabe) | 4'050 und 115 Tokens/s | A (Drittquelle, Qwen3 8B Q4_K auf RTX 3090) | SCL [S1] |
| E-15 | g | Geschwindigkeit der Ziel-GPU relativ zur Referenz | 1.0 | A | SCL ANN-17 |
| E-16 | c, α | Parallel-Slots je GPU, Batching-Verlust je Slot | 8, 0.15 | A | SCL ANN-14/15 |
| E-17 | U_max | höchste geplante GPU-Auslastung in der Spitze | 0.6 | A | SCL ANN-16 |
| E-18 | T_wait | höchste Wartezeit in der Klassifizierer-Warteschlange (P1) | 2 s | A | SCL 6.2 |
| E-19 | T_limit | Gesamtfrist der Klassifikation je Anfrage (inkl. Warten) | 10 s | A | LAI «Zeitbudget» |
| E-20 | cpu_req, T_open | Gateway-CPU je Anfrage, Dauer einer offenen Anfrage | 22 ms, 17 s | A (Kernanteil 0.5–2 ms G) | SCL 4.1 |
| E-21 | tx_req, tx_dur | DB-Transaktionen je Anfrage, Dauer je Transaktion | 8, 5 ms | A | SCL ANN-21, 4.3 |
| E-22 | ctr_ops | Zähleroperationen je Anfrage | 5 | A | SCL 4.4 |
| E-23 | rows, days | Audit-Zeilen je Anfrage, Retention in Arbeitstagen (90 Kalendertage) | 3, 64 | A | §05, SCL 4.3 |

## 3. Rechenverfahren

### 3.1 Formeln

| Nr. | Grösse | Formel |
|---|---|---|
| F-01 | Anfragen je Tag | R_day = M · a · r · f_api |
| F-02 | Anfragen pro Stunde (Spitzenstunde) | R_h = R_day · p_h |
| F-03 | Bemessungsrate | λ = R_h / 3600 · k_s (Anfragen/s) |
| F-04 | Chunks und wirksame Länge | n = ⌈B / C⌉; B_eff = B + (n − 1) · ü |
| F-05 | GPU-Sekunden je Prüfung, ein Strom | S_1(B, ρ) = ((n · P_sys + τ · B_eff) / v_pp + (n · O_0 + o_e · ρ · B_eff) / v_gen) / g |
| F-06 | GPU-Arbeit je Anfrage | W_req = Σ Anteil · S_1(B, ρ_in) + S_1(B_out, ρ_out) |
| F-07 | Batching-Effizienz | η = c / (1 + α · (c − 1)) |
| F-08 | Klassifizierer-Durchsatz je GPU | X_GPU = η / W_req (Anfragen/s) |
| F-09 | Anzahl GPUs | N_GPU = max(1, ⌈λ · W_req / (η · U_max)⌉), plus 1 bei N+1 |
| F-10 | Auslastung | U = λ · W_req / (η · N_GPU); seriell: U_ser = λ · W_req |
| F-11 | Höchstzahl Mitarbeitende je GPU | M_max = U_max · η · 3600 / (W_req · a · r · f_api · p_h · k_s) |
| F-12 | Warteschlangenlänge (in GPU-Sekunden, nicht in Stück) | Q_max = T_wait · η · N_GPU |
| F-13 | Zeitlimit-Prüfung unter Volllast | S_1 / n_par · (1 + α · (c − 1)) + T_wait ≤ T_limit (n_par = parallel gerechnete Chunks) |
| F-14 | 10 parallele 2-KiB-Anfragen | T_10 = S_1(2 KiB) · (1 + 9α) + 0.3 s ≤ 5 s, also α ≤ ((5 − 0.3) / S_1 − 1) / 9 |
| F-15 | VRAM des Klassifizierers | Gewichte + c · Kontext · 147'456 Bytes je Token + Puffer |
| F-16 | Gateway | offene Anfragen L = λ · T_open; CPU-Kerne = λ · cpu_req / 0.6 |
| F-17 | DB-Verbindungen, Mittelwert | λ · tx_req · tx_dur (Poolgrösse folgt aus der Prozesszahl, nicht aus der Last) |
| F-18 | Zählerdienst | λ · ctr_ops (Operationen/s) |
| F-19 | Audit-Speicher | R_day · rows · days · 0.5 KiB · 2 (Faktor 2 für Indizes) |

F-15: Die KV-Grösse je Token stammt aus `config.json` von Qwen3-8B (36 Layer, 8 KV-Köpfe, Kopfdimension 128, f16; SCL [S11]); Gewichte 8B Q4_K_M 4.7 GiB laut LAI [Q5]. Beides ist Rechnung, keine Messung (A). Der Puffer von 1.5 GiB ist A und durch HYP-LAI-07 zu ersetzen.

### 3.2 Durchgerechnetes Beispiel: mittlerer Kunde (250 Mitarbeitende, hohes Band)

| Schritt | Rechnung | Ergebnis |
|---|---|---|
| F-01 | 250 · 0.60 · 20 · 1.3 | 3'900 Anfragen/Tag |
| F-02 | 3'900 · 0.15 | 585 Anfragen/h |
| F-03 | 585 / 3600 · 2.0 | λ = 0.325 /s |
| F-05, 0.5 KiB | (650 / 4'050 + 64.5 / 115) | 0.72 s |
| F-05, 2 KiB | (1'100 / 4'050 + 207 / 115) | 2.07 s |
| F-05, 8 KiB | n = 2, B_eff = 8.25: (3'475 / 4'050 + 817.75 / 115) | 7.97 s |
| F-05, Antwort | (1'100 / 4'050 + 93 / 115) | 1.08 s |
| F-06 | 0.40 · 0.72 + 0.35 · 2.07 + 0.25 · 7.97 + 1.08 | W_req = 4.09 GPU-s |
| F-07 | 8 / (1 + 0.15 · 7) | η = 3.90 |
| F-09/F-10 | ⌈0.325 · 4.09 / (3.90 · 0.6)⌉ | 1 GPU, U = 0.34 |
| F-10 seriell | 0.325 · 4.09 | U_ser = 1.33: **seriell nicht betreibbar** |
| F-11 | 0.6 · 3.90 · 3600 / (4.09 · 0.6 · 20 · 1.3 · 0.15 · 2) | M_max = 441 je GPU |
| F-12 | 2 · 3.90 · 1 | Q_max = 7.8 GPU-s (rund 4 Prüfungen à 2 KiB) |
| F-13, 2 KiB | 2.07 · 2.05 + 2 | 6.25 s ≤ 10 s |
| F-13, 8 KiB | 7.97 / 2 · 2.05 + 2 | 10.17 s > 10 s: unter Volllast abweisen (Regel Ü-03) |
| F-16 | 0.325 · 17; 0.325 · 0.022 / 0.6 | 5.5 offene Anfragen; 0.012 Kerne |
| F-17/F-18 | 0.325 · 8 · 0.005; 0.325 · 5 | 0.013 Verbindungen; 1.6 Operationen/s |
| F-19 | 3'900 · 3 · 64 · 0.5 KiB · 2 | 0.71 GiB Audit nach 90 Tagen |

Alle Ergebnisse sind **A**, weil jede Rechnung Annahmen enthält. Lesart: Die GPU ist der einzige Dienst, dessen Bedarf in der Grössenordnung seiner Grenze liegt; Gateway, Datenbank und Zähler bleiben um Grössenordnungen darunter (deckt sich mit SCL Abschnitt 4).

### 3.3 Nachrechnung mit python3 (nur Standardbibliothek)

Wegwerf-Rechnung, kein Produktcode. Ausgeführt am 15.12.2026 mit `python3 -I` (Python 3.13) in einem temporären Arbeitsverzeichnis ausserhalb des Repositorys; wer nachrechnet, kopiert den Block in eine Datei `sizing.py`.

```python
import math
# Parameters (A = Annahme, M = gemessen); see section 2 of the guide
P = dict(tau=300, P_sys=500, O_0=17, o_e=19, rho_in=5, rho_out=2, B_out=2.0,
         C=4.0, ov=0.25, v_pp=4050, v_gen=115, g=1.0, alpha=0.15, c=8,
         U_max=0.6, k_s=2.0, p_h=0.15, T_wait=2.0, cpu_req=0.022, T_open=17.0,
         tx_req=8, tx_dur=0.005, ctr_ops=5, rows=3, days=64)
MIX = [(0.5, 0.40), (2.0, 0.35), (8.0, 0.25)]  # (KiB, share); limit 8 KiB (A)

def s1(B, rho):
    n = math.ceil(B / P["C"]); Be = B + (n - 1) * P["ov"]
    pin = n * P["P_sys"] + P["tau"] * Be
    out = n * P["O_0"] + P["o_e"] * rho * Be
    return (pin / P["v_pp"] + out / P["v_gen"]) / P["g"]

def size(name, users, a, r, f_api):
    eta = P["c"] / (1 + P["alpha"] * (P["c"] - 1))
    r_day = users * a * r * f_api
    r_h = r_day * P["p_h"]
    lam = r_h / 3600 * P["k_s"]
    w_req = sum(sh * s1(B, P["rho_in"]) for B, sh in MIX) + s1(P["B_out"], P["rho_out"])
    n_gpu = max(1, math.ceil(lam * w_req / (eta * P["U_max"])))
    util = lam * w_req / (eta * n_gpu)
    q_gpus = P["T_wait"] * eta * n_gpu
    w2 = s1(2.0, P["rho_in"])
    per_user = a * r * f_api * P["p_h"] * P["k_s"] / 3600  # 1/s per employee
    users_max = P["U_max"] * eta / (w_req * per_user)
    print(f"{name}: R_day={r_day:.0f} R_h={r_h:.0f} lambda={lam:.4f}/s W_req={w_req:.2f}s "
          f"eta={eta:.2f} N_GPU={n_gpu} U={util:.3f} Q_max={q_gpus:.1f}GPU-s "
          f"(~{q_gpus / w2:.0f} x 2KiB) open={lam * P['T_open']:.2f} "
          f"cpu_cores={lam * P['cpu_req'] / 0.6:.3f} db_conn={lam * P['tx_req'] * P['tx_dur']:.4f} "
          f"ctr_ops={lam * P['ctr_ops']:.2f}/s U_serial={lam * w_req:.2f} users_max_per_gpu={users_max:.0f} "
          f"audit_gib={r_day * P['rows'] * P['days'] * 0.5 * 2 / 2**20:.2f}")

s = s1(2.0, 5)
print(f"S1(2KiB,10 ent)={s:.2f}s  T(10 parallel, c=10)={s * (1 + 9 * P['alpha']) + 0.3:.2f}s  "
      f"alpha_max={((5 - 0.3) / s - 1) / 9:.3f}")
full = 1 + P["alpha"] * (P["c"] - 1)  # slowdown with all c slots busy
print(f"deadline check full load: 2KiB {s * full + P['T_wait']:.2f}s, "
      f"8KiB on 2 chunks {s1(8.0, 5) / 2 * full + P['T_wait']:.2f}s (limit 10 s)")
kv = 36 * 8 * 128 * 2 * 2  # layers*kv_heads*head_dim*(K,V)*f16 bytes
for slots in (4, 8, 16):
    print(f"VRAM 8B Q4_K_M {slots}x4096: {4.7 + slots * 4096 * kv / 2**30:.1f} GiB (+1.5 GiB buffer A)")
size("pilot-small", 150, 0.40, 12, 1.3)
size("customer-medium", 250, 0.60, 20, 1.3)
size("onprem-1gpu", 100, 0.40, 12, 1.3)
```

Befehl: `python3 -I sizing.py`. Ergebnis (unverändert):

```text
S1(2KiB,10 ent)=2.07s  T(10 parallel, c=10)=5.17s  alpha_max=0.141
deadline check full load: 2KiB 6.25s, 8KiB on 2 chunks 10.17s (limit 10 s)
VRAM 8B Q4_K_M 4x4096: 7.0 GiB (+1.5 GiB buffer A)
VRAM 8B Q4_K_M 8x4096: 9.2 GiB (+1.5 GiB buffer A)
VRAM 8B Q4_K_M 16x4096: 13.7 GiB (+1.5 GiB buffer A)
pilot-small: R_day=936 R_h=140 lambda=0.0780/s W_req=4.09s eta=3.90 N_GPU=1 U=0.082 Q_max=7.8GPU-s (~4 x 2KiB) open=1.33 cpu_cores=0.003 db_conn=0.0031 ctr_ops=0.39/s U_serial=0.32 users_max_per_gpu=1102 audit_gib=0.17
customer-medium: R_day=3900 R_h=585 lambda=0.3250/s W_req=4.09s eta=3.90 N_GPU=1 U=0.340 Q_max=7.8GPU-s (~4 x 2KiB) open=5.53 cpu_cores=0.012 db_conn=0.0130 ctr_ops=1.62/s U_serial=1.33 users_max_per_gpu=441 audit_gib=0.71
onprem-1gpu: R_day=624 R_h=94 lambda=0.0520/s W_req=4.09s eta=3.90 N_GPU=1 U=0.054 Q_max=7.8GPU-s (~4 x 2KiB) open=0.88 cpu_cores=0.002 db_conn=0.0021 ctr_ops=0.26/s U_serial=0.21 users_max_per_gpu=1102 audit_gib=0.11
```

Abgleich mit SCL: S_1(2 KiB) = 2.07 s, α ≤ 0.14 und die VRAM-Werte stimmen mit SCL 5.3, 7.2 und 5.6 überein. Folgerung aus F-14: Das §08-Ziel unter 10 parallelen Anfragen hält mit dem Startwert α = 0.15 knapp **nicht** (5.17 s); α ist die wichtigste fehlende Messung (M-02).

## 4. Engpässe je Dienst

Metriknamen sind Vorschläge für die Überwachung (nur Metadaten, keine Inhalte, kein Mandanten-Label). Alle Schwellen **A**, nach dem Lasttest neu festzulegen.

| Dienst | Engpass | Messgrösse (Metrik) | Warnschwelle | Alarm / erste Massnahme |
|---|---|---|---|---|
| `classifier` (GPU) | Rechenzeit der Ausgabe | `classifier_utilization` (belegte Slot-Sekunden / verfügbare) | U > 0.6 über 15 min | U > 0.8: Limits prüfen, weitere GPU planen (F-09) |
| `classifier` (GPU) | Warteschlange | `classifier_queue_backlog_seconds`, `classifier_queue_wait_seconds` p95 (P1) | Wartezeit p95 > 1 s | > 2 s (= T_wait) oder Rückstand > 0.8 · Q_max |
| `classifier` (VRAM) | Slots × Kontext | `gpu_memory_used_bytes` Spitze / Gesamt | > 85 % | > 95 % oder OOM-Ereignis: Slots senken, Start verweigern bei Überplanung |
| `classifier` | Abweisungen | `classifier_rejected_total` nach Grund (Frist, Rückstand, Deckel) | > 1 % der Prüfungen je 15 min | > 5 %: Lastprofil prüfen, Kapazität erweitern |
| `gateway` (Worker) | Ereignisschleife | `event_loop_lag_seconds` p95 | > 20 ms | > 50 ms: Musterbudget prüfen, zweiter Worker nur mit Dispatcher (SCL 6.4, WS-3) |
| `gateway` (Worker) | CPU, Speicher | `process_cpu_ratio`, `process_resident_memory_bytes` | CPU > 60 %, RAM > 70 % des Limits | CPU > 80 %, RAM > 85 % |
| `gateway` | offene Anfragen | `gateway_inflight_requests` | > 2 · L aus F-16 | > 4 · L |
| `postgres` (DB-Verbindungen) | Pool | `db_pool_in_use / db_pool_size` je Rolle, `db_pool_wait_seconds` p95 | > 70 % oder Wartezeit > 10 ms | > 90 % oder > 50 ms; Summe aller Pools > 70 % von `max_connections`: Pooler vorschalten |
| `postgres` | Commit-Latenz | `db_commit_seconds` p95 | > 10 ms | > 30 ms (Budget je Commit im Latenzbudget, SCL 7.1) |
| `valkey` (Zählerdienst) | Atomarität, Latenz | `counter_op_seconds` p95, `counter_errors_total` | > 5 ms | > 20 ms oder jeder Fehler: Admission sperrt (503), kein Zählen «auf Vorrat» |
| `router` / Anbieter | externe Latenz | `provider_latency_seconds` p95 je Route | > 30 s | Zeitüberschreitung 504 nach Fehlervertrag |

## 5. Drei Referenzgrössen

Lastprofil je Grösse (F-01 bis F-11, Ergebnis aus 3.3, alles **A**):

| Grösse | Variante | Mitarbeitende, Band | Anfragen/h (Spitze) | λ | U (8 Slots) | U seriell | M_max je GPU |
|---|---|---|---|---|---|---|---|
| R-1 kleiner Pilot | `shared`, 3 Mandanten | 150, Basis | 140 | 0.078 /s | 0.08 | 0.32 | 1'102 |
| R-2 mittlerer Kunde | `dedicated` | 250, hoch | 585 | 0.325 /s | 0.34 | 1.33 | 441 |
| R-3 On-Premises, eine GPU | `onprem`, Einzelhost | 100, Basis | 94 | 0.052 /s | 0.05 | 0.21 | 1'102 |

Ressourcen je Dienst als Grenzwerte (CPU-Anteile / RAM / VRAM / Speicher). Ausgangspunkt sind die Grenzwerte aus `compose.reference.yaml` (dort gesetzt, nicht gemessen). **Jede Zahl in dieser Tabelle ist A**; gemessen ist nur der Kernanteil der Gateway-CPU (0.5 ms je 2 KiB, G, SCL [S14]).

| Dienst | R-1 kleiner Pilot | R-2 mittlerer Kunde | R-3 On-Premises, eine GPU |
|---|---|---|---|
| `ingress` | 0.5 / 256 MiB / – / – | 0.5 / 256 MiB / – / – | 0.5 / 256 MiB / – / – |
| `web` | 0.25 / 128 MiB / – / – | 0.25 / 128 MiB / – / – | 0.25 / 128 MiB / – / – |
| `gateway` (ein Data-Plane-Worker, WS-1) | 2 / 1 GiB / – / – | 2 / 1 GiB / – / – | 2 / 1 GiB / – / – |
| `router` | 1 / 512 MiB / – / – | 1 / 512 MiB / – / – | 1 / 512 MiB / – / – |
| `postgres` | 1 / 1 GiB / – / 20 GiB | 2 / 2 GiB / – / 50 GiB | 1 / 1 GiB / – / 20 GiB |
| `valkey` (nur Zähler) | 0.25 / 128 MiB / – / – | 0.25 / 128 MiB / – / – | 0.25 / 128 MiB / – / – |
| `classifier` (8B Q4_K_M, 8 Slots × 4'096) | 4 / 12 GiB / 10.7 GiB auf GPU ≥ 16 GB / 20 GiB Modellablage | 4 / 12 GiB / 10.7 GiB auf GPU 24 GB / 20 GiB | 4 / 12 GiB / 10.7 GiB auf GPU 24 GB / 20 GiB |
| `egress-proxy` | 0.5 / 128 MiB / – / – | 0.5 / 128 MiB / – / – | 0.5 / 128 MiB / – / – (nur mit `external-route`) |
| Summe Grenzwerte | 9.5 / 15.1 GiB / 10.7 GiB / 40 GiB | 10.5 / 16.1 GiB / 10.7 GiB / 70 GiB | 9.5 / 15.1 GiB / 10.7 GiB / 40 GiB |
| Host-Empfehlung | Anwendung und Klassifizierer auf getrennten VMs (T-2) | eigene GPU-VM, eigene App-VM | 12 Kerne, 32 GiB RAM, 1 GPU 24 GB, 250 GB NVMe |

Erläuterungen:

1. Speicher `postgres`: Audit nach F-19 0.17 / 0.71 / 0.11 GiB; der Rest ist Reserve für WAL, Usage-Aggregate (12 Monate) und Wachstum. Sicherungen (30 Tage, §05) liegen ausserhalb dieses Volumens und sind nicht dimensioniert.
2. Modellablage `classifier`: 8B Q4_K_M 4.7 GiB und 4B 2.3 GiB laut LAI [Q5], je zwei Versionen für den Rückfall, plus Reserve. GPU 24 GB entspricht der Entwicklungs-GPU aus §03; ob 24 GB oder 16 GB in Produktion genügen, entscheidet die VRAM-Messung (M-04).
3. VRAM 10.7 GiB = 9.2 GiB Rechnung (F-15) + 1.5 GiB Puffer. Auf derselben GPU läuft **kein** lokales Generationsmodell (§08: Trennung von Klassifikation und Generierung); dieses braucht eine eigene Dimensionierung.
4. R-2 ist nur mit Parallel-Slots betreibbar (U seriell 1.33). Ollama mit Default-Parallelität ist für R-2 ausgeschlossen; Zielruntime gemäss LAI ist `llama-server`.
5. R-3: 32 GiB RAM decken die Summe der Grenzwerte (15.1 GiB) plus Betriebssystem und Dateicache für das Modell. Eine zweite GPU ist für die Last nicht nötig, aber ohne sie gibt es keine Verfügbarkeitszusage (siehe Offene Punkte).
6. Keine Redundanz in allen drei Grössen. 99.5 % Verfügbarkeit (§08) ist mit einer GPU bei fail closed nicht zusagbar (SCL RISK-SCL-05).

## 6. Regel bei Überlast

Grundsatz: Überlast führt zu früher, eindeutiger Ablehnung. Die Prüfung wird nie übersprungen, verkürzt oder durch eine schwächere Prüfung ersetzt (§03 «Fail closed», §08 «keine Fail-open-Option»).

| Nr. | Bedingung | Reaktion | Fehlercode |
|---|---|---|---|
| Ü-01 | Mandant über Anfrage-, Arbeits- oder Slot-Quote | sofort ablehnen, kein Einreihen | `429 RATE_LIMITED` mit `Retry-After` |
| Ü-02 | Text über dem Klassifikationslimit | deterministisch ablehnen, keine Klassifikation, kein Abschneiden | `413 PAYLOAD_TOO_LARGE` |
| Ü-03 | Rückstand / η + geschätzte Arbeit w überschreitet die Restfrist (F-13) oder Q_max (F-12) | sofort ablehnen, innerhalb von 200 ms | `503 PRIVACY_UNAVAILABLE` mit `Retry-After` |
| Ü-04 | Frist während der Inferenz erreicht | Aufruf an die Runtime abbrechen, kein Egress | `503 PRIVACY_UNAVAILABLE` |
| Ü-05 | Klassifizierer nicht bereit, OOM, Runtime-Warteschlange voll | Readiness `false`, Data Plane lehnt ab | `503 PRIVACY_UNAVAILABLE` |
| Ü-06 | Zählerdienst nicht erreichbar | Admission lehnt ab, Limits werden nicht übersprungen | `503 PRIVACY_UNAVAILABLE` |
| Ü-07 | Output-Prüfung unter Überlast (Anbieter bereits aufgerufen) | Vorrang P0; bei Fristablauf Antwort sperren, Ereignis dokumentieren | `503 PRIVACY_UNAVAILABLE` |

Verboten unter Überlast:

1. Prüfung überspringen, nur Regeln statt Regeln plus Klassifizierer verwenden oder einen Teil der Nachrichten ungeprüft lassen.
2. Text, Verlauf oder Kontext kürzen, das Ausgabelimit des Klassifizierers stillschweigend senken oder Ollama mit aktivem `truncate` betreiben (LAI GAP-LAI-02).
3. Automatische Ausweichroute zu einem anderen Klassifizierer oder externen Dienst.
4. Warteschlange zur Laufzeit vergrössern oder Fristen verlängern.
5. Wiederholung nach Zeitüberschreitung durch das Gateway (verstärkt die Last).

Die Warteschlange gehört dem Gateway (ein Data-Plane-Worker im Pilot, SCL 6.4 WS-1). Die Warteschlange der Runtime bleibt klein, damit Fristen im Gateway greifen; Ollama stellt per Default bis zu 512 Anfragen zurück und antwortet danach mit HTTP 503 (Quelle: SCL [S2], Ollama-FAQ, Abruf 14.12.2026).

**Änderungsvorschlag ÄV-01:** `503 PRIVACY_UNAVAILABLE` erhält `Retry-After` (aufgerundet Rückstand / η plus Zufallsanteil). Begründung: §06 nennt `Retry-After` nur für 429; ohne Hinweis wiederholen Clients sofort und halten die Überlast (SCL GAP-SCL-11, RISK-SCL-07).

**Änderungsvorschlag ÄV-02:** Klassifikationslimit 8 KiB für den Pilot zusätzlich zum Body-Limit von 64 KiB (§06), zusammen mit einem Verlaufsfenster im Webchat. Begründung: F-13 zeigt, dass schon 8 KiB unter Volllast die Frist von 10 s knapp reissen; 64 KiB passen in kein interaktives Budget (SCL GAP-SCL-03). Bis zur Entscheidung rechnet dieser Leitfaden alle Texte über 4 KiB als 8 KiB.

## 7. Fehlende Messungen vor einem Produktions-SLO

§08 verlangt das Produktions-SLO erst nach dem Modellbenchmark. Bis die folgenden Messungen vorliegen, gibt es keine Zusage zu Latenz, Durchsatz oder Verfügbarkeit.

| Nr. | Messung | Ersetzt Eingangsgrösse | Profil / Hypothese | Ort |
|---|---|---|---|---|
| M-01 | Eingabe- und Ausgabegeschwindigkeit je Modell (4B, 8B, Kaskade), grammatikgeführt | E-14 (v_pp, v_gen) | SCL LP-1, HYP-LAI-02/-05 | Referenz-GPU (R-DEV) |
| M-02 | Batching-Verlust α bei 1, 2, 4, 8, 10, 16 Slots; p95 bei 10 parallelen 2-KiB-Anfragen | E-16 (α), F-14 | SCL LP-2, HYP-SCL-01 | R-DEV |
| M-03 | Geschwindigkeitsfaktor der Ziel-GPU | E-15 (g) | HYP-SCL-03 | Pilot-GPU (R-PROD) |
| M-04 | Spitzen-VRAM je Konfiguration (Slots × Kontext) | F-15, Puffer 1.5 GiB | HYP-LAI-07, LP-6 | R-DEV, R-PROD |
| M-05 | Entitätsdichte im synthetischen Korpus und später als Zählwert im Pilot | E-12 (ρ_in) | HYP-SCL-02 | Korpus |
| M-06 | Wartezeiten unter offener Last mit Grössenmix; Überlast und Erholung | U_max, T_wait, Ü-03 | SCL LP-3, LP-5, T11 | R-PROD |
| M-07 | Slot-Freigabe nach Abbruch durch das Gateway | Ü-04 | HYP-SCL-05, LP-7, T16 | R-DEV |
| M-08 | Commit-Latenz und RLS-Overhead, Poolgrössen | E-21 | HYP-SCL-06, LP-8 | Datenbank-Spike |
| M-09 | Gateway-CPU je Anfrage inklusive Framework; Blockierdauer bei 64 KiB | E-20 | HYP-SCL-08, LP-9 | Referenz-CPU |
| M-10 | Reale Nutzung je Mandant (aktive Nutzende, Anfragen, Textlängen, Spitzenfaktor) | E-02 bis E-07 | Discovery, Metadaten ab erstem Pilottag | Pilot |
| M-11 | Dauerlast 4 h: Speicherwachstum, Latenzdrift | alle Grenzwerte in Abschnitt 5 | SCL LP-6 | R-PROD |

Abbruchregel für jede Messung (aus SCL 10.4): Ein Lauf ist ungültig, sobald ein Canary oder Rohtext in Logs, Metriken oder beim Fake Provider auftaucht oder eine Anfrage den Fake Provider ohne vollständige Prüfung erreicht.

## 8. Anwendung des Leitfadens

1. Eingangsgrössen E-01 bis E-07 aus Discovery oder Pilotvertrag einsetzen; E-09 bis E-17 erst ersetzen, wenn M-01 bis M-05 vorliegen.
2. Skript aus 3.3 ausführen; Ergebnis mit Datum und Parametern im Betriebsdokument des Kunden ablegen.
3. N_GPU nach F-09 aufrunden; bei zugesagter Verfügbarkeit N+1.
4. Grenzwerte je Dienst aus Abschnitt 5 übernehmen und in der Konfiguration setzen; Start verweigern, wenn geplanter VRAM die Karte übersteigt.
5. Warnschwellen aus Abschnitt 4 als Alarme einrichten; nach acht Wochen Pilot neu rechnen.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Spitzenfaktor k_s = 2.0 ist frei angenommen | (a) beibehalten; (b) aus Pilot-Metadaten ableiten | (a) bis M-10, dann (b) |
| OP-02 | Klassifikationslimit und Verlaufsfenster (ÄV-02) | (a) 8 KiB; (b) 16 KiB; (c) 64 KiB | (a) für den Pilot; Entscheid beim Auftraggeber und im Track api |
| OP-03 | `Retry-After` für 503 (ÄV-01) | (a) aufnehmen; (b) nicht aufnehmen | (a); Entscheid im API-Vertrag |
| OP-04 | Redundanz der Inferenz | (a) eine GPU ohne Zusage; (b) N+1 ab Pilot | (a) mit dokumentiertem Ersatzhost; N+1 vor erster Verfügbarkeitszusage |
| OP-05 | Kompatibilitätsliste für On-Premises-GPUs (16 GB gegen 24 GB) | nach M-03 und M-04 | offen bis zur Messung auf R-PROD |
