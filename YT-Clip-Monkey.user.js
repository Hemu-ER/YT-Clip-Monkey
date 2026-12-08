// ==UserScript==
// @name         YT Clip Monkey
// @namespace    local.yt-clip-monkey
// @version      1.2.0
// @description  Save a selected YouTube clip using a local helper. Requires YT Clip Monkey Helper.
// @description:ko 유튜브에서 시작점과 종료점을 지정해 로컬 도우미로 MP4를 저장합니다.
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
  const root = document.createElement('div');
  root.id = 'yt-clip-monkey-root';
  const shadow = root.attachShadow({mode:'closed'});
  shadow.innerHTML = `
    <style>
      :host{all:initial;position:fixed;right:18px;bottom:20px;z-index:2147483640;font:14px system-ui,sans-serif;color:#eee}
      *{box-sizing:border-box}button,input,select{font:inherit}
      button{cursor:pointer;color:#f4f4f4;background:#333;border:1px solid #555;border-radius:7px;padding:8px 10px}
      button:hover{background:#494949}button:disabled{opacity:.45;cursor:not-allowed}
      #toggle{display:block;margin-left:auto;background:#e6e6e6;color:#171717;font-weight:700;border:0;box-shadow:0 3px 18px #0005}
      #panel{width:min(340px,calc(100vw - 36px));background:#191919;border:1px solid #444;border-radius:12px;padding:14px;margin-bottom:8px;box-shadow:0 6px 24px #0008}
      [hidden]{display:none!important}h3{margin:0 0 12px;font-size:16px;display:flex;align-items:center;justify-content:space-between}
      label{display:block;font-size:12px;color:#bdbdbd;margin:10px 0 5px}
      input,select{background:#292929;border:1px solid #555;color:#fff;border-radius:7px;padding:8px;width:100%;min-width:0}
      .row{display:flex;gap:6px;align-items:center}.row input{flex:1}.row button{white-space:nowrap}
      #save{width:100%;margin-top:12px;background:#dc2626;border:0;font-weight:700}
      #status{font-size:12px;line-height:1.5;color:#d2d2d2;overflow-wrap:anywhere;margin-top:10px;min-height:18px}
      #length{color:#aaa;font-size:12px;margin-top:7px}
      .link{color:#aaa;background:none;border:0;font-size:12px;padding:4px}
      a{color:#ddd}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid #9bd}
    </style>
    <section id="panel" hidden aria-label="구간 저장">
      <h3>구간 저장 <button id="pair" class="link" type="button">연결 설정</button></h3>
      <label for="start">시작 시간</label>
      <div class="row"><input id="start" placeholder="0:00.000" value="0:00.000"><button id="markStart" type="button">현재 위치</button></div>
      <label for="end">종료 시간</label>
      <div class="row"><input id="end" placeholder="0:10.000"><button id="markEnd" type="button">현재 위치</button></div>
      <div id="length">구간 길이 —</div>
      <label for="quality">최대 해상도 · MP4</label>
      <select id="quality"><option value="1080">1080p</option><option value="720">720p</option><option value="480">480p</option></select>
      <button id="save" type="button">구간 다운로드</button>
      <div id="status" role="status" aria-live="polite">시작점과 종료점을 지정해.</div>
      <a id="setup" href="${API}/" target="_blank" rel="noopener noreferrer" style="font-size:12px">로컬 도우미 연결 페이지</a>
    </section>
    <button id="toggle" type="button" aria-expanded="false">✂ 구간 저장</button>`;
  const $ = id => shadow.getElementById(id);
  const status = msg => { $('status').textContent = msg; };
  let token = GM_getValue('pairingToken', '');
  let active = false, previousVideo = '';
  function videoId() {
    const url = new URL(location.href);
    const id = url.pathname === '/watch' ? url.searchParams.get('v') :
      url.pathname.startsWith('/shorts/') ? url.pathname.split('/')[2] : '';
    return /^[A-Za-z0-9_-]{11}$/.test(id || '') ? id : '';
  }
  function adPlaying() {
    return !!document.querySelector('#movie_player.ad-showing, #movie_player.ad-interrupting');
  }
  function player() {
    return document.querySelector('#movie_player video.html5-main-video') ||
      document.querySelector('video.html5-main-video') || document.querySelector('video');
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
  function request(method,path,data) {
    return new Promise((resolve,reject) => GM_xmlhttpRequest({
      method,url:API+path,headers:{'X-Clip-Token':token,'Content-Type':'application/json'},
      data:data ? JSON.stringify(data):undefined,timeout:10000,
      onload:r=>{
        let obj; try{obj=JSON.parse(r.responseText);}catch{reject(new Error('로컬 응답을 읽을 수 없어.'));return;}
        if(r.status>=200&&r.status<300){resolve(obj);return;}
        if(r.status===401){reject(new Error('연결 키가 맞지 않아. 연결 설정에서 다시 입력해.'));return;}
        reject(new Error(obj.error||'HTTP '+r.status));
      },
      onerror:()=>reject(new Error('로컬 도우미에 연결할 수 없어. START.bat를 실행해.')),
      ontimeout:()=>reject(new Error('로컬 도우미 응답 시간 초과.')),
      onabort:()=>reject(new Error('연결 중단'))
    }));
  }
  $('toggle').addEventListener('click',()=>{
    const open=$('panel').hidden;
    $('panel').hidden=!open; $('toggle').setAttribute('aria-expanded',String(open));
    if(open && !adPlaying() && !$('end').value && player() && Number.isFinite(player().duration)){
      const t=player().currentTime;
      $('start').value=fmt(t); $('end').value=fmt(Math.min(t+10,player().duration)); updateLength();
    }
  });
  $('pair').addEventListener('click',pair);
  for(const field of ['start','end']){
    $(field).addEventListener('input',updateLength);
    $('mark'+(field==='start'?'Start':'End')).addEventListener('click',()=>{
      if(adPlaying()){status('광고가 끝난 후 시간을 지정해.');return;}
      const v=player();
      if(v && Number.isFinite(v.currentTime)) {$(field).value=fmt(v.currentTime);updateLength();}
      else status('영상의 재생 위치를 확인할 수 없어.');
    });
  }
  // Do not let keyboard shortcuts from the player process timestamp typing.
  for(const field of ['start','end','quality']) for(const event of ['keydown','keypress','keyup'])
    $(field).addEventListener(event,e=>e.stopPropagation());
  $('save').addEventListener('click',async()=>{
    if(active)return;
    if(adPlaying()){status('광고가 끝난 후 다운로드해.');return;}
    const video=videoId(), start=parseTime($('start').value), end=parseTime($('end').value), v=player();
    if(!video || !Number.isFinite(start) || !Number.isFinite(end) || start<0 || end<=start || end-start>7200){
      status('시작/종료 시간을 확인해. 최대 구간 길이는 2시간이야.');return;
    }
    if(v && v.duration===Infinity){status('진행 중인 라이브 방송은 지원하지 않아.');return;}
    if(v && Number.isFinite(v.duration) && end>v.duration+0.001){status('종료점이 영상 길이를 넘었어.');return;}
    if(!token && !pair())return;
    active=true;$('save').disabled=true;status('도우미 연결 중...');
    try{
      const {id}=await request('POST','/clip',{video,start,end,quality:$('quality').value});
      let retries=0;
      while(true){
        let job;
        try {
          job=await request('GET','/job?id='+encodeURIComponent(id));
          retries=0;
        } catch(e) {
          if(++retries>3)throw new Error('상태를 확인할 수 없어. 도우미 창 및 Clips 폴더를 확인해. '+e.message);
          status('연결 재시도 중…');
          await new Promise(r=>setTimeout(r,1500));
          continue;
        }
        if(job.state==='done'){status('저장 완료 · '+job.filename);break;}
        if(job.state==='error'){throw new Error(job.message);}
        status('처리 중 · '+job.message);
        await new Promise(r=>setTimeout(r,1200));
      }
    }catch(e){status('실패 · '+e.message);}
    finally{active=false;$('save').disabled=false;}
  });
  function sync(){
    const id=videoId();root.hidden=!id;
    root.style.display=id?'':'none';
    if(id!==previousVideo){previousVideo=id;$('start').value='0:00.000';$('end').value='';updateLength();if(!active)status('시작점과 종료점을 지정해.');}
    if(!root.isConnected && document.body)document.body.append(root);
  }
  sync();
  document.addEventListener('yt-navigate-finish',sync);
  setInterval(sync,1200);
})();
