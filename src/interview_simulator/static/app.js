let run=null, recorder=null, chunks=[], stream=null, submitting=false, pendingSubmission=null, answerMode='text', rawTranscript=null;
let reviewCursor=null; const drafts=new Map(), opportunityLabels=new Map(), readyOpportunities=new Set();
let currentBrief=null, currentProgress=null, briefRequestSeq=0, preCoachSessionId=null, coachBusy=false;
const el=id=>document.getElementById(id), w=(key,args={})=>window.workspaceText?.(key,args)||key;
const setStatusState=(node,state)=>{if(!node?.setAttribute)return;if(state)node.setAttribute('data-state',state);else node.removeAttribute('data-state');};
const msg=(s,isError=false)=>{const statusEl=el('status');statusEl.textContent=s;setStatusState(statusEl,isError?'error':null);};
let activeScreenId='connection-screen';
let sessionEpoch=0, preparationRequest=null, preparing=false;const requests=new Set();
const providerAdvice='The selected AI model is unavailable or could not complete this task. Switch to a local AI model or another provider. Your saved work is kept.';
function workspaceLocked(){return busy||window.modelTestRunning||preparing||!!run&&['preparing','ready','active','paused','preparation_failed'].includes(run.status);}
window.workspaceLocked=workspaceLocked;
const words={
en:{title:'Interview Simulator',intro:'Choose a prepared opportunity. Review your selected text providers before practice.',start:'Start practice',paused:'Practice paused. Select Resume to continue.',cancelled:'Practice cancelled. Start a new run to practice again.',fixed:'Fixed practice',adaptive:'Adaptive question order',play:'Play question',record:'Record answer',stop:'Stop recording',answer:'Confirm or correct your answer before submitting',submit:'Confirm answer',skip:'Skip question',report:'Generate report',history:'Previous practice runs',notReady:'not ready',greeting:'Play greeting',closing:'Play closing',inProgress:'Interview in progress',readyReport:'All ten questions answered. Generate your report.',transcribing:'Transcribing locally…',review:'Review and correct the transcript, then confirm.',recording:'Recording your answer…',starting:'Starting your selected assessment…',progress:'Report in progress',scored:'scored',processed:'processed',saved:'Saved',retry:'Report generation stopped. Select Generate report to retry saved work.'},
ja:{title:'面接シミュレーター',intro:'準備済みの応募先を選び、練習前にテキスト処理の接続先を確認してください。',start:'練習を開始',paused:'練習を一時停止しました。再開を選んで続けてください。',cancelled:'練習を取り消しました。新しい練習を開始してください。',fixed:'固定練習',adaptive:'適応型の質問順',play:'質問を再生',record:'回答を録音',stop:'録音を停止',answer:'音声認識の文章を確認・修正してから送信してください',submit:'回答を確定',skip:'質問を省略',report:'レポートを作成',history:'過去の練習回数',notReady:'準備未完了',greeting:'挨拶を再生',closing:'締めの言葉を再生',inProgress:'面接練習中',readyReport:'10問が終了しました。レポートを作成してください。',transcribing:'端末内で音声を文字に変換しています…',review:'認識結果を確認・修正してから確定してください。',recording:'回答を録音しています…',starting:'選択したモデルで評価を開始しています…',progress:'レポート作成中',scored:'採点済み',processed:'処理済み',saved:'保存先',retry:'レポート作成が停止しました。「レポートを作成」を押すと保存済みの結果から再開できます。'},
'zh-Hant':{title:'面試模擬器',intro:'請選擇已準備好的應徵機會，並在練習前確認文字處理的供應商。',start:'開始練習',paused:'練習已暫停。請選擇繼續。',cancelled:'練習已取消。請開始新的練習。',fixed:'固定練習',adaptive:'適應式題目順序',play:'播放題目',record:'錄製回答',stop:'停止錄音',answer:'提交前請確認或修正語音辨識文字',submit:'確認回答',skip:'略過此題',report:'產生報告',history:'過去練習次數',notReady:'尚未就緒',greeting:'播放開場白',closing:'播放結語',inProgress:'面試練習進行中',readyReport:'十道題目已完成。請產生報告。',transcribing:'正在本機轉寫語音…',review:'請檢查並修正轉寫文字，再確認回答。',recording:'正在錄製回答…',starting:'正在使用所選模型開始評估…',progress:'正在產生報告',scored:'已評分',processed:'已處理',saved:'已儲存',retry:'報告產生已中斷。按「產生報告」可接續已儲存的結果。'}};
const tr=key=>words[window.uiLocale?.()||'en'][key];
const token=document.querySelector('meta[name="interview-token"]').content;
let busy=false, acknowledged=false, playback=null, recordTimer=null, pollTimer=null;
let speechReady=null, mediaOperation=null;
const voiceWords={
 en:{ready:'Local voice is ready.',missing:'Voice setup is incomplete. Check the local whisper model, ffmpeg, and voice settings; typed answers still work.',browser:'Microphone recording is unavailable in this browser. Open this address in Safari, Chrome, or Edge.',loading:'Preparing local audio…',playing:'Playing audio…',permission:'Waiting for microphone permission. Allow access in your browser, or press Stop.',cancel:'Stop audio / cancel',stopped:'Audio stopped.',timeout:'Audio operation timed out. Check your setup and try again.',permissionError:'Microphone access failed. Check browser and macOS microphone permissions, or type your answer.'},
 ja:{ready:'ローカル音声の準備ができています。',missing:'音声設定が未完了です。whisperモデル、ffmpeg、音声設定を確認してください。文字入力は利用できます。',browser:'このブラウザーでは録音できません。Safari、Chrome、Edgeで開いてください。',loading:'音声を準備しています…',playing:'音声を再生しています…',permission:'マイクの許可を待っています。ブラウザーで許可するか、停止してください。',cancel:'音声を停止／キャンセル',stopped:'音声を停止しました。',timeout:'音声処理がタイムアウトしました。設定を確認してください。',permissionError:'マイクにアクセスできません。ブラウザーとmacOSのマイク許可を確認するか、文字で回答してください。'},
 'zh-Hant':{ready:'本機語音已就緒。',missing:'語音設定尚未完成。請檢查whisper模型、ffmpeg及語音設定；仍可輸入文字回答。',browser:'此瀏覽器無法錄音。請使用Safari、Chrome或Edge開啟。',loading:'正在準備本機語音…',playing:'正在播放語音…',permission:'正在等候麥克風權限。請在瀏覽器允許存取，或按停止。',cancel:'停止語音／取消',stopped:'語音已停止。',timeout:'語音處理逾時。請檢查設定後重試。',permissionError:'無法存取麥克風。請檢查瀏覽器及macOS的麥克風權限，或輸入文字回答。'}};
const vt=key=>voiceWords[window.uiLocale?.()||'en'][key];
function microphoneSupported(){return !!(navigator.mediaDevices?.getUserMedia&&typeof MediaRecorder!=='undefined');}
function voiceStatus(){
 if(!speechReady)return;
 el('voice-status').textContent=!microphoneSupported()?vt('browser'):speechReady.asr_ready&&speechReady.tts_by_language?.[run?.locale||el('locale').value]?vt('ready'):vt('missing');
}

