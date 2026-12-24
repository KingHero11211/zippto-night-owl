const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const ok=v=>Number.isFinite(v);
const num=(v,d=0)=>ok(v)?v.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d}):"No data";
const inr=v=>ok(v)?(v<0?"−":"")+"₹"+num(Math.abs(v),2):"No data";
const pct=v=>ok(v)?num(v,2)+"%":"No data";
const empty=m=>`<div class="empty"><p>${m}</p></div>`;

// Columns wrap into extra rows so nothing scrolls sideways. All rows share one scale.
function chart(el,rows,key,weight,h){
 rows=rows.filter(r=>ok(r[key]));
 if(!rows.length){el.innerHTML=empty("No data for this selection. Change or reset a filter.");return}
 const name=r=>r.id??r.label,fmt=key==="cm"?inr:num;
 const min=Math.min(0,...rows.map(r=>r[key])),max=Math.max(0,...rows.map(r=>r[key]));
 const raw=(max-min)/4||1,mag=10**Math.floor(Math.log10(raw)),step=[1,2,5,10].find(m=>m*mag>=raw)*mag;
 const lo=Math.floor(min/step)*step,hi=Math.ceil(max/step)*step||(lo<0?0:step),at=v=>(hi-v)/(hi-lo)*100;
 const ticks=Array.from({length:Math.round((hi-lo)/step)+1},(_,i)=>+(lo+i*step).toFixed(6));
 const tick=v=>(v<0?"−":"")+(key==="cm"?"₹":"")+num(Math.abs(v),step<1?2:0);
 const aw=Math.max(...ticks.map(t=>tick(t).length))*10+12;
 const slot=Math.max(90,...rows.map(r=>Math.max(fmt(r[key]).length,String(name(r)).length)*10+12));
 const n=Math.max(1,Math.floor((el.clientWidth-aw-48)/slot)),most=Math.max(...rows.map(r=>r.orders||0))||1;
 let out="";
 for(let s=0;s<rows.length;s+=n){
  out+=`<div class="row" style="--h:${h}px;--aw:${aw}px;--n:${Math.min(n,rows.length)}"><div class="yt">${key==="cm"?"CM, ₹ per order":"Delivered orders"}</div>
  <div class="axis">${ticks.map(t=>`<span style="top:${at(t)}%">${tick(t)}</span>`).join("")}</div><div class="cols">${rows.slice(s,s+n).map(r=>{
   const v=r[key],top=at(Math.max(v,0)),size=Math.abs(at(v)-at(0)),w=weight?(r.orders||0)/most*84:70;
   return `<div class="col"><div class="head"><strong>${esc(name(r))}</strong>${weight?`<br>${num(r.orders)}`:""}</div>
   <div class="plot" style="--c:var(--${key==="cm"?"pos":"bar"})">${ticks.map(t=>`<u style="top:${at(t)}%"></u>`).join("")}<i class="${v<0?"loss":""}" style="top:${top}%;height:${size}%;--w:${w}%"></i><em style="top:${at(0)}%"></em>
   <b class="${v<0?"neg":""}" style="${v<0?`top:calc(${top+size}% + 3px)`:`bottom:calc(${100-top}% + 3px)`}">${fmt(v)}</b></div></div>`}).join("")}</div></div>`;
 }
 const label=rows.map(r=>`${name(r)}: ${fmt(r[key])}${weight?`, ${num(r.orders)} orders`:""}`).join("; ");
 el.innerHTML=`<p class="mute">${key==="cm"?"Vertical axis: CM, ₹ per order.":"Vertical axis: delivered orders."}${weight?" Number under each store: orders.":""}</p><div role="img" aria-label="${esc(label)}" style="margin-top:8px">${out}</div>`;
}

const data=JSON.parse($("chart-data").textContent);
function draw(){
 chart($("stores"),data.stores,"cm",true,180);
 chart($("wo"),data.weeks,"orders",false,150);
 chart($("wc"),data.weeks,"cm",false,150);
}
let previous=0;
new ResizeObserver(entries=>{
 const width=entries[0].contentRect.width;
 if(width!==previous){ previous=width; draw(); }
}).observe(document.querySelector("main"));
draw();
const form=$("filters");
form.addEventListener("submit",()=>{$("status").textContent="Loading selection…"});
$("sort").addEventListener("change",()=>form.requestSubmit());
window.addEventListener("pageshow",()=>{form.reset();$("sort").value=$("sort").dataset.applied;$("status").textContent=""});
