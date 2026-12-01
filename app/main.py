import io, os, json, re
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
def load_env():
    p = Path(".env")
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip())
load_env()
from app import db, ai, analysis
app = FastAPI(title="Kaagaz Saathi")
db.init()
OK_EXT = {"png", "jpg", "jpeg", "webp", "pdf", "txt"}

def extract(name, data):
    ext = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if ext not in OK_EXT: raise HTTPException(400, "Unsupported file type. Use PNG, JPG, PDF or TXT.")
    if len(data) > int(os.environ.get("MAX_UPLOAD_MB", 8)) * 1048576: raise HTTPException(400, "File too large.")
    if ext == "txt": return data.decode("utf8", "ignore"), None
    if ext == "pdf":
        try:
            from pypdf import PdfReader
            t = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        except Exception: raise HTTPException(400, "Could not read this PDF.")
        if len(t.strip()) > 20: return t, None
        raise HTTPException(422, "This looks like a scanned PDF. Please upload each page as a photo (JPG/PNG) instead.")
    try:
        import pytesseract
        from PIL import Image, ImageOps
        if os.environ.get("TESSERACT_CMD"): pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
        im = ImageOps.autocontrast(ImageOps.grayscale(Image.open(io.BytesIO(data))))
        d = pytesseract.image_to_data(im, output_type=pytesseract.Output.DICT)
        words = [float(c) for w, c in zip(d["text"], d["conf"]) if w.strip() and float(c) >= 0]
        return pytesseract.image_to_string(im), (round(sum(words) / len(words)) if words else 0)
    except Exception as e:
        raise HTTPException(500, "Text reading (OCR) failed. Is Tesseract installed? See README. (" + type(e).__name__ + ")")

def full_analysis(text, lang, consent):
    a = analysis.analyze(text)
    if consent and ai.configured() and text.strip():
        try:
            a["ai_summary"] = ai.ask([{"role": "user", "content": f"Language: {lang}. In 4 short lines say: what this is, what it wants, deadline/amount, next step.\n<document>\n{text[:6000]}\n</document>"}])
            a["ai_used"] = True
        except Exception: a["ai_error"] = "AI service unavailable; showing local analysis."
    return a

class TextIn(BaseModel):
    text: str; language: str = "English"; consent_ai: bool = False; save: bool = False; name: str = "Pasted text"
def store(name, text, conf, b):
    a = full_analysis(text, b.language, b.consent_ai); out = {"name": name, "text": text, "ocr_confidence": conf, "analysis": a}
    if b.save:
        out["id"] = db.ex("INSERT INTO documents(name,category,text,analysis) VALUES(?,?,?,?)", (name, a["category"], text, json.dumps(a)))
    return out
@app.post("/api/analyze-text")
def analyze_text(b: TextIn):
    if not b.text.strip(): raise HTTPException(400, "Please enter some text.")
    return store(b.name, b.text, None, b)
@app.post("/api/documents")
async def upload(file: UploadFile = File(...), language: str = Form("English"), consent_ai: bool = Form(False), save: bool = Form(False)):
    name = os.path.basename(file.filename or "file")
    text, conf = extract(name, await file.read())
    if not text.strip(): raise HTTPException(422, "No readable text found. Try a clearer, well-lit photo.")
    return store(name, text, conf, TextIn(text=text, language=language, consent_ai=consent_ai, save=save))
@app.get("/api/documents")
def docs(search: str = ""):
    return db.q("SELECT id,name,category,created FROM documents WHERE name LIKE ? OR category LIKE ? OR text LIKE ? ORDER BY id DESC", (f"%{search}%",) * 3)
@app.get("/api/documents/{i}")
def doc(i: int):
    d = db.q("SELECT * FROM documents WHERE id=?", (i,), True)
    if not d: raise HTTPException(404, "Document not found")
    d["analysis"] = json.loads(d["analysis"]); return d
@app.delete("/api/documents/{i}")
def del_doc(i: int):
    for t in ("tasks", "chat"): db.ex(f"DELETE FROM {t} WHERE doc_id=?", (i,))
    db.ex("DELETE FROM documents WHERE id=?", (i,)); return {"ok": True}
@app.delete("/api/data")
def wipe():
    for t in ("documents", "tasks", "reminders", "chat"): db.ex(f"DELETE FROM {t}")
    return {"ok": True}
class ScamIn(BaseModel):
    text: str; language: str = "English"; consent_ai: bool = False
@app.post("/api/scam-check")
def scam_check(b: ScamIn):
    r = analysis.scam(b.text)
    if b.consent_ai and ai.configured():
        try: r["ai_opinion"] = ai.ask([{"role": "user", "content": f"Language: {b.language}. Is this message likely a scam? Give 3 short lines and a safe action. Never say it is definitely genuine.\n<message>\n{b.text[:3000]}\n</message>"}])
        except Exception: r["ai_error"] = "AI unavailable; showing rule-based result."
    return r

CONFUSED = re.compile(r"don'?t understand|again|confus|simply|simple|what does .* mean|samajh", re.I)
class ChatIn(BaseModel):
    message: str; doc_id: int | None = None; language: str = "English"; consent_ai: bool = False; style: str = "Friendly"
