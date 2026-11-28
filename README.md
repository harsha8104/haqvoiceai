# HaqVoice AI

HaqVoice helps workers in India describe a workplace problem, find official resources and prepare their next step in Telugu, Hindi or English.

## Start on Windows

Install Python 3.12, Node.js 22 or later, and pnpm 11. Extract the archive and run `start.cmd`. It creates a local Python environment, installs the pinned frontend dependencies and opens `http://127.0.0.1:3000`. First setup needs internet access. Keep the launcher open while using the app. Its service logs are under `.runtime`.

## Start manually

Run these commands from the project root.

```sh
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell alternative: .venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements-core.txt
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --no-access-log
```

Then start the frontend in a second terminal.

```sh
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

Open `http://127.0.0.1:3000`. For a production frontend build, run `pnpm build` and `pnpm start`. The Next.js server forwards HTTP API calls to FastAPI. For a hosted deployment, set `HAQVOICE_BACKEND` at build and runtime, configure FastAPI with `FRONTEND_ORIGINS`, and set `NEXT_PUBLIC_HAQVOICE_WS` at build time to a browser-accessible WSS URL. HTTPS is required for microphone access away from localhost.

## Prototype walkthrough

1. Select **తెలుగు** to use browser speech recognition in Telugu, or leave **Auto-detect** enabled with cloud voice configured. Tap the microphone and say “నేను రెండు నెలలుగా పని చేస్తున్నాను. కానీ నాకు జీతం ఇవ్వలేదు. నేను ఏం చేయాలి?” The **Try the Telugu demo** button sends the same transcript and exercises automatic language detection without a microphone.
2. Give the district and state and any details you know. For example, “హైదరాబాద్, తెలంగాణ. రావాల్సిన మొత్తం ₹18,000.” The follow-up uses context from the previous turn and links to the Code on Wages and SAMADHAN.
3. Choose **Make a complaint** on the reply. The transcript is prefilled. Add the employer, dates and repayment details, then generate, edit and download the PDF. User-authored details are preserved in their original language so they can be reviewed before use.
4. In the scheme finder, try `pension`, `ई श्रम` or `నిర్మాణ తెలంగాణ`. The finder returns possible matches from the included official catalogue.
5. In the document reader, try `examples/payslip.txt` or a text PDF. For image OCR, install Tesseract and the required language packs.
6. The emergency page has direct call links. A conversation about immediate danger also surfaces 112. For voice navigation, try “open welfare schemes”, “read a document” or “open emergency help”.

## Optional services

Set backend environment variables in the terminal before starting the app. Run `python -m pip install -r backend/requirements.txt` for the optional CrewAI and sentence-transformer packages.

| Setting | Effect |
| --- | --- |
| `OPENAI_API_KEY` | Enables provider speech recognition with automatic spoken-language detection and provider text-to-speech. Without it, the browser listens in the selected language or the last detected language. Browser voice availability varies by device. Typed language detection works without a key. |
| `ENABLE_CREW=1` | Enables opt-in plain-language document explanation through CrewAI with `OPENAI_API_KEY`. The default model is `openai/gpt-4o-mini`, configurable with `CREW_MODEL`. The app sends only the selected excerpts when a user enables this per upload. |
| `EMBEDDING_MODEL=intfloat/multilingual-e5-small` | Enables learned multilingual embeddings. The first run downloads model weights. The default lightweight mode hashes Unicode word and character features from the multilingual corpus and searches the resulting vectors with FAISS. |
| `DATABASE_URL` | PostgreSQL connection string, including any required TLS setting. Enables consent-based conversation saving. Without it, conversation memory lasts up to 30 minutes of inactivity in the running process. |
| `OCR_LANGUAGES=eng+hin+tel` | Tesseract language packs for PNG or JPEG recognition, when `tesseract` is on PATH. Scanned PDFs can be converted to individual page images for OCR. |
| `FRONTEND_ORIGINS` | Comma-separated allowed origins for direct API access and WebSocket connections. Defaults to the local UI origins. |

## How it works

LangGraph routes each turn through Voice, Safety, Intent, a specialised agent, Verification and Response. Safety runs before regular routing. The Rights and Scheme agents query a FAISS index of LangChain documents. Verified reply text, citations, the source-update date when known, and the review date come from a curated allowlist in `backend/knowledge.py`. Complaint generation uses structured, editable templates in all three languages. CrewAI provides an optional document explanation step. The standard paths use reviewed text, extraction rules and templates, so they work without a model API key.

The starter corpus includes Ministry of Labour publications, SAMADHAN, e-Shram, EPFO, ESIC, NALSA, Telangana Labour Department resources and the Ministry of Home Affairs emergency portal. It is a finite snapshot. Update the reviewed excerpts and dates when official information changes. The Telangana entry is state-specific. The app gives general information about possible next steps. Confirm jurisdiction and eligibility with the relevant agency or a legal professional.

HaqVoice does not permanently store audio or send complaints. Conversation saving is off until selected. The UUID for a saved chat acts as a bearer key and is kept in the browser. For shared or public use, configure account authentication, per-user authorization and encrypted transport and storage. Use the privacy dialog to delete the current or saved conversation. Text documents are processed in memory by default. Optional photo OCR uses a temporary file during extraction. Indic PDF output uses rendered text to preserve script shaping across readers.