async function response(path, options={}) {
  const headers=new Headers(options.headers||{});
  headers.set('X-Interview-Token',token);
  const epoch=sessionEpoch, controller=new AbortController();requests.add(controller);
  const abort=()=>controller.abort();options.signal?.addEventListener('abort',abort,{once:true});
  try{
    const r=await fetch(path,{...options,signal:controller.signal,headers});
    if(epoch!==sessionEpoch)throw new DOMException('Stale operation','AbortError');
    if(!r.ok){let value;try{value=await r.json();}catch{value={detail:w('The server could not complete this request. Your saved work is kept. Reload and try again.')};}const failure=value.failure;
      const detail=failure?failureText(failure,value.detail):w(value.detail);
      const error=new Error(!failure&&detail===value.detail&&window.uiLocale?.()!=='en'?w('Request needs attention. Check settings and saved interview state.'):detail||w('Request needs attention. Check settings and saved interview state.'));
      error.status=r.status;error.failure=failure;throw error;}
    return r;
  }catch(e){if(e.name==='AbortError'||e.status)throw e;throw new Error(w('Connection lost. Check the server and try again.'));}
  finally{requests.delete(controller);options.signal?.removeEventListener('abort',abort);}

}
async function api(path,options={}){const epoch=sessionEpoch,body=await (await response(path,options)).json();if(epoch!==sessionEpoch)throw new DOMException('Stale operation','AbortError');return body;}
function controls(){
  const active=!!run&&['active','paused'].includes(run.status);
  const locked=workspaceLocked();
  if(document.querySelectorAll)for(const button of document.querySelectorAll('[data-screen]'))button.disabled=!!window.modelTestRunning||!!locked&&['connection-screen','models-screen','job-screen'].includes(button.dataset.screen);
  if(el('ui-locale'))el('ui-locale').disabled=!!locked||!!run;
  if(el('home-link'))el('home-link').setAttribute?.('aria-disabled',String(!!locked));
  if(el('review-nav'))el('review-nav').disabled=!!window.modelTestRunning||preparing||!run;
  for(const id of ['play','ceremony'])el(id).disabled=busy||!!pendingSubmission||!speechReady?.tts_by_language?.[run?.locale||el('locale').value];
  el('record').disabled=busy||!!pendingSubmission||!speechReady?.asr_ready||!microphoneSupported();
  for(const id of ['submit','skip'])el(id).disabled=busy||!acknowledged;
  el('answer').disabled=busy||!!pendingSubmission;
  el('start').disabled=busy||active;
  el('job').disabled=busy||active;
  el('locale').disabled=busy||active;el('flow').disabled=busy||active;
  if(el('practice-mode'))el('practice-mode').disabled=busy||active;
  el('evaluate').disabled=busy||run?.status!=='answered';
  for(const id of ['retry-report'])if(el(id))el(id).hidden=!run||run.status!=='answered'||run.report_state==='complete';
  for(const id of ['download-md','download-html','print-report'])if(el(id))el(id).disabled=busy||run?.status!=='answered';
  for(const id of ['previous','review-answers','pause-run','cancel-run','restart-run']) if(el(id))el(id).disabled=busy||!!pendingSubmission;
  if(el('pause-run'))el('pause-run').hidden=!run||run.status!=='active'||run.editable===false;
  if(el('cancel-run')){el('cancel-run').hidden=!preparing&&(!run||(run.editable===false&&run.status!=='preparation_failed')||run.status==='cancelled');el('cancel-run').disabled=busy&&!preparing||!!pendingSubmission;}
  if(el('resume-run'))el('resume-run').hidden=run?.status!=='paused';
  if(el('resume-job'))el('resume-job').hidden=run?.status!=='paused';
  if(el('extend-record'))el('extend-record').disabled=!!(el('record').disabled||!el('answer').value.trim()||answerLength()>=6000||el('answer').readOnly);
  if(el('answer-count'))el('answer-count').textContent=w('{n} / 6,000 characters',{n:answerLength()});
  if(answerLength()>6000&&!pendingSubmission)el('submit').disabled=true;
}
function briefItemText(item){
  if(typeof item==='string')return item.trim();
  if(item&&typeof item==='object')return String(item.concern||item.text||item.summary||item.statement||item.title||item.description||'').trim();
  return '';
}
function renderRoleBrief(brief){
  const card=el('role-brief');
  if(!card)return;
  if(!brief||typeof brief!=='object'){card.hidden=true;return;}
  const pillsEl=el('role-brief-pills'),claimsEl=el('role-brief-claims'),concernsEl=el('role-brief-concerns'),concernsWrap=el('role-brief-concerns-wrap'),swotEl=el('role-brief-swot'),swotWrap=el('role-brief-swot-wrap');
  const summary=brief.requirements_summary||{};
  if(pillsEl){
    pillsEl.replaceChildren();
    for(const [kind,labelKey] of [['match','Match: {n}'],['partial','Partial: {n}'],['gap','Gap: {n}'],['unknown','Unknown: {n}']]){
      const pill=document.createElement('span');pill.className='brief-pill';pill.setAttribute?.('data-kind',kind);
      pill.textContent=w(labelKey,{n:Number(summary[kind]||0)});pillsEl.append(pill);
    }
  }
  const claimsCount=Array.isArray(brief.confirmation_required_claims)?brief.confirmation_required_claims.length:Number(brief.confirmation_required_claims||0);
  if(claimsEl){
    claimsEl.textContent=claimsCount>0?w('{n} claims need confirmation',{n:claimsCount}):'';
    claimsEl.hidden=!(claimsCount>0);
  }
  const concerns=(Array.isArray(brief.recruiter_concerns)?brief.recruiter_concerns:[]).map(briefItemText).filter(Boolean).slice(0,4);
  if(concernsEl){
    concernsEl.replaceChildren();
    for(const text of concerns){const li=document.createElement('li');li.textContent=text;concernsEl.append(li);}
  }
  if(concernsWrap)concernsWrap.hidden=!concerns.length;
  const swotItems=[];
  if(Array.isArray(brief.swot)){
    for(const item of brief.swot){const text=briefItemText(item);if(text)swotItems.push(text);}
  }else if(brief.swot&&typeof brief.swot==='object'){
    for(const [key,label] of [['strengths','Strength'],['weaknesses','Weakness'],['opportunities','Opportunity'],['threats','Threat']]){
      const entries=Array.isArray(brief.swot[key])?brief.swot[key]:[];
      const first=entries.map(briefItemText).find(Boolean);
      if(first)swotItems.push(`${w(label)}: ${first}`);
    }
  }
  if(swotEl){
    swotEl.replaceChildren();
    for(const text of swotItems.slice(0,4)){const li=document.createElement('li');li.textContent=text;swotEl.append(li);}
  }
  if(swotWrap)swotWrap.hidden=!swotItems.length;
  card.hidden=false;
}
function renderRoleProgress(progress){
  const elProg=el('role-brief-progress');
  if(!elProg)return;
  if(!progress||typeof progress!=='object'){elProg.hidden=true;elProg.textContent='';return;}
  const runs=Number(progress.runs_completed??progress.completed_runs??progress.run_count??(Array.isArray(progress.runs)?progress.runs.length:0));
  if(!runs||runs<=0){elProg.hidden=true;elProg.textContent='';return;}
  const score=progress.latest_score??progress.latest_overall??progress.average_score;
  const delta=progress.score_delta??progress.delta;
  const deltaText=typeof delta==='number'&&delta!==0?` (${delta>0?'+':''}${delta.toFixed(1)})`:'';
  elProg.textContent=typeof score==='number'?w('Past completed runs: {runs} · Latest score: {score}/100',{runs,score:score.toFixed(1)})+deltaText:w('Past completed runs: {runs}',{runs});
  elProg.hidden=false;
}
async function loadRoleBrief(){
  const ref=el('job')?.value||'';
  preCoachSessionId=null;
  if(el('pre-coach-panel'))el('pre-coach-panel').hidden=true;
  if(el('pre-coach-transcript'))el('pre-coach-transcript').replaceChildren();
  if(!ref||!readyOpportunities.has(ref)||!ref.includes('/')){
    currentBrief=null;currentProgress=null;if(el('role-brief'))el('role-brief').hidden=true;renderRoleProgress(null);return;
  }
  const seq=++briefRequestSeq;
  const [company,opp]=ref.split('/',2);
  try{
    const brief=await api(`/api/opportunities/${encodeURIComponent(company)}/${encodeURIComponent(opp)}/brief`);
    if(seq!==briefRequestSeq)return;
    currentBrief=brief;renderRoleBrief(brief);
  }catch{
    if(seq===briefRequestSeq){currentBrief=null;if(el('role-brief'))el('role-brief').hidden=true;}
    return;
  }
  try{
    const progress=await api(`/api/opportunities/${encodeURIComponent(company)}/${encodeURIComponent(opp)}/progress?locale=${encodeURIComponent(el('locale')?.value||'en')}`);
    if(seq!==briefRequestSeq)return;
    currentProgress=progress;renderRoleProgress(progress);
  }catch{
    if(seq===briefRequestSeq){currentProgress=null;renderRoleProgress(null);}
  }
}
async function jobs(){
  const selected=el('job').value;
  const items=await api('/api/opportunities');el('job').replaceChildren();opportunityLabels.clear();readyOpportunities.clear();
  for(const j of items){const label=j.company+' — '+j.role;opportunityLabels.set(j.reference,label);if(j.ready)readyOpportunities.add(j.reference);const o=document.createElement('option');o.value=j.reference;o.textContent=label+(j.ready?'':' ('+tr('notReady')+': '+j.reasons.join('; ')+')');o.disabled=!j.ready;el('job').append(o);}
  if(selected)el('job').value=selected;
  await updateHistory();
}
async function updateHistory(){
  if(!el('job').value){currentBrief=null;if(el('role-brief'))el('role-brief').hidden=true;return;}
  try{const v=await api('/api/history?opportunity='+encodeURIComponent(el('job').value)+'&locale='+encodeURIComponent(el('locale').value));el('history').textContent=tr('history')+': '+v.runs;}catch(e){el('history').textContent='';}
  await loadRoleBrief();
}
function show(v){
  window.interviewUiLocale??=window.uiLocale?.()||'en';
  reviewCursor=null;el('answer').readOnly=false;if(run?.question?.event_id!==v.question?.event_id){rawTranscript=null;answerMode='text';}run=v;if(el('job')&&v.opportunity)el('job').value=v.opportunity;el('locale').value=v.locale;translateUI();
  el('flow').value=v.flow_mode||'fixed';el('question').textContent=v.question?`${v.question.ordinal}/10 — ${v.question.text}`:'';
  msg((v.flow_note?v.flow_note+' ':'')+(v.greeting||v.closing||(v.status==='paused'?tr('paused'):v.status==='cancelled'?tr('cancelled'):v.question?tr('inProgress'):tr('readyReport'))));
  el('ceremony').hidden=!(v.greeting||v.closing);
  el('ceremony').textContent=v.greeting?tr('greeting'):tr('closing');
  for(const id of ['answer','submit','skip','play','record','extend-record'])el(id).hidden=!v.question;
  el('evaluate').hidden=v.status!=='answered';el('stop').hidden=true;
  if(el('progress'))el('progress').textContent=v.question?w('Question {n} of 10',{n:v.question.ordinal}):w('{n} of 10 confirmed',{n:v.answered||0});
  if(el('interview-progress'))el('interview-progress').value=v.answered||0;
  if(el('run-label'))el('run-label').textContent=(v.company&&v.role)?`${v.company} — ${v.role}`:(opportunityLabels.get(v.opportunity)||v.opportunity||'');
  if(el('save-state'))el('save-state').textContent='';
  if(el('continue-forward'))el('continue-forward').hidden=true;
  if(el('answer-review'))el('answer-review').hidden=true;
  if(v.question)el('answer').value=drafts.get(v.question.event_id)||'';
  goScreen(v.status==='cancelled'?'job-screen':'interview-screen');
  for(const id of ['retry-preparation','baseline-preparation'])if(el(id))el(id).hidden=v.status!=='preparation_failed';
  const prepFail=failureText(v.preparation_error);
  if(v.status==='preparation_failed')msg(w('Preparation needs attention. Retry or use native fixed questions.')+(prepFail?' '+prepFail:''),true);
  acknowledged=false;controls();
  if(v.question){const event=v.question.event_id;
    api(`/api/runs/${v.run_id}/present/${v.question.ordinal}/${event}`,{method:'POST'}).then(()=>{
      if(run?.question?.event_id===event){acknowledged=true;controls();}
    }).catch(e=>{if(e.name!=='AbortError')msg(e.message,true);});
  }
}
el('job').onchange=()=>{preparationRequest=null;updateHistory();};
el('locale').onchange=()=>{translateUI();jobs().catch(e=>{if(e.name!=='AbortError')msg(e.message,true);});};
el('start').onclick=async()=>{
  if(busy||run?.question||run?.status==='paused')return;window.interviewUiLocale=window.uiLocale?.()||'en';busy=true;preparing=true;controls();goScreen('interview-screen');msg(w('Preparing the interview. Please wait…'));preparationRequest??=crypto.randomUUID();
  try{const v=await api('/api/runs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({opportunity:el('job').value,locale:el('locale').value,flow_mode:el('flow').value,cloud_consent:!!el('cloud-consent')?.checked,request_id:preparationRequest})});
    resetSession();show(v);await savedRuns();
  }catch(e){if(e.name!=='AbortError')msg(e.message,true);}finally{preparing=false;busy=false;controls();}
};
async function send(skipped){
  if(busy||submitting||!acknowledged||!run?.question)return;
  if(!skipped&&!pendingSubmission&&answerLength()>6000){msg(w('Shorten your answer to 6,000 characters before confirming. Your full draft is kept.'),true);return;}
  submitting=true;busy=true;
  pendingSubmission=pendingSubmission||{runId:run.run_id,url:reviewCursor!==null?`/api/runs/${run.run_id}/answers/${reviewCursor}`:`/api/runs/${run.run_id}/answers`,method:reviewCursor!==null?'PUT':'POST',body:reviewCursor!==null?{text:skipped?'':el('answer').value,submission_id:crypto.randomUUID(),revision:run.revision,skipped}:{ordinal:run.question.ordinal,text:skipped?'':el('answer').value,submission_id:crypto.randomUUID(),input_mode:answerMode,skipped,raw_transcript:skipped?null:rawTranscript,revision:run.revision}};
  controls();
  try{const v=await api(pendingSubmission.url||`/api/runs/${pendingSubmission.runId}/answers`,{method:pendingSubmission.method||'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(pendingSubmission.body)});
    const edited=reviewCursor!==null;drafts.delete(run.question.event_id);pendingSubmission=null;answerMode='text';rawTranscript=null;el('answer').value='';const nextRun=edited?await api('/api/runs/'+run.run_id):v;show(nextRun);if(edited)await reviewAnswers(true);if(el('save-state')&&(edited||!nextRun.question))el('save-state').textContent=w('Answer saved');
  }catch(e){if(e.status===400||e.status===409||e.status===422)pendingSubmission=null;msg(e.message,true);}
  finally{busy=false;submitting=false;controls();}
}
el('submit').onclick=()=>send(false);el('skip').onclick=()=>send(true);
function beginMedia(milliseconds){
  const operation={controller:new AbortController(),timer:null,cancelled:false,cancelPlayback:null};
  operation.timer=setTimeout(()=>operation.controller.abort(new Error(vt('timeout'))),milliseconds);
  mediaOperation=operation;busy=true;controls();el('stop').hidden=false;el('stop').textContent=vt('cancel');
  return operation;
}
function endMedia(operation){
  stopCountdown();clearTimeout(operation.timer);
  if(mediaOperation===operation){mediaOperation=null;busy=false;el('stop').hidden=true;controls();}
}
function mediaMessage(error,operation){
  if(operation.cancelled)return;
  msg(operation.controller.signal.aborted?vt('timeout'):error.message,true);
}
async function play(kind){
  if(busy||pendingSubmission||!run)return;
  const operation=beginMedia(120000);let url;msg(vt('loading'));
  try{
    const path=kind==='question'?'question-audio'+(reviewCursor!==null?'?ordinal='+reviewCursor:''):`ceremony-audio/${kind}`;
    const result=await response(`/api/runs/${run.run_id}/${path}`,{signal:operation.controller.signal});
    url=URL.createObjectURL(await result.blob());
    if(operation.controller.signal.aborted)throw new Error(vt('stopped'));
    clearTimeout(operation.timer);operation.timer=setTimeout(()=>operation.controller.abort(),240000);
    playback=new Audio(url);msg(vt('playing'));
    await new Promise((resolve,reject)=>{
      operation.cancelPlayback=()=>{playback?.pause();reject(new Error(vt('stopped')));};
      operation.controller.signal.addEventListener('abort',operation.cancelPlayback,{once:true});
      playback.onended=resolve;playback.onerror=()=>reject(new Error(w('Audio playback failed. Check your browser audio output.')));
      playback.play().catch(reject);
    });
    if(!operation.cancelled)msg(run.question?tr('inProgress'):tr('readyReport'));
  }catch(e){mediaMessage(e,operation);}finally{
    playback?.pause();if(url)URL.revokeObjectURL(url);playback=null;endMedia(operation);
  }
}
el('play').onclick=()=>play('question');el('ceremony').onclick=()=>play(run.greeting?'greeting':'closing');
async function recordAnswer(append=false){
  if(busy||pendingSubmission||!run?.question)return;
  if(append&&(!el('answer').value.trim()||answerLength()>=6000))return;
  if(!microphoneSupported()){msg(vt('browser'),true);return;}
  const operation=beginMedia(30000);
  const context={runId:run.run_id,eventId:run.question.event_id,locale:run.locale,base:el('answer').value,raw:rawTranscript};
  msg(vt('permission'));
  try{
    // getUserMedia itself cannot be aborted: close any stream granted after cancellation.
    const requested=navigator.mediaDevices.getUserMedia({audio:true}).then(value=>{
      if(operation.controller.signal.aborted){value.getTracks().forEach(t=>t.stop());throw new Error(vt('stopped'));}
      return value;
    });
    stream=await Promise.race([requested,new Promise((_,reject)=>operation.controller.signal.addEventListener('abort',()=>reject(new Error(vt('timeout'))),{once:true}))]);
    clearTimeout(operation.timer);
    const mime=['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus'].find(type=>MediaRecorder.isTypeSupported(type));
    chunks=[];recorder=mime?new MediaRecorder(stream,{mimeType:mime}):new MediaRecorder(stream);
    let recordingError=null;
    recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
    recorder.onstop=async()=>{
      stopCountdown();stream.getTracks().forEach(t=>t.stop());stream=null;
      el('stop').hidden=false;el('stop').textContent=vt('cancel');msg(tr('transcribing'));
      operation.timer=setTimeout(()=>operation.controller.abort(new Error(vt('timeout'))),300000);
      try{
        if(recordingError)throw recordingError;
        if(!chunks.length)throw new Error('No audio was recorded. Try again or type your answer.');
        const type=recorder.mimeType||mime||'audio/webm';
        const extension=type.includes('mp4')?'m4a':type.includes('ogg')?'ogg':'webm';
        const form=new FormData();form.append('audio',new Blob(chunks,{type}),`answer.${extension}`);
        const v=await api('/api/transcribe/'+context.locale,{method:'POST',body:form,signal:operation.controller.signal});
        if(!operation.controller.signal.aborted&&mediaOperation===operation&&run?.run_id===context.runId&&run?.question?.event_id===context.eventId){
          if(typeof v.text!=='string'||!v.text.trim())throw new Error(w('No speech was recognized. Your previous answer is kept.'));
          el('answer').value=append?context.base+'\n\n'+v.text:v.text;
          // Preserve prior recorded segments when extending a voice recording.
          rawTranscript=append&&context.raw?context.raw+'\n\n'+v.text:v.text;
          drafts.set(context.eventId,el('answer').value);answerMode='voice';
          if(v.limited)el('recording-warning').textContent=w('This segment reached three minutes. Only the first three minutes were transcribed.');
          msg(answerLength()>6000?w('Shorten your answer to 6,000 characters before confirming. Your full draft is kept.'):tr('review'),answerLength()>6000);
        }
      }catch(e){mediaMessage(e,operation);}finally{endMedia(operation);}
    };
    recorder.onerror=()=>{recordingError=new Error('Recording failed; retry or type your answer.');if(recorder.state==='recording')recorder.stop();};
    recorder.start();startCountdown();
    el('stop').hidden=false;el('stop').textContent=tr('stop');msg(tr('recording'));
  }catch(e){stream?.getTracks().forEach(t=>t.stop());stream=null;if(!operation.cancelled)msg(operation.controller.signal.aborted?vt('timeout'):vt('permissionError')+' '+e.message,true);endMedia(operation);}
}
el('record').onclick=()=>recordAnswer(false);
el('extend-record').onclick=()=>recordAnswer(true);
el('stop').onclick=()=>{
  if(recorder?.state==='recording'){recorder.stop();return;}
  if(mediaOperation){mediaOperation.cancelled=true;mediaOperation.controller.abort();msg(vt('stopped'));}
};
async function pollReport(runId){
  const v=await api(`/api/runs/${runId}/report/status`);
  if(run?.run_id!==runId)return;
  run.report_state=v.report_state;run.assessment_version=v.assessment_version;
  if(v.status==='running'){if(el('report-progress'))el('report-progress').textContent=w('{scored}/10 scored · {examples}/10 examples ready',{scored:v.assessed,examples:v.examples_ready||0});if(el('stop-report'))el('stop-report').hidden=false;busy=true;controls();msg(`${tr('progress')}: ${v.processed}/10 ${tr('processed')}, ${v.assessed}/10 ${tr('scored')}.`);pollTimer=setTimeout(()=>pollReport(runId).catch(e=>{busy=false;controls();msg(e.message,true);}),2000);}
  else{busy=false;controls();if(el('stop-report'))el('stop-report').hidden=true;if(v.status==='done'){const failNote=failureText(v.failure);if(el('report-progress'))el('report-progress').textContent=w('{scored}/10 scored · {examples}/10 examples ready',{scored:v.assessed,examples:v.examples_ready||0})+' · '+w(v.report_state==='complete'?'Final report':'Draft report')+(failNote?' · '+failNote:'');if(el('grant-calls'))el('grant-calls').hidden=!(v.report_state!=='complete'&&v.failure?.code==='CALL_BUDGET');el('report').innerHTML=v.html||'';if(!v.html)el('report').textContent=v.report;for(const [id,name] of [['download-md','Markdown'],['download-html','HTML']])el(id).textContent=w(v.report_state==='complete'?'Download {format}':'Download draft {format}',{format:name});goScreen('report-screen');msg(tr('saved')+': '+v.path);await updateHistory();await savedRuns();await loadRunCoaching(runId);}else msg(v.error||tr('retry'),true);}
}
el('evaluate').onclick=async()=>{
  if(busy||!run)return;busy=true;controls();msg(tr('starting'));const runId=run.run_id;
  try{goScreen('report-screen');await api(`/api/runs/${runId}/report/start`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:run.revision})});run=await api('/api/runs/'+runId);reviewCursor=null;controls();await pollReport(runId);}catch(e){busy=false;controls();msg(e.message,true);}
};
window.addEventListener('pagehide',()=>{mediaOperation?.controller.abort();stream?.getTracks().forEach(t=>t.stop());playback?.pause();stopCountdown();clearTimeout(pollTimer);});
async function initialize(){
  translateUI();try{speechReady=await api('/api/speech');}catch(e){speechReady={};msg(e.message,true);}
  voiceStatus();controls();await jobs();
  localStorage.removeItem('interviewRun');await savedRuns();
}
const initialization=initialize().catch(e=>{if(e.name!=='AbortError')msg(e.message,true);});
function translateUI(){window.applyWorkspaceLanguage?.();voiceStatus();document.documentElement.lang=window.uiLocale?.()||'en';for(let id of ['title','intro','start','play','record','stop','submit','skip','evaluate']){let key=id==='evaluate'?'report':id;el(id).textContent=tr(key)}el('answer').placeholder=tr('answer');for(const option of el('flow').options)option.textContent=tr(option.value);if(el('practice-mode')?.options){for(const option of el('practice-mode').options)option.textContent=w(option.value==='coached'?'Coached rehearsal':'Exam');}if(currentBrief)renderRoleBrief(currentBrief);if(run){el('ceremony').textContent=run.greeting?tr('greeting'):tr('closing');if(el('progress'))el('progress').textContent=run.question?w('Question {n} of 10',{n:run.question.ordinal}):w('{n} of 10 confirmed',{n:run.answered||0});const prepFail=failureText(run.preparation_error);if(run.status==='preparation_failed')msg(w('Preparation needs attention. Retry or use native fixed questions.')+(prepFail?' '+prepFail:''),true);}}

