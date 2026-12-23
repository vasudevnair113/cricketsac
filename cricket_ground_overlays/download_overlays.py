"""Download standard Wikimedia PNG previews and preserve attribution metadata."""
import csv
import html
import json
import re
import subprocess
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAPPINGS = {
    'MCG': 'MelbourneCricketGroundPitchDimensions.svg',
    'SCG': 'SydneyCricketGroundPitchDimensions.svg',
    'Perth Stadium': 'PerthStadiumCricketPitchDimensions.svg',
    'WACA Ground': 'WesternAustraliaCricketAssociationGroundPitchDimensions.svg',
    'Eden Park, Auckland': 'EdenParkCricketPitchDimensions.svg',
    'Edgbaston, Birmingham': 'EdgbastonCricketGroundPitchDimensions.svg',
    'Wankhede Stadium, Mumbai': 'WankhedeStadiumCricketGroundPitchDimensions.svg',
    'Eden Gardens, Kolkata': 'EdenGardensCricketGroundPitchDimensions.svg',
    'Arun Jaitley Stadium, Delhi': 'FerozShahKotlaCricketGroundPitchDimensions.svg',
    'Sophia Gardens, Cardiff': 'SophiaGardensCricketGroundPitchDimensions.svg',
    'Headingley, Leeds': 'HeadingleyCricketGroundPitchDimensions.svg',
    'Old Trafford': 'OldTraffordCricketGroundPitchDimensions.svg',
    "Lord's, London": 'LordsCricketGroundPitchDimensions.svg',
    'The County Ground, Hove': 'HoveCountyCricketGroundPitchDimensions.svg',
    'Bristol County Ground, Bristol': 'BristolCountyCricketGroundPitchDimensions.svg',
    'The County Ground, Taunton': 'Taunton County Cricket Ground - Pitch Dimensions.svg',
    'The County Ground, Northampton': 'NorthamptonCountyCricketGroundPitchDimensions.svg',
    'New Road, Worcester': 'NewRoadCricketGroundPitchDimensions.svg',
    'The Rose Bowl, Southampton': 'RoseBowlCricketGround.svg',
    'The Rose Bowl': 'RoseBowlCricketGround.svg',
    'County Ground, Chelmsford': 'ChelmsfordCountyCricketGroundPitchDimensions.svg',
    'Riverside Ground, Durham': 'RiversideCricketGroundPitchDimensions.svg',
    'Grace Road, Leicester': 'GraceRoadCricketGroundPitchDimensions.svg',
    'St Lawrence Ground, Canterbury': 'StLawrenceCricketGroundPitchDimensions.svg',
    'The Oval, London': 'TheOvalCricketGroundPitchDimensions.svg',
    'Trent Bridge, Nottingham': 'TrentBridgeCricketGroundPitchDimensions.svg',
    'County Ground, Derby': 'DerbyCountyCricketGroundPitchDimensions.svg',
    'Pallekele International Cricket Stadium, Kandy': 'Pallekele Int Ground.svg',
    'Vidarbha Cricket Association Stadium, Nagpur': 'VCA.svg',
}

def fetch(url):
    if 'wikimedia.org/wikipedia/' in url:
        url = url.split('?')[0]
    for attempt in range(3):
        try:
            time.sleep(3)
            return subprocess.check_output(['curl', '--fail', '--silent', '--show-error',
                '--location', '--max-time', '40', '--user-agent',
                'CricketGroundOverlayCollector/1.0 (local research)', url])
        except Exception:
            if attempt == 2:
                raise
            time.sleep(30)

def api(**params):
    return json.loads(fetch('https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', format='json', **params))))

def plain(value):
    return html.unescape(re.sub('<[^>]+>', '', value))

def slug(title):
    return re.sub('[^a-z0-9]+', '_', title.removesuffix('.svg').lower()).strip('_')

