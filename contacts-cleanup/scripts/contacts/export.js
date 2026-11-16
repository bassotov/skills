// export.js - read every contact from Contacts.app with BULK property reads (fast) and print one JSON array.
//   osascript -l JavaScript export.js [--with-photos]
// Fields: id name first last middle nick org job dept note birthday phones[{label,value}] emails[] urls[] addresses(count) social[{service,user}]
//         created modified company(bool) isMe(bool) [hasImage(bool) with --with-photos: slow per-person image() check]
// Labels are Contacts' raw labels: _$!<Mobile>!$_ / _$!<Home>!$_ / _$!<Work>!$_, custom labels as plain text.
function run(argv) {
  const withPhotos = argv.indexOf('--with-photos') >= 0;
  const app = Application('Contacts');
  const P = app.people;
  const rd = f => { try { return f(); } catch (e) { return null; } };
  const ids = P.id();
  const n = ids.length;
  const col = f => { const v = rd(f); return Array.isArray(v) && v.length === n ? v : new Array(n).fill(null); };
  const names = col(() => P.name()), first = col(() => P.firstName()), last = col(() => P.lastName()), middle = col(() => P.middleName());
  const nick = col(() => P.nickname()), org = col(() => P.organization()), job = col(() => P.jobTitle()), dept = col(() => P.department());
  const note = col(() => P.note()), bday = col(() => P.birthDate()), created = col(() => P.creationDate()), modified = col(() => P.modificationDate());
  const company = col(() => P.company());
  const phV = col(() => P.phones.value()), phL = col(() => P.phones.label());
  const emV = col(() => P.emails.value()), emL = col(() => P.emails.label());
  const urV = col(() => P.urls.value()), urL = col(() => P.urls.label());
  const adr = col(() => P.addresses.formattedAddress());
  const spU = col(() => P.socialProfiles.userName()), spS = col(() => P.socialProfiles.serviceName());
  const me = rd(() => app.myCard.id());
  const zip = (v, l) => (v || []).map((x, j) => ({ label: l && l[j] !== undefined ? l[j] : null, value: x }));
  const out = ids.map((id, i) => ({
    id: id, name: names[i], first: first[i], last: last[i], middle: middle[i], nick: nick[i], org: org[i], job: job[i], dept: dept[i], note: note[i],
    birthday: bday[i], phones: zip(phV[i], phL[i]), emails: zip(emV[i], emL[i]), urls: zip(urV[i], urL[i]),
    addresses: (adr[i] || []).length, social: (spU[i] || []).map((u, j) => ({ service: (spS[i] || [])[j] || null, user: u })),
    created: created[i], modified: modified[i], company: company[i] === true, isMe: me !== null && id === me,
  }));
  if (withPhotos) out.forEach(c => { try { const im = P.byId(c.id).image(); c.hasImage = im !== null && im !== undefined; } catch (e) { c.hasImage = null; } });
  return JSON.stringify(out);
}