function syncHeaderHeight(){
  const header=document.querySelector?.('.app-header');
  if(!header?.getBoundingClientRect||!document.documentElement?.style?.setProperty)return;
  const height=Math.ceil(header.getBoundingClientRect().height);
  if(height>0)document.documentElement.style.setProperty('--header-actual-height',height+'px');
}
if(typeof ResizeObserver!=='undefined'&&document.querySelector){
  const header=document.querySelector('.app-header');
  if(header){new ResizeObserver(syncHeaderHeight).observe(header);syncHeaderHeight();}
}

function goScreen(id){
  if(window.modelTestRunning&&id!=='models-screen'){msg(w('Cancel the interview or stop the current task before changing setup.'),true);return false;}
  if(workspaceLocked()&&['connection-screen','models-screen','job-screen'].includes(id)){msg(w('Cancel the interview or stop the current task before changing setup.'),true);return false;}
  const changed=activeScreenId!==id;
  activeScreenId=id;
  el('review-nav')?.removeAttribute?.('aria-current');
  if(id==='interview-screen'&&el('answer-review'))el('answer-review').hidden=true;
  if(document.querySelectorAll){for(const screen of document.querySelectorAll('.screen'))screen.hidden=screen.id!==id;
    for(const button of document.querySelectorAll('[data-screen]')){if(button.dataset.screen===id)button.setAttribute('aria-current','step');else button.removeAttribute('aria-current');}}
  const isMobile=typeof window.matchMedia==='function'&&window.matchMedia('(max-width: 50rem)').matches;
  const activeNav=document.querySelector?.(`[data-screen="${id}"]`);
  if(isMobile){window.scrollTo?.({top:0});activeNav?.scrollIntoView?.({block:'nearest',inline:'center'});}
  else document.querySelector?.('.content-pane')?.scrollTo?.({top:0});
  const heading=el(id)?.querySelector?.('h1');
  const headingText=heading?.textContent?.trim();
  const stepText=activeNav?.textContent?.trim();
  if(document&&typeof document==='object'){
    const titlePart=headingText&&id!=='interview-screen'?headingText:stepText;
    if(titlePart)document.title=`${titlePart} — InterviewSimulator`;
  }
  if(changed){
    const target=headingText?heading:el(id);
    if(target?.focus){
      if(!target.hasAttribute?.('tabindex'))target.setAttribute?.('tabindex','-1');
      target.focus({preventScroll:true});
    }
  }
}
function wire(id,handler){if(el(id))el(id).onclick=handler;}
if(document.querySelectorAll)for(const button of document.querySelectorAll('[data-screen]'))button.onclick=()=>goScreen(button.dataset.screen);
el('answer').oninput=()=>{if(run?.question)drafts.set(run.question.event_id,el('answer').value);};
async function reviewAnswers(force=false){
  if((busy&&!force)||!run)return;
  const history=await api(`/api/runs/${run.run_id}/review`);run.revision=history.revision;
  goScreen('interview-screen');el('answer-review').hidden=false;el('review-list').replaceChildren();
  if(document.querySelectorAll){for(const button of document.querySelectorAll('[data-screen]'))button.removeAttribute?.('aria-current');}
  el('review-nav')?.setAttribute?.('aria-current','step');
  if(typeof window.matchMedia==='function'&&window.matchMedia('(max-width: 50rem)').matches)el('review-nav')?.scrollIntoView?.({block:'nearest',inline:'center'});
  if(document&&typeof document==='object'&&el('review-nav')?.textContent?.trim())document.title=`${el('review-nav').textContent.trim()} — InterviewSimulator`;
  const editable=history.report_state==='idle'&&history.status!=='cancelled';
  if(el('review-title'))el('review-title').textContent=editable?w('Review before scoring'):w('Saved answer history');
  if(el('review-note'))el('review-note').textContent=editable?w('Correct earlier answers before generating a report. Existing later questions keep their order.'):w('Answers are locked because scoring started or the run was cancelled. Start a new run to practise different answers.');
  for(const answer of history.answers){const row=document.createElement('div');row.className='review-row';
    const content=document.createElement('div'),title=document.createElement('strong'),text=document.createElement('p');
    title.textContent=`${answer.ordinal}. ${history.questions[answer.ordinal-1].text}`;text.textContent=answer.skipped?w('[Skipped]'):answer.text;
    const inlineFeedback=document.createElement('div');inlineFeedback.className='coach-inline-feedback';inlineFeedback.hidden=true;
    content.append(title,text,inlineFeedback);row.append(content);
    const rowActions=document.createElement('div');rowActions.className='review-row-actions';
    const button=document.createElement('button');button.type='button';button.className='secondary';button.textContent=editable?w('Review / edit'):w('View answer');
    button.onclick=()=>visitQuestion(answer.ordinal);rowActions.append(button);
    const coachBtn=document.createElement('button');coachBtn.type='button';coachBtn.className='secondary';coachBtn.textContent=w('Ask Coach to Review Draft');
    coachBtn.onclick=async()=>{if(coachBusy||!run)return;coachBusy=true;coachBtn.disabled=true;try{
      const prompt=w('Review my draft answer for question {n} and suggest grounded improvements.',{n:answer.ordinal});
      const res=await api(`/api/runs/${run.run_id}/coach/turns`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phase:'mid_interview',ordinal:answer.ordinal,message:prompt})});
      inlineFeedback.replaceChildren(buildCoachTurnNode('',res));inlineFeedback.hidden=false;
    }catch(e){if(e.name!=='AbortError')msg(e.message,true);}finally{coachBusy=false;coachBtn.disabled=false;}};
    rowActions.append(coachBtn);row.append(rowActions);el('review-list').append(row);}
  el('review-title')?.focus?.({preventScroll:true});
}
async function visitQuestion(ordinal){
  if(busy||!run)return;const history=await api(`/api/runs/${run.run_id}/review`);
  const answer=history.answers.find(a=>a.ordinal===ordinal);if(!answer)throw new Error(w('Only confirmed answers can be reviewed.'));
  rawTranscript=answer.raw_transcript||null;answerMode=answer.input_mode||'text';reviewCursor=ordinal;run.revision=history.revision;run.question={...history.questions[ordinal-1],ordinal,event_id:`${run.run_id}-q${String(ordinal).padStart(2,'0')}`};
  el('question').textContent=`${ordinal}/10 — ${run.question.text}`;el('progress').textContent=w('Reviewing question {n} of 10',{n:ordinal});
  el('answer').hidden=false;el('answer').value=drafts.get(run.question.event_id)??answer.text;
  const editable=history.report_state==='idle'&&history.status!=='cancelled';
  el('answer').readOnly=!editable;el('submit').hidden=!editable;el('skip').hidden=!editable;el('play').hidden=false;el('record').hidden=!editable;el('extend-record').hidden=!editable;
  el('continue-forward').hidden=false;el('answer-review').hidden=true;el('ceremony').hidden=true;
  el('submit').textContent=editable?w('Save corrected answer'):tr('submit');acknowledged=true;goScreen('interview-screen');controls();
}
wire('previous',()=>{const ordinal=(reviewCursor??run?.question?.ordinal??11)-1;if(ordinal>=1)visitQuestion(ordinal).catch(e=>{if(e.name!=='AbortError')msg(e.message,true);});});
wire('review-answers',()=>reviewAnswers().catch(e=>{if(e.name!=='AbortError')msg(e.message,true);}));wire('review-nav',()=>reviewAnswers().catch(e=>{if(e.name!=='AbortError')msg(e.message,true);}));
wire('continue-forward',async()=>{try{el('answer').readOnly=false;show(await api('/api/runs/'+run.run_id));}catch(e){if(e.name!=='AbortError')msg(e.message,true);}});
async function runAction(action){
  if(action==='cancel'&&preparing){if(!(await confirmAction(w('Cancel this interview? Saved answers remain available.'))))return;const requestId=preparationRequest;try{await api(`/api/preparations/${requestId}/cancel`,{method:'POST'});resetSession();await savedRuns();goScreen('job-screen');msg(w('Practice cancelled. Select a job and start a new run.'));}catch(e){msg(e.message,true);}return;}
  if(busy||!run)return;
  if(action==='cancel'&&!(await confirmAction(w('Cancel this interview? Saved answers remain available.'))))return;
  busy=true;controls();
  try{show(await api(`/api/runs/${run.run_id}/actions/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:run.revision})}));
    if(action==='pause'||action==='cancel'||action==='resume'){await savedRuns();if(action==='cancel'){resetSession();goScreen('job-screen');}if(action==='pause'||action==='cancel')msg(action==='pause'?w('Practice saved and paused. Choose Resume practice to continue.'):w('Practice cancelled. Select a job and start a new run.'));}}catch(e){if(e.name!=='AbortError')msg(e.message,true);}finally{busy=false;controls();}
}
wire('pause-run',()=>runAction('pause'));wire('cancel-run',()=>runAction('cancel'));wire('resume-run',()=>runAction('resume'));wire('resume-job',()=>runAction('resume'));
wire('restart-run',async()=>{if(busy||!run)return;if(!(await confirmAction(w('Start a new practice run for this job? The existing interview is kept.'))))return;
  try{if(run.editable&&run.status!=='cancelled')await api(`/api/runs/${run.run_id}/actions/cancel`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:run.revision})});
    resetSession();await savedRuns();goScreen('job-screen');}catch(e){if(e.name!=='AbortError')msg(e.message,true);}});
wire('practice-again',async()=>{if(busy)return;resetSession();await savedRuns();goScreen('job-screen');});
wire('retry-report',()=>el('evaluate').onclick());
wire('grant-calls',async()=>{
  if(busy||!run)return;
  if(!(await confirmAction(w('Allow 12 additional task attempts? Cloud requests may be billed.'))))return;
  busy=true;controls();
  try{
    await api(`/api/runs/${run.run_id}/report/grant-calls`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({extra:12})});
    if(el('grant-calls'))el('grant-calls').hidden=true;
    busy=false;controls();
    await el('evaluate').onclick();
  }catch(e){busy=false;controls();if(e.name!=='AbortError')msg(e.message,true);}
});
wire('stop-report',async()=>{if(!run)return;try{await api(`/api/runs/${run.run_id}/report/stop`,{method:'POST'});clearTimeout(pollTimer);busy=false;controls();el('stop-report').hidden=true;msg(w('Stopped. Scores stay saved and answers remain locked; you can resume the report.'));}catch(e){if(e.name!=='AbortError')msg(e.message,true);}});
async function downloadReport(format){if(!run)return;try{const result=await response(`/api/runs/${run.run_id}/report/download?format=${format}`);
  const url=URL.createObjectURL(await result.blob()),link=document.createElement('a');link.href=url;link.download=`interview-report${run.report_state==='complete'?'':'-draft'}.${format}`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){if(e.name!=='AbortError')msg(e.message,true);}}
wire('download-md',()=>downloadReport('md'));wire('download-html',()=>downloadReport('html'));wire('print-report',()=>window.print());

function extractCoachTurn(data){
  if(!data||typeof data!=='object')return {reply:'',confirmed_facts:[],company_sources:[],suggested_framing:[],unverified_gaps:[],action_items:[]};
  const src=(data.turn&&typeof data.turn==='object')?data.turn:(data.response&&typeof data.response==='object')?data.response:data;
  const payload=(src.structured&&typeof src.structured==='object')?src.structured:src;
  return {
    reply:String(payload.reply??src.reply??src.content??src.text??'').trim(),
    confirmed_facts:Array.isArray(payload.confirmed_facts)?payload.confirmed_facts:[],
    company_sources:Array.isArray(payload.company_sources)?payload.company_sources:[],
    suggested_framing:Array.isArray(payload.suggested_framing)?payload.suggested_framing:[],
    unverified_gaps:Array.isArray(payload.unverified_gaps)?payload.unverified_gaps:[],
    action_items:Array.isArray(data.action_items)?data.action_items:(Array.isArray(payload.action_items)?payload.action_items:[]),
    grounding_status:payload.grounding_status||src.grounding_status||'verified'
  };
}
function buildCoachTurnNode(userText,data){
  const turn=extractCoachTurn(data);
  const box=document.createElement('article');box.className='coach-turn';
  if(userText){const u=document.createElement('p');u.className='coach-turn-user';u.textContent=userText;box.append(u);}
  const r=document.createElement('p');r.className='coach-turn-reply';r.textContent=turn.reply;box.append(r);
  const hasFacts=turn.confirmed_facts.length>0||turn.company_sources.length>0;
  const hasFraming=turn.suggested_framing.length>0||turn.unverified_gaps.length>0;
  if(hasFacts||hasFraming){
    const grid=document.createElement('div');grid.className='coach-grounding-grid';
    const left=document.createElement('div');left.className='coach-grounding-col';
    const lh=document.createElement('h4');lh.textContent=w('Confirmed profile facts');left.append(lh);
    const lu=document.createElement('ul');
    for(const fact of turn.confirmed_facts){
      const li=document.createElement('li');
      const fid=typeof fact==='string'?fact:(fact.fact_id||'');
      const stmt=typeof fact==='string'?'':(fact.statement||'');
      if(fid){const code=document.createElement('code');code.textContent=fid;li.append(code,stmt?' — '+stmt:'');}
      else li.textContent=stmt;
      lu.append(li);
    }
    for(const src of turn.company_sources){
      const li=document.createElement('li');
      const sid=typeof src==='string'?src:(src.source_id||'');
      const ex=typeof src==='string'?'':(src.excerpt||'');
      if(sid){const code=document.createElement('code');code.textContent=sid;li.append(code,ex?' — '+ex:'');}
      else li.textContent=ex;
      lu.append(li);
    }
    left.append(lu);grid.append(left);
    const right=document.createElement('div');right.className='coach-grounding-col';
    const rh=document.createElement('h4');rh.textContent=w('Suggested framing & unverified gaps');right.append(rh);
    const ru=document.createElement('ul');
    for(const item of turn.suggested_framing){const li=document.createElement('li');li.textContent=briefItemText(item);ru.append(li);}
    for(const gap of turn.unverified_gaps){
      const li=document.createElement('li');
      const badge=document.createElement('span');badge.className='unverified-badge';badge.textContent='unverified-in-personalwiki';
      li.append(badge,document.createTextNode?document.createTextNode(briefItemText(gap)):briefItemText(gap));
      ru.append(li);
    }
    right.append(ru);grid.append(right);
    box.append(grid);
  }
  return box;
}
function renderActionPlan(items){
  const list=el('action-plan-list');
  if(!list)return;
  list.replaceChildren();
  const rows=Array.isArray(items)?items:[];
  if(!rows.length){
    const empty=document.createElement('p');empty.className='muted';empty.textContent=w('No action items yet. Ask the career coach to build your next practice plan.');
    list.append(empty);return;
  }
  for(const item of rows){
    const row=document.createElement('div');row.className='action-item-row';
    const textWrap=document.createElement('div');textWrap.className='action-item-text';
    const title=document.createElement('strong');title.textContent=item.title||item.action_text||'';
    textWrap.append(title);
    if(item.action_text&&item.action_text!==item.title){const desc=document.createElement('p');desc.className='muted';desc.textContent=item.action_text;textWrap.append(desc);}
    row.append(textWrap);
    const itemId=item.id??item.item_id;
    const select=document.createElement('select');select.setAttribute?.('aria-label',title.textContent||'Action status');
    for(const st of ['open','practised','resolved']){const opt=document.createElement('option');opt.value=st;opt.textContent=w(st);select.append(opt);}
    select.value=item.status||'open';
    select.onchange=async()=>{
      if(itemId===undefined||itemId===null)return;
      select.disabled=true;
      try{await api(`/api/coaching/action-items/${encodeURIComponent(itemId)}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:select.value})});msg(w('Action item updated.'));}
      catch(e){if(e.name!=='AbortError')msg(e.message,true);}
      finally{select.disabled=false;}
    };
    row.append(select);list.append(row);
  }
}
async function loadRunCoaching(runId){
  const panel=el('coach-panel');
  if(!panel)return;
  panel.hidden=false;
  if(el('coach-status'))el('coach-status').textContent=w('Coach ready');
  if(el('coach-transcript'))el('coach-transcript').replaceChildren();
  try{
    const data=await api(`/api/runs/${runId}/coach`);
    if(run?.run_id!==runId)return;
    const turns=Array.isArray(data.turns)?data.turns:[];
    for(const t of turns){
      if(t.role==='user')continue;
      el('coach-transcript')?.append(buildCoachTurnNode(t.user_message||'',t));
    }
    renderActionPlan(data.action_items||[]);
  }catch{
    renderActionPlan([]);
  }
}
async function sendRunCoachTurn(message,phase='post_interview'){
  const text=(message||'').trim();
  if(!text||!run||coachBusy)return;
  coachBusy=true;
  if(el('coach-send'))el('coach-send').disabled=true;
  if(el('coach-stop'))el('coach-stop').hidden=false;
  if(el('coach-status'))el('coach-status').textContent=w('Coach is thinking…');
  try{
    const res=await api(`/api/runs/${run.run_id}/coach/turns`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phase,message:text})});
    el('coach-transcript')?.append(buildCoachTurnNode(text,res));
    const parsed=extractCoachTurn(res);
    if(parsed.action_items.length)renderActionPlan(parsed.action_items);
    if(el('coach-input'))el('coach-input').value='';
    if(el('coach-status'))el('coach-status').textContent=w('Coach ready');
  }catch(e){if(e.name!=='AbortError')msg(e.message,true);if(el('coach-status'))el('coach-status').textContent=w('Coach ready');}
  finally{coachBusy=false;if(el('coach-send'))el('coach-send').disabled=false;if(el('coach-stop'))el('coach-stop').hidden=true;}
}
wire('coach-send',()=>sendRunCoachTurn(el('coach-input')?.value));
wire('coach-quick-lowest',()=>sendRunCoachTurn(w('Improve lowest-scoring topic')));
wire('coach-quick-skipped',()=>sendRunCoachTurn(w('Coach skipped questions')));
wire('coach-quick-concerns',()=>sendRunCoachTurn(w('Address recruiter concerns')));
wire('coach-stop',async()=>{if(!run)return;try{await api(`/api/runs/${run.run_id}/coach/stop`,{method:'POST'});}catch(e){if(e.name!=='AbortError')msg(e.message,true);}});
wire('pre-coach-btn',async()=>{
  const panel=el('pre-coach-panel');if(!panel)return;
  if(!panel.hidden){panel.hidden=true;return;}
  const opp=el('job')?.value;if(!opp)return;
  panel.hidden=false;
  if(!preCoachSessionId){
    try{
      const created=await api('/api/coaching/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({opportunity:opp,locale:el('locale')?.value||'en',phase:'pre_interview'})});
      preCoachSessionId=created.session_id||created.id||created.session?.session_id||null;
    }catch(e){if(e.name!=='AbortError')msg(e.message,true);}
  }
});
wire('pre-coach-send',async()=>{
  const text=(el('pre-coach-input')?.value||'').trim();
  if(!text||coachBusy)return;
  coachBusy=true;if(el('pre-coach-send'))el('pre-coach-send').disabled=true;
  try{
    if(!preCoachSessionId&&el('job')?.value){
      const created=await api('/api/coaching/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({opportunity:el('job').value,locale:el('locale')?.value||'en',phase:'pre_interview'})});
      preCoachSessionId=created.session_id||created.id||created.session?.session_id||null;
    }
    if(!preCoachSessionId)return;
    const res=await api(`/api/coaching/sessions/${encodeURIComponent(preCoachSessionId)}/turns`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text})});
    el('pre-coach-transcript')?.append(buildCoachTurnNode(text,res));
    if(el('pre-coach-input'))el('pre-coach-input').value='';
  }catch(e){if(e.name!=='AbortError')msg(e.message,true);}
  finally{coachBusy=false;if(el('pre-coach-send'))el('pre-coach-send').disabled=false;}
});

