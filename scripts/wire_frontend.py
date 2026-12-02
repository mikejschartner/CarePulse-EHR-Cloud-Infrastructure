"""Wire remaining app.js runtime pieces to CarePulseAPI."""
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "carepulse-ui" / "app.js"
text = path.read_text(encoding="utf-8")

old_auth = (
    "const auth={login:(email,password)=>password===demoPassword?demoAccounts.find(a=>a.email===email.trim().toLowerCase())||null:null,"
    "session:()=>{try{return demoAccounts.find(a=>a.email===sessionStorage.getItem('carepulse-demo-session'))||null}catch{return null}},"
    "store:u=>{try{sessionStorage.setItem('carepulse-demo-session',u.email)}catch{}},"
    "clear:()=>{try{sessionStorage.removeItem('carepulse-demo-session')}catch{}}};\n"
    "let currentUser=auth.session(),signedIn=!!currentUser;"
)
new_auth = """const auth={
  async login(email,password){
    const res=await CarePulseAPI.login(email,password);
    CarePulseAPI.setToken(res.access_token);
    const u=res.user;
    return {email:u.email,name:u.name,role:u.role,label:u.label,home:u.home,photo:u.photo,patientId:u.patient_id};
  },
  async session(){
    if(!CarePulseAPI.token())return null;
    try{const u=await CarePulseAPI.me();return {email:u.email,name:u.name,role:u.role,label:u.label,home:u.home,photo:u.photo,patientId:u.patient_id};}
    catch{CarePulseAPI.setToken(null);return null}
  },
  store(){},
  clear(){CarePulseAPI.setToken(null)}
};
let currentUser=null,signedIn=false;
async function refreshDb(){
  if(!currentUser)return;
  try{
    if(currentUser.role==='doctor'){
      const [patients,records,appointments,messages,settings,billing]=await Promise.all([
        CarePulseAPI.patients(),CarePulseAPI.records(),CarePulseAPI.appointments(),CarePulseAPI.messages(),CarePulseAPI.getSettings(),CarePulseAPI.billing()
      ]);
      db.patients=patients;db.records=records;db.appointments=appointments;db.settings=settings;db.billing=billing;
      db.portalMessages=(messages.portal||[]).map(m=>({id:m.id,patientId:m.patient_id,from:m.from_role,text:m.text,time:m.time,read:m.read}));
      db.threads=(messages.threads||[]).map(t=>({id:t.id,name:t.name,subject:t.subject,time:t.time,messages:t.messages}));
    }else if(currentUser.role==='patient'){
      const seeded=seed.patients.find(p=>p.id===currentUser.patientId)||seed.patients[0];
      const [records,appointments,messages,billing]=await Promise.all([
        CarePulseAPI.myRecords(),CarePulseAPI.myAppointments(),CarePulseAPI.messages(),CarePulseAPI.billing()
      ]);
      try{const pr=await fetch('/api/patients/'+currentUser.patientId,{headers:{Authorization:'Bearer '+CarePulseAPI.token()}});if(pr.ok)db.patients=[await pr.json()];else db.patients=[Object.assign({},seeded)];}catch{db.patients=[Object.assign({},seeded)]}
      db.records=records;db.appointments=appointments;db.billing=billing;
      db.portalMessages=(messages.portal||[]).map(m=>({id:m.id,patientId:m.patient_id,from:m.from_role,text:m.text,time:m.time,read:m.read}));
      db.threads=[];
    }else if(currentUser.role==='admin'){
      const [labCfg,list,metrics,auditEvents]=await Promise.all([
        CarePulseAPI.labSettings(),CarePulseAPI.listTests(),CarePulseAPI.metrics(),CarePulseAPI.audit()
      ]);
      Object.assign(lab,{auto:labCfg.auto,min:labCfg.min,max:labCfg.max,target:labCfg.target,cooldown:labCfg.cooldown,rate:labCfg.rate,duration:labCfg.duration,workload:labCfg.workload});
      Object.assign(ops,{rate:lab.rate,duration:lab.duration,workload:lab.workload});
      reports.length=0;reports.push(...list);
      applyMetrics(metrics);
      securityState.events=(auditEvents||[]).map(e=>({time:e.time,action:e.action,result:e.result,actor:e.actor}));
    }
  }catch(err){console.error(err);if(typeof toast==='function')toast(err.message||'Refresh failed')}
}
function applyMetrics(m){
  if(!m)return;
  ops.total=m.requests_total||0;ops.errors=m.errors_total||0;ops.latency=m.latency_ms_avg||0;
  ops.cpu=m.cpu_percent||0;ops.memory=m.memory_percent||0;ops.replicas=m.replicas||1;
  ops.running=!!m.test_running;ops.elapsed=m.elapsed||0;if(m.duration)ops.duration=m.duration;
  ops.fault=m.fault||'None';ops.history=m.history||[];ops.logs=m.logs||ops.logs||[];
  ops.scaleEvents=m.scale_events||ops.scaleEvents||[];ops.servicesLive=m.services||null;
  ops.p95=m.latency_ms_p95||0;ops.p99=m.latency_ms_p99||0;
  if(m.test_running&&m.test_id)ops.run={id:m.test_id};else if(!m.test_running)ops.run=null;
}
let pollTimer=null;
function startPolling(){stopPolling();pollTimer=setInterval(async()=>{if(!signedIn||currentUser?.role!=='admin')return;try{applyMetrics(await CarePulseAPI.metrics());if(['operations','diagnostics'].includes(page))refreshOps();if(page==='history'){reports.length=0;reports.push(...await CarePulseAPI.listTests());if(!ops.running)render()}}catch{}}},2000)}
function stopPolling(){if(pollTimer){clearInterval(pollTimer);pollTimer=null}}
"""

