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
  getAttribute(k){return this.attrs[k]??null;}
  hasAttribute(k){return Object.hasOwn(this.attrs,k);}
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
let modes=false,jobResponses=[],jobHooks=[],ad=false,requests=[],ticks=[],values={pairingToken:'token',qualityPreference:'2160'},h=[1080,720,360],folder='D:\\Videos';
let reels=[];
const player={duration:120,currentTime:10.25,paused:true,play(){this.paused=false;return Promise.resolve()},pause(){this.paused=true}};
const document={title:'Example - YouTube',createElement:tag=>new Element(tag),createTextNode:text=>{const n=new Element('#text');n.textContent=text;return n;},getElementById:id=>body.getElementById(id),body,querySelector(sel){return sel.includes('ad-showing')?(ad?{}:null):player;},querySelectorAll(){return reels;},addEventListener(){}};
const location={href:'https://www.youtube.com/watch?v=abcdefghijk'};
const ctx={document,location,URL,window:{innerWidth:1280,innerHeight:800},GM_getValue:(k,v)=>values[k]??v,GM_setValue:(k,v)=>values[k]=v,
 GM_xmlhttpRequest(opts){
  requests.push(opts);const path=new URL(opts.url).pathname;let data,code=200;
  if(path==='/health')data={features:modes?['formats','modes']:['formats'],folder};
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
  assert.equal(nodes.mode.disabled,true);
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
  // Shorts keeps neighbouring preloaded players alive. Only the current active
  // renderer may supply timestamps, including when the URL advances first.
  function reel(id,duration,currentTime,top,active,source){
    const node=new Element('ytd-reel-video-renderer');
    if(id)node.setAttribute('video-id',id);
    if(active)node.setAttribute('is-active','');
    const video={duration,currentTime,currentSrc:source,paused:true,ended:false,
      getBoundingClientRect(){return {left:400,right:800,top,bottom:top+700};},
      closest(sel){return sel.includes('reel-video-renderer')?node:null;},
      play(){this.paused=false;return Promise.resolve();},pause(){this.paused=true;}};
    node.querySelector=sel=>sel.includes('video')?video:null;
    node.matches=()=>false;
    return {node,video,setTop(value){top=value;}};
  }
  const preload=reel('PRELOADabcd',31,1,850,false,'blob:preload');
  const short1=reel('SHORT000001',17.2344,8,50,true,'blob:short1');
  reels=[preload.node,short1.node];
  location.href='https://www.youtube.com/shorts/SHORT000001';ticks[2]();await flush();
  assert.equal(nodes.toggle.textContent,'✂ 쇼츠 저장');
  assert.equal(nodes.start.value,'0:00.000');
  assert.equal(nodes.end.value,'0:17.234');
  await nodes.markStart.emit('click');assert.equal(nodes.start.value,'0:08.000');
  await nodes.whole.emit('click');assert.equal(nodes.start.value,'0:00.000');
  assert.equal(nodes.end.value,'0:17.234');
  await nodes.preview.emit('click');
  assert.equal(short1.video.currentTime,0);
  short1.video.currentTime=17.2;ticks[1]();
  short1.video.currentTime=0.02;ticks[1]();
  assert.equal(short1.video.paused,true,'native loop stops preview');
  modes=true;await nodes.refresh.emit('click');await flush();
  assert.equal(nodes.mode.disabled,false);
  nodes.mode.value='fast';await nodes.mode.emit('change');
  assert.equal(values.downloadMode,'fast');
  await nodes.save.emit('click');
  let shortReq=JSON.parse(requests.filter(r=>r.url.endsWith('/clip')).at(-1).data);
  assert.equal(shortReq.video,'SHORT000001');assert.equal(shortReq.end,17.234);
  assert.equal(shortReq.start,0);assert.equal(shortReq.mode,'fast');assert.equal(shortReq.whole,true);
  // New URL, old active player still present: must not save old timestamps.
  location.href='https://www.youtube.com/shorts/SHORT000002';ticks[2]();await flush();
  assert.equal(nodes.end.value,'');assert.equal(nodes.save.disabled,true);
  const prevRequests=requests.filter(r=>r.url.endsWith('/clip')).length;
  await nodes.save.emit('click');
  assert.equal(requests.filter(r=>r.url.endsWith('/clip')).length,prevRequests);
  // Active player arrives before its metadata.
  short1.node.removeAttribute('is-active');short1.setTop(-750);
  const short2=reel('SHORT000002',NaN,0,50,true,'blob:short2');
  reels=[short1.node,preload.node,short2.node];
  ticks[2]();assert.equal(nodes.end.value,'');assert.equal(nodes.save.disabled,true);
  short2.video.duration=9.125;ticks[2]();
  assert.equal(nodes.start.value,'0:00.000');assert.equal(nodes.end.value,'0:09.125');
  assert.equal(nodes.save.disabled,false);
  short2.video.currentTime=2.25;await nodes.markStart.emit('click');ticks[2]();
  assert.equal(nodes.start.value,'0:02.250','edit is not overwritten by polling');
  await nodes.save.emit('click');
  shortReq=JSON.parse(requests.filter(r=>r.url.endsWith('/clip')).at(-1).data);
  assert.equal(shortReq.video,'SHORT000002');assert.equal(shortReq.start,2.25);assert.equal(shortReq.end,9.125);assert.equal(shortReq.whole,false);
  // Current YouTube COW carousel (verified in a real page): one reused player,
  // no is-active or video-id attribute, current video is the title link.
  const cow=reel('',14.5,0,50,false,'blob:reused');
  cow.node.tag='ytd-reel-video-renderer-cow';
  const titleLink=new Element('a');titleLink.setAttribute('href','https://www.youtube.com/shorts/COWSHORT001');
  cow.node.querySelector=sel=>sel.startsWith('a.ytp-title-link')?titleLink:sel.includes('video')?cow.video:null;
  location.href='https://www.youtube.com/shorts/COWSHORT001';reels=[cow.node];ticks[2]();await flush();
  assert.equal(nodes.end.value,'0:14.500');
  location.href='https://www.youtube.com/shorts/COWSHORT002';ticks[2]();
  assert.equal(nodes.end.value,'');assert.equal(nodes.save.disabled,true);
  titleLink.setAttribute('href','https://www.youtube.com/shorts/COWSHORT002');
  cow.video.duration=21.5;ticks[2]();await flush();
  assert.equal(nodes.end.value,'0:21.500');assert.equal(nodes.save.disabled,false);
  cow.video.duration=21.75;ticks[2]();assert.equal(nodes.end.value,'0:21.750','whole range follows late metadata');
  await nodes.save.emit('click');
  shortReq=JSON.parse(requests.filter(r=>r.url.endsWith('/clip')).at(-1).data);
  assert.equal(shortReq.video,'COWSHORT002');assert.equal(shortReq.end,21.75);
  location.href='https://www.youtube.com/watch?v=abcdefghijk';ticks[2]();await flush();
  assert.equal(nodes.toggle.textContent,'✂ 구간 저장');assert.equal(nodes.end.value,'');
  console.log('PASS: active Shorts, whole duration, native looping, SPA stale player guard, metadata delay, edit preservation, watch regression.');
  console.log('PASS: strict Trusted Types mock, DOM mount, duplicate prevention, format detection/fallback/restoration, folder, fine timing, preview, filename, download, SPA navigation.');
})().catch(e=>{console.error(e);process.exitCode=1;});
