# In a chat that cannot run code

You ask, find the story and choose the pictures. Then you write the page yourself, **here**, as one HTML file, in your canvas or artifact so they see it at once. Where you have neither, give the file in one code block and say: "Save this as wrapped.html and open it".

This file is all you need: the page at the end of it is ready, and only its data and colours change. Do not send them to another site, and do not ask for a zip.

**They come with choices?** A prompt from barbash.in/wrapped-skill lists what they picked there. That is decided: skip every question below it answers. In your first message say in one line what you will make, add what you know from memory, and ask only for the numbers, three at most at a time, with the quickest way to each ("a screenshot of your Spotify Wrapped"). The numbers they saw on that site were invented, so none of them is theirs.

- With the numbers in, go straight to the page. It is the draft they correct, so skip the table of section 3 and keep its rules.
- The picture in brackets is one they liked, not an order. No monthly numbers for `bars`? Take one that needs a single number, or draw your own.
- The sections are only groups. Name them after their life, and "leave my job out" beats a section called Work.
- A look in their own words wins. The one named as closest is where to start from.
- What is in quotes is an idea of their own, and gets a tile drawn for it.
- Of the repository say something only if you found a problem.

## 1 · Begin: four taps

One short message. No stages, no report on this repository, no table of sources.

1. What you already know about their year, marked "from memory": three to five lines of a few words each, to correct or strike. Nothing on it is a fact until they say so. You know nothing? Half a sentence, and on.
2. Four questions with choices. Write the choices **from what you know about them** ("Three weeks in Peru", not "Travel"). With buttons if you can show some, else lettered, and show how short an answer can be: "1 a c, 2 b, 3 a, 4 b".
   - What was your 2026 mostly about? (several)
   - Which of these did it have? A first · A record · A big change · Something small I kept doing (several)
   - Where could the numbers be? Music, books, films · Sport and health apps · Work, code or social media · My head, my photos, a notebook (several)
   - Who will see it? Anyone · Friends and family · Work · Only me
3. One line for talkers: "Or just tell me about it, messy is fine."

## 2 · A line each

At most three short questions about what they picked, each with an example of how small the answer can be ("Open-water swim, August, terrified"). Say which screenshots would help and read the numbers off them. Ask what should stay off it: money, health, other people's names, their employer.

## 3 · The plan, early, with gaps

A short table: section, number, words, picture. With gaps: "Calls to Mum: how many, about?" People correct a draft gladly. Ask what is missing and what they would cut.

- 6 to 10 tiles, 2 to 4 sections named after their life. The strongest first, all pictures different.
- The title says what the year *was* ("2026, slower on purpose"), the line under it has three facts that make a stranger curious.
- **Every word is about them.** The board below is somebody else's: take its form, never its words. "First time", "never before" and "up from" only if they said so.
- **Never make up a number, a month or a day.** A guess of theirs is fine with `"exact": false`; the page writes "~". No monthly numbers? Then take a picture that needs only one: `things`, `streak`, `before_after`, `crowd`, `list`, `stamps`.

## 4 · The page

Copy the page below whole and change three things: the board (the JSON), the `<title>`, and the look. Do not rewrite the code or the CSS that draws it. A picture that is missing is a `custom` tile with an SVG of yours, and the best boards have one or two. When they want a change, change the board and show the page again.

**The page:** `year`, `name`, `title`, `sections` are needed. `until` is the last day counted, if the year is not over. `lang` for another language (`"ru"`, `"de"`), and then every word in it.

**Every tile:** `kind`, `words` (what the number counts, up to ~40 letters, lower case, no full stop: number and words are one sentence) and what its picture needs. `number` with `prefix` ("$") and `suffix` (" km"), or `text` for a name. The number can be left out when it is only the sum or the count of the data. `unit` for pictures with months: "runs" gives "12 runs in June". `list` under any picture: `[{"name": "Loathe", "value": 212}]`. `wide: true` for the whole width.

