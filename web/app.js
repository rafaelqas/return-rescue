const $ = s => document.querySelector(s)
const icon = name => '<svg aria-hidden="true"><use href="/icons.svg#'+name+'"/></svg>'
const esc = x => String(x ?? '—').replace(/[&<>"']/g, c=>'&#'+c.charCodeAt(0)+';')
const date = (x,full=false) => x ? new Date(x+'T00:00:00Z').toLocaleDateString('en-US',{month:'short',day:'numeric',year:full||x.slice(0,4)!==data.day.slice(0,4)?'numeric':undefined,timeZone:'UTC'}) : '—'
const readable = text => esc(text.replace(/\b20\d\d-\d\d-\d\d\b/g,d=>date(d,true)))
const money = p => p.currency ? new Intl.NumberFormat('en-US',{style:'currency',currency:p.currency}).format(p.minor/100) : '—'
const states = {
 READY:['Ready','circle-check'], MISSING_PROOF:['Missing proof','file-question'],
 AMBIGUOUS:['Needs review','triangle-alert'], EXPIRED:['Expired','circle-x']
}
const kinds = {policy:'Return policy',order:'Order details',receipt:'Receipt',confirmation:'Order confirmation',delivery:'Delivery record'}
const stateTag = c => `<span class="tag ${c.state}">${states[c.state][0]}</span>`
const thumb = p => ['WH-40','MG-12','IC-3','SP-20','MB-2','DP-9'].includes(p.sku) ?
  `<span class="thumb ${p.sku}"><svg aria-hidden="true"><use href="/items.svg#${p.sku}"/></svg></span>` : icon('package')
const dialog=$('dialog')
let data, filter='', search='', sort='priority', back='', toastTimer
const hasProof=()=>data.documents.some(d=>d.name==='proof.txt')
const findCase=id=>data.cases.find(c=>c.id===id)
async function api(path,opts) {
 const response=await fetch(path,opts)
 if(!response.ok) throw Error('Unable to load the review. Check the server and try again.')
 return response.json()
}
function notify(text) {
 clearTimeout(toastTimer)
 const toast=$('#toast')
 toast.textContent=text
 toastTimer=setTimeout(()=>toast.textContent='',5000)
}
function render() {
 const view=['documents','activity'].includes(location.hash.slice(1))?location.hash.slice(1):'overview'
 document.querySelectorAll('nav a').forEach(a=>{
   if(a.classList.toggle('current',a.hash==='#'+view))a.setAttribute('aria-current','page')
   else a.removeAttribute('aria-current')
 })
 $('#source').textContent=data.source==='box'?'Box snapshot':'Local demo'
 const urgent=data.cases.filter(c=>c.urgent)
 const title={overview:'Return overview',activity:'Activity',documents:'Documents'}[view]
 let html=`<div class="heading"><div><h1>${title}</h1><span class="date" title="Review date">${icon('calendar-days')}${date(data.day,true)}</span></div>
 ${data.interactive?`<button class="primary" data-action="import">${icon(hasProof()?'undo-2':'plus')}${hasProof()?'Manage evidence':'Add evidence'}</button>`:
 '<button class="outline" data-action="refresh">'+icon('refresh-cw')+'Refresh view</button>'}</div>`
 if(view==='overview'){
 html+=`<section class="hero"><div class="eyebrow">${icon('clock-3')} Deadline watch</div>
 <h2>${urgent.length||'No'} return${urgent.length===1?'':'s'} due soon</h2>
 <p>${urgent.length?'These return windows close within the next 3 days.':'No return windows close in the next 3 days.'}</p>
 <button data-action="urgent">${urgent.length?'Review deadlines':'View all cases'} ${icon('arrow-right')}</button></section>
 <div class="stats">${Object.entries(states).map(([key,[label,glyph]])=>`
 <button class="${key}" data-filter="${key}"><span class="tile">${icon(glyph)}</span><span>${label}<b>${data.cases.filter(c=>c.state===key).length}</b></span></button>`).join('')}</div>
 <section class="panel" id="cases"><div class="toolbar"><h2>Return cases <small id="count"></small></h2>
 <div class="controls"><label>${icon('search')}<input type="search" aria-label="Search cases" placeholder="Search cases…" value="${esc(search)}"></label>
 <button class="outline" data-action="filters">${icon('sliders-horizontal')} Filters</button></div></div>
 <div id="rows"></div></section>`
 }else if(view==='documents'){
 html+=`<section class="panel"><h2>Source documents <small>${data.documents.length}</small></h2>${data.documents.map(docRow).join('')}</section>`
 }else{
 html+='<section class="panel"><h2>Processing history</h2>'+eventsPage({events:data.events,next:data.next_event})+'</section>'
 }
 $('#main').innerHTML=html
 if(view==='overview'){
   list()
   $('input').oninput=e=>{search=e.target.value; list()}
 }
}
function list(){
 const filtered=data.cases.filter(c=>
  (!filter||(filter==='soon'?c.urgent:c.state===filter)) &&
  [...Object.values(c.purchase),money(c.purchase),states[c.state][0],c.state].join(' ').toLowerCase().includes(search.trim().toLowerCase()))
 if(sort==='deadline')filtered.sort((a,b)=>(a.deadline||'z').localeCompare(b.deadline||'z'))
 $('.stats').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(filter===b.dataset.filter)))
 $('#count').textContent=filtered.length
 $('#rows').innerHTML=(filter||search||sort!=='priority'?`<button class="clear" data-action="clear">${states[filter]?.[0]||(filter==='soon'?'Due soon':'Clear filters')} ${icon('x')}</button>`:'')+
 `<div class="grid columns"><span>Item</span><span>Merchant</span><span>Value</span><span>Status</span><span>Return by</span><span></span></div>`+
 (filtered.map(c=>{
 const p=c.purchase
 const days=(Date.parse(c.deadline)-Date.parse(data.day))/86400000
 return `<button class="grid row" data-case="${c.id}">
 <span class="item">${thumb(p)}<span><strong>${esc(p.product||'Unidentified item')}</strong><em>#${esc(p.order)}</em></span></span>
 <span class="merchant">${esc(p.merchant)}</span><span class="money">${money(p)}</span>
 ${stateTag(c)}<span class="due ${c.urgent?'soon':''}">${c.urgent?icon('clock-3'):''}${c.deadline?date(c.deadline):'—'}${c.urgent?'<em>'+(days===0?'Today':days===1?'Tomorrow':days+' days left')+'</em>':''}</span>${icon('chevron-right')}</button>`
 }).join('')||'<p class="empty">No matching cases. Try clearing the filters.</p>')
}
function docRow(d){
 return `<button class="doc" data-doc="${d.id}">${icon(d.kind==='delivery'?'truck':'file-text')}<span><strong>${esc(d.name)}</strong><em>${kinds[d.kind]} · ${esc(d.fields.merchant)} · v${d.version}</em></span>${icon('chevron-right')}</button>`
}
function eventsPage(page,subject=''){
 const rows=page.events.map(e=>eventRow(e,subject)+(e.sources||[]).map(s=>
   `<button class="link chip" data-doc="${s.id}">${esc(s.name)} v${s.version}${s.active?'':' · Retired'}</button>`).join('')).join('')
 return rows+(page.next?`<button class="outline more" data-next="${page.next}" data-subject="${subject}">Earlier events</button>`:'')
}
function eventRow(e,subject){
 const target=e.subject && findCase(e.subject)?'data-case="'+e.subject+'"':e.snapshot?.document?'data-doc="'+e.snapshot.document+'"':''
 const retired=e.message.startsWith('Retired ')
 const glyph=e.subject?(states[e.snapshot?.state]?.[1]||'history'):retired?'undo-2':e.snapshot?.document?'file-text':'calendar-days'
 const label=e.snapshot?.purchase?.product||(e.snapshot?.document?'Document':'Review')
 const msg=e.message.replace(/MISSING_PROOF|AMBIGUOUS|EXPIRED|READY/g,s=>states[s][0])
 const tag=target&&!subject?'button':'div'
 return `<${tag} class="event ${retired?'retired':e.snapshot?.state||''}" ${subject?'':target}>${icon(glyph)}<span><strong>${esc(label)}</strong> · ${readable(msg)}<em>${date(e.recorded.slice(0,10),true)} · ${esc(e.recorded.slice(11,19))} UTC · Review date ${date(e.day,true)}</em></span></${tag}>`
}
function modal(title,body){
 const toast=$('#toast')
 document.body.append(toast)
 dialog.innerHTML=`<div class="modalhead"><h2 id="title">${esc(title)}</h2><button data-action="close" aria-label="Close">${icon('x')}</button></div><div class="body">${body}</div>`
 dialog.querySelector('.modalhead').after(toast)
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
 dialog.querySelector('button').focus({preventScroll:true})
}
dialog.addEventListener('close',()=>{
 const toast=$('#toast')
 if(!dialog.open){
   toast.textContent=''
   document.body.append(toast)
   if(document.activeElement===document.body)$('[data-action="import"],[data-action="refresh"]')?.focus()
 }
})
async function details(id){
 const timeline=await api('/api/cases/'+id+'/events')
 back=id
 const c=findCase(id), p=c.purchase
 const deliveryNote=c.policy&&c.policy.starts==='purchase'&&!c.policy.required.includes('delivery')?'Not required':c.missing.includes('delivery')?'Missing':'—'
 const recovered=timeline.events.some(e=>e.message.includes('MISSING_PROOF → READY'))
 modal(p.product||'Return case',`
 <div class="detail">${thumb(p)}<div><strong>${esc(p.merchant)} · #${esc(p.order)}</strong><em>SKU ${esc(p.sku)} · ${money(p)}</em></div>${stateTag(c)}</div>
 <div class="dates">${[['Purchased',p.purchased],['Delivered',p.delivered],['Return by',c.deadline]].map(([key,val])=>'<div><span>'+key+'</span><strong>'+(key==='Delivered'&&!val?deliveryNote:date(val,true))+'</strong></div>').join('')}</div>
 <h3>Decision</h3><p>${readable(c.issues.join('. ')||c.rule||'The window starts on delivery. No verified delivery date yet.')}</p>
 ${c.policy?'<p>Required proof · '+esc(c.policy.required.join(', '))+'</p>':''}
 ${c.state==='MISSING_PROOF'&&c.missing.length?'<p><strong>Missing · '+esc(c.missing.join(', '))+'</strong></p>':''}
 <h3>Next steps</h3><ol>${c.actions.map(x=>'<li>'+readable(x)+'</li>').join('')}</ol>
 ${data.interactive&&p.merchant_id==='hearth'&&p.order==='HS-1042'&&c.state==='MISSING_PROOF'&&c.missing.includes('delivery')&&!hasProof()?'<button class="primary" data-action="import">Add delivery evidence</button>':''}
 <h3>Linked evidence</h3>${data.documents.filter(d=>c.evidence.includes(d.id)).map(docRow).join('')}
 <h3>Decision history</h3>${recovered&&c.state==='READY'&&!data.interactive?'<p class="notice">New evidence resolved the missing proof. Compare both reviews below.</p>':''}
 ${eventsPage(timeline,id)}
 <p class="muted">An estimate based on available documents. Check with the merchant before returning an item.</p>`)
}
async function documentView(id){
 const d=await api('/api/evidence/'+id)
 modal(d.name,`${back?'<button class="link" data-case="'+back+'">← Back to case</button>':''}
 <h3>${kinds[d.kind]} · Version ${d.version} <span class="tag ${d.active?'READY':'EXPIRED'}">${d.active?'Active':'Retired'}</span></h3>
 ${d.active?'':'<p>This version is kept for history and no longer affects the current decision.</p>'}
 <div class="facts">${d.facts.map(f=>`<div><em>Page ${f.page}</em><code>${esc(f.excerpt)}</code></div>`).join('')}</div>
 <h3>SHA-256</h3><code>${d.hash}</code>`)
}
function importer(){
 modal(hasProof()?'Manage evidence':'Add evidence',`
 <p>Local demonstration · Fictional documents only</p>
 <div class="doc">${icon('truck')}<span><strong>proof.txt</strong><em>Hearth Supply · #HS-1042 · Delivered Dec 22, 2026</em></span></div>
 <p>${hasProof()?'Exclude this delivery record from the next review to replay the demo. Previous decisions stay in the history.':'Add the staged delivery record to the 15 initial documents. The agent will check the order, match the policy and recalculate the deadline.'}</p>
 <button class="primary" data-action="scan">${hasProof()?'Replay without proof':'Import and reassess'}</button>`)
}
function filters(){
 modal('Filter cases',`<label>Show<select id="status">${[['','All statuses'],['soon','Due soon'],...Object.entries(states).map(([k,v])=>[k,v[0]])].map(([k,v])=>`<option value="${k}" ${filter===k?'selected':''}>${v}</option>`).join('')}</select></label>
 <label>Order by<select id="sort"><option value="priority">Agent priority</option><option value="deadline" ${sort==='deadline'?'selected':''}>Earliest deadline</option></select></label><button class="primary" data-action="apply">Apply filters</button>`)
}
async function load(){
 data=await api('/api/cases')
 render()
}
async function click(e){
 const b=e.target.closest('button')
 if(!b)return
 const d=b.dataset
 if(!dialog.open)back=''
 if(d.next){
   const path=d.subject?'/api/cases/'+d.subject+'/events':'/api/events'
   b.disabled=true
   try{
     const page=await api(path+'?before='+d.next)
     b.insertAdjacentHTML('afterend',eventsPage(page,d.subject))
     const first=b.nextElementSibling
     b.remove()
     if(first){first.tabIndex=-1;first.focus()}
   }finally{b.disabled=false}
   return
 }
 if(d.case)return details(d.case)
 if(d.doc)return documentView(d.doc)
 if(d.filter){filter=filter===d.filter?'':d.filter; list();return}
 switch(d.action){
 case 'refresh':await load();notify('Latest saved review loaded');break
 case 'close':dialog.close();break
 case 'filters':filters();break
 case 'apply':filter=$('#status').value;sort=$('#sort').value;dialog.close();list();break
 case 'clear':filter=search='';sort='priority';render();break
 case 'urgent':filter=data.cases.some(c=>c.urgent)?'soon':'';search='';render();$('#cases').scrollIntoView({block:'start'});break
 case 'import':importer();break
 case 'scan':{
 b.disabled=true
 try{
 const result=await api('/demo/'+(hasProof()?'exclude':'include'),{method:'POST',headers:{'X-Rescue-Demo':'1'}})
 filter=search=''
 await load()
 const changed=data.cases.find(c=>c.purchase.order==='HS-1042')
 if(changed)await details(changed.id)
 else dialog.close()
 notify(result.cases_changed+(result.cases_changed===1?' case reassessed':' cases reassessed'))
 }finally{b.disabled=false}
 break}
 case 'help':modal('Demo guide',`<p>This review uses fictional purchases as of ${date(data.day,true)}.</p><ol>
 <li>Review deadlines to see returns due within three days.</li><li>Open Ceramic Mug Set and inspect its documents.</li>
 <li>${data.interactive?'Use Add evidence to import the staged delivery record. Manage evidence lets you replay the demo.':'This is a read-only snapshot. Evidence is imported offline by the operator.'}</li>
 <li>Check Activity to see why the decision changed.</li></ol>
 <p>Ready means the required proof is present. Only the store can confirm acceptance. Return Rescue never contacts stores or moves money.</p>`);break
 }
}
document.addEventListener('click',e=>click(e).catch(err=>modal('Review unavailable',esc(err.message))))
window.addEventListener('hashchange',()=>{filter=search='';sort='priority';dialog.close();if(data)render();window.scrollTo(0,0)})
load().catch(err=>$('#main').textContent=err.message)