def download(title):
    name = slug(title)
    metadata_path = ROOT / 'metadata' / (name + '.json')
    result = json.loads(metadata_path.read_text())
    page = next(iter(result['query']['pages'].values()))
    info = page['imageinfo'][0]
    meta = info['extmetadata']
    svg_path = ROOT / 'svg' / (name + '.svg')
    png_path = ROOT / 'png' / (name + '.png')
    # Wikimedia recommends standard-size thumbnails for bulk image use.
    # Keep originals already downloaded; link to the rest rather than fetching them.
    if svg_path.exists():
        assert b'<svg' in svg_path.read_bytes()[:10000], title
    png = png_path.read_bytes() if png_path.exists() else fetch(info['thumburl'])
    assert png.startswith(b'\x89PNG\r\n\x1a\n'), title
    (ROOT / 'png' / (name + '.png')).write_bytes(png)
    print('Downloaded', title, flush=True)
    return title, dict(svg='svg/' + name + '.svg' if svg_path.exists() else '', png='png/' + name + '.png',
        source=info['descriptionurl'], original_url=info['url'],
        author=plain(meta.get('Artist', {}).get('value', '')),
        license=plain(meta.get('LicenseShortName', {}).get('value', '')),
        license_url=meta.get('LicenseUrl', {}).get('value', ''),
        description=plain(meta.get('ImageDescription', {}).get('value', '')),
        modifications='None; Wikimedia-rendered PNG preview; original SVG retained where available.',
        style='reference series' if plain(meta.get('Artist', {}).get('value', '')) == 'XrysD' else 'alternate Wikimedia diagram')

def main():
    for directory in ['svg', 'png', 'metadata']:
        (ROOT / directory).mkdir(exist_ok=True)
    with (ROOT.parent / 'cricket_data.csv').open(newline='') as f:
        ground_counts = Counter(row['ground'] for row in csv.DictReader(f))
    grounds = sorted(ground_counts)
    assert set(MAPPINGS).issubset(grounds)
    missing = [title for title in sorted(set(MAPPINGS.values()))
               if not (ROOT / 'metadata' / (slug(title) + '.json')).exists()]
    if missing:
        result = api(titles='|'.join('File:' + t for t in missing), prop='imageinfo',
                     iiprop='url|extmetadata|size|sha1', iiurlwidth=960)
        for pageid, page in result['query']['pages'].items():
            name = slug(page['title'].removeprefix('File:'))
            (ROOT / 'metadata' / (name + '.json')).write_text(json.dumps(
                {'query': {'pages': {pageid: page}}}, indent=2))
    with ThreadPoolExecutor(max_workers=1) as pool:
        assets = dict(pool.map(download, sorted(set(MAPPINGS.values()))))
    records = []
    for ground in grounds:
        title = MAPPINGS.get(ground)
        row = dict(ground=ground, status='available' if title else 'no_matching_diagram_found', title=title or '')
        row.update(assets[title] if title else {key: '' for key in next(iter(assets.values()))})
        records.append(row)
    (ROOT / 'manifest.json').write_text(json.dumps(records, indent=2))
    with (ROOT / 'manifest.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    with (ROOT / 'missing_grounds.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['ground', 'deliveries', 'status'])
        for ground, count in ground_counts.most_common():
            if ground not in MAPPINGS:
                w.writerow([ground, count, 'no_matching_diagram_found'])
    cards = []
    for title, asset in assets.items():
        names = ' / '.join(g for g, t in MAPPINGS.items() if t == title)
        cards.append(f'<article><a href="{asset["svg"] or asset["png"]}"><img src="{asset["png"]}" alt="{html.escape(names)}"></a><h2>{html.escape(names)}</h2><p>{asset["style"]}</p><p>{html.escape(asset["author"])} · <a href="{asset["license_url"]}">{html.escape(asset["license"])}</a> · <a href="{asset["source"]}">Source</a></p></article>')
    (ROOT / 'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Cricket ground overlays</title><style>body{font:16px system-ui;background:#eee;margin:30px}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:20px}article{background:white;padding:16px;border-radius:10px}img{width:100%;height:280px;object-fit:contain}h2{font-size:17px}p{font-size:12px}</style><h1>Cricket ground overlays</h1><p>Wikimedia diagrams. Click an image to open its local file. See manifest.csv for all dataset grounds and availability.</p><main>' + ''.join(cards) + '</main>')
    print(f'{len(assets)} unique diagrams covering {len(MAPPINGS)} of {len(grounds)} dataset names.', flush=True)

if __name__ == '__main__':
    main()
