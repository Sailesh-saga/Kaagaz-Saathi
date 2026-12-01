const LANGS={English:"en-IN",Telugu:"te-IN",Hindi:"hi-IN",Tamil:"ta-IN",Kannada:"kn-IN",Malayalam:"ml-IN",Bengali:"bn-IN",Marathi:"mr-IN"};
const NAV={English:["Home","Read","Talk","Scam","Documents","Tasks","Reminders","Settings"],Hindi:["होम","पढ़ें","बात करें","स्कैम","दस्तावेज़","कार्य","रिमाइंडर","सेटिंग"],Telugu:["హోమ్","చదవండి","మాట్లాడండి","స్కామ్","పత్రాలు","పనులు","రిమైండర్లు","సెట్టింగ్స్"]};
const IDS=["home","read","talk","scam","docs","tasks","rem","settings"];
let cur=null,lastReply="",current=null;
const $=id=>document.getElementById(id),esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function toast(m){const t=$("toast");t.textContent=m;t.style.display="block";setTimeout(()=>t.style.display="none",3500)}
async function api(u,o={}){try{const r=await fetch(u,o);const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.detail||"Something went wrong.");return j}catch(e){toast(e.message);throw e}}
const J=(m,b)=>({method:m,headers:{"Content-Type":"application/json"},body:JSON.stringify(b)});
Object.keys(LANGS).forEach(l=>$("lang").add(new Option(l,l)));
function buildNav(){const n=NAV[$("lang").value]||NAV.English;$("nav").innerHTML=IDS.map((id,i)=>`<button data-id="${id}" onclick="go('${id}')">${n[i]}</button>`).join("")}
$("lang").onchange=()=>{buildNav();localStorage.lang=$("lang").value;go(cur);$("voicenote").textContent=voiceMsg()};
function go(id){cur=id;IDS.forEach(i=>$(i).hidden=i!==id);document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.id===id));
 ({home:stats,docs:loadDocs,tasks:loadTasks,rem:loadRems,talk:()=>{$("ctx").textContent=current?"Talking about: "+current.name:"No document open - you can still ask general questions.";$("voicenote").textContent=voiceMsg()}})[id]?.()}
function voiceMsg(){const l=LANGS[$("lang").value];const v=speechSynthesis.getVoices().some(x=>x.lang.startsWith(l.split("-")[0]));
 return (window.SpeechRecognition||window.webkitSpeechRecognition?"":"Voice input not supported in this browser - please type. ")+(v?"":"No "+$("lang").value+" voice found on this device; speech may use another voice or be silent.")}
function speak(t){if(!$("rate"))return;speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang=LANGS[$("lang").value];u.rate=+$("rate").value;speechSynthesis.speak(u)}
function repeat(){lastReply?speak(lastReply):toast("Nothing to repeat yet")}
function listen(){const R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R)return toast("Voice input not supported here. Please type.");
 const r=new R();r.lang=LANGS[$("lang").value];$("mic").classList.add("listening");r.onresult=e=>{$("q").value=e.results[0][0].transcript;ask()};
 r.onerror=e=>toast(e.error==="not-allowed"?"Microphone permission denied.":"Could not hear you. Try again.");r.onend=()=>$("mic").classList.remove("listening");r.start()}
function quick(t){$("q").value=t;ask()}
async function ask(){const m=$("q").value.trim();if(!m)return;$("q").value="";$("log").innerHTML+=`<div class="me">${esc(m)}</div>`;
 const r=await api("/api/chat",J("POST",{message:m,doc_id:current?.id||null,language:$("lang").value,consent_ai:$("consent").checked,style:$("style").value}));
 lastReply=r.reply;$("log").innerHTML+=`<div class="bot">${esc(r.reply)}<div class="muted">${esc(r.note)}</div></div>`;if(r.mode==="ai"||true)speak(r.reply);$("log").scrollTop=1e9}
function clearChat(){$("log").innerHTML="";speechSynthesis.cancel()}
async function upload(){const f=$("file").files[0];if(!f)return toast("Please choose a file or take a photo first.");
 const fd=new FormData();fd.append("file",f);fd.append("language",$("lang").value);fd.append("consent_ai",$("consent").checked);fd.append("save",$("save").checked);
 $("progress").textContent="⏳ Uploading → reading text → analysing...";try{show(await api("/api/documents",{method:"POST",body:fd}))}catch(e){}$("progress").textContent=""}
async function pasteAnalyze(){const t=$("paste").value;if(!t.trim())return toast("Paste some text first.");
 try{show(await api("/api/analyze-text",J("POST",{text:t,language:$("lang").value,consent_ai:$("consent").checked,save:$("save").checked})))}catch(e){}}
