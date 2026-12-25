# PVR — website

The product site for **PVR**, a signal recorder and analyser for Siemens
S7-300/400/1200/1500 PLCs, and for **PVR SCADA Server**, its always-on server (PVR 3.2.1: one product, one setup for both). Published with GitHub Pages at
<https://www.processvaluerecorder.com/>.

Support: <support@processvaluerecorder.com> · information and licences: <info@processvaluerecorder.com> · licence portal:
<https://license.processvaluerecorder.com/>

## Structure

```
_src/               the SOURCES of the pages: one file per page, both languages in it. Not served by GitHub Pages
                    (a folder whose name starts with _), and marked noindex in case it ever were
index.html          the product story (hero, workspace, speed, analysis, editions, FAQ)
datasheet.html      the technical datasheet of PVR, DS-PVR-32 — prints as a proper document
scada.html          the product story of PVR SCADA Server (hero, how it works, pages, history, alarms, licence, FAQ)
datasheet-scada.html  the technical datasheet of the server, DS-PVRS-32
faq.html            licensing, requirements and procedures, with the server's own group
quickstart.html     from installing to the first recorded file, in ten steps
whats-new.html      what is new in the current version (its source is written by the product's release tools)
it/                 the same seven pages in Italian
404.html            served by GitHub Pages for unknown paths; the only page that keeps both languages
sitemap.xml         every page of both languages, each with its other language
llms.txt            what the site is and where its pages are, for the programs that read it for an AI assistant
robots.txt, BingSiteAuth.xml, <32 hex>.txt, CNAME   for the search engines and for the domain: never remove them
favicon.ico, site.webmanifest, assets/favicon-*.png, assets/apple-touch-icon.png   the icons
assets/img/card-*.jpg   the picture shown when a page is shared (1200 x 630, one per product and language)
EULA.txt, EULA_SCADA.txt, THIRD-PARTY-NOTICES*.txt   the legal texts of the installations, readable before buying
assets/css/site.css one stylesheet: design tokens, components, animations
assets/js/site.js   one script: language links, small-screen menu, lightbox, call-outs, function wall
assets/js/functions.js   generated — the 175 expression functions the application accepts
assets/img/         generated — every screenshot and campaign image the site uses (scada-*: the server's pages)
tools/build_site.py      writes the pages from _src (below)
tools/build-assets.py    regenerates assets/img from the original screenshots
```

No framework and no dependency beyond the Google Fonts stylesheet: the pages are plain HTML5, written by one Python
script that needs no package.

## One source, one page per language

**Edit the files in `_src`, never the pages:** every page at the root and in `it/` is written again at each build.

```bash
python tools/build_site.py            # writes the pages
python tools/build_site.py --check    # writes nothing; fails when a page is not the one its source gives
```

In a source, Italian and English sit side by side, marked `data-it` and `data-en`; anything unmarked is for both.
A text inside an attribute is English, with its Italian one beside it: `alt="..." data-alt-it="..."` (the same for
`aria-label`, `placeholder`, `title`). The title and the description of the page, per language, are on `<body>`
(`data-title-en`, `data-title-it`, `data-desc-en`, `data-desc-it`). Adding copy means adding both variants: the build
stops when the two languages of a source do not have the same number of marked elements, or when a picture has a
description and no Italian one.

From each source the build writes two pages with one language each — English at the address of always, Italian under
`it/` — because a search engine reads one language per address. It also writes what belongs to the head of a page and
must agree between the two: title, description, the page's own address (`canonical`), the links between the two
languages (`hreflang`), the preview shown when the page is shared, the icons, the name of the site and the path of the
page for the search engines; then `sitemap.xml`, `llms.txt` and `404.html`. A source that carries one of those in its
head stops the build.

The `IT / EN` links at the top lead to the same page in the other language and keep the place in the page; the choice
is remembered. An English page leads an Italian browser to its Italian page only while no choice was made.

A new page: add its source to `_src` and one line to `PAGES` in `tools/build_site.py`.

## Images

`tools/build-assets.py` crops and converts the original screenshots (they live outside this
repository) into `assets/img`. The server's screenshots (`scada-*`) are taken of the shipped build
serving the test bench's simulated CPU, with Edge headless, and the same two rules apply. Two rules are part of the script and must stay:

1. **The LOG panel of the Live window is never published.** It is cropped out of every shot.
2. **Nothing is retouched.** Values, names and timings in the screenshots are the ones the
   application really showed; the only operations are a rectangular crop and a resize.

```bash
python tools/build-assets.py      # needs Pillow
```

The `art-*` files are a different thing: art-directed campaign illustrations, used only for the
full-bleed bands and the social preview. They are not product proof — the real screenshots are —
and nothing in them should be read as an application output.

`assets/js/functions.js` is generated from the application's own function registry, so the list
the site shows is the list the expression editor accepts.

## Claims

Every figure on the site is either measured or explicitly framed as an illustration. The
sampling numbers in the speed section come from the application's test bench (100 channels at
1 ms against simulated controllers, with the interface deliberately under load) and are labelled
as such; the site never promises a rate for a real plant, because that depends on the CPU.

© 2026 Leonardo Dogariu. Siemens, SIMATIC, S7 and TIA Portal are trademarks of Siemens AG;
this product is not affiliated with Siemens AG.
