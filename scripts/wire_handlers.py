"""Patch click/change/submit handlers in app.js for API calls."""
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "carepulse-ui" / "app.js"
text = path.read_text(encoding="utf-8")

reps = []

# logout case stays (async ok)
# fault
reps.append(
    (
        "case'fault':ops.fault=v;recordFault();log(v==='None'?'INFO':'WARN',`Preview scenario: ${v}`);render();break;",
        "case'fault':ops.fault=v;CarePulseAPI.fault(v).then(async()=>{recordFault();log(v==='None'?'INFO':'WARN',`Fault scenario: ${v}`);applyMetrics(await CarePulseAPI.metrics());render()}).catch(err=>toast(err.message));break;",
    )
)
reps.append(
    (
        "case'starttest':start();break;",
        "case'starttest':start();break;",
    )
)
reps.append(
    (
        "case'stoptest':stop();break;",
        "case'stoptest':stop();break;",
    )
)
reps.append(
    (
        "case'scale':if(!ops.running){toast('Start a test to adjust replicas');break}if(lab.auto){toast('Switch to Manual mode before starting a test');break}scaleTo(ops.replicas+Number(v),'Manual adjustment');render();break;",
        "case'scale':if(!ops.running){toast('Start a test to adjust replicas');break}if(lab.auto){toast('Switch to Manual mode in Lab Settings');break}scaleTo(ops.replicas+Number(v),'Manual adjustment');break;",
    )
)
reps.append(
    (
        "case'restorelab':if(!ops.running){lab={...labDefaults};Object.assign(ops,{rate:lab.rate,duration:lab.duration,workload:lab.workload,replicas:lab.min});saveLab();render();toast('Lab defaults restored')}break;",
        "case'restorelab':if(!ops.running){CarePulseAPI.restoreLab().then(cfg=>{lab={auto:cfg.auto,min:cfg.min,max:cfg.max,target:cfg.target,cooldown:cfg.cooldown,rate:cfg.rate,duration:cfg.duration,workload:cfg.workload};Object.assign(ops,{rate:lab.rate,duration:lab.duration,workload:lab.workload,replicas:lab.min});render();toast('Lab defaults restored')}).catch(err=>toast(err.message))}break;",
    )
)
reps.append(
    (
        "case'reset':if(confirm('Reset all fictional browser-local records and messages?')){db=structuredClone(seed);selected=db.patients[0].id;persist();render();toast('Demo data reset')}break;",
        "case'reset':if(confirm('Reset all fictional database records and messages?')){CarePulseAPI.resetDemo().then(async()=>{await refreshDb();selected=db.patients[0]?.id||selected;render();toast('Demo data reset')}).catch(err=>toast(err.message))}break;",
    )
)
reps.append(
    (
        "case'toggle':db.settings[v]=!db.settings[v];persist();render();toast('Preview preference saved');break;",
        "case'toggle':db.settings[v]=!db.settings[v];CarePulseAPI.putSettings(db.settings).then(()=>{render();toast('Preference saved')}).catch(err=>toast(err.message));break;",
    )
)

# appointment status change
reps.append(
    (
        "if(el.dataset.appointment){if(!signedIn||currentUser.role!=='doctor')return;db.appointments.find(a=>a.id===el.dataset.appointment).status=el.value;persist();render();toast('Appointment status updated locally');return}",
        "if(el.dataset.appointment){if(!signedIn||currentUser.role!=='doctor')return;const id=el.dataset.appointment,status=el.value;CarePulseAPI.updateAppointment(id,status).then(async()=>{await refreshDb();render();toast('Appointment status updated')}).catch(err=>toast(err.message));return}",
    )
)

# lab settings change
reps.append(
    (
        "case'lab-auto':case'lab-min':case'lab-max':case'lab-target':case'lab-cooldown':if(!ops.running&&currentUser?.role==='admin'){let key=el.id.slice(4);lab[key]=key==='auto'?el.value==='Automatic':Number(el.value);if(lab.max<lab.min){if(key==='min')lab.max=lab.min;else lab.min=lab.max}ops.replicas=Math.max(lab.min,Math.min(lab.max,ops.replicas));saveLab();render();toast('Lab policy saved')}break;",
        "case'lab-auto':case'lab-min':case'lab-max':case'lab-target':case'lab-cooldown':if(!ops.running&&currentUser?.role==='admin'){let key=el.id.slice(4);lab[key]=key==='auto'?el.value==='Automatic':Number(el.value);if(lab.max<lab.min){if(key==='min')lab.max=lab.min;else lab.min=lab.max}CarePulseAPI.putLabSettings({auto:lab.auto,min:lab.min,max:lab.max,target:lab.target,cooldown:lab.cooldown}).then(()=>{ops.replicas=Math.max(lab.min,Math.min(lab.max,ops.replicas));render();toast('Lab policy saved')}).catch(err=>toast(err.message))}break;",
    )
)

