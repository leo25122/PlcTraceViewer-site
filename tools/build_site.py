#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Writes the pages of the site from their sources.

    python tools/build_site.py            writes the pages
    python tools/build_site.py --check    writes nothing; exit 1 when a page is not the one its source gives

The sources are in _src, one file per page, with BOTH languages in it: an element marked data-it is Italian, one marked
data-en is English, anything else is for both. A text in an attribute (alt, aria-label, placeholder, title) is English, with
its Italian one beside it in data-alt-it, data-aria-label-it, data-placeholder-it, data-title-it. The title and the description
of each language are on <body> (data-title-it, data-title-en, data-desc-it, data-desc-en); data-card chooses the picture of the
link preview. A source says "noindex": it is not a page of the site (GitHub Pages does not serve a folder whose name starts
with _), and were it ever served no search engine would take it. The build takes that line away from the pages.

From each source two pages are written, each with ONE language, so that a search engine reads one language per address:

    <page>.html        English (the addresses of always)
    it/<page>.html     Italian

each with its head: title, description, its own address (canonical), the links between the two languages (hreflang), the
preview of the link when it is shared, the icons, what a search engine reads about the site. Also written: sitemap.xml,
llms.txt and 404.html (the only page that keeps both languages: it is shown for any address that does not exist).

A visitor whose browser is Italian, and who never chose a language, is led from an English page to the Italian one.

