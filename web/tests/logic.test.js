import {test} from 'node:test';
import assert from 'node:assert/strict';
import {Analyzer,Monitor,Session,metrics,score} from '../logic.js';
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
 r=a.update({...base,chin:.2},base,'normal',3);assert.equal(r.cause,3);assert.equal(r.score,50);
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
