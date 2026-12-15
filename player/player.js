(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const data = window.EPISODES;
  if (!Array.isArray(data) || !data.length) {
    $('intro').textContent='The episode list could not load. Please refresh this page or use the RSS links.';
    $('count').textContent='Index unavailable';
    return;
  }
  const audio = $('audio'), rows=$('rows'), article=$('transcript');
  const search=$('search'), year=$('year'), shortcuts=$('shortcuts');
  const compact=window.matchMedia('(max-width:825px)');
  const reduce=window.matchMedia('(prefers-reduced-motion:reduce)');
  const byId = new Map(data.map((e,i)=>[Number(e.id),i]));
  const years = Array.from(new Set(data.map(e=>e.date.slice(0,4))));
  const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
  let revision=0, index=-1, visible=[], phrase='', cues=[], active=-1, pending;
  const number=id=>String(id).padStart(3,'0');
  const pad=n=>String(n).padStart(2,'0');
  const fold=t=>String(t||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();
  function duration(sec) {
    sec=Math.max(0,Math.floor(Number(sec)||0));
    const hours=Math.floor(sec/3600), minutes=Math.floor(sec/60)%60;
    return (hours?hours+':':'')+pad(minutes)+':'+pad(sec%60);
  }
  function date(e) {
    const [y,m,d]=e.date.split('-');
    return months[Number(m)-1]+' '+Number(d)+', '+y;
  }
  function url(path) {
    // Punctuation in local titles must not change the URL fragment or query.
    return path.split('/').map(encodeURIComponent).join('/');
  }
  function el(tag,text,cls) {
    const n=document.createElement(tag);
    if (text!=null) n.textContent=text;
    if (cls) n.className=cls;
    return n;
  }
  function note(id,text) {
    $(id).textContent=text||'';
    $(id).hidden=!text;
  }
  function link(id,path) {
    $(id).hidden=!path;
    if (path) {
      $(id).href=url(path);
      if (id==='source') $(id).download=path.split('/').at(-1);
    }
    else $(id).removeAttribute('href');
  }
  $('range').textContent=years[0]===years.at(-1)?years[0]:years[0]+'–'+years.at(-1);
  for (const y of years) year.add(new Option(y,y));
  // Decorative linework on the player jacket.
  for (let n=0;n<43;n++) {
    const p=document.createElementNS('http://www.w3.org/2000/svg','path');
    p.setAttribute('d','M'+(5+n*4.9)+' -18 C '+(30+n*4.8)+' '+(236-n*5)+' '+(138+n*2.7)+' '+(-63+n*5.25)+' 334 '+(122-n*.9));
    $('grooves').append(p);
  }
  const labels=data.map(e=>fold([e.title, e.date, date(e), number(e.id)].join(' ')));
  const contents=[];
  function row(i) {
    const e=data[i], b=el('button',null,'row');
    b.type='button';
    b.dataset.i=i;
    b.id='row-'+i;
    b.title=e.title+' · '+e.date;
    if(i===index) b.setAttribute('aria-current','true');
    const t=el('time',date(e));
    t.dateTime=e.date.replace(' ','T');
    b.append(el('small',number(e.id)),el('b',e.title),el('small',e.audio?duration(e.seconds):'No audio','dur'),t);
    return b;
  }
  function filter() {
    clearTimeout(pending);
    const query=fold(search.value), num=/^#(\d+)$/.exec(query);
    phrase=num?'':query;
    const list=document.createDocumentFragment();
    visible=[];
    for (let i=0;i<data.length;i++) {
      const e=data[i];
      if (year.value && !e.date.startsWith(year.value)) continue;
      if (num) {
        if (+num[1]!==+e.id) continue;
      } else if(query&&!labels[i].includes(query)) {
        if (contents[i]==null) contents[i]=fold(e.text || (e.cues||[]).map(c=>c[2]).join(' '));
        if (!contents[i].includes(query)) continue;
      }
      visible.push(i);
      list.append(row(i));
    }
    rows.replaceChildren(list);
    rows.scrollTop=0;
    const n=visible.length;
    const size=n.toLocaleString('en-US');
    const total=data.length.toLocaleString('en-US');
    $('count').textContent=(n===data.length?size:size+' of '+total)+(n===1&&data.length===1?' memo':' memos');
    $('empty').hidden=!!n;
    $('first').disabled=$('last').disabled=!n;
  }
  function reset() { search.value=''; year.value=''; filter(); }
  function locate(force=false) {
    const current=$('row-'+index);
    if(current) current.scrollIntoView({block:force?'center':'nearest',inline:'nearest'});
  }
  function browse(on) {
    on=on&&compact.matches;
    document.body.classList.toggle('browsing',on);
    document.querySelector('main').inert=on;
    document.querySelector('header').inert=on;
    $('browse').setAttribute('aria-expanded',String(on));
    if(on) {locate(true); $('return').focus({preventScroll:true});}
    else if(compact.matches) $('browse').focus({preventScroll:true});
  }
  function words(box,text) {
    // Render all recordings as text, including titles and transcripts containing markup.
    const needle=search.value.trim();
    const where=phrase&&needle?text.toLowerCase().indexOf(needle.toLowerCase()):-1;
    if (where<0) {box.textContent=text;return;}
    box.append(text.slice(0,where),el('mark',text.slice(where,where+needle.length)),text.slice(where+needle.length));
  }
  function scrollCue(line,force=false) {
    if (!line||!article.clientHeight) return;
    const box=article.getBoundingClientRect(), bounds=line.getBoundingClientRect();
    if(force||bounds.top<box.top||bounds.bottom>box.bottom) {
      const gap=Math.min(box.height*.24,Math.max(0,(box.height-bounds.height)*.5));
      article.scrollTo({top:article.scrollTop+bounds.top-box.top-gap,behavior:reduce.matches||force?'auto':'smooth'});
    }
  }
  function sync(force=false) {
    if (!cues.length) return;
    let lo=0, hi=cues.length;
    const t=audio.currentTime;
    while(lo<hi) {
      const mid=(lo+hi)>>1;
      if(cues[mid][0]<=t) lo=mid+1;
      else hi=mid;
    }
    const found=lo>0&&t<cues[lo-1][1]?lo-1:-1;
    if(found===active&&!force) return;
    if(active>=0) article.children[active]?.classList.remove('active');
    active=found;
    if(active>=0) {
      const line=article.children[active];
      line.classList.add('active');
      if($('follow').checked&&(!audio.paused||force)) scrollCue(line,force);
    }
  }
  function transcript(e) {
    active=-1; cues=e.cues||[];
    $('followLabel').hidden=!e.audio||!cues.length;
    const box=document.createDocumentFragment();
    if (cues.length) {
      for(const [start,end,text] of cues) {
        const line=el(e.audio?'button':'p',null,'cue');
        if (e.audio) {
          line.type='button';
          line.dataset.start=String(start);
          line.title='Play from '+duration(start);
        }
        const body=el('span');
        words(body,String(text));
        line.append(el('time',duration(start)),body);
        box.append(line);
      }
    } else if(e.text) {
      const p=el('p',null,'plain'); words(p,e.text); box.append(p);
    } else {
      box.append(el('p',e.audio?'No speech transcript is available for this recording.':'No transcript is available for this entry.','noText'));
    }
    article.replaceChildren(box);
    article.scrollTop=0;
    if(e.audio) sync();
    if(phrase) {
      const hit=article.querySelector('mark');
      if(hit&&audio.paused) scrollCue(hit,true);
    }
    $('transTitle').textContent=e.excerpt?'Transcript excerpt':'Transcript';
    $('hint').textContent=(e.audio&&cues.length?'Select a line to play it. ':'')+'Transcripts may omit or mishear words.';
  }
  function adjacent(dir) {
    for (let k=index+dir;k>=0&&k<data.length;k+=dir) if(data[k].audio) return k;
    return -1;
  }
  function play() {
    if(!data[index]?.audio) return;
    const selected=revision;
    audio.play().then(()=>{if(revision===selected)note('audioError','');}).catch(err=>{
      if(revision===selected&&err.name!=='AbortError') note('audioError',err.name==='NotAllowedError'?'Press Play to continue.':'Playback did not start. Try opening the audio file directly.');
    });
  }
  function load(i,continuePlaying=false,writeHash=true) {
    if(i==null||i<0||i>=data.length) return;
    if(i===index) {if(continuePlaying) play(); return;}
    audio.pause();
    const rate=audio.playbackRate;
    $('row-'+index)?.removeAttribute('aria-current');
    index=i;
    revision++;
    const e=data[i];
    $('row-'+i)?.setAttribute('aria-current','true');
    $('title').textContent=e.title;
    $('title').classList.toggle('long',String(e.title).length>50);
    $('title').scrollTop=0;
    $('number').textContent='Memo '+number(e.id);
    $('date').textContent=date(e);
    $('date').dateTime=e.date.replace(' ','T');
    document.title=number(e.id)+' · '+e.title+' · Edgar’s Life';
    $('prev').disabled=adjacent(-1)<0;
    $('next').disabled=adjacent(1)<0;
    $('unavailable').hidden=!!e.audio;
    audio.hidden=!e.audio;
    const fileName='vm'+number(e.id);
    link('source',e.audio);
    $('source').title='Download this recording';
    if(e.lossless) {
      $('source').href='https://raw.githubusercontent.com/de0la0cruz/edgars-life-feed/original-audio/'+fileName+'.m4a';
      $('source').title='Download original Apple Lossless audio';
    }
    if(e.listen) $('source').title='Download original Apple Lossless audio';
    $('source').lastChild.textContent=(e.lossless||e.listen)?'Lossless audio':'Audio';
    link('wordsFile','player/text/'+fileName+'.txt');
    $('wordsFile').download='Voice Memo '+number(e.id)+' - '+e.date+'.txt';
    for(const network of ['spotify','youtube']) {
      const a=$(network);
      a.hidden=!e[network];
      if(e[network]) a.href=e[network];
      else a.removeAttribute('href');
    }
    note('audioError','');
    if (e.audio) audio.src=url(e.listen||e.audio);
    else audio.removeAttribute('src');
    audio.load();
    audio.playbackRate=rate;
    transcript(e);
    locate();
    if (writeHash&&location.hash!=='#'+e.id) {
      try {history.replaceState(null,'','#'+e.id);}
      catch {location.hash=String(e.id);}
    }
    if(continuePlaying&&e.audio) play();
  }
  function choose(i) {
    const playing=!audio.paused;
    if(compact.matches) browse(false);
    if(i===index) {transcript(data[i]);locate();return;}
    load(i,playing);
  }
  function move(dir,playNext=!audio.paused) {
    const target=adjacent(dir);
    if(target!==-1) load(target,playNext);
  }
  search.addEventListener('input',()=>{clearTimeout(pending);pending=setTimeout(filter,190);});
  search.addEventListener('keydown',ev=>{
    if(ev.key==='Enter') {filter();if(visible.length) choose(visible[0]);}
  });
  year.addEventListener('change',filter);
  rows.addEventListener('click',ev=>{const b=ev.target.closest('.row');if(b) choose(+b.dataset.i);});
  $('browse').onclick=()=>browse(true);
  $('return').onclick=()=>browse(false);
  compact.addEventListener('change',()=>browse(false));
  $('first').onclick=()=>{if(visible.length) choose(visible[0]);};
  $('last').onclick=()=>{if(visible.length) choose(visible.at(-1));};
  $('loc').onclick=()=>{if(!$('row-'+index)) reset();locate(true);};
  $('reset').onclick=reset;
  $('prev').onclick=()=>move(-1);
  $('next').onclick=()=>move(1);
  $('follow').onchange=()=>sync(true);
  $('help').onclick=()=>shortcuts.showModal();
  $('dismiss').onclick=()=>shortcuts.close();
  article.addEventListener('click',ev=>{
    const b=ev.target.closest('button.cue');
    if(!b||!window.getSelection()?.isCollapsed) return;
    audio.currentTime=+b.dataset.start;
    sync(true); play();
  });
  audio.addEventListener('timeupdate',()=>sync());
  audio.addEventListener('seeked',()=>sync(true));
  audio.addEventListener('playing',()=>{note('audioError','');sync(true);});
  audio.addEventListener('ended',()=>{if($('auto').checked) move(1,true);});
  audio.addEventListener('error',()=>{if(data[index]?.audio&&audio.error) note('audioError','Unable to play the audio here. Check the episode file or open it in a different player.');});
  window.addEventListener('hashchange',()=>{const i=byId.get(Number(location.hash.slice(1)));if(i!==undefined) load(i,false,false);});
  window.addEventListener('keydown',ev=>{
    if(shortcuts.open||ev.metaKey||ev.ctrlKey||ev.altKey||ev.isComposing) return;
    if(ev.key==='Escape'&&document.body.classList.contains('browsing')) {browse(false);return;}
    if(ev.target.matches('input,textarea,select,audio,[contenteditable]')) return;
    switch(ev.key){
      case '/': if(compact.matches) browse(true); search.focus();search.select();break;
      case '?': shortcuts.showModal();break;
      case ' ': if(ev.target.closest('button,a')) return; if(audio.paused) play();else audio.pause(); break;
      case '[': move(-1);break;
      case ']': move(1);break;
      case 'ArrowLeft': case 'ArrowRight':
        if(!Number.isFinite(audio.duration)) return;
        audio.currentTime=Math.max(0,Math.min(audio.duration,audio.currentTime+(ev.key==='ArrowRight'?10:-10)));break;
      default: return;
    }
    ev.preventDefault();
  });
  filter();
  $('intro').hidden=true;
  $('player').hidden=false;
  load(byId.get(Number(location.hash.slice(1)))??0,false,false);
})();
