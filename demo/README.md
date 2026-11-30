# Bill Master — isolated demo package

This package supports a phone-first Telugu demo without using real shop or customer data. The screenshots are the fallback format; no screen-video claim is made.

## Ready isolated account

- **Local URL:** http://127.0.0.1:8014/#/login
- **Email:** leave blank for the legacy demo owner
- **Demo-only password:** `demo-password-2026`
- **Container:** `bill-master-demo-20261130231046`
- **Dedicated Atlas database:** `bill_master_demo_ready_20261130231046`
- **Contents:** 15 sample items, four sample customers, and seeded sample history

This is a loopback Docker demo, **not a public HTTPS deployment**. Do not enter real customer information. The account was reset after capturing the walkthrough, so it is ready for a fresh rehearsal.

Initial guided stock:

| Item | Physical stock | Reorder level | Target | Initial guidance |
| --- | ---: | ---: | ---: | --- |
| చక్కెర / Sugar | 8 kg | 5 kg | 20 kg | Not low |
| సోనా మసూరి బియ్యం / Rice | 2 kg | 5 kg | 25 kg | Suggested 23 kg |
| ఆయిల్ ప్యాకెట్ / Oil | 0 packets | 2 packets | 12 packets | Suggested 12 packets |

## 2 minute 50 second rehearsal

Use the microphone for a live voice run. If microphone permission, speech recognition, or network conditions fail, type the same utterance into **లేదా వివరాలు ఇక్కడ టైప్ చేయండి / Or type the details here**. The typed path still uses the same review and explicit-confirmation workflow.

### 1. Problem — 15 seconds

“Paper bills, forgotten udhar, and unknown stock slow down a Telugu-speaking shop. Bill Master turns a spoken sale into a reviewed digital bill, customer ledger, and stock guidance.”

### 2. Voice bill — 45 seconds

1. Open **హోమ్ / Home**.
2. Speak or type: **`రమేష్ గారికి రెండు కిలోల చక్కెర బాకీలో వేయండి`**.
3. On the review card, point out the two similar customers. Select **రమేష్**, not రమేశ్. Keep sugar at **2 kg** and select **బాకీ / Udhar**.
4. Verify the ₹92 total and balance preview of ₹1,200 → ₹1,292 on the fresh account.
5. Select **✔ నిర్ధారించి బిల్లు సేవ్ చేయండి**. Nothing is saved before this action.

### 3. Udhar collection — 30 seconds

1. Open **బాకీ / Ledger** and select **రమేష్**.
2. Enter **₹200**, review the payment, then explicitly confirm it.
3. The fresh-account balance becomes **₹1,092**, and the payment appears in the ledger.

### 4. Inventory and reorder guidance — 35 seconds

1. On Home, speak or type **`చక్కెర స్టాక్ ఎంత ఉంది?`**. After the bill, the response is **6 kg**. This query writes nothing.
2. Speak or type **`చక్కెర స్టాక్ 3 ఉంచు`**.
3. Review current stock **6 kg**, new physical stock **3 kg**, item, and unit. Select **✔ స్టాక్ నిర్ధారించండి**.
4. Open **వస్తువులు / Items**. Sugar now shows **3 kg**, reorder level **5 kg**, target **20 kg**, and a **17 kg** suggestion. No purchase or supplier message is created.

**Optional separate trust pass:** before the physical recount, undo the just-saved bill through **↶ చివరి బిల్లును రద్దు చేయండి**, accept the native confirmation, and repeat the stock query. The 2 kg deduction is restored. Use a fresh demo database afterwards if repeating the main script; payment and adjustment history intentionally remain auditable.

### 5. Telugu daily briefing — 25 seconds

Select **🔊 ఈ రోజు లెక్కలు వినండి / Hear today’s briefing**. For the screenshot-matched run without the optional void, the briefing reports:

- ₹669 sales across three bills; ₹350 cash and ₹319 udhar
- ₹200 collections and ₹4,064 total outstanding
- Oil: 12 packets, rice: 23 kg, and sugar: 17 kg suggested

The briefing is on demand, uses the same server-derived daily/inventory values, and honors the Settings voice switch.

### 6. Trust and engineering — 20 seconds

“Every financial and physical-stock write requires review and confirmation. Accounts are shop-scoped, invoice voids append adjustments, and idempotency keys make intentional retries safe. API keys remain on the server. Typed input and the local parser remain available as fallbacks.”

## Fallback assets

All screens were captured from the actual isolated app at a phone-sized viewport. Payment images were cropped only to remove empty space beside that viewport.

