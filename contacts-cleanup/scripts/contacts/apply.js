// apply.js - the write engine for macOS Contacts.app (JXA). Runs an ops file (see reference/contracts.md).
//
//   osascript -l JavaScript apply.js <ops.json> <journal.jsonl|-> [--dry-run] [--photo-script <set_photos.applescript>] [--tmpdir <dir>]
//
// Ops (applied in this order, whatever the order in the file): merge -> update/restore -> phones -> add/remove -> create -> photo -> delete.
//   merge   {"op":"merge","into":ID,"from":[ID...]}                   copies phones/emails/urls/addresses/note/org/job/nick/birthday from donors into
//                                                                       `into` (labels kept, phones deduped by last 10 digits, emails case-insensitive, urls normalised,
//                                                                       t.me/@id links dropped when a real t.me/<username> exists). Does NOT delete donors - emit delete ops.
//   update  {"op":"update","id":ID,"set":{first,last,middle,nick,org,job,dept,note},"clean_note":true,"note_append":"text"}   (clean_note strips read-only boilerplate / name-only notes; note_append adds a line)
//   phones  {"op":"phones","id":ID,"map":{"89000000005":"+7 900 000-00-04"},"dedupe":true}  values change IN PLACE (labels kept); dedupe default true
//   add     {"op":"add","id":ID,"phones":[{label,value}],"emails":[...],"urls":[...]}        skips values already on the card
//   remove  {"op":"remove","id":ID,"phones":[..],"emails":[..],"urls":[..],"urls_matching":"ms-outlook://"}   (urls_matching: substring, or "re:<regex>")
//   create  {"op":"create","ref":"new1","set":{first,last,...,birthday:ISO},"phones":[],"emails":[],"urls":[]}      later ops may use id == ref
//   photo   {"op":"photo","id":ID,"file":"/abs.jpg","only_if_empty":true}                    JPEG <= 512px, <= 200 KB (recompressed with sips), set via AppleScript
//   delete  {"op":"delete","id":ID,"name":"label only","force":false}                       refuses the "me" card unless force
//   restore {"op":"restore","id":ID,"state":{scalars..., phones:[{label,value}], emails:[], urls:[]}}   (used by undo.py)
// Optional top-level "guard":{"name_prefix":"ZZZ CCTEST"}: every touched card (and every created name) must start with the prefix, else the op fails.
//
// stdout protocol (one line each): OK/DRY/SKIP/FAIL <op> ...   PROGRESS n/total   SUMMARY {json}
ObjC.import('Foundation');

const app = Application('Contacts');
const sa = Application.currentApplication(); sa.includeStandardAdditions = true;

