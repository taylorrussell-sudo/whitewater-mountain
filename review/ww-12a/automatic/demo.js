// Isolated, offline fixture playback. There is no provider or HA transport here.
const automatic = (() => {
  const mode = new URLSearchParams(location.search).get('auto');
  const labels = {day:'Day',night:'Night',rain:'Thaw',future:'Next',ordinary:'Days',unclear:'Mixed',
    corrected:'Edit v2',updated:'Update',expiry:'Expiry',failed:'Offline',checking:'Wait',blocked:'Stop'};
  if (!Object.hasOwn(labels,mode)) return null;
  const scene = ({night:'remaining',rain:'thaw',future:'light',unclear:'light'})[mode] || 'final';
  const days = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  const hour = 3600000, day = hour*24;
  const local = time => new Date(time-7*hour); // all fixtures after March 2026
  const stamp = time => days[local(time).getUTCDay()].slice(0,3)+' '+local(time).toISOString().slice(11,16);
  const fallback = {index:0,cue:'Read in order'};

  // Navigation within the entire normalized field, never a summary or a time assigned to snow.
  function position(report, now) {
    const issue = Date.parse(report.issued_at);
    if (report.timezone!=='America/Vancouver' || !(issue<=now && now<Date.parse(report.valid_until))
        || issue<Date.parse('2026-03-09T00:00Z') || now-issue>2*day) return fallback;
    const lines = report.weather.split('\n');
    if (lines.length<2 || lines.length>8) return fallback;
    const midnight = Math.floor((issue-7*hour)/day)*day+7*hour;
    const weekday = local(issue).getUTCDay();
    // Literal calendar navigation only. Never assign an hour to 'night'.
    const headings = lines.map(line=>/^([A-Z][a-z]+)( night)? — .+$/.exec(line));
    if (headings.every(m=>m && days.includes(m[1]))) {
      const order=headings.map(m=>2*((days.indexOf(m[1])-weekday+7)%7)+Number(!!m[2]));
      const name=days[local(now).getUTCDay()];
      const index=headings.findIndex(m=>m[1]===name && !m[2]);
      if (index<0 || order[0]>1 || order.some((n,i)=>i && n!==order[i-1]+1)) return fallback;
      return {index,cue:name+' section',boundary:midnight+(Math.floor((now-midnight)/day)+1)*day};
    }
    const slots = [];
    for (const line of lines) {
      const m = /^([A-Z][a-z]+) ([01]\d|2[0-3]):([0-5]\d)–(?:([A-Z][a-z]+) )?([01]\d|2[0-3]):([0-5]\d) PT — (.+)$/.exec(line);
      if (!m || !days.includes(m[1]) || (m[4] && !days.includes(m[4]))) return fallback;
      const i = (days.indexOf(m[1])-weekday+7)%7;
      const j = m[4] ? (days.indexOf(m[4])-weekday+7)%7 : i;
      const start = midnight+i*day+Number(m[2])*hour+Number(m[3])*60000;
      const end = midnight+j*day+Number(m[5])*hour+Number(m[6])*60000;
      if (i>3 || j>3 || start>=end || end-start>day || start<slots.at(-1)?.end) return fallback;
      slots.push({start,end});
    }
    if (slots[0].start>=midnight+day) return fallback;
    const index = slots.findIndex(s=>s.end>now);
    if (index<0 || slots[index].start>=Date.parse(report.valid_until)) return fallback;
    const slot=slots[index];
    return {index,cue:slot.start<=now?'Current period':'Next period',
      boundary:slot.start<=now?slot.end:slot.start};
  }

  const messages = {
    checking:['Checking regional weather','The discussion will appear automatically.'],
    expired:['Guidance expired','Waiting for an eligible update. Use the official forecast.'],
    superseded:['Edition superseded','Check the official forecast for the latest discussion.'],
    malformed:['Invalid bulletin','Check the official forecast for regional weather.'],
    unavailable:['Weather unavailable','Check the official forecast while access is unavailable.'],
    missing:['No weather discussion','Check the official forecast for regional weather.'],
    blocked:['Access stopped','Use the official forecast. Automatic checks have stopped.'],
    disabled:['Private display off','Use the official forecast.'],
    invalid:['Edition could not be verified','Check the official forecast.']
  };
  let active, generation=0, timer, expiry, turn, current, latest, inDetail=false;
  let deadline, reads=0, start, attempts=0;
  const time = ()=>Date.now();

  function render(status, report=null, now=0) {
    clearTimeout(turn);
    const rendered=time();
    const old=current;
    current=report;
    const ok = Boolean(report);
    const error = messages[status] || messages.unavailable;
    const card=$('expert');
    const previousFocus = card.contains(document.activeElement);
    card.innerHTML=title('Avalanche Canada','wind',ok?'Discussion →':'Official →',ok?'weather':'official')+
      '<div class="subtitle"></div>'+
      (ok?'<div id="copy" role="region" tabindex="0" aria-label="Regional weather, scroll for all periods"></div>':
        '<div class="problem"><b class="warn"></b><p></p></div>')+
      '<div class="meta"><span></span></div>';
    const subtitle=card.querySelector('.subtitle');
    const foot=card.querySelector('.meta span');
    if (ok) {
      const pos=position(report,now);
      subtitle.textContent='Regional · '+report.title+' · '+pos.cue+' ↕';
      foot.textContent='Issued '+stamp(Date.parse(report.issued_at))+' · Until '+stamp(Date.parse(report.valid_until))+' · v'+report.version;
      const box=$('copy');
      const lines=report.weather.split('\n');
      box.style.whiteSpace='normal';
      // The entire discussion stays in source order, including paragraphs above the anchor.
      for (const [i,line] of lines.entries()) {
        if (i) box.append('\n');
        const p=document.createElement('span');
        p.style.display='block';
        p.style.whiteSpace='pre-line';
        p.style.overflowWrap='anywhere';
        p.textContent=line;
        box.append(p);
      }
      const focus = box.children[pos.index];
      // Keep the next period out of the first frame, including on the small phone.
      const align = () => {
        for (const p of box.children) p.style.minHeight=box.clientHeight+'px';
        box.scrollTop+=focus.getBoundingClientRect().top-box.getBoundingClientRect().top;
      };
      align();
      if (focus.scrollHeight>box.clientHeight+1)
        subtitle.textContent='Regional · '+report.title+' · Read in full ↕';
      if (pos!==fallback) box.addEventListener('scroll',()=>{
        if (Math.abs(focus.getBoundingClientRect().top-box.getBoundingClientRect().top)>2)
          subtitle.textContent='Regional · '+report.title+' · Discussion ↕';
      });
      box.dataset.anchor=pos.index;
      if (pos.boundary && pos.boundary<Date.parse(report.valid_until)) {
        turn=setTimeout(()=>{
          if (current!==report) return;
          const at=now+time()-rendered;
          if (at>=deadline) render('expired');
          else render(status,report,at);
        }, pos.boundary-now);
      }
    } else {
      subtitle.textContent='Regional weather';
      card.querySelector('.problem b').textContent=error[0];
      card.querySelector('.problem p').textContent=error[1];
      foot.textContent='Avalanche Canada · Official forecast available separately';
    }
    if (previousFocus) card.querySelector('button').focus({preventScroll:true});
    if (inDetail && dialog.open && (old!==report || !ok)) discussion();
  }

  function discussion() {
    inDetail=true;
    $('dialogTitle').textContent='Avalanche Canada · Regional bulletin';
    const content=$('content');
    content.replaceChildren();
    function paragraph(text) {
      const p=document.createElement('p');
      p.textContent=text;
      content.append(p);
    }
    if (current) {
      paragraph(current.title+' · '+$('expert').querySelector('.meta').textContent+' · Nelson time');
      paragraph(current.weather);
    } else paragraph($('expert').querySelector('.problem').innerText);
    paragraph('Synthetic discussion · Regional weather only. Check official backcountry guidance and Whitewater operations separately.');
    const button=document.createElement('button');
    button.dataset.open='official';
    button.textContent='Official forecast →';
    content.append(button);
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop=0;
    $('close').focus();
  }

  function stop() {
    active=false;
    generation++;
    clearTimeout(timer);
    clearTimeout(expiry);
    clearTimeout(turn);
    current=null; latest=null;
    $('expert').replaceChildren();
    if (inDetail) {
      $('content').replaceChildren();
      dialog.close();
      inDetail=false;
    }
  }

  // Offline sample adapter. The browser harness can supply the real service's synthetic replies.
  function sample() {
    if (window.reviewRead) return window.reviewRead();
    if (mode==='failed') return {status:'unavailable'};
    if (mode==='blocked') return {status:'blocked'};
    if (mode==='checking' || reads===1) return {status:'checking',checking:true};
    const r=examples[mode];
    const elapsed=time()-start;
    const as_of=new Date(Date.parse(r.as_of)+elapsed).toISOString();
    if (Date.parse(as_of)>=Date.parse(r.cache_until)) return {status:'expired'};
    return {...r,as_of};
  }

  async function read(token) {
    const sent=time();
    let r;
    reads++;
    try { r=await sample(); } catch { r={status:'unavailable'}; }
    if (!active || token!==generation) return;
    clearTimeout(expiry);
    const now=Date.parse(r?.as_of), end=Date.parse(r?.cache_until), due=Date.parse(r?.next_check_at);
    const remaining=end-now-(time()-sent);
    const a=r?.data;
    if (r?.checking) render('checking');
    else if (a) {
      const issue=Date.parse(a.issued_at), until=Date.parse(a.valid_until);
      const valid=r.status==='available' && issue<=now && end<=until && end-now<=7230000 &&
        Number.isSafeInteger(a.version) && a.version>0 && typeof a.title==='string' && a.title.trim() &&
        /^https:\/\/avalanche\.ca\/(en\/)?forecasts\/[a-zA-Z0-9_-]+$/.test(a.url) &&
        (!latest || issue>latest.issue || (issue===latest.issue && a.url===latest.url && a.version>=latest.version));
      if (!valid || !(remaining>0)) render(valid?'expired':'invalid');
      else {
        deadline=end;
        latest={issue,url:a.url,version:a.version};
        if (typeof a.weather==='string' && a.weather.trim()) render('available',a,now+time()-sent);
        else render('missing');
        expiry=setTimeout(()=>{ latest=null; render('expired'); },remaining);
      }
    } else render(r?.status);
    if (['blocked','disabled'].includes(r?.status)) return;
    let delay;
    if (r?.checking) {
      delay=[700,700,700,700,700,700,1500,3000,6000,15000][attempts++];
      if (!delay) {
        render('unavailable');
        attempts=0;
        delay=60000;
      }
    }
    else {
      attempts=0;
      if (!Number.isFinite(due-now)) {
        if (window.reviewRead) timer=setTimeout(()=>read(token),60000);
        return;
      }
      const validUntil=Date.parse(a?.valid_until);
      const target=due<=validUntil && validUntil<=due+30000?validUntil:due;
      delay=Math.max(1000,target-now);
    }
    timer=setTimeout(()=>read(token),Math.min(delay,2147483647));
  }

  function wake() {
    if (document.hidden || active) return;
    if (!navigator.onLine && window.reviewRead) return render('unavailable');
    active=true;
    attempts=0;
    render('checking');
    read(++generation);
  }

  function init() {
    start=time();
    $('scenario').innerHTML=Object.entries(labels).map(([id,text])=>`<option value="${id}">Demo · ${text}</option>`).join('');
    $('scenario').value=mode;
    $('scenario').onchange=()=>{params.set('auto',$('scenario').value);location.search=params;};
    dialog.addEventListener('close',()=>{if(inDetail) $('content').replaceChildren();inDetail=false;});
    document.addEventListener('visibilitychange',()=>document.hidden?stop():wake());
    window.addEventListener('pagehide',stop);
    window.addEventListener('offline',()=>{stop();render('unavailable');});
    for (const event of ['online','pageshow']) window.addEventListener(event,wake);
    wake();
  }
  return {init,scene,position,discussion,stop,wake,reads:()=>reads};
})();