if old_auth not in text:
    raise SystemExit("auth block not found")
text = text.replace(old_auth, new_auth, 1)
print("auth replaced")

# Replace login form submit handler portion inside loginScreen - find the submit listener
old_login_submit = (
    "$('#login-form').addEventListener('submit',e=>{e.preventDefault();const data=new FormData(e.currentTarget);const error=$('#login-error');"
    "if(lockSeconds()){error.textContent=`Demo sign-in paused. Try again in ${lockSeconds()} seconds.`;error.hidden=false;return}"
    "if(securityState.until){securityState.attempts=0;securityState.until=0}"
    "const account=auth.login(data.get('email'),data.get('password'));"
    "if(!account){securityState.attempts++;if(securityState.attempts>=5)securityState.until=Date.now()+30000;audit('Sign-in attempt','Denied');"
    "error.textContent=lockSeconds()?'Too many failed attempts. Try again in 30 seconds.':'Incorrect email or password. Please try again.';error.hidden=false;return}"
    "securityState.attempts=0;securityState.until=0;audit('Sign in','Allowed',account.label);currentUser=account;signedIn=true;auth.store(account);"
    "messageIndex=-1;page=account.home;$('#app').innerHTML=shell();go(page)});"
)
new_login_submit = (
    "$('#login-form').addEventListener('submit',async e=>{e.preventDefault();const data=new FormData(e.currentTarget);const error=$('#login-error');"
    "error.hidden=true;const btn=e.currentTarget.querySelector('button[type=submit]');if(btn)btn.disabled=true;"
    "try{const account=await auth.login(data.get('email'),data.get('password'));currentUser=account;signedIn=true;messageIndex=-1;page=account.home;"
    "await refreshDb();$('#app').innerHTML=shell();if(account.role==='admin')startPolling();go(page)}"
    "catch(err){error.textContent=err.message||'Incorrect email or password. Please try again.';error.hidden=false}"
    "finally{if(btn)btn.disabled=false}});"
)
if old_login_submit not in text:
    raise SystemExit("login submit not found")
text = text.replace(old_login_submit, new_login_submit, 1)
print("login submit replaced")

# logout
text = text.replace(
    "function logout(){if(currentUser)audit('Sign out','Allowed',currentUser.label);if(ops.running)stop(false,'Signed out');clearInterval(ops.timer);ops.running=false;ops.timer=null;signedIn=false;currentUser=null;auth.clear();if($('#modal').open)$('#modal').close();$('#toast').style.display='none';page='dashboard';setPreviewHash('#login');loginScreen()}",
    "async function logout(){try{if(ops.running&&ops.run?.id)await CarePulseAPI.stopTest(ops.run.id)}catch{}stopPolling();try{await CarePulseAPI.logout()}catch{}signedIn=false;currentUser=null;auth.clear();if($('#modal')?.open)$('#modal').close();$('#toast').style.display='none';page='dashboard';setPreviewHash('#login');loginScreen()}",
)
print("logout replaced")

# services() to use live data when available
old_services = (
    "function services(){return service('EHR frontend','carepulse-web · preview','box','Healthy')"
    "+service('Backend API',`${ops.replicas} API replicas · preview`,'server',ops.fault==='API delay'?'Degraded':'Healthy')"
    "+service('PostgreSQL','carepulse-db · preview','database',ops.fault==='Database unavailable'?'Offline':ops.fault==='Database slowdown'?'Degraded':'Healthy')"
    "+service('Traffic generator','carepulse-load · preview','activity',ops.running?'Healthy':'Idle')}"
)
new_services = (
    "function services(){if(ops.servicesLive&&ops.servicesLive.length){return ops.servicesLive.map(s=>service(s.name,s.detail,s.icon||'server',s.status)).join('')}"
    "return service('EHR frontend','nginx · local','box','Healthy')"
    "+service('Backend API',`${ops.replicas} API replicas · local`,'server',ops.fault==='API delay'?'Degraded':'Healthy')"
    "+service('PostgreSQL','carepulse-db · local','database',ops.fault==='Database unavailable'?'Offline':ops.fault==='Database slowdown'?'Degraded':'Healthy')"
    "+service('Traffic generator','controller load · local','activity',ops.running?'Healthy':'Idle')}"
)
if old_services not in text:
    raise SystemExit("services not found")
text = text.replace(old_services, new_services, 1)
print("services replaced")

