"""Dependency-free MCP Apps view; all decisions stay in the conversation."""

import json

from .icons import ICON_PATHS, STAGE_VIEW

# BSC-CHAT-005
# Icon-first and English: status, counts and badges are an icon plus a number; one short sentence appears only when the
# reader must reply or an update failed (spec 2026-11-29-icon-first-views).
_TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Book Studio</title>
<style>
:root{color-scheme:light dark;--bg:#faf9f6;--ink:#252923;--muted:#697066;--line:#e1e4dc;--green:#356b4b;--warn:#b04b32}
@media(prefers-color-scheme:dark){:root{--bg:#1b1e1a;--ink:#e7ebe3;--muted:#a9b1a3;--line:#3a4036;--green:#9ac9a7;--warn:#f0a58c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 system-ui,sans-serif}
main{padding:20px 24px;max-width:920px;margin:auto}.brand{margin:0;color:var(--muted);font-size:11px;letter-spacing:.08em}
h1{font-size:20px;line-height:1.3;margin:4px 0 14px;font-weight:600;overflow-wrap:anywhere}
.icon{flex:none;vertical-align:-3px}.row{display:flex;align-items:center;gap:8px}
#status{gap:10px}#stage{color:var(--green);font-weight:600;white-space:nowrap}#count{font-variant-numeric:tabular-nums;white-space:nowrap}
progress{flex:1;min-width:60px;height:8px;accent-color:var(--green)}
#ask{margin:12px 0 0;padding:10px 12px;border-radius:8px;background:color-mix(in srgb,var(--green) 12%,transparent);color:var(--ink)}
#ask[hidden]{display:none}#ask .icon{color:var(--green)}
#connection{font-size:12px;color:var(--muted);margin-top:8px}#connection.error{color:var(--warn)}
section{padding:14px 0;border-top:1px solid var(--line);margin-top:14px}
ol{list-style:none;margin:0;padding:0}li{display:flex;align-items:center;gap:8px;padding:5px 0}
li .name{flex:1;min-width:0;overflow-wrap:anywhere}li .num{white-space:nowrap;color:var(--muted);font-variant-numeric:tabular-nums}
li.done .icon{color:var(--green)}li.more{color:var(--muted)}
.langs{display:grid;grid-template-columns:1fr 1fr;gap:24px;color:var(--muted);font-size:11px;letter-spacing:.06em;text-transform:uppercase}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:24px;padding:10px 0;border-top:1px solid var(--line)}
.pair p{margin:0;white-space:pre-wrap;overflow-wrap:anywhere}.langs{padding-bottom:4px}#pairs>.pair:first-child{border-top:0}.missing{color:var(--muted)}
details{margin-top:4px}summary{cursor:pointer;color:var(--muted);font-variant-numeric:tabular-nums}#sample[hidden]{display:none}
@media(max-width:520px){main{padding:16px}.langs{display:flex;gap:6px}#target-lang::before{content:'→ '}.pair{grid-template-columns:1fr;gap:6px}h1{font-size:18px}}
</style></head><body><main>
<p class="brand">BOOK STUDIO</p><h1 id="title">Book</h1>
<div id="status" class="row" role="group" aria-label="Progress"><span id="stage" class="row"></span><progress id="progress" hidden></progress><span id="count"></span></div>
<p id="ask" class="row" hidden></p>
<p id="connection" class="row" role="status"></p>
<section id="chapters" aria-label="Chapters"><ol id="documents"></ol></section>
<section id="sample" aria-label="Sample" hidden><div class="langs" aria-hidden="true"><span id="source-lang"></span><span id="target-lang"></span></div><div id="pairs"></div></section>
</main><script>
(() => {
  let sequence = 1, ready = false, project = null, generation = 0, inflight = null, timer = null, lastStamp = null, bridgeOrigin = null;
  const pending = new Map();
  const PATHS = %ICONS%;
  const STAGES = %STAGES%;  // stage -> [icon, one word], shared with the review page
  const ASKS = {pilot_proposed:'Reply in chat to start the sample.',pilot_review_required:'Reply in chat: approve the sample or ask for changes.'};
  const el = id => document.getElementById(id);
  const send = message => window.parent.postMessage({jsonrpc:'2.0',...message}, bridgeOrigin && bridgeOrigin !== 'null' ? bridgeOrigin : '*');
  // The HTML parser puts <svg> in the SVG namespace, so no namespace URL is needed in the script.
  function icon(name,label){const w=document.createElement('span');
    w.innerHTML='<svg class="icon" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" role="img"><title></title>'+PATHS[name]+'</svg>';
    const s=w.firstChild;s.setAttribute('aria-label',label);s.firstChild.textContent=label;return s;}
  function text(tag,value,cls){const n=document.createElement(tag);n.textContent=String(value ?? '');if(cls)n.className=cls;return n;}
  function connection(value, error=false){const n=el('connection');n.replaceChildren(icon(error?'warning':'refresh',error?'Updates unavailable':'Updated'),text('span',value));n.className=error?'row error':'row';}
  function render(view){
    if(!view || !view.coverage)throw new Error('Progress unavailable');
    el('title').textContent=view.title || view.project || 'Book';
    const [name,word]=STAGES[view.stage] || STAGES.legacy, ask=ASKS[view.stage] || '';
    el('stage').replaceChildren(icon(name,word),text('span',word));
    const c=view.coverage, progress=el('progress');
    progress.hidden=!c.eligible;progress.max=c.eligible||1;progress.value=c.translated;
    el('count').textContent=`${c.translated} / ${c.eligible}`;el('count').title=`${c.translated} of ${c.eligible} passages translated`;
    const box=el('ask');box.hidden=!ask;box.replaceChildren(...(ask?[icon('chat','Reply in chat'),text('span',ask)]:[]));
    const docs=el('documents');docs.replaceChildren();
    for(const d of view.documents || []){
      const state=d.excluded?['excluded','Skipped']:d.blocks&&d.translated>=d.blocks?['check','Translated']:d.translated?['partial','In progress']:['empty','Not started'];
      const li=document.createElement('li');if(state[0]==='check')li.className='done';
      li.title=d.path||'';li.append(icon(...state),text('span',d.title || d.path,'name'),text('span',d.excluded?'—':`${d.translated} / ${d.blocks}`,'num'));docs.append(li);
    }
    const more=(view.documents_total || 0)-(view.documents || []).length;
    if(more>0)docs.append(text('li',`+${more}`,'more'));
    el('source-lang').textContent=view.source_language || '';el('target-lang').textContent=view.target_language || '';
    const pairs=el('pairs'), open=new Set([...pairs.querySelectorAll('details[open]')].map(n=>n.dataset.index));pairs.replaceChildren();
    for(const [i,p] of (view.pairs || []).entries()){
      const pair=document.createElement('div');pair.className='pair';
      const source=document.createElement('div');source.append(text('p',p.source));
      const target=document.createElement('div');target.append(p.state==='done'?text('p',p.translation):text('p','—','missing'));
      if(p.state!=='done')target.lastChild.title='Not translated yet';
      pair.append(source,target);
      if(i<3)pairs.append(pair);else{const detail=document.createElement('details');detail.dataset.index=String(i);detail.open=open.has(String(i));detail.append(text('summary',`#${i+1}`),pair);pairs.append(detail);}
    }
    el('sample').hidden=!(view.pairs || []).length;
    lastStamp=new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});connection(lastStamp);
    send({method:'ui/notifications/size-changed',params:{height:document.documentElement.scrollHeight}});
  }
  function request(method,params){const id=++sequence;send({id,method,params});return new Promise((resolve,reject)=>{const timeout=setTimeout(()=>{pending.delete(id);reject(new Error('The host did not respond.'));},12000);pending.set(id,{resolve,reject,timeout});});}
  async function refresh(){
    if(!ready || !project || document.hidden || inflight===generation)return;
    const selected=project, revision=generation;inflight=revision;
    try{const result=await request('tools/call',{name:'view',arguments:{project:selected}});if(revision!==generation)return;if(result.isError)throw new Error('The project needs attention.');render(result.structuredContent?.view);}
    catch(error){if(revision===generation)connection(`${lastStamp?lastStamp+' · ':''}Updates unavailable · ask in chat`,true);}
    finally{if(inflight===revision)inflight=null;}
  }
  window.addEventListener('message',event=>{
    if(event.source!==window.parent)return;
    if(bridgeOrigin!==null && event.origin!==bridgeOrigin)return;
    const m=event.data;if(!m || m.jsonrpc!=='2.0')return;
    if(m.id===1){if(m.error){connection('This host cannot show the view · continue in chat',true);return;}bridgeOrigin=event.origin;ready=true;send({method:'ui/notifications/initialized',params:{}});return;}
    const p=pending.get(m.id);if(p){clearTimeout(p.timeout);pending.delete(m.id);m.error?p.reject(new Error(m.error.message)):p.resolve(m.result);return;}
    if(m.method==='ui/notifications/tool-input'){const v=m.params?.arguments?.project;if(typeof v==='string'){const changed=v!==project;project=v;generation++;if(changed){lastStamp=null;connection('…');}}}
    if(m.method==='ui/notifications/tool-result'){
      generation++;
      try{if(m.params?.isError)throw new Error('Project unavailable');render(m.params?.structuredContent?.view);}catch(error){connection('View unavailable · continue in chat',true);}
    }
  });
  connection('…');
  timer=setInterval(refresh,5000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh();});
  window.addEventListener('pagehide',()=>{clearInterval(timer);for(const p of pending.values()){clearTimeout(p.timeout);p.reject(new Error('View closed'));}pending.clear();});
  send({id:1,method:'ui/initialize',params:{protocolVersion:'2026-01-26',appInfo:{name:'book-studio-review',version:'%VERSION%'},appCapabilities:{}}});
})();
</script></body></html>'''

REVIEW_APP = _TEMPLATE.replace("%ICONS%", json.dumps(ICON_PATHS)).replace("%STAGES%", json.dumps(STAGE_VIEW))
