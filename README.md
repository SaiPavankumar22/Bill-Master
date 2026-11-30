# బిల్ మాస్టర్ · Bill Master

**Bill Master** is a mobile-first billing, customer credit (`బాకీ` / udhar) ledger, and tax-record keeping prototype for Telugu-speaking kirana and provision shop owners. It is designed for a phone-first workflow: speak a bill, review the parsed details, confirm it, keep the invoice digitally, and maintain customer balances without a paper notebook.

This repository contains a working prototype, not a deployed or production-certified accounting service. The interface is primarily Telugu, has an English demo toggle, and supports typed input and sample utterances when browser speech recognition is unavailable. The backend is **FastAPI (Python)**. The frontend is **React + TypeScript + Vite**. The app can be deployed as a single Docker container. Bun is not required; JavaScript package scripts use Node.js/npm.

## What the app currently does

- Seeds a 15-item grocery catalog and four sample customers. Catalog entries include unit price, unit, and GST rate. Add/edit item and customer forms are available; customer records include a phone number and opening balance.
- Accepts a typed transcript, six built-in demo utterances, or a spoken clip: Telugu speech-to-text through Sarvam Saaras v4 when `SARVAM_API_KEY` is set, otherwise the browser's Web Speech API (`te-IN`). Mixed Telugu, English grocery terms, and common udhar/baaki words are handled by the local rules parser; an optional Nebius structured-output parser can be enabled.
- Resolves customers and items against the catalog, represents ambiguous matches for review, converts supported units (including grams to kilograms), and calculates included tax and totals.
- Shows a review before a bill is saved. The shopkeeper must explicitly confirm customer, payment mode, item, and uncertain quantity fields. Confirmed udhar invoices update the customer's balance; cash invoices are recorded as sales.
- Stores sequential, dated invoices with item/tax details and balance snapshots. The invoice archive is searchable and filterable by date. Undo marks an invoice void and writes an adjustment record instead of deleting it.
- Records customer payments, shows customer ledger history and balances, and provides a WhatsApp reminder link. Invoice and report sharing require an additional explicit confirmation before opening WhatsApp/share UI.
- Shows a daily close (sales, cash, udhar, receipts, purchases, outstanding balance), supports a spoken sales query, and provides monthly sales/tax/purchase/adjustment records. Monthly records can be exported as CSV or printed/saved as PDF through the browser print flow.
- Stores data in a local JSON file by default. MongoDB Atlas persistence, Nebius parsing and Sarvam speech-to-text are optional environment-configured integrations.

Tax and monthly reports are bookkeeping records for tax filing, **not an official tax return**. This prototype does not replace professional accounting review.

## Technology and architecture

| Part | Technology | Responsibility |
| --- | --- | --- |
| Mobile web UI | React, TypeScript, Vite (`frontend/`) | Telugu-first screens, voice/type interaction, review and confirmation, ledger, catalog, invoice archive, report/export |
| API | FastAPI, Pydantic (`backend/`) | Parsing endpoint, catalog/customer operations, invoice/payment/purchase records, summaries, ledgers, reports |
| Default storage | Local JSON store | Simple single-service persistence at `.data/store.json`; override with `BILL_MASTER_STORE_FILE` |
| Optional database | MongoDB Atlas via PyMongo | Shared durable records for deployed or multi-device use |
| Optional language model | Nebius AI Studio, Gemma 3 27B IT by default | Structured transcript interpretation; local Telugu rules remain the fallback |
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

### Optional integrations

Copy `.env.example` to `.env` and configure only the services you intend to use:

- `MONGODB_URI`: Atlas connection string. `MONGODB_DB` optionally selects the database (default `bill_master`). Ensure the Atlas network access list allows the host running the API.
- `NEBIUS_API_KEY`: enables Nebius parsing. `NEBIUS_MODEL` and `NEBIUS_BASE_URL` can optionally override the configured model and endpoint.
- `SARVAM_API_KEY`: enables Telugu speech-to-text through Sarvam Saaras v4 (`saaras:v4`). The mic records a clip, posts it to `POST /api/transcribe`, and the transcript goes through the same confirm-gated review as typed text. Without the key — or if Sarvam fails — the mic falls back to the browser's Web Speech API, and typing always works. `SARVAM_STT_MODE` (`transcribe` by default, or `codemix`), `SARVAM_STT_LANGUAGE` (default `te-IN`), `SARVAM_STT_MODEL` and `SARVAM_BASE_URL` can optionally override the request. Catalog and customer names are sent as Saaras keyterms to bias recognition.
- `BILL_MASTER_STORE_FILE`: overrides the local JSON storage path when using the fallback store.
- `SEED_DEMO_HISTORY=1`: adds sample invoices, payments, and purchases for a demo. Default is off; seeded catalog and customers remain available.
- `PORT`: service port for the production launcher (default `8000`).

Restart the API after changing environment variables. Settings shows the active storage label and whether the Nebius key is configured. A configured key does not prove that every Nebius request succeeded: parsed bill cards show whether Nebius or the local parser handled that utterance.

## Docker deployment

Build and run the single-service web application:

```powershell
docker build -t bill-master .
docker run --env-file .env -p 8000:8000 -v bill-master-data:/app/.data bill-master
```

Open `http://localhost:8000`. The container receives MongoDB and Nebius credentials at runtime; do not copy `.env` into the image or commit it. The named volume is only needed when using the local JSON fallback. MongoDB Atlas remains the recommended persistent store for multi-device deployments.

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
npm run build
npm run check:http
```

For a production smoke test inside Docker, build the image and start a throwaway container with no credentials, then run `npm run check:docker`:

```powershell
docker build -t bill-master .
docker run --rm -d --name bill-master-smoke -p 8001:8000 -e MONGODB_URI= -e NEBIUS_API_KEY= -e SARVAM_API_KEY= -e SEED_DEMO_HISTORY=0 bill-master
npm run check:docker
docker stop bill-master-smoke
```

The smoke container writes only to its own JSON store; if a second container with real Atlas credentials is serving on port 8000, the check also confirms its daily summary is unchanged.

`check:parse` covers Telugu/mixed-language parser examples; `check:api` exercises business flows against temporary storage; `check:integrations` mocks MongoDB/Nebius and storage retry behavior without contacting those services; `check:review` proves a stray voice transcript cannot replace a bill under review and that spoken సరే/మార్చు act only on the open review; `check:mic` proves a failed speech upload or a 503 only asks for another mic press and never starts Web Speech listening on its own; `check:confirm` proves parsing and abandoned reviews write nothing, every record appears only after its explicit POST, and undo can reach the latest bill regardless of the business day; `check:http` starts an isolated FastAPI process and exercises the production UI/API over HTTP (run it where localhost binding is permitted). The scripts are development verification, not a substitute for live provider or real-device acceptance.

## Live integration and device acceptance still required

Before calling the prototype fully accepted, configure test Atlas and Nebius credentials and verify real persistence, model responses, and fallback behavior. On an HTTPS deployment, use Android Chrome to grant microphone permission, hold and release the mic, and exercise Telugu/mixed-language speech, ambiguity choices, preview, confirmation, and saved invoice behavior. Check the app remains usable when speech recognition is unavailable by using typed and sample input. Use a test WhatsApp contact to check prefilled invoice and reminder links; sending a message must remain an intentional user action.

The detailed staged plan, completed work, remaining acceptance items, risks, and next checkpoint are maintained in [status.md](status.md).
# Bill-Master
