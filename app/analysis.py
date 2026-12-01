"""Local rule-based analysis: classification, dates, amounts, urgency, scam signals, actions."""
import re
CATS = {
 "Bank document": ["bank","kyc","account","ifsc","upi","debit","credit"],
 "Electricity bill": ["electricity","units consumed","discom","meter","kwh","power supply"],
 "Government notice": ["government","department","scheme","collector","panchayat","ministry","notice"],
 "Aadhaar-related": ["aadhaar","uidai"], "Ration card": ["ration"],
 "School circular": ["school","circular","parents","students","principal"],
 "Medical document": ["hospital","patient","prescription","doctor","diagnosis"],
 "Insurance document": ["insurance","policy no","premium","insured"],
 "Loan document": ["loan","emi","installment","outstanding"],
 "Legal notice": ["legal notice","court","advocate","hereby","tribunal"],
 "Job offer": ["offer letter","salary","joining","employment"],
 "Receipt": ["receipt","paid","transaction id"],
}
def classify(t):
    l = t.lower(); best, n = "Other / unknown", 0
    for c, kw in CATS.items():
        k = sum(w in l for w in kw)
        if k > n: best, n = c, k
    return best, ("high" if n >= 3 else "medium" if n == 2 else "low")
def ctx(t, i): return t[max(0, i-60):i+40].replace("\n", " ").strip()
def dates(t):
    out = []
    for m in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", t):
        a, b = int(m[1]), int(m[2])
        amb = a <= 12 and b <= 12 and a != b
        out.append({"text": m[0], "ambiguous": amb, "note": "Day/month order unclear - please confirm" if amb else "", "context": ctx(t, m.start())})
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+(\d{4})\b", t, re.I):
        out.append({"text": m[0], "ambiguous": False, "note": "", "context": ctx(t, m.start())})
    return out
def amounts(t):
    return [m[0].strip() for m in re.finditer(r"(?:Rs\.?|INR|₹)\s?[\d,]+(?:\.\d+)?", t, re.I)]
def sentences(t): return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", t) if len(s.strip()) > 3]
def actions(t):
    return [s for s in sentences(t) if re.search(r"\b(must|should|required|submit|pay|visit|bring|before|last date|kindly|please)\b", s, re.I)][:8]
def urgency(t, ds):
    l = t.lower(); why = [w for w in ["disconnect","suspend","penalty","late fee","final notice","last date","due date","legal action","blocked","overdue"] if w in l]
    if not t.strip(): return {"label": "Unknown", "reasons": ["No text"], "note": "Cannot judge."}
    n = len(why) + (1 if ds else 0)
    return {"label": "High" if n >= 3 else "Medium" if n >= 1 else "Low", "reasons": why or ["No deadline or penalty words found"],
            "note": "Based on keywords only; alarming words alone do not prove legal urgency. Verify with the official source."}
SCAM = [
 (r"\botp\b|one.time password", "Asks for/mentions OTP", "Real banks never ask you to share OTPs."),
 (r"\b(pin|password|cvv)\b", "Asks for PIN/password/CVV", "No genuine service asks for these."),
 (r"kyc.{0,40}(expire|update|suspend|block)|update.{0,20}kyc", "KYC pressure", "Fake KYC messages are a common fraud."),
 (r"(account|card|sim).{0,30}(block|suspend|close)", "Account-blocking threat", "Threats are used to create panic."),
 (r"arrest|police|cbi|customs", "Arrest/authority threat", "Fraudsters impersonate officials."),
 (r"lottery|congratulations|you have won|reward|prize|cashback", "Reward/lottery claim", "Unexpected prizes are usually scams."),
 (r"https?://\S+|bit\.ly|tinyurl", "Contains a link", "Do not open links in unexpected messages."),
 (r"anydesk|teamviewer|quicksupport|install.{0,20}app|apk", "Asks to install app / remote access", "This gives fraudsters control of your phone."),
 (r"send.{0,20}(rs|₹|money)|transfer.{0,30}(verify|unlock)|collect request|pay.{0,10}to (receive|verify)", "Asks you to send money to verify/receive", "You never pay to receive money."),
 (r"immediately|within \d+ ?(hours|hrs|minutes)|urgent|today only|expire today", "Urgency pressure", "Pressure stops you from thinking."),
 (r"disconnect.{0,40}(tonight|today|9)", "Electricity disconnection threat", "Verify on the official provider website/app."),
]
def scam(t):
    flags = [{"flag": f, "why": w, "evidence": ctx(t, m.start())} for p, f, w in SCAM if (m := re.search(p, t, re.I))]
    n = len(flags)
    return {"risk": "High" if n >= 3 else "Medium" if n == 2 else "Low signals" if n == 1 else "No signals found", "flags": flags,
            "advice": "Do not share OTP/PIN, do not click links or install apps. Call the official number printed on your card/bill/website." if n else "No known signals found, but this does not prove the message is genuine.",
            "disclaimer": "Scam checks cannot guarantee that a message is genuine. Verify through the official bank, organization, or service."}
def analyze(t):
    cat, conf = classify(t); ds = dates(t)
    return {"category": cat, "classification_confidence": conf, "dates": ds, "amounts": amounts(t), "urgency": urgency(t, ds),
            "scam": scam(t), "actions": actions(t), "summary": " ".join(sentences(t)[:3])[:400] or "No readable text.", "ai_used": False}
