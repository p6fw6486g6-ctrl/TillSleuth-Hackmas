const main=document.querySelector('#main')
const money=x=>x==null?'Held':new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(x/100)
const line=(k,v)=>'<div class="line"><span>'+k+'</span><b>'+v+'</b></div>'
function sundae(r,verified=false){
 const mint=!r||r.sales!=null&&r.status?.startsWith('Matched')&&!r.issues.some(x=>/delivery|batch|bank|platform/i.test(x))
 const cream=!r||r.payroll!=null&&r.occupancy!=null&&r.franchise!=null
 const layers=['01_bowl_back_shadow',mint&&'02_mint_detective',cream&&'03_vanilla_mr_chill',
   mint&&cream&&(!r||r.cogs!=null)&&'04_chocolate_toppings','05_bowl_front_rim',verified&&'06_single_cherry']
 const label=[mint&&'Mint chip detective',cream&&'Mr. Chill in sunglasses','glass sundae',verified&&'one cherry'].filter(Boolean).join(', ')
 return `<div class="sundae" role="img" aria-label="${label}">${layers.filter(Boolean).map(n=>`<img src="./${n}.png" width="1200" height="952" alt="" ${n.startsWith('06')?'data-cherry="true"':''}>`).join('')}</div>`
}
let data,index=0
async function load(action='data'){
 if(action!=='data')throw Error('Read-only static demonstration')
 const res=await fetch('./data.json')
 if(!res.ok){main.textContent='Review changed. Refresh to inspect the current evidence.';return}
 data=await res.json()
 if(main.hasAttribute('data-direct') && (data.guest!==true || data.token!==null || data.rule!==null || data.history.length)) throw Error('Guest data required')
 draw()
}
if(main.hasAttribute('data-direct')){
 load().catch(()=>{
  main.innerHTML='<p role="alert">The sample could not load.</p><a href="./sample.html">Retry</a> <a href="./index.html">Introduction</a>'
 })
}else{
 document.querySelector('#art').innerHTML=sundae()
 document.querySelector('#sample').onclick=()=>load()
}
function draw(){
 const guest=data.guest
 const views=[...data.cases,data.changed,data.near,data.other_store,...(guest?[data.preview]:[])]
 const r=views[index],p=r.proposal||r.applied
 const last=data.history.at(-1)
 const verified=!!(!guest && index<4 && r.complete && !r.issues.length && Number.isInteger(r.operating_profit)
    && r.applied && last?.action==='approve' && data.rule?.review_digest===r.applied.review_digest
    && last.rule.review_digest===data.rule.review_digest)
 const compare=guest?data.preview:data.cases[2]
 const src=Object.fromEntries(r.rows.map(e=>[e.row.source,e.row]))
 const invoice=src.invoice
 const banks=r.rows.filter(e=>e.row.source.startsWith('bank')).map(e=>e.row)
 const trace=(id,title,entries)=>`<details id="${id}" class="trace"><summary>${title}</summary>${entries.map(([label,value,row])=>line(label,money(value))+`<small>${row.id}</small>`).join('')}</details>`
 const test=data.recorded_test
 const proof=!test?'<p>Recorded test unavailable. Local review still works.</p>':`<article aria-labelledby="proof-title" id="proof">
 <h3 id="proof-title">Recorded test · October invoice</h3>
 <p>On a Fly Sprite, Gemini 3.1 Flash-Lite classified CLOUD CURD 8L as an inventory purchase through the native Gemini connector.</p>
 ${line('Recorded classification',test.model_calls+' call · '+test.elapsed_ms+' ms')}
 ${line('Model result','Owner review required')}
 <details><summary>Inspect redacted test receipt</summary>
 <p>${test.evidence} · Synthetic invoice. The scope and request hashes match the bundled example. The response hash was supplied with the record. No raw response is included.</p>
 <pre>${JSON.stringify(test,null,2)}</pre></details>
 <p><b>Current sample</b> · ${guest?'Guest preview only. No approval saved.':data.rule?'Owner approved the October rule separately.':'Awaiting a separate owner decision.'}</p>
 ${line(guest?'November preview':'November close',compare.metrics.model_calls+' model calls')}
 <small>This page displays a saved test. The saved classification cannot approve a rule. No token savings were measured.</small></article>`
 const captions=['','','','',' · Schema change',' · Near match',' · Other store',' · Preview']
 const heading=index===6?'HOLD · Other store':index===5?'HOLD · Near match':index===4?'HOLD · Changed schema':index===7?'Preview · Hypothetical rule':r.store
 const guide=index===6?`<b>Simulated invoice · Frostbell Hill</b><p>CLOUD CURD 8L matches the label, vendor and format. A Mallow Pier rule cannot classify another store’s purchases.</p>`:
 index===5?`<b>Simulated invoice · Mallow Pier</b><p>October label <strong>CLOUD CURD 8L</strong> → November test <strong>${invoice.label}</strong>. A different size needs its own review. No rule applied.</p>`:
 index===4?`<b>Simulated invoice · Mallow Pier</b><p>items/1 → items/2. Review the new format before classifying.</p>`:
 index===2||index===7?`<b>Mallow Pier · November ${r.applied?'exact match':'without approval'}</b>
 <p>${index===7?'Read-only illustration of an October approval. No decision saved. ':''}${r.applied?'CLOUD CURD 8L matched the October scope.':'The label still needs owner review.'}</p>
 <b>Required reviews · ${data.cold.metrics.label_reviews} → ${r.metrics.label_reviews}</b> · Same ${r.metrics.rows} November rows`:
 index===0?`<b>${r.applied?'October rule approved':'One supplier label needs review'}</b>
 <p>${invoice.label} · ${money(invoice.amount)} · ${invoice.vendor}</p>`:
 r.gap?'Check the remittance. The bank difference is unconfirmed. No recovery is assumed.':'All required statements reconciled.'
 document.body.classList.toggle('guest',guest)
 if(guest) document.querySelector('header small').innerHTML='<a class="intro" href="./index.html">← Introduction</a>'
 main.innerHTML=`<nav aria-label="Choose a close"><select aria-label="Store and period">${views.map((c,i)=>`<option ${index===i?'selected':''}>${c.store} · ${c.period}${captions[i]}</option>`).join('')}</select></nav>
 <p><b>${guest?'Read-only guest sample':'Private owner sample'}</b> · Fictional USD</p>
 <section class="grid"><div><h2 tabindex="-1">${heading}</h2>${r.period} · As of ${r.asof}
 ${r.complete&&index!==7?`<span class="profit">${money(r.operating_profit)} <small>operating profit</small></span>`:''}
 <p role="status"><b class="accent">${index===7?'Preview only · no approval saved':verified?'Case closed. Now, the cherry on top.':r.complete?'Reconciled sample':r.issues.join(' • ')}</b></p>
 ${index===0?'<button id="other">Investigate Frostbell’s $125 gap →</button>':index===1?'<button id="other">Review Mallow Pier →</button>':''}</div>${sundae(r,verified)}</section>
 <div id="guide">${guide}<nav>
 ${index===0&&!data.rule&&!guest?'<button id="review">Inspect purchase rule</button>':''}
 ${guest&&index!==7?'<button id="preview">Preview November with rule</button>':''}
 ${index!==2?'<button id="nov">View November</button>':''}
 ${index!==5?'<button id="near">Try near match</button>':''}
 ${index!==4?'<button id="schema">Try changed schema</button>':''}
 ${index!==6&&index>1?'<button id="store">Try another store</button>':''}
 ${index>1?'<button id="oct">Return to October</button>':''}</nav></div>
 ${[0,2,7].includes(index)?proof:""}
 <div class="grid"><article><h3>Delivery check</h3><b>Bookkeeping</b> · POS already includes <b>${money(r.included)}</b> of delivery sales. Counting it again would overstate revenue. This adjustment creates no cash recovery.
 <p><b>Cash settlement</b> · Separate bank check</p>
 ${line('Expected after fee',money(r.expected))}${line('Bank deposits',money(r.actual))}${line('Unmatched',money(r.gap))}
 <b>${r.status}</b> · Due ${r.due}
 ${trace('deposits','Trace payout to bank rows',[['Delivery sales',src.platform.gross,src.platform],['Less platform fee',-src.platform.cost,src.platform],...banks.map(b=>[b.date,b.amount,b])])}</article>
 <article><h3>Store P&amp;L</h3>${['Net sales','Platform cost','Cost of goods sold','Payroll & burden','Fixed rent','Franchise · 5%'].map((k,i)=>line(k,money(r[['sales','platform','cogs','payroll','occupancy','franchise'][i]]))).join('')}
 ${line(index===7?'Illustrative profit':'Operating profit',money(r.operating_profit))}
 ${trace('costs','Trace inventory cost',[['Opening',src.inventory.opening,src.inventory],[r.cogs===null?'Invoice held':'Purchases',invoice.amount,invoice],['Credit',src.credit.amount,src.credit],['Less ending',-src.inventory.ending,src.inventory]])}
 ${trace('sales','Trace sales and payroll',[['POS gross',src.pos.gross,src.pos],['Less tax',-src.pos.tax,src.pos],['Wages',src.payroll.gross,src.payroll],['Employer burden',src.payroll.employer,src.payroll]])}</article></div>
 ${p?`<article><h3 id="rule" tabindex="-1">${index===7?'Hypothetical purchase rule':r.applied?'Approved purchase rule':'Owner review • supplier invoice'}</h3>
 ${r.applied?'Counted':'Classify'} <b>${invoice.label}</b> as inventory purchases · ${money(invoice.amount)}. Exact label only · ${invoice.vendor} · ${invoice.schema} · ${r.store} · USD · from ${p.effective} · v${p.version}.
 <details><summary>Review evidence · ${invoice.id}</summary><pre>${JSON.stringify(p,null,2)}</pre></details>
 ${guest?'Read-only invoice evidence.':index===0?`<button id="decision">${data.rule?'Reopen & revoke rule':'Approve exact rule'}</button>`:r.applied?'Matched the October decision.':'Separate review required.'}</article>`:''}
 <article><h3>Mallow Pier · November comparison</h3>${guest?'Hypothetical approval · no changes saved':'Current owner decisions'} · Same ${compare.metrics.rows} November rows
 ${line('Reviews without rule',data.cold.metrics.label_reviews)}${line(guest?'Reviews in preview':'Reviews now',compare.metrics.label_reviews)}
 ${line('Exact matches',compare.metrics.matches)}
 <details><summary>Compare input hashes</summary><pre>Without rule\n${data.cold.digest}\nComparison\n${compare.digest}</pre></details></article>
 <article><h3>Statement evidence</h3><nav><a href="./data.json" download>Export review pack</a></nav><p>Raw amounts in cents. Franchise rate applies to net sales. Each row includes its SHA-256 hash.</p>
 ${r.rows.map(e=>`<details class="raw"><summary>${e.row.id}</summary><pre>${JSON.stringify(e,null,2)}</pre></details>`).join('')}</article>`
 const go=i=>{index=i;draw()}
 main.querySelector('select').onchange=e=>go(e.target.selectedIndex)
 const bind=(id,fn)=>{let b=document.getElementById(id);if(b)b.onclick=fn}
 bind('review',()=>document.querySelector('#rule').focus())
 bind('other',()=>go(index===0?1:0))
 bind('decision',()=>load(data.rule?'reopen':'approve'))
 for(const [key,i] of Object.entries({nov:2,schema:4,near:5,store:6,preview:7,oct:0}))bind(key,()=>go(i))
 main.querySelector('h2').focus({preventScroll:true})
 window.scrollTo(0,0)
}
