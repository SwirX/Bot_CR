SV_JS = r"""
const EMOJI = {
 "Smileys": [["😀","grinning"],["😃","smiley"],["😄","smile"],["😁","grin"],["😆","laughing"],["😅","sweat smile"],["🤣","rofl"],["😂","joy"],["🙂","slight smile"],["🙃","upside down"],["😉","wink"],["😊","blush"],["😇","innocent"],["🥰","smiling hearts"],["😍","heart eyes"],["🤩","star struck"],["😘","kiss"],["😋","yum"],["😛","tongue"],["😜","wink tongue"],["🤪","zany"],["🤔","thinking"],["🤨","raised eyebrow"],["😐","neutral"],["😑","expressionless"],["😶","no mouth"],["😏","smirk"],["🙄","eye roll"],["😬","grimace"],["😴","sleeping"],["😷","mask"],["🤒","sick"],["🤯","exploding head"],["🥳","party"],["😎","sunglasses"],["🤓","nerd"],["🥺","pleading"],["😢","cry"],["😭","sob"],["😱","scream"],["😡","rage"],["😠","angry"],["🤬","cursing"],["😈","smiling devil"],["💀","skull"],["💩","poop"],["🤡","clown"],["👻","ghost"],["👽","alien"],["🤖","robot"],["😺","cat"]],
 "People": [["👋","wave"],["🤚","raised hand"],["✋","hand"],["🖖","vulcan"],["👌","ok hand"],["🤌","pinched"],["✌️","victory"],["🤞","crossed fingers"],["🤟","love you"],["🤘","rock on"],["🤙","call me"],["👈","point left"],["👉","point right"],["👆","point up"],["👇","point down"],["👍","thumbs up"],["👎","thumbs down"],["✊","fist"],["👊","punch"],["👏","clap"],["🙌","raised hands"],["🫶","heart hands"],["🤝","handshake"],["🙏","pray"],["💪","muscle"],["👀","eyes"],["👂","ear"],["👃","nose"],["🧠","brain"],["🫀","heart organ"],["🦷","tooth"],["👶","baby"],["🧒","child"],["👦","boy"],["👧","girl"],["🧑","person"],["👨","man"],["👩","woman"],["🧓","older person"],["👴","old man"],["👵","old woman"],["🙈","see no evil"],["🙉","hear no evil"],["🙊","speak no evil"],["🕺","dancing man"],["💃","dancing woman"],["🧑‍💻","technologist"],["🧑‍🔧","mechanic"],["🦸","superhero"],["🦹","supervillain"]],
 "Nature": [["🐶","dog"],["🐱","cat"],["🐭","mouse"],["🐹","hamster"],["🐰","rabbit"],["🦊","fox"],["🐻","bear"],["🐼","panda"],["🐨","koala"],["🐯","tiger"],["🦁","lion"],["🐮","cow"],["🐷","pig"],["🐸","frog"],["🐵","monkey"],["🐔","chicken"],["🐧","penguin"],["🐦","bird"],["🦆","duck"],["🦅","eagle"],["🦉","owl"],["🦇","bat"],["🐺","wolf"],["🐴","horse"],["🦄","unicorn"],["🐝","bee"],["🐛","bug"],["🦋","butterfly"],["🐌","snail"],["🐞","ladybug"],["🐢","turtle"],["🐍","snake"],["🦎","lizard"],["🦂","scorpion"],["🦀","crab"],["🐙","octopus"],["🐬","dolphin"],["🐳","whale"],["🦈","shark"],["🐟","fish"],["🦭","seal"],["🐘","elephant"],["🦒","giraffe"],["🦙","llama"],["🐕","dog2"],["🐈","cat2"],["🌵","cactus"],["🌲","tree"],["🌻","sunflower"],["🌸","cherry blossom"]],
 "Food": [["🍏","green apple"],["🍎","apple"],["🍐","pear"],["🍊","orange"],["🍋","lemon"],["🍌","banana"],["🍉","watermelon"],["🍇","grapes"],["🍓","strawberry"],["🫐","blueberries"],["🍒","cherries"],["🍑","peach"],["🥭","mango"],["🍍","pineapple"],["🥥","coconut"],["🥝","kiwi"],["🍅","tomato"],["🥑","avocado"],["🥦","broccoli"],["🌽","corn"],["🥕","carrot"],["🥔","potato"],["🍞","bread"],["🥖","baguette"],["🧀","cheese"],["🥚","egg"],["🍳","cooking"],["🥞","pancakes"],["🥓","bacon"],["🍗","poultry"],["🍖","meat"],["🌭","hotdog"],["🍔","burger"],["🍟","fries"],["🍕","pizza"],["🌮","taco"],["🍜","ramen"],["🍣","sushi"],["🍤","shrimp"],["🍦","ice cream"],["🍩","donut"],["🍪","cookie"],["🎂","cake"],["🍰","shortcake"],["🍫","chocolate"],["🍬","candy"],["🍭","lollipop"],["🍯","honey"],["☕","coffee"],["🍵","tea"],["🧋","bubble tea"],["🍺","beer"],["🥂","champagne"],["🍷","wine"]],
 "Activity": [["⚽","soccer"],["🏀","basketball"],["🏈","football"],["⚾","baseball"],["🎾","tennis"],["🏐","volleyball"],["🎱","billiards"],["🏓","ping pong"],["🏸","badminton"],["🏒","hockey"],["⛳","golf"],["🏹","bow"],["🎣","fishing"],["🥊","boxing"],["🥋","martial arts"],["🛹","skateboard"],["🚲","bike"],["🎪","circus"],["🎭","theater"],["🎨","art"],["🎬","movie"],["🎤","microphone"],["🎧","headphones"],["🎼","score"],["🎹","piano"],["🥁","drum"],["🎷","sax"],["🎺","trumpet"],["🎸","guitar"],["🎻","violin"],["🎲","dice"],["♟️","chess"],["🎯","dart"],["🎳","bowling"],["🎮","gamepad"],["🎰","slot"],["🧩","puzzle"],["🏆","trophy"],["🥇","gold medal"],["🎖️","medal"],["🎉","party popper"],["🎊","confetti"],["🎈","balloon"],["🎁","gift"]],
 "Travel": [["🚗","car"],["🚕","taxi"],["🚙","suv"],["🚌","bus"],["🚎","trolleybus"],["🏎️","race car"],["🚓","police car"],["🚑","ambulance"],["🚒","fire truck"],["🚐","minibus"],["🛻","pickup"],["🚚","truck"],["🚜","tractor"],["🛵","scooter"],["🏍️","motorcycle"],["🚨","siren"],["🚔","oncoming police"],["🚍","oncoming bus"],["🚘","oncoming car"],["🚖","oncoming taxi"],["✈️","airplane"],["🛫","takeoff"],["🛬","landing"],["🚀","rocket"],["🛰️","satellite"],["🚁","helicopter"],["⛵","sailboat"],["🚢","ship"],["⚓","anchor"],["🚂","train"],["🚆","train2"],["🚇","metro"],["🚊","tram"],["🚉","station"],["🗺️","map"],["🧭","compass"],["🏔️","mountain"],["🌋","volcano"],["🏕️","camping"],["🏖️","beach"],["🏝️","island"],["🏟️","stadium"],["🏛️","classical building"],["🏠","house"],["🏢","office"],["🏫","school"],["🏥","hospital"],["⛪","church"],["🕌","mosque"],["🗿","moai"]],
 "Objects": [["⌚","watch"],["📱","phone"],["💻","laptop"],["⌨️","keyboard"],["🖥️","desktop"],["🖨️","printer"],["🖱️","mouse"],["💾","floppy"],["💿","cd"],["📷","camera"],["📹","video camera"],["📺","tv"],["📻","radio"],["🎙️","studio mic"],["⏰","alarm"],["⏳","hourglass"],["🕰️","clock"],["📅","calendar"],["📌","pin"],["📍","location pin"],["📎","paperclip"],["🔗","link"],["📦","box"],["📫","mailbox"],["✉️","envelope"],["📝","memo"],["📖","book"],["📚","books"],["✏️","pencil"],["🖊️","pen"],["🎓","graduation"],["💡","bulb"],["🔍","search"],["🩹","bandage"],["💊","pill"],["🧪","test tube"],["🔬","microscope"],["🧬","dna"],["🧲","magnet"],["🔋","battery"],["💰","money bag"],["💎","gem"],["🔔","bell"],["🔒","lock"],["🔓","unlock"],["🔑","key"],["🛠️","tools"],["⚙️","gear"],["🧵","thread"],["🧶","yarn"]],
 "Symbols": [["❤️","red heart"],["🧡","orange heart"],["💛","yellow heart"],["💚","green heart"],["💙","blue heart"],["💜","purple heart"],["🖤","black heart"],["🤍","white heart"],["🤎","brown heart"],["💔","broken heart"],["❣️","heart exclamation"],["💕","two hearts"],["💞","revolving hearts"],["💓","heartbeat"],["💗","heartpulse"],["💖","sparkling heart"],["💘","cupid"],["💝","gift heart"],["💟","heart decoration"],["��","fire"],["✨","sparkles"],["⭐","star"],["🌟","star2"],["💫","dizzy"],["⚡","zap"],["☀️","sun"],["🌈","rainbow"],["☁️","cloud"],["❄️","snowflake"],["💧","droplet"],["🌊","wave"],["✅","check"],["❌","x"],["❗","exclamation"],["❓","question"],["⚠️","warning"],["♻️","recycle"],["💯","hundred"],["🔴","red circle"],["🟠","orange circle"],["🟡","yellow circle"],["🟢","green circle"],["🔵","blue circle"],["🟣","purple circle"],["⚫","black circle"],["⚪","white circle"],["🟥","red square"],["🟩","green square"],["🟦","blue square"],["⬛","black square"],["⬜","white square"],["💬","speech"],["💭","thought"],["💤","zzz"]]
};


const BASE_PATH = __BASE_PATH__;
const CHAT_PREFIX = __CHAT_PREFIX__;
const CHANNEL_ID = __CHANNEL_ID__;
const GUILD_ID = __GUILD_ID__;
const BOT_ID = __BOT_ID__;
const BOT_NAME = __BOT_NAME__;
const CHANNELS = __CHANNELS__;
let CURRENT_CHANNEL = CHANNEL_ID;
let MESSAGES = __MESSAGES__;
let NEWEST_ID = MESSAGES.length ? MESSAGES[MESSAGES.length-1].id : null;
let NEXT_BEFORE = __NEXT__;
let MEMBERS = [];
const MEMBER_MAP = __MEMBERS_JSON__;
const ROLES = __ROLES_JSON__;
const ROLE_MAP = {};
for(const r of ROLES) ROLE_MAP[String(r.id)] = r;
let replyTo = null;
let emojiMode = 'composer';
let emojiTarget = null;
let pendingFile = null;

const msgPane = document.getElementById('msgPane');
const msgList = document.getElementById('msgList');
const input = document.getElementById('composerInput');
const ctxMenu = document.getElementById('ctxMenu');
const picker = document.getElementById('emojiPicker');
const mentionPopup = document.getElementById('mentionPopup');

function esc(s){return (s==null?'':String(s)).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}
const ICON = __ICON_JSON__;
function focusInput(){ if(input && !input.disabled) input.focus(); }
function fmtTime(iso){ if(!iso) return ''; const d=new Date(iso); if(isNaN(d)) return esc(iso.replace('T',' ').slice(0,19)); const now=new Date(); const sameDay=d.toDateString()===now.toDateString(); const time=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}); if(sameDay) return 'Today at '+time; const y=d.getFullYear()===now.getFullYear(); return d.toLocaleDateString([],{month:'2-digit',day:'2-digit'})+(y?'':'/'+d.getFullYear())+' '+time; }
function fmtDay(day){ const d=new Date(day+'T00:00:00Z'); if(isNaN(d)) return day; return d.toLocaleDateString([],{weekday:'long',year:'numeric',month:'long',day:'numeric'}); }

function renderEmoji(text){
  if(!text) return '';
  const s=String(text);
  const m=s.match(/^<a?:(\w+):(\d+)>$/);
  if(m) return `<img class="emoji-img" src="https://cdn.discordapp.com/emojis/${m[2]}.png" alt=":${esc(m[1])}:" title=":${esc(m[1])}:">`;
  return esc(s);
}
function hexToRgba(hex, a){
  let h=String(hex||'').replace('#','');
  if(h.length===3) h=h.split('').map(c=>c+c).join('');
  if(!/^[0-9a-f]{6}$/i.test(h)) return `rgba(88,101,242,${a})`;
  const n=parseInt(h,16);
  return `rgba(${(n>>16)&255},${(n>>8)&255},${n&255},${a})`;
}
function formatContent(text){
  if(!text) return '';
  let s = esc(text);
  s = s.replace(/&lt;(a?):(\w+):(\d+)&gt;/g, (m,anim,name,id)=>`<img class="emoji-img" src="https://cdn.discordapp.com/emojis/${id}.${anim?'gif':'png'}" alt=":${name}:" title=":${name}:">`);
  s = s.replace(/&lt;@!?(\d+)&gt;/g, (m,id)=>{
    const mem = MEMBER_MAP[String(id)];
    const name = mem ? (mem.name || mem.username || id) : 'unknown-user';
    return `<span class="mention" data-profile="${id}" role="button" tabindex="0">@${esc(name)}</span>`;
  });
  s = s.replace(/&lt;@&amp;(\d+)&gt;/g, (m,id)=>{
    const role = ROLE_MAP[String(id)];
    const name = role ? role.name : 'unknown-role';
    const color = role && role.color && role.color !== '#000000' ? role.color : null;
    const style = color ? ` style="background:${hexToRgba(color,.25)};color:${color}"` : '';
    return `<span class="mention role" data-role="${id}" role="button" tabindex="0"${style}>@${esc(name)}</span>`;
  });
  s = s.replace(/&lt;#(\d+)&gt;/g, (m,id)=>{
    const ch = CHANNELS.find(x=>String(x.id)===String(id));
    return `<a class="mention channel" href="/server-view?channel=${id}" data-channel-mention="${id}">#${esc(ch?ch.name:'unknown-channel')}</a>`;
  });
  s = s.replace(/(^|\s)@everyone/g, '$1<span class="mention everyone">@everyone</span>');
  s = s.replace(/(^|\s)@here/g, '$1<span class="mention everyone">@here</span>');
  return s;
}
function presenceDot(status){
  const colors={online:'#23a55a', idle:'#f0b232', dnd:'#f23f43', offline:'#80848e'};
  return `<span class="presence-dot" style="background:${colors[status]||colors.offline}"></span>`;
}
function renderEmbed(emb){
  if(!emb) return '';
  const color = emb.color || '#5865f2';
  let h = `<div class="embed" style="border-left-color:${esc(color)}">`;
  if(emb.author) h += `<div class="embed-author">${emb.author.icon_url?`<img src="${esc(emb.author.icon_url)}" alt="">`:''}<span>${esc(emb.author.name)}</span></div>`;
  if(emb.title) h += emb.url ? `<a class="embed-title" href="${esc(emb.url)}" target="_blank" rel="noopener">${esc(emb.title)}</a>` : `<div class="embed-title">${esc(emb.title)}</div>`;
  if(emb.description) h += `<div class="embed-desc">${formatContent(emb.description)}</div>`;
  if(emb.fields && emb.fields.length){
    h += '<div class="embed-fields">';
    for(const f of emb.fields) h += `<div class="embed-field${f.inline?' inline':''}"><div class="embed-field-name">${esc(f.name)}</div><div class="embed-field-value">${formatContent(f.value)}</div></div>`;
    h += '</div>';
  }
  if(emb.thumbnail && emb.thumbnail.url) h += `<img class="embed-thumb" src="${esc(emb.thumbnail.url)}" alt="" data-media="${esc(emb.thumbnail.url)}" data-media-name="embed thumbnail">`;
  if(emb.image && emb.image.url) h += `<img class="embed-image" src="${esc(emb.image.url)}" alt="" data-media="${esc(emb.image.url)}" data-media-name="embed image">`;
  if((emb.footer && emb.footer.text) || emb.timestamp){
    h += `<div class="embed-footer">${emb.footer&&emb.footer.icon_url?`<img src="${esc(emb.footer.icon_url)}" alt="">`:''}<span>${esc((emb.footer&&emb.footer.text)||'')}${emb.timestamp?' • '+esc(fmtTime(emb.timestamp)):''}</span></div>`;
  }
  h += '</div>';
  return h;
}
function renderComponents(rows){
  if(!rows || !rows.length) return '';
  let h='<div class="components">';
  for(const row of rows){
    h += '<div class="action-row">';
    for(const c of row.children||[]){
      if(c.kind==='button'){
        const style=c.style||'secondary';
        const dis=c.disabled?' disabled':'';
        const emoji=c.emoji?`<span class="btn-emoji">${renderEmoji(c.emoji)}</span>`:'';
        if(style==='link' && c.url) h += `<a class="dc-btn link" href="${esc(c.url)}" target="_blank" rel="noopener">${emoji}${esc(c.label||'')}<span class="ext">↗</span></a>`;
        else h += `<button type="button" class="dc-btn ${style}" data-comp="button"${dis}>${emoji}${esc(c.label||'')}</button>`;
      } else if(c.kind==='select'){
        h += `<button type="button" class="dc-select" data-comp="select"${c.disabled?' disabled':''}><span>${esc(c.placeholder)}</span><span class="chev">⌄</span></button>`;
      }
    }
    h += '</div>';
  }
  h += '</div>';
  return h;
}
function renderReactions(reactions, msgId){
  if(!reactions || !reactions.length) return '';
  return '<div class="reactions">' + reactions.map(r=>`<button type="button" class="reaction${r.me?' me':''}" data-emoji="${esc(r.emoji)}" data-msg="${esc(msgId)}">${renderEmoji(r.emoji)}<span class="count">${r.count}</span></button>`).join('') + '</div>';
}
function renderStickers(stickers){
  if(!stickers || !stickers.length) return '';
  return stickers.map(s=>`<div class="sticker-chip">🎟️ ${esc(s.name||'sticker')}</div>`).join('');
}

function buildMessagesHtml(list, seedPrev, seedDay){
  let html='';
  let lastDay=seedDay||'';
  let prev=seedPrev||null;
  for(const m of list){
    const a=m.author||{};
    const day=(m.created_at||'').slice(0,10);
    if(day && day!==lastDay){ lastDay=day; html += `<div class="sv-date">${esc(fmtDay(day))}</div>`; prev=null; }
    const t = m.created_at ? new Date(m.created_at).getTime() : 0;
    const pt = prev && prev.created_at ? new Date(prev.created_at).getTime() : 0;
    const hasRich = !!(m.embeds&&m.embeds.length) || !!(m.components&&m.components.length);
    const compact = !!(prev && prev.author && a.id && prev.author.id===a.id && (t-pt) < 7*60*1000 && !m.reply_to_id && !hasRich);
    const name=esc(a.display_name||a.name||'Unknown');
    const nameColor=esc(a.color||'#f2f3f5');
    const avUrl=a.avatar_url||'';
    const initial=esc(((a.display_name||a.name||'?')[0]||'?').toUpperCase());
    const av = avUrl ? `<img class="msg-av" src="${esc(avUrl)}" alt="" data-profile="${esc(a.id||'')}">` : `<div class="msg-av ph" data-profile="${esc(a.id||'')}">${initial}</div>`;
    const botTag = a.bot ? '<span class="msg-bot-tag">APP</span>' : '';
    let reply='';
    if(m.reply_to_id && byIdGlobal[m.reply_to_id]){ const rm=byIdGlobal[m.reply_to_id]; const ra=rm.author||{}; const snippet=esc((rm.content||'').slice(0,90)); reply=`<div class="msg-reply"><span class="curve">↳</span> <strong style="color:#dbdee1">${esc(ra.display_name||ra.name||'Unknown')}</strong> <span style="opacity:.85">${snippet}</span></div>`; }
    else if(m.reply_to_id){ reply=`<div class="msg-reply"><span class="curve">↳</span> Replying to message ${esc(m.reply_to_id)}</div>`; }
    let atts='';
    for(const x of (m.attachments||[])){
      const url=x.url||''; const fn=esc(x.filename||'attachment');
      const ct=x.content_type||'';
      const isImg = ct.startsWith('image/') || /\.(png|jpg|jpeg|gif|webp)$/i.test(x.filename||'');
      if(isImg) atts += `<div style="margin-top:8px"><img class="msg-attach-img" src="${esc(url)}" alt="${fn}" loading="lazy" data-media="${esc(url)}" data-media-name="${fn}"></div>`;
      else if(ct.startsWith('video/')) atts += `<div style="margin-top:8px"><video class="msg-attach-video" controls preload="metadata" src="${esc(url)}"></video></div>`;
      else if(ct.startsWith('audio/')) atts += `<div style="margin-top:8px"><audio controls preload="metadata" src="${esc(url)}" style="max-width:420px;width:100%"></audio></div>`;
      else atts += `<div style="margin-top:6px"><a href="${esc(url)}" target="_blank">📎 ${fn}</a></div>`;
    }
    const embeds = (m.embeds||[]).map(renderEmbed).join('');
    const comps = renderComponents(m.components||[]);
    const reacts = renderReactions(m.reactions||[], m.id);
    const stickers = renderStickers(m.stickers||[]);
    const edited = m.edited_at ? '<span class="msg-edited">(edited)</span>' : '';
    const pin = m.pinned ? '<span class="msg-edited" title="Pinned">📌</span>' : '';
    const deleted = !!m.deleted;
    const deletedTag = deleted ? '<span class="msg-deleted-tag">Deleted</span>' : '';
    const mid=esc(m.id||'');
    html += `<div class="msg${compact?' compact':''}${deleted?' deleted':''}" data-msg-id="${mid}" data-author-id="${esc(a.id||'')}">${av}<div class="msg-main">${compact?'':`<div class="msg-head"><span class="msg-name" style="color:${nameColor}" data-profile="${esc(a.id||'')}">${name}</span>${botTag}<span class="msg-time">${fmtTime(m.created_at)}</span>${edited}${pin}${deletedTag}</div>`}${reply}<div class="msg-body">${formatContent(m.content||'') || ((embeds||atts||stickers)?'':'<span class="muted" style="font-style:italic">(no text content)</span>')}</div>${atts}${stickers}${embeds}${comps}${reacts}</div><div class="msg-tools"><button type="button" class="iconbtn msg-tool" data-act="react" title="Add reaction">${ICON.smile}</button><button type="button" class="iconbtn msg-tool" data-act="reply" title="Reply">${ICON.reply}</button><button type="button" class="iconbtn msg-tool" data-act="more" title="More">${ICON.more}</button></div></div>`;
    prev=m;
  }
  return {html, lastDay, lastMsg: prev};
}
let byIdGlobal = {};
function renderMessages(msgs, appendOlder=false){
  const list = msgs || MESSAGES;
  if(!list.length){
    const cname = document.getElementById('chanName').textContent;
    const topic = document.getElementById('chanTopic') ? document.getElementById('chanTopic').textContent : '';
    msgList.innerHTML = `<div class="sv-welcome"><div class="wc">${esc(CHAT_PREFIX)}</div><div><h2>Welcome to ${esc(CHAT_PREFIX)}${esc(cname)}!</h2><p>${esc(topic || 'This is the start of this channel.')}</p></div></div>`;
    return;
  }
  if(!appendOlder) byIdGlobal = {};
  for(const m of list) byIdGlobal[m.id]=m;
  const built = buildMessagesHtml(list, null, '');
  if(appendOlder){ const oldH=msgPane.scrollHeight; msgList.insertAdjacentHTML('afterbegin', built.html); msgPane.scrollTop = msgPane.scrollHeight - oldH; }
  else { msgList.innerHTML = built.html; }
}

function msgSig(m){ const rx=(m.reactions||[]).map(r=>String(r.emoji)+r.count+(r.me?'1':'0')).join(','); return String(m.id)+':'+(m.edited_at||'')+':'+rx+':'+((m.embeds||[]).length); }
function listSig(list){ return list.map(msgSig).join('|'); }
function reconcileLatest(serverMsgs){
  const byId={}; for(const m of serverMsgs) byId[String(m.id)]=m;
  let cutoff=null;
  for(const m of serverMsgs){ try{ const id=BigInt(m.id); if(cutoff===null||id<cutoff) cutoff=id; }catch(e){} }
  const kept=[];
  for(const m of MESSAGES){
    let id=null; try{ id=BigInt(m.id); }catch(e){}
    if(cutoff!==null && id!==null && id>=cutoff){
      const srv=byId[String(m.id)];
      if(srv) kept.push(srv);  // edited/reaction updates; deleted ones are dropped
    } else kept.push(m);
  }
  const have=new Set(kept.map(m=>String(m.id)));
  for(const m of serverMsgs){ if(!have.has(String(m.id))) kept.push(m); }
  kept.sort((a,b)=>{ try{ const x=BigInt(a.id),y=BigInt(b.id); return x<y?-1:(x>y?1:0); }catch(e){ return 0; } });
  MESSAGES=kept;
  NEWEST_ID=MESSAGES.length?MESSAGES[MESSAGES.length-1].id:null;
}
async function pollNew(){
  if(!CURRENT_CHANNEL || document.visibilityState!=='visible') return;
  try{
    const res=await fetch('/api/messages?channel='+encodeURIComponent(CURRENT_CHANNEL),{headers:{'Accept':'application/json'}});
    const data=await res.json();
    if(!data.ok) return;
    const beforeSig=listSig(MESSAGES);
    const atBottom=isAtBottom();
    const anchor=atBottom?null:captureAnchor();
    reconcileLatest(data.messages||[]);
    mergeOptimisticReactions();
    if(listSig(MESSAGES)===beforeSig) return;  // nothing new/edited/deleted
    renderMessages(MESSAGES);
    updateOlder();
    if(atBottom) msgPane.scrollTop=msgPane.scrollHeight; else restoreAnchor(anchor);
  }catch(e){}
}

/* profile popout */
function snowflakeDate(id){ try{ const ms=Number((BigInt(String(id)) >> 22n)) + 1420070400000; return new Date(ms).toISOString(); }catch(e){ return null; } }
function profileData(id){
  const m = MEMBER_MAP[String(id)];
  if(m) return m;
  return null;
}
async function changeMemberRole(userId, roleId, action){
  const fd=new FormData(); fd.append('user_id', String(userId)); fd.append('role_id', String(roleId)); fd.append('action', action);
  try{
    const res=await fetch('/roles/member',{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(data.ok){
      const m=MEMBER_MAP[String(userId)];
      if(m){
        m.roles=m.roles||[];
        if(action==='add'){ const r=ROLE_MAP[String(roleId)]||{name:String(roleId),color:'#99aab5'}; if(!m.roles.some(x=>String(x.id)===String(roleId))) m.roles.unshift({id:String(roleId),name:r.name,color:r.color}); }
        else { m.roles=m.roles.filter(x=>String(x.id)!==String(roleId)); }
      }
      toast(action==='add'?'Role added':'Role removed','ok');
      const pop=document.getElementById('profilePop');
      const r=pop.getBoundingClientRect();
      openProfile(userId, r.left, r.top);
    } else toast(data.error||'Failed to change role','err');
  }catch(e){ toast('Failed: '+e.message,'err'); }
}

function openProfile(id, x, y){
  let m = profileData(id);
  if(!m){
    const msg = MESSAGES.find(mm=>String((mm.author||{}).id)===String(id));
    if(!msg){ toast('No profile data for this user','warn'); return; }
    const a=msg.author||{};
    m={id:String(id), name:a.display_name||a.name, username:a.name, global_name:a.global_name, avatar_url:a.avatar_url, roles:[], joined_at:null, created_at:null, presence:'offline', status:'', bot:a.bot};
  }
  const pop=document.getElementById('profilePop');
  const created = m.created_at || snowflakeDate(m.id);
  const color = (m.roles && m.roles.length) ? (m.roles[0].color && m.roles[0].color!=='#000000' ? m.roles[0].color : '#5865f2') : '#5865f2';
  const av = m.avatar_url ? `<img class="pf-av" src="${esc(m.avatar_url)}" alt="">` : `<div class="pf-av ph">${esc(((m.name||'?')[0]||'?').toUpperCase())}</div>`;
  const roles = (m.roles||[]).slice(0,12).map(r=>`<span class="role-chip" style="border-color:${esc(r.color||'#4e5058')}"><span class="dot" style="background:${esc(r.color||'#4e5058')}"></span>${esc(r.name)}</span>`).join('');
  pop.innerHTML = `
    <div class="pf-banner" style="background:linear-gradient(135deg,${esc(color)},#1e1f22)">
      <button type="button" class="pf-close" id="pfClose">✕</button>
    </div>
    <div class="pf-body">
      <div class="pf-avwrap">${av}${presenceDot(m.presence||'offline')}</div>
      <div class="pf-names"><div class="pf-display">${esc(m.name||m.username||m.id)}</div><div class="pf-username">@${esc(m.username||m.id)}</div></div>
      ${m.real_name?`<div class="pf-section"><div class="pf-label">Real name</div><div>${esc(m.real_name)}</div></div>`:''}
      ${m.status?`<div class="pf-section"><div class="pf-label">Verification</div><span class="pill ${m.status==='verified'?'ok':(m.status==='pending'?'warn':'bad')}">${esc(m.status)}</span></div>`:''}
      <div class="pf-section"><div class="pf-label">Roles</div>
        <div class="pf-roles" id="pfRoles">
          ${(m.roles||[]).map(r=>`<span class="role-chip editable" data-remove-role="${esc(r.id)}" title="Click to remove"><span class="dot" style="background:${esc(r.color||'#4e5058')}"></span>${esc(r.name)}<span class="x">✕</span></span>`).join('')}
          <button type="button" class="role-chip add" id="pfRolePlus" title="Add role">+</button>
        </div>
        <div class="role-add-menu" id="pfRoleMenu" hidden>
          ${ROLES.filter(r=>!r.managed && String(r.id)!=='everyone' && !(m.roles||[]).some(x=>String(x.id)===String(r.id))).map(r=>`<div class="role-add-item" data-add-role="${esc(r.id)}"><span class="dot" style="background:${esc(r.color||'#4e5058')}"></span>${esc(r.name)}</div>`).join('') || '<div class="muted" style="padding:8px">No roles to add</div>'}
        </div>
      </div>
      <div class="pf-section pf-meta">
        ${m.joined_at?`<div><span class="pf-label">Member since</span> ${esc(new Date(m.joined_at).toLocaleDateString())}</div>`:''}
        ${created?`<div><span class="pf-label">Account created</span> ${esc(new Date(created).toLocaleDateString())}</div>`:''}
        <div><span class="pf-label">ID</span> <span class="mono">${esc(m.id)}</span></div>
      </div>
      <div class="pf-actions">
        <button type="button" class="btn small" id="pfMention">Mention</button>
        <button type="button" class="btn secondary small" id="pfCopy">Copy ID</button>
      </div>
    </div>`;
  pop.hidden=false;
  pop.dataset.userId=String(m.id);
  const r=pop.getBoundingClientRect();
  pop.style.left = Math.max(8, Math.min(x!=null?x:window.innerWidth-r.width-24, window.innerWidth-r.width-8)) + 'px';
  pop.style.top = Math.max(8, Math.min(y!=null?y:80, window.innerHeight-r.height-8)) + 'px';
  document.getElementById('pfClose').addEventListener('click', closeProfile);
  document.getElementById('pfMention').addEventListener('click', ()=>{ insertAtCursor('<@'+m.id+'> '); closeProfile(); focusInput(); });
  document.getElementById('pfCopy').addEventListener('click', ()=>copyText(String(m.id),'User ID'));
  pop.querySelectorAll('[data-remove-role]').forEach(el=>el.addEventListener('click', ()=>changeMemberRole(m.id, el.dataset.removeRole, 'remove')));
  const rolePlus=document.getElementById('pfRolePlus');
  const roleMenu=document.getElementById('pfRoleMenu');
  if(rolePlus && roleMenu){
    rolePlus.addEventListener('click', (ev)=>{ ev.stopPropagation(); roleMenu.hidden=!roleMenu.hidden; });
    roleMenu.querySelectorAll('[data-add-role]').forEach(x=>x.addEventListener('click', ()=>changeMemberRole(m.id, x.dataset.addRole, 'add')));
    const closeMenu=(ev)=>{ if(roleMenu.hidden){ document.removeEventListener('click', closeMenu); return; } if(!ev.target.closest('#pfRoleMenu') && !ev.target.closest('#pfRolePlus')){ roleMenu.hidden=true; document.removeEventListener('click', closeMenu); } };
    document.addEventListener('click', closeMenu);
  }
}
function closeProfile(){ const p=document.getElementById('profilePop'); if(p){ p.hidden=true; p.innerHTML=''; } }

function isAtBottom(){ return (msgPane.scrollHeight - msgPane.scrollTop - msgPane.clientHeight) < 120; }
function captureAnchor(){
  const paneTop = msgPane.getBoundingClientRect().top;
  for(const el of msgList.querySelectorAll('.msg')){
    const r = el.getBoundingClientRect();
    if(r.bottom > paneTop + 4) return {id: el.dataset.msgId, delta: r.top - paneTop};
  }
  return null;
}
function restoreAnchor(a){
  if(!a) return;
  const el = [...msgList.querySelectorAll('.msg')].find(x=>x.dataset.msgId===a.id);
  if(!el) return;
  const paneTop = msgPane.getBoundingClientRect().top;
  const r = el.getBoundingClientRect();
  msgPane.scrollTop += (r.top - paneTop) - a.delta;
}
function rerenderPreserve(){
  const atBottom = isAtBottom();
  const anchor = atBottom ? null : captureAnchor();
  renderMessages(MESSAGES);
  if(atBottom) msgPane.scrollTop = msgPane.scrollHeight; else restoreAnchor(anchor);
}
async function refreshMessages(scrollBottom=false){
  if(!CURRENT_CHANNEL) return;
  const wasAtBottom = isAtBottom();
  const anchor = wasAtBottom ? null : captureAnchor();
  try{
    const res = await fetch('/api/messages?channel='+encodeURIComponent(CURRENT_CHANNEL), {headers:{'Accept':'application/json'}});
    const data = await res.json();
    if(!data.ok) return;
    MESSAGES = data.messages || [];
    NEXT_BEFORE = data.next_before || '';
    NEWEST_ID = MESSAGES.length ? MESSAGES[MESSAGES.length-1].id : null;
    mergeOptimisticReactions();
    renderMessages(MESSAGES);
    updateOlder();
    if(scrollBottom || wasAtBottom) msgPane.scrollTop = msgPane.scrollHeight;
    else restoreAnchor(anchor);
  }catch(e){}
}

function updateOlder(){
  let wrap = document.getElementById('loadOlderWrap');
  if(NEXT_BEFORE && MESSAGES.length){
    if(!wrap){ wrap=document.createElement('div'); wrap.id='loadOlderWrap'; wrap.style.padding='8px 16px'; wrap.innerHTML='<button id="loadOlderBtn" class="btn secondary small" type="button">Load older messages</button>'; msgList.parentNode.insertBefore(wrap, msgList); wrap.querySelector('button').addEventListener('click', loadOlder); }
  } else if(wrap){ wrap.remove(); }
}

async function loadOlder(){
  if(!CURRENT_CHANNEL || !NEXT_BEFORE) return;
  const btn = document.getElementById('loadOlderBtn'); if(btn) btn.disabled=true;
  try{
    const res = await fetch('/api/messages?channel='+encodeURIComponent(CURRENT_CHANNEL)+'&before='+encodeURIComponent(NEXT_BEFORE), {headers:{'Accept':'application/json'}});
    const data = await res.json();
    if(!data.ok){ toast(data.error||'Failed to load','err'); return; }
    NEXT_BEFORE = data.next_before || '';
    MESSAGES = (data.messages||[]).concat(MESSAGES);
    renderMessages(data.messages||[], true);
    updateOlder();
  }catch(e){ toast('Failed: '+e.message,'err'); }
  finally{ if(btn) btn.disabled=false; }
}

async function sendComposer(ev){
  ev.preventDefault();
  if(!CURRENT_CHANNEL) return false;
  const content=input.value;
  if(!content.trim() && !pendingFile){ focusInput(); return false; }
  const btn=document.getElementById('sendBtn'); btn.disabled=true;
  try{
    const fd=new FormData(); fd.append('channel_id', CURRENT_CHANNEL); fd.append('content', content);
    if(replyTo) fd.append('reply_to', replyTo.id);
    if(pendingFile) fd.append('file', pendingFile, pendingFile.name);
    const res=await fetch('/api/send-message',{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(data.ok){
      input.value=''; autoSize(); clearReply(); clearFile(); pendingFile=null;
      await refreshMessages(true);
    } else { toast(data.error||'Failed to send','err'); }
  }catch(e){ toast('Send failed: '+e.message,'err'); }
  finally{ btn.disabled=false; focusInput(); }
  return false;
}

const OPT_REACTIONS = {};
function optKey(mid, emoji){ return String(mid)+'|'+emoji; }
function mergeOptimisticReactions(){
  for(const key of Object.keys(OPT_REACTIONS)){
    const idx = key.indexOf('|');
    const mid = key.slice(0, idx), emoji = key.slice(idx+1);
    const m = MESSAGES.find(x=>String(x.id)===mid);
    if(!m) continue;
    const arr = m.reactions || (m.reactions=[]);
    const ex = arr.find(r=>r.emoji===emoji);
    if(ex){ if(ex.me){ delete OPT_REACTIONS[key]; } else { ex.me=true; ex.count=(ex.count||0)+1; } }
    else arr.push({emoji, count:1, me:true});
  }
}
async function quickReact(messageId, emoji){
  if(!CURRENT_CHANNEL) return;
  const key = optKey(messageId, emoji);
  const msg = MESSAGES.find(x=>String(x.id)===String(messageId));
  if(msg && !OPT_REACTIONS[key]){
    OPT_REACTIONS[key] = true;
    const arr = msg.reactions || (msg.reactions=[]);
    const ex = arr.find(r=>r.emoji===emoji);
    if(ex){ ex.me=true; ex.count=(ex.count||0)+1; } else arr.push({emoji, count:1, me:true});
    rerenderPreserve();
  }
  const fd=new FormData(); fd.append('channel_id',CURRENT_CHANNEL); fd.append('message_id',messageId); fd.append('emoji',emoji);
  try{
    const res=await fetch('/api/react',{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(data.ok){ await refreshMessages(false); }
    else { delete OPT_REACTIONS[key]; toast(data.error||'Failed','err'); await refreshMessages(false); }
  }catch(e){ delete OPT_REACTIONS[key]; toast('Reaction failed: '+e.message,'err'); await refreshMessages(false); }
  finally{ focusInput(); }
}

async function editMessage(messageId, oldContent){
  const content = await dcModal({title:'Edit message', input:{value: oldContent||'', multiline:true}, confirmText:'Save'});
  if(content===null) return;
  const fd=new FormData(); fd.append('channel_id',CURRENT_CHANNEL); fd.append('message_id',messageId); fd.append('content',content);
  try{
    const res=await fetch('/api/edit-message',{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(data.ok){ toast('Message edited','ok'); await refreshMessages(false); } else toast(data.error||'Failed','err');
  }catch(e){ toast('Edit failed: '+e.message,'err'); }
  finally{ focusInput(); }
}

async function deleteMessage(messageId){
  const ok = await dcModal({title:'Delete message', description:'Are you sure you want to delete this message? This cannot be undone.', confirmText:'Delete', danger:true});
  if(!ok) return;
  const fd=new FormData(); fd.append('channel_id',CURRENT_CHANNEL); fd.append('message_id',messageId);
  try{
    const res=await fetch('/api/delete-message',{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(data.ok){ toast('Message deleted','ok'); await refreshMessages(false); } else toast(data.error||'Failed','err');
  }catch(e){ toast('Delete failed: '+e.message,'err'); }
  finally{ focusInput(); }
}

async function pinMessage(messageId){
  const fd=new FormData(); fd.append('channel_id',CURRENT_CHANNEL); fd.append('message_id',messageId);
  try{
    const res=await fetch('/api/pin-message',{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','Accept':'application/json'}});
    const data=await res.json();
    if(data.ok) toast(data.notice||'Pinned','ok'); else toast(data.error||'Failed','err');
  }catch(e){ toast('Pin failed: '+e.message,'err'); }
  finally{ focusInput(); }
}

function copyText(text, label){
  const done=()=>toast((label||'Copied')+' to clipboard','ok');
  if(navigator.clipboard && window.isSecureContext){ navigator.clipboard.writeText(text).then(done).catch(()=>fallbackCopy(text,done)); }
  else fallbackCopy(text, done);
}
function fallbackCopy(text, done){ const ta=document.createElement('textarea'); ta.value=text; ta.style.position='fixed'; ta.style.opacity='0'; document.body.appendChild(ta); ta.select(); try{document.execCommand('copy'); done();}catch(e){toast('Copy failed','err')} ta.remove(); }

function setReply(msg){
  replyTo={id: msg.id, author: (msg.author && (msg.author.display_name||msg.author.name)) || 'Unknown', snippet: (msg.content||'').slice(0,120)};
  const bar=document.getElementById('replyBar');
  bar.hidden=false;
  bar.innerHTML = `Replying to <strong>${esc(replyTo.author)}</strong> <span style="opacity:.8;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(replyTo.snippet)}</span> <button type="button" class="iconbtn" id="cancelReply" style="margin-left:auto">✕</button>`;
  document.getElementById('cancelReply').addEventListener('click', clearReply);
  focusInput();
}
function clearReply(){ replyTo=null; const bar=document.getElementById('replyBar'); if(bar){ bar.hidden=true; bar.innerHTML=''; } }

function findMsg(id){ return MESSAGES.find(m=>String(m.id)===String(id)); }

function openCtx(x, y, msg){
  const isBot = String((msg.author||{}).id) === String(BOT_ID);
  const items = [];
  items.push(['reply',ICON.reply,'Reply']);
  items.push(['react',ICON.smile,'Add Reaction']);
  items.push(['sep']);
  if(isBot){ items.push(['edit',ICON.edit,'Edit Message']); items.push(['delete',ICON.trash,'Delete Message']); }
  items.push(['pin',ICON.pin,'Pin Message']);
  items.push(['sep']);
  items.push(['copy-text',ICON.copy,'Copy Text']);
  items.push(['copy-id',ICON.id,'Copy Message ID']);
  items.push(['copy-author',ICON.user,'Copy Author ID']);
  items.push(['copy-link',ICON.link,'Copy Message Link']);
  let html='';
  for(const it of items){
    if(it[0]==='sep'){ html+='<div class="ctx-sep"></div>'; continue; }
    const danger = it[0]==='delete' ? ' danger' : '';
    html += `<div class="ctx-item${danger}" data-act="${it[0]}"><span class="ci">${it[1]}</span>${it[2]}</div>`;
  }
  ctxMenu.innerHTML=html;
  ctxMenu.hidden=false;
  const r=ctxMenu.getBoundingClientRect();
  ctxMenu.style.left = Math.min(x, window.innerWidth - r.width - 8) + 'px';
  ctxMenu.style.top = Math.min(y, window.innerHeight - r.height - 8) + 'px';
  ctxMenu.onclick = (ev)=>{
    const item = ev.target.closest('.ctx-item'); if(!item) return;
    const act = item.dataset.act;
    closeCtx();
    if(act==='reply') setReply(msg);
    else if(act==='react') openEmoji('react', msg.id, x, y);
    else if(act==='edit') editMessage(msg.id, msg.content);
    else if(act==='delete') deleteMessage(msg.id);
    else if(act==='pin') pinMessage(msg.id);
    else if(act==='copy-text') copyText(msg.content||'', 'Message text');
    else if(act==='copy-id') copyText(String(msg.id), 'Message ID');
    else if(act==='copy-author') copyText(String((msg.author||{}).id||''), 'Author ID');
    else if(act==='copy-link') copyText(`https://discord.com/channels/${GUILD_ID}/${CURRENT_CHANNEL}/${msg.id}`, 'Message link');
  };
}
function closeCtx(){ ctxMenu.hidden=true; ctxMenu.innerHTML=''; }

/* emoji picker */
function buildEmojiPicker(){
  const cats=Object.keys(EMOJI);
  const tabs=document.getElementById('emojiTabs');
  const grid=document.getElementById('emojiGrid');
  tabs.innerHTML = cats.map((c,i)=>`<button type="button" class="emoji-tab${i===0?' active':''}" data-cat="${esc(c)}" title="${esc(c)}">${EMOJI[c][0][0]}</button>`).join('');
  function render(filter){
    filter=(filter||'').toLowerCase();
    let html='';
    for(const c of cats){
      const items=EMOJI[c].filter(([em,nm])=>!filter || nm.includes(filter));
      if(!items.length) continue;
      html += `<div class="emoji-cat">${esc(c)}</div><div class="emoji-items">` + items.map(([em,nm])=>`<button type="button" class="emoji-item" data-emoji="${esc(em)}" title="${esc(nm)}">${em}</button>`).join('') + '</div>';
    }
    grid.innerHTML = html || '<div class="muted" style="padding:16px">No emoji found</div>';
  }
  render('');
  document.getElementById('emojiSearch').addEventListener('input', (ev)=>render(ev.target.value));
  tabs.addEventListener('click', (ev)=>{
    const b=ev.target.closest('.emoji-tab'); if(!b) return;
    tabs.querySelectorAll('.emoji-tab').forEach(x=>x.classList.remove('active')); b.classList.add('active');
    const catEl=[...grid.querySelectorAll('.emoji-cat')].find(x=>x.textContent===b.dataset.cat);
    if(catEl) catEl.scrollIntoView({block:'start'});
  });
  grid.addEventListener('click', (ev)=>{
    const b=ev.target.closest('.emoji-item'); if(!b) return;
    const em=b.dataset.emoji;
    if(emojiMode==='react' && emojiTarget){ quickReact(emojiTarget, em); closeEmoji(); }
    else { insertAtCursor(em); closeEmoji(); focusInput(); }
  });
}
function openEmoji(mode, targetId, x, y){
  emojiMode=mode; emojiTarget=targetId||null;
  picker.hidden=false;
  const r=picker.getBoundingClientRect();
  picker.style.left = Math.max(8, Math.min(x!=null?x:(window.innerWidth-r.width-24), window.innerWidth-r.width-8)) + 'px';
  picker.style.top = Math.max(8, Math.min(y!=null?(y-r.height):(window.innerHeight-r.height-120), window.innerHeight-r.height-8)) + 'px';
  const s=document.getElementById('emojiSearch'); s.value=''; s.focus();
}
function closeEmoji(){ picker.hidden=true; emojiTarget=null; focusInput(); }
function insertAtCursor(text){
  const start=input.selectionStart||0, end=input.selectionEnd||0;
  input.value = input.value.slice(0,start)+text+input.value.slice(end);
  const pos=start+text.length; input.selectionStart=input.selectionEnd=pos; autoSize();
}

/* mention / channel autocomplete */
let mentionState={open:false, items:[], idx:0, kind:'@', start:0};
async function openMention(kind, query, startPos){
  mentionState={open:true, items:[], idx:0, kind, start:startPos, query};
  renderMention();
  if(kind==='@' && !MEMBERS.length) await loadMembers();
  if(!mentionState.open || mentionState.kind!==kind || mentionState.query!==query) return;
  const q=(query||'').toLowerCase();
  let items=[];
  if(kind==='@'){
    items = MEMBERS.filter(m=> !q || ((m.name||'')+' '+(m.username||'')+' '+(m.id||'')).toLowerCase().includes(q)).slice(0,10).map(m=>({label:m.name||m.username, sub:'@'+(m.username||''), insert:'<@'+m.id+'>', avatar:m.avatar_url, id:m.id}));
  } else {
    items = CHANNELS.filter(c=> !q || (c.name||'').toLowerCase().includes(q)).slice(0,10).map(c=>({label:c.name, sub:'channel', insert:'<#'+c.id+'>', id:c.id}));
  }
  mentionState.items=items; mentionState.idx=0; mentionState.open=items.length>0;
  renderMention();
}
function renderMention(){
  const pop=mentionPopup;
  if(!mentionState.open){ pop.hidden=true; pop.innerHTML=''; return; }
  pop.hidden=false;
  if(!mentionState.items.length){
    pop.innerHTML = `<div class="mention-item"><span class="meta">${mentionState.kind==='@' && !MEMBERS.length ? 'Loading members…' : 'No matches'}</span></div>`;
    return;
  }
  pop.innerHTML = mentionState.items.map((it,i)=>{
    const av = it.avatar ? `<img class="av" src="${esc(it.avatar)}" alt="">` : `<div class="av ph">${esc(((it.label||'?')[0]||'?').toUpperCase())}</div>`;
    return `<div class="mention-item${i===mentionState.idx?' active':''}" data-idx="${i}">${av}<div style="min-width:0"><div class="nm">${esc(it.label)}</div><div class="meta">${esc(it.sub)}</div></div></div>`;
  }).join('');
  pop.querySelectorAll('.mention-item').forEach(el=>{
    el.addEventListener('mousedown',(e)=>{ e.preventDefault(); pickMention(parseInt(el.dataset.idx,10)); });
  });
}
function pickMention(idx){
  const it=mentionState.items[idx]; if(!it) return;
  const pos=input.selectionStart||0;
  const before=input.value.slice(0, mentionState.start);
  const after=input.value.slice(pos);
  input.value = before + it.insert + ' ' + after;
  const np=(before+it.insert+' ').length;
  input.selectionStart=input.selectionEnd=np;
  mentionState.open=false; renderMention(); focusInput(); autoSize();
}
function closeMention(){ mentionState.open=false; renderMention(); }

function autoSize(){ if(!input) return; input.style.height='auto'; input.style.height=Math.min(input.scrollHeight, Math.floor(window.innerHeight*0.5))+'px'; }

let MEMBERS_LOADING = null;
async function loadMembers(){
  if(MEMBERS.length) return MEMBERS;
  if(MEMBERS_LOADING) return MEMBERS_LOADING;
  MEMBERS_LOADING = (async ()=>{
    try{
      const res=await fetch('/api/members',{headers:{'Accept':'application/json'}});
      const data=await res.json();
      if(data.ok) MEMBERS = data.members || [];
    }catch(e){}
    finally{ MEMBERS_LOADING = null; }
    return MEMBERS;
  })();
  return MEMBERS_LOADING;
}

async function switchChannel(id, name, topic){
  if(String(id)===String(CURRENT_CHANNEL)){ focusInput(); return; }
  CURRENT_CHANNEL=id; MESSAGES=[]; NEXT_BEFORE='';
  document.querySelectorAll('.ch-item[data-channel-id]').forEach(el=>el.classList.toggle('active', el.dataset.channelId===String(id)));
  document.getElementById('chanName').textContent=name;
  const topicEl=document.getElementById('chanTopic');
  if(topicEl){ topicEl.textContent=topic||''; topicEl.style.display=topic?'':'none'; }
  input.placeholder='Message '+CHAT_PREFIX+name;
  input.disabled=false; document.getElementById('sendBtn').disabled=false;
  history.pushState({}, '', BASE_PATH+'?channel='+encodeURIComponent(id));
  const svRoot=document.querySelector('.sv'); if(svRoot) svRoot.classList.add('mobile-chat');
  msgList.innerHTML='<div class="sv-empty">Loading…</div>';
  try{
    const res=await fetch('/api/messages?channel='+encodeURIComponent(id), {headers:{'Accept':'application/json'}});
    const data=await res.json();
    if(data.ok){ MESSAGES=data.messages||[]; NEXT_BEFORE=data.next_before||''; NEWEST_ID=MESSAGES.length?MESSAGES[MESSAGES.length-1].id:null; renderMessages(MESSAGES); updateOlder(); }
    else { msgList.innerHTML=`<div class="sv-empty">Failed to load: ${esc(data.error||'')}</div>`; }
  }catch(e){ msgList.innerHTML='<div class="sv-empty">Failed to load messages</div>'; }
  msgPane.scrollTop = msgPane.scrollHeight;
  focusInput();
}

/* wiring */
document.getElementById('composer').addEventListener('submit', sendComposer);
input.addEventListener('input', ()=>{
  autoSize();
  const pos=input.selectionStart||0;
  const upto=input.value.slice(0,pos);
  const m=upto.match(/(^|\s)([@#])([^\s@#]{0,32})$/);
  if(m){ const start=pos-(m[3].length)-1; openMention(m[2], m[3], start); }
  else closeMention();
});
input.addEventListener('keydown', (ev)=>{
  if(mentionState.open){
    if(ev.key==='ArrowDown'){ ev.preventDefault(); mentionState.idx=(mentionState.idx+1)%mentionState.items.length; renderMention(); return; }
    if(ev.key==='ArrowUp'){ ev.preventDefault(); mentionState.idx=(mentionState.idx-1+mentionState.items.length)%mentionState.items.length; renderMention(); return; }
    if(ev.key==='Enter'||ev.key==='Tab'){ ev.preventDefault(); pickMention(mentionState.idx); return; }
    if(ev.key==='Escape'){ ev.preventDefault(); closeMention(); return; }
  }
  if(ev.key==='Enter' && !ev.shiftKey){ ev.preventDefault(); document.getElementById('composer').requestSubmit(); }
});
input.addEventListener('blur', ()=>setTimeout(closeMention, 150));
input.addEventListener('click', ()=>setTimeout(()=>{ const pos=input.selectionStart||0; const upto=input.value.slice(0,pos); const m=upto.match(/(^|\s)([@#])([^\s@#]{0,32})$/); if(m) openMention(m[2], m[3], pos-m[3].length-1); },0));

msgList.addEventListener('contextmenu', (ev)=>{
  const msgEl=ev.target.closest('.msg'); if(!msgEl) return;
  ev.preventDefault();
  const msg=findMsg(msgEl.dataset.msgId); if(!msg) return;
  openCtx(ev.clientX, ev.clientY, msg);
});
msgList.addEventListener('click', (ev)=>{
  const reaction=ev.target.closest('.reaction');
  if(reaction){ quickReact(reaction.dataset.msg, reaction.dataset.emoji); return; }
  const comp=ev.target.closest('[data-comp]');
  if(comp){ toast('This component only works inside Discord.','warn'); return; }
  const tool=ev.target.closest('.msg-tool'); if(!tool) return;
  const msgEl=ev.target.closest('.msg'); if(!msgEl) return;
  const msg=findMsg(msgEl.dataset.msgId); if(!msg) return;
  const act=tool.dataset.act;
  const r=tool.getBoundingClientRect();
  if(act==='react') openEmoji('react', msg.id, r.left-300, r.bottom+8);
  else if(act==='reply') setReply(msg);
  else if(act==='more') openCtx(r.left, r.bottom+4, msg);
});
document.addEventListener('click', (ev)=>{
  if(!ev.target.closest('#ctxMenu') && !ev.target.closest('.msg-tool')) closeCtx();
  if(!ev.target.closest('#emojiPicker') && !ev.target.closest('.msg-tool') && !ev.target.closest('#emojiBtn') && !ev.target.closest('#ctxMenu')) closeEmoji();
  if(!ev.target.closest('#mentionPopup') && !ev.target.closest('#composerInput')) closeMention();
  if(!ev.target.closest('#profilePop') && !ev.target.closest('[data-profile]')) closeProfile();
  if(!ev.target.closest('#rolePop') && !ev.target.closest('[data-role]')) closeRole();
  const chMention=ev.target.closest('[data-channel-mention]');
  if(chMention){ ev.preventDefault(); const id=chMention.dataset.channelMention; const el=document.querySelector(`.ch-item[data-channel-id="${id}"]`); switchChannel(id, el?el.dataset.name:'', el?el.dataset.topic:''); return; }
  const roleEl=ev.target.closest('[data-role]');
  if(roleEl){ ev.preventDefault(); const rr=roleEl.getBoundingClientRect(); openRole(roleEl.dataset.role, rr.left, rr.bottom+6); return; }
  const pf=ev.target.closest('[data-profile]');
  if(pf){ const r=pf.getBoundingClientRect(); openProfile(pf.dataset.profile, r.left, r.bottom+6); }
});
document.addEventListener('keydown', (ev)=>{ if(ev.key==='Escape'){ closeCtx(); closeEmoji(); closeMention(); closeProfile(); closeRole(); } });
msgPane.addEventListener('click', (ev)=>{ if(ev.target.closest('button,a,input,textarea,select')) return; focusInput(); });
document.getElementById('emojiBtn').addEventListener('click', (ev)=>{ const r=ev.target.getBoundingClientRect(); if(!picker.hidden){ closeEmoji(); } else openEmoji('composer', null, r.left-320, window.innerHeight-r.bottom-120); });
document.getElementById('plusBtn').addEventListener('click', ()=>document.getElementById('fileInput').click());
document.getElementById('fileInput').addEventListener('change', (ev)=>{
  const f=ev.target.files[0];
  if(!f){ pendingFile=null; document.getElementById('fileChip').innerHTML=''; return; }
  if(f.size > 8*1024*1024){ toast('File too large (max 8MB)','err'); ev.target.value=''; return; }
  pendingFile=f;
  document.getElementById('fileChip').innerHTML=`<div class="file-chip">📎 ${esc(f.name)} <span class="muted">(${(f.size/1024).toFixed(0)} KB)</span> <button type="button" id="clearFile">✕</button></div>`;
  document.getElementById('clearFile').addEventListener('click', clearFile);
  focusInput();
});
function clearFile(){ pendingFile=null; const fi=document.getElementById('fileInput'); if(fi) fi.value=''; const fc=document.getElementById('fileChip'); if(fc) fc.innerHTML=''; }
document.querySelectorAll('.ch-item[data-channel-id]').forEach(el=>{
  el.addEventListener('click', (ev)=>{ ev.preventDefault(); switchChannel(el.dataset.channelId, el.dataset.name||'', el.dataset.topic||''); });
});
window.addEventListener('popstate', ()=>{ const p=new URLSearchParams(location.search).get('channel'); if(p){ const el=document.querySelector(`.ch-item[data-channel-id="${p}"]`); switchChannel(p, el?el.dataset.name:'', el?el.dataset.topic:''); } });
document.getElementById('refreshBtn').addEventListener('click', ()=>{ refreshMessages(false); toast('Messages refreshed','ok'); });



/* role popover */
function openRole(roleId, x, y){
  const role = ROLE_MAP[String(roleId)] || {name:'Role', color:'#5865f2'};
  const users = Object.values(MEMBER_MAP).filter(m => (m.roles||[]).some(r=>String(r.id)===String(roleId)));
  const pop = document.getElementById('rolePop');
  const color = (role.color && role.color!=='#000000') ? role.color : '#5865f2';
  const rows = users.slice(0,100).map(m=>{
    const av = m.avatar_url ? `<img class="av" src="${esc(m.avatar_url)}" alt="">` : `<div class="av ph">${esc(((m.name||'?')[0]||'?').toUpperCase())}</div>`;
    return `<div class="role-user" data-profile="${esc(m.id)}">${av}<span class="nm">${esc(m.name||m.username||m.id)}</span></div>`;
  }).join('');
  pop.innerHTML = `<div class="role-head"><span class="role-dot" style="background:${esc(color)}"></span><span class="role-title">@${esc(role.name)}</span><span class="role-count">${users.length} member(s)</span><button type="button" class="pf-close" id="roleClose">✕</button></div><div class="role-list">${rows || '<div class="muted" style="padding:8px">No members have this role.</div>'}</div>`;
  pop.hidden=false;
  const r=pop.getBoundingClientRect();
  pop.style.left = Math.max(8, Math.min(x!=null?x:window.innerWidth-r.width-24, window.innerWidth-r.width-8)) + 'px';
  pop.style.top = Math.max(8, Math.min(y!=null?y:80, window.innerHeight-r.height-8)) + 'px';
  document.getElementById('roleClose').addEventListener('click', closeRole);
}
function closeRole(){ const p=document.getElementById('rolePop'); if(p){ p.hidden=true; p.innerHTML=''; } }

/* media viewer */
let mvScale=1, mvX=0, mvY=0, mvDrag=null;
function openMedia(url, name){
  const v=document.getElementById('mediaViewer');
  const img=document.getElementById('mediaViewerImg');
  img.src=url; img.alt=name||'';
  document.getElementById('mediaViewerName').textContent=name||'';
  document.getElementById('mediaViewerDl').href=url;
  mvScale=1; mvX=0; mvY=0; applyMv();
  v.hidden=false;
}
function closeMedia(){ const v=document.getElementById('mediaViewer'); v.hidden=true; const img=document.getElementById('mediaViewerImg'); img.src=''; }
function applyMv(){ const img=document.getElementById('mediaViewerImg'); if(!img) return; img.style.transform=`translate(${mvX}px,${mvY}px) scale(${mvScale})`; }
function mvZoom(delta){ mvScale=Math.min(8, Math.max(.2, mvScale+delta)); applyMv(); }
document.addEventListener('click', (ev)=>{
  const media=ev.target.closest('[data-media]');
  if(media){ ev.preventDefault(); openMedia(media.dataset.media, media.dataset.mediaName||''); return; }
  if(ev.target.closest('#mediaViewer')) return;
});
document.addEventListener('keydown', (ev)=>{ if(ev.key==='Escape') closeMedia(); });

/* realtime updates via the bot's gateway connection (SSE) */
let EVENTS_OK=false;
let EVENTS_SOURCE=null;
function presenceColor(s){ return {online:'#23a55a', idle:'#f0b232', dnd:'#f23f43'}[s] || '#80848e'; }
function voiceRow(vm){
  const av = vm.avatar_url ? `<img class="v-av" src="${esc(vm.avatar_url)}" alt="">` : `<div class="v-av ph">${esc(((vm.display_name||vm.name||'?')[0]||'?').toUpperCase())}</div>`;
  let flags='';
  if(vm.self_mute||vm.mute) flags += `<span class="vm-ic" title="Muted">${ICON['mic-off']}</span>`;
  if(vm.self_deaf||vm.deaf) flags += `<span class="vm-ic" title="Deafened">${ICON['headset-off']}</span>`;
  if(vm.camera) flags += `<span class="vm-ic" title="Camera on">${ICON.video}</span>`;
  const live = vm.streaming ? '<span class="live-pill">LIVE</span>' : '';
  return `<div class="voice-member" data-profile="${esc(vm.id)}" title="${esc(vm.name||'')}">${av}<span class="vm-name">${esc(vm.display_name||vm.name||'')}</span>${live}<span class="vm-flags">${flags}</span></div>`;
}
function applyVoice(channelId, members){
  const box=document.querySelector(`.voice-members[data-vm-channel="${channelId}"]`);
  if(box) box.innerHTML=(members||[]).map(voiceRow).join('');
}
function applyPresence(userId, status){
  document.querySelectorAll(`[data-member-id="${userId}"] .presence-dot`).forEach(d=>{ d.style.background=presenceColor(status); });
  const m=MEMBER_MAP[String(userId)]; if(m) m.presence=status;
  const pf=document.getElementById('profilePop');
  if(pf && !pf.hidden && pf.dataset.userId===String(userId)){ const d=pf.querySelector('.pf-avwrap .presence-dot'); if(d) d.style.background=presenceColor(status); }
}
function applyEvent(ev){
  let d; try{ d=JSON.parse(ev.data); }catch(e){ return; }
  if(d.type==='message_create'){
    if(String(d.channel_id)!==String(CURRENT_CHANNEL)) return;
    if(MESSAGES.some(m=>String(m.id)===String(d.message.id))) return;
    const atBottom=isAtBottom();
    const seedPrev=MESSAGES[MESSAGES.length-1]||null;
    const seedDay=seedPrev?String(seedPrev.created_at||'').slice(0,10):'';
    const built=buildMessagesHtml([d.message], seedPrev, seedDay);
    MESSAGES.push(d.message); byIdGlobal[d.message.id]=d.message; NEWEST_ID=d.message.id;
    msgList.insertAdjacentHTML('beforeend', built.html);
    if(atBottom) msgPane.scrollTop=msgPane.scrollHeight;
  } else if(d.type==='message_update'){
    if(String(d.channel_id)!==String(CURRENT_CHANNEL)) return;
    const idx=MESSAGES.findIndex(m=>String(m.id)===String(d.message.id));
    if(idx<0) return;
    MESSAGES[idx]={...MESSAGES[idx], ...d.message};
    byIdGlobal[d.message.id]=MESSAGES[idx];
    rerenderPreserve();
  } else if(d.type==='message_delete'){
    if(String(d.channel_id)!==String(CURRENT_CHANNEL)) return;
    const idx=MESSAGES.findIndex(m=>String(m.id)===String(d.message_id));
    if(idx<0) return;
    MESSAGES[idx]={...MESSAGES[idx], ...(d.message||{}), deleted:true};
    byIdGlobal[d.message_id]=MESSAGES[idx];
    rerenderPreserve();
  } else if(d.type==='reaction_update'){
    if(String(d.channel_id)!==String(CURRENT_CHANNEL)) return;
    const m=MESSAGES.find(x=>String(x.id)===String(d.message_id));
    if(!m) return;
    m.reactions=d.reactions||[];
    try{ mergeOptimisticReactions(); }catch(e){}
    rerenderPreserve();
  } else if(d.type==='voice'){
    applyVoice(d.channel_id, d.members);
  } else if(d.type==='presence'){
    applyPresence(d.user_id, d.status);
  } else if(d.type==='member_update'){
    const m=d.member||{};
    const cur=MEMBER_MAP[String(m.id)]||{};
    MEMBER_MAP[String(m.id)]={...cur,...m};
    if(m.presence) applyPresence(m.id,m.presence);
  }
}
function connectEvents(){
  if(!window.EventSource) return;
  EVENTS_SOURCE=new EventSource('/events');
  EVENTS_SOURCE.addEventListener('open', ()=>{ EVENTS_OK=true; refreshMessages(false); loadLive(); });
  EVENTS_SOURCE.addEventListener('error', ()=>{ EVENTS_OK=false; });
  for(const type of ['message_create','message_update','message_delete','reaction_update','voice','presence','member_update']){
    EVENTS_SOURCE.addEventListener(type, applyEvent);
  }
}
async function loadLive(){
  try{
    const res=await fetch('/api/live',{headers:{'Accept':'application/json'}});
    const data=await res.json();
    if(!data.ok) return;
    for(const [cid, members] of Object.entries(data.voice||{})) applyVoice(cid, members);
    for(const [uid, status] of Object.entries(data.presence||{})) applyPresence(uid, status);
  }catch(e){}
}

const backBtn=document.getElementById('backBtn');
if(backBtn) backBtn.addEventListener('click', ()=>{ const root=document.querySelector('.sv'); if(root) root.classList.remove('mobile-chat'); });
if(new URLSearchParams(location.search).get('channel')){ const root=document.querySelector('.sv'); if(root) root.classList.add('mobile-chat'); }

buildEmojiPicker();
renderMessages(MESSAGES);
updateOlder();
msgPane.scrollTop = msgPane.scrollHeight;
focusInput();
loadMembers();
connectEvents();
loadLive();
// Fallback only: if the realtime stream is unavailable, reconcile slowly.
setInterval(()=>{ if(!EVENTS_OK && document.visibilityState==='visible') pollNew(); }, 20000);
setInterval(()=>{ if(document.visibilityState==='visible') loadLive(); }, 60000);

/* media viewer wiring */
(function(){
  const v=document.getElementById('mediaViewer');
  if(!v) return;
  v.querySelector('.mv-close').addEventListener('click', closeMedia);
  v.addEventListener('click', (ev)=>{ if(ev.target===v || ev.target.classList.contains('mv-stage')) closeMedia(); });
  v.querySelector('.mv-zoom-in').addEventListener('click', (ev)=>{ ev.stopPropagation(); mvZoom(.25); });
  v.querySelector('.mv-zoom-out').addEventListener('click', (ev)=>{ ev.stopPropagation(); mvZoom(-.25); });
  v.addEventListener('wheel', (ev)=>{ ev.preventDefault(); mvZoom(ev.deltaY<0 ? .2 : -.2); }, {passive:false});
  const img=document.getElementById('mediaViewerImg');
  img.addEventListener('dblclick', (ev)=>{ ev.stopPropagation(); mvScale=1; mvX=0; mvY=0; applyMv(); });
  img.addEventListener('mousedown', (ev)=>{ mvDrag={x:ev.clientX-mvX, y:ev.clientY-mvY}; ev.preventDefault(); });
  window.addEventListener('mousemove', (ev)=>{ if(!mvDrag) return; mvX=ev.clientX-mvDrag.x; mvY=ev.clientY-mvDrag.y; applyMv(); });
  window.addEventListener('mouseup', ()=>{ mvDrag=null; });
})();
"""
