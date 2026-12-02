from pathlib import Path

p = Path(__file__).resolve().parents[1] / "carepulse-ui" / "app.js"
t = p.read_text(encoding="utf-8")
old = (
    "<b>Security preview:</b> these controls run in the browser and can be bypassed. "
    "Server-side authorization, secure sessions and tamper-resistant audit storage are required for real deployment."
)
new = (
    "<b>Server-backed security:</b> authentication uses Argon2 + JWT; authorization is enforced by the API. "
    "This remains a fictional local demo — not HIPAA compliant or production-ready."
)
print("found", old in t)
t = t.replace(old, new)

# Make billing page use db.billing when available
old_billing = "function billing(){return head('Billing & Insurance','Review fictional coverage and account activity.')"
if old_billing in t:
    # Leave render markup; inject values via a thin wrapper before pages map
    inject = """
function billing(){const b=db.billing||{balance:'$0.00',insurance:{plan_name:'Meadow Health PPO',member_id:'DEMO-784936',group_id:'4421-OR',policy_holder:'Lucas Bennett',effective_date:'Jan 1, 2025',renewal_date:'Jan 1, 2026',status:'Active'},invoices:[{id:'INV-2041',date:'Jan 14, 2025',description:'Office visit',amount:'$125.00',status:'Paid'},{id:'INV-2038',date:'Jan 14, 2025',description:'Laboratory services',amount:'$42.50',status:'Pending'},{id:'INV-2029',date:'Jan 3, 2025',description:'Annual physical',amount:'$180.00',status:'Paid'}]};const inv=b.invoices||[];const ins=b.insurance||{};return head('Billing & Insurance','Review fictional coverage and account activity.')+`<div class="grid cols3">${stat('Account balance',esc(b.balance||'$0.00'),'Sample account · Lucas Bennett','card')}${stat('Insurance coverage',esc(ins.status||'Active'),esc(ins.plan_name||'Meadow Health PPO'),'shield')}${stat('Claims pending',String(inv.filter(i=>i.status==='Pending').length),'Sample claim','clipboard')}</div><div class="grid cols2">${card('Insurance information',`<div class="billing-line">${ic('card')}<div class="grow"><b>Plan: ${esc(ins.plan_name||'')}</b><div class="muted">Member ID: ${esc(ins.member_id||'')} · Group: ${esc(ins.group_id||'')}</div></div>${pill(ins.status||'Active')}</div><div class="billing-line">${ic('file')}<div class="grow"><small>Account balance</small><div class="amount">${esc(b.balance||'$0.00')}</div></div>${pill('No outstanding balance','green')}</div>`)}${card('Coverage details',`${row('users','Policy holder',esc(ins.policy_holder||''))}${row('calendar','Effective date',esc(ins.effective_date||''))}${row('calendar','Renewal date',esc(ins.renewal_date||''))}${row('shield','Coverage status','',pill(ins.status||'Active'))}`)}</div>`+card('Billing history',table(['Invoice','Date','Description','Amount','Status'],inv.map(r=>`<tr><td>${esc(r.id)}</td><td>${esc(r.date)}</td><td>${esc(r.description)}</td><td>${esc(r.amount)}</td><td>${pill(r.status)}</td></tr>`)))}
"""
    # Remove old billing function - find from function billing to function messages
    start = t.find("function billing(){")
    end = t.find("function messages(){")
    if start > 0 and end > start:
        t = t[:start] + inject + "\n" + t[end:]
        print("billing replaced")
    else:
        print("billing bounds missing")
else:
    print("billing marker missing")

p.write_text(t, encoding="utf-8")
print("size", p.stat().st_size)
