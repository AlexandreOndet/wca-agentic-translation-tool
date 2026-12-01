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
 assert(await evaluate("document.getElementById('consistency-open').disabled"),'The consistency check needs a session');
 await wait("!document.getElementById('sync').disabled");
 await click('sync');
 await wait("!syncing && state.workspace.ready && state.entries.length===3");
 await click('consistency-open');
 await wait("document.getElementById('consistency-dialog').open && consistency && consistency.groups.some(group=>group.source==='Save')");
 assert(await evaluate("document.getElementById('consistency-apply').disabled"),'Nothing is queued before a group is ticked');
 await evaluate("document.querySelector(`[data-group=\"${consistency.groups.find(group=>group.source==='Save').id}\"] input[type=checkbox]`).click()");
 await wait("!document.getElementById('consistency-apply').disabled");
 assert(await evaluate("JSON.stringify(consistencyRequest().map(choice=>[choice.id,choice.keep,choice.replace,choice.keys,choice.queued]))===JSON.stringify([[consistency.groups.find(group=>group.source==='Save').id,'Guardar',['Salvar'],[consistency.groups.find(group=>group.source==='Save').renderings.find(item=>item.text==='Salvar').entries[0].key],1]])"),'The most used translation is kept by default and the other one is replaced');
 assert(await evaluate("[...document.querySelectorAll('.consistency-string')].map(line=>line.textContent).join('|').includes('demo->save_menu') && document.getElementById('consistency-message').textContent===t('Strings that will be queued for review: {0}',1)"),'The strings of each translation are listed, with the number that will be queued');
 await evaluate("document.querySelector('.consistency-string input').click()");
 await wait("document.getElementById('consistency-apply').disabled && consistencyRequest().length===0");
 await evaluate("document.querySelector('.consistency-string input').click()");
 await wait("!document.getElementById('consistency-apply').disabled");
 await evaluate("{const field=document.querySelector('.consistency-keep select');field.value='Salvar';field.dispatchEvent(new Event('change'));}");
 await wait("JSON.stringify(consistencyRequest().map(choice=>[choice.keep,choice.replace]))===JSON.stringify([['Salvar',['Guardar']]])");
 assert(await evaluate("document.querySelector('.consistency-row.kept span').textContent==='Salvar' && document.querySelector('.consistency-row.replaced span').textContent==='Guardar'"),'Changing the kept translation marks the other one as replaced, with a colour state on each row');
 await evaluate("document.querySelector('.consistency-row.replaced input').click()");
 await wait("consistencyRequest().length===0 && document.querySelector('.consistency-row.left')");
 await evaluate("{const field=document.querySelector('.consistency-keep select');field.value='Guardar';field.dispatchEvent(new Event('change'));}");
 await wait("JSON.stringify(consistencyRequest().map(choice=>[choice.keep,choice.replace]))===JSON.stringify([['Guardar',['Salvar']]])");
 assert(await evaluate("replacedForms('Record Mondial. Mondial <b>mondial</b>',['mondial'],'du monde')==='Record du monde. Du monde <b>du monde</b>'"),'The preview replaces whole words and passes a capital on only at the start of a sentence');
 await evaluate("{const group=consistency.groups.find(group=>group.source==='Save');const item=group.renderings.find(item=>item.text==='Salvar');item.text='Salvar ';item.forms=['Salvar '];showConsistency();}");
 await evaluate("{const field=document.querySelector('.consistency-keep select');field.value='Salvar ';field.dispatchEvent(new Event('change'));}");
 assert(await evaluate("consistencyRequest()[0].keep==='Salvar '"),'Repeated-text selections keep trailing whitespace');
 await evaluate("{const group=consistency.groups.find(group=>group.source==='Save');const item=group.renderings.find(item=>item.text==='Salvar ');item.text='Salvar';item.forms=['Salvar'];consistencyChoices.set(group.id,consistencyDefault(group));showConsistency();}");
 assert(await evaluate("replacedForms('Hay un delegado junto al delegado de la WCA',['delegado'],'delegado de la WCA',['delegado de la WCA'])==='Hay un delegado de la WCA junto al delegado de la WCA'"),'The preview preserves the longer rendering');
 await click('consistency-apply');
 await wait("!syncing && state.workspace.mode==='consistency' && state.workspace.candidate_count===1 && !document.getElementById('consistency-dialog').open");
 await click('fix-proposals');
 await wait("state.workspace.ready && state.entries.length===1");
 assert(await evaluate("current().context==='demo->save_menu' && JSON.stringify(current().proposed)===JSON.stringify(['Guardar'])"),'The kept translation is proposed for the other string');
 assert(await evaluate("document.getElementById('entry-problems').textContent.includes('Salvar → Guardar')"),'The entry says which translation replaces which');
 await evaluate("document.getElementById('filter').value='check:repeat';document.getElementById('filter').dispatchEvent(new Event('change'))");
 await wait("!document.getElementById('accept-fixes').hidden");
 await evaluate("window.confirm=()=>true");await click('accept-fixes');
 await wait("state.counts.accepted===1 && saving===0");
 await click('ui-es');await wait("uiLanguage==='es'");
 assert(await evaluate("!document.getElementById('entry-problems').textContent.includes('Inconsistent translation') && document.getElementById('consistency-open').textContent!=='Check consistency'"),'The consistency texts follow the interface language');
 assert(errors.length===0,'Browser errors: '+errors.join('; '));
 console.log('OK consistency: groups, choice of the translation to keep, fix session, proposal and group accept.');
}finally{await fetch(`${debug}/json/close/${tab.id}`);ws.close();}
