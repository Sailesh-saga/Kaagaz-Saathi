# Kaagaz Saathi — "Understand your papers. Know what to do. In your own language."

A voice-first helper that explains official papers/messages, flags scams, and makes tasks and reminders.

## Run it in ~10 minutes (Windows 10/11)
1. **Install Python 3.11+** from python.org (tick **"Add Python to PATH"**).
2. *(Optional, for photos/scans)* Install **Tesseract OCR**: https://github.com/UB-Mannheim/tesseract/wiki — default path is `C:\Program Files\Tesseract-OCR`. If it is not found, put `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `.env`.

3. Unzip the project, open the folder in VS Code → Terminal (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --port 8000
```
4. Open **http://127.0.0.1:8000** in Chrome or Edge. (Or just double-click `run.bat`.)

## Without AI (works out of the box)
Leave `AI_API_KEY` empty. You still get OCR, classification, date/amount extraction, urgency, scam rules, tasks, reminders, local follow-up answers. The app clearly shows "AI not used".

## With AI
Edit `.env` (never share it): `AI_API_KEY=...`, optionally `AI_BASE_URL` (any OpenAI-compatible provider) and `AI_MODEL`. Restart. AI is used only when you tick the **consent** box on the Read page. The key stays on the server.

## Tests
```powershell
python -m pytest -q
```

## How to use
- **Read**: upload/photograph a JPG/PNG/PDF/TXT or paste text → category, summary, urgency, dates (ambiguous dates are flagged for you to confirm), amounts, actions. Use **+ task** and **⏰ Remind me** (you approve each).
- **Talk**: type or press 🎤 (Chrome/Edge). Replies are spoken; use Repeat/Stop/Speed. Saying "I don't understand" gives a *different* explanation each time (simple words → example → steps → short).
- **Scam**: paste a message. Try `samples/scam_otp.txt`. Sample bill: `samples/electricity_bill.txt` (paste its text).
- **Documents / Tasks / Reminders / Settings**: search, delete, tick off, edit; large text, high contrast; **Delete ALL my data**.

## Troubleshooting
- *"Tesseract not found"* → step 2. *Port busy* → use `--port 8001`. *Mic not working* → use Chrome/Edge, allow the microphone, use localhost.
- No Telugu/Tamil voice → install the language voice in Windows Settings → Time & Language → Speech.

## Known limitations (honest list)
- NOT included in this version: guided form filling, document comparison, reply assistant, scam practice, nearby help finder, family assist, "highlight on image", multi-page crop/rotate. Only the features above exist.
- Scanned PDFs must be uploaded as photos. Reminders only alert while the page is open.
- Local classification/scam rules are keyword-based and can be wrong; they never prove a message is genuine. Only English/Hindi/Telugu navigation labels are translated; AI replies follow the chosen language. Voice languages depend on your browser/OS. Not tested on all languages or devices.
