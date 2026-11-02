import {Analyzer,Session,average,metrics,gaugeState,validBaseline} from './logic.js';

const $=id=>document.getElementById(id), video=$('video'), analyzer=new Analyzer();
const storage={get(key){try{return JSON.parse(localStorage.getItem(key));}catch{return null;}},
  set(key,value){try{localStorage.setItem(key,JSON.stringify(value));return true;}catch{return false;}}};
let model, stream, session, active=false, paused=false, busy=false, frame=0, lastVideo=-1;
let baseline=null, calibration=null, missing=null, seen=null, lastFrame=0, latestReport=null;
const now=()=>performance.now()/1000;
const message=text=>{$('message').textContent=text;};
const status=text=>{$('status').textContent=text;};
const closeWarning=()=>{if($('warning').open)$('warning').close();document.body.classList.remove('warning-active');};
const savedBaseline=storage.get('posisee-baseline');
if(validBaseline(savedBaseline))baseline=savedBaseline;
const debugCanvas=document.createElement('canvas');
debugCanvas.className='landmarks';video.parentElement.append(debugCanvas);
const debugText=document.createElement('pre');debugText.className='debug-readout';debugText.hidden=true;video.parentElement.append(debugText);
function setGauge(result=null,idle='측정 대기'){
  if(result?.reading===null){result=null;idle='감지 실패';}
  const state=gaugeState(result?.severity);
  if(result?.chin){state.text='턱 괴기 · 별도 기록';state.color='#e53935';state.position=null;}
  $('floating').style.setProperty('--state-color',state.color);
  const text=result ? (result.chin?state.text:`${state.text} · ${result.score}점${result.nod?' · 고개 숙임':''}`):idle;
  $('floatText').textContent=text;
  $('liveScore').textContent=text;
  $('gauge').style.setProperty('--state-color',state.color);
  $('currentMarker').hidden=state.position===null;
  if(state.position!==null)$('currentMarker').style.left=`${state.position}%`;
  if(session){$('chinTime').textContent=duration(session.chin);$('awayTime').textContent=duration(session.away);}
  $('floatMarker').hidden=state.position===null;
  if(state.position!==null)$('floatMarker').style.left=`${state.position}%`;
  $('liveScore').style.color=state.color;
  $('status').style.color=state.color;
  if(result){
    $('warningScore').textContent=result.chin?'턱 괴기 · 별도 기록':`${state.text} · ${result.score}점`;
    $('warningRecovery').textContent=result.reading?`바른 자세 확인 중 · ${Math.max(0,2-analyzer.monitor.good).toFixed(1)}초 후 해제`:'바른 자세로 돌아와 주세요.';
  }
}
function showWarning(){
  if(!$('warning').open)$('warning').showModal();
  document.body.classList.add('warning-active');
}
$('warning').addEventListener('close',()=>document.body.classList.remove('warning-active'));
$('warning').addEventListener('wheel',e=>e.preventDefault(),{passive:false});
$('warning').addEventListener('touchmove',e=>e.preventDefault(),{passive:false});
function drawDebug(landmarks,m){
  debugCanvas.width=video.videoWidth;debugCanvas.height=video.videoHeight;
  const ctx=debugCanvas.getContext('2d');
  debugCanvas.hidden=!$('debug').checked;debugText.hidden=!$('debug').checked;
  if(!$('debug').checked)return;
  ctx.fillStyle='#36df9a';
  for(const i of [0,2,5,9,10,11,12,15,16,19,20]){
    const lm=landmarks?.[i];if(!lm||(lm.visibility??0)<.5)continue;
    ctx.beginPath();ctx.arc(lm.x*debugCanvas.width,lm.y*debugCanvas.height,4,0,Math.PI*2);ctx.fill();
  }
  debugText.textContent=m && m.valid!==false?['A 얼굴','B 목','C 고개','D 기울기'].map((name,i)=>{
    const key=['face','neck','nod','tilt'][i];return `${name}: ${m[key].toFixed(3)}${baseline?' / 기준 '+baseline[key].toFixed(3):''}`;
  }).join('\n')+`\n손-턱: ${m.chin===null?'—':m.chin.toFixed(2)}`:'감지 실패';
}
$('debug').onchange=()=>{debugCanvas.hidden=!$('debug').checked;debugText.hidden=!$('debug').checked;};
let floatingVisible=storage.get('posisee-floating')!==false;
function syncFloating(){
  $('floating').hidden=!floatingVisible||!active;
  $('floatToggle').textContent=floatingVisible?'상시 게이지 숨기기':'상시 게이지 표시';
  $('floatToggle').setAttribute('aria-pressed',String(floatingVisible));
}
$('floatToggle').onclick=()=>{floatingVisible=!floatingVisible;storage.set('posisee-floating',floatingVisible);syncFloating();};
const floating=$('floating');let drag=null;
function placeFloating(x,y){
  const left=Math.max(8,Math.min(x,window.innerWidth-floating.offsetWidth-8));
  const top=Math.max(8,Math.min(y,window.innerHeight-floating.offsetHeight-8));
  floating.style.left=`${left}px`;floating.style.top=`${top}px`;return {x:left,y:top};
}
floating.onpointerdown=e=>{
  if(e.button!==0)return;
  const r=floating.getBoundingClientRect();drag={x:e.clientX-r.left,y:e.clientY-r.top};floating.setPointerCapture(e.pointerId);
};
floating.onpointermove=e=>{if(drag)placeFloating(e.clientX-drag.x,e.clientY-drag.y);};
floating.onpointerup=e=>{if(!drag)return;drag=null;const r=floating.getBoundingClientRect();storage.set('posisee-floating-position',{x:r.left,y:r.top});};
floating.onpointercancel=()=>{drag=null;};
window.addEventListener('resize',()=>{if(!floating.hidden){const r=floating.getBoundingClientRect();placeFloating(r.left,r.top);}});
$('fullscreen').onclick=async()=>{
  try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
  catch{message('이 브라우저에서 전체 화면을 사용할 수 없습니다.');}
};
document.addEventListener('fullscreenchange',()=>{$('fullscreen').textContent=document.fullscreenElement?'전체 화면 종료':'전체 화면';});
syncFloating();
const last=storage.get('posisee-report');
if(last && typeof last==='object' && last.causes_pct && 'session_sec' in last)$('lastReport').hidden=false;
const savedLevel=storage.get('posisee-level');
if(['low','normal','high'].includes(savedLevel))$('level').value=savedLevel;

