# -*- coding: utf-8 -*-
"""Camada visual do painel: tokens, CSS, ícones SVG, layout base e o renderizador de markdown (JS)."""
import html
import os

CSS = r"""
:root{color-scheme:dark;
/* Paleta do painel, 06/11/2026. Os NOMES abaixo sao os de sempre e nao mudam: telas.py e as tela_*.py os usam
em centenas de lugares, e e por isso que trocar so os valores repinta o painel inteiro sem editar
tela nenhuma. Os valores saem da secao 4 do design system. */
--bg:#090A12;--s1:#121321;--s2:#1D1B33;--s3:#26134D;--line:#2A2842;--line2:#3A3755;--tx:#F5F4FC;--mu:#B3B1CD;--mu2:#84829E;
--br:#8B45FF;--br2:#C59BFF;--ok:#6FD08C;--warn:#F1BB64;--bad:#FF7A6B;--info:#4FA8F0;--stone:#8C8AA6;--r:12px;--r2:8px;
/* os nomes do design system, para o codigo novo */
--sidebar:#0D0D19;--surface:#121321;--surface-2:#1D1B33;--selected:#26134D;--faint:#84829E;
--accent:#8B45FF;--accent-h:#9D65FF;--accent-l:#C59BFF;--selected-br:#5D2EAE;--accent-soft:rgba(139,69,255,.12);--accent-press:#7130E4;
--erro:#FF7A6B;--aviso:#F1BB64;
--titulo:Poppins,"Trebuchet MS",Verdana,system-ui,sans-serif;
--sans:"IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif;
--mono:Consolas,ui-monospace,monospace;
--r-controle:4px;--r-botao:8px;--r-msg:12px;--r-cartao:14px;--r-pilula:999px;
--cat-1:#F1BB64;--cat-2:#8EA6E0;--cat-3:#B88CFF;--cat-4:#4CC9A6;--cat-5:#4FA8F0;--cat-6:#FF7A6B;
--cat-7:#FF9B57;--cat-8:#E6CF6A;--cat-9:#6FD08C;--cat-10:#F26DB5;--cat-11:#CFCBE3;--cat-12:#8C8AA6;--cat-outro:#4E4C66}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:radial-gradient(1100px 520px at 18% -8%,rgba(139,69,255,.09),transparent 62%) fixed,var(--bg);color:var(--tx);font-family:var(--sans);font-size:15px;line-height:1.45;font-feature-settings:"tnum" 1}
a{color:var(--br2);text-decoration:none}a:hover{text-decoration:underline}
.app{display:grid;grid-template-columns:232px 1fr;min-height:100vh}
.rail{border-right:1px solid var(--line);background:var(--sidebar);padding:6px 10px 40px;position:sticky;top:0;height:100vh;display:flex;flex-direction:column;gap:2px;overflow-y:auto}.grupo{padding:18px 12px 6px;font-size:12px;color:var(--faint)}.ponto{width:7px;height:7px;border-radius:50%;background:var(--accent);margin-left:auto;flex:0 0 auto}
.brand{display:flex;justify-content:center;padding:8px 0 25px}.brand .marca{font-family:var(--titulo);font-weight:700;font-size:20px;letter-spacing:.01em;color:var(--tx)}
.nav{display:flex;align-items:center;gap:11px;padding:10px 12px;border-radius:var(--r2);color:var(--mu);font-weight:600}
.nav svg{width:18px;height:18px;stroke:currentColor}
.nav:hover{background:var(--s1);color:var(--tx);text-decoration:none}.nav.on{background:var(--selected);color:var(--tx);box-shadow:inset 0 0 0 1px var(--selected-br)}.nav.on svg{stroke:var(--accent-h)}
.nav .n{margin-left:auto;background:var(--s3);color:var(--tx);font-size:12px;padding:1px 8px;border-radius:999px;min-width:22px;text-align:center}
.rail .foot{margin-top:auto;color:var(--mu2);font-size:12px;padding:0 12px}
main{padding:28px 36px 90px;width:100%;min-width:0;overflow-wrap:anywhere}
h1{font-family:var(--titulo);font-size:clamp(30px,3.4vw,44px);font-weight:600;line-height:1.1;margin:0 0 8px;letter-spacing:-.02em}h1 .rx{color:var(--accent)}.olho{display:flex;align-items:center;gap:10px;margin:0 0 14px}.olho i{width:22px;height:2px;background:var(--accent);display:inline-block}.olho span{font-size:12.5px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--mu)}.lede{font-family:var(--titulo);font-weight:400;font-size:17px;line-height:1.45;color:var(--mu);max-width:56ch;margin:0 0 18px}.destaque{background:var(--s1);border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:var(--r-cartao);padding:20px 22px;display:flex;gap:18px;align-items:center;flex-wrap:wrap}.destaque.calmo{border-left-color:var(--line2)}.destaque .q{flex:1;min-width:240px}.destaque .pq{font-family:var(--titulo);font-weight:600;font-size:19px;line-height:1.3;margin:0 0 4px}.destaque .qm{color:var(--mu);font-size:13.5px;margin:0}.destaque .nm{color:var(--tx);font-weight:600}.faixa{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0 6px}.qt{flex:1;min-width:128px;background:var(--s1);border:1px solid var(--line);border-radius:var(--r-cartao);padding:14px 16px;display:block;color:var(--tx)}a.qt:hover{border-color:var(--accent);background:var(--s2);text-decoration:none}.qt.aqui{border-color:var(--accent);background:var(--selected)}.qt .num{font-family:var(--titulo);font-size:29px;font-weight:600;line-height:1;display:block}.qt .num.apagado{color:var(--mu2)}.qt .rot{color:var(--mu);font-size:12.5px;display:block;margin-top:5px}
/* Tela de uma construcao (07/11/2026). O rotulo de cada grupo de acoes tem COLUNA PROPRIA de 150px, e e
isso que impede o texto de colapsar: antes cada bloco era um .row com o texto num .grow dividindo a linha
com os botoes, e com tres botoes largos o texto ia a uns 30px, uma palavra por linha. O .cabcard conserta o
mesmo molde nos cartoes que continuam cartoes. */
h1.uma-linha{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.estado{display:flex;align-items:center;gap:10px;flex-wrap:wrap;color:var(--mu);font-size:13.5px}
.barra{height:4px;border-radius:999px;background:var(--s2);margin:12px 0 10px;overflow:hidden;max-width:620px}
.barra i{display:block;height:100%;background:var(--accent)}
.ficha{color:var(--mu);font-size:13.5px;margin:0}
.ficha .cam{font-family:var(--mono);font-size:12.5px;color:var(--mu2);display:block;margin-top:3px;word-break:break-all}
.meio{display:grid;grid-template-columns:268px minmax(0,1fr);gap:20px;margin-top:20px;align-items:stretch}
.meio .faixa{margin:0;align-self:end}
.meio .capa2{border:1px solid var(--line);border-radius:var(--r-cartao);overflow:hidden;background:var(--s1)}
.meio .capa2 img{display:block;width:100%;height:auto}
.acoes{margin-top:20px;border:1px solid var(--line);border-radius:var(--r-cartao);background:var(--s1);overflow:hidden}
.principal{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:16px 18px;background:var(--s2)}
.principal .q{flex:1 1 220px;min-width:0}
.principal .q b{display:block;font-family:var(--titulo);font-weight:600;font-size:16px}
.principal .q span{color:var(--mu);font-size:13px}
.gp2{display:grid;grid-template-columns:150px minmax(0,1fr);gap:14px 18px;padding:14px 18px;border-top:1px solid var(--line)}
.gp2 .lbl{min-width:0}
.gp2 .lbl b{display:block;font-weight:600;font-size:14px;color:var(--tx)}
.gp2 .lbl span{display:block;color:var(--mu2);font-size:12.5px;line-height:1.35;margin-top:3px}
.gp2 .bts{display:flex;flex-wrap:wrap;gap:8px;min-width:0;align-items:flex-start}
.gp2.fim{background:rgba(255,122,107,.045)}
.btn.big{padding:11px 20px;font-size:15px}
.cabcard{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:12px 16px;align-items:start}
.cabcard .bts{display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end}
@media (max-width:900px){.meio{grid-template-columns:1fr}.gp2{grid-template-columns:1fr;gap:8px}
.cabcard{grid-template-columns:1fr}.cabcard .bts{justify-content:flex-start}}.conta3{margin-bottom:10px}.conta3 .l1{display:flex;align-items:baseline;gap:8px}.conta3 .l1 b{font-weight:600}.conta3 .l1 .sit{margin-left:auto}.conta3 .l3{color:var(--mu);font-size:12.5px;margin-top:5px}h2{font-size:17px;margin:26px 0 12px}h3{font-size:15px;margin:0 0 6px}
.sub{color:var(--mu);margin:0 0 18px}
.card{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:18px}
.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.grow{flex:1;min-width:0}.right{margin-left:auto}
.list{display:flex;flex-direction:column;gap:10px}
.item{display:grid;grid-template-columns:auto 1fr auto;gap:14px;align-items:center;background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px;color:var(--tx)}
a.item:hover{border-color:var(--line2);text-decoration:none;background:var(--s2)}
.item .t{font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.item .m{color:var(--mu);font-size:13px;margin-top:2px}
.nota{width:46px;height:46px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px;background:var(--s3);color:var(--tx)}
.nota.hi{background:rgba(139,69,255,.16);color:var(--br2);border:1px solid rgba(139,69,255,.35)}.nota.lo{color:var(--mu)}
.tag{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:700;background:var(--s3);color:var(--mu)}
.tag i{width:7px;height:7px;border-radius:50%;background:currentColor;display:inline-block}
.tag.escalando{color:var(--warn)}.tag.rodando{color:var(--ok)}.tag.parada{color:var(--stone)}.tag.manual{color:var(--info)}.tag.br{color:var(--br2)}.tag.bad{color:var(--bad)}.tag.info{color:var(--info)}
.btn{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--line2);background:var(--s2);color:var(--tx);padding:9px 14px;border-radius:var(--r2);font-weight:700;font-size:14px;cursor:pointer;font-family:inherit}
.btn svg{width:16px;height:16px;stroke:currentColor}.btn:hover{background:var(--s3);text-decoration:none}
.btn.p{background:var(--br);border-color:var(--br);color:#fff}.btn.p:hover{background:var(--accent-press);border-color:var(--accent-press)}
.btn.d{color:var(--bad);border-color:rgba(255,122,107,.4)}.btn.q{background:transparent}
.btn:focus-visible,a:focus-visible{outline:2px solid var(--br2);outline-offset:2px}
form.inl{display:inline}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.kpi{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px}.kpi b{display:block;font-size:24px;font-weight:800}.kpi span{color:var(--mu);font-size:13px}
.bar{height:6px;background:var(--s3);border-radius:999px;overflow:hidden}.bar i{display:block;height:100%;background:var(--br)}
.head{display:flex;gap:18px;align-items:flex-start;flex-wrap:wrap;margin-bottom:8px}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--line);margin:18px 0 16px;overflow-x:auto}
.tab{padding:10px 14px;color:var(--mu);font-weight:700;border-bottom:2px solid transparent;cursor:pointer;white-space:nowrap;background:none;border-top:0;border-left:0;border-right:0;font-family:inherit;font-size:14px}
.tab.on{color:var(--tx);border-bottom-color:var(--br)}.pane{display:none}.pane.on{display:block}
.personas{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}
.persona{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:18px;display:flex;flex-direction:column;gap:10px}
.persona.top{border-color:rgba(139,69,255,.45)}.persona.off{opacity:.5}
.persona .hl{font-size:18px;font-weight:800;line-height:1.3;letter-spacing:-.2px}
.persona .rk{color:var(--br2);font-size:12px;font-weight:700}
.persona dl{margin:0;display:grid;grid-template-columns:96px 1fr;gap:6px 10px;font-size:13.5px}.persona dt{color:var(--mu)}.persona dd{margin:0}
.persona .vol{color:var(--tx)}.persona .fraco{color:var(--mu)}
.persona .acts{display:flex;gap:8px;margin-top:auto;padding-top:8px}
.md{line-height:1.6}.md h1,.md h2,.md h3{margin:18px 0 8px}.md h1{font-size:20px}.md h2{font-size:17px}.md h3{font-size:15px}
.md table{border-collapse:collapse;width:100%;font-size:13.5px;margin:10px 0}.md th,.md td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}.md th{background:var(--s2)}
.md blockquote{border-left:3px solid var(--br);margin:10px 0;padding:4px 12px;color:var(--mu)}.md code{background:var(--s3);padding:1px 5px;border-radius:4px;font-size:13px}
.md pre{background:var(--s2);padding:12px;border-radius:var(--r2);overflow:auto;font-size:13px}.md ul,.md ol{padding-left:22px}.md hr{border:0;border-top:1px solid var(--line);margin:16px 0}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.gal a{display:block;background:var(--s2);border:1px solid var(--line);border-radius:var(--r2);overflow:hidden;aspect-ratio:1}
.gal img{width:100%;height:100%;object-fit:contain;display:block;background:var(--bg)}.gal .cap{font-size:11px;color:var(--mu);padding:4px 6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gal a.tall{aspect-ratio:auto}.gal a.tall img{aspect-ratio:2/3}
.steps{list-style:none;margin:0;padding:0;display:flex;flex-direction:column}
.step{display:grid;grid-template-columns:22px 1fr auto;gap:12px;align-items:start;padding:8px 0;position:relative}
.step:before{content:"";position:absolute;left:10px;top:28px;bottom:-8px;width:2px;background:var(--line)}.step:last-child:before{display:none}
.step i{width:22px;height:22px;border-radius:50%;border:2px solid var(--line2);background:var(--bg);display:flex;align-items:center;justify-content:center;z-index:1}
.step.ok i{border-color:var(--ok);background:var(--ok)}.step.run i{border-color:var(--br);box-shadow:0 0 0 4px rgba(139,69,255,.18)}.step.bad i{border-color:var(--bad);background:var(--bad)}.step.skip i{border-style:dashed}
.step i svg{width:12px;height:12px;stroke:var(--bg);stroke-width:3}.step.run i svg{stroke:var(--br)}
.step .nm{font-weight:700}.step.pend .nm{color:var(--mu)}.step .dt{color:var(--mu);font-size:13px}.step .dur{color:var(--mu);font-size:13px;white-space:nowrap}
.frame{width:100%;height:78vh;border:1px solid var(--line);border-radius:var(--r);background:#fff}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 16px}.filters select,.filters input{background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:8px 10px;border-radius:var(--r2);font-family:inherit;font-size:14px}
.grid2{display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:24px;align-items:start}.grid2 .lado{position:sticky;top:20px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:14px}
.cardc{background:var(--s1);border:1px solid var(--line);border-radius:var(--r);overflow:hidden;color:var(--tx);display:flex;flex-direction:column}
a.cardc:hover{border-color:var(--line2);text-decoration:none;background:var(--s2)}
.cardc .thumb{aspect-ratio:4/3;background:var(--bg);position:relative}.cardc .thumb img{width:100%;height:100%;object-fit:cover;display:block}
.cardc .thumb .nota{position:absolute;left:10px;top:10px;box-shadow:0 2px 10px rgba(0,0,0,.4)}.cardc .thumb .tag{position:absolute;right:10px;top:10px;background:rgba(9,10,18,.85)}
.cardc .thumb .tags{position:absolute;right:10px;top:10px;display:flex;flex-direction:column;align-items:flex-end;gap:6px}.cardc .thumb .tags .tag{position:static}
.cardc .thumb .vazio{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--mu2)}.cardc .thumb .vazio svg{width:34px;height:34px;stroke:var(--mu2)}
.cardc .b{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px}.cardc .t{font-weight:700;line-height:1.3}.cardc .m{color:var(--mu);font-size:13px}
.cardc .f{display:flex;align-items:center;gap:8px;margin-top:auto;padding-top:6px;font-size:12.5px;color:var(--mu)}
.item .th{width:72px;height:72px;border-radius:8px;object-fit:cover;background:var(--bg);display:block}
.capa{width:100%;border-radius:var(--r);border:1px solid var(--line);background:var(--bg);display:block}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:12px}.stats .kpi b{font-size:20px}
.empty{border:1px dashed var(--line2);border-radius:var(--r);padding:26px;color:var(--mu);text-align:center}
.dec{background:rgba(111,208,140,.10);border:1px solid rgba(111,208,140,.3);border-radius:var(--r2);padding:10px 12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.dec.no{background:rgba(255,122,107,.08);border-color:rgba(255,122,107,.3)}
.ic{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round;flex:none}
code.path{background:var(--s3);padding:2px 6px;border-radius:4px;font-size:12.5px;word-break:break-all}
.sino{position:fixed;top:14px;right:18px;z-index:20}
.sino .sb{position:relative;width:40px;height:40px;border-radius:50%;border:1px solid var(--line2);background:var(--s1);color:var(--tx);display:flex;align-items:center;justify-content:center;cursor:pointer}
.sino .sb:hover{background:var(--s2)}.sino .sb svg{width:19px;height:19px}
.sino .sn{position:absolute;top:-4px;right:-4px;background:var(--br);color:#fff;font-size:11px;font-weight:800;min-width:18px;height:18px;border-radius:999px;display:flex;align-items:center;justify-content:center;padding:0 5px}
.sino .sn.erro{background:var(--bad);color:var(--bg)}
.sino .sp{position:absolute;top:48px;right:0;width:360px;max-width:calc(100vw - 32px);max-height:70vh;overflow:auto;background:var(--s1);border:1px solid var(--line2);border-radius:var(--r);box-shadow:0 12px 32px rgba(0,0,0,.45)}
.sino .sh{display:flex;align-items:center;gap:8px;padding:12px 14px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--s1)}
.sino .sh button{margin-left:auto;background:none;border:0;color:var(--mu);font:inherit;font-size:13px;cursor:pointer}.sino .sh button:hover{color:var(--tx)}
.sino .si{display:grid;grid-template-columns:8px 1fr auto;gap:10px;align-items:start;padding:11px 14px;border-bottom:1px solid var(--line)}
.sino .si:last-child{border-bottom:0}.sino .si>i{width:8px;height:8px;border-radius:50%;background:var(--ok);margin-top:7px}.sino .si.erro>i{background:var(--bad)}
.sino .si a{color:var(--tx);min-width:0}.sino .si a:hover{text-decoration:none}.sino .si a:hover b{text-decoration:underline}
.sino .si b{display:block;font-size:14px}.sino .si span{display:block;color:var(--mu);font-size:13px;overflow-wrap:anywhere}.sino .si small{color:var(--mu2);font-size:12px}
.sino .si .sx{background:none;border:0;color:var(--mu);cursor:pointer;padding:2px;border-radius:6px;line-height:0}.sino .si .sx:hover{color:var(--tx);background:var(--s3)}
.sino .sv{padding:22px 14px;color:var(--mu);text-align:center;font-size:14px}
@media (max-width:1100px){.grid2{grid-template-columns:1fr}.grid2 .lado{position:static}}
@media (max-width:820px){.app{grid-template-columns:1fr}.rail{position:fixed;top:auto;bottom:0;left:0;right:0;height:auto;flex-direction:row;padding:6px 8px;border-right:0;border-top:1px solid var(--line);background:var(--bg);z-index:9;gap:2px}
.brand,.rail .foot,.grupo{display:none}.nav{flex:1;flex-direction:column;gap:3px;font-size:11px;padding:8px 4px;justify-content:center}.nav .n{margin:0;position:absolute;transform:translate(16px,-14px)}
main{padding:18px 16px 96px}h1{font-size:22px}.item{grid-template-columns:auto 1fr;gap:10px}.item .right{grid-column:1/-1;margin-left:0}.frame{height:70vh}
.step{grid-template-columns:22px 1fr}.step .dur{grid-column:2}}
@media (prefers-reduced-motion:no-preference){.btn,.item,.tab{transition:background .12s,border-color .12s}}
"""