# message + modal submit
old_submit = (
    "document.addEventListener('submit',e=>{if(!['modal-form','message-form'].includes(e.target.getAttribute('id')))return;e.preventDefault();let data=Object.fromEntries(new FormData(e.target));"
    "if(e.target.getAttribute('id')==='message-form'){if(!signedIn||!['patient','doctor'].includes(currentUser.role)||!data.message.trim())return;"
    "if(currentUser.role==='patient'||messageIndex<0)portalMessages().push({id:crypto.randomUUID?crypto.randomUUID():String(Date.now()),patientId:'10045872',from:currentUser.role,text:data.message.trim(),time:new Date().toISOString(),read:false});"
    "else db.threads[messageIndex].messages.push({text:data.message.trim(),me:true});persist();audit('Message sent','Allowed',currentUser.label);render();toast('Message saved · available to recipient in this browser');return}"
    "if(!signedIn||currentUser.role!=='doctor')return;let kind=e.target.dataset.kind;const date=new Date().toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'});"
    "if(kind==='record'){api.saveRecord({...data,id:data.id||`R-${Date.now()}`,date,author:'Dr. E. Carter'});log('INFO',`UI preview: browser-local record saved (no API request)`);audit('Clinical record saved','Allowed',currentUser.label);toast('Record saved to browser storage')}"
    "else if(kind==='patient'){api.savePatient({...data,id:String(Date.now()),status:'Active',last:'New patient',allergies:'None recorded',medications:'None recorded',age:Math.max(0,Number(data.age))});toast('Patient added locally')}"
    "else if(kind==='appointment'){const [h,m]=data.time.split(':').map(Number);api.saveAppointment({...data,id:`A-${Date.now()}`,time:`${h%12||12}:${String(m).padStart(2,'0')} ${h>=12?'PM':'AM'}`,status:'Confirmed'});const [y,mo,d]=data.date.split('-').map(Number);year=y;month=mo-1;day=d;toast('Appointment scheduled locally')}"
    "$('#modal').close();render()});"
)
new_submit = (
    "document.addEventListener('submit',async e=>{if(!['modal-form','message-form'].includes(e.target.getAttribute('id')))return;e.preventDefault();let data=Object.fromEntries(new FormData(e.target));"
    "if(e.target.getAttribute('id')==='message-form'){if(!signedIn||!['patient','doctor'].includes(currentUser.role)||!data.message.trim())return;"
    "try{const threadId=(currentUser.role==='doctor'&&messageIndex>=0)?db.threads[messageIndex]?.id:null;await CarePulseAPI.sendMessage(data.message.trim(),threadId??null);await refreshDb();render();toast('Message sent')}catch(err){toast(err.message)}return}"
    "if(!signedIn||currentUser.role!=='doctor')return;let kind=e.target.dataset.kind;"
    "try{if(kind==='record'){await api.saveRecord({...data,id:data.id||null});await refreshDb();toast('Record saved')}"
    "else if(kind==='patient'){await api.savePatient({name:data.name,age:Math.max(0,Number(data.age)),sex:data.sex,dob:data.dob,email:data.email,phone:data.phone,city:data.city,conditions:data.conditions,allergies:'None recorded',medications:'None recorded'});await refreshDb();toast('Patient added')}"
    "else if(kind==='appointment'){await api.saveAppointment({patient:data.patient,date:data.date,time:data.time,reason:data.reason});const [y,mo,d]=data.date.split('-').map(Number);year=y;month=mo-1;day=d;await refreshDb();toast('Appointment scheduled')}"
    "$('#modal').close();render()}catch(err){toast(err.message||'Save failed')}});"
)

if old_submit not in text:
    print("SUBMIT NOT FOUND")
else:
    text = text.replace(old_submit, new_submit, 1)
    print("submit replaced")

# messages mark read via API
text = text.replace(
    "if(page==='messages'&&(currentUser.role==='patient'||messageIndex<0)){portalMessages().filter(m=>m.from!==currentUser.role&&!m.read).forEach(m=>m.read=true);persist()}",
    "if(page==='messages'&&(currentUser.role==='patient'||messageIndex<0)){CarePulseAPI.markRead().then(()=>{portalMessages().filter(m=>m.from!==currentUser.role&&!m.read).forEach(m=>m.read=true)}).catch(()=>{})}",
)

# history export button - add to report detail via small note already there; add export in report view
# Add export action in history when viewing - patch report button area in click handler
if "case'export':" not in text:
    text = text.replace(
        "case'report':reportId=v;render();break;",
        "case'report':reportId=v;render();break;case'export':{const a=document.createElement('a');a.href=CarePulseAPI.exportTestUrl(v);a.download=`carepulse-test-${v}.json`;const t=CarePulseAPI.token();fetch(a.href,{headers:{Authorization:'Bearer '+t}}).then(r=>r.blob()).then(b=>{const u=URL.createObjectURL(b);a.href=u;a.click();URL.revokeObjectURL(u)}).catch(err=>toast(err.message));break}",
    )
    # Add export button in reportDetail title actions - find reportDetail return card
    text = text.replace(
        "function reportDetail(r){return card('Test results · '+esc(new Date(r.started).toLocaleString()),",
        "function reportDetail(r){return card('Test results · '+esc(new Date(r.started).toLocaleString())+` ${btn('Export JSON',`export:${r.id}`,'file')}`,",
    )
    print("export added")

for old, new in reps:
    if old not in text:
        print("MISSING:", old[:70])
    else:
        text = text.replace(old, new, 1)
        print("OK:", old[:50])

# Fix resource labels synthetic -> measured
text = text.replace("Synthetic percentages", "Measured container stats")
text = text.replace("'Requests / sec · preview'", "'Requests / sec'")
text = text.replace("'Milliseconds · preview'", "'Milliseconds'")
text = text.replace("pill('Synthetic results','blue')", "pill('Measured results','green')")
text = text.replace("pill('Preview','blue')", "pill('Live','green')")

# security page note
text = text.replace(
    "<b>Security preview:</b> these controls run in the browser and can be bypassed. Server-side authorization, secure sessions and tamper-resistant audit storage are required for real deployment.",
    "<b>Server-backed security:</b> authentication uses Argon2 + JWT; authorization is enforced by the API. This remains a fictional local demo — not HIPAA compliant or production-ready.",
)

path.write_text(text, encoding="utf-8")
print("wrote", path.stat().st_size)
