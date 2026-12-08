// Simulated DOM and helper API, not a real Chrome/Tampermonkey test.
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
class Element {
  constructor(tag='div'){this.tag=tag;this.hidden=false;this.value='';this.id='';this.style={};this.attrs={};this.events={};this.textContent='';this.isConnected=false;this.children=[];}
  // Model the browser's strict Trusted Types policy: raw HTML setters throw.
  set innerHTML(_){throw new TypeError("This document requires TrustedHTML assignment");}
  set outerHTML(_){throw new TypeError("This document requires TrustedHTML assignment");}
  insertAdjacentHTML(){throw new TypeError("This document requires TrustedHTML assignment");}
  addEventListener(event,cb){this.events[event]=cb;}
  setAttribute(k,v){this.attrs[k]=v;if(k==='id')this.id=v;if(k==='hidden')this.hidden=true;if(k==='value')this.value=v;}
  removeAttribute(k){delete this.attrs[k];this.value='';}
  append(...children){this.children.push(...children);for(const child of children)if(child.tag==='#text')this.textContent+=child.textContent;}
  replaceChildren(...children){this.children=[];this.textContent='';this.append(...children);}
  add(opt){this.append(opt);}
  get options(){return this.children;}
  getElementById(id){for(const child of this.children){if(child.id===id)return child;const found=child.getElementById(id);if(found)return found;}return null;}
  attachShadow(){this.shadow=new Element('#shadow');return this.shadow;}
  async emit(event){return this.events[event]?.({stopPropagation(){}});}
  click(){return this.emit('click');}
}
const script=fs.readFileSync('YT-Clip-Monkey.user.js','utf8');
const body=new Element('body');
body.append=function(el){this.children.push(el);el.isConnected=true;};
let jobResponses=[],jobHooks=[],ad=false,requests=[],ticks=[],values={pairingToken:'token',qualityPreference:'2160'},h=[1080,720,360],folder='D:\\Videos';
const player={duration:120,currentTime:10.25,paused:true,play(){this.paused=false;return Promise.resolve()},pause(){this.paused=true}};
const document={title:'Example - YouTube',createElement:tag=>new Element(tag),createTextNode:text=>{const n=new Element('#text');n.textContent=text;return n;},getElementById:id=>body.getElementById(id),body,querySelector(sel){return sel.includes('ad-showing')?(ad?{}:null):player;},addEventListener(){}};
const location={href:'https://www.youtube.com/watch?v=abcdefghijk'};
const ctx={document,location,URL,GM_getValue:(k,v)=>values[k]??v,GM_setValue:(k,v)=>values[k]=v,
 GM_xmlhttpRequest(opts){
  requests.push(opts);const path=new URL(opts.url).pathname;let data,code=200;
  if(path==='/health')data={features:['formats'],folder};
  if(path==='/formats')data={heights:h,title:'Example'};
  if(path==='/settings'){folder=JSON.parse(opts.data).folder;data={folder};}
  if(path==='/clip'){code=202;data={id:'testjob'};}
  if(path==='/job'){data=jobResponses.shift()||{state:'done',filename:'test.mp4',height:1080};}
  if(path==='/open-folder')data={ok:true};
  queueMicrotask(()=>opts.onload({status:code,responseText:JSON.stringify(data)}));
 },prompt:()=>values.pairingToken,setInterval:cb=>ticks.push(cb),setTimeout:cb=>setImmediate(()=>{jobHooks.shift()?.();cb();}),Promise,console};
