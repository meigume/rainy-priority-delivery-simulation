// 仅供可信局域网使用。房间和未公开的选择只保存在进程内存中。
"use strict";
const http=require("node:http"), fs=require("node:fs"), path=require("node:path");
const {randomInt,randomBytes}=require("node:crypto");
const M=require("./website/game/match.js");
const assets=new Map(["engine.js","game/index.html","game/game.css","game/match.js","game/play.js"].map(file=>[
  "/"+file,{body:fs.readFileSync(path.join(__dirname,"website",file)),type:file.endsWith(".css")?"text/css":file.endsWith(".js")?"text/javascript":"text/html"}
]));
function server(){
  const rooms=new Map();
  function act({action,code,token,round,vote}){
    const now=Date.now();
    for(const [k,r] of rooms)if(now-r.last>3600000)rooms.delete(k);
    if(action==="create"){
      if(rooms.size>=40)throw Error("房间已满，请稍后再试");
      do{code=String(randomInt(100000,1000000))}while(rooms.has(code));
      rooms.set(code,{game:M.create(randomInt(4294967296)),keys:[],phase:"lobby",votes:[],auto:[],autos:[]});
    }
    const r=rooms.get(code);
    if(!r)throw Error("房间不存在或已关闭");
    const g=r.game;
    if(action==="join"||action==="create"){
      if(r.phase!=="lobby"||r.keys.length>=M.size)throw Error("已开局或座位已满");
      token=randomBytes(24).toString("hex");
      r.keys.push(token);
    }
    const me=r.keys.indexOf(token);
    if(me<0)throw Error("座位已失效");
    r.last=now;
    const n=g.history.length;
    if(["start","next","auto","close"].includes(action)&&me!==0)throw Error("仅房主可操作");
    if(action==="close"){rooms.delete(code);return {closed:true}}
    if(action==="start"||action==="next"){
      if(n!==round||n>=M.rounds||r.phase!==(action==="start"?"lobby":"result"))throw Error("回合已变化");
      r.phase="vote"; r.votes=r.keys.map(()=>null); r.since=now;
    }
    if(action==="vote"||action==="auto"){
      if(r.phase!=="vote"||n!==round)throw Error("本轮已结束");
      if(action==="vote"){
        if(typeof vote!=="boolean"||r.votes[me]!==null||vote&&g.money[me]<M.price)throw Error("选择已锁定或余额不足");
        r.votes[me]=vote;
      }else{
        if(now-r.since<45000||r.votes[0]===null)throw Error("请先提交并等待 45 秒");
        r.votes.forEach((v,i)=>{if(v===null){r.votes[i]=g.bot(i);r.auto.push(i)}});
      }
      if(!r.votes.includes(null)){
        g.settle(M.seats(i=>i<r.keys.length?r.votes[i]:g.bot(i)));
        r.autos.push(r.auto);r.auto=[];
        r.phase="result";
      }
    }
    return {token,code,me,seed:g.seed,humans:r.keys.length,phase:r.phase,
      done:r.votes.filter(v=>v!==null).length,locked:typeof r.votes[me]==="boolean",
      remaining:Math.max(0,Math.ceil((45000-now+r.since)/1000))||0,
      history:g.history.map(h=>h.votes),autos:r.autos};
  }
  return http.createServer(async(req,res)=>{
    res.setHeader("Cache-Control","no-store");
    res.setHeader("X-Content-Type-Options","nosniff");
    res.setHeader("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'");
    if(req.method==="GET"){
      if(req.url==="/"){res.writeHead(302,{location:"/game/"});return res.end()}
      const item=assets.get(req.url==="/game/"?"/game/index.html":req.url);
      if(!item){res.writeHead(404);return res.end()}
      res.setHeader("Content-Type",item.type+"; charset=utf-8");return res.end(item.body);
    }
    if(req.method!=="POST"||req.url!=="/api"||req.headers["content-type"]!=="application/json"||
      (req.headers.origin&&req.headers.origin!=="http://"+req.headers.host)){
      res.writeHead(403);return res.end();
    }
    res.setHeader("Content-Type","application/json; charset=utf-8");
    try{
      let body="";
      for await(const chunk of req){if(body.length+chunk.length>1500)throw Error("请求过长");body+=chunk}
      res.end(JSON.stringify(act(JSON.parse(body))));
    }catch(e){res.writeHead(400);res.end(JSON.stringify({error:e instanceof SyntaxError?"无效请求":e.message}))}
  });
}
module.exports=server;
if(require.main===module){
  let host="127.0.0.1";
  if(process.argv.includes("--lan")){
    const addresses=Object.values(require("node:os").networkInterfaces()).flat()
      .filter(a=>a.family==="IPv4"&&!a.internal&&/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(a.address));
    if(!addresses.length)throw Error("未找到局域网 IPv4 地址，请连接可信 Wi-Fi");
    host=addresses.find(a=>a.address.startsWith("192.168."))?.address||addresses[0].address;
  }
  server().listen(8765,host,()=>console.log("全城都在加价   http://"+host+":8765/   在浏览器打开此地址，按 Ctrl+C 关闭服务"));
}
