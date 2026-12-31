// Evaluated by capture.py in Chromium. Include fractional boxes and direct text ranges.
() => {
  const all = selector => Array.from(document.querySelectorAll(selector));
  const rect = e => e.getBoundingClientRect();
  const issues = [];
  const view = document.querySelector('#view');
  const wall = innerWidth===1920;
  if (view.scrollWidth>view.clientWidth || document.documentElement.scrollWidth>innerWidth) issues.push('horizontal scroll');
  if (wall && view.scrollHeight>view.clientHeight) issues.push('wall scroll');
  const dockGap = rect(document.querySelector('#dock')).top-rect(view).bottom;
  if (dockGap<0 || rect(view).height!==innerHeight-96) issues.push('dock');
  const days = all('.day');
  if (days.length!==7 || new Set(days.map(day=>rect(day).top)).size!==1) issues.push('week');
  const controls = all('#view :is(button,select,input)').filter(e=>e.offsetWidth);
  const minWidth = Math.min(...controls.map(e=>rect(e).width));
  const minHeight = Math.min(...controls.map(e=>rect(e).height));
  if (minWidth<43.99 || minHeight<43.99) issues.push('target '+minWidth+'×'+minHeight);
  for (const el of controls) {
    const a = rect(el);
    for (const b of controls.filter(e=>e!==el).map(rect))
      if (Math.min(a.right,b.right)-Math.max(a.left,b.left)>0.5 &&
          Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>0.5) issues.push('overlap '+el.outerHTML.slice(0,45));
  }
  const canvas = document.createElement('canvas');
  canvas.width=canvas.height=1;
  const ctx=canvas.getContext('2d',{willReadFrequently:true});
  function luminance() {
    const [r,g,b] = ctx.getImageData(0,0,1,1).data.slice(0,3).reduce((a,v)=>{
      const c=v/255;
      return [...a,c<=0.04045?c/12.92:((c+0.055)/1.055)**2.4];
    },[]);
    return 0.2126*r+0.7152*g+0.0722*b;
  }
  const paint = color => { ctx.fillStyle=color; ctx.fillRect(0,0,1,1); };
  function ratio(e,ink) {
    const layers=[];
    for(let n=e;n;n=n.parentElement) layers.unshift(getComputedStyle(n).backgroundColor);
    layers.forEach(paint);
    const bg=luminance();
    paint(ink);
    const fg=luminance();
    return (Math.max(fg,bg)+0.05)/(Math.min(fg,bg)+0.05);
  }
  let minContrast=99, lowest, minText=100;
  for (const e of all('#view *,#dock span')) {
    if (!e.offsetWidth || e.closest('svg') || e.matches('option')) continue;
    const style=getComputedStyle(e);
    const box=e.closest('.card,header,footer,#dock');
    if (!box) continue;
    if (e.scrollWidth>e.clientWidth+1 && e.clientWidth && !e.matches('select'))
      issues.push('wide '+(e.className||e.id||e.nodeName));
    if (e.matches('.card') && e.scrollHeight>e.clientHeight+1) issues.push('tall '+e.id);
    const texts=[...e.childNodes].filter(n=>n.nodeType===3 && n.textContent.trim());
    for(const n of texts) {
      const range = document.createRange();
      range.selectNodeContents(n);
      const r=rect(range), outer=rect(box);
      if (r.left<outer.left-1 || r.right>outer.right+1 ||
          (!e.closest('#copy[tabindex]') && (r.top<outer.top-1 || r.bottom>outer.bottom+1)))
        issues.push('outside '+n.textContent.slice(0,25));
    }
    if (texts.length || e.matches('select')) {
      const contrast=ratio(e,style.color);
      if (contrast<minContrast) { minContrast=contrast; lowest=e.textContent.trim().slice(0,22); }
      minText=Math.min(minText,parseFloat(style.fontSize));
    }
  }
  if (minContrast<4.5) issues.push('contrast '+lowest+' '+minContrast);
  const photo = rect(document.querySelector('#frame img'));
  const width = Math.min(photo.width,2*photo.height);
  const cardBottom=Math.max(...all('.card').map(e=>rect(e).bottom));
  return {issues:[...new Set(issues)], minWidth,minHeight,minText,minContrast,lowest,
    dockGap,cardBottom,viewHeight:view.clientHeight,content:view.scrollHeight,
    expertBottom:rect(document.querySelector('#expert')).bottom, photoWidth:width};
}
