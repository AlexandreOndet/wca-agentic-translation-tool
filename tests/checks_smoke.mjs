const [base,debug]=process.argv.slice(2);
const tab=await(await fetch(`${debug}/json/new?${encodeURIComponent('about:blank')}`,{method:'PUT'})).json();
const ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
let seq=0;const pending=new Map(),errors=[];
ws.onmessage=event=>{const msg=JSON.parse(event.data);if(msg.id){const p=pending.get(msg.id);pending.delete(msg.id);msg.error?p.reject(new Error(JSON.stringify(msg.error))):p.resolve(msg.result);}if(msg.method==='Runtime.exceptionThrown')errors.push(msg.params.exceptionDetails.text);};
function send(method,params={}){return new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});}
async function evaluate(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw new Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
async function wait(expression){for(let i=0;i<150;i++){if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,70));}throw new Error('Timeout: '+expression);}
async function click(id){await evaluate(`document.getElementById(${JSON.stringify(id)}).click()`);}
function assert(value,message){if(!value)throw new Error(message);}
try{
 await send('Page.enable');await send('Runtime.enable');await send('Page.navigate',{url:base});
 await wait("typeof state!=='undefined' && state && state.workspace.demo");
 await wait("!document.getElementById('sync-checks').disabled");
 await click('sync-checks');
 await wait("!syncing && state.workspace.mode==='checks' && state.workspace.candidate_count===2");
 assert(await evaluate("!state.workspace.ready && state.entries.length===0 && document.getElementById('generate').hidden"),'A checks sync proposes nothing by itself and the demo offers no AI');
 assert(await evaluate("document.getElementById('fix-proposals').textContent===t('Review with automatic fixes ({0})',1)"),'The automatic fix count is shown');
 await click('fix-proposals');
 await wait("state.workspace.ready && state.entries.length===2");
 await evaluate("select(state.entries.find(e=>e.context==='demo->saved').key)");
 await wait("current().context==='demo->saved'");
 assert(await evaluate("document.querySelectorAll('#entry-problems p').length===1 && !document.getElementById('not-problem').hidden"),'The failing check is named on the entry');
 assert(await evaluate("JSON.stringify(current().proposed)===JSON.stringify(['Tus resultados fueron guardados.'])"),'The automatic fix is the proposal');
 assert(await evaluate("document.getElementById('accept-fixes').hidden"),'Bulk accept needs a check filter');
 await evaluate("document.getElementById('filter').value='check:double_space';document.getElementById('filter').dispatchEvent(new Event('change'))");
 await wait("!document.getElementById('accept-fixes').hidden && visible().length===1");
 await evaluate("window.confirm=()=>false");await click('accept-fixes');
 await new Promise(r=>setTimeout(r,200));
 assert(await evaluate("state.counts.accepted===0"),'Declining the confirmation accepts nothing');
 await evaluate("window.confirm=()=>true");await click('accept-fixes');
 await wait("state.counts.accepted===1 && saving===0 && document.getElementById('accept-fixes').hidden");
 assert(await evaluate("state.entries.find(e=>e.context==='demo->saved').decision.bulk==='double_space'"),'The bulk decision is recorded');
 await evaluate("document.getElementById('filter').value='check:same';document.getElementById('filter').dispatchEvent(new Event('change'))");
 await wait("current()?.context==='demo->clock' && document.getElementById('accept-fixes').hidden");
 await click('not-problem');
 await wait("state.counts.rejected===1 && saving===0 && current().not_problem && !document.getElementById('dismiss-list').hidden");
 assert(await evaluate("document.querySelectorAll('#dismiss-items p').length===1 && document.querySelectorAll('#dismiss-items a').length===0"),'The demo lists the string without a Weblate link');
 await evaluate("document.dispatchEvent(new KeyboardEvent('keydown',{key:'n',bubbles:true}))");
 await wait("state.counts.pending===1 && saving===0 && !current().not_problem && document.getElementById('dismiss-list').hidden");
 await click('ui-es');await wait("uiLanguage==='es'");
 assert(await evaluate("!document.getElementById('entry-problems').textContent.includes('Unchanged translation') && document.getElementById('not-problem').textContent!=='Not a problem'"),'Check names and actions follow the interface language');
 const result=await evaluate("api('/api/export',{revision:state.revision,mode:'changes',confirm_pending:true,confirm_warnings:true})");
 assert(result.ok && result.filename.startsWith('DEMO_') && result.content.includes('Tus resultados fueron guardados.') && !result.content.includes('clock'),'Only the accepted fix is exported');
 assert(errors.length===0,'Browser errors: '+errors.join('; '));
 console.log('OK checks: fix session, automatic fixes, bulk accept, not a problem, dismiss list and export.');
}finally{await fetch(`${debug}/json/close/${tab.id}`);ws.close();}