// ---------------------------------------------------------------- io
function outLine(s) {
  $.NSFileHandle.fileHandleWithStandardOutput.writeData($.NSString.stringWithString(s + '\n').dataUsingEncoding($.NSUTF8StringEncoding));
}
function readText(path) {
  return $.NSString.stringWithContentsOfFileEncodingError(path, $.NSUTF8StringEncoding, null).js;
}
function appendLine(path, s) {
  const fm = $.NSFileManager.defaultManager;
  if (!fm.fileExistsAtPath(path)) $.NSString.stringWithString('').writeToFileAtomicallyEncodingError(path, true, $.NSUTF8StringEncoding, null);
  const fh = $.NSFileHandle.fileHandleForWritingAtPath(path);
  fh.seekToEndOfFile;
  fh.writeData($.NSString.stringWithString(s + '\n').dataUsingEncoding($.NSUTF8StringEncoding));
  fh.closeFile;
}
function fileSize(path) {
  const a = $.NSFileManager.defaultManager.attributesOfItemAtPathError(path, null);
  return a && a.js ? Number(ObjC.unwrap(a.objectForKey('NSFileSize'))) : -1;
}
function fileExists(path) { return $.NSFileManager.defaultManager.fileExistsAtPath(path); }
const shq = s => "'" + String(s).replace(/'/g, "'\\''") + "'";

// ---------------------------------------------------------------- helpers
const s_ = v => (v === null || v === undefined) ? '' : String(v);
const digits = v => s_(v).replace(/\D/g, '');
const key10 = v => digits(v).slice(-10);
const urlKey = u => s_(u).trim().toLowerCase().replace(/^[a-z][a-z0-9+.-]*:\/\//, '').replace(/^www\./, '').replace(/\/+$/, '');
const emailKey = e => s_(e).trim().toLowerCase();
const normText = t => s_(t).replace(/\s+/g, ' ').trim().toLowerCase();
const isTgIdUrl = u => /t\.me\/@id\d+/i.test(u);
const isRealTg = u => /(?:^|\/\/)(?:www\.)?t\.me\/(?!@id\d+)[A-Za-z0-9_]{3,}/i.test(u);
const RO_RE = /this contact is read-only|read-only contact|только для чтения/i;
const STD = { mobile: 'Mobile', home: 'Home', work: 'Work', other: 'Other', iphone: 'iPhone', main: 'Main', homefax: 'HomeFax', workfax: 'WorkFax', pager: 'Pager', homepage: 'HomePage', school: 'School', icloud: 'iCloud' };
function rawLabel(l, dflt) {
  if (!l) return dflt || '_$!<Mobile>!$_';
  if (/^_\$!<.*>!\$_$/.test(l)) return l;
  const k = l.trim().toLowerCase();
  return STD[k] ? '_$!<' + STD[k] + '>!$_' : l;
}
const clone = o => JSON.parse(JSON.stringify(o));
const SETTERS = { first: 'firstName', last: 'lastName', middle: 'middleName', nick: 'nickname', org: 'organization', job: 'jobTitle', dept: 'department', note: 'note' };
const SCALARS = Object.keys(SETTERS);
const KEYFN = { phones: key10, emails: emailKey, urls: urlKey };
const CTOR = { phones: v => app.Phone(v), emails: v => app.Email(v), urls: v => app.Url(v) };

function zip(labels, values) {
  const out = [];
  for (let i = 0; i < values.length; i++) out.push({ label: s_(labels[i]), value: s_(values[i]), src: i });
  return out;
}
function readCard(p, withAddr) {
  const c = {
    id: p.id(), name: s_(p.name()), first: s_(p.firstName()), last: s_(p.lastName()), middle: s_(p.middleName()), nick: s_(p.nickname()),
    org: s_(p.organization()), job: s_(p.jobTitle()), dept: s_(p.department()), note: s_(p.note()),
    phones: zip(p.phones.label(), p.phones.value()), emails: zip(p.emails.label(), p.emails.value()), urls: zip(p.urls.label(), p.urls.value()),
  };
  if (withAddr) {
    const f = p.addresses.formattedAddress();
    const st = p.addresses.street(), ci = p.addresses.city(), sta = p.addresses.state(), zi = p.addresses.zip(), co = p.addresses.country(), la = p.addresses.label();
    c.addresses = f.map((x, i) => ({ formatted: s_(x), street: s_(st[i]), city: s_(ci[i]), state: s_(sta[i]), zip: s_(zi[i]), country: s_(co[i]), label: s_(la[i]) }));
    const b = p.birthDate();
    c.birthday = b ? b.toISOString() : null;
    c._birthDate = b || null;
  }
  return c;
}
function strip(c) {
  if (!c) return c;
  const o = {};
  ['id', 'name'].concat(SCALARS).forEach(k => { if (c[k] !== undefined) o[k] = c[k]; });
  ['phones', 'emails', 'urls'].forEach(k => { if (c[k]) o[k] = c[k].map(e => ({ label: e.label, value: e.value })); });
  if (c.addresses) o.addresses = c.addresses.map(a => a.formatted);
  if (c.birthday !== undefined) o.birthday = c.birthday;
  return o;
}

function diffText(b, a) {
  const d = [];
  SCALARS.forEach(k => { if (b[k] !== a[k]) d.push(k + ': ' + JSON.stringify(b[k]).slice(0, 60) + ' -> ' + JSON.stringify(a[k]).slice(0, 60)); });
  ['phones', 'emails', 'urls'].forEach(k => {
    const keep = new Set(a[k].filter(e => e.src !== null && e.src !== undefined).map(e => e.src));
    a[k].forEach(e => {
      if (e.src === null || e.src === undefined) d.push('+' + k.slice(0, -1) + ' ' + e.value);
      else if (b[k][e.src].value !== e.value) d.push('~' + k.slice(0, -1) + ' ' + b[k][e.src].value + ' -> ' + e.value);
      else if (b[k][e.src].label !== e.label) d.push('~' + k.slice(0, -1) + ' label ' + b[k][e.src].label + ' -> ' + e.label);
    });
    b[k].forEach((e, i) => { if (!keep.has(i)) d.push('-' + k.slice(0, -1) + ' ' + e.value); });
  });
  if (a._addAddr && a._addAddr.length) a._addAddr.forEach(x => d.push('+address ' + x.formatted.replace(/\n+/g, ', ')));
  if (a._setBirth) d.push('+birthday');
  return d;
}

function writeList(p, kind, before, after) {
  const coll = p[kind];
  after.forEach(e => {
    if (e.src === null || e.src === undefined) return;
    const b = before[e.src];
    if (b.value !== e.value) coll[e.src].value = e.value;
    if (b.label !== e.label) coll[e.src].label = e.label;
  });
  const keep = new Set(after.filter(e => e.src !== null && e.src !== undefined).map(e => e.src));
  for (let i = before.length - 1; i >= 0; i--) if (!keep.has(i)) app.delete(coll[i]);
  after.filter(e => e.src === null || e.src === undefined).forEach(e => coll.push(CTOR[kind]({ label: e.label, value: e.value })));
}
function writeCard(p, before, after) {
  SCALARS.forEach(k => { if (before[k] !== after[k]) p[SETTERS[k]] = after[k]; });
  ['phones', 'emails', 'urls'].forEach(k => writeList(p, k, before[k], after[k]));
  (after._addAddr || []).forEach(a => p.addresses.push(app.Address({ street: a.street, city: a.city, state: a.state, zip: a.zip, country: a.country, label: a.label || '_$!<Home>!$_' })));
  if (after._setBirth) p.birthDate = after._setBirth;
}

function addEntry(list, kind, label, value, dflt) {
  const k = KEYFN[kind](value);
  if (!s_(value).trim()) return false;
  if (k && list.some(e => KEYFN[kind](e.value) === k)) return false;
  list.push({ label: rawLabel(label, dflt), value: value, src: null });
  return true;
}

// ---------------------------------------------------------------- context
let CTX = null;
function guard(name) {
  const g = CTX.file.guard && CTX.file.guard.name_prefix;
  if (g && !s_(name).startsWith(g)) throw new Error('guard: "' + name + '" does not start with "' + g + '" - refusing');
}
function resolve(id) { return CTX.refs[id] || id; }
// Per-card reads cost ~0.25 s each in Contacts.app; for big batches we read the whole book ONCE with bulk reads and serve
// before-states from that cache. A card touched by a write op is marked dirty and re-read fresh afterwards.
let CACHE = null;
const DIRTY = {}, CREATED = {};
function loadCache() {
  const P = app.people;
  const ids = P.id(), n = ids.length;
  const col = f => { try { const v = f(); return (Array.isArray(v) && v.length === n) ? v : null; } catch (e) { return null; } };
  const A = { name: col(() => P.name()), first: col(() => P.firstName()), last: col(() => P.lastName()), middle: col(() => P.middleName()), nick: col(() => P.nickname()),
    org: col(() => P.organization()), job: col(() => P.jobTitle()), dept: col(() => P.department()), note: col(() => P.note()),
    phL: col(() => P.phones.label()), phV: col(() => P.phones.value()), emL: col(() => P.emails.label()), emV: col(() => P.emails.value()),
    urL: col(() => P.urls.label()), urV: col(() => P.urls.value()), adr: col(() => P.addresses.formattedAddress()) };
  if (Object.keys(A).some(k => A[k] === null)) return false;
  CACHE = {};
  ids.forEach((id, i) => {
    CACHE[id] = { id: id, name: s_(A.name[i]), first: s_(A.first[i]), last: s_(A.last[i]), middle: s_(A.middle[i]), nick: s_(A.nick[i]), org: s_(A.org[i]),
      job: s_(A.job[i]), dept: s_(A.dept[i]), note: s_(A.note[i]), phones: zip(A.phL[i], A.phV[i]), emails: zip(A.emL[i], A.emV[i]), urls: zip(A.urL[i], A.urV[i]),
      addresses: (A.adr[i] || []).map(f => ({ formatted: s_(f) })) };
  });
  return true;
}
function open(id, fresh) {
  const rid = resolve(id);
  if (CACHE && !fresh && !DIRTY[rid]) {
    if (CACHE[rid]) return { p: app.people.byId(rid), c: CACHE[rid] };
    if (!CREATED[rid]) return null;               // cache is complete: unknown id = not found
  }
  const p = app.people.byId(rid);
  let c;
  try { c = readCard(p, !!fresh); } catch (e) { return null; }
  return { p: p, c: c };
}
let _me;
const myId = () => { if (_me === undefined) { try { _me = app.myCard.id(); } catch (e) { _me = null; } } return _me; };

// ---------------------------------------------------------------- handlers
const H = {};

function cardOp(op, id, mutate) {
  const o = open(id, false);
  if (!o) return { skip: 'card not found ' + id };
  guard(o.c.name);
  const before = o.c, after = clone(before);
  after._addAddr = []; after._setBirth = null;
  const note = mutate(after, before, o.p);
  const diff = diffText(before, after);
  if (!diff.length) return { skip: 'nothing to change' + (note ? ' (' + note + ')' : ''), name: before.name };
  if (!CTX.dry) { writeCard(o.p, before, after); DIRTY[before.id] = true; }
  return { id: before.id, name: before.name, diff: diff, before: strip(before), after: strip(Object.assign(after, { id: before.id, name: before.name })) };
}

function cleanNote(note, name) {
  const kept = s_(note).split(/\n+/).filter(p => p.trim() && !RO_RE.test(p)).join('\n').trim();
  return normText(kept) === normText(name) ? '' : kept;
}
H.update = op => cardOp(op, op.id, after => {
  Object.keys(op.set || {}).forEach(k => { if (SETTERS[k]) after[k] = s_(op.set[k]); else throw new Error('unknown field ' + k); });
  if (op.clean_note) after.note = cleanNote(after.note, after.name);
  if (op.note_append) {
    const n = s_(op.note_append).trim();
    if (n && normText(after.note).indexOf(normText(n)) < 0) after.note = after.note.trim() ? after.note.replace(/\s+$/, '') + '\n' + n : n;
  }
});

H.restore = op => cardOp(op, op.id, after => {
  const st = op.state || {};
  SCALARS.forEach(k => { if (st[k] !== undefined) after[k] = s_(st[k]); });
  ['phones', 'emails', 'urls'].forEach(kind => {
    if (!st[kind]) return;
    const used = new Set();
    after[kind] = st[kind].map(t => {
      const i = after[kind].findIndex((e, ix) => !used.has(ix) && e.value === t.value && e.label === t.label);
      if (i >= 0) { used.add(i); return { label: t.label, value: t.value, src: after[kind][i].src }; }
      return { label: t.label, value: t.value, src: null };
    });
  });
});

H.phones = op => cardOp(op, op.id, after => {
  const map = op.map || {}, seen = new Set(), out = [];
  after.phones.forEach(e => {
    const nv = Object.prototype.hasOwnProperty.call(map, e.value) ? map[e.value] : e.value;
    const k = key10(nv);
    if (op.dedupe !== false && k && seen.has(k)) return;
    seen.add(k);
    out.push({ label: e.label, value: nv, src: e.src });
  });
  after.phones = out;
});

H.add = op => cardOp(op, op.id, after => {
  (op.phones || []).forEach(x => addEntry(after.phones, 'phones', x.label, x.value, '_$!<Mobile>!$_'));
  (op.emails || []).forEach(x => addEntry(after.emails, 'emails', x.label, x.value, '_$!<Other>!$_'));
  (op.urls || []).forEach(x => addEntry(after.urls, 'urls', x.label, x.value, '_$!<HomePage>!$_'));
});

H.remove = op => cardOp(op, op.id, after => {
  const dropP = new Set((op.phones || []).map(key10)), dropE = new Set((op.emails || []).map(emailKey)), dropU = new Set((op.urls || []).map(urlKey));
  let re = null, sub = null;
  if (op.urls_matching) {
    if (op.urls_matching.indexOf('re:') === 0) { try { re = new RegExp(op.urls_matching.slice(3), 'i'); } catch (e) { sub = op.urls_matching.slice(3).toLowerCase(); } }
    else sub = op.urls_matching.toLowerCase();
  }
  after.phones = after.phones.filter(e => !(key10(e.value) && dropP.has(key10(e.value))));
  after.emails = after.emails.filter(e => !dropE.has(emailKey(e.value)));
  after.urls = after.urls.filter(e => !(dropU.has(urlKey(e.value)) || (re && re.test(e.value)) || (sub && e.value.toLowerCase().indexOf(sub) >= 0)));
});

H.merge = op => {
  const donors = [];
  (op.from || []).forEach(d => { const o = open(d, true); if (o) { guard(o.c.name); donors.push(o.c); } });
  if (!donors.length) return { skip: 'no donors found' };
  const o = open(op.into, true);
  if (!o) return { skip: 'card not found ' + op.into };
  guard(o.c.name);
  const before = o.c, after = clone(before);
  after._addAddr = []; after._setBirth = null;
  const realTg = after.urls.some(e => isRealTg(e.value)) || donors.some(d => d.urls.some(e => isRealTg(e.value)));
  const haveAddr = new Set(before.addresses.map(a => normText(a.formatted)));
  donors.forEach(d => {
    d.phones.forEach(e => addEntry(after.phones, 'phones', e.label, e.value));
    d.emails.forEach(e => addEntry(after.emails, 'emails', e.label, e.value));
    d.urls.forEach(e => { if (realTg && isTgIdUrl(e.value)) return; addEntry(after.urls, 'urls', e.label, e.value); });
    ['org', 'job', 'dept', 'nick', 'middle'].forEach(k => { if (!after[k] && d[k]) after[k] = d[k]; });
    const n = s_(d.note).trim();
    if (n && !RO_RE.test(n) && normText(n) !== normText(d.name) && normText(n) !== normText(after.name) && normText(after.note).indexOf(normText(n)) < 0)
      after.note = after.note.trim() ? after.note.replace(/\s+$/, '') + '\n' + n : n;
    d.addresses.forEach(a => { const k = normText(a.formatted); if (k && !haveAddr.has(k)) { haveAddr.add(k); after._addAddr.push(a); } });
    if (d._birthDate && !before._birthDate && !after._setBirth) after._setBirth = d._birthDate;
  });
  const diff = diffText(before, after);
  if (!diff.length) return { skip: 'nothing to merge', name: before.name };
  if (!CTX.dry) { writeCard(o.p, before, after); DIRTY[before.id] = true; }
  return { id: before.id, name: before.name, diff: diff, before: strip(before), after: strip(Object.assign(after, { id: before.id, name: before.name })), extra: { donors: donors.map(strip) }, merged: donors.length };
};

H.create = op => {
  const set = op.set || {};
  const name = [set.first, set.last].filter(Boolean).join(' ') || set.org || '';
  guard(name);
  const lists = { phones: [], emails: [], urls: [] };
  (op.phones || []).forEach(x => addEntry(lists.phones, 'phones', x.label, x.value, '_$!<Mobile>!$_'));
  (op.emails || []).forEach(x => addEntry(lists.emails, 'emails', x.label, x.value, '_$!<Other>!$_'));
  (op.urls || []).forEach(x => addEntry(lists.urls, 'urls', x.label, x.value, '_$!<HomePage>!$_'));
  const diff = ['create ' + JSON.stringify(name)].concat(lists.phones.map(e => '+phone ' + e.value), lists.emails.map(e => '+email ' + e.value), lists.urls.map(e => '+url ' + e.value));
  let id = '(new)';
  if (!CTX.dry) {
    const props = {};
    SCALARS.forEach(k => { if (set[k]) props[SETTERS[k]] = s_(set[k]); });
    const p = app.Person(props);
    app.people.push(p);
    if (set.birthday) { try { p.birthDate = new Date(set.birthday); } catch (e) {} }
    ['phones', 'emails', 'urls'].forEach(k => lists[k].forEach(e => p[k].push(CTOR[k]({ label: e.label, value: e.value }))));
    id = p.id();
    CREATED[id] = true;
    if (op.ref) CTX.refs[op.ref] = id;
  } else if (op.ref) CTX.refs[op.ref] = '__dry_ref__' + op.ref;
  return { id: id, name: name, diff: diff, before: null, after: { id: id, name: name, set: set, phones: lists.phones.map(e => ({ label: e.label, value: e.value })), emails: lists.emails.map(e => ({ label: e.label, value: e.value })), urls: lists.urls.map(e => ({ label: e.label, value: e.value })) } };
};

H.delete = op => {
  const o = open(op.id, !CACHE);
  if (!o) return { skip: 'card not found ' + op.id };
  guard(o.c.name);
  if (!op.force && myId() && myId() === o.c.id) return { skip: 'refusing to delete your own "me" card' };
  if (!CTX.dry) { app.delete(o.p); DIRTY[o.c.id] = true; }
  return { id: o.c.id, name: o.c.name, diff: ['delete'], before: strip(o.c), after: null };
};

// photos are batched (one AppleScript run); see processPhotos
H.photo = op => { throw new Error('photo ops are batched'); };

// ---------------------------------------------------------------- photos
const MAX_PHOTO = 200 * 1024;
function preparePhoto(src, tmp, idx) {
  const out = tmp + '/p' + idx + '.jpg';
  const attempts = [[512, 80], [512, 60], [400, 50], [320, 40]];
  for (const [dim, q] of attempts) {
    sa.doShellScript('/usr/bin/sips -Z ' + dim + ' -s format jpeg -s formatOptions ' + q + ' ' + shq(src) + ' --out ' + shq(out));
    const sz = fileSize(out);
    if (sz > 0 && sz <= MAX_PHOTO) return { file: out, bytes: sz };
  }
  return null;
}
function processPhotos(photoOps, emit) {
  const tmp = CTX.tmpdir + '/cc-photos-' + Date.now();
  if (!CTX.dry) sa.doShellScript('mkdir -p ' + shq(tmp));
  const list = [], meta = {};
  photoOps.forEach((op, i) => {
    try {
      if (CTX.dry && /^__dry_ref__/.test(resolve(op.id))) { emit(op, { id: op.id, name: '(new card)', diff: ['photo ' + op.file], before: { hadImage: false }, after: { file: op.file } }); return; }
      const o = open(op.id, false);
      if (!o) { emit(op, { skip: 'card not found ' + op.id }); return; }
      guard(o.c.name);
      if (!op.file || !fileExists(op.file)) { emit(op, { skip: 'photo file missing: ' + op.file }); return; }
      if (op.only_if_empty !== false) {
        const img = o.p.image();
        if (img !== null && img !== undefined) { emit(op, { skip: 'already has a photo' }); return; }
      }
      if (CTX.dry) { emit(op, { id: o.c.id, name: o.c.name, diff: ['photo ' + op.file], before: { hadImage: false }, after: { file: op.file } }); return; }
      const prep = preparePhoto(op.file, tmp, i);
      if (!prep) { emit(op, { fail: 'could not shrink photo under 200 KB' }); return; }
      list.push(o.c.id + '\t' + prep.file);
      meta[o.c.id] = { op: op, name: o.c.name, bytes: prep.bytes };
    } catch (e) { emit(op, { fail: String(e) }); }
  });
  if (CTX.dry || !list.length) return;
  const listFile = tmp + '/list.txt';
  $.NSString.stringWithString(list.join('\n') + '\n').writeToFileAtomicallyEncodingError(listFile, true, $.NSUTF8StringEncoding, null);
  const res = sa.doShellScript('/usr/bin/osascript ' + shq(CTX.photoScript) + ' ' + shq(listFile));
  const seen = {};
  res.split(/\r|\n/).forEach(line => {
    const t = line.split('\t');
    if (t[0] === 'ok' && meta[t[1]]) { seen[t[1]] = 1; const m = meta[t[1]]; emit(m.op, { id: t[1], name: m.name, diff: ['photo ' + m.bytes + ' bytes'], before: { hadImage: false }, after: { file: m.op.file, bytes: m.bytes } }); }
    else if (t[0] === 'fail' && meta[t[1]]) { seen[t[1]] = 1; emit(meta[t[1]].op, { fail: t.slice(2).join(' ') }); }
  });
  Object.keys(meta).forEach(id => { if (!seen[id]) emit(meta[id].op, { fail: 'no result from AppleScript' }); });
  sa.doShellScript('rm -rf ' + shq(tmp));
}

// ---------------------------------------------------------------- driver
const RANK = { merge: 0, update: 1, restore: 1, phones: 2, add: 3, remove: 3, create: 4, photo: 5, delete: 6 };

function run(argv) {
  const args = argv.slice();
  const dry = args.indexOf('--dry-run') >= 0;
  const flagVal = f => { const i = args.indexOf(f); return i >= 0 ? args[i + 1] : null; };
  const photoScript = flagVal('--photo-script');
  const tmpdir = flagVal('--tmpdir') || '/tmp';
  const pos = args.filter((a, i) => a.indexOf('--') !== 0 && !(i > 0 && /^--(photo-script|tmpdir)$/.test(args[i - 1])));
  const file = JSON.parse(readText(pos[0]));
  const journal = pos[1] && pos[1] !== '-' && !dry ? pos[1] : null;
  CTX = { file: file, dry: dry, refs: {}, photoScript: photoScript, tmpdir: tmpdir };

  const ops = (file.ops || []).map((o, i) => ({ o: o, i: i })).filter(x => x.o && x.o.op);
  ops.sort((a, b) => ((RANK[a.o.op] === undefined ? 9 : RANK[a.o.op]) - (RANK[b.o.op] === undefined ? 9 : RANK[b.o.op])) || (a.i - b.i));
  const total = ops.length;
  if (total >= 10) { try { if (loadCache()) outLine('INFO read ' + Object.keys(CACHE).length + ' cards in bulk'); } catch (e) { CACHE = null; } }
  const S = { dry: dry, total: total, ok: 0, failed: 0, skipped: 0, by_op: {}, deleted: 0, merged_groups: 0, merged_cards: 0, photos: 0, created: 0, journal: journal };
  let n = 0, sinceSave = 0;
  const tag = dry ? 'DRY' : 'OK';

  function emit(op, r) {
    n++;
    const label = op.op + ' ' + (r.id || op.id || op.into || '') + (r.name ? ' "' + r.name + '"' : '');
    if (r.fail) { S.failed++; outLine('FAIL ' + label + ': ' + r.fail); if (journal) appendLine(journal, JSON.stringify({ t: new Date().toISOString(), op: op.op, id: op.id || op.into || null, ok: false, error: r.fail })); }
    else if (r.skip) { S.skipped++; outLine('SKIP ' + label + ': ' + r.skip); }
    else {
      S.ok++; S.by_op[op.op] = (S.by_op[op.op] || 0) + 1;
      if (op.op === 'delete') S.deleted++;
      if (op.op === 'merge') { S.merged_groups++; S.merged_cards += r.merged || 0; }
      if (op.op === 'photo') S.photos++;
      if (op.op === 'create') S.created++;
      outLine(tag + ' ' + label + (r.diff && r.diff.length ? ': ' + r.diff.slice(0, 8).join('; ') + (r.diff.length > 8 ? ' ...(+' + (r.diff.length - 8) + ')' : '') : ''));
      if (journal) appendLine(journal, JSON.stringify({ t: new Date().toISOString(), op: op.op, id: r.id || op.id || op.into || null, ok: true, name: r.name || null, op_spec: op.op === 'delete' ? undefined : op, before: r.before, after: r.after, donors: r.extra && r.extra.donors, ref: op.ref }));
    }
    outLine('PROGRESS ' + n + '/' + total);
    if (!dry && ['merge', 'update', 'restore', 'phones', 'add', 'remove', 'create', 'delete'].indexOf(op.op) >= 0 && ++sinceSave >= 25) { app.save(); sinceSave = 0; }
  }

  let photoDone = false;
  for (const x of ops) {
    const op = x.o;
    if (op.op === 'photo') {
      if (!photoDone) { photoDone = true; if (!dry && sinceSave) { app.save(); sinceSave = 0; } processPhotos(ops.filter(y => y.o.op === 'photo').map(y => y.o), emit); }
      continue;
    }
    if (!H[op.op]) { emit(op, { fail: 'unknown op ' + op.op }); continue; }
    try { emit(op, H[op.op](op)); } catch (e) { emit(op, { fail: String(e) }); }
  }
  if (!dry) app.save();
  try { S.people = app.people.length; } catch (e) { S.people = null; }
  outLine('SUMMARY ' + JSON.stringify(S));
  return '';
}