function show(r){current={id:r.id,name:r.name};const a=r.analysis;let h=`<div class="card"><h3>${esc(a.category)} <span class="muted">(match: ${a.classification_confidence})</span></h3>`;
 if(r.ocr_confidence!=null)h+=`<p class="muted">Text reading confidence: ${r.ocr_confidence}%${r.ocr_confidence<60?" - LOW, please check the text below or retake a clearer photo":""}</p>`;
 h+=`<p><b>Summary:</b> ${esc(a.ai_summary||a.summary)}</p>`;h+=a.ai_used?`<p class="muted">Explained by AI (text was sent to the AI service).</p>`:`<p class="muted">Local analysis only - AI not used.</p>`;
 if(a.ai_error)h+=`<p class="warn">${esc(a.ai_error)}</p>`;
 h+=`<p><b>Urgency:</b> <span class="${a.urgency.label}">${a.urgency.label}</span> - ${esc(a.urgency.reasons.join(", "))}<br><span class="muted">${esc(a.urgency.note)}</span></p>`;
 h+=`<p><b>Dates:</b> ${a.dates.map(d=>`${esc(d.text)} ${d.ambiguous?"⚠️ "+esc(d.note):""}`).join("; ")||"none found"}</p><p><b>Amounts:</b> ${a.amounts.map(esc).join(", ")||"none found"}</p>`;
 if(a.scam.flags.length)h+=`<div class="warn">⚠️ Scam signals (${a.scam.risk}): ${a.scam.flags.map(f=>esc(f.flag)).join(", ")}. ${esc(a.scam.advice)}</div>`;
 h+=`<b>What to do:</b><ul>${a.actions.map(x=>`<li>${esc(x)} <button onclick='addTask(${JSON.stringify(x)})'>+ task</button></li>`).join("")||"<li>No clear action found.</li>"}</ul>`;
 h+=`<p>${a.dates.map(d=>`<button onclick='remFrom(${JSON.stringify(d.text)})'>⏰ Remind me: ${esc(d.text)}</button>`).join("")}</p>`;
 h+=`<button onclick="go('talk')">💬 Ask Saathi about this</button><button onclick='speak(${JSON.stringify(a.ai_summary||a.summary)})'>🔊 Listen to summary</button><button onclick="stopS()">⏹</button>`;
 h+=`<details><summary>Original text (what the paper actually says)</summary><div class="orig">${esc(r.text)}</div></details><p class="warn">High-stakes matters (money, legal, government): confirm with the official office.</p></div>`;
 if(!r.id)h+=`<p class="muted">Not saved. Tick "Save" and re-run to ask follow-up questions.</p>`;$("result").innerHTML=h}
function stopS(){speechSynthesis.cancel()}
function remFrom(t){go("rem");$("rt").value="Deadline "+t;toast("Pick the date & time, then press Add (you approve every reminder).")}
async function scamCheck(){const t=$("smsg").value;if(!t.trim())return toast("Paste a message first.");
 const r=await api("/api/scam-check",J("POST",{text:t,language:$("lang").value,consent_ai:$("consent").checked}));
 $("sres").innerHTML=`<div class="card"><h3>Risk: <span class="${r.risk==="High"?"High":"Medium"}">${esc(r.risk)}</span></h3>${r.flags.map(f=>`<p>⚠️ <b>${esc(f.flag)}</b> - ${esc(f.why)}<br><span class="orig">${esc(f.evidence)}</span></p>`).join("")}<p><b>Safe action:</b> ${esc(r.advice)}</p>${r.ai_opinion?`<p><b>AI opinion:</b> ${esc(r.ai_opinion)}</p>`:""}<p class="warn">${esc(r.disclaimer)}</p></div>`;speak(r.risk+". "+r.advice)}
async function loadDocs(){const d=await api("/api/documents?search="+encodeURIComponent($("dsearch").value));
 $("dlist").innerHTML=d.map(x=>`<div class="card"><b>${esc(x.name)}</b> - ${esc(x.category)} <span class="muted">${esc(x.created)}</span><br><button onclick="openDoc(${x.id})">Open</button><button class="danger" onclick="delDoc(${x.id})">Delete</button></div>`).join("")||'<p class="muted">No saved documents yet.</p>'}