# ícones próprios, traço fino
_I = {
 "inbox": "M3 13l2.5-8h13L21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 13h5l1.5 3h5L16 13h5",
 "pick": "M14 3l7 7M3 21l8.5-8.5M12 5l7 7M6.5 9.5c2.8-2.8 7.2-2.8 10 0",
 "build": "M4 21V8l8-5 8 5v13M9 21v-6h6v6M12 12h.01",
 "check": "M5 12l4 4L19 6",
 "x": "M6 6l12 12M18 6L6 18",
 "ext": "M14 4h6v6M20 4l-9 9M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5",
 "img": "M4 5h16v14H4zM4 15l5-5 4 4 3-3 4 4M15 9h.01",
 "doc": "M7 3h7l5 5v13H7zM14 3v5h5M9 13h6M9 17h6",
 "clock": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
 "alert": "M12 3l10 18H2zM12 10v4M12 18h.01",
 "back": "M15 5l-7 7 7 7",
 "play": "M6 4l14 8-14 8z",
 "zip": "M4 7h16v13H4zM4 7l2-4h12l2 4M12 11v5M10 14l2 2 2-2",
 "eye": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
 "user": "M20 21a8 8 0 0 0-16 0M12 13a5 5 0 1 0 0-10 5 5 0 0 0 0 10z",
 "spark": "M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z",
 "refresh": "M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5",
 "chat": "M4 5h16v11H8l-4 4z",
 "zoom": "M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-5.5-5.5M10 7v6M7 10h6",
 "expand": "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5M9 9l-5-5M15 9l5-5M9 15l-5 5M15 15l5 5",
 "trash": "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
 "plus": "M12 5v14M5 12h14",
 "save": "M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2zM17 21v-8H7v8M7 3v5h8",
 "key": "M21 2l-2 2m-7.6 7.6a5.5 5.5 0 1 1-7.8 7.8 5.5 5.5 0 0 1 7.8-7.8zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3",
 "move": "M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20",
 "folder": "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
 "bell": "M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0",
}


