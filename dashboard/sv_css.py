SV_CSS = r"""
.sv{display:flex;height:100vh;min-height:0;background:#313338;overflow:hidden;color:#dbdee1}
/* leftmost rail: collapsed dashboard nav */
.rail{width:72px;flex:0 0 72px;background:#1e1f22;display:flex;flex-direction:column;align-items:center;gap:8px;padding:10px 0;overflow-y:auto;scrollbar-width:none}
.rail::-webkit-scrollbar{display:none}
.rail .rail-sep{height:2px;width:32px;background:#35373c;border-radius:2px;flex:0 0 auto}
.rail .srv-ic{width:48px;height:48px;border-radius:16px;background:#313338;display:flex;align-items:center;justify-content:center;color:#f2f3f5;font-weight:700;font-size:15px;overflow:hidden;transition:border-radius .15s,background .15s;flex:0 0 auto;text-decoration:none}
.rail .srv-ic img{width:100%;height:100%;object-fit:cover}
.rail .srv-ic:hover,.rail .srv-ic.active{background:#5865f2;color:#fff;border-radius:12px}
.rail .srv-ic.active{background:#5865f2}
.rail .nav-ic{width:48px;height:48px;border-radius:16px;background:#313338;display:flex;align-items:center;justify-content:center;font-size:20px;color:#dbdee1;text-decoration:none;transition:border-radius .15s,background .15s;position:relative;flex:0 0 auto}
.rail .nav-ic:hover{background:#5865f2;border-radius:12px;color:#fff}
.rail .nav-ic.active{background:#5865f2;border-radius:12px;color:#fff}
.rail .nav-ic.active:before{content:'';position:absolute;left:-12px;top:50%;transform:translateY(-50%);width:4px;height:24px;border-radius:0 4px 4px 0;background:#fff}
.rail .rail-spacer{flex:1 1 auto;min-height:8px}
.rail .rail-user{width:36px;height:36px;border-radius:50%;background:#5865f2;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:13px;text-decoration:none;flex:0 0 auto;overflow:hidden}
.rail .rail-user img{width:100%;height:100%;object-fit:cover}
.rail .rail-logout{font-size:16px;color:#949ba4}
/* channel sidebar */
.channels{width:240px;flex:0 0 240px;background:#2b2d31;display:flex;flex-direction:column;min-width:0}
.ch-head{height:48px;flex:0 0 48px;display:flex;align-items:center;justify-content:space-between;padding:0 16px;font-weight:700;color:#f2f3f5;border-bottom:1px solid #1f2023;box-shadow:0 1px 0 rgba(0,0,0,.2);white-space:nowrap;overflow:hidden}
.ch-list{flex:1 1 auto;overflow-y:auto;padding:0 8px 16px 8px}
.ch-cat{display:flex;align-items:center;justify-content:space-between;padding:16px 8px 4px 8px;font-size:12px;font-weight:700;color:#949ba4;text-transform:uppercase;letter-spacing:.02em}
.ch-item{display:flex;align-items:center;gap:6px;padding:6px 8px;border-radius:6px;color:#949ba4;cursor:pointer;font-size:15px;font-weight:500;line-height:20px;text-decoration:none}
.ch-item:hover{background:#35373c;color:#dbdee1;text-decoration:none}
.ch-item.active{background:#404249;color:#f2f3f5}
.ch-item.voice{opacity:.8}
.ch-hash{color:#80848e;font-size:20px;width:20px;text-align:center;flex:0 0 20px;line-height:20px;font-weight:500}
.ch-item.voice .ch-hash{font-size:16px}
/* chat */
.chat{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;background:#313338}
.chat-head{height:48px;flex:0 0 48px;display:flex;align-items:center;padding:0 16px;border-bottom:1px solid #26272b;box-shadow:0 1px 0 rgba(0,0,0,.2);gap:8px;min-width:0}
.chat-head .hash{color:#80848e;font-size:24px;font-weight:500;line-height:1}
.chat-name{font-weight:700;color:#f2f3f5;white-space:nowrap}
.chat-topic{color:#949ba4;font-size:14px;border-left:1px solid #3f4147;padding-left:10px;margin-left:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.chat-tools{margin-left:auto;display:flex;gap:2px;align-items:center;flex:0 0 auto}
.msgs{flex:1 1 auto;overflow-y:auto;overflow-x:hidden;padding:16px 0 8px 0;scrollbar-color:#1a1b1e transparent}
.msgs::-webkit-scrollbar{width:8px}.msgs::-webkit-scrollbar-thumb{background:#1a1b1e;border-radius:4px}
.msg{display:flex;gap:16px;padding:2px 16px;margin-top:12px;position:relative}
.msg:hover{background:#2e3035}
.msg.compact{margin-top:0;padding-top:0;padding-bottom:0}
.msg.compact .msg-av{visibility:hidden;height:0;margin:0}
.msg-av{width:40px;height:40px;border-radius:50%;background:#5865f2;flex:0 0 40px;margin-top:2px;object-fit:cover}
.msg-av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700}
.msg-main{min-width:0;flex:1}
.msg-head{display:flex;align-items:baseline;gap:8px}
.msg-name{font-weight:500;color:#f2f3f5;font-size:16px;line-height:1.375}
.msg-bot-tag{background:#5865f2;color:#fff;font-size:10px;font-weight:600;padding:1px 4px;border-radius:3px;line-height:12px;text-transform:uppercase;margin-left:2px;align-self:center}
.msg-time{font-size:12px;color:#949ba4}
.msg-body{color:#dbdee1;font-size:15px;line-height:1.375;white-space:pre-wrap;word-wrap:break-word;margin-top:2px}
.msg-reply{display:flex;align-items:center;gap:6px;font-size:13px;color:#b5bac1;margin-top:4px;padding-left:2px}
.msg-reply .curve{color:#4e5058}
.msg-tools{position:absolute;top:-14px;right:16px;display:none;gap:2px;background:#313338;border:1px solid #26272b;border-radius:8px;padding:2px;box-shadow:0 4px 10px rgba(0,0,0,.2);z-index:3}
.msg:hover .msg-tools{display:flex}
.msg-tools .iconbtn{width:30px;height:30px;font-size:16px;border-radius:6px}
.sv-date{display:flex;align-items:center;gap:12px;margin:16px 16px 8px 16px;color:#949ba4;font-size:12px;font-weight:600}
.sv-date:before,.sv-date:after{content:'';height:1px;background:#3f4147;flex:1}
.sv-welcome{padding:24px 16px 8px 16px;display:flex;align-items:center;gap:16px}
.sv-welcome .wc{width:64px;height:64px;border-radius:50%;background:#41434a;display:flex;align-items:center;justify-content:center;font-size:36px;color:#dbdee1;flex:0 0 64px}
.sv-welcome h2{color:#f2f3f5;margin:0 0 4px;font-size:30px}
.sv-welcome p{color:#b5bac1;margin:0;font-size:15px}
.sv-empty{padding:32px 16px;color:#b5bac1}
/* composer */
.composer-wrap{flex:0 0 auto;padding:0 16px 20px 16px;position:relative}
.reply-bar{display:flex;align-items:center;justify-content:space-between;gap:8px;background:#2b2d31;border-radius:8px 8px 0 0;padding:8px 12px;font-size:13px;color:#b5bac1;margin-bottom:-2px}
.reply-bar strong{color:#f2f3f5}
.composer{background:#383a40;border-radius:8px;display:flex;align-items:flex-end;gap:0;padding:0 12px;min-height:44px}
.plus{background:transparent;border:none;color:#b5bac1;font-size:24px;cursor:pointer;padding:8px 6px;border-radius:6px;line-height:1;align-self:center}
.plus:hover{color:#f2f3f5}
.composer-input-wrap{flex:1;display:flex;align-items:flex-end;min-width:0}
.composer-input{flex:1;background:transparent;border:none;box-shadow:none;color:#dbdee1;font-size:15px;line-height:22px;padding:11px 4px;resize:none;max-height:50vh;min-height:44px;outline:none;font-family:inherit}
.composer-input::placeholder{color:#6d6f78}
.composer-input:focus{box-shadow:none}
.emoji-btn{background:transparent;border:none;color:#b5bac1;font-size:20px;cursor:pointer;padding:8px 4px;align-self:center;border-radius:6px}
.emoji-btn:hover{color:#f0b232}
.send-btn{background:transparent;border:none;color:#b5bac1;font-size:18px;cursor:pointer;padding:8px 4px;align-self:center;border-radius:6px}
.send-btn:hover{color:#5865f2}
.composer-hint{color:#949ba4;font-size:12px;margin-top:6px;padding:0 4px}
.file-chip{display:inline-flex;align-items:center;gap:8px;background:#2b2d31;border-radius:8px;padding:6px 10px;margin-bottom:8px;font-size:13px;color:#dbdee1}
.file-chip button{background:transparent;border:none;color:#b5bac1;cursor:pointer;font-size:14px}
/* member list */
.members{width:240px;flex:0 0 240px;background:#2b2d31;overflow-y:auto;padding:8px 8px 16px 8px}
.mem-group{padding:16px 8px 4px 8px;font-size:12px;font-weight:700;color:#949ba4;text-transform:uppercase;letter-spacing:.02em}
.member{display:flex;align-items:center;gap:10px;padding:6px 8px;border-radius:6px;color:#949ba4;cursor:default}
.member:hover{background:#35373c;color:#dbdee1}
.member .av{width:32px;height:32px;border-radius:50%;background:#5865f2;flex:0 0 32px;object-fit:cover}
.member .av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;font-weight:700}
.member .name{font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.member .sub{font-size:12px;color:#949ba4;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* context menu */
.ctx-menu{position:fixed;z-index:500;background:#111214;border:1px solid #26272b;border-radius:8px;padding:6px;min-width:210px;box-shadow:0 8px 16px rgba(0,0,0,.4)}
.ctx-item{display:flex;align-items:center;gap:10px;padding:8px 10px;border-radius:4px;color:#dbdee1;font-size:14px;cursor:pointer;white-space:nowrap}
.ctx-item:hover{background:#5865f2;color:#fff}
.ctx-item.danger{color:#f23f43}.ctx-item.danger:hover{background:#da373c;color:#fff}
.ctx-item .ci{width:18px;text-align:center;flex:0 0 18px}
.ctx-sep{height:1px;background:#26272b;margin:4px 0}
/* emoji picker */
.emoji-picker{position:fixed;z-index:600;width:360px;max-width:calc(100vw - 32px);height:420px;max-height:70vh;background:#2b2d31;border-radius:10px;box-shadow:0 12px 28px rgba(0,0,0,.5);display:flex;flex-direction:column;overflow:hidden}
.emoji-search{padding:10px;flex:0 0 auto}
.emoji-search input{background:#1e1f22;border-radius:6px;padding:8px 10px;font-size:14px}
.emoji-tabs{display:flex;gap:2px;padding:0 8px;border-bottom:1px solid #1f2023;flex:0 0 auto;overflow-x:auto}
.emoji-tab{background:transparent;border:none;color:#949ba4;font-size:18px;padding:8px 8px;cursor:pointer;border-bottom:2px solid transparent}
.emoji-tab.active{color:#f2f3f5;border-bottom-color:#5865f2}
.emoji-grid{flex:1 1 auto;overflow-y:auto;padding:8px 10px}
.emoji-cat{font-size:12px;font-weight:700;color:#949ba4;text-transform:uppercase;margin:10px 0 6px}
.emoji-items{display:grid;grid-template-columns:repeat(9,1fr);gap:2px}
.emoji-item{font-size:22px;line-height:1;padding:6px;border:none;background:transparent;border-radius:6px;cursor:pointer}
.emoji-item:hover{background:#404249}
/* adaptive */
@media(max-width:1100px){.members{display:none}}
@media(max-width:900px){.channels{width:72px;flex-basis:72px}.ch-head .ch-title{display:none}.ch-item span:not(.ch-hash){display:none}.ch-item{justify-content:center;padding:8px}.ch-cat{display:none}.chat-topic{display:none}}
"""
SV_CSS += r"""
.mention-popup{position:absolute;left:16px;right:16px;bottom:100%;margin-bottom:8px;background:#2b2d31;border-radius:8px;box-shadow:0 12px 28px rgba(0,0,0,.5);max-height:280px;overflow-y:auto;z-index:40}
.mention-item{display:flex;align-items:center;gap:10px;padding:8px 10px;cursor:pointer;border-radius:6px}
.mention-item:hover,.mention-item.active{background:#404249}
.mention-item .av{width:28px;height:28px;border-radius:50%;background:#5865f2;flex:0 0 28px;object-fit:cover}
.mention-item .av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;font-weight:700}
.mention-item .nm{color:#f2f3f5;font-size:14px}
.mention-item .meta{color:#b5bac1;font-size:12px}
"""
SV_CSS += r"""
[hidden]{display:none !important}
.emoji-img{width:20px;height:20px;vertical-align:-4px;object-fit:contain}
.msg-attach-img{max-width:min(480px,100%);max-height:400px;border-radius:8px;display:block;object-fit:contain}
.msg-edited{font-size:11px;color:#949ba4;margin-left:2px}
.sticker-chip{display:inline-block;background:#2b2d31;border:1px solid #3f4147;border-radius:8px;padding:10px 14px;margin-top:6px;color:#dbdee1}
/* embeds */
.embed{position:relative;margin-top:6px;max-width:520px;background:#2b2d31;border-radius:4px;border-left:4px solid #5865f2;padding:10px 14px 14px 12px;overflow:hidden}
.embed-author{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:#f2f3f5;margin-bottom:6px}
.embed-author img{width:22px;height:22px;border-radius:50%;object-fit:cover}
.embed-title{display:block;font-size:16px;font-weight:600;color:#f2f3f5;margin-bottom:4px;text-decoration:none}
a.embed-title:hover{text-decoration:underline;color:#00a8fc}
.embed-desc{font-size:14px;color:#dbdee1;white-space:pre-wrap;line-height:1.375}
.embed-fields{display:flex;flex-wrap:wrap;gap:8px 16px;margin-top:8px}
.embed-field{flex:1 1 100%;min-width:0}
.embed-field.inline{flex:1 1 30%;min-width:120px}
.embed-field-name{font-size:14px;font-weight:700;color:#f2f3f5;margin-bottom:2px}
.embed-field-value{font-size:14px;color:#dbdee1;white-space:pre-wrap}
.embed-thumb{float:right;max-width:80px;max-height:80px;border-radius:4px;margin:0 0 8px 12px;object-fit:contain}
.embed-image{max-width:100%;max-height:300px;border-radius:4px;margin-top:8px;display:block;object-fit:contain}
.embed-footer{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12px;color:#b5bac1}
.embed-footer img{width:20px;height:20px;border-radius:50%;object-fit:cover}
/* components */
.components{margin-top:8px;display:flex;flex-direction:column;gap:8px}
.action-row{display:flex;gap:8px;flex-wrap:wrap}
.dc-btn{border:none;border-radius:3px;padding:8px 16px;font-size:14px;font-weight:500;color:#fff;cursor:pointer;display:inline-flex;align-items:center;gap:8px;min-height:32px}
.dc-btn.primary{background:#5865f2}.dc-btn.secondary{background:#4e5058}.dc-btn.success{background:#248046}.dc-btn.danger{background:#da373c}.dc-btn.link{background:#4e5058;text-decoration:none}
.dc-btn:hover{filter:brightness(1.12)}.dc-btn:disabled{opacity:.5;cursor:not-allowed}
.dc-btn .ext{font-size:12px;opacity:.8}.btn-emoji .emoji-img{width:18px;height:18px}
.dc-select{background:#1e1f22;color:#dbdee1;border-radius:3px;border:none;padding:8px 12px;display:inline-flex;align-items:center;justify-content:space-between;gap:24px;min-width:220px;cursor:pointer;font-size:14px}
.dc-select .chev{color:#b5bac1}
/* reactions */
.reactions{display:flex;gap:4px;flex-wrap:wrap;margin-top:6px}
.reaction{display:inline-flex;align-items:center;gap:5px;background:#2b2d31;border:1px solid transparent;border-radius:8px;padding:2px 8px;color:#dbdee1;cursor:pointer;font-size:14px;line-height:20px}
.reaction:hover{background:#35373c}
.reaction.me{background:rgba(88,101,242,.15);border-color:#5865f2;color:#c9cdfb}
.reaction .count{font-size:12px;font-weight:600;color:#b5bac1}
/* presence */
.presence-dot{width:10px;height:10px;border-radius:50%;display:inline-block;border:2px solid #2b2d31;flex:0 0 auto}
.member .avwrap{position:relative;flex:0 0 32px;width:32px;height:32px}
.member .avwrap .presence-dot{position:absolute;right:-2px;bottom:-2px}
/* profile popout */
.profile-pop{position:fixed;z-index:550;width:320px;background:#232428;border-radius:10px;box-shadow:0 12px 28px rgba(0,0,0,.5);overflow:hidden}
.pf-banner{height:72px;position:relative}
.pf-close{position:absolute;top:8px;right:8px;background:rgba(0,0,0,.35);border:none;color:#fff;border-radius:50%;width:24px;height:24px;cursor:pointer;font-size:12px}
.pf-body{padding:0 14px 14px 14px}
.pf-avwrap{margin-top:-36px;position:relative;display:inline-block}
.pf-av{width:72px;height:72px;border-radius:50%;border:6px solid #232428;background:#5865f2;object-fit:cover;display:block}
.pf-av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:26px}
.pf-avwrap .presence-dot{position:absolute;right:6px;bottom:6px;width:16px;height:16px;border-width:3px;border-color:#232428}
.pf-names{margin-top:6px}
.pf-display{font-size:20px;font-weight:700;color:#f2f3f5}
.pf-username{font-size:14px;color:#b5bac1}
.pf-section{margin-top:12px;font-size:14px;color:#dbdee1}
.pf-label{font-size:11px;font-weight:700;text-transform:uppercase;color:#949ba4;margin-bottom:4px}
.pf-roles{display:flex;flex-wrap:wrap;gap:4px;margin-top:4px}
.role-chip{display:inline-flex;align-items:center;gap:5px;background:#2b2d31;border:1px solid #4e5058;border-radius:4px;padding:2px 6px;font-size:12px;color:#dbdee1}
.role-chip .dot{width:10px;height:10px;border-radius:50%}
.pf-meta{display:flex;flex-direction:column;gap:6px;font-size:13px;color:#dbdee1}
.pf-actions{display:flex;gap:8px;margin-top:14px}
"""
SV_CSS += r"""
/* voice members nested under their channel */
.voice-member{display:flex;align-items:center;gap:8px;padding:4px 8px 4px 32px;border-radius:6px;color:#949ba4;font-size:13px;line-height:18px;cursor:pointer;min-width:0}
.voice-member:hover{background:#35373c;color:#dbdee1}
.voice-member .v-av{width:22px;height:22px;border-radius:50%;background:#5865f2;flex:0 0 22px;object-fit:cover}
.voice-member .v-av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-size:10px;font-weight:700}
.voice-member .vm-name{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;flex:1 1 auto}
.voice-member .vm-flags{flex:0 0 auto;font-size:11px;letter-spacing:1px;opacity:.9}
@media(max-width:900px){.voice-member{padding-left:8px;justify-content:center}.voice-member .vm-name,.voice-member .vm-flags{display:none}}
"""
SV_CSS += r"""
/* svg icon sizing */
.rail .nav-ic svg{width:20px;height:20px;display:block}
.rail .srv-ic svg{width:22px;height:22px;display:block}
.rail .rail-logout svg{width:18px;height:18px;display:block}
.rail-user svg{width:18px;height:18px}
.iconbtn svg{width:18px;height:18px;display:block}
.msg-tools .iconbtn svg{width:16px;height:16px}
.ctx-item .ci svg{width:16px;height:16px;display:block}
.composer .plus svg{width:22px;height:22px;display:block}
.emoji-btn svg{width:22px;height:22px;display:block}
.send-btn svg{width:20px;height:20px;display:block}
.vm-ic{display:inline-flex;align-items:center}
.vm-ic svg{width:14px;height:14px;display:block}
/* live pill */
.live-pill{background:#ed4245;color:#fff;font-size:10px;font-weight:700;letter-spacing:.4px;border-radius:4px;padding:1px 5px;line-height:12px;flex:0 0 auto;text-transform:uppercase}
"""
SV_CSS += r"""
.msg-attach-video{max-width:min(480px,100%);max-height:400px;border-radius:8px;display:block;background:#000}
/* media viewer lightbox */
.media-viewer{position:fixed;inset:0;z-index:900;background:rgba(0,0,0,.88);display:flex;flex-direction:column}
.media-viewer[hidden]{display:none !important}
.mv-bar{flex:0 0 auto;height:52px;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:0 16px;color:#f2f3f5;background:rgba(0,0,0,.5)}
.mv-name{font-size:14px;color:#b5bac1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mv-tools{display:flex;align-items:center;gap:6px}
.mv-btn{background:#2b2d31;border:none;color:#dbdee1;border-radius:6px;min-width:32px;height:32px;padding:0 10px;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;font-size:16px;text-decoration:none}
.mv-btn:hover{background:#404249;color:#fff}
.mv-stage{flex:1 1 auto;min-height:0;overflow:hidden;display:flex;align-items:center;justify-content:center;cursor:grab}
.mv-stage:active{cursor:grabbing}
.mv-stage img{max-width:100%;max-height:100%;object-fit:contain;transform-origin:center center;user-select:none;transition:transform .06s linear}
"""
SV_CSS += r"""
/* mention chips */
.mention{background:rgba(88,101,242,.3);color:#c9cdfb;border-radius:3px;padding:0 2px;font-weight:500;cursor:pointer}
.mention:hover{background:#5865f2;color:#fff}
.mention.role{cursor:pointer}
.mention.channel{background:rgba(88,101,242,.3);color:#c9cdfb;text-decoration:none;display:inline}
.mention.channel:hover{background:#5865f2;color:#fff;text-decoration:none}
.mention.everyone{background:rgba(240,178,50,.15);color:#f0b232}
.mention.everyone:hover{background:rgba(240,178,50,.3)}
/* role popover */
.role-pop{position:fixed;z-index:560;width:280px;max-height:420px;background:#232428;border-radius:10px;box-shadow:0 12px 28px rgba(0,0,0,.5);display:flex;flex-direction:column;overflow:hidden}
.role-head{display:flex;align-items:center;gap:8px;padding:12px;border-bottom:1px solid #1f2023}
.role-dot{width:12px;height:12px;border-radius:50%;flex:0 0 12px}
.role-title{font-weight:700;color:#f2f3f5;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.role-count{font-size:12px;color:#949ba4}
.role-list{overflow-y:auto;padding:6px}
.role-user{display:flex;align-items:center;gap:10px;padding:6px 8px;border-radius:6px;cursor:pointer}
.role-user:hover{background:#35373c}
.role-user .av{width:28px;height:28px;border-radius:50%;background:#5865f2;flex:0 0 28px;object-fit:cover}
.role-user .av.ph{display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;font-weight:700}
.role-user .nm{color:#dbdee1;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
"""
SV_CSS += r"""
.role-chip.editable{cursor:pointer}
.role-chip.editable:hover{border-color:#f23f43}
.role-chip .x{margin-left:4px;opacity:.65;font-size:10px}
.role-chip.editable:hover .x{opacity:1;color:#f23f43}
"""
SV_CSS += r"""
/* deleted messages keep their content, marked */
.msg.deleted{opacity:.7}
.msg.deleted .msg-body{color:#949ba4}
.msg-deleted-tag{font-size:10px;font-weight:700;color:#f23f43;background:rgba(242,63,67,.15);border-radius:4px;padding:1px 5px;margin-left:2px;text-transform:uppercase;letter-spacing:.3px}
/* role add control */
.role-chip.add{cursor:pointer;border-style:dashed;color:#b5bac1}
.role-chip.add:hover{border-color:#5865f2;color:#fff}
.role-add-menu{background:#111214;border-radius:6px;margin-top:6px;max-height:200px;overflow-y:auto;padding:6px;box-shadow:0 8px 16px rgba(0,0,0,.4)}
.role-add-item{display:flex;align-items:center;gap:8px;padding:6px 8px;border-radius:4px;cursor:pointer;color:#dbdee1;font-size:14px}
.role-add-item:hover{background:#5865f2;color:#fff}
.role-add-item .dot{width:10px;height:10px;border-radius:50%;flex:0 0 10px}
"""
SV_CSS += r"""
/* mobile: Discord-like single-pane navigation */
.back-btn{display:none}
.mobile-home{display:none}
@media(max-width:768px){
  .sv{height:100dvh}
  .rail{display:none}
  .channels{width:100%;flex:1 1 auto;border-right:none}
  .ch-head{padding:0 10px}
  .ch-head .ch-title{display:inline}
  .ch-cat{display:flex}
  .ch-item{justify-content:flex-start;padding:10px}
  .ch-item span:not(.ch-hash){display:inline}
  .chat{display:none;width:100%}
  .sv.mobile-chat .channels{display:none}
  .sv.mobile-chat .chat{display:flex}
  .sv:not(.mobile-chat) .chat{display:none}
  .members{display:none}
  .back-btn{display:inline-flex}
  .mobile-home{display:inline-flex}
  .ch-list{padding-bottom:80px}
  .msg{padding:2px 10px;gap:10px}
  .msg-av{width:34px;height:34px;flex-basis:34px}
  .msg-tools{display:none !important}
  .msgs{padding-top:8px}
  .composer-wrap{padding:0 8px calc(10px + env(safe-area-inset-bottom)) 8px}
  .sv-date{margin:12px 10px 6px}
  .chat-head{padding:0 6px;gap:4px}
  .chat-topic{display:none}
  .sv-welcome{padding:16px 10px}
  .sv-welcome h2{font-size:22px}
  .sv-welcome .wc{width:48px;height:48px;flex-basis:48px;font-size:26px}
  .embed{max-width:100%}
  .msg-attach-img{max-width:100%}
  .emoji-picker{width:calc(100vw - 12px);height:min(400px,60dvh)}
  .profile-pop{width:min(340px,calc(100vw - 12px))}
  .ctx-menu{min-width:180px}
  .mention-popup{max-height:40vh}
  .action-row .dc-btn{flex:1 1 auto}
  .dm-sv{height:calc(100dvh - 52px - 58px - env(safe-area-inset-bottom)) !important;margin:-12px -10px !important}
}
"""
