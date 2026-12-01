import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db"); os.environ["AI_API_KEY"] = ""
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
BILL = "Electricity bill. Amount due Rs. 1,250. Due date 25-12-2026. A late fee will apply after due date. Please pay before the due date."
SCAM = "Dear user your KYC will expire today. Share OTP immediately and click http://bit.ly/x to avoid account blocked."
def test_home_status():
    assert c.get("/").status_code == 200 and "ai_configured" in c.get("/api/status").json()
def test_analyze_save_delete():
    r = c.post("/api/analyze-text", json={"text": BILL, "save": True}).json(); a = r["analysis"]
    assert a["category"] == "Electricity bill" and "Rs. 1,250" in a["amounts"] and not a["dates"][0]["ambiguous"] and a["ai_used"] is False
    assert len(c.get("/api/documents").json()) == 1
    c.delete(f"/api/documents/{r['id']}"); assert c.get("/api/documents").json() == []
def test_ambiguous_date():
    assert c.post("/api/analyze-text", json={"text": "Pay by 05/06/2026."}).json()["analysis"]["dates"][0]["ambiguous"]
def test_scam():
    r = c.post("/api/scam-check", json={"text": SCAM}).json(); assert r["risk"] == "High" and "disclaimer" in r
def test_upload_validation():
    assert c.post("/api/documents", files={"file": ("a.exe", b"x")}).status_code == 400
    assert c.post("/api/documents", files={"file": ("bill.txt", BILL.encode())}, data={"save": "true"}).status_code == 200
def test_chat_confusion():
    i = c.post("/api/analyze-text", json={"text": BILL, "save": True}).json()["id"]
    r1 = c.post("/api/chat", json={"message": "I don't understand", "doc_id": i}).json()["reply"]
    r2 = c.post("/api/chat", json={"message": "I still don't understand", "doc_id": i}).json()["reply"]
    assert r1 != r2
    assert "late fee" in c.post("/api/chat", json={"message": "what if I ignore this", "doc_id": i}).json()["reply"].lower()
def test_tasks_reminders_wipe():
    t = c.post("/api/tasks", json={"title": "Pay bill"}).json()["id"]
    c.patch(f"/api/tasks/{t}"); assert c.get("/api/tasks").json()[0]["done"] == 1
    r = c.post("/api/reminders", json={"title": "Pay", "due_at": "2026-12-25T10:00"}).json()["id"]
    c.put(f"/api/reminders/{r}", json={"title": "Pay now", "due_at": "2026-12-24T10:00", "priority": "high"})
    assert c.get("/api/reminders").json()[0]["title"] == "Pay now"
    assert c.post("/api/reminders", json={"title": "x", "due_at": "bad"}).status_code == 400
    c.delete("/api/data"); assert c.get("/api/tasks").json() == [] and c.get("/api/reminders").json() == []