| `kind` | For | Needs |
|---|---|---|
| `things` | A number of people or things, each drawn once | `number`; `from` (how many before) or `highlight` (how many in colour, the last ones); `icon`: person heart dot square star book cup ticket drop |
| `streak` | Days in a row | `number` |
| `before_after` | From here to there | `before`, `after`: `{"label", "piles": [10, 10]}`, up to 7 piles, up to ~24 high |
| `crowd` | Top x % of fans, runners, readers | `top` (0.5); `words` like "of Loathe fans" |
| `list` | Top three to five | `list`, and `text` for the winner |
| `stamps` | Places | `places`: `[{"name", "date", "favourite"}]` |
| `shelf` | Books | `books`: `[{"title", "author", "pages", "favourite"}]`; `wide` from 12 on |
| `barbell` | A lift | `weight` with the bar; `unit` "kg" or "lb"; `lifts`: `[{"name", "reps"}]` |
| `record` | Minutes or plays of music | `number`; `label_top` (13 letters), `label_bottom` (17) |
| `years` | Body age against passport age | `age`, `passport` |
| `stacks` | A small number each month | `months`: 12 values, `null` = not known |
| `bars` | A bigger number each month, or a few labelled ones | `months`, or `bars`: `[{"label", "value"}]` |
| `blocks` | Several kinds of a thing by month, the one in colour first | `kinds`: `[{"name", "months"}]`, up to 6 |
| `climb` | A total that grew | `totals`: `{"2026-01-31": 1200, "2026-12-20": 3900}`, two dates or more |
| `clock` | Time of day | `hours`: 24 values, from midnight |
| `versus` | Two numbers for 2 to 6 things | `items`: `[{"name", "up", "down"}]`; `up`, `down`: `{"unit", "prefix", "icon"}` |
| `days` | Every day so far with somebody or something, or the days it happened | nothing, or `dates`: `["2026-01-31"]`; `icon` |
| `custom` | Anything else: a picture only this person has | `number` or `text`, and `svg`: a drawing of yours, `viewBox` about 300 by 120, in `var(--ink)` and `var(--accent)` |
| `calendar` | A number for every day. Only with real daily data | `days`: `{"2026-01-31": 4}` |

`record` and `clock` are tall: put them next to each other. Narrow ones come in pairs.


**The look** is the first line of `:root`, and the two families in the `<link>`. Some places load no typefaces from outside. The fallbacks are there for that.

| Look | `--paper` | `--ink` | `--accent` | `--title` / `--text`, `--weight` |
|---|---|---|---|---|
| `ember` | `#fcfbf8` | `#1c1a17` | `#ff6900` | Figtree, 500 |
| `gazette` | `#fefefd` | `#17181a` | `#d92d20` | Instrument Serif / Geist, 400 |
| `meadow` | `#f9fbf6` | `#182019` | `#1f8a4c` | Averia Serif Libre / Figtree, 700 |
| `pool` | `#f8fafc` | `#151a21` | `#1668ff` | Inter, 600 |
| `gig` | `#faf6ec` | `#211c12` | `#7a3ff2` | Bricolage Grotesque / Hanken Grotesk, 800 |
| `sorbet` | `#fdf9f8` | `#231719` | `#f0407c` | Nunito, 800 |
| `library` | `#faf6ec` | `#211c12` | `#b5482a` | Fraunces / Hanken Grotesk, 600 |
| `console` | `#141a15` | `#ebf2ea` | `#8ee04e` | JetBrains Mono, 500 |

A look in their own words: one paper, one ink, one accent and a pair of typefaces that say it. The accent is only on the thing to see.