def ic(nome, cls="ic"):
    return u'<svg class="%s" viewBox="0 0 24 24" aria-hidden="true"><path d="%s"/></svg>' % (cls, _I[nome])


def e(s):
    return html.escape(u"" if s is None else str(s))


JS = r"""
function md(src){
 if(!src) return '';
 var esc=function(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');};
 var inl=function(s){s=esc(s);s=s.replace(/`([^`]+)`/g,'<code>$1</code>');s=s.replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>');s=s.replace(/(^|[^*])\*([^*]+)\*/g,'$1<i>$2</i>');s=s.replace(/\[([^\]]+)\]\(([^)]+)\)/g,'<a href="$2" target="_blank" rel="noopener">$1</a>');return s;};
 var lines=src.replace(/\r/g,'').split('\n'),out=[],i=0;
 while(i<lines.length){var l=lines[i];
  if(/^```/.test(l)){var b=[];i++;while(i<lines.length&&!/^```/.test(lines[i])){b.push(lines[i]);i++;}i++;out.push('<pre>'+esc(b.join('\n'))+'</pre>');continue;}
  var h=l.match(/^(#{1,6})\s+(.*)/);if(h){var n=Math.min(h[1].length,3);out.push('<h'+n+'>'+inl(h[2])+'</h'+n+'>');i++;continue;}
  if(/^\s*[-*_]{3,}\s*$/.test(l)){out.push('<hr>');i++;continue;}
  if(/^\|/.test(l)){var rows=[];while(i<lines.length&&/^\|/.test(lines[i])){rows.push(lines[i]);i++;}
   var t='<table>';rows.forEach(function(r,k){if(/^\|\s*:?-{2,}/.test(r))return;var cells=r.replace(/^\||\|$/g,'').split('|');var tg=k===0?'th':'td';t+='<tr>'+cells.map(function(c){return '<'+tg+'>'+inl(c.trim())+'</'+tg+'>';}).join('')+'</tr>';});out.push(t+'</table>');continue;}
  if(/^\s*>/.test(l)){var q=[];while(i<lines.length&&/^\s*>/.test(lines[i])){q.push(lines[i].replace(/^\s*>\s?/,''));i++;}out.push('<blockquote>'+inl(q.join(' '))+'</blockquote>');continue;}
  if(/^\s*([-*+]|\d+\.)\s+/.test(l)){var ol=/^\s*\d+\./.test(l),items=[];while(i<lines.length&&/^\s*([-*+]|\d+\.)\s+/.test(lines[i])){items.push(lines[i].replace(/^\s*([-*+]|\d+\.)\s+/,''));i++;}
   out.push((ol?'<ol>':'<ul>')+items.map(function(x){return '<li>'+inl(x)+'</li>';}).join('')+(ol?'</ol>':'</ul>'));continue;}
  if(!l.trim()){i++;continue;}
  var p=[];while(i<lines.length&&lines[i].trim()&&!/^(#|\||```|\s*>|\s*([-*+]|\d+\.)\s)/.test(lines[i])){p.push(lines[i]);i++;}
  out.push('<p>'+inl(p.join(' '))+'</p>');}
 return out.join('\n');}
document.addEventListener('DOMContentLoaded',function(){
 document.querySelectorAll('[data-md]').forEach(function(el){el.innerHTML=md(el.textContent);});
 document.querySelectorAll('.tabs').forEach(function(tabs){var btns=tabs.querySelectorAll('.tab');btns.forEach(function(b){b.addEventListener('click',function(){btns.forEach(function(x){x.classList.remove('on');});b.classList.add('on');
  var box=tabs.parentElement;box.querySelectorAll(':scope > .pane').forEach(function(p){p.classList.toggle('on',p.dataset.pane===b.dataset.tab);
   if(p.dataset.pane===b.dataset.tab&&p.dataset.src&&!p.dataset.ok){p.innerHTML='<p class="sub">carregando...</p>';fetch(p.dataset.src,{cache:'no-store'}).then(function(r){return r.text();}).then(function(t){p.dataset.ok='1';p.innerHTML=md(t);}).catch(function(){p.innerHTML='<p class="sub">não consegui carregar o documento</p>';});}});
  try{history.replaceState(null,'','#'+b.dataset.tab);}catch(e){}});});
  var h=location.hash.slice(1);if(h){var b=tabs.querySelector('.tab[data-tab="'+h+'"]');if(b)b.click();}});
 document.querySelectorAll('form[data-confirm]:not([data-palavra])').forEach(function(f){f.addEventListener('submit',function(ev){if(!confirm(f.dataset.confirm))ev.preventDefault();});});
 document.querySelectorAll('form[data-palavra]').forEach(function(f){f.addEventListener('submit',function(ev){
  var p=prompt(f.dataset.confirm||'Tem certeza?');
  if(p===null||p.trim().toUpperCase()!==f.dataset.palavra){ev.preventDefault();return;}
  var i=f.querySelector('input[name="palavra"]'); if(i)i.value=f.dataset.palavra;});});
 (function(){var s=document.getElementById('sino');if(!s)return;var b=s.querySelector('.sb'),p=s.querySelector('.sp');
  var conta=function(){var n=s.querySelectorAll('.si').length,e=s.querySelectorAll('.si.erro').length,c=s.querySelector('.sn');
   if(!n){if(c)c.remove();var l=s.querySelector('.sl');if(l&&!l.querySelector('.sv'))l.innerHTML='<div class="sv">Nenhuma notificação</div>';return;}
   if(!c){c=document.createElement('span');c.className='sn';b.appendChild(c);}c.textContent=n>99?'99+':n;c.classList.toggle('erro',e>0);};
  var post=function(dados){var f=new FormData();for(var k in dados)f.append(k,dados[k]);f.append('_json','1');return fetch('/acao',{method:'POST',body:new URLSearchParams(f)});};
  b.addEventListener('click',function(ev){ev.stopPropagation();p.hidden=!p.hidden;});
  document.addEventListener('click',function(ev){if(!p.hidden&&!s.contains(ev.target))p.hidden=true;});
  document.addEventListener('keydown',function(ev){if(ev.key==='Escape')p.hidden=true;});
  s.querySelectorAll('.sx').forEach(function(x){x.addEventListener('click',function(){var it=x.closest('.si');post({acao:'notif_fechar',id:it.dataset.id});it.remove();conta();});});
  var t=s.querySelector('[data-limpar]');if(t)t.addEventListener('click',function(){post({acao:'notif_limpar',id:''});s.querySelectorAll('.si').forEach(function(i){i.remove();});conta();});
 })();
});
"""