# ops metrics include p95
text = text.replace(
    "function opsMetrics(){return `<div class=\"grid cols4\">${stat('Requests processed',ops.total.toLocaleString(),'Synthetic request count','activity')}${stat('Avg. response time',`${Math.round(ops.latency)} ms`,'Latest sample · preview','clock')}${stat('Error rate',`${ops.total?(ops.errors/ops.total*100).toFixed(1):'0.0'}%`,`${ops.errors} synthetic failures`,'warning')}${stat('Test status',ops.running?'Running':'Idle',`${ops.elapsed}s / ${ops.duration}s · preview`,'play')}</div>`}",
    "function opsMetrics(){return `<div class=\"grid cols4\">${stat('Requests processed',ops.total.toLocaleString(),'Measured HTTP requests','activity')}${stat('Avg / p95 / p99',`${Math.round(ops.latency)} / ${Math.round(ops.p95||0)} / ${Math.round(ops.p99||0)} ms`,'Measured latency','clock')}${stat('Error rate',`${ops.total?(ops.errors/ops.total*100).toFixed(1):'0.0'}%`,`${ops.errors} failed responses`,'warning')}${stat('Test status',ops.running?'Running':'Idle',`${ops.elapsed}s / ${ops.duration}s`,'play')}</div>`}",
)
print("opsMetrics replaced")

# Replace start/stop with API
old_start = text[text.find("function start(){") : text.find("function stop(")]
# find stop function end
stop_start = text.find("function stop(")
# stop ends before pagehide
pagehide = text.find("window.addEventListener('pagehide'")
old_stop = text[stop_start:pagehide]

new_start_stop = """async function start(){if(ops.running)return;try{const row=await CarePulseAPI.startTest({rate:ops.rate,duration:ops.duration,workload:ops.workload,fault:ops.fault});ops.run={id:row.id};ops.running=true;ops.elapsed=0;ops.total=0;ops.errors=0;ops.history=[];ops.logs=[];log('INFO',`Test started: ${ops.rate} rps, ${ops.duration}s, ${ops.workload}`);startPolling();render()}catch(err){toast(err.message||'Unable to start test')}}
async function stop(completed=false,reason='Stopped'){if(!ops.running&&!ops.run?.id)return;try{if(ops.run?.id)await CarePulseAPI.stopTest(ops.run.id)}catch(err){toast(err.message||'Stop failed')}ops.running=false;try{const list=await CarePulseAPI.listTests();reports.length=0;reports.push(...list);if(list[0])reportId=list[0].id}catch{}if(['operations','diagnostics','history','lab-settings'].includes(page))render()}
"""
text = text[: text.find("function start(){")] + new_start_stop + text[pagehide:]
print("start/stop replaced")

# Replace scaleTo
text = text.replace(
    "function scaleTo(n,reason){n=Math.max(lab.min,Math.min(lab.max,n));if(n===ops.replicas)return;let from=ops.replicas;ops.replicas=n;ops.peakReplicas=Math.max(ops.peakReplicas,n);ops.lastScale=ops.elapsed;let event={second:ops.elapsed,from,to:n,reason};if(ops.running)ops.scaleEvents.push(event);log('INFO',`Preview scaling: ${from} → ${n} replicas · ${reason}`)}",
    "async function scaleTo(n,reason){n=Math.max(lab.min,Math.min(lab.max,n));try{await CarePulseAPI.scale({replicas:n});ops.replicas=n;ops.peakReplicas=Math.max(ops.peakReplicas||1,n);log('INFO',`Scaling → ${n} replicas · ${reason}`);applyMetrics(await CarePulseAPI.metrics());refreshOps()}catch(err){toast(err.message||'Scale failed')}}",
)

# configChanged should push lab defaults rate locally; lab settings saved via change handler
text = text.replace(
    "function configChanged(){Object.assign(lab,{rate:ops.rate,duration:ops.duration,workload:ops.workload});saveLab()}",
    "function configChanged(){Object.assign(lab,{rate:ops.rate,duration:ops.duration,workload:ops.workload});if(ops.running&&ops.run?.id){CarePulseAPI.patchTraffic(ops.run.id,ops.rate).catch(err=>toast(err.message))}else if(currentUser?.role==='admin'){CarePulseAPI.putLabSettings({rate:ops.rate,duration:ops.duration,workload:ops.workload}).catch(()=>{})}}",
)

# Bootstrap at end: replace initial render boot
old_boot = "let initial=location.hash.slice(1);if(signedIn){page=allowed(initial)?initial:currentUser.home;messageIndex=-1}render();"
new_boot = """let initial=location.hash.slice(1);(async()=>{currentUser=await auth.session();signedIn=!!currentUser;if(signedIn){page=allowed(initial)?initial:currentUser.home;messageIndex=-1;await refreshDb();if(currentUser.role==='admin')startPolling()}render()})();"""
if old_boot not in text:
    raise SystemExit("boot not found")
text = text.replace(old_boot, new_boot, 1)
print("boot replaced")

path.write_text(text, encoding="utf-8")
print("done", path.stat().st_size)
