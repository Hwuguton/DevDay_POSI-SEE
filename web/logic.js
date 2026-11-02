// Browser port of posisee/posture.py. All timestamps are in seconds.
export const levels = {low:[.20,.25,.16], normal:[.15,.20,.12], high:[.10,.15,.08]};
export const causes = ['머리가 앞으로 나옴','구부정함','한쪽으로 기울어짐','턱 괴기'];
export const score = severity => Math.round(100 * (1 - Math.min(1, Math.max(0,severity)/2)));
export function gaugeState(severity) {
  if (!Number.isFinite(severity)) return {text:'측정 대기',color:'#757575',position:null};
  return {text:severity<.5?'정상':severity<1?'주의':'나쁜 자세',
    color:severity<.5?'#2e7d32':severity<1?'#f9a825':'#e53935',
    position:Math.min(100,Math.max(0,severity/1.5*100))};
}
export function validBaseline(value) {
  return value && ['face','neck','nod','tilt'].every(k=>Number.isFinite(value[k])) && value.face>0 && value.neck>0;
}
export function metrics(lm, w, h) {
  if (!lm || lm.length < 21) return null;
  const visible = i => (lm[i].visibility ?? 0) >= .5;
  if (![11,12].every(visible)) return null;
  const pt = i => [lm[i].x*w, lm[i].y*h];
  const distance = (a,b) => Math.hypot(a[0]-b[0],a[1]-b[1]);
  const shoulder = distance(pt(11),pt(12)), eye = distance(pt(2),pt(5));
  if (shoulder < 40) return null;
  const mouth = [(pt(9)[0]+pt(10)[0])/2,(pt(9)[1]+pt(10)[1])/2];
  const hands = [];
  for (const [wrist,index] of [[15,19],[16,20]]) {
    if (!visible(wrist) || pt(wrist)[1] <= mouth[1]) continue;
    for (const i of [wrist,index]) if (visible(i) && pt(i)[1]>=pt(0)[1]) hands.push(distance(pt(i),mouth)/shoulder);
  }
  const chin=hands.length ? Math.min(...hands) : null;
  // Like the desktop worker, recognize chin rest even when the hand covers the eyes.
  if (![2,5].every(visible) || eye<=0) return chin!==null ? {valid:false,chin}:null;
  return {face:eye/shoulder, neck:((pt(11)[1]+pt(12)[1])/2-pt(0)[1])/shoulder,
    nod:(pt(0)[1]-(pt(2)[1]+pt(5)[1])/2)/eye, tilt:(pt(11)[1]-pt(12)[1])/shoulder,
    chin};
}
export function average(samples) {
  return Object.fromEntries(['face','neck','nod','tilt'].map(k=>[k,samples.reduce((s,m)=>s+m[k],0)/samples.length]));
}
export class Monitor {
  constructor() { this.reset(); }
  reset() { this.phase='normal'; this.bad=0; this.good=0; this.fail=0; this.last=null; }
  update(reading, now) {
    const dt=this.last===null ? 0 : Math.max(0,now-this.last); this.last=now;
    if (reading===null) {
      this.good=0; this.fail+=dt;
      if (this.phase==='warning' || (this.phase==='suspect' && this.fail>3)) this.clear();
      return this.phase;
    }
    this.fail=0;
    if (!reading) {
      this.good=0;
      if (this.phase==='normal') {this.phase='suspect';this.bad=0;}
      else if (this.phase==='suspect') this.bad+=dt;
      if (this.phase==='suspect' && this.bad>=3) this.phase='warning';
    } else if (this.phase!=='normal') {
      this.good+=dt;
      if (this.phase==='suspect') this.bad+=dt;
      if (this.good>=2) this.clear();
    }
    return this.phase;
  }
  clear() {this.phase='normal';this.bad=0;this.good=0;}
}
export class Analyzer {
  constructor() {this.monitor=new Monitor();this.reset();}
  reset() {this.buffer=[];this.bad=false;this.chin=false;this.monitor.reset();}
  update(m, baseline, level, now) {
    if (!m) {this.buffer=[];this.chin=false;return {reading:null, phase:this.monitor.update(null,now)};}
    if (m.chin===null || m.chin>=.4) this.chin=false;
    else if (m.chin<.3) this.chin=true;
    if(m.valid===false && !this.chin){this.buffer=[];return {reading:null,phase:this.monitor.update(null,now)};}
    let severities=[0,0,0], nod=false;
    if (this.chin) {this.buffer=[];severities=[0,0,0,1];}
    else {
      this.buffer.push(m);if(this.buffer.length>10)this.buffer.shift();
      const a=average(this.buffer), rate=(v,b)=>b ? (v-b)/Math.abs(b) : 0;
      const face=rate(a.face,baseline.face), neck=rate(a.neck,baseline.neck), tilt=a.tilt-baseline.tilt;
      const th=levels[level] || levels.normal;
      severities=[Math.max(0,face)/th[0], Math.max(0,-neck)/th[1], Math.abs(tilt)/th[2]];
      if(this.bad) {if(face<=.07 && neck>=-.10 && Math.abs(tilt)<=.06)this.bad=false;}
      else if(severities.some(s=>s>=1))this.bad=true;
      nod=rate(a.nod,baseline.nod)>=.25;
    }
    const reading=!(this.chin || this.bad), severity=Math.max(...severities);
    return {reading,phase:this.monitor.update(reading,now),severity:this.chin?null:severity,score:this.chin?null:score(severity),
      cause:severities.indexOf(severity),nod,chin:this.chin};
  }
}
export class Session {
  constructor(now) {this.start=now;this.last=now;this.measured=0;this.good=0;this.scoreTime=0;this.away=0;this.chin=0;
    this.causes=[0,0,0,0];this.warnings=0;this.warning=false;this.warningStart=null;this.recoveries=[];this.runs=[];this.run=0;}
  update(now,result,away=false) {
    const dt=Math.min(1,Math.max(0,now-this.last));this.last=now;
    if(away)this.away+=dt;
    if(result?.chin)this.chin+=dt;
    if(result?.reading!==null && result?.reading!==undefined && !result.chin) {
      this.measured+=dt;this.scoreTime+=result.score*dt;
      if(result.reading)this.good+=dt;else this.causes[result.cause]+=dt;
      if(result.phase!=='warning')this.run+=dt;
    }
    const warning=result?.phase==='warning';
    if(warning&&!this.warning){this.warnings++;this.warningStart=now;this.runs.push(this.run);this.run=0;}
    if(this.warningStart!==null && result?.reading===true && !warning){this.recoveries.push(now-this.warningStart);this.warningStart=null;}
    this.warning=warning;
  }
  summary(now) {
    const avg=a=>a.length ? Math.round(a.reduce((s,v)=>s+v,0)/a.length) : null;
    const bad=this.measured-this.good;
    return {date:new Date().toISOString(), session_sec:Math.round(now-this.start),measured_sec:Math.round(this.measured),
      good_pct:this.measured ? Math.round(this.good/this.measured*100):null,
      avg_score:this.measured ? Math.round(this.scoreTime/this.measured):null,warnings:this.warnings,
      away_sec:Math.round(this.away),chin_sec:Math.round(this.chin),avg_recovery_sec:avg(this.recoveries),avg_upright_sec:avg(this.runs),
      causes_pct:Object.fromEntries(causes.slice(0,3).map((k,i)=>[k,bad>0 ? Math.round(this.causes[i]/bad*100):0]))};
  }
}