function failureText(failure,rawDetail=''){
  if(!failure)return '';
  if(failure.stage==='localization')return w('A question translation needs correction. Retry preparation or use native fixed questions. Saved work is preserved.')+(Number.isInteger(failure.ordinal)?' '+w('Question {n} of 10',{n:failure.ordinal}):'');
  if(failure.code==='CALL_BUDGET')return w('The task allowance is exhausted. Stop the simulator and use the documented report-allowance terminal command, then resume this draft.');
  const wait=Math.max(0,Math.ceil((failure.retry_at?failure.retry_at-Date.now()/1000:failure.retry_after_seconds)||0));
  const detailText=(typeof rawDetail==='string'&&rawDetail.trim())?rawDetail.trim():(typeof failure.message==='string'?failure.message.trim():'');
  const kept=w('Your saved work is kept.');
  const formatSpecific=(baseKey)=>{
    const base=w(baseKey);
    if(detailText&&detailText!==failure.code){
      const translated=w(detailText);
      if(translated!==detailText)return translated.includes(kept)?translated:`${translated} ${kept}`;
      if((window.uiLocale?.()||'en')==='en')return detailText.includes(kept)?detailText:`${detailText}${/[.!?]$/.test(detailText)?'':'.'} ${kept}`;
      return `${base} (${detailText})`;
    }
    return base;
  };
  if(failure.code==='AUTHENTICATION_FAILED')return formatSpecific('Authentication failed. Check your API key and provider permissions, then reconnect. Your saved work is kept.');
  if(failure.code==='RATE_LIMITED')return w('The provider rate limit was reached. Wait before retrying or switch to another provider. Your saved work is kept.')+(wait?' '+w('Retry after {n} seconds.',{n:wait}):'');
  if(failure.code==='TIMEOUT')return w('The provider request timed out. Retry explicitly or switch to a local model or another provider. Your saved work is kept.');
  if(failure.code==='PROVIDER_UNAVAILABLE')return formatSpecific('Could not reach the selected provider. Check your network, VPN/proxy, or provider settings, or switch to a local model. Your saved work is kept.');
  if(failure.code==='TEMPORARY_UNAVAILABLE'&&failure.http_status===503)return w('The provider is temporarily overloaded (HTTP 503). Retry shortly or switch to a local AI model or another provider. Your saved work is kept.')+(wait?' '+w('Retry after {n} seconds.',{n:wait}):'');
  if(failure.recovery==='switch_provider'||['TEMPORARY_UNAVAILABLE','PROVIDER_REFUSAL'].includes(failure.code))return w(providerAdvice);
  const message=w(failure.code);
  return (message===failure.code?(failure.message||failure.code):message)+(wait?' '+w('Retry after {n} seconds.',{n:wait}):'');
}
function resetSession(){
  sessionEpoch++;for(const controller of requests)controller.abort();requests.clear();
  mediaOperation?.controller.abort();mediaOperation=null;stream?.getTracks().forEach(t=>t.stop());stream=null;
  if(recorder&&recorder.state!=='inactive'){recorder.onstop=null;recorder.stop();}recorder=null;
  playback?.pause();playback=null;stopCountdown();clearTimeout(pollTimer);
  run=null;reviewCursor=null;drafts.clear();pendingSubmission=null;preparationRequest=null;preparing=false;window.interviewUiLocale=null;
  answerMode='text';rawTranscript=null;chunks=[];submitting=false;acknowledged=false;busy=false;
  el('answer').value='';el('answer').readOnly=false;el('report').textContent='';el('question').textContent='';
  for(const id of ['save-state','progress','report-progress','run-label','coach-status'])if(el(id))el(id).textContent='';
  for(const id of ['answer-review','stop-report','grant-calls','coach-panel','coach-stop','ceremony','stop','retry-preparation','baseline-preparation'])if(el(id))el(id).hidden=true;
  if(el('coach-transcript'))el('coach-transcript').replaceChildren();
  if(el('action-plan-list'))el('action-plan-list').replaceChildren();
  controls();
}
async function savedRuns(){
  if(!el('saved-runs'))return;
  const rows=(await api('/api/runs')).runs;el('saved-runs').replaceChildren();
  if(!rows.some(saved=>saved.status!=='cancelled'))el('saved-runs').textContent=w('Your interview reports will appear here after you practise.');
  for(const saved of rows){
    if(saved.status==='cancelled')continue;
    const row=document.createElement('div'),label=document.createElement('p');row.className='review-row';
    label.textContent=`${saved.opportunity} · ${saved.locale} · ${w(saved.status)} · ${saved.created_at}`;row.append(label);
    const resumable=['active','paused','preparation_failed'].includes(saved.status);
    const view=document.createElement('button');view.type='button';view.className='secondary';view.textContent=w(resumable?'Resume interview':saved.status==='answered'?(saved.report_state==='complete'?'View report':'View draft'):'View history');
    view.onclick=async()=>{if(workspaceLocked()){msg(w('Cancel the interview or stop the current task before changing setup.'),true);return;}try{
      resetSession();
      if(resumable){let value=await api('/api/runs/'+saved.run_id);if(value.status==='paused')value=await api(`/api/runs/${saved.run_id}/actions/resume`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:value.revision})});show(value);}
      else{run=await api(`/api/runs/${saved.run_id}/view`);if(saved.status==='answered'){goScreen('report-screen');await pollReport(saved.run_id);}else await reviewAnswers();}
    }catch(e){if(e.name!=='AbortError')msg(e.message,true);}};
    row.append(view);el('saved-runs').append(row);
  }
}
for(const [id,baseline] of [['retry-preparation',false],['baseline-preparation',true]])wire(id,async()=>{
  if(busy||!run)return;busy=true;controls();try{show(await api(`/api/runs/${run.run_id}/preparation/retry?baseline=${baseline}`,{method:'POST'}));await savedRuns();}catch(e){if(e.name!=='AbortError')msg(e.message,true);}finally{busy=false;controls();}
});
if(el('ui-locale'))el('ui-locale').onchange=()=>{if(workspaceLocked()||run){el('ui-locale').value=window.interviewUiLocale||'en';return;}const workspace=window.workspaceId||'default';localStorage.setItem('interview-ui:'+workspace,el('ui-locale').value);translateUI();updateHistory();window.refreshSetupLanguage?.();savedRuns().catch(e=>msg(e.message,true));};