```html
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>2026 | Ida Novak</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500&family=Caveat:wght@500&display=swap">
<style>
:root{--paper:#fcfbf8;--ink:#1c1a17;--accent:#ff6900;--title:'Figtree',system-ui,sans-serif;--weight:500;--text:'Figtree',system-ui,sans-serif;
--mid:color-mix(in oklab,var(--ink) 62%,var(--paper));--tile:color-mix(in oklab,var(--ink) 4%,var(--paper));--edge:color-mix(in oklab,var(--ink) 10%,var(--paper));--dot:color-mix(in oklab,var(--ink) 16%,var(--paper))}
*{box-sizing:border-box;margin:0}body{background:var(--paper);color:var(--ink);font:400 15px/1.5 var(--text);-webkit-font-smoothing:antialiased}
main{max-width:688px;margin:auto;padding:52px 24px 72px}.name{font:500 30px/1.1 Caveat,cursive}
h1{margin:34px 0 14px;font:var(--weight) 38px/1.12 var(--title);letter-spacing:-.03em;text-wrap:balance}.lede{font-size:20px;color:var(--mid);text-wrap:pretty}
h2{margin:52px 0 12px;font:400 15px/1.5 var(--text);color:var(--mid)}
.board{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-flow:dense;gap:12px}
.tile{display:flex;flex-direction:column;min-width:0;padding:18px 20px;border-radius:18px;background:var(--tile);box-shadow:inset 0 0 0 1px var(--edge)}.wide{grid-column:1/-1}
.tile b{font:var(--weight) 44px/1.05 var(--title);letter-spacing:-.04em;overflow-wrap:anywhere}.words{margin:4px 0 18px;color:var(--mid)}
.art{margin-top:auto}.art svg{display:block;width:100%;height:auto;overflow:visible}svg text{font:400 13px var(--text);fill:var(--mid);text-anchor:middle}
.icons{display:flex;flex-wrap:wrap;gap:4px}.icons svg{width:var(--s,14px);height:var(--s,14px)}
.row{position:relative;display:flex;justify-content:space-between;gap:12px;padding:5px 0 9px}.row i{position:absolute;left:0;bottom:2px;height:4px;border-radius:2px;background:var(--mid)}.row:first-child i{background:var(--accent)}
.stamps{display:flex;flex-wrap:wrap;gap:10px;justify-content:center}.stamps span{padding:7px 14px;border:1.5px solid;border-radius:10px;text-align:center;line-height:1.2;color:var(--mid);outline:1px solid var(--dot);outline-offset:-5px}.stamps span:nth-child(3n+2){border-radius:99px;rotate:2deg}.stamps span:nth-child(3n){rotate:-3deg}.stamps small{display:block}.stamps .fav{color:var(--accent)}
.shelf{display:flex;align-items:end;gap:3px;height:150px;border-bottom:1.5px solid var(--dot)}.shelf span{flex:1;min-width:0;overflow:hidden;padding:8px 0;writing-mode:vertical-rl;display:flex;align-items:center;white-space:nowrap;border-radius:3px 3px 0 0;font-size:12px;background:var(--ink);color:var(--paper)}.shelf span:nth-child(3n){opacity:.75}.shelf .fav{background:var(--accent);opacity:1}
@media(max-width:560px){.board{grid-template-columns:minmax(0,1fr)}main{padding:36px 20px 56px}h1{font-size:30px}}
</style></head><body><main id="page"></main>
<script type="application/json" id="data">
{
  "year": 2026,
  "until": "2026-12-23",
  "name": "Ida Novak",
  "title": "2026, the year I went out on my own",
  "lede": "I quit in March, learned to swim and called Mum more than ever.",
  "sections": [
    {
      "name": "Work",
      "tiles": [
        { "kind": "blocks", "words": "projects and pitches", "unit": "projects", "kinds": [
          { "name": "Won", "months": [0, 0, 1, 2, 1, 3, 2, 1, 4, 3, 2, 1] },
          { "name": "Lost", "months": [0, 0, 2, 1, 3, 1, 0, 1, 1, 2, 1, 0] } ] },
        { "kind": "things", "number": 12, "from": 3, "icon": "person", "words": "clients, up from three" },
        { "kind": "before_after", "number": 40, "suffix": " lengths", "words": "without a stop, from two", "before": { "label": "January", "piles": [2] }, "after": { "label": "December", "piles": [10, 10, 10, 10] } }
      ]
    },
    {
      "name": "People",
      "tiles": [
        { "kind": "things", "number": 61, "icon": "heart", "words": "calls to Mum", "exact": false },
        { "kind": "stamps", "words": "cities, all by train", "places": [{ "name": "Porto" }, { "name": "Tbilisi", "favourite": true }, { "name": "Oslo" }] }
      ]
    }
  ]
}
</script>
<script>
const D=JSON.parse(document.getElementById("data").textContent),A="var(--accent)",I="var(--ink)",O="var(--dot)",n=v=>v.toLocaleString(D.lang||"en-GB"),sum=a=>a.reduce((x,y)=>x+(y||0),0),R=(k,f)=>Array.from({length:Math.max(0,k)},(_,i)=>f(i)).join("");
const e=s=>String(s??"").replace(/[&<>"]/g,c=>`&#${c.charCodeAt()};`);
const svg=(w,h,s)=>`<svg viewBox="0 0 ${w} ${h}">${s}</svg>`,rect=(x,y,w,h,c,r=3)=>`<rect x="${x}" y="${y}" width="${w}" height="${Math.max(0,h)}" rx="${r}" fill="${c}"/>`,dot=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`,label=(x,y,t)=>`<text x="${x}" y="${y}">${e(t)}</text>`;
const icons={person:"M12 2a5 5 0 1 1 0 10a5 5 0 0 1 0-10M3 23v-3a7 7 0 0 1 7-7h4a7 7 0 0 1 7 7v3z",heart:"M12 21C5 15 2 12 2 8a5 5 0 0 1 10-2a5 5 0 0 1 10 2c0 4-3 7-10 13z",dot:"M12 2a10 10 0 1 0 0 20a10 10 0 0 0 0-20",square:"M3 3h18v18H3z",star:"M12 1l3.2 7.2 7.8.8-5.9 5.2 1.7 7.8-6.8-4-6.8 4 1.7-7.8L1 9l7.8-.8z",book:"M4 2h13a3 3 0 0 1 3 3v17H4z",cup:"M3 5h14v3h2a3.5 3.5 0 0 1 0 8h-2.300A7 7 0 0 1 3 14z",ticket:"M1 5h22v4a3 3 0 0 0 0 6v4H1v-4a3 3 0 0 0 0-6z",drop:"M12 1c5 7 8 10 8 14a8 8 0 0 1-16 0c0-4 3-7 8-14z"};
const icon=(k,c)=>`<svg viewBox="0 0 24 24"><path fill="${c}" d="${icons[k]||icons.dot}"/></svg>`,M=[..."JFMAMJJASOND"],top1=a=>a.indexOf(Math.max(...a));
const year=D.year,days=Math.round((Date.UTC(year+1,0,1)-Date.UTC(year,0,1))/864e5),iso=i=>new Date(Date.UTC(year,0,1+i)).toISOString().slice(0,10),last=D.until||`${year}-12-31`;
const columns=(v,l,w)=>{const s=w/v.length,m=Math.max(...v)||1;return svg(w,130,v.map((x,i)=>rect(i*s+s*.12,108-(x||0)/m*104,s*.76,Math.max(2,(x||0)/m*104),i==top1(v)?A:I)+label(i*s+s/2,126,l[i])).join(""))};
const piles=(v,l,w,f)=>{const s=w/v.length,m=Math.max(...v),h=Math.min(12,104/m);return svg(w,130,v.map((x,i)=>R(x||0,k=>rect(i*s+s*.14,108-(k+1)*h,s*.72,h-2,f(i),2))+label(i*s+s/2,126,l[i])).join(""))};
const art={
things:t=>{const c=t.count??t.number;return`<div class="icons" style="--s:${c<16?30:c<70?20:c<200?13:9}px">${R(c,i=>icon(t.icon,i>=(t.from??c-(t.highlight||0))?A:I))}</div>`},
streak:t=>`<div class="icons" style="--s:${t.number<70?16:10}px">${R(t.number,i=>icon(i==t.number-1?"star":"dot",i==t.number-1?A:I))}</div>`,
days:t=>{const on=new Set(t.dates);return`<div class="icons" style="--s:11px;gap:3px">${R(days,i=>icon(t.icon,iso(i)>last?O:!t.dates||on.has(iso(i))?(t.dates?A:I):O))}</div>`},
crowd:t=>svg(300,120,R(5,r=>R(12,c=>`<g transform="translate(${c*25+2} ${r*23}) scale(.85)"><path fill="${r==4&&c==6?A:I}" opacity="${r==4&&c==6?1:.25+r*.15}" d="${icons.person}"/></g>`))),
list:t=>"",
stamps:t=>`<div class="stamps">${t.places.map(p=>`<span class="${p.favourite?"fav":""}">${e(p.name)}${p.date?`<small>${e(p.date)}</small>`:""}</span>`).join("")}</div>`,
shelf:t=>{const m=Math.max(...t.books.map(b=>b.pages||300));return`<div class="shelf">${t.books.map(b=>`<span class="${b.favourite?"fav":""}" style="height:${55+45*(b.pages||300)/m}%">${e(b.title)}</span>`).join("")}</div>`},
bars:t=>t.months?columns(t.months,M,t.wide?640:300):columns(t.bars.map(b=>b.value),t.bars.map(b=>b.label),t.wide?640:300),
stacks:t=>piles(t.months,M,t.wide?640:300,i=>i==top1(t.months)?A:I),
before_after:t=>piles([...t.before.piles,0,...t.after.piles],[t.before.label,...t.before.piles.slice(1).map(()=>""),"",t.after.label,...t.after.piles.slice(1).map(()=>"")],300,i=>i>t.before.piles.length?A:I),
blocks:t=>{const m=Math.max(...M.map((_,i)=>sum(t.kinds.map(k=>k.months[i])))),h=Math.min(12,130/m),c=[A,I,"var(--mid)",O,"var(--mid)",O];return svg(640,160,M.map((l,i)=>{let y=138;return t.kinds.map((k,j)=>R(k.months[i],()=>rect(i*53+6,y-=h,41,h-2,c[j],2))).join("")+label(i*53+26,156,l)}).join(""))+`<p class="words" style="margin:10px 0 0">${t.kinds.map((k,j)=>`<span style="color:${c[j]}">■</span> ${e(k.name)} ${sum(k.months)}`).join(" &nbsp; ")}</p>`},
climb:t=>{const p=Object.entries(t.totals).sort(),x=d=>(Date.parse(d)-Date.UTC(year,0,1))/864e5/days*w,w=t.wide?640:300,m=Math.max(...p.map(q=>q[1])),q=p.map(([d,v])=>`${x(d)},${110-v/m*100}`),l=q.at(-1).split(",");return svg(w,130,`<path d="M${q[0].split(",")[0]},110L${q.join("L")}L${l[0]},110z" fill="${A}" opacity=".14"/><path d="M${q.join("L")}" fill="none" stroke="${A}" stroke-width="3" stroke-linejoin="round"/>${dot(l[0],l[1],5,A)}${M.map((s,i)=>label(w/12*(i+.5),128,s)).join("")}`)},
clock:t=>{const m=Math.max(...t.hours);return svg(300,230,t.hours.map((v,i)=>`<g transform="translate(150 115) rotate(${i*15})">${rect(-6,-44-v/m*56,12,4+v/m*56,i==top1(t.hours)?A:I,4)}</g>`).join("")+[0,6,12,18].map((h,i)=>label(150+[0,28,0,-28][i],120+[-24,0,24,0][i],h)).join(""))},
calendar:t=>{const f=new Date(Date.UTC(year,0,1)).getUTCDay()+6,m=Math.max(...Object.values(t.days));return svg(640,88,R(days,i=>{const k=i+f%7,v=t.days[iso(i)]||0;return`<rect x="${(k/7|0)*12}" y="${k%7*12}" width="10" height="10" rx="2.5" fill="${v?A:O}" opacity="${v?.3+.7*Math.min(1,v/m*1.5):iso(i)>last?.4:1}"/>`}))},
years:t=>svg(300,Math.ceil(t.passport/10)*30,R(Math.ceil(t.passport),i=>{const f=Math.max(0,Math.min(1,t.age-i));return`<circle cx="${i%10*30+14}" cy="${(i/10|0)*30+14}" r="11.5" fill="${f>.5?I:"none"}" stroke="${f>.5?I:A}" stroke-width="1.5" stroke-dasharray="${f>.5?0:3}"/>`})),
barbell:t=>svg(300,90,rect(0,42,300,6,"var(--mid)")+rect(48,8,16,74,A)+rect(236,8,16,74,A)+(t.weight>70?rect(68,18,12,54,A)+rect(220,18,12,54,A):""))+rows((t.lifts||[]).map(l=>({name:l.name,value:l.reps}))),
record:t=>svg(300,230,dot(150,115,112,I)+R(13,i=>`<circle cx="150" cy="115" r="${46+i*5}" fill="none" stroke="var(--paper)" opacity=".2"/>`)+dot(150,115,40,A)+dot(150,115,4,"var(--paper)")+`<g style="--mid:var(--ink)">${label(150,100,t.label_top)}${label(150,138,t.label_bottom)}</g>`),
versus:t=>{const w=640/t.items.length,u=Math.max(...t.items.map(i=>i.up)),d=Math.max(...t.items.map(i=>i.down));return svg(640,240,t.items.map((o,i)=>{const x=i*w+w/2,a=o.up/u*70,b=o.down/d*70;return rect(x-28,100-a,56,a,I)+rect(x-28,130,56,b,A)+label(x,92-a,(t.up.prefix||"")+n(o.up))+label(x,120,o.name)+label(x,148+b,(t.down.prefix||"")+n(o.down))}).join(""))+`<p class="words" style="margin:0">above ${e(t.up.unit||t.up.prefix)}, below ${e(t.down.unit||t.down.prefix)}</p>`},
custom:t=>t.svg};
const rows=l=>{const m=Math.max(...l.map(r=>r.value||0))||1;return`<div>${l.map(r=>`<div class="row"><span>${e(r.name)}</span><span>${e(r.text??n(r.value))}</span><i style="width:${(r.value||0)/m*100}%"></i></div>`).join("")}</div>`};
const total=t=>t.number??(t.months?sum(t.months):t.kinds?sum(t.kinds.flatMap(k=>k.months)):t.days?sum(Object.values(t.days)):t.totals?Object.entries(t.totals).sort().at(-1)[1]:(t.dates||t.books||t.places)?.length??t.top??t.weight??(t.passport?Math.round((t.passport-t.age)*10)/10:t.kind=="days"?Math.round((Date.parse(last)-Date.UTC(year,0,1))/864e5)+1:0));
const across=["blocks","calendar","days","versus"],can=["bars","before_after","climb","crowd","list","shelf","stacks","stamps","streak","things","custom"];
page.innerHTML=`<p class="name">${e(D.name)}</p><h1>${e(D.title)}</h1><p class="lede">${e(D.lede)}</p>`+D.sections.map(s=>{const T=s.tiles;T.forEach(t=>{if(across.includes(t.kind))t.wide=true});const o=T.filter(t=>!t.wide),l=o.filter(t=>can.includes(t.kind)).at(-1);if(o.length%2&&l)l.wide=true;
return`<h2>${e(s.name)}</h2><div class="board">${T.map(t=>{const pre=t.prefix??(t.kind=="crowd"?"Top ":""),suf=t.suffix??(t.kind=="crowd"?"%":t.kind=="barbell"?" "+(t.unit||"kg"):"");return`<figure class="tile ${t.wide?"wide":""}"><b>${t.text?e(t.text):(t.exact===false?"~":"")+e(pre)+n(total(t))+e(suf)}</b><span class="words">${e(t.words)}</span><div class="art">${art[t.kind](t)}</div>${t.list?rows(t.list):""}</figure>`}).join("")}</div>`}).join("");
</script></body></html>
```

## 5 · After

Tell them the file opens anywhere and can go on any website, and that a screenshot is enough to post it. Sharing the canvas or artifact publishes it, so that needs their yes. Offer a post in their own words if they want one. Before they post it: did the people in it say yes, and is there anything an employer should not read?
