// ==UserScript==
// @name         YT Clip Monkey
// @namespace    local.yt-clip-monkey
// @version      1.5.1
// @updateURL    https://raw.githubusercontent.com/Hemu-ER/YT-Clip-Monkey/main/YT-Clip-Monkey.user.js
// @downloadURL  https://raw.githubusercontent.com/Hemu-ER/YT-Clip-Monkey/main/YT-Clip-Monkey.user.js
// @description  Save a selected YouTube video or Short using a local helper. Requires YT Clip Monkey Helper.
// @description:ko 유튜브 일반 영상과 쇼츠에서 전체 또는 선택 구간을 로컬 도우미로 MP4 저장합니다.
// @match        https://www.youtube.com/*
// @match        https://m.youtube.com/*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @connect      127.0.0.1
// @run-at       document-idle
// @noframes
// ==/UserScript==
(() => {
  'use strict';
  const API = 'http://127.0.0.1:17943';
  if (document.getElementById('yt-clip-monkey-root')) return;
  const root = document.createElement('div');
  root.id = 'yt-clip-monkey-root';
  const shadow = root.attachShadow({mode:'closed'});
  // Construct trusted, static UI with DOM methods. No HTML parsing sinks or
  // Trusted Types policy creation: works with YouTube's enforced Trusted Types.
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    for (const child of children) {
      if (typeof child === 'string') node.append(document.createTextNode(child));
      else node.append(child);
    }
    return node;
  }
  shadow.append(
    el("style", {}, `
      :host{all:initial;position:fixed;right:18px;bottom:20px;z-index:2147483640;font:14px system-ui,sans-serif;color:#eee}
      *{box-sizing:border-box}button,input,select{font:inherit}
      button{cursor:pointer;color:#f4f4f4;background:#333;border:1px solid #555;border-radius:7px;padding:8px 10px}
      button:hover{background:#494949}button:disabled{opacity:.45;cursor:not-allowed}
      #toggle{display:block;margin-left:auto;background:#e6e6e6;color:#171717;font-weight:700;border:0;box-shadow:0 3px 18px #0005}
      #panel{max-height:calc(100vh - 85px);overflow:auto;width:min(360px,calc(100vw - 36px));background:#191919;border:1px solid #444;border-radius:12px;padding:14px;margin-bottom:8px;box-shadow:0 6px 24px #0008}
      :host([data-job-visible="true"]) #panel{max-height: max(100px,calc(100vh - 250px))}
      [hidden]{display:none!important}h3{margin:0 0 12px;font-size:16px;display:flex;align-items:center;justify-content:space-between}
      label{display:block;font-size:12px;color:#bdbdbd;margin:10px 0 5px}
      input,select{background:#292929;border:1px solid #555;color:#fff;border-radius:7px;padding:8px;width:100%;min-width:0}
      .row{display:flex;gap:6px;align-items:center}.row input{flex:1}.row button{white-space:nowrap}
      #save{width:100%;margin-top:12px;background:#dc2626;border:0;font-weight:700}
      #status{font-size:12px;line-height:1.5;color:#d2d2d2;overflow-wrap:anywhere;margin-top:10px;min-height:18px}
      #length{color:#aaa;font-size:12px;margin-top:7px}
      .link{color:#aaa;background:none;border:0;font-size:12px;padding:4px}
      .fine{display:flex;gap:4px;margin-top:4px}.fine button{flex:1;padding:4px;font-size:12px}
      #folderText{font-size:12px;overflow-wrap:anywhere;color:#aaa}
      #progress{width:100%;margin-top:8px;accent-color:#dc2626;height:8px}
      #jobCard{width:min(360px,calc(100vw - 36px));background:#191919;border:1px solid #444;border-radius:10px;margin-bottom:8px;padding:11px 13px;box-shadow:0 4px 18px #0006}
      #jobStage{font-size:13px;font-weight:700;flex:1;min-width:0}
      #jobTime,#jobDetail{font-size:12px;color:#c4c4c4;overflow-wrap:anywhere;line-height:1.5}
      #jobDetail{margin-top:5px}
      #jobCard[data-state="done"] #jobStage{color:#86efac}
      #jobCard[data-state="error"] #jobStage{color:#fca5a5}
      #jobCard .actions button{padding:6px;font-size:12px}
      #jobDismiss{font-size:16px;padding:0 4px}
      .muted{font-size:12px;color:#aaa;margin:5px 0}.actions{display:flex;gap:6px;margin-top:8px}.actions button{flex:1}
      a{color:#ddd}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid #9bd}
    `),
    el("section", {"id": "panel", "hidden": "", "aria-label": "구간 저장"},
      el("h3", {},
        "구간 저장",
        el("button", {"id": "pair", "class": "link", "type": "button"}, "연결 설정")
      ),
      el("label", {"for": "start"}, "시작 시간"),
      el("div", {"class": "row"},
        el("input", {"id": "start", "placeholder": "0:00.000", "value": "0:00.000"}),
        el("button", {"id": "markStart", "type": "button"}, "현재 위치")
      ),
      el("div", {"class": "fine"},
        el("button", {"id": "s-1"}, "−1초"),
        el("button", {"id": "s-.1"}, "−0.1"),
        el("button", {"id": "s.1"}, "+0.1"),
        el("button", {"id": "s1"}, "+1초")
      ),
      el("label", {"for": "end"}, "종료 시간"),
      el("div", {"class": "row"},
        el("input", {"id": "end", "placeholder": "0:10.000"}),
        el("button", {"id": "markEnd", "type": "button"}, "현재 위치")
      ),
      el("div", {"class": "fine"},
        el("button", {"id": "e-1"}, "−1초"),
        el("button", {"id": "e-.1"}, "−0.1"),
        el("button", {"id": "e.1"}, "+0.1"),
        el("button", {"id": "e1"}, "+1초")
      ),
      el("div", {"id": "length"}, "구간 길이 —"),
      el("div", {"class": "actions"},
        el("button", {"id": "preview"}, "구간 미리보기"),
        el("button", {"id": "repeat", "aria-pressed": "false"}, "반복 꺼짐"),
        el("button", {"id": "whole"}, "전체 구간")
      ),
      el("label", {"for": "quality"},
        "최대 화질 · MP4",
        el("button", {"id": "refresh", "class": "link"}, "화질 새로 확인")
      ),
      el("select", {"id": "quality"},
        el("option", {"value": "best"}, "최고 화질"),
        el("option", {"value": "4320"}, "4320p (8K)"),
        el("option", {"value": "2160"}, "2160p (4K)"),
        el("option", {"value": "1440"}, "1440p (QHD)"),
        el("option", {"value": "1080"}, "1080p (FHD)"),
        el("option", {"value": "720"}, "720p (HD)"),
        el("option", {"value": "480"}, "480p"),
        el("option", {"value": "360"}, "360p"),
        el("option", {"value": "240"}, "240p"),
        el("option", {"value": "144"}, "144p")
      ),
      el("div", {"id": "qualityNote", "class": "muted"}, "영상 화질 확인 전"),
      el("label", {"for": "mode"}, "저장 방식"),
      el("select", {"id": "mode"},
        el("option", {"value": "auto"}, "자동 최적화 (권장)"),
        el("option", {"value": "fast"}, "고속 · 구간 오차 허용"),
        el("option", {"value": "precise"}, "정밀 · 정확한 구간")
      ),
      el("div", {"id": "modeNote", "class": "muted"}, "전체 영상은 빠르게, 지정 구간은 정밀하게 저장"),
      el("label", {"for": "filename"}, "파일명 · MP4"),
      el("input", {"id": "filename", "placeholder": "영상 제목 + 구간", "maxlength": "160"}),
      el("div", {"class": "row"},
        el("span", {"id": "folderText"}, "저장 폴더: 연결 확인 전"),
        el("button", {"id": "settings", "class": "link"}, "변경")
      ),
      el("div", {"id": "folderPanel", "hidden": ""},
        el("label", {"for": "folder"}, "로컬 저장 폴더"),
        el("input", {"id": "folder", "placeholder": "D:\\Videos\\Clips"}),
        el("div", {"class": "actions"},
          el("button", {"id": "browse"}, "폴더 선택"),
          el("button", {"id": "saveFolder"}, "경로 저장")
        )
      ),
      el("button", {"id": "save", "type": "button"}, "구간 다운로드"),
      el("div", {"id": "connection", "class": "muted"}, "도우미 연결 미확인"),
      el("div", {"id": "status", "role": "status", "aria-live": "polite"}, "시작점과 종료점을 지정해."),
      el("a", {"id": "setup", "href": API + "/", "target": "_blank", "rel": "noopener noreferrer", "style": "font-size:12px"}, "로컬 도우미 연결 페이지")
    ),
    el("section", {"id": "jobCard", "hidden": "", "aria-label": "다운로드 현황"},
      el("div", {"class": "row"},
        el("span", {"id": "jobStage", "role": "status", "aria-live": "polite"}, "다운로드 준비"),
        el("span", {"id": "jobTime"}),
        el("button", {"id": "jobDismiss", "class": "link", "aria-label": "다운로드 현황 닫기", "hidden": ""}, "×")
      ),
      el("progress", {"id": "progress", "max": "100", "aria-label": "현재 단계 진행률"}),
      el("div", {"id": "jobDetail"}),
      el("div", {"class": "actions"},
        el("button", {"id": "cancel", "hidden": ""}, "다운로드 취소"),
        el("button", {"id": "openFolder", "hidden": ""}, "저장 폴더 열기")
      )
    ),
    el("button", {"id": "toggle", "type": "button", "aria-expanded": "false"}, "✂ 구간 저장")
  );
  const $ = id => shadow.getElementById(id);
  const status = msg => { $('status').textContent = msg; };
  let token = GM_getValue('pairingToken', '');
  let active = false, previousVideo = '', activeJob = '', completedJob = '', heights = null, preference = GM_getValue('qualityPreference','1080'), formatSeq = 0, helperReady = false;
  let modeSupported=false, mode=GM_getValue('downloadMode','auto');
  if(!['auto','fast','precise'].includes(mode))mode='auto';
  $('mode').value=mode;
  function renderMode(){
    $('mode').disabled=!modeSupported;
    $('modeNote').textContent=!modeSupported?'v1.5.0 도우미에서 최적화 지원':
      mode==='fast'?'구간 시작·종료가 키프레임에 따라 달라질 수 있어.':
      mode==='precise'?'부분 영상은 정밀하게 자르고 MP4로 저장.':
      '전체 영상은 빠르게, 지정 구간은 정밀하게 저장';
  }
  $('mode').addEventListener('change',()=>{mode=$('mode').value;GM_setValue('downloadMode',mode);renderMode();});
  renderMode();
  let previewState = null, repeat = false, title = '';
  let shortAutoRange = false, lastShortPlayer = null, lastShortSource = '', awaitingShort = null;
  let jobStarted = 0;
  function elapsed(){
    const seconds=Math.max(0,Math.floor((Date.now()-jobStarted)/1000));
    const hours=Math.floor(seconds/3600),minutes=Math.floor(seconds/60)%60;
    return (hours?hours+':':'')+String(minutes).padStart(2,'0')+':'+String(seconds%60).padStart(2,'0');
  }
  function showJob(stage, detail='', percent=null, state='running'){
    $('jobCard').hidden=false;root.setAttribute('data-job-visible','true');
    $('jobCard').setAttribute('data-state',state);
    const numeric=Number.isFinite(percent);
    const value=numeric?Math.max(0,Math.min(100,percent)):null;
    $('jobStage').textContent=stage+(numeric?' · '+Math.floor(value)+'%':'');
    $('jobDetail').textContent=detail;
    $('jobTime').textContent=elapsed();
    $('progress').hidden=['error','cancelled','unknown'].includes(state);
    if(numeric)$('progress').value=value;else $('progress').removeAttribute('value');
    $('jobDismiss').hidden=state==='running';
  }
  $('jobDismiss').addEventListener('click',()=>{if(!active){$('jobCard').hidden=true;root.setAttribute('data-job-visible','false');sync();}});
  setInterval(()=>{if(active)$('jobTime').textContent=elapsed();},1000);

  const defaultHeights = [4320,2160,1440,1080,720,480,360,240,144];
  function renderQualities(){
    const available = heights || defaultHeights;
    const all = [...new Set([...defaultHeights,...available, ...(preference==='best'?[]:[Number(preference)])])].filter(Number.isFinite).sort((a,b)=>b-a);
    $('quality').replaceChildren(el('option', {value:'best'}, '원본 최고 화질'));
    for(const h of all){
      const option = el('option', {value:String(h)}, h+'p'+(heights&&!available.includes(h)?' · 미지원':''));
      option.disabled=!!heights&&!available.includes(h);
      $('quality').add(option);
    }
    const chosen=preference==='best'?'best':(heights?String(available.find(h=>h<=Number(preference))||''):preference);
    $('quality').value=chosen;
    $('qualityNote').textContent=!heights?'화질 미확인 · 다운로드 시 선택한 화질 이하로 시도':
      chosen===''?'선호 화질 이하의 영상이 없어. 다른 화질을 선택해.':
      chosen!==preference?'선호 '+preference+'p → '+chosen+'p (이 영상만)':
      '지원 최대 '+available[0]+'p';
    if(isShort()) $('qualityNote').textContent+=' · 세로 영상 높이 기준';
  }
  async function health(){
    if(!token){helperReady=false;$('connection').textContent='연결 키 필요';return false;}
    let h;try{h=await request('GET','/health');}catch(e){helperReady=false;$('connection').textContent='도우미 연결 실패';throw e;}
    helperReady=Array.isArray(h.features)&&h.features.includes('formats');
    modeSupported=helperReady&&h.features.includes('modes');renderMode();
    if(!helperReady){$('connection').textContent='도우미 업데이트 필요';throw new Error('로컬 도우미를 v1.3.0 이상으로 업데이트해.');}
    $('connection').textContent='도우미 연결됨 · v'+(h.version||'1.3.0');
    updateFolder(h.folder);return true;
  }
  function updateFolder(folder){$('folder').value=folder;$('folderText').textContent='저장 폴더: '+folder;}
  async function refreshFormats(){
    const id=videoId(),seq=++formatSeq;
    if(!id||!token)return;
    $('refresh').disabled=true;$('qualityNote').textContent='지원 화질 확인 중…';
    try{
      await health();
      const result=await request('POST','/formats',{video:id},55000);
      if(seq!==formatSeq||id!==videoId())return;
      heights=result.heights.filter(h=>Number.isInteger(h)&&h>0).sort((a,b)=>b-a);
      if(!heights.length)throw new Error('다운로드 가능한 화질 없음');
      title=result.title||'';
      renderQualities();
    }catch(e){
      if(seq===formatSeq){heights=null;renderQualities();$('qualityNote').textContent='화질 확인 실패 · '+e.message;}
    }finally{if(seq===formatSeq)$('refresh').disabled=false;}
  }
  function stopPreview(pause=true){
    if(previewState&&pause)previewState.player.pause();
    previewState=null;$('preview').textContent='구간 미리보기';
  }
  function range(){
    const a=parseTime($('start').value),b=parseTime($('end').value),v=player();
    if(!v||!Number.isFinite(a)||!Number.isFinite(b)||a<0||b<=a||b>v.duration+0.001||!Number.isFinite(v.duration))return null;
    return {a,b,v};
  }
  async function preview(){
    if(previewState){stopPreview();return;}
    const r=range();if(!r||adPlaying()){status('유효한 영상 구간을 지정해.');return;}
    const {a,b,v}=r;
    v.currentTime=a;previewState={player:v,start:a,end:Math.min(b,v.duration),id:videoId(),lastTime:a};
    $('preview').textContent='미리보기 중지';
    try{await v.play();}catch(e){stopPreview(false);status('미리보기 재생 실패');}
  }
  $('preview').addEventListener('click',preview);
  $('whole').addEventListener('click',()=>{
    if(!selectWhole()){status('영상 재생 정보를 기다려. 전체 구간은 2시간 이하만 지원해.');return;}
    shortAutoRange=false;
  });
  $('repeat').addEventListener('click',()=>{repeat=!repeat;$('repeat').textContent=repeat?'반복 켜짐':'반복 꺼짐';$('repeat').setAttribute('aria-pressed',String(repeat));});
  function previewTick(){
    const p=previewState;if(!p)return;
    if(p.id!==videoId()||adPlaying()||p.player!==player()){stopPreview(false);return;}
    const now=p.player.currentTime;
    const wrapped=isShort()&&now+0.15<p.lastTime&&p.lastTime>=p.end-0.25;
    p.lastTime=now;
    if(now>=p.end||p.player.ended||wrapped){
      if(repeat){p.player.currentTime=p.start;p.lastTime=p.start;p.player.play().catch(()=>stopPreview(false));}
      else {p.player.currentTime=p.end;stopPreview();}
    }
  }
  setInterval(previewTick,50);
  for(const [prefix,field] of [['s','start'],['e','end']]){
    for(const d of [-1,-.1,.1,1]){
      const id=prefix+(Math.abs(d)===.1?String(d).replace('0.','.'):String(d));
      $(id).addEventListener('click',()=>{
        const old=parseTime($(field).value),v=player();if(!Number.isFinite(old)||!v||!Number.isFinite(v.duration))return;
        const a=parseTime($('start').value),b=parseTime($('end').value);
        const next=Math.max(field==='end'&&Number.isFinite(a)?a+.001:0,Math.min(field==='start'&&Number.isFinite(b)?b-.001:v.duration,old+d));
        shortAutoRange=false;$(field).value=fmt(next);updateLength();stopPreview();
      });
    }
  }
  $('quality').addEventListener('change',()=>{preference=$('quality').value;GM_setValue('qualityPreference',preference);renderQualities();});
  $('refresh').addEventListener('click',()=>{if(token||pair())refreshFormats();});
  $('settings').addEventListener('click',async()=>{if(!token&&!pair())return;$('folderPanel').hidden=!$('folderPanel').hidden;try{await health();}catch(e){status(e.message);}});
  async function changeFolder(pick){
    if(!token&&!pair())return;
    $('browse').disabled=$('saveFolder').disabled=true;
    const typed=$('folder').value;
    try{await health();const r=await request('POST',pick?'/pick-folder':'/settings',pick?{}:{folder:typed},pick?600000:10000);updateFolder(r.folder);status('저장 폴더 설정 완료');$('folderPanel').hidden=true;}
    catch(e){status('폴더 설정 실패 · '+e.message);}finally{$('browse').disabled=$('saveFolder').disabled=false;}
  }
  $('browse').addEventListener('click',()=>changeFolder(true));
  $('saveFolder').addEventListener('click',()=>changeFolder(false));
  $('cancel').addEventListener('click',async()=>{if(!activeJob)return;const id=activeJob;$('cancel').disabled=true;try{await request('POST','/cancel',{id});if(activeJob===id){status('취소 중…');showJob('취소 중…','도우미 응답 대기');}}catch(e){if(activeJob===id){status(e.message);$('jobDetail').textContent=e.message;$('cancel').disabled=false;}}});
  $('openFolder').addEventListener('click',async()=>{try{await request('POST','/open-folder',{id:completedJob});}catch(e){status(e.message);$('jobDetail').textContent=e.message;}});
  renderQualities();
  function videoId() {
    const url = new URL(location.href);
    const id = url.pathname === '/watch' ? url.searchParams.get('v') :
      url.pathname.startsWith('/shorts/') ? url.pathname.split('/')[2] : '';
    return /^[A-Za-z0-9_-]{11}$/.test(id || '') ? id : '';
  }
  function isShort() { return new URL(location.href).pathname.startsWith('/shorts/'); }
  const reelSelector='ytd-reel-video-renderer, ytd-reel-video-renderer-cow, ytm-reel-video-renderer, ytm-reel-video-renderer-cow, ytm-shorts-lockup-view-model';
  function reelId(reel) {
    const value=reel?.getAttribute('video-id')||reel?.getAttribute('data-video-id')||'';
    if(/^[A-Za-z0-9_-]{11}$/.test(value))return value;
    // The current desktop Shorts carousel uses a COW renderer with no
    // video-id or is-active attributes. Its own player title link identifies it.
    const href=reel?.querySelector('a.ytp-title-link[href]')?.getAttribute('href');
    if(href)try{
      const u=new URL(href,location.href);
      if(u.hostname!=='www.youtube.com'&&u.hostname!=='m.youtube.com')return '';
      const id=u.pathname.startsWith('/shorts/')?u.pathname.split('/')[2]:u.pathname==='/watch'?u.searchParams.get('v'):'';
      if(/^[A-Za-z0-9_-]{11}$/.test(id||''))return id;
    }catch{}
    return '';
  }
  function visibleArea(node) {
    const r=node.getBoundingClientRect();
    return Math.max(0,Math.min(r.right,window.innerWidth)-Math.max(r.left,0))*
      Math.max(0,Math.min(r.bottom,window.innerHeight)-Math.max(r.top,0));
  }
  function shortPlayer() {
    const id=videoId();
    const reels=[...document.querySelectorAll(reelSelector)];
    const candidates=reels.map(reel=>({reel,v:reel.querySelector('video.html5-main-video, video'),id:reelId(reel)}))
      .filter(c=>c.v && (!c.id||c.id===id));
    // Active or ID-matched renderers take priority; hidden preloaded videos do not.
    const active=candidates.filter(c=>['is-active','active'].some(attr=>c.reel.hasAttribute(attr)&&c.reel.getAttribute(attr)!=='false'));
    const explicitWrongActive=reels.some(r=>reelId(r)&&reelId(r)!==id&&['is-active','active'].some(a=>r.hasAttribute(a)&&r.getAttribute(a)!=='false'));
    const matching=candidates.filter(c=>c.id===id);
    if(explicitWrongActive&&!active.length&&!matching.length)return null;
    const pool=matching.length?matching:active.length?active:candidates;
    const ranked=pool.map(c=>({...c,area:visibleArea(c.v)})).filter(c=>c.area>0).sort((a,b)=>b.area-a.area);
    const selected=ranked[0];
    if(!selected)return null;
    // During SPA scrolling the old short can remain active for a moment.
    // Never reuse its duration or submit its timestamps for the new URL.
    if(awaitingShort && selected.id!==id && selected.v===awaitingShort.player &&
      (selected.v.currentSrc||selected.v.src||'')===awaitingShort.source)return null;
    awaitingShort=null;
    lastShortPlayer=selected.v;lastShortSource=selected.v.currentSrc||selected.v.src||'';
    return selected.v;
  }
  function adPlaying(v=player()) {
    if(isShort()){
      const reel=v?.closest(reelSelector);
      return !!(reel?.querySelector('.ad-showing, .ad-interrupting')||reel?.matches('.ad-showing, .ad-interrupting')||
        v?.closest('.ad-showing, .ad-interrupting'));
    }
    return !!document.querySelector('#movie_player.ad-showing, #movie_player.ad-interrupting');
  }
  function player() {
    if(isShort())return shortPlayer();
    return document.querySelector('#movie_player video.html5-main-video') ||
      document.querySelector('video.html5-main-video') || document.querySelector('video');
  }
  function selectWhole() {
    const v=player();
    if(!v||adPlaying(v)||!Number.isFinite(v.duration)||v.duration<=0||v.duration>7200)return false;
    stopPreview();$('start').value=fmt(0);$('end').value=fmt(v.duration);updateLength();
    return true;
  }
  function parseTime(input) {
    const s = input.trim();
    if (!/^\d+(?::\d{1,2}){0,2}(?:\.\d{1,3})?$/.test(s)) return NaN;
    const parts = s.split(':').map(Number);
    if (parts.slice(1).some(n => n >= 60)) return NaN;
    return parts.reduce((total,n) => total*60+n,0);
  }
  function fmt(seconds) {
    const ms = Math.max(0, Math.round(seconds*1000));
    const h = Math.floor(ms/3600000), m = Math.floor(ms/60000)%60, s = Math.floor(ms/1000)%60;
    return (h ? h+':'+String(m).padStart(2,'0') : String(m))+':'+String(s).padStart(2,'0')+'.'+String(ms%1000).padStart(3,'0');
  }
  function updateLength() {
    const a = parseTime($('start').value), b = parseTime($('end').value);
    $('length').textContent = Number.isFinite(a) && b>a ? '구간 길이 '+(b-a).toFixed(3)+'초' : '구간 길이 —';
  }
  function pair() {
    const key = prompt('로컬 도우미 연결 페이지(127.0.0.1:17943)에 표시된 연결 키를 입력해.', token);
    if (key === null || !key.trim()) return false;
    token = key.trim(); GM_setValue('pairingToken', token);
    status('연결 키 저장됨'); return true;
  }
  function request(method,path,data,timeout=10000) {
    return new Promise((resolve,reject) => GM_xmlhttpRequest({
      method,url:API+path,headers:{'X-Clip-Token':token,'Content-Type':'application/json'},
      data:data ? JSON.stringify(data):undefined,timeout,
      onload:r=>{
        let obj; try{obj=JSON.parse(r.responseText);}catch{reject(new Error('로컬 응답을 읽을 수 없어.'));return;}
        if(r.status>=200&&r.status<300){resolve(obj);return;}
        if(r.status===401){reject(new Error('연결 키가 맞지 않아. 연결 설정에서 다시 입력해.'));return;}
        reject(new Error(obj.error||'HTTP '+r.status));
      },
      onerror:()=>reject(new Error('로컬 도우미에 연결할 수 없어. YT-Clip-Monkey.exe 또는 START.bat를 실행해.')),
      ontimeout:()=>reject(new Error('로컬 도우미 응답 시간 초과.')),
      onabort:()=>reject(new Error('연결 중단'))
    }));
  }
  $('toggle').addEventListener('click',()=>{
    sync();
    const open=$('panel').hidden;
    $('panel').hidden=!open; $('toggle').setAttribute('aria-expanded',String(open));
    if(open && token)refreshFormats();
    if(open && isShort()){if(shortAutoRange&&!$('end').value)selectWhole();}
    else if(open && !adPlaying() && !$('end').value && player() && Number.isFinite(player().duration)){
      const t=player().currentTime;
      $('start').value=fmt(t); $('end').value=fmt(Math.min(t+10,player().duration)); updateLength();
    }
  });
  $('pair').addEventListener('click',()=>{if(pair())refreshFormats();});
  for(const field of ['start','end']){
    $(field).addEventListener('input',()=>{shortAutoRange=false;updateLength();stopPreview();});
    $('mark'+(field==='start'?'Start':'End')).addEventListener('click',()=>{
      sync();
      if(adPlaying()){status('광고가 끝난 후 시간을 지정해.');return;}
      const v=player();
      if(v && Number.isFinite(v.currentTime)) {shortAutoRange=false;$(field).value=fmt(v.currentTime);updateLength();stopPreview();}
      else status('영상의 재생 위치를 확인할 수 없어.');
    });
  }
  // Do not let keyboard shortcuts from the player process timestamp typing.
  for(const field of ['start','end','quality','mode','filename','folder']) for(const event of ['keydown','keypress','keyup'])
    $(field).addEventListener(event,e=>e.stopPropagation());
  $('save').addEventListener('click',async()=>{
    if(active)return;
    sync();
    if(isShort()&&!player()){status('현재 쇼츠가 준비될 때까지 기다려.');return;}
    if(adPlaying()){status('광고가 끝난 후 다운로드해.');return;}
    const video=videoId(), start=parseTime($('start').value), end=parseTime($('end').value), v=player();
    if(!video || !Number.isFinite(start) || !Number.isFinite(end) || start<0 || end<=start || end-start>7200){
      status('시작/종료 시간을 확인해. 최대 구간 길이는 2시간이야.');return;
    }
    if(v && v.duration===Infinity){status('진행 중인 라이브 방송은 지원하지 않아.');return;}
    if(v && Number.isFinite(v.duration) && end>v.duration+0.001){status('종료점이 영상 길이를 넘었어.');return;}
    if(!token && !pair())return;
    active=true;$('save').disabled=true;$('openFolder').hidden=true;completedJob='';status('도우미 연결 중...');
    stopPreview();
    jobStarted=Date.now();showJob('다운로드 준비','도우미 연결 중…');
    try{
      if(!await health())throw new Error('로컬 도우미에 연결해.');
      if(video!==videoId()||(isShort()&&v!==player()))throw new Error('영상이 바뀌었어. 구간을 다시 지정해.');
      const quality=$('quality').value;
      if(!quality)throw new Error('지원하는 화질을 선택해.');
      const filename=$('filename').value.trim()||((title||document.title.replace(/ - YouTube$/,'' )||video)+' '+fmt(start).replaceAll(':','-')+'–'+fmt(end).replaceAll(':','-')).slice(0,160);
      const whole=!!v&&Number.isFinite(v.duration)&&start===0&&Math.abs(end-v.duration)<=0.001;
      const payload={video,start,end,quality,name:filename};
      if(modeSupported)Object.assign(payload,{mode,whole});
      const {id}=await request('POST','/clip',payload);
      activeJob=id;$('cancel').hidden=false;$('cancel').disabled=false;showJob('작업 시작','다운로드 준비 중…');
      let retries=0;
      while(true){
        let job;
        try {
          job=await request('GET','/job?id='+encodeURIComponent(id));
          retries=0;
        } catch(e) {
          if(++retries>3)throw new Error('상태를 확인할 수 없어. 도우미 창 및 저장 폴더를 확인해. '+e.message);
          status('연결 재시도 중…');showJob('연결 재시도 중…','작업은 도우미에서 계속될 수 있어.');
          await new Promise(r=>setTimeout(r,1500));
          continue;
        }
        if(job.state==='done'){completedJob=id;$('openFolder').hidden=false;const detail=(job.height?job.height+'p · ':'')+job.filename+(job.method==='copy'?' · 무손실 MP4':'');status('저장 완료 · '+detail);showJob('저장 완료',detail,100,'done');break;}
        if(job.state==='cancelled'){status('다운로드 취소됨');showJob('다운로드 취소됨','',null,'cancelled');break;}
        if(job.state==='error'){status('실패 · '+job.message);showJob('다운로드 실패',job.message||'알 수 없는 오류',null,'error');break;}
        const phase=job.state==='queued'?'작업 대기':(job.phase||'처리 중');
        // Progress is per phase, not whole-job progress. yt-dlp/FFmpeg may not report it.
        const progress=Number.isFinite(job.progress)?job.progress:null;
        const message=String(job.message||'');
        const speed=message.match(/\bat\s+(\S+\/s)/i)?.[1];
        const eta=message.match(/\bETA\s+([\d:]+)/i)?.[1];
        const detail=phase==='MP4 무손실 포장'?'재인코딩 없이 MP4 정리 중':
          phase.includes('변환')?'영상 변환 중 · 현재 단계 기준':
          [speed?'속도 '+speed:'',eta?'단계 예상 시간 '+eta:''].filter(Boolean).join(' · ')||
          (progress===null?'진행률 미제공 · 처리 중':'현재 다운로드 단계 기준');
        showJob(phase,detail,progress);
        status(phase+' · '+message);
        await new Promise(r=>setTimeout(r,1200));
      }
    }catch(e){status('상태 · '+e.message);showJob(activeJob?'상태 확인 중단':'다운로드 실패',e.message,null,activeJob?'unknown':'error');}
    finally{active=false;activeJob='';$('save').disabled=false;$('cancel').hidden=true;}
  });
  function sync(){
    const id=videoId(), visible=!!id||!$('jobCard').hidden;root.hidden=!visible;
    root.style.display=visible?'':'none';
    $('toggle').hidden=!id;if(!id)$('panel').hidden=true;
    if(id!==previousVideo){
      const shorts=isShort();
      stopPreview(false);
      awaitingShort=shorts&&lastShortPlayer?{player:lastShortPlayer,source:lastShortSource}:null;
      if(!shorts){lastShortPlayer=null;lastShortSource='';awaitingShort=null;}
      previousVideo=id;formatSeq++;heights=null;title='';$('filename').value='';$('refresh').disabled=false;
      $('start').value='0:00.000';$('end').value='';shortAutoRange=shorts;updateLength();renderQualities();
      $('toggle').textContent=shorts?'✂ 쇼츠 저장':'✂ 구간 저장';
      if(id&&!$('panel').hidden&&token)refreshFormats();
      if(!active)status(shorts?'쇼츠 전체 또는 원하는 구간을 저장해.':'시작점과 종료점을 지정해.');
    }
    if(isShort()&&id){
      // Track the active short even before the clip panel is opened.
      const v=player();
      if(shortAutoRange&&v&&!previewState&&Number.isFinite(v.duration)&&v.duration>0&&$('end').value!==fmt(v.duration))selectWhole();
      if(!active)$('save').disabled=!v||!Number.isFinite(v.duration)||v.duration<=0;
    }else if(!active)$('save').disabled=false;
    if(!root.isConnected && document.body)document.body.append(root);
  }
  document.addEventListener('keydown',e=>{
    if($('panel').hidden||!e.altKey||!e.shiftKey||e.ctrlKey||e.metaKey||e.repeat||/INPUT|TEXTAREA|SELECT/.test(e.target?.tagName||'')||e.target?.isContentEditable)return;
    const button={KeyS:'markStart',KeyE:'markEnd',KeyP:'preview',KeyD:'save'}[e.code];
    if(button){e.preventDefault();e.stopPropagation();$(button).click();}
  },true);
  sync();
  document.addEventListener('yt-navigate-finish',sync);
  setInterval(sync,350);
})();