async function confirmAction(message){
  const dialog=el('confirm-dialog');
  if(!dialog?.showModal||!dialog.addEventListener)return window.confirm(message);
  if(dialog.open)return false;
  if(el('confirm-title'))el('confirm-title').textContent=w('Confirm action');
  el('confirm-message').textContent=message;el('confirm-cancel').textContent=w('Back');el('confirm-proceed').textContent=w('Continue');
  dialog.returnValue='';
  return new Promise(resolve=>{
    dialog.addEventListener('close',()=>{
      const accepted=dialog.returnValue==='confirm';
      dialog.returnValue='';
      resolve(accepted);
    },{once:true});
    dialog.showModal();
  });
}

wire('home-link',event=>{event.preventDefault();goScreen('connection-screen');});
window.addEventListener('beforeunload',event=>{if(workspaceLocked()){event.preventDefault();event.returnValue='';}});
window.addEventListener('pagehide',()=>{for(const controller of requests)controller.abort();if(run&&busy)fetch(`/api/runs/${run.run_id}/report/stop`,{method:'POST',headers:{'X-Interview-Token':token},keepalive:true}).catch(()=>{});});

function answerLength(){return [...el('answer').value].length;}
let recordingDeadline=0,recordingWarned=false;
function stopCountdown(){clearTimeout(recordTimer);recordTimer=null;if(el('recording-clock'))el('recording-clock').hidden=true;}
function tickCountdown(){
  if(recorder?.state!=='recording')return;
  const remaining=Math.max(0,Math.ceil((recordingDeadline-performance.now())/1000));
  el('recording-clock').textContent=w('{time} remaining',{time:String(Math.floor(remaining/60)).padStart(2,'0')+':'+String(remaining%60).padStart(2,'0')});
  if(remaining<=30&&!recordingWarned){recordingWarned=true;el('recording-warning').textContent=w('30 seconds remaining. You can extend after this segment.');}
  if(!remaining){recorder.stop();return;}recordTimer=setTimeout(tickCountdown,200);
}
function startCountdown(){stopCountdown();recordingWarned=false;recordingDeadline=performance.now()+180000;el('recording-warning').textContent='';el('recording-clock').hidden=false;tickCountdown();}
window.addEventListener('visibilitychange',()=>{if(recorder?.state==='recording'){clearTimeout(recordTimer);tickCountdown();}});
const priorAnswerInput=el('answer').oninput;
el('answer').oninput=event=>{priorAnswerInput?.(event);controls();};
