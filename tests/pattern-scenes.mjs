import assert from 'node:assert/strict';
import {readFileSync,existsSync} from 'node:fs';
import {test} from 'node:test';
import {practiceScene,ballAt} from '../docs/drill-scene.js';
const data=new URL('../docs/data/',import.meta.url);
const read=file=>JSON.parse(readFileSync(new URL(file,data),'utf8'));
const {patterns}=read('patterns.json'),{scenes}=read('pattern-scenes.json');

test('Every catalog pattern has a court sequence and every filmed example has a local poster and bounded playback',()=>{
  assert.deepEqual(Object.keys(scenes).sort(),patterns.map(p=>p.id).sort());
  for(const p of patterns)for(const f of p.film||[]){
    const url=new URL(f.url),id=url.searchParams.get('v'),start=parseInt(url.searchParams.get('t'));
    assert.ok(f.endSeconds>start && f.endSeconds-start<=25);
    assert.ok(existsSync(new URL('pattern-frames/'+id+'-'+start+'.jpg',data)));
  }
});

test('All flights cross the net above the tape and meet the next contact continuously',()=>{
  for(const [id,scene] of Object.entries(scenes)){
    const {steps}=practiceScene(scene);
    for(const [i,s] of steps.entries()){
      assert.equal(s.actor.startsWith('near'),s.from[1]>.5,id);
      assert.notEqual(s.from[1]>.5,s.to[1]>.5,id);
      let last=ballAt(s,0),cross=false;
      for(let k=1;k<=240;k++){
        const b=ballAt(s,k/240);
        assert.ok(b.every(Number.isFinite)&&b[2]>=-1e-8,id);
        if((last[1]-.5)*(b[1]-.5)<=0 && last[1]!==b[1]){
          const u=(.5-last[1])/(b[1]-last[1]);
          const x=last[0]+(b[0]-last[0])*u,z=last[2]+(b[2]-last[2])*u;
          assert.ok(z>=.914+.156*Math.abs(x-.5)*2,id+' clips the tape');
          cross=true;
        }
        last=b;
      }
      assert.ok(cross,id);
      if(i+1<steps.length){
        const next=ballAt(steps[i+1],0);
        for(let axis=0;axis<3;axis++)assert.ok(Math.abs(last[axis]-next[axis])<1e-8,id+' contact jump');
        if(s.intercepted)assert.ok(last[2]>.5,id);
      }
    }
  }
});
test('Ratio changes occur on the near player’s correct contact and a fourth player is present for doubles',()=>{
  for(const [id,count] of [['one-cross',1],['two-cross',2],['three-cross',3]]){
    const shots=scenes[id].steps.filter(s=>s.actor==='near');assert.equal(shots.length,count+1);
    for(const s of shots.slice(0,-1))assert.notEqual(s.from[0]>.5,s.to[0]>.5);
    assert.equal(shots.at(-1).from[0]>.5,shots.at(-1).to[0]>.5);
  }
  for(const p of patterns.filter(p=>p.group==='Doubles plays'))assert.equal(Object.keys(practiceScene(scenes[p.id]).tracks).length,4);
});
