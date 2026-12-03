// Run the actual startup path, including a stale browser pointer to a cancelled run.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const elements=new Map(),calls=[];let bodies=[];
const el=id=>{if(!elements.has(id))elements.set(id,{value:id==='locale'?'en':'',textContent:'',hidden:false,disabled:false,options:[],replaceChildren(){},append(){}});return elements.get(id);};
const context=vm.createContext({
 document:{getElementById:el,querySelector:()=>({content:'token'}),documentElement:{},createElement:()=>({append(){}})},
 window:{addEventListener(){}},localStorage:{setItem(){},getItem(){return 'cancelled-old';},removeItem(){}},
 navigator:{},Headers,AbortController,DOMException,crypto:{randomUUID:()=> 'submission-one'},setTimeout:()=>1,clearTimeout(){},
 fetch:async(path,options)=>{calls.push(path);if(path==='/api/speech')return {ok:true,json:async()=>({})};if(path==='/api/opportunities')return {ok:true,json:async()=>[]};if(path==='/api/runs')return {ok:true,json:async()=>({runs:[]})};bodies.push(options.body);throw new Error('connection lost');}
});
vm.runInContext(fs.readFileSync('src/interview_simulator/static/app.js','utf8'),context);
(async()=>{
 await vm.runInContext('initialization',context);
 assert.equal(vm.runInContext('run',context),null,'startup must not adopt an interview');
 assert.equal(calls.some(path=>/cancelled-old|api\/active|api\/recent/.test(path)),false);
 vm.runInContext("run={run_id:'run-a',question:{ordinal:1,event_id:'event-a'},locale:'en',status:'active'};acknowledged=true;el('answer').value='Original answer';",context);
 await vm.runInContext('send(false)',context);assert.equal(el('answer').disabled,true);
 el('answer').value='Changed answer';await vm.runInContext('send(true)',context);
 assert.equal(bodies.length,2);assert.equal(bodies[0],bodies[1],'retry must preserve exact answer and submission ID');
 context.fetch=async()=>({ok:true,json:async()=>({status:'running',processed:1,assessed:1})});
 vm.runInContext("pendingSubmission=null;run={run_id:'run-a',question:null,locale:'en',status:'answered'};busy=false;",context);
 await vm.runInContext("pollReport('run-a')",context);assert.equal(el('start').disabled,true);
 vm.runInContext("busy=false;run={run_id:'run-b',question:null,locale:'en'};controls();",context);
 await vm.runInContext("pollReport('run-a')",context);assert.equal(el('start').disabled,false);
 vm.runInContext("drafts.set('old','old text');rawTranscript='old transcript';chunks=['old'];el('report').textContent='old report';resetSession();",context);
 assert.equal(el('report').textContent,'');assert.equal(vm.runInContext('drafts.size',context),0);assert.equal(vm.runInContext('rawTranscript',context),null);
 console.log('Browser initialization, cancelled pointer, idempotent retry, stale polling and reset passed');
 const nav=['connection-screen','models-screen','job-screen'].map(id=>({dataset:{screen:id},disabled:false,setAttribute(){},removeAttribute(){}}));
 context.document.querySelectorAll=selector=>selector==='[data-screen]'?nav:[];
 vm.runInContext("run={run_id:'locked',status:'active',locale:'ja'};busy=false;window.interviewUiLocale='en';controls();",context);
 assert.equal(nav.every(button=>button.disabled),true);
 assert.equal(el('ui-locale').disabled,true);
 assert.equal(vm.runInContext("goScreen('models-screen')",context),false);
 el('ui-locale').value='ja';vm.runInContext("el('ui-locale').onchange()",context);
 assert.equal(el('ui-locale').value,'en','language is frozen until cancellation');
 vm.runInContext('resetSession()',context);assert.equal(nav.some(button=>button.disabled),false);
 context.fetch=async()=>({ok:false,status:500,json:async()=>{throw new SyntaxError('HTML response')}});
 await assert.rejects(vm.runInContext("api('/synthetic-error')",context),error=>error.status===500&&!error.message.includes('Connection lost'));
 const message=vm.runInContext("failureText({code:'TEMPORARY_UNAVAILABLE',message:'503 internal details'})",context);
 assert.match(message,/Switch to a local AI model or another provider/);assert.doesNotMatch(message,/503/);
 // DEF-34: unmasked AUTHENTICATION_FAILED, RATE_LIMITED, TIMEOUT, PROVIDER_UNAVAILABLE
 const authMsg=vm.runInContext("failureText({code:'AUTHENTICATION_FAILED',message:'Google API key was rejected (API_KEY_INVALID). Check the key in Google AI Studio.'})",context);
 assert.match(authMsg,/API_KEY_INVALID/);assert.match(authMsg,/Your saved work is kept\./);assert.doesNotMatch(authMsg,/Switch to a local AI model/);
 const rateMsg=vm.runInContext("failureText({code:'RATE_LIMITED',retry_after_seconds:15})",context);
 assert.match(rateMsg,/rate limit/i);assert.match(rateMsg,/Retry after \{n\} seconds\.|15/);assert.match(rateMsg,/Your saved work is kept\./);
 const timeoutMsg=vm.runInContext("failureText({code:'TIMEOUT'})",context);
 assert.match(timeoutMsg,/timed out/i);assert.match(timeoutMsg,/Your saved work is kept\./);
 const unavailMsg=vm.runInContext("failureText({code:'PROVIDER_UNAVAILABLE'},'Could not connect to Google API over HTTPS. Check internet, VPN/proxy, or system certificates.')",context);
 assert.match(unavailMsg,/VPN\/proxy/);assert.match(unavailMsg,/Your saved work is kept\./);
 context.fetch=async()=>({ok:false,status:400,json:async()=>({detail:'Google API key was rejected (API_KEY_INVALID). Check the key in Google AI Studio.',failure:{code:'AUTHENTICATION_FAILED',message:'Google API key was rejected (API_KEY_INVALID). Check the key in Google AI Studio.'}})});
 await assert.rejects(vm.runInContext("api('/api/providers/google/connect',{method:'POST'})",context),error=>error.status===400&&/API_KEY_INVALID/.test(error.message)&&/Your saved work is kept\./.test(error.message));
 // DEF-28 & DEF-22: failureText spacing + savedRuns refresh on report done
 const budgetMsg=vm.runInContext("failureText({code:'CALL_BUDGET'})",context);
 assert.equal(budgetMsg.startsWith(' '),false,'failureText must not start with leading whitespace');
 const doneCalls=[];
 context.fetch=async(path)=>{doneCalls.push(path);if(path.includes('/report/status'))return {ok:true,json:async()=>({status:'done',assessed:8,examples_ready:0,report_state:'draft',path:'/tmp/r.md',report:'ok',failure:{code:'CALL_BUDGET'}})};if(path==='/api/runs')return {ok:true,json:async()=>({runs:[]})};return {ok:true,json:async()=>({runs:0})};};
 vm.runInContext("run={run_id:'run-done',question:null,locale:'en',status:'answered'};busy=false;",context);
 await vm.runInContext("pollReport('run-done')",context);
 assert.match(el('report-progress').textContent,/Draft report · The task allowance is exhausted/);
 assert.equal(doneCalls.includes('/api/runs'),true,'pollReport done must refresh savedRuns');
 // DEF-35 & DEF-21: setup.js live local auto-detection and empty Ollama connection guard
 const setupEls=new Map(),setupCalls=[];
 const makeNode=id=>{const node={id,value:id==='locale'?'en':'',textContent:'',hidden:false,disabled:false,checked:false,open:false,options:[],children:[],dataset:{},attributes:{},replaceChildren(){this.children=[];this.options=[];},append(...items){for(const item of items){this.children.push(item);if(item?.tagName==='option'){this.options.push(item);if(this.options.length===1&&!this.value)this.value=item.value;}}},setAttribute(k,v){this.attributes[k]=String(v);},removeAttribute(k){delete this.attributes[k];},addEventListener(){}};return node;};
 const setupEl=id=>{if(!setupEls.has(id))setupEls.set(id,makeNode(id));return setupEls.get(id);};
 const setupCtx=vm.createContext({
  document:{getElementById:setupEl,querySelector:()=>({content:'token'}),querySelectorAll:()=>[],documentElement:{},createElement:tag=>{const n=makeNode(tag);n.tagName=tag;return n;}},
  window:{addEventListener(){},workspaceText:(key,args={})=>key.replace(/\{(\w+)\}/g,(_,k)=>String(args[k]??'{'+k+'}'))},
  localStorage:{setItem(){},getItem(){return null;},removeItem(){}},
  navigator:{},Headers,AbortController,DOMException,crypto:{randomUUID:()=> 'setup-id'},setTimeout:()=>1,clearTimeout(){},
  fetch:async(path)=>{setupCalls.push(path);
   if(path==='/api/speech')return {ok:true,json:async()=>({})};
   if(path==='/api/opportunities')return {ok:true,json:async()=>[]};
   if(path==='/api/runs')return {ok:true,json:async()=>({runs:[]})};
   if(path==='/api/settings')return {ok:true,json:async()=>({workspace_id:'ws1',ollama_connections:[],plan:{evaluation:{provider:'local',model:'interview-local',max_output_tokens:1024},coaching:{provider:'local',model:'interview-local',max_output_tokens:2048},questions:{provider:'local',model:'interview-local',max_output_tokens:4096},summary:{provider:'local',model:'interview-local',max_output_tokens:2048},localization:{provider:'local',model:'interview-local',max_output_tokens:2048},generate_questions:false,generate_summary:false,max_calls:48}})};
   if(path==='/api/providers/local/models?refresh=true')return {ok:true,json:async()=>({models:[{id:'interview-local',name:'Qwen3.5-9B-Q6_K.gguf (running on :8080, ctx 32768)',running:true,endpoint:'http://127.0.0.1:8080/v1',gguf_file:'Qwen3.5-9B-Q6_K.gguf',n_ctx:32768,compatible:true}]})};
   return {ok:true,json:async()=>({})};
  }
 });
 vm.runInContext(fs.readFileSync('src/interview_simulator/static/app.js','utf8'),setupCtx);
 vm.runInContext(fs.readFileSync('src/interview_simulator/static/setup.js','utf8'),setupCtx);
 await new Promise(resolve=>setTimeout(resolve,25));
 assert.equal(setupCalls.includes('/api/providers/local/models?refresh=true'),true,'local models must auto-discover on startup');
 assert.match(setupEl('main-model').options[0]?.textContent||'',/Qwen3\.5-9B-Q6_K\.gguf \(running on :8080/);
 assert.match(setupEl('local-runtime-detail').textContent,/Qwen3\.5-9B-Q6_K\.gguf/);
 assert.equal(setupEl('local-offline-guide').hidden,true,'offline guide hides when local server is running');
 setupEl('provider').value='ollama';setupEl('ollama-connection').value='';
 await setupEl('reconnect-saved').onclick();
 assert.equal(setupCalls.some(p=>p.includes('/api/ollama//')),false,'empty Ollama connection must not call double-slash URL');
 assert.match(setupEl('provider-status').textContent,/Choose or create an Ollama connection first/);
 // Phase 1: Step 3 Role Strategy & Readiness Brief (#role-brief) rendering
 setupCtx.fetch=async(path)=>{setupCalls.push(path);
  if(path==='/api/opportunities')return {ok:true,json:async()=>[{reference:'acme-robotics/staff-ai-engineer',company:'Acme Robotics',role:'Staff AI Engineer',ready:true,reasons:[]}]};
  if(path.startsWith('/api/history'))return {ok:true,json:async()=>({runs:2})};
  if(path==='/api/opportunities/acme-robotics/staff-ai-engineer/brief')return {ok:true,json:async()=>({
   snapshot_version:2,
   requirements_summary:{match:6,partial:3,gap:1,unknown:2},
   recruiter_concerns:['Production latency SLO ownership','Cross-team architecture alignment'],
   swot:{strengths:['Deep ADK runtime experience'],weaknesses:['Limited hardware fleet ops'],opportunities:['Lead AI platform rollout'],threats:['Aggressive hiring timeline']},
   confirmation_required_claims:[{claim_id:'c1'},{claim_id:'c2'}]
  })};
  if(path.startsWith('/api/opportunities/acme-robotics/staff-ai-engineer/progress'))return {ok:true,json:async()=>({runs_completed:3,latest_score:84.5,score_delta:5.0})};
  return {ok:true,json:async()=>({})};
 };
 await vm.runInContext('jobs()',setupCtx);
 assert.equal(setupCalls.includes('/api/opportunities/acme-robotics/staff-ai-engineer/brief'),true,'ready opportunity must fetch /brief');
 assert.equal(setupEl('role-brief').hidden,false,'role-brief card must be visible when brief loads');
 assert.match(setupEl('role-brief-progress').textContent,/Past completed runs: 3 · Latest score: 84\.5\/100 \(\+5\.0\)/);
 assert.equal(setupEl('role-brief-progress').hidden,false);
 assert.deepEqual(setupEl('role-brief-pills').children.map(n=>n.textContent),['Match: 6','Partial: 3','Gap: 1','Unknown: 2']);
 assert.equal(setupEl('role-brief-claims').textContent,'2 claims need confirmation');
 assert.equal(setupEl('role-brief-claims').hidden,false);
 assert.deepEqual(setupEl('role-brief-concerns').children.map(n=>n.textContent),['Production latency SLO ownership','Cross-team architecture alignment']);
 assert.equal(setupEl('role-brief-swot').children[0].textContent,'Strength: Deep ADK runtime experience');
 assert.equal(setupEl('role-brief-swot').children.length,4);
 // Phase 3: Coaching turn, unverified badge, action-item toggle, and Grant +12 calls
 const coachCalls=[];
 setupCtx.window.confirm=()=>true;
 setupCtx.fetch=async(path,options={})=>{
  coachCalls.push({path,method:options.method||'GET',body:options.body?JSON.parse(options.body):null});
  if(path==='/api/runs/run-coach/report/status')return {ok:true,json:async()=>({status:'done',assessed:8,examples_ready:0,report_state:'draft',path:'/tmp/r.md',report:'draft',failure:{code:'CALL_BUDGET'}})};
  if(path==='/api/runs/run-coach/coach')return {ok:true,json:async()=>({turns:[],action_items:[]})};
  if(path==='/api/runs/run-coach/coach/turns')return {ok:true,json:async()=>({
   reply:'Anchor your answer on confirmed system latency work.',
   confirmed_facts:[{fact_id:'fact-01',statement:'Cut p99 latency by 40%.'}],
   suggested_framing:['Start with the user impact before architecture.'],
   unverified_gaps:['Claimed 99.999% SLA not in PersonalWiki (unverified-in-personalwiki)'],
   action_items:[{id:42,title:'Practice SLO story',action_text:'Rehearse STAR story with confirmed metrics',status:'open'}]
  })};
  if(path==='/api/coaching/action-items/42')return {ok:true,json:async()=>({id:42,status:'practised'})};
  if(path==='/api/runs/run-coach/report/grant-calls')return {ok:true,json:async()=>({granted:12,max_calls:60})};
  if(path==='/api/runs/run-coach/report/start')return {ok:true,json:async()=>({started:true})};
  if(path==='/api/runs/run-coach')return {ok:true,json:async()=>({run_id:'run-coach',status:'answered',revision:2,locale:'en',report_state:'running'})};
  if(path==='/api/runs')return {ok:true,json:async()=>({runs:[]})};
  return {ok:true,json:async()=>({runs:0})};
 };
 vm.runInContext("run={run_id:'run-coach',question:null,locale:'en',status:'answered',revision:1};busy=false;",setupCtx);
 await vm.runInContext("pollReport('run-coach')",setupCtx);
 assert.equal(setupEl('coach-panel').hidden,false,'coach-panel must show after report loads');
 assert.equal(setupEl('grant-calls').hidden,false,'grant-calls must show on CALL_BUDGET pause');
 setupEl('coach-input').value='How do I improve my lowest topic?';
 await setupEl('coach-send').onclick();
 assert.equal(coachCalls.some(c=>c.path==='/api/runs/run-coach/coach/turns'&&c.method==='POST'),true);
 assert.equal(setupEl('coach-transcript').children.length,1,'coach turn must render in transcript');
 const collectText=node=>typeof node==='string'?node:(node?.textContent||'')+(node?.children?node.children.map(collectText).join(' '):'');
 const turnText=collectText(setupEl('coach-transcript').children[0]);
 assert.match(turnText,/fact-01/);assert.match(turnText,/unverified-in-personalwiki/);
 assert.equal(setupEl('action-plan-list').children.length,1,'action item must render in checklist');
 const actionSelect=setupEl('action-plan-list').children[0].children.find(c=>c.tagName==='select');
 actionSelect.value='practised';
 await actionSelect.onchange();
 assert.equal(coachCalls.some(c=>c.path==='/api/coaching/action-items/42'&&c.method==='PATCH'&&c.body?.status==='practised'),true,'action item toggle must PATCH status');
 await setupEl('grant-calls').onclick();
 assert.equal(coachCalls.some(c=>c.path==='/api/runs/run-coach/report/grant-calls'&&c.method==='POST'&&c.body?.extra===12),true,'grant-calls must POST +12 calls');
 const msg503=vm.runInContext("failureText({code:'TEMPORARY_UNAVAILABLE',http_status:503,message:'Provider temporarily overloaded (HTTP 503). Retry shortly or switch models.'})",setupCtx);
 assert.match(msg503,/HTTP 503/);
 assert.doesNotMatch(msg503,/The selected AI model is unavailable/);
 console.log('Navigation lock, frozen language, non-JSON server error, unmasked provider errors, failureText spacing, local auto-detection, Ollama guard, Role Strategy Brief, Career Coach, Action Plan and Call-Grant passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
