"use strict";
window.Arcade={};
(()=>{
const root=document.querySelector("#root"),head=document.querySelector("#head");
const games=[
  ["customer","这五块钱该不该花？","顾客","赶车、面试、午休。十顿饭只有 30 元加价预算，哪一单最值得？","10 天挑战","#ffce55","#644433"],
  ["dispatch","今天你来当算法","调度员","把新单交给谁？与算法同时派单，看看谁能让最慢的那份餐早点到。","人机对战","#6cf0d8","#155960"],
  ["rider","外卖骑手的一天","骑手","拼两单还是接专送？规划取送顺序，别忘了休息和充电。","路线策略","#ff9575","#753e4b"],
  ["platform","平台老板模拟器","经营者","定价、补贴、拼单和退款，试着让这家公司好好经营一个月。","30 天经营","#b7b0ff","#524979"],
  ["game","全城都在加价","多人","20 位顾客一起密选。你多花的 5 元，让谁在雨里多等了几分钟？","单人 · 同屏 · 局域网","#ffdb68","#705137"],
  ["storm","暴雨红色预警","应急指挥","积水封路，运力骤降。用有限的预算撑过晚高峰，保护骑手和顾客。","限时危机","#81ceff","#234c81"]
];
function rng(seed){let s=seed>>>0;return ()=>{s=(Math.imul(1664525,s)+1013904223)>>>0;return s/4294967296}}
const button=(id,label,kind="primary")=>`<button type="button" class="${kind}" data-action="${id}">${label}</button>`;
const stats=items=>`<div class="stats">${items.map(([k,v])=>`<div class="stat"><small>${k}</small><b>${v}</b></div>`).join("")}</div>`;
const repeat=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join("");
function rain(n,w,h){
  return `<g class="rain" stroke="#bde9ff" stroke-width="1.3" opacity=".28">${repeat(n,i=>`<path d="M${i*127%w+6} ${(i*83%(h+35))-35}l-5 11"/>`)}</g>`;
}
function skyline(width,height){
  return repeat(Math.ceil(width/24),i=>{
    const h=24+(i*47)%Math.floor(height*.52);
    return `<g transform="translate(${i*24} ${height-h})"><rect width="22" height="${h}" fill="#0a1b34" opacity=".8"/><rect x="4" y="-4" width="9" height="4" fill="#10223b"/>${repeat(Math.floor(h/10),j=>`<path d="M4 ${5+j*10}h4m4 0h5" stroke="${(i+j)%4?"#4787a2":"#ffce75"}" opacity=".65" stroke-width="4"/>`)}</g>`;
  });
}
const scooter=`<g stroke="#071629" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">
  <path d="M-106 36h194M-122 22h26m-17-14h30" stroke="#86c6d8" stroke-width="3"/>
  <circle cx="-47" cy="20" r="18" fill="#3b5973"/><circle cx="44" cy="20" r="18" fill="#3b5973"/>
  <circle cx="-47" cy="20" r="8" fill="#cbe3e8"/><circle cx="44" cy="20" r="8" fill="#cbe3e8"/>
  <path d="M-81 7q5-23 23-23h40l12 27h21L31-20h14L54 4Q33 2 25 24h-51Q-34-1-59 8Z" fill="#ffbf37"/>
  <path d="M30-20h23v12H32" fill="#fff3b0"/><rect x="-85" y="-54" width="42" height="44" rx="5" fill="#ffbd30"/>
  <path d="M-83-43h37m-25 12h15m-12 6h9"/>
  <path d="M-42-4l11-46 20-6 27 24 16 2-2 10-24-2-15-11v23Z" fill="#ffbd30"/>
  <path d="M-32-5L-5-7 0 9h12" fill="none" stroke-width="11"/>
  <path d="M-28-49Q-41-81-9-83 9-82 12-65L1-47Z" fill="#ffcb46"/>
  <path d="M-6-66h23v13H0Z" fill="#9beedd"/><path d="M-23-73l10-4" stroke="white" stroke-width="3"/>
  </g>`;
function illustration(i){
  const color=games[i][5],back=games[i][6];
  const art=[
    `<path d="M-47-21l78-19 20 72-78 15Z" fill="#ff9660"/><path d="M-27-24Q-43-71-3-63 11-59 11-32" fill="none"/><path d="M-30 0l65-16 7 32-64 16Z" fill="#fff3ce"/><path d="M-9 5l12 10 15-23" fill="none"/><circle cx="49" cy="-27" r="27" fill="#ffd356"/><text x="49" y="-16" text-anchor="middle" stroke="none" fill="#13233a" font-size="32" font-weight="900">¥</text>`,
    `<path d="M-81-29l50-15 57 16 47-16 11 70-49 17-56-16-51 17Z" fill="#fff3c8"/><path d="M-31-44l10 71m47-55 9 71" fill="none" opacity=".3"/><path d="M-50 13h35v-23h53" fill="none" stroke="#0b9789" stroke-dasharray="7 7"/><circle cx="-50" cy="13" r="10" fill="#62e8c7"/><path d="M38 13Q-10-35 38-48 86-39 38 13" fill="#ff795c"/><circle cx="38" cy="-26" r="8" fill="#ffe6a8"/>`,
    `<g transform="translate(11 19) scale(.86)">${scooter}</g>`,
    `<path d="M-68 36V-26H49V36Z" fill="#ffefc9"/><path d="M-77-14l12-28H46l13 28Z" fill="#f78065"/><path d="M-48-40l-5 24m40-24v24m37-24 5 24" stroke="#fff8dc" stroke-width="13"/><path d="M-49 35V3h28v32" fill="#68c9d7"/><rect x="-4" y="2" width="32" height="20" fill="#ffcd50"/><circle cx="58" cy="18" r="28" fill="#fcc955"/><path d="M45 23l10-12 8 8 9-14m-9 0h10v10" fill="none"/>`,
    `${repeat(3,j=>`<g transform="translate(${(j-1)*54} ${j===1?-12:3})"><path d="M-28 36q-1-40 28-40t28 40Z" fill="${["#ff8c6f","#74eacb","#a798f7"][j]}"/><circle cy="-12" r="19" fill="#ffdcad"/><path d="M-18-18q3-22 21-17 19 5 17 19l-16-9-11 8Z" fill="#213555"/></g>`)}<path d="M41-25v-29h52v32H66L52-10v-15Z" fill="#ffe374"/><text x="67" y="-30" text-anchor="middle" stroke="none" fill="#10223a" font-size="24" font-weight="900">+5</text>`,
    `<path d="M-60 4Q-83-23-52-31Q-37-62-7-43Q24-66 43-34Q82-31 62 2Z" fill="#bde2fa"/><path d="M-48 14l-13 22m40-22-13 22m75-21L29 38m37-23L55 36" stroke="#71e9ef"/><path d="M0-25l-23 40h22l-8 37 42-53H11l12-24Z" fill="#ffd35a"/>`
  ];
  return `<svg viewBox="0 0 360 148" aria-hidden="true"><rect width="360" height="148" fill="${back}"/><circle cx="240" cy="44" r="102" fill="${color}" opacity=".14"/>${skyline(360,143)}<rect y="133" width="360" height="15" fill="#081831"/>${rain(52,360,148)}<g transform="translate(197 75)" stroke="#071629" stroke-width="4.6" stroke-linejoin="round" stroke-linecap="round"><g class="float">${art[i]}</g></g></svg>`;
}

function city({points=[],lines=[],rain:level=0}={}){
  const x=v=>37+44*v,y=v=>26+31*v;
  return `<svg class="city" viewBox="0 0 602 362" role="img" aria-label="雨城街道与当前地点">
  <rect width="602" height="362" fill="#193655"/>
  ${repeat(120,i=>{
    const a=x(i%12)+5,b=y(Math.floor(i/12))+5;
    return `<g transform="translate(${a} ${b})"><rect width="34" height="21" rx="3" fill="#0a2139"/>${i%13===3?'<circle cx="9" cy="9" r="7" fill="#207267"/><circle cx="23" cy="12" r="6" fill="#399382"/>':`<rect x="2" width="30" height="16" rx="2" fill="${i%7?"#2c5172":"#376380"}"/><path d="M6 5h6m6 0h4" stroke="${i%3?"#588ba9":"#ffcd72"}" stroke-width="3"/>`}</g>`;
  })}
  ${lines.map(l=>`<polyline points="${l.path.map(([a,b])=>x(a)+","+y(b)).join(" ")}" fill="none" stroke="${l.color||"#ffcd48"}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round" opacity=".9"/>`).join("")}
  ${rain(Math.round(37*level),602,362)}
  ${points.map(p=>`<g transform="translate(${x(p.x)} ${y(p.y)})"><rect x="${p.label?-Math.max(17,String(p.label).length*9+5):-7}" y="${p.label?-16:-7}" width="${p.label?Math.max(34,String(p.label).length*18+10):14}" height="${p.label?32:14}" rx="11" stroke="#07172b" stroke-width="3" fill="${p.color||"#78efd1"}"/><text y="6" text-anchor="middle" fill="#09162a" font-size="17" font-weight="900">${p.label||""}</text></g>`).join("")}</svg>`;
}
function hall(){
  head.innerHTML="";document.title="雨城游戏厅 · 雨天外卖实验室";
  root.innerHTML=`<section class="marquee"><div><div class="kicker">雨城　/　晚高峰开场</div><h1>一场雨，<b>六种选择</b></h1><p>下单、派单、送餐，或接手整座城市的配送。</p></div>
  <svg viewBox="0 0 655 200" aria-hidden="true"><rect width="655" height="200" fill="#275680"/><circle fill="#ffe2a1" cx="451" cy="63" r="46"/>${skyline(655,166)}<rect y="163" width="655" height="37" fill="#10233e"/><path d="M0 187h655" stroke="#569bb8" stroke-width="3" stroke-dasharray="56 28"/><path d="M495 131l147-25v60Z" fill="#fbdc8333"/><g transform="translate(436 139)">${scooter}</g>${rain(158,655,200)}</svg></section>
  <section class="games">${games.map(([id,title,role,intro,type,color],i)=>`<a class="card" style="--accent:${color}" href="${id==="game"?"../game/index.html":"#"+id}"><div class="art">${illustration(i)}<span>0${i+1}　${role}</span></div><div class="cardbody"><h2>${title}</h2><p>${intro}</p><div class="cardfoot">${type}<b>开始游戏　→</b></div></div></a>`).join("")}</section>`;
}
let cleanup;
function open(){
  if(cleanup)cleanup();
  cleanup=null;
  root.replaceChildren();root.onclick=null;root.oninput=null;root.onchange=null;
  scrollTo(0,0);
  const game=games.find(a=>a[0]===location.hash.slice(1));
  if(!game||game[0]==="game")return hall();
  const [id,title,role]=game;
  const seed=crypto.getRandomValues(new Uint32Array(1))[0]||1;
  document.title=title+" · 雨城游戏厅";
  head.innerHTML=`<div class="game-title"><div><div class="kicker">${role}　/　${game[4]}</div><h1>${title}</h1></div><a class="chip" href="#">← 游戏大厅</a></div>`;
  cleanup=window.Arcade[id]({root,seed,rng,city,button,stats,again:open});
}
window.addEventListener("hashchange",open);
window.addEventListener("DOMContentLoaded",open);
})();
