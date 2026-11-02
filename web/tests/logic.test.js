import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Analyzer,Monitor,Session,metrics,score,gaugeState,validBaseline} from '../logic.js';
const base={face:.3,neck:.7,nod:.4,tilt:0,chin:null};
test('baseline is 100; entry severity is 50',()=>{assert.equal(score(0),100);assert.equal(score(1),50);});
test('three seconds bad, two seconds good; tracking loss releases warning',()=>{
 const m=new Monitor();m.update(false,0);m.update(false,2);assert.equal(m.phase,'suspect');
 m.update(false,3);assert.equal(m.phase,'warning');m.update(true,4);assert.equal(m.phase,'warning');
 m.update(true,5);assert.equal(m.phase,'normal');m.update(false,6);m.update(false,9);m.update(null,10);assert.equal(m.phase,'normal');
});
test('classification hysteresis and chin rest',()=>{
 const a=new Analyzer();let r=a.update({...base,face:.36},base,'normal',0);assert.equal(r.reading,false);
 a.buffer=[];r=a.update({...base,face:.33},base,'normal',1);assert.equal(r.reading,false);
 a.buffer=[];assert.equal(a.update(base,base,'normal',2).reading,true);
 r=a.update({...base,chin:.2},base,'normal',3);assert.equal(r.cause,3);assert.equal(r.score,null);
 assert.equal(a.update({...base,chin:.35},base,'normal',4).chin,true);
 assert.equal(a.update({...base,chin:.4},base,'normal',5).chin,false);
});
test('missing landmarks are not measurements',()=>{
 assert.equal(metrics(null,640,480),null);
 const s=new Session(0);s.update(1,{reading:true,score:100,phase:'normal'});s.update(2,{reading:null,phase:'normal'},true);
 let r=s.summary(2);assert.equal(r.good_pct,100);assert.equal(r.measured_sec,1);assert.equal(r.away_sec,1);
 s.update(3,{reading:false,score:40,phase:'warning',cause:1});
 s.update(5,{reading:true,score:100,phase:'normal'});r=s.summary(5);
 assert.equal(r.warnings,1);assert.equal(r.avg_recovery_sec,2);assert.equal(r.causes_pct['구부정함'],100);
});
test('long frame gap counts at most one second; empty report has no score',()=>{
 const s=new Session(0);assert.equal(s.summary(0).avg_score,null);
 s.update(100,{reading:true,score:100,phase:'normal'});assert.equal(s.summary(100).measured_sec,1);
});
test('desktop gauge thresholds and clamped marker',()=>{
 assert.equal(gaugeState(.49).text,'정상');assert.equal(gaugeState(.5).text,'주의');
 assert.equal(gaugeState(1).color,'#e53935');assert.equal(gaugeState(3).position,100);
 assert.equal(gaugeState(undefined).position,null);
});
test('stored calibration must contain finite, usable ratios',()=>{
 assert.ok(validBaseline(base));assert.ok(!validBaseline({face:0,neck:.7,nod:.4,tilt:0}));
 assert.ok(!validBaseline({face:.3,neck:.7,nod:'wrong',tilt:0}));assert.ok(!validBaseline(null));
});
test('chin rest remains detectable with occluded eyes',()=>{
 const lm=Array.from({length:33},()=>({x:.5,y:.4,visibility:1}));
 lm[11]={x:.3,y:.7,visibility:1};lm[12]={x:.7,y:.7,visibility:1};
 lm[2].visibility=0;lm[5].visibility=0;lm[15].y=.43;lm[19].y=.42;
 const m=metrics(lm,640,480);assert.equal(m.valid,false);assert.ok(m.chin<.3);
 const a=new Analyzer();assert.equal(a.update(m,base,'normal',0).chin,true);
 assert.equal(a.update({valid:false,chin:.5},base,'normal',1).reading,null);
});
test('emergency reset restarts full warning delay',()=>{
 const m=new Monitor();m.update(false,0);m.update(false,3);assert.equal(m.phase,'warning');
 m.reset();m.update(false,4);m.update(false,6);assert.equal(m.phase,'suspect');
 m.update(false,7);assert.equal(m.phase,'warning');
});
test('chin time is separate from posture score and good ratio but still warns',()=>{
 const s=new Session(0),a=new Analyzer();
 s.update(1,a.update(base,base,'normal',1));
 s.update(2,a.update({...base,chin:.2},base,'normal',2));
 s.update(5,a.update({...base,chin:.2},base,'normal',5));
 const r=s.summary(5);
 assert.equal(r.avg_score,100);assert.equal(r.good_pct,100);assert.equal(r.measured_sec,1);
 assert.equal(r.chin_sec,2);assert.equal(r.warnings,1);assert.equal(r.causes_pct['턱 괴기'],undefined);
 const onlyChin=new Session(0);onlyChin.update(1,a.update({...base,chin:.2},base,'normal',6));
 assert.equal(onlyChin.summary(1).avg_score,null);
 assert.equal(onlyChin.summary(1).good_pct,null);
});
