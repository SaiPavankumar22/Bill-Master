# बिल मास्टर · Bill Master

> Voice-first billing, customer credit, inventory, and daily records for small Telugu-speaking shops.

Bill Master helps a shopkeeper speak a sale, review what the voice agent understood, confirm it, and keep the resulting invoice, customer balance, and stock data in one place. It is designed for the real workflow of local shop owners who often manage customers, credit, bills, and stock from memory or paper notebooks.

This repository contains a working prototype, not a deployed or production-certified accounting service. The UI is Telugu-first with an English demo toggle, while typed input and sample utterances remain available when browser speech recognition is unavailable.

## Product demo

<a href="https://www.youtube.com/watch?v=MPHMaWBHSZU">
  <img src="https://img.youtube.com/vi/MPHMaWBHSZU/maxresdefault.jpg" alt="Bill Master product demo — click to watch on YouTube" width="800">
</a>

**[Watch the demo on YouTube](https://www.youtube.com/watch?v=MPHMaWBHSZU)** · **[Download the final video](submission/Bill-Master-HyperFrames-Animated-Explainer-Story-16x9.mp4)** · **[Read the pitch deck](submission/Bill-Master-Pitch-Deck-Text-Only.pdf)**

## Product capabilities

- The legacy demo owner has a 15-item grocery catalog and four sample customers. New public accounts start with a blank shop profile, catalog, customer list, and balances. Catalog entries include unit price, unit, and GST rate; add/edit item and customer forms are available, and customer records include a phone number and opening balance.
- Accepts a typed transcript, six built-in demo utterances, or a spoken clip: click the mic once to start and again to stop. Telugu speech-to-text uses Sarvam Saaras v4 when `SARVAM_API_KEY` is set, otherwise browser speech recognition (`te-IN`). Spoken replies use Sarvam Bulbul v3 WAV audio only, with a persistent on/off switch in Settings; without the Sarvam key they stay silent. Mixed Telugu, English grocery terms, and common udhar/baaki words are handled by the local rules parser; an optional Nebius structured-output parser can be enabled.
- Resolves customers and items against the catalog, represents ambiguous matches for review, converts supported units (including grams to kilograms), and calculates included tax and totals.
- Provides optional per-item inventory tracking. Enter a physical stock count when adding or editing an item; active invoices reduce current stock, voiding restores it, and the catalog shows all-time sold quantity. A new manual count becomes the baseline without rewriting invoice history, and tracking can be switched off without deleting sales. Voice or typed Telugu/English stock queries report current, sold, and out-of-stock items without writing; a physical-stock recount shows item, unit, and quantity for review and changes the baseline only after explicit confirmation. Optional reorder levels and target stock produce read-only low-stock guidance and suggested quantities in Catalog, Trends, and the urgent-stock briefing; they never create purchases or supplier messages automatically.
- Trends compares sales and bill counts with the previous month and shows average bill value, best sales day, cash/udhar mix, daily sales, product quantity/revenue/share, current stock, stock value at sale prices, and out-of-stock counts.
- Shows a review before a bill is saved. The shopkeeper must explicitly confirm customer, payment mode, item, and uncertain quantity fields. Confirmed udhar invoices update the customer's balance; cash invoices are recorded as sales. Invoice, payment, and purchase confirmations send stable idempotency keys so a rapid or uncertain-network retry returns the original record instead of duplicating it; keys are scoped by account and operation.
- Stores sequential, dated invoices with item/tax details and balance snapshots. The invoice archive is searchable and filterable by date. Undo marks an invoice void and writes an adjustment record instead of deleting it.
- Records customer payments, shows customer ledger history and balances, and provides a WhatsApp reminder link. Invoice and report sharing require an additional explicit confirmation before opening WhatsApp/share UI.
- Shows a daily close (sales, cash, udhar, receipts, purchases, outstanding balance), supports a spoken sales query, and provides an on-demand Telugu daily briefing through authenticated Sarvam speech using the same daily-close and inventory data. The briefing never autoplays and respects the Settings voice switch. Monthly sales/tax/purchase/adjustment records are also available. Monthly records can be exported as CSV or printed/saved as PDF through the browser print flow.
- Stores data in a local JSON file by default. MongoDB Atlas persistence, Nebius parsing, and Sarvam speech recognition/generation are optional environment-configured integrations.

Tax and monthly reports are bookkeeping records for tax filing, **not an official tax return**. This prototype does not replace professional accounting review.

## Technology and architecture

| Part | Technology | Responsibility |
| --- | --- | --- |
| Mobile web UI | React, TypeScript, Vite (`frontend/`) | Telugu-first screens, voice/type interaction, review and confirmation, ledger, catalog, invoice archive, report/export |
| API | FastAPI, Pydantic (`backend/`) | Parsing endpoint, catalog/customer operations, invoice/payment/purchase records, summaries, ledgers, reports |
| Default storage | Local JSON store | Simple single-service persistence at `.data/store.json`; override with `BILL_MASTER_STORE_FILE` |
| Optional database | MongoDB Atlas via PyMongo | Shared durable records for deployed or multi-device use |
| Optional language model | Nebius AI Studio, Gemma 3 27B IT by default | Structured transcript interpretation; local Telugu rules remain the fallback |
| Optional speech | Sarvam Saaras v4 and Bulbul v3 | Telugu speech-to-text and spoken replies through the authenticated API; the key stays on the server |
| Business time | `Asia/Kolkata` | Daily/monthly grouping and dated records |

The browser calls the same-origin `/api` routes. In development, `npm run dev` starts the frontend from `frontend/` and the API from `backend/` together. In production, `npm run build` creates `frontend/dist/`, and `npm run start` starts a single FastAPI service that serves both the built UI and API.

## Requirements

- Node.js and npm
- Python 3.11 or newer
- A modern browser. Browser speech recognition varies by browser/device and Telugu language-pack availability. Use HTTPS for microphone access outside localhost.

## Run locally

```powershell
npm install
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
npm run dev
```

Open `http://127.0.0.1:5173`. No service credentials are required for a local prototype run. The API uses the JSON store and local parser when optional integrations are not configured. The `.env` file is optional; leave secrets out of source control.

For a frontend-only Vite process, use `npm run dev:web`. To run the API separately, use `npm run dev:api` (FastAPI at `http://127.0.0.1:3001`).

### Accounts, shops, and sessions

Anyone can create an account with an email address and password. Each signup receives an independent shop profile, catalog, customers, invoices, counters, and reports; one account cannot read or modify another account's records. Email addresses are case-insensitive and must be unique. There are no memberships or roles. Settings also provides a confirmed **Delete account** action that permanently removes the signed-in account, its shop profile, business records, and invoice counters, and invalidates its sessions.

For backward compatibility, the original CLI-provisioned owner can still sign in with only its password. Create or reset that legacy owner from the backend directory:

```powershell
cd backend
python -m app.manage create-owner
```

The password is prompted for, hashed with scrypt, and never stored in plain text. Repeat the command to reset it; resetting signs out every device. The browser keeps a signed, `HttpOnly`, `SameSite=Lax` cookie for 30 days. `POST`, `PATCH` and other writes are additionally rejected unless they come from the app's own origin.

For containers and CI, `BM_OWNER_PASSWORD` bootstraps the original owner only when the store has no accounts. Remove it afterwards. Browser signups do not need this variable or a setup token.

### Optional integrations

Copy `.env.example` to `.env` and configure only the services you intend to use:

- `MONGODB_URI`: Atlas connection string. `MONGODB_DB` optionally selects the database (default `bill_master`). Ensure the Atlas network access list allows the host running the API.
- `NEBIUS_API_KEY`: enables Nebius parsing. `NEBIUS_MODEL` and `NEBIUS_BASE_URL` can optionally override the configured model and endpoint.
- `SARVAM_API_KEY`: enables Telugu speech-to-text through Sarvam Saaras v4 (`saaras:v4`) and spoken replies through Bulbul v3. The mic records a click-to-start/click-to-stop clip, posts it to `POST /api/transcribe`, and the transcript goes through the same confirm-gated review as typed text. Reply text goes to `POST /api/speak`, which returns Sarvam WAV audio; browser speech synthesis is not used. Without the key, the mic uses browser speech recognition and spoken replies stay silent; typing always works. Settings has a device-persistent voice on/off switch. `SARVAM_STT_MODE` (`transcribe` by default, or `codemix`), `SARVAM_STT_LANGUAGE` (default `te-IN`), `SARVAM_STT_MODEL`, `SARVAM_TTS_MODEL` (`bulbul:v3`), `SARVAM_TTS_SPEAKER` (`shubh`), `SARVAM_TTS_LANGUAGE`, and `SARVAM_BASE_URL` can optionally override requests. Catalog and customer names are sent as Saaras keyterms to bias recognition.
- `BILL_MASTER_STORE_FILE`: overrides the local JSON storage path when using the fallback store.
- `SESSION_SECRET`: cookie signing key. When unset, a generated key is kept in `.data/session_secret` (gitignored); set it explicitly in production so sessions survive redeploys.
- `SHOP_ID`: the original CLI owner's shop tag (default `shop`). Public signups receive generated shop ids; every business query is scoped to the signed-in account's id.
- `APP_ORIGIN`: the public origin, e.g. `https://bills.example.com`, when a reverse proxy rewrites `Host`. Optional locally.
- `BM_OWNER_PASSWORD`: first-boot owner bootstrap only. Prefer `python -m app.manage create-owner`.
- `SEED_DEMO_HISTORY=1`: adds sample invoices, payments, and purchases for the legacy demo owner. Default is off. Public signups always start empty.
- `PORT`: service port for the production launcher (default `8000`).

Restart the API after changing environment variables. Settings shows the active storage label and whether the Nebius key is configured. A configured key does not prove that every Nebius request succeeded: parsed bill cards show whether Nebius or the local parser handled that utterance.

## Docker deployment

Build and run the single-service web application:

```powershell
docker build -t bill-master .
docker run --env-file .env -p 8000:8000 -v bill-master-data:/app/.data bill-master
```

Open `http://localhost:8000`. Add `-e BM_OWNER_PASSWORD=...` to the first run to create the owner, or exec `python -m app.manage create-owner` inside the container. The container receives MongoDB and Nebius credentials at runtime; do not copy `.env` into the image or commit it. The named volume is only needed when using the local JSON fallback. MongoDB Atlas remains the recommended persistent store for multi-device deployments.

The default Nebius model is `google/gemma-3-27b-it`. Override it with `NEBIUS_MODEL` only when the selected model is included in the configured allow-list.

## Production-style single-service run

```powershell
npm run build
python -m pip install -r backend/requirements.txt
npm run start
```

The launcher binds to `0.0.0.0` and reads `PORT` (default `8000`). Configure secrets in the hosting provider's environment-variable settings, not in a committed file. Use persistent storage for the JSON fallback or configure Atlas for durable shared data. A production deployment should use HTTPS, configure Atlas network access, and be acceptance-checked on an Android Chrome device.

## Verification commands

Run from the repository root:

```powershell
npm run typecheck
npm run check:parse
npm run check:api
npm run check:integrations
npm run check:review
npm run check:mic
npm run check:confirm
npm run check:auth
npm run check:account
npm run build
npm run check:http
```

For a production smoke test inside Docker, build the image and start a throwaway container with no credentials, then run `npm run check:docker`:

```powershell
docker build -t bill-master .
docker run --rm -d --name bill-master-smoke -p 8001:8000 -e MONGODB_URI= -e NEBIUS_API_KEY= -e SARVAM_API_KEY= -e SEED_DEMO_HISTORY=0 -e BM_OWNER_PASSWORD=check-password bill-master
npm run check:docker
docker stop bill-master-smoke
```

The smoke container writes only to its own JSON store; if a second container with real Atlas credentials is serving on port 8000, the check also confirms its daily summary is unchanged.

`check:account` uses deferred local promises to prove logout/account changes abort old requests and prevent their late responses or failures from reaching the next account's UI; `check:parse` covers Telugu/mixed-language parser examples; `check:api` exercises business flows against temporary storage; `check:integrations` mocks MongoDB/Nebius/Sarvam and storage retry behavior without contacting those services; `check:review` proves a stray voice transcript cannot replace a bill under review and that spoken సరే/మార్చు act only on the open review; `check:mic` proves a failed speech upload or a 503 only asks for another mic press and never starts Web Speech listening on its own; `check:confirm` proves parsing and abandoned reviews write nothing, every record appears only after its explicit POST, and undo can reach the latest bill regardless of the business day; `check:auth` proves public email signup, duplicate-email rejection, two simultaneous accounts, per-account shop/catalog/customer/invoice/counter isolation, later login, confirmed account deletion without disturbing another account, the legacy owner fallback, session guards, origin checks, cookie flags, sign-out, revocation, and throttling, all in-process against temporary storage.

Upgrading an existing MongoDB database to shop scoping (back it up first; dry run by default):

```powershell
python scripts/migrate_shop_id.py --uri "$env:MONGODB_URI" --db bill_master
python scripts/migrate_shop_id.py --uri "$env:MONGODB_URI" --db bill_master --apply
```

The migration only stamps records that have no shop id, refuses to run when records already belong to another shop, and verifies nothing is left untagged. Invoice numbers and counters are unchanged. MongoDB startup now fails closed if any business record is untagged: run this migration before restarting an existing single-shop deployment. Properly tagged records from other account shops are valid and remain isolated. A new empty database starts normally; the guard never falls back to JSON or seeds duplicates when migration is required.

`check:http` starts an isolated FastAPI process and exercises the production UI/API over HTTP (run it where localhost binding is permitted). The scripts are development verification, not a substitute for live provider or real-device acceptance.

## Live integration and device acceptance still required

Before calling the prototype fully accepted, configure test Atlas and Nebius credentials and verify real persistence, model responses, and fallback behavior. On an HTTPS deployment, use Android Chrome to grant microphone permission, click the mic to start and stop, and exercise Telugu/mixed-language speech, Sarvam spoken replies, the Settings voice switch, ambiguity choices, preview, confirmation, and saved invoice behavior. Check the app remains usable when speech recognition is unavailable by using typed and sample input. Use a test WhatsApp contact to check prefilled invoice and reminder links; sending a message must remain an intentional user action.

## Project scope

Bill Master is intended for hackathon demonstration and continued product iteration. It should not be used as a production accounting or tax system without additional security, operational, provider, and real-device acceptance testing.