async function openDoc(i){const d=await api("/api/documents/"+i);show({id:d.id,name:d.name,text:d.text,analysis:d.analysis});go("read")}
async function delDoc(i){if(confirm("Delete this document?")){await api("/api/documents/"+i,{method:"DELETE"});loadDocs()}}
async function loadTasks(){const t=await api("/api/tasks");$("tlist").innerHTML=t.map(x=>`<div class="card"><label><input type="checkbox" ${x.done?"checked":""} onchange="tog(${x.id})"> <span style="${x.done?"text-decoration:line-through":""}">${esc(x.title)}</span></label> <button class="danger" onclick="delTask(${x.id})">Remove</button></div>`).join("")||'<p class="muted">No tasks yet.</p>';window._t=t}
async function addTask(t){t=typeof t==="string"?t:$("newtask").value.trim();if(!t)return;await api("/api/tasks",J("POST",{title:t,doc_id:current?.id||null}));$("newtask").value="";toast("Task added");if(cur==="tasks")loadTasks()}
async function tog(i){await api("/api/tasks/"+i,{method:"PATCH"});loadTasks()}
async function delTask(i){await api("/api/tasks/"+i,{method:"DELETE"});loadTasks()}
function readTasks(){const p=(window._t||[]).filter(x=>!x.done).map(x=>x.title);speak(p.length?"Pending tasks: "+p.join(". "):"You have no pending tasks.")}
async function loadRems(){const r=await api("/api/reminders"),now=new Date().toISOString().slice(0,16);
 $("rlist").innerHTML=r.map(x=>`<div class="card"><label><input type="checkbox" ${x.done?"checked":""} onchange="remDone(${x.id})"> ${esc(x.title)}</label> - ${esc(x.due_at.replace("T"," "))} (${esc(x.priority)}) ${!x.done&&x.due_at<now?'<b class="High">OVERDUE</b>':""} <button onclick="editRem(${x.id},${JSON.stringify(x.title).replace(/"/g,"&quot;")},'${x.due_at}','${x.priority}')">Edit</button><button class="danger" onclick="delRem(${x.id})">Delete</button></div>`).join("")||'<p class="muted">No reminders yet.</p>'}
async function addRem(){if(!$("rt").value||!$("rd").value)return toast("Enter a title and date/time.");await api("/api/reminders",J("POST",{title:$("rt").value,due_at:$("rd").value,priority:$("rp").value}));$("rt").value="";loadRems();if(Notification.permission==="default")Notification.requestPermission()}
async function editRem(i,t,d,p){const nt=prompt("Title",t);if(nt===null)return;const nd=prompt("Date/time (YYYY-MM-DDTHH:MM)",d);if(!nd)return;await api("/api/reminders/"+i,J("PUT",{title:nt,due_at:nd,priority:p}));loadRems()}
async function remDone(i){await api("/api/reminders/"+i,{method:"PATCH"});loadRems()}
async function delRem(i){await api("/api/reminders/"+i,{method:"DELETE"});loadRems()}
const fired=new Set();setInterval(async()=>{try{const r=await (await fetch("/api/reminders")).json(),now=new Date().toISOString().slice(0,16);
 r.filter(x=>!x.done&&x.due_at<=now&&!fired.has(x.id)).forEach(x=>{fired.add(x.id);toast("⏰ Reminder: "+x.title);speak("Reminder: "+x.title);if(Notification.permission==="granted")new Notification("Kaagaz Saathi",{body:x.title})})}catch(e){}},30000);
async function stats(){const [d,t,r]=await Promise.all([api("/api/documents"),api("/api/tasks"),api("/api/reminders")]);
 $("stats").innerHTML=`<b>Your progress</b><br>Documents saved: ${d.length} · Tasks done: ${t.filter(x=>x.done).length}/${t.length} · Reminders tracked: ${r.length}`}
function pref(){document.body.classList.toggle("big",$("big").checked);document.body.classList.toggle("contrast",$("contrast").checked);localStorage.big=$("big").checked?1:"";localStorage.contrast=$("contrast").checked?1:""}
async function wipe(){if(confirm("Delete ALL documents, tasks, reminders and chats? This cannot be undone.")){await api("/api/data",{method:"DELETE"});current=null;toast("All data deleted.")}}
(async()=>{$("big").checked=!!localStorage.big;$("contrast").checked=!!localStorage.contrast;pref();if(localStorage.lang)$("lang").value=localStorage.lang;buildNav();go("home");
 const s=await api("/api/status");$("banner").innerHTML=(s.ai_configured?"":'<div class="warn">AI is not configured: running with local features only (see README to add an API key).</div>')+(s.ocr_available?"":'<div class="warn">Tesseract OCR not found: photos cannot be read. Pasted text, TXT and text PDFs still work.</div>')})();
