// Browser API simulation; does not claim to test Chrome/Tampermonkey itself.
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
class Element {
  constructor(){this.hidden=false;this.value='';this.style={};this.attrs={};this.events={};this.textContent='';this.isConnected=false;}
  addEventListener(event,cb){this.events[event]=cb;}
  setAttribute(k,v){this.attrs[k]=v;}
  async emit(event){return this.events[event]?.({stopPropagation(){}});}
}
const ids=['toggle','panel','pair','start','end','markStart','markEnd','quality','save','status','length','setup'];
const nodes=Object.fromEntries(ids.map(id=>[id,new Element()]));
nodes.panel.hidden=true;nodes.start.value='0:00.000';nodes.quality.value='1080';
let root=new Element(),ad=false,requests=[],tick,token='test-token';
root.attachShadow=()=>({innerHTML:'',getElementById:id=>nodes[id]});
const player={duration:120,currentTime:10.25};
const document={
  createElement:()=>root,body:{append(el){el.isConnected=true;}},
  querySelector(sel){return sel.includes('ad-showing')?(ad?{}:null):player;},
  addEventListener(){},
};
const location={href:'https://www.youtube.com/watch?v=abcdefghijk'};
const context={document,location,URL,GM_getValue:()=>token,GM_setValue:(_,x)=>token=x,
  GM_xmlhttpRequest(opts){
    requests.push(opts);
    const data=opts.method==='POST'?{id:'testjob'}:{state:'done',filename:'test.mp4'};
    queueMicrotask(()=>opts.onload({status:opts.method==='POST'?202:200,responseText:JSON.stringify(data)}));
  },prompt:()=>token,setInterval:cb=>tick=cb,setTimeout,Promise,console};
vm.runInNewContext(fs.readFileSync('YT-Clip-Monkey.user.js','utf8'),context);
(async()=>{
  assert.equal(root.hidden,false);
  await nodes.toggle.emit('click');
  assert.equal(nodes.start.value,'0:10.250');assert.equal(nodes.end.value,'0:20.250');
  player.currentTime=25.52;await nodes.markStart.emit('click');
  player.currentTime=29.01;await nodes.markEnd.emit('click');
  assert.equal(nodes.start.value,'0:25.520');assert.equal(nodes.end.value,'0:29.010');
  assert.match(nodes.length.textContent,/3.490/);
  await nodes.save.emit('click');
  assert.deepEqual(JSON.parse(requests[0].data),{video:'abcdefghijk',start:25.52,end:29.01,quality:'1080'});
  assert.equal(requests[0].headers['X-Clip-Token'],token);
  assert.match(nodes.status.textContent,/저장 완료/);assert.equal(nodes.save.disabled,false);
  nodes.end.value='0:20';await nodes.save.emit('click');assert.equal(requests.length,2);
  ad=true;await nodes.markStart.emit('click');assert.match(nodes.status.textContent,/광고/);
  ad=false;location.href='https://www.youtube.com/watch?v=ABCDEFGHIJK';tick();
  assert.equal(nodes.end.value,'');
  location.href='https://www.youtube.com/';tick();assert.equal(root.hidden,true);
  console.log('PASS: timestamp capture, range validation, request, status, ads, SPA navigation (simulated DOM).');
})().catch(e=>{console.error(e);process.exitCode=1;});