vm.runInNewContext(script,ctx);
const root=document.getElementById('yt-clip-monkey-root');
assert.ok(root && root.isConnected, 'UI mounted under strict Trusted Types mock');
const nodes=new Proxy({}, {get:(_,id)=>root.shadow.getElementById(id)});
assert.equal(nodes.toggle.textContent,'✂ 구간 저장');
assert.equal(nodes.panel.hidden,true);
assert.equal(nodes.setup.attrs.href,'http://127.0.0.1:17943/');
vm.runInNewContext(script,ctx); // duplicate injection should be ignored
assert.equal(body.children.length,1);
const flush=()=>new Promise(r=>setImmediate(r));
(async()=>{
  assert.equal(root.hidden,false);
  await nodes.toggle.emit('click');await flush();
  assert.equal(nodes.start.value,'0:10.250');assert.equal(nodes.end.value,'0:20.250');
  assert.equal(nodes.quality.value,'1080');assert.equal(values.qualityPreference,'2160');
  assert.equal(nodes.quality.options.find(o=>o.value==='2160').disabled,true);
  player.currentTime=25.52;await nodes.markStart.emit('click');
  player.currentTime=29.01;await nodes.markEnd.emit('click');
  assert.match(nodes.length.textContent,/3.490/);
  await nodes['s.1'].emit('click');assert.equal(nodes.start.value,'0:25.620');
  await nodes.preview.emit('click');assert.equal(player.currentTime,25.62);
  player.currentTime=29.02;ticks[1]();assert.equal(player.paused,true);
  await nodes.settings.emit('click');nodes.folder.value='E:\\Clips';
  await nodes.saveFolder.emit('click');assert.equal(folder,'E:\\Clips');
  nodes.filename.value='Custom';
  jobResponses=[{state:'running',phase:'다운로드 및 구간 추출',message:'[download] 34.2% at 2.0MiB/s ETA 00:12',progress:34.2},
    {state:'running',phase:'다운로드 및 구간 추출',message:'ffmpeg running',progress:null},
    {state:'running',phase:'MP4 호환 변환',message:'out_time_us=200000',progress:65},
    {state:'done',filename:'test.mp4',height:1080}];
  const stages=[];
  jobHooks=[()=>{stages.push([nodes.jobStage.textContent,nodes.jobDetail.textContent,nodes.progress.value]);nodes.toggle.click();},
    ()=>{stages.push([nodes.jobStage.textContent,nodes.jobDetail.textContent,nodes.progress.value]);assert.equal(nodes.panel.hidden,true);assert.equal(nodes.jobCard.hidden,false);},
    ()=>{stages.push([nodes.jobStage.textContent,nodes.jobDetail.textContent,nodes.progress.value]);},
    ];
  await nodes.save.emit('click');
  assert.match(stages[0][0],/34%/);assert.match(stages[0][1],/2.0MiB\/s/);
  assert.match(stages[1][1],/진행률 미제공/);assert.equal(stages[1][2],'');
  assert.match(stages[2][0],/65%/);assert.match(nodes.jobStage.textContent,/100%/);
  assert.equal(nodes.jobCard.hidden,false);assert.equal(nodes.progress.hidden,false);
  await nodes.toggle.emit('click');await flush();
  const req=requests.find(r=>r.url.endsWith('/clip'));
  assert.deepEqual(JSON.parse(req.data),{video:'abcdefghijk',start:25.62,end:29.01,quality:'1080',name:'Custom'});
  assert.equal(req.headers['X-Clip-Token'],'token');
  assert.match(nodes.status.textContent,/저장 완료/);assert.equal(nodes.openFolder.hidden,false);
  await nodes.openFolder.emit('click');assert.equal(JSON.parse(requests.at(-1).data).id,'testjob');
  ad=true;await nodes.markStart.emit('click');assert.match(nodes.status.textContent,/광고/);
  ad=false;h=[2160,1080,720];location.href='https://www.youtube.com/watch?v=ABCDEFGHIJK';ticks[2]();await flush();
  assert.equal(nodes.end.value,'');assert.equal(nodes.quality.value,'2160');assert.equal(nodes.filename.value,'');
  location.href='https://www.youtube.com/';ticks[2]();assert.equal(root.hidden,false);
  assert.equal(nodes.jobCard.hidden,false);assert.equal(nodes.toggle.hidden,true);
  await nodes.jobDismiss.emit('click');assert.equal(root.hidden,true);
  location.href='https://www.youtube.com/watch?v=ABCDEFGHIJK';ticks[2]();
  await nodes.toggle.emit('click');await flush();
  jobResponses=[{state:'error',message:'test failure'}];await nodes.save.emit('click');
  assert.match(nodes.jobStage.textContent,/다운로드 실패/);assert.match(nodes.jobDetail.textContent,/test failure/);
  jobResponses=[{state:'cancelled'}];await nodes.save.emit('click');
  assert.match(nodes.jobStage.textContent,/취소됨/);assert.equal(nodes.progress.hidden,true);
  console.log('PASS: strict Trusted Types mock, DOM mount, duplicate prevention, format detection/fallback/restoration, folder, fine timing, preview, filename, download, SPA navigation.');
})().catch(e=>{console.error(e);process.exitCode=1;});
