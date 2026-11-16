-- set_photos.applescript <list.txt>
-- Each line of list.txt:  <person id> TAB <path to a small JPEG>
-- Prints one result line per person:  ok TAB id   or   fail TAB id TAB reason
-- Photos MUST be JPEG (apply.js shrinks them first: sips -Z 512 ... formatOptions 80, <= 200 KB). Do not use TIFF: it bloats every card to ~2 MB and breaks iCloud sync.
on run argv
	set listFile to item 1 of argv
	set theLines to paragraphs of (read POSIX file listFile as «class utf8»)
	set resultLines to {}
	tell application "Contacts"
		repeat with ln in theLines
			if (length of ln) > 0 then
				set AppleScript's text item delimiters to tab
				set cid to text item 1 of ln
				set fpath to text item 2 of ln
				set AppleScript's text item delimiters to ""
				try
					set img to (read (POSIX file fpath) as JPEG picture)
					set image of person id cid to img
					set end of resultLines to "ok" & tab & cid
				on error errMsg
					set end of resultLines to "fail" & tab & cid & tab & errMsg
				end try
			end if
		end repeat
		save
	end tell
	set AppleScript's text item delimiters to linefeed
	set outText to resultLines as text
	set AppleScript's text item delimiters to ""
	return outText
end run