async function loadModel(){
  // Pin JS and WASM to the same release. Camera frames never leave the browser.
  const base='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.32';
  const {FilesetResolver,PoseLandmarker}=await import(`${base}/vision_bundle.mjs`);
  const files=await FilesetResolver.forVisionTasks(`${base}/wasm`);
  return PoseLandmarker.createFromOptions(files,{
    baseOptions:{modelAssetPath:'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task'},
    runningMode:'VIDEO',numPoses:1});
}
function beginCalibration(){
  calibration={start:null,samples:[]};baseline=null;analyzer.reset();missing=null;seen=null;closeWarning();
  message('얼굴과 양쪽 어깨를 보여 주세요. 바른 자세를 3초간 측정합니다.');
  setGauge(null,'기준 자세 측정 중');
}
function releaseCamera(){
  cancelAnimationFrame(frame);
  if(stream)for(const track of stream.getTracks())track.stop();
  stream=null;video.srcObject=null;closeWarning();$('cameraHint').hidden=false;
  debugCanvas.hidden=true;debugText.hidden=true;syncFloating();
}
function syncButtons(){
  $('start').disabled=active||busy;
  $('calibrate').disabled=!active||paused;
  $('pause').disabled=!active;
  $('finish').disabled=!active;
  $('pause').textContent=paused?'측정 재개':'일시정지';
}
$('start').onclick=async()=>{
  if(busy||active)return;
  busy=true;syncButtons();
  try{
    if(!window.isSecureContext || !navigator.mediaDevices?.getUserMedia)throw new Error('HTTPS 주소 또는 localhost에서 접속해 주세요.');
    message('카메라와 자세 분석 모델을 준비하고 있습니다. 처음에는 잠시 걸릴 수 있어요.');
    stream=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:640},height:{ideal:480},facingMode:'user'},audio:false});
    video.srcObject=stream;await video.play();
    if(!model)model=await loadModel();
    active=true;paused=false;session=new Session(now());lastFrame=now();lastVideo=-1;
    $('cameraHint').hidden=true;$('report').hidden=true;$('monitor').hidden=false;
    for(const track of stream.getVideoTracks())track.onended=()=>{if(active)finish('카메라 연결이 종료되어 측정을 마쳤습니다.');};
    analyzer.reset();missing=null;seen=null;syncFloating();
    const pos=storage.get('posisee-floating-position');
    if(pos && Number.isFinite(pos.x) && Number.isFinite(pos.y))placeFloating(pos.x,pos.y);
    if(!baseline)beginCalibration();else {calibration=null;message('저장된 기준 자세로 측정을 시작합니다. 카메라 위치가 바뀌었다면 기준 자세를 다시 측정하세요.');}
    frame=requestAnimationFrame(tick);
  }catch(error){releaseCamera();status('시작 실패');message(error.name==='NotAllowedError'?'카메라 사용 권한을 허용한 뒤 다시 시작해 주세요.':`시작할 수 없습니다: ${error.message}`);}
  finally{busy=false;syncButtons();}
};
function noSample(t){
  analyzer.buffer=[];
  const result=analyzer.update(null,baseline,$('level').value,t);
  session.update(t,result,missing!==null && t-missing>=10);
  closeWarning();setGauge(null,missing!==null && t-missing>=10?'자리 비움':'감지 실패');
}
function tick(){
  if(!active)return;
  const t=now();
  try{
    if(paused || document.hidden){session.update(t,null);closeWarning();}
    else if(video.readyState>=2 && video.currentTime!==lastVideo){
      lastVideo=video.currentTime;lastFrame=t;
      const detection=model.detectForVideo(video,performance.now());
      const m=metrics(detection.landmarks[0],video.videoWidth,video.videoHeight);
      drawDebug(detection.landmarks[0],m);
      if(!m || (m.valid===false && (calibration || !baseline || m.chin>=.4))){
        if(missing===null)missing=t;
        seen=null;
        if(calibration){calibration.start=null;calibration.samples=[];}
        noSample(t);status(t-missing>=10?'자리 비움':'감지 대기');
        message('얼굴과 양쪽 어깨가 카메라에 보이도록 앉아 주세요.');
      }else{
        if(missing!==null){
          if(seen===null)seen=t;
          if(t-seen<Math.min(1,seen-missing)){noSample(t);status('복귀 확인 중');frame=requestAnimationFrame(tick);return;}
          if(t-missing>=10)session.away+=10;
          missing=null;seen=null;
        }
        if(calibration){
          if(m.chin!==null && m.chin<.3){calibration.start=null;calibration.samples=[];message('턱을 받친 손을 내려놓고 기준 자세를 측정해 주세요.');}
          else{
            if(calibration.start===null)calibration.start=t;
            calibration.samples.push(m);
            status('기준 자세 측정 중');message(`바른 자세를 유지하세요. ${Math.max(0,3-(t-calibration.start)).toFixed(1)}초`);
            if(t-calibration.start>=3 && calibration.samples.length>=10){
              baseline=average(calibration.samples);calibration=null;analyzer.reset();
              const saved=storage.set('posisee-baseline',baseline);
              message(saved?'기준 자세를 저장했습니다. 자세 측정을 시작합니다.':'기준 자세를 설정했습니다. 브라우저 저장은 사용할 수 없습니다.');
            }
          }
          session.update(t,null);
        }else{
          const result=analyzer.update(m,baseline,$('level').value,t);
          session.update(t,result);
          setGauge(result);
          status(result.reading===null?'감지 실패':result.chin?'턱 괴기':result.phase==='warning'?'자세 경고':result.phase==='suspect'?'자세 주의':'바른 자세');
          if(result.phase==='warning')showWarning();
          else closeWarning();
          message(result.reading===null?'얼굴과 양쪽 어깨가 카메라에 보이도록 앉아 주세요.':result.chin?'턱을 괴지 마세요.':result.nod?'고개를 들어 화면을 바라보세요.':result.phase==='suspect'?`바른 자세로 돌아와 주세요. 경고까지 ${Math.max(0,3-analyzer.monitor.bad).toFixed(1)}초`:'어깨를 편안하게 펴고 바른 자세를 유지하세요.');
        }
      }
    }else if(t-lastFrame>1){
      if(missing===null)missing=t;
      noSample(t);status('카메라 입력 대기');message('카메라 입력이 멈췄습니다. 카메라 연결을 확인해 주세요.');
    }
  }catch(error){finish(`분석 오류로 측정을 종료했습니다: ${error.message}`);return;}
  frame=requestAnimationFrame(tick);
}
function togglePause(){
  if(!active)return;
  paused=!paused;analyzer.reset();missing=null;seen=null;closeWarning();
  if(calibration){calibration.start=null;calibration.samples=[];}
  session.last=now();lastFrame=now();syncButtons();status(paused?'일시정지':'측정 재개');
  setGauge(null,paused?'일시정지':'측정 재개');
  message(paused?'측정을 일시정지했습니다.':'측정을 재개했습니다.');
}
$('pause').onclick=togglePause;
$('calibrate').onclick=beginCalibration;
$('level').onchange=()=>{storage.set('posisee-level',$('level').value);analyzer.reset();closeWarning();};
function dismiss(){
  const wasWarning=analyzer.monitor.phase!=='normal';
  analyzer.monitor.reset();closeWarning();
  if(wasWarning){status('긴급 정지');message('Esc 긴급 정지: 경고를 멈췄습니다. 나쁜 자세가 다시 3초 지속되면 경고합니다.');}
}
$('dismiss').onclick=dismiss;
$('warning').addEventListener('cancel',event=>{event.preventDefault();dismiss();});
document.addEventListener('keydown',event=>{if(event.key==='Escape')dismiss();});
document.addEventListener('visibilitychange',()=>{if(document.hidden && active && !paused)togglePause();});
function finish(reason=''){
  if(!active)return;
  const t=now();
  if(missing!==null && t-missing>=10)session.away+=10;
  active=false;releaseCamera();syncButtons();status('측정 종료');
  const summary=session.summary(t), saved=storage.set('posisee-report',summary);
  $('lastReport').hidden=!saved;renderReport(summary,saved,reason);
}
$('finish').onclick=()=>finish();
$('lastReport').onclick=()=>{const s=storage.get('posisee-report');if(s)renderReport(s,true);};
window.addEventListener('pagehide',()=>{
  if(active){storage.set('posisee-report',session.summary(now()));active=false;releaseCamera();}
});
const duration=s=>{s=Math.round(s);const m=Math.floor(s/60),h=Math.floor(m/60);return h?`${h}시간 ${m%60}분`:m?`${m}분 ${s%60}초`:`${s}초`;};
const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function renderReport(s,saved,reason=''){
  latestReport=s;
  const pct=s.good_pct===null?'—':`${s.good_pct}%`;
  const entries=Object.entries(s.causes_pct).filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]);
  const tips={'구부정함':'모니터 상단을 눈높이에 맞추고, 목과 등을 편안하게 세워 보세요.',
    '머리가 앞으로 나옴':'모니터와 거리를 두고, 머리가 어깨 위에 오도록 자세를 조정해 보세요.',
    '한쪽으로 기울어짐':'양쪽 어깨 높이를 맞추고, 체중을 고르게 나누어 앉아 보세요.',
    '턱 괴기':'턱을 받친 손을 내려놓고, 팔을 편안하게 책상 위에 두세요.'};
  const cards=[['자세 경고',`${s.warnings}회`,'페이지 경고가 시작된 횟수'],
    ['평균 복귀 시간',s.avg_recovery_sec===null?'—':duration(s.avg_recovery_sec),'경고 후 바른 자세로 돌아온 시간'],
    ['측정 시간',duration(s.measured_sec),`전체 세션 ${duration(s.session_sec)}`],['자리 비움',duration(s.away_sec),'자세 측정 시간에서 제외'],
    ['턱 괴기',duration(s.chin_sec??0),'점수·유지율에서 제외 · 자세 경고는 적용']];
  $('report').innerHTML=`<p class="eyebrow">POSTURE HEALTH REPORT · ${escape(new Date(s.date).toLocaleString('ko-KR'))}</p>
    <h1 class="report-title">오늘의 자세 분석 결과</h1><p class="report-subtitle">${escape(reason || '측정이 완료되었습니다. 오늘의 자세 습관을 확인해 보세요.')}</p>
    <div class="report-stack"><section class="card"><h2>종합 자세 평가</h2><div class="evaluation"><div class="ring" style="--ratio:${Math.max(0,Math.min(100,Number(s.good_pct)||0))}%"><div><strong>${escape(pct)}</strong><span>유지율</span></div></div><div><h3>바른 자세 ${escape(pct)}</h3><p>측정 시간 중 바른 자세를 유지한 비율입니다.</p><div class="score-box">평균 자세 점수 ${s.avg_score===null?'—':escape(s.avg_score)+'점'}</div></div></div></section>
    <div class="metrics">${cards.map(([title,value,caption])=>`<section class="card"><div class="metric-title">${escape(title)}</div><div class="metric-value">${escape(value)}</div><p class="caption">${escape(caption)}</p></section>`).join('')}</div>
    <section class="card"><h2>잘못된 자세 원인 분석</h2><p class="report-subtitle">바르지 않은 자세 시간 중 더 크게 벗어난 항목의 비율</p>${entries.map(([name,value])=>`<div class="cause-row"><span>${escape(name)}</span><span>${escape(value)}%</span></div><div class="bar"><span style="width:${Math.max(0,Math.min(100,Number(value)||0))}%"></span></div>`).join('')||'<p class="report-subtitle">기록된 나쁜 자세가 없습니다.</p>'}<p class="caption">경고 전 평균 유지 시간: ${s.avg_upright_sec===null?'경고 없음':escape(duration(s.avg_upright_sec))}</p></section>
    <section class="card guide"><h2>맞춤 자세 개선 가이드</h2><p>${escape(entries.length?`${entries[0][0]}이 가장 많이 감지되었습니다. ${tips[entries[0][0]]||'주기적으로 자세를 점검해 보세요.'}`:s.chin_sec>0?`턱 괴기가 기록되었습니다. ${tips['턱 괴기']}`:'바른 자세를 꾸준히 유지하고, 주기적으로 자리에서 일어나 움직여 보세요.')}</p></section>
    <p class="save-state">${saved?'이 브라우저에 리포트를 저장했습니다. JSON 파일로 내려받을 수 있습니다.':'브라우저에 저장하지 못했습니다. JSON 파일로 리포트를 내려받아 주세요.'}</p>
    <div class="report-actions"><button id="download">리포트 다운로드</button><button class="secondary" id="restart">새 측정 준비</button></div></div>`;
  $('monitor').hidden=true;$('report').hidden=false;$('report').focus();window.scrollTo(0,0);
  $('restart').onclick=()=>{$('report').hidden=true;$('monitor').hidden=false;message('새 측정을 시작하려면 카메라 시작을 눌러 주세요.');};
  $('download').onclick=()=>{
    const url=URL.createObjectURL(new Blob([JSON.stringify(latestReport,null,2)],{type:'application/json'}));
    const a=document.createElement('a');a.href=url;a.download=`POSI-SEE-${new Date().toISOString().slice(0,10)}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  };
}