ator = lambda: ""   # o servidor troca por quem está logado


def _quando(ts):
    import time as _t
    d = _t.time() - ts
    if d < 3600: return u"há %d min" % max(1, d // 60)
    if d < 86400: return u"há %d h" % (d // 3600)
    return _t.strftime("%d/%m %H:%M", _t.localtime(ts))


def sino():
    u"""O sino do canto: as notificações abertas (motor/notificacoes.py), cada uma com o X que fecha."""
    try:
        from motor import notificacoes
        ns = notificacoes.abertas()
    except Exception:
        ns = []
    itens = u"".join(
        u'<div class="si%s" data-id="%s"><i></i><a href="%s"><b>%s</b>%s<small>%s</small></a>'
        u'<button class="sx" type="button" aria-label="Fechar">%s</button></div>'
        % (" erro" if n.get("tipo") == "erro" else "", e(n["id"]), e(n.get("link") or "#"), e(n.get("titulo")),
           (u"<span>%s</span>" % e(n["texto"])) if n.get("texto") else u"", _quando(n.get("quando", 0)), ic("x"))
        for n in ns) or u'<div class="sv">Nenhuma notificação</div>'
    badge = (u'<span class="sn%s">%s</span>' % (" erro" if any(n.get("tipo") == "erro" for n in ns) else "", len(ns) if len(ns) < 100 else "99+")) if ns else u""
    return (u'<div class="sino" id="sino"><button class="sb" type="button" aria-label="Notificações">%s%s</button>'
            u'<div class="sp" hidden><div class="sh"><b>Notificações</b>%s</div><div class="sl">%s</div></div></div>'
            % (ic("bell"), badge, u'<button type="button" data-limpar>Limpar tudo</button>' if ns else u"", itens))


# A marca e TEXTO, nao imagem: o kit sai sem logotipo nenhum, e quem usa poe o nome da propria
# operacao em PAINEL_MARCA (variavel de ambiente). Texto nao tem arquivo para faltar nem rota para
# quebrar, e herda a fonte de titulo do painel.
MARCA_NOME = os.environ.get("PAINEL_MARCA") or u"Painel"
MARCA = u'<div class="brand"><span class="marca">%s</span></div>' % html.escape(MARCA_NOME, quote=False)

FONTES = (u'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          u'<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Condensed:wght@400;500;600&family=Poppins:wght@400;600;700&display=swap" rel="stylesheet">')


def _titulo_com_realce(titulo, realce):
    """A palavra `realce` sai em --accent. Realce que nao esta no titulo nao pinta nada."""
    if not realce or realce not in titulo: return e(titulo)
    i = titulo.index(realce)
    return u'%s<span class="rx">%s</span>%s' % (e(titulo[:i]), e(realce), e(titulo[i + len(realce):]))


def pagina(titulo, corpo, ativo="", contadores=None, sub="", com_sino=True, olho=u"", realce=u"", titulo_attr=u""):
    c = contadores or {}; usuario = ator()
    def nav(rota, nome, icone, chave):
        n = c.get(chave, 0)
        # o ponto roxo quer dizer UMA coisa: isto espera voce, e so o Inicio o usa. O numero dele
        # saiu daqui porque era justamente o que mentia (122 na lateral contra 90 na tela): a faixa
        # do Inicio abre esse mesmo numero em cinco, por tipo, e la ele bate com a lista.
        espera = chave == "inbox" and n
        badge = (u'<span class="n">%d</span>' % n) if (n and not espera) else ""
        ponto = u'<span class="ponto"></span>' if espera else u""
        return u'<a class="nav%s" href="%s">%s<span>%s</span>%s%s</a>' % (" on" if ativo == chave else "", rota, ic(icone), nome, badge, ponto)
    def grupo(nome): return u'<div class="grupo">%s</div>' % nome
    return (u'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            u'<title>%s</title>%s'
            u'<style>%s</style></head><body><div class="app"><nav class="rail">%s%s%s%s%s%s%s%s%s%s'
            u'<div class="foot">%s</div></nav><main>%s<h1%s>%s</h1>%s%s</main></div>%s<script>%s</script></body></html>'
            % (e(titulo), FONTES, CSS, MARCA,
               nav("/", u"Início", "inbox", "inbox"),
               grupo(u"Produção"), nav("/construcoes", u"Construções", "build", "construcoes"), nav("/fila", u"Fila", "clock", "fila"),
               grupo(u"Descoberta"), nav("/garimpo", u"Garimpo", "pick", "garimpo"), nav("/adicionar", u"Adicionar", "plus", "adicionar"),
               grupo(u"Ajustes"), nav("/contas", u"Contas", "key", "contas") + nav("/pastas", u"Pastas", "folder", "pastas"),
               (u'%s · <a href="/sair" style="color:var(--mu2)">sair</a>' % e(usuario)) if usuario else u"agentes · servidor",
               (u'<div class="olho"><i></i><span>%s</span></div>' % e(olho.upper())) if olho else u"",
               titulo_attr,
               _titulo_com_realce(titulo, realce), (u'<p class="lede">%s</p>' % sub) if sub else "", corpo, sino() if com_sino else u"", JS))