@app.post("/api/chat")
def chat(b: ChatIn):
    d = db.q("SELECT * FROM documents WHERE id=?", (b.doc_id,), True) if b.doc_id else None
    text = d["text"] if d else ""; a = analysis.analyze(text) if text else None
    hist = db.q("SELECT role,content FROM chat WHERE doc_id IS ? ORDER BY id DESC LIMIT 8", (b.doc_id,))[::-1]
    confused = sum(1 for h in hist if h["role"] == "user" and CONFUSED.search(h["content"])) + (1 if CONFUSED.search(b.message) else 0)
    db.ex("INSERT INTO chat(doc_id,role,content) VALUES(?,?,?)", (b.doc_id, "user", b.message))
    mode = "local"
    if b.consent_ai and ai.configured():
        try:
            styles = ["simple words", "a real-life example", "numbered steps", "very short"]
            hint = f"The user is confused; re-explain using {styles[(confused-1) % 4]}, differently from before. " if CONFUSED.search(b.message) else ""
            reply = ai.ask(hist + [{"role": "user", "content": f"Language: {b.language}. Style: {b.style}. {hint}\n<document>\n{text[:6000] or '(none)'}\n</document>\nQuestion: {b.message}"}]); mode = "ai"
        except Exception: reply = local_reply(b.message, a, confused)
    else: reply = local_reply(b.message, a, confused)
    db.ex("INSERT INTO chat(doc_id,role,content) VALUES(?,?,?)", (b.doc_id, "assistant", reply))
    return {"reply": reply, "mode": mode, "note": "" if mode == "ai" else "AI is off or not consented, so this answer comes from simple local rules."}
def local_reply(m, a, confused):
    if not a: return "Please open or upload a document first, then ask me about it."
    l = m.lower()
    if re.search(r"ignore|miss|late", l):
        s = [x for x in analysis.sentences(a["summary"] + " " + " ".join(d["context"] for d in a["dates"])) if re.search("penalt|fee|disconnect|block", x, re.I)]
        return "The document states: " + " ".join(s) if s else "The document does not clearly state what happens if you ignore it. I cannot guess - please confirm with the official office."
    if re.search(r"where|written", l): return "Key lines: " + " | ".join(a["actions"][:3] or [a["summary"]])
    if re.search(r"important|only", l):
        return f"Type: {a['category']}. Dates: {', '.join(x['text'] for x in a['dates']) or 'none found'}. Amounts: {', '.join(a['amounts']) or 'none found'}. Urgency: {a['urgency']['label']}."
    if confused:
        return ["Simple words: this is a " + a["category"].lower() + ". " + a["summary"][:160],
                "Example: like a letter from a shop asking you to settle a bill by a date. Dates: " + (", ".join(x['text'] for x in a['dates']) or "none found"),
                ("Steps: " + " ".join(f"{i+1}) {s}" for i, s in enumerate(a["actions"][:4]))) if a["actions"] else "No clear steps found.",
                f"Short: {a['category']}, urgency {a['urgency']['label']}."][(confused - 1) % 4]
    if re.search(r"\bdo\b|next|step", l): return "You should: " + " | ".join(a["actions"][:4] or ["No clear action found in the text."])
    return a["summary"]

class TaskIn(BaseModel):
    title: str; doc_id: int | None = None
@app.get("/api/tasks")
def tasks(): return db.q("SELECT * FROM tasks ORDER BY done,id DESC")
@app.post("/api/tasks")
def add_task(b: TaskIn): return {"id": db.ex("INSERT INTO tasks(doc_id,title) VALUES(?,?)", (b.doc_id, b.title))}
@app.patch("/api/tasks/{i}")
def toggle(i: int): db.ex("UPDATE tasks SET done=1-done WHERE id=?", (i,)); return {"ok": True}
@app.delete("/api/tasks/{i}")
def del_task(i: int): db.ex("DELETE FROM tasks WHERE id=?", (i,)); return {"ok": True}
class RemIn(BaseModel):
    title: str; due_at: str; priority: str = "medium"
@app.get("/api/reminders")
def rems(): return db.q("SELECT * FROM reminders ORDER BY done,due_at")
@app.post("/api/reminders")
def add_rem(b: RemIn):
    if not re.match(r"\d{4}-\d{2}-\d{2}", b.due_at): raise HTTPException(400, "Invalid date/time.")
    return {"id": db.ex("INSERT INTO reminders(title,due_at,priority) VALUES(?,?,?)", (b.title, b.due_at, b.priority))}
@app.put("/api/reminders/{i}")
def edit_rem(i: int, b: RemIn): db.ex("UPDATE reminders SET title=?,due_at=?,priority=? WHERE id=?", (b.title, b.due_at, b.priority, i)); return {"ok": True}
@app.patch("/api/reminders/{i}")
def done_rem(i: int): db.ex("UPDATE reminders SET done=1-done WHERE id=?", (i,)); return {"ok": True}
@app.delete("/api/reminders/{i}")
def del_rem(i: int): db.ex("DELETE FROM reminders WHERE id=?", (i,)); return {"ok": True}
@app.get("/api/status")
def status():
    ocr = True
    try:
        import pytesseract
        if os.environ.get("TESSERACT_CMD"): pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
        pytesseract.get_tesseract_version()
    except Exception: ocr = False
    return {"ai_configured": ai.configured(), "ocr_available": ocr}
@app.get("/")
def index(): return FileResponse("static/index.html")
app.mount("/static", StaticFiles(directory="static"), name="static")