EDIT THE SOURCES, NEVER THE PAGES: every page is written again at each build. A new page goes in PAGES below.
"""
import datetime, hashlib, html, io, json, os, re, subprocess, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '_src')
SITE = 'https://www.processvaluerecorder.com/'
SHORT, LONG = 'PVR', 'PVR – Process Value Recorder'
RELEASES = 'https://github.com/leo25122/pvr-site/releases/latest'
PORTAL = 'https://license.processvaluerecorder.com/'
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
OTHER = {'en': 'it', 'it': 'en'}
TEXT_ATTR = re.compile(r'data-(alt|aria-label|placeholder|title)-it')
NOINDEX = '<meta name="robots" content="noindex">\n'
LOCALE = {'en': 'en_US', 'it': 'it_IT'}
# The pages, in the order of the sitemap. The short names are for the path shown in the search results and for llms.txt.
PAGES = [('index.html', 'Home', 'Home'), ('scada.html', 'PVR SCADA Server', 'PVR SCADA Server'), ('datasheet.html', 'Datasheet', 'Scheda tecnica'),
         ('datasheet-scada.html', 'Server datasheet', 'Scheda tecnica del server'), ('quickstart.html', 'Quick start', 'Guida rapida'),
         ('faq.html', 'FAQ', 'FAQ'), ('whats-new.html', "What's new", 'Novità')]
CARD_ALT = {'pvr': {'en': 'PVR – Process Value Recorder: the signals of an S7 PLC recorded and analysed',
                    'it': 'PVR – Process Value Recorder: i segnali di un PLC S7 registrati e analizzati'},
            'scada': {'en': 'PVR SCADA Server: plant pages, history and alarms in the browser',
                      'it': 'PVR SCADA Server: pagine di impianto, storico e allarmi nel browser'}}
# What the build writes in the head: a source that has one of these would say something the page does not.
OWNED = ['<title', 'name="description"', 'rel="canonical"', 'property="og:', 'name="twitter:', 'rel="icon"', 'rel="apple-touch-icon"', 'rel="alternate"', 'rel="manifest"']


def read(path):
    """A file of the site with Unix line ends, however git wrote it on this computer (core.autocrlf)."""
    return io.open(path, encoding='utf-8', newline='').read().replace('\r\n', '\n')


def address(page, lang):
    """The full address of a page in a language; the home pages are / and /it/."""
    return SITE + ('it/' if lang == 'it' else '') + ('' if page == 'index.html' else page)


def hop(page, lang, to):
    """From a page to the same page in a language, as a relative address."""
    p = '' if page == 'index.html' else page
    if lang == to: return p or './'
    return 'it/' + p if to == 'it' else '../' + p


class Split(HTMLParser):
    """Copies a source as it is written, leaving out every element of the other language and the marks of this one."""

    def __init__(self, text, lang):
        super().__init__(convert_charrefs=False)
        self.text, self.lang, self.keep, self.drop = text, lang, 'data-' + lang, 'data-' + OTHER[lang]
        self.lines = [0] + [m.end() for m in re.finditer('\n', text)]
        self.out, self.at, self.depth, self.dropped, self.kept = [], 0, 0, 0, 0
        self.feed(text); self.close()
        if self.depth: raise SystemExit('an element of the other language is never closed')
        self.out.append(text[self.at:])
        # a line that held only an element left out goes with it
        self.result = re.sub(r'(?m)^[ \t]*\x00[ \t]*\n', '', ''.join(self.out)).replace('\x00', '')

    def pos(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_startendtag(self, tag, attrs): self.open(tag, attrs, True)
    def handle_starttag(self, tag, attrs): self.open(tag, attrs, tag in VOID)

    def open(self, tag, attrs, void):
        raw, o = self.get_starttag_text(), self.pos()
        if self.depth:
            if not void: self.depth += 1
            return
        names = [k for k, _ in attrs]
        if self.drop in names:
            self.out.append(self.text[self.at:o] + '\x00'); self.dropped += 1
            if void: self.at = o + len(raw)
            else: self.depth = 1
            return
        new = raw
        if self.keep in names:
            new = re.sub(r'\s+' + self.keep + r'(?:="")?(?=[\s/>])', '', new, count=1); self.kept += 1
        for key in names:
            # alt="English" data-alt-it="Italiano": each page gets the text of its language, as it is written
            m = TEXT_ATTR.fullmatch(key)
            if not m or tag == 'body': continue
            value = re.search(r'\s+' + key + r'="([^"]*)"', new)
            if not value: raise SystemExit(f'line {self.getpos()[0]}: {key} must be written with double quotes')
            new = new.replace(value.group(0), '', 1)
            if self.lang == 'it':
                new, n = re.subn(r'(?<![\w-])' + m.group(1) + r'="[^"]*"', lambda _: f'{m.group(1)}="{value.group(1)}"', new, count=1)
                if n != 1: raise SystemExit(f'line {self.getpos()[0]}: {key} without {m.group(1)}="..." beside it')
        if new != raw:
            self.out.append(self.text[self.at:o] + new); self.at = o + len(raw)

    def handle_endtag(self, tag):
        if tag in VOID or not self.depth: return
        self.depth -= 1
        if not self.depth: self.at = self.text.index('>', self.pos()) + 1


def local(u, lang):
    """An address written in a source, as the page of a language needs it: the home page has one address, and from it/
    the files of the site (pictures, styles, legal texts) are one folder up. Pages stay in their own language."""
    if not u or re.match(r'^(#|[a-z][a-z0-9+.-]*:|/)', u, re.I): return u
    path, rest = re.match(r'^([^?#]*)(.*)$', u).groups()
    if path == 'index.html': path = './'
    elif path.endswith('.html') or path in ('', './') or path.startswith(('it/', '../')): pass
    elif lang == 'it': path = '../' + path
    return path + rest


def addresses(t, lang):
    t = re.sub(r'(?<![\w-])(href|src|data-zoom|poster)="([^"]*)"', lambda m: f'{m.group(1)}="{local(m.group(2), lang)}"', t)
    return re.sub(r'(?<![\w-])srcset="([^"]*)"', lambda m: 'srcset="' + ', '.join(
        ' '.join([local(x.split()[0], lang)] + x.split()[1:]) for x in m.group(1).split(',') if x.strip()) + '"', t)


def stamp(t, assets):
    """Styles and scripts are asked again by the browsers only when they change: their address carries their content."""
    return re.sub(r'(assets/(?:css/site\.css|js/site\.js|js/functions\.js))(?:\?v=[^"]*)?(?=")', lambda m: m.group(1) + '?v=' + assets[m.group(1)], t)


def body_tag(src, name):
    m = re.search(r'<body\b[^>]*>', src, re.S)
    if not m: raise SystemExit(f'{name}: no <body>')
    return m.group(0)


def attr(tag, key, name, needed=True):
    m = re.search(r'\b' + re.escape(key) + r'="([^"]*)"', tag)
    if not m and needed: raise SystemExit(f'{name}: <body> has no {key}')
    return m.group(1) if m else ''


def ld(data):
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '</script>'


def page(name, short, lang, src, assets):
    head_src = src.split('</head>')[0]
    wrong = [x for x in OWNED if x in head_src]
    if wrong: raise SystemExit(f'_src/{name}: the head has {wrong}: the build writes those (see the top of tools/build_site.py)')
    tag = body_tag(src, name)
    title, desc = attr(tag, 'data-title-' + lang, name), attr(tag, 'data-desc-' + lang, name)
    card = attr(tag, 'data-card', name, needed=False) or 'pvr'
    if card not in CARD_ALT: raise SystemExit(f'_src/{name}: data-card="{card}" is not one of {sorted(CARD_ALT)}')
    s = Split(src, lang)
    t = s.result
    if re.search(r'<[^>]*\sdata-(?:it|en)(?:[\s/>]|=)|\sdata-(?:alt|aria-label|placeholder)-it=', t): raise SystemExit(f'{name} ({lang}): a mark of language is left')
    if lang == 'it':
        english = [x for x in re.findall(r'<img\b[^<>]*>', src) if re.search(r'(?<![\w-])alt="[^"]+"', x) and 'data-alt-it="' not in x]
        if english: raise SystemExit(f'_src/{name}: a picture with a description and no Italian one (data-alt-it): {english[0][:120]}')
    if t.count(NOINDEX) != 1: raise SystemExit(f'_src/{name}: the head must have the line {NOINDEX.strip()} once (see the top of tools/build_site.py)')
    t = t.replace(NOINDEX, '', 1)
    if not s.dropped or s.dropped != s.kept: raise SystemExit(f'_src/{name}: {s.kept} elements in {lang} and {s.dropped} in {OTHER[lang]}: every text needs both languages')
    t, n = re.subn(r'<html lang="[^"]*">', f'<html lang="{lang}">', t, count=1)
    assert n == 1, name
    t = t.replace(tag, re.sub(r'\s+data-(?:title|desc)-(?:it|en)="[^"]*"|\s+data-card="[^"]*"', '', tag), 1)
    me, en, it = address(name, lang), address(name, 'en'), address(name, 'it')
    lines = []
    if lang == 'en':
        # an Italian browser that never chose a language is led to the Italian page (the place in the page is kept);
        # a choice made with the IT / EN links is remembered and wins
        lines.append("<script>(function(){var s=null;try{s=localStorage.getItem('pvr-lang')}catch(e){}"
                     "if(s!=='it'&&s!=='en')s=/^it/i.test(navigator.language||'')?'it':'en';"
                     f"if(s==='it')location.replace('{hop(name, 'en', 'it')}'+location.search+location.hash)}})();</script>")
    lines += [f'<title>{title}</title>', f'<meta name="description" content="{desc}">', f'<link rel="canonical" href="{me}">',
              f'<link rel="alternate" hreflang="en" href="{en}">', f'<link rel="alternate" hreflang="it" href="{it}">',
              f'<link rel="alternate" hreflang="x-default" href="{en}">',
              f'<meta http-equiv="content-language" content="{lang}">',      # the form Bing documented; Google reads the text of the page
              '<meta property="og:type" content="website">', f'<meta property="og:site_name" content="{SHORT}">',
              f'<meta property="og:title" content="{title}">', f'<meta property="og:description" content="{desc}">',
              f'<meta property="og:url" content="{me}">', f'<meta property="og:image" content="{SITE}assets/img/card-{card}-{lang}.jpg">',
              '<meta property="og:image:type" content="image/jpeg">', '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
              f'<meta property="og:image:alt" content="{html.escape(CARD_ALT[card][lang])}">',
              f'<meta property="og:locale" content="{LOCALE[lang]}">', f'<meta property="og:locale:alternate" content="{LOCALE[OTHER[lang]]}">',
              '<meta name="twitter:card" content="summary_large_image">',
              # Google asks for a square icon, better if larger than 48 px, in PNG or ICO (not SVG), at an address that does not change
              '<link rel="icon" type="image/png" sizes="96x96" href="assets/favicon-96.png">',
              '<link rel="icon" type="image/png" sizes="192x192" href="assets/favicon-192.png">',
              '<link rel="icon" href="favicon.ico" sizes="16x16 32x32 48x48">',
              '<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">', '<link rel="manifest" href="site.webmanifest">']
    t, n = re.subn(r'(<meta name="viewport"[^>]*>\n)', lambda m: m.group(1) + '\n'.join(lines) + '\n', t, count=1)
    assert n == 1, f'{name}: no viewport line in the head'
    if name == 'index.html':
        # The name of the site in the search results: the short one first, the others in the order to try them. Google reads it
        # only on the home page at the root of the domain, so the Italian home page does not repeat it.
        extra = ld({'@context': 'https://schema.org', '@type': 'WebSite', 'name': SHORT, 'alternateName': [LONG, 'Process Value Recorder'], 'url': SITE}) if lang == 'en' else ''
    else:
        extra = ld({'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': SHORT, 'item': address('index.html', lang)},
            {'@type': 'ListItem', 'position': 2, 'name': short, 'item': me}]})
    if extra: t = t.replace('</head>', extra + '\n</head>', 1)
    # the two languages of this page, as links: a search engine follows them, and a visitor keeps the place in the page
    switch = (f'<div class="lang" role="group" aria-label="{"Lingua" if lang == "it" else "Language"}">\n        '
              + '<span>/</span>'.join(f'<a href="{hop(name, lang, l)}" hreflang="{l}" lang="{l}" data-lang="{l}"' + (' aria-current="true"' if l == lang else '') + f'>{l.upper()}</a>'
                                      for l in ('it', 'en')) + '\n      </div>')
    t, n = re.subn(r'<div class="lang"[^>]*>.*?</div>', lambda m: switch, t, count=1, flags=re.S)
    assert n == 1, f'_src/{name}: no <div class="lang"> for the choice of the language'
    t = addresses(stamp(t, assets), lang)
    return t.replace('<!DOCTYPE html>\n', f'<!DOCTYPE html>\n<!-- Written by tools/build_site.py from _src/{name}: edit the source, not this page. -->\n', 1)


def lost(src, assets):
    """404.html: one page for both languages, because it answers for any address. Italian under /it/, else as the visitor chose or reads."""
    tag = body_tag(src, '404.html')
    en, it = attr(tag, 'data-title-en', '404.html'), attr(tag, 'data-title-it', '404.html')
    t = src.replace(tag, '<body>', 1)
    t, n = re.subn(r'<html lang="[^"]*">', '<html lang="en">', t, count=1)
    lines = [f'<title>{en}</title>',
             "<script>(function(){var l='en',s=null;try{s=localStorage.getItem('pvr-lang')}catch(e){}"
             "l=/^\\/it(\\/|$)/.test(location.pathname)?'it':(s==='it'||s==='en')?s:/^it/i.test(navigator.language||'')?'it':'en';"
             f"document.documentElement.lang=l;if(l==='it')document.title={json.dumps(html.unescape(it), ensure_ascii=False)}}})();</script>",
             '<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">', '<link rel="icon" type="image/png" sizes="96x96" href="/assets/favicon-96.png">',
             '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">']
    t, n = re.subn(r'(<meta name="viewport"[^>]*>\n)', lambda m: m.group(1) + '\n'.join(lines) + '\n', t, count=1)
    assert n == 1
    return stamp(t, assets).replace('<!DOCTYPE html>\n', '<!DOCTYPE html>\n<!-- Written by tools/build_site.py from _src/404.html: edit the source, not this page. -->\n', 1)


def changed(name):
    """The day a source last changed: today when it is not as committed, else the day of its last commit."""
    try:
        if not subprocess.run(['git', '-C', ROOT, 'status', '--porcelain', '--', '_src/' + name], capture_output=True, text=True).stdout.strip():
            day = subprocess.run(['git', '-C', ROOT, 'log', '-1', '--format=%cs', '--', '_src/' + name], capture_output=True, text=True).stdout.strip()
            if re.fullmatch(r'\d{4}-\d\d-\d\d', day): return day
    except OSError:
        pass
    return datetime.date.today().isoformat()


def sitemap():
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for lang in ('en', 'it'):
        for name, _, _ in PAGES:
            out += ['  <url>', f'    <loc>{address(name, lang)}</loc>',
                    f'    <xhtml:link rel="alternate" hreflang="en" href="{address(name, "en")}"/>', f'    <xhtml:link rel="alternate" hreflang="it" href="{address(name, "it")}"/>',
                    f'    <xhtml:link rel="alternate" hreflang="x-default" href="{address(name, "en")}"/>', f'    <lastmod>{changed(name)}</lastmod>', '  </url>']
    return '\n'.join(out + ['</urlset>', ''])


def llms(sources):
    """llms.txt (llmstxt.org): what the site is and where its pages are, for the programs that read it for an AI assistant."""
    version = re.search(r'<small>(\d+\.\d+\.\d+)</small>', sources['index.html']).group(1)
    d = lambda name, lang: html.unescape(attr(body_tag(sources[name], name), 'data-desc-' + lang, name))
    out = [f'# {LONG}', '',
           '> PVR (Process Value Recorder) is Windows software that records the signals of Siemens S7 PLCs (S7-300, 400, 1200 and 1500) with the real read time of every '
           'sample and analyses them, live and from the recorded files. Its second program, PVR SCADA Server, is an always-on Windows service: it reads the PLCs around the '
           f'clock, keeps their history, raises alarms and serves plant pages to any browser. Current version: {version}.', '',
           '- Made by Leonardo Dogariu. PVR is an independent product: it is not affiliated with, sponsored or endorsed by Siemens AG.',
           '- One setup installs both programs on Windows 10 and 11 (64-bit); Process Value Recorder also has a setup for Windows 7 SP1.',
           # the editions as the home page states them (section "Free and PRO"): change the two together
           '- The Free edition of Process Value Recorder opens and analyses recordings, with no activation, no expiry and no account. Connecting to the PLC, recording and '
           'exporting are PRO features, enabled by a licence file bound to the PC and activated without internet. PVR SCADA Server runs 30 days as an evaluation with every '
           'function, then needs a licence per server by number of tags.',
           '- Every page is in English (the addresses below) and in Italian (the same pages under /it/).',
           '- Support: support@processvaluerecorder.com. Information and licences: info@processvaluerecorder.com.', '', '## Pages', '']
    out += [f'- [{en}]({address(name, "en")}): {d(name, "en")}' for name, en, _ in PAGES]
    out += ['', '## Pagine in italiano', ''] + [f'- [{it}]({address(name, "it")}): {d(name, "it")}' for name, _, it in PAGES]
    out += ['', '## Downloads and support', '', f'- [Latest release]({RELEASES}): the setups of the current version',
            f'- [Licence portal]({PORTAL}): request a licence, see how a request is going, download a licence again',
            f'- [Support tickets]({PORTAL}support): open a ticket and follow the answer',
            '', '## Legal texts', '', f'- [End-user licence agreement]({SITE}EULA.txt)', f'- [End-user licence agreement of PVR SCADA Server]({SITE}EULA_SCADA.txt)',
            f'- [Third-party notices]({SITE}THIRD-PARTY-NOTICES.txt)', '']
    return '\n'.join(out)


def build():
    names = [n for n, _, _ in PAGES]
    there = sorted(f for f in os.listdir(SRC) if f.endswith('.html') and f != '404.html')
    if sorted(names) != there: raise SystemExit(f'the sources in _src are {there} and PAGES in tools/build_site.py lists {sorted(names)}')
    assets = {p: hashlib.sha1(open(os.path.join(ROOT, p.replace('/', os.sep)), 'rb').read()).hexdigest()[:8] for p in ('assets/css/site.css', 'assets/js/site.js', 'assets/js/functions.js')}
    sources = {n: read(os.path.join(SRC, n)) for n in names + ['404.html']}
    out = {}
    for name, en, it in PAGES:
        out[name] = page(name, en, 'en', sources[name], assets)
        out['it/' + name] = page(name, it, 'it', sources[name], assets)
    out['404.html'] = lost(sources['404.html'], assets)
    out['sitemap.xml'] = sitemap()
    out['llms.txt'] = llms(sources)
    return out


if __name__ == '__main__':
    check, stale = '--check' in sys.argv, []
    days = lambda s: re.sub(r'<lastmod>[^<]*</lastmod>', '', s)      # the day is the one of the last commit of the source: not a difference
    for rel, text in build().items():
        path = os.path.join(ROOT, rel.replace('/', os.sep))
        old = read(path) if os.path.exists(path) else None
        if old == text or (check and old is not None and rel == 'sitemap.xml' and days(old) == days(text)): continue
        stale.append(rel)
        if not check:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            io.open(path, 'w', encoding='utf-8', newline='').write(text)
    if check and stale:
        print('not as their sources give them:', ' '.join(stale), '- run python tools/build_site.py'); sys.exit(1)
    print(('written: ' + ' '.join(stale)) if stale else 'every page is as its source gives it')