| Asset | What it shows |
| --- | --- |
| `assets/01-home.png` | Phone-sized Home and voice/typed entry |
| `assets/02-bill-review.png` | ₹92 bill and old/new udhar balance before confirmation |
| `assets/03-bill-saved.png` | Saved invoice `BM/26-27/0006` |
| `assets/04-catalog-reorder.png` | Initial catalog stock and reorder guidance |
| `assets/04-stock-query.png` | Live stock response of 6 kg after the sale |
| `assets/05-payment-review.png` | Explicit ₹200 payment review |
| `assets/06-payment-saved.png` | ₹1,092 balance and recorded payment |
| `assets/07-stock-recount-review.png` | Physical recount review: 6 kg → 3 kg |
| `assets/08-reorder-after-recount.png` | Sugar at 3 kg with a 17 kg suggestion |
| `assets/09-daily-briefing.png` | Telugu daily briefing matching the walkthrough |
| `assets/sarvam-bulbul-sample.wav` | Real Bulbul-generated speech for the sample bill; this is synthetic provider audio, not a human microphone recording |

## Recreate a separate clean demo

From the repository root, use a new dedicated database name for each clean run. **Never use the default `bill_master` database for this fixture.** The command below is for a fresh local container when port 8014 is not already occupied by the ready demo:

```sh
docker build -t bill-master:demo .
docker run --rm -d --name bill-master-demo-fresh --env-file .env -e MONGODB_DB=bill_master_demo_fresh -e SEED_DEMO_HISTORY=1 -e BM_OWNER_PASSWORD=demo-password-2026 -e SESSION_SECRET=isolated-demo-session-secret-2026 -e BILL_MASTER_STORE_FILE=/tmp/bill-master-demo-unused.json -p 127.0.0.1:8014:8000 bill-master:demo
python demo/prepare_demo.py
```

`prepare_demo.py` is restricted to loopback and uses the authenticated item PATCH endpoint to set the three stock/reorder fixtures. It does not read or print service credentials.

## Concise architecture explanation

React + TypeScript + Vite serves the phone UI. The browser calls same-origin FastAPI routes with an HttpOnly signed session cookie; every business query is scoped to the signed-in account’s shop. FastAPI uses MongoDB Atlas or the local JSON adapter. Sarvam Saaras handles server-side Telugu STT, Bulbul handles Telugu TTS, and optional Nebius structured parsing falls back to local rules. Stock is derived from physical-count baselines and active invoices; voids preserve history through adjustments. Invoice, payment, and purchase writes accept account-and-operation-scoped idempotency keys.

**Wispr Flow wording:** Bill Master does **not** contain a Wispr Flow SDK or runtime integration. Runtime speech uses Sarvam, with optional Nebius parsing. This workspace does not document the team’s actual development-time Wispr Flow usage, so do not claim such usage in the submission until the team supplies it.

## Acceptance evidence and limits

### Completed on isolated live services — 2026-11-30

- **14/14 live acceptance checks passed:** Atlas selection, seeded sign-in, real Bulbul WAV generation, real Saaras transcription, live Nebius review parsing, three real TCP response-loss/retry cases, and record/balance persistence across a Docker restart.
- Bulbul returned a decodable mono 22,050 Hz WAV; Saaras `saaras:v4` returned the intended Telugu bill with quantity 2, and Nebius produced a reviewable `new_bill` result.
- The network harness forwarded actual HTTP writes, received the server’s committed response, deliberately dropped it, and retried the identical payload/key. Invoice, payment, and purchase retries each returned the original ID and left exactly one stored record.
- **7/7 live migration checks passed** in a separate throwaway Atlas database: fail-closed startup, no-write dry run, apply, idempotent reapply, unchanged invoice number/counter, startup after migration, and foreign-shop refusal.
- Desktop Chromium demo requests returned `/api/speak` 200 and successful blob media responses, with no browser console errors.

These are not human-speech, Android, public-network, or hosted-deployment results. Bulbul → Saaras uses synthetic speech; the response-loss proxy is controlled local network fault injection, not an internet outage.

### Explicitly open

- **Shopkeeper study:** no 3–5 shopkeepers were available; no completion-time, correction, recognition-retry, or accidental-write results have been collected.
- **Physical Android/WhatsApp:** no Android device, ADB connection, HTTPS microphone session, shop-noise recording, or WhatsApp test recipient was available. No WhatsApp message was sent.
- **Hosted deployment:** local Docker is verified, but no public hosting provider or HTTPS deployment was configured or accepted.
- **Participant dashboard:** the official site is signed out in this environment. The public page lists Round 2 “The build,” problem statement on 27 Nov, build submission on 30 Nov, and shortlist on 2 Dec, but the participant-only statement, exact submission deadline/time, and judging rubric remain unconfirmed.

Use `shopkeeper-study.csv` for the future 3–5-person study. Blank cells are intentional; they are not measurements.
