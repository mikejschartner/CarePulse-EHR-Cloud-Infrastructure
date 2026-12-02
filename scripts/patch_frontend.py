"""Patch carepulse-ui/app.js to use CarePulseAPI while preserving UI markup."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
app_path = ROOT / "carepulse-ui" / "app.js"
text = app_path.read_text(encoding="utf-8")

replacements = [
    (
        "// UI-only prototype. Replace the local data adapter with your FastAPI client.",
        "// Connected to CarePulse FastAPI backend via CarePulseAPI.",
    ),
    (
        "CarePulse EHR · Fictional data · UI prototype · Not for clinical use",
        "CarePulse EHR · Fictional data · Local demo · Not for clinical use · Not HIPAA compliant",
    ),
    (
        "Local UI preview<br><span>All records are fictional</span>",
        "Local connected demo<br><span>All records are fictional</span>",
    ),
    (
        "Frontend preview only. No real patient data or server-side authentication.",
        "Local FastAPI authentication · Fictional data only · Not for clinical use.",
    ),
    (
        "<b>UI preview mode</b> · Traffic, container health and diagnostic values are synthetic. No actual requests or Docker commands are executed. Connect a local monitoring API to enable real testing.",
        "<b>Live infrastructure lab</b> · Metrics and traffic are measured from the local Docker stack. Docker socket is never exposed to the browser.",
    ),
    (
        "note('Records saved here persist in this browser only. Connect the API adapter to your backend for real database writes.')+",
        "note('Records are stored in the local PostgreSQL database. Fictional clinical content only.')+",
    ),
    (
        "Fictional data only · Saves to browser storage.",
        "Fictional data only · Saves to PostgreSQL via API.",
    ),
    (
        "Reset the browser-local patient records, appointments and messages to the original fictional sample data.",
        "Reset fictional patient records, appointments and messages in the local database.",
    ),
    (
        "Preview preference only; no system notifications sent",
        "Stored preference on the server",
    ),
    (
        "Preview preference only; no reminders sent",
        "Stored preference on the server",
    ),
]

for old, new in replacements:
    if old not in text:
        print("MISSING:", old[:80])
    else:
        text = text.replace(old, new)
        print("OK:", old[:60])

# Replace auth + security + ops persistence block with API-backed versions.
# We inject bootstrap helpers after the seed constant and rewrite critical runtime pieces via appended override file approach.
marker = "// Frontend demo only. Replace this adapter with server-side authentication and authorization."
if marker not in text:
    raise SystemExit("auth marker missing")

# Keep demo password/accounts for autofill UI, but replace auth object and security localStorage with API.
old_auth_block_start = marker
# Find start and leave demo accounts; replace from SECURITY_KEY through auth object.

inject = r'''
// Server-backed session + data store. UI markup unchanged.
const demoPassword='CarePulseDemo2026!';
const demoAccounts=[{email:'elena.carter@example.test',name:'Dr. Elena Carter',role:'doctor',label:'Physician',home:'dashboard',photo:'assets/doctor.webp'},{email:'lucas.bennett@example.test',name:'Lucas Bennett',role:'patient',label:'Patient',home:'portal',patientId:'10045872',photo:'assets/patient.webp'},{email:'admin@example.test',name:'Alex Morgan',role:'admin',label:'System administrator',home:'operations'}];
let securityState={events:[],attempts:0,until:0};
function saveSecurity(){}
function audit(){/* server records sanitized audit events */}
function lockSeconds(){return Math.max(0,Math.ceil((securityState.until-Date.now())/1000))}
const auth={
  login:async(email,password)=>{
    const res=await CarePulseAPI.login(email,password);
    CarePulseAPI.setToken(res.access_token);
    const u=res.user;
    return {email:u.email,name:u.name,role:u.role,label:u.label,home:u.home,photo:u.photo,patientId:u.patient_id};
  },
  session:async()=>{
    if(!CarePulseAPI.token())return null;
    try{
      const u=await CarePulseAPI.me();
      return {email:u.email,name:u.name,role:u.role,label:u.label,home:u.home,photo:u.photo,patientId:u.patient_id};
    }catch{CarePulseAPI.setToken(null);return null}
  },
  store:()=>{},
  clear:()=>CarePulseAPI.setToken(null)
};
async function refreshDb(){
  if(!currentUser)return;
  try{
    if(currentUser.role==='doctor'){
      const [patients,records,appointments,messages,settings,billing]=await Promise.all([
        CarePulseAPI.patients(),CarePulseAPI.records(),CarePulseAPI.appointments(),CarePulseAPI.messages(),CarePulseAPI.getSettings(),CarePulseAPI.billing()
      ]);
      db.patients=patients;db.records=records;db.appointments=appointments;db.settings=settings;
      db.portalMessages=(messages.portal||[]).map(m=>({id:m.id,patientId:m.patient_id,from:m.from_role,text:m.text,time:m.time,read:m.read}));
      db.threads=(messages.threads||[]).map(t=>({id:t.id,name:t.name,subject:t.subject,time:t.time,messages:t.messages}));
      db.billing=billing;
    }else if(currentUser.role==='patient'){
      const [records,appointments,messages,billing]=await Promise.all([
        CarePulseAPI.myRecords(),CarePulseAPI.myAppointments(),CarePulseAPI.messages(),CarePulseAPI.billing()
      ]);
      const me=db.patients.find(p=>p.id===currentUser.patientId)||{id:currentUser.patientId,name:currentUser.name,age:42,sex:'Male',dob:'',phone:'',email:currentUser.email,city:'',allergies:'',conditions:'',medications:'',status:'Active',last:'',photo:currentUser.photo};
      // Ensure patient self row exists for hero rendering
      if(!db.patients.find(p=>p.id===currentUser.patientId)){
        try{const p=await fetch('/api/patients/'+currentUser.patientId,{headers:{Authorization:'Bearer '+CarePulseAPI.token()}}).then(r=>r.ok?r.json():null);if(p)db.patients=[p];else db.patients=[me]}catch{db.patients=[me]}
      }else{
        // reload directory not available; keep seed patient for display if needed
      }
      // Prefer API patient detail via records ownership; hydrate from seed match
      const seeded=seed.patients.find(p=>p.id===currentUser.patientId);
      if(seeded)db.patients=[Object.assign({},seeded)];
      db.records=records;db.appointments=appointments;db.settings=db.settings||{notifications:true,reminders:true,compact:false};
      db.portalMessages=(messages.portal||[]).map(m=>({id:m.id,patientId:m.patient_id,from:m.from_role,text:m.text,time:m.time,read:m.read}));
      db.threads=[];db.billing=billing;
    }else if(currentUser.role==='admin'){
      const [labCfg,reports,metrics,auditEvents]=await Promise.all([
        CarePulseAPI.labSettings(),CarePulseAPI.listTests(),CarePulseAPI.metrics(),CarePulseAPI.audit()
      ]);
      lab=Object.assign({},labDefaults,{auto:labCfg.auto,min:labCfg.min,max:labCfg.max,target:labCfg.target,cooldown:labCfg.cooldown,rate:labCfg.rate,duration:labCfg.duration,workload:labCfg.workload});
      Object.assign(ops,{rate:lab.rate,duration:lab.duration,workload:lab.workload,replicas:metrics.replicas||lab.min});
      reports.splice(0,reports.length,...(reportsDataNormalize(reports=await Promise.resolve(reports))));
      // fix: reports already fetched
      applyMetrics(metrics);
      securityState.events=(auditEvents||[]).map(e=>({time:e.time,action:e.action,result:e.result,actor:e.actor}));
    }
  }catch(err){console.error(err);toast(err.message||'Failed to refresh data')}
}
function reportsDataNormalize(list){return (list||[]).map(r=>({...r,started:r.started,avgLatency:r.avgLatency,peakLatency:r.peakLatency,peakCpu:r.peakCpu,peakMemory:r.peakMemory,peakReplicas:r.peakReplicas,scaleEvents:r.scaleEvents||[],faultEvents:r.faultEvents||[],logs:r.logs||[],samples:r.samples||[],policy:r.policy||{}}))}
function applyMetrics(m){
  if(!m)return;
  ops.total=m.requests_total||0;ops.errors=m.errors_total||0;ops.latency=m.latency_ms_avg||0;ops.cpu=m.cpu_percent||0;ops.memory=m.memory_percent||0;ops.replicas=m.replicas||ops.replicas||1;ops.running=!!m.test_running;ops.elapsed=m.elapsed||0;ops.duration=m.duration||ops.duration;ops.fault=m.fault||'None';ops.history=(m.history||[]).map(s=>({second:s.second,rps:s.rps,latency:s.latency,cpu:s.cpu,memory:s.memory,replicas:s.replicas,errors:s.errors,fault:s.fault}));ops.logs=m.logs||ops.logs;ops.scaleEvents=m.scale_events||ops.scaleEvents||[];ops.run=m.test_running&&m.test_id?{id:m.test_id}:ops.run;ops.p95=m.latency_ms_p95||0;ops.p99=m.latency_ms_p99||0;ops.services=m.services||null;
}
let pollTimer=null;
function startPolling(){stopPolling();pollTimer=setInterval(async()=>{if(!signedIn||currentUser?.role!=='admin')return;try{const m=await CarePulseAPI.metrics();applyMetrics(m);if(['operations','diagnostics'].includes(page))refreshOps();if(page==='history'&&!ops.running){const list=await CarePulseAPI.listTests();reports.length=0;reports.push(...reportsDataNormalize(list));}}catch(e){/* ignore transient */}},2000)}
function stopPolling(){if(pollTimer){clearInterval(pollTimer);pollTimer=null}}
let currentUser=null,signedIn=false;
'''

# Remove original demoPassword through auth definition (until signedIn line)
import re
pattern = re.compile(
    r"// Frontend demo only\. Replace this adapter with server-side authentication and authorization\.\n"
    r"const demoPassword=.*?\n"
    r"const demoAccounts=.*?\n"
    r"// Preview-only security events; do not treat browser storage as a trusted audit log\.\n"
    r"const SECURITY_KEY=.*?\n"
    r"let securityState;try\{securityState=.*?\{events:\[\],attempts:0,until:0\}\}\n"
    r"function saveSecurity\(\)\{.*?\}\n"
    r"function audit\(action,result,actor='Unknown account'\)\{.*?\}\n"
    r"function lockSeconds\(\)\{.*?\}\n"
    r"const auth=\{login:.*?auth\.clear:.*?\}catch\{\}\};\n"
    r"let currentUser=auth\.session\(\),signedIn=!!currentUser;",
    re.S,
)
m = pattern.search(text)
if not m:
    # try looser
    print("AUTH BLOCK not matched with regex; writing override file instead")
    (ROOT / "carepulse-ui" / "app-overrides.js").write_text(inject, encoding="utf-8")
else:
    text = text[: m.start()] + inject + text[m.end() :]
    print("Auth block replaced")

# Replace persist/api local adapters
text = text.replace(
    "let db;try{db=JSON.parse(localStorage.getItem('carepulse-v1'))||structuredClone(seed)}catch{db=structuredClone(seed)}\n"
    "const persist=()=>{try{localStorage.setItem('carepulse-v1',JSON.stringify(db))}catch{}};\n"
    "// Adapter contract: these operations are intentionally local, not real server transactions.\n"
    "const api={saveRecord:r=>{let i=db.records.findIndex(x=>x.id===r.id);if(i<0)db.records.unshift(r);else db.records[i]=r;persist();return r},savePatient:p=>{db.patients.push(p);persist()},saveAppointment:a=>{db.appointments.push(a);persist()}};",
    "let db=structuredClone(seed);\n"
    "const persist=()=>{};\n"
    "const api={saveRecord:async r=>CarePulseAPI.saveRecord({id:r.id||null,patient:r.patient,title:r.title,type:r.type,note:r.note}),"
    "savePatient:async p=>CarePulseAPI.createPatient(p),"
    "saveAppointment:async a=>CarePulseAPI.createAppointment({patient:a.patient,date:a.date,time:a.time,reason:a.reason})};",
)

# Replace lab localStorage
text = text.replace(
    "let lab;try{lab=Object.assign({},labDefaults,JSON.parse(localStorage.getItem('carepulse-lab-config'))||{})}catch{lab={...labDefaults}}\n"
    "let reports;try{reports=JSON.parse(localStorage.getItem('carepulse-test-history'))||[]}catch{reports=[]}\n"
    "if(!Array.isArray(reports))reports=[];\n"
    "function saveLab(){try{localStorage.setItem('carepulse-lab-config',JSON.stringify(lab));localStorage.setItem('carepulse-test-history',JSON.stringify(reports))}catch{}}",
    "let lab={...labDefaults};\n"
    "let reports=[];\n"
    "function saveLab(){/* persisted via API */}",
)

app_path.write_text(text, encoding="utf-8")
print("Wrote", app_path, "bytes", app_path.stat().st_size)
