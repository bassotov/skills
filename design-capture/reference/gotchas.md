# When something is off

**The site answers 403, or shows a bot check.** It doesn't want automated browsers. Don't work around it. Ask for screenshots, or for the page saved from their own browser (File → Save), and run the scripts on that file.

**The page needs a login.** Same: a saved page or screenshots.

**The report says the first screen changed between visits.** Every script is a fresh visit, and many sites run A/B tests. Decide which version you describe, and say so.

**`--at` says the part is hidden.** On a phone that's a finding, not an error: the site drops it there.

**The nav or a scene looks different once you scroll.** `--scroll 1200` takes apart the screen as it stands at that point.

**The words in the walk are missing or half faded.** An animation was mid-way. Look at the same place in `desktop.png`, where everything is shown finished.

**`desktop.png` has a huge empty stretch, or shows one scene.** The page is pinned: scrolling plays a scene instead of moving down. The truth is in `walk/`.

**A layer in the exploded view looks grey or flat.** It has a blend mode (`overlay`, `multiply`) and only makes sense on top of the others. The caption says which.

**Small dots or icons sit on the wrong sheet.** Sheets are cut by paint order, and browsers paint small raised things late. On a page with many cards, take one card apart with `--at`.

**A glass layer looks empty.** `backdrop-filter` blurs what is behind it, and alone there's nothing behind it. The numbers are in `layers.md`.

**`--at` finds the wrong thing.** It takes the first match. Aim at text only that part has, then climb with `--up` until the region is right. Check `region.png`.

**Pseudo-elements.** Browsers give no exact box for `::before` and `::after`. If one is placed by a transform, its x and y in `layers.md` can be off. Trust the picture.

**The page draws on a canvas (WebGL, shaders).** You get pictures of it, not the way it's drawn. Say so under "Not known" and describe what it looks like.

**Speeds in the Motion table.** Measured from how far a layer moves while the page scrolls. 0 is pinned, 0.5 is a slow background. A pinned layer that also moves by itself can show an odd number: check it in `walk/`.

**The font table says "not stated in the file".** The licence text was stripped. Look the font up before using it.

**A font is a TRIAL file.** It happens on real sites. Never copy it, and don't take it as proof the font is free.
