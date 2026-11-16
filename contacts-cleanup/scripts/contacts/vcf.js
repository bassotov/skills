// vcf.js - write every contact as vCard 3.0 (with photos) into one .vcf file.
//   osascript -l JavaScript vcf.js <out.vcf>
// Tries the fast bulk call app.people.vcard() first; if Contacts refuses (-1741 / "An error occurred" on big cards) falls back to a
// per-person loop and appends to the file in chunks. Prints PROGRESS n/total lines, then a final JSON summary line.
ObjC.import('Foundation');
function outLine(s) { $.NSFileHandle.fileHandleWithStandardOutput.writeData($.NSString.stringWithString(s + '\n').dataUsingEncoding($.NSUTF8StringEncoding)); }
function run(argv) {
  const path = argv[0];
  const app = Application('Contacts');
  const ids = app.people.id();
  const total = ids.length;
  const write = (str, append) => {
    if (!append) { $.NSString.stringWithString(str).writeToFileAtomicallyEncodingError(path, true, $.NSUTF8StringEncoding, null); return; }
    const fh = $.NSFileHandle.fileHandleForWritingAtPath(path);
    fh.seekToEndOfFile;
    fh.writeData($.NSString.stringWithString(str).dataUsingEncoding($.NSUTF8StringEncoding));
    fh.closeFile;
  };
  let mode = 'bulk', failed = [], written = 0;
  try {
    const v = app.people.vcard();
    const text = Array.isArray(v) ? v.join('') : String(v);
    write(text, false);
    written = total;
  } catch (e) {
    mode = 'per-person';
    write('', false);
    let buf = [];
    for (let i = 0; i < total; i++) {
      try { buf.push(app.people.byId(ids[i]).vcard()); written++; } catch (err) { failed.push(ids[i]); }
      if (buf.length >= 20 || i === total - 1) { if (buf.length) write(buf.join(''), true); buf = []; }
      if (i % 25 === 0 || i === total - 1) outLine('PROGRESS ' + (i + 1) + '/' + total);
    }
  }
  outLine(JSON.stringify({ mode: mode, people: total, written: written, failed: failed }));
  return '';
}
