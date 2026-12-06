"""
Atualiza os dados do Pokopia Planner a partir do Serebii.net e do Game8.

Uso (na pasta do projeto):
    pip install pillow
    python scripts/atualizar_dados.py            # baixa só o que falta e reconstrói
    python scripts/atualizar_dados.py --novo     # apaga o cache e baixa tudo de novo

Gera na raiz do projeto: data.json, pk.webp, hb.webp, it.webp
O cache das páginas e imagens fica em scripts/_cache/ (não vai para o GitHub).
Precisa do comando `curl` (já vem no Windows 10+, macOS e Linux).
Depois de rodar, aumente VERSION em sw.js para os celulares pegarem os dados novos.
"""
import re, html, json, os, sys, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(RAIZ, 'scripts', '_cache') + os.sep
SER = 'https://www.serebii.net'
GAME8_PEDIDOS = 'https://game8.co/games/Pokemon-Pokopia/archives/583451'


def T(s):
    return html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s))).strip()


def ler(p):
    return open(p, encoding='latin-1').read()


def baixar(url, out):
    if os.path.exists(out) and os.path.getsize(out) > 100:
        return
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(['curl', '-s', '-m', '30', '-A', 'Mozilla/5.0', '-o', out, url.replace("'", '%27')])
    time.sleep(0.1)


def baixar_varios(jobs):
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda j: baixar(*j), jobs))


def nome_arq(slug):
    # nomes como "farfetch'd" funcionam em qualquer sistema, mas evitamos caracteres proibidos no Windows
    return re.sub(r'[<>:"/\\|?*]', '_', slug)


# ---------------- 1. Download das páginas ----------------
def coletar_paginas():
    paginas = ['availablepokemon', 'eventpokedex', 'basinpokedex', 'habitats', 'items',
               'crafting', 'cooking', 'teaminitiationchallenge']
    baixar_varios([(f'{SER}/pokemonpokopia/{p}.shtml', C + p + '.html') for p in paginas])
    baixar(GAME8_PEDIDOS, C + 'g8req.html')
    pk = set()
    for f in ['availablepokemon', 'eventpokedex', 'basinpokedex']:
        pk |= set(re.findall(r'href="/pokemonpokopia/pokedex/([^"/]+)\.shtml"', ler(C + f + '.html')))
    hb = set(re.findall(r'href="habitatdex/([^"]+)\.shtml"', ler(C + 'habitats.html')))
    print(f'Baixando {len(pk)} páginas de Pokémon e {len(hb)} de habitats (pode levar alguns minutos)…')
    baixar_varios([(f'{SER}/pokemonpokopia/pokedex/{s}.shtml', C + 'pk/' + nome_arq(s) + '.html') for s in pk] +
                  [(f'{SER}/pokemonpokopia/habitatdex/{s}.shtml', C + 'hb/' + nome_arq(s) + '.html') for s in hb])


# ---------------- 2. Pokémon e habitats ----------------
def ler_pokemon():
    pokes = {}
    for f, cat in [('availablepokemon', 'main'), ('eventpokedex', 'event'), ('basinpokedex', 'basin')]:
        h = ler(C + f + '.html')
        for m in re.finditer(r'<td class="cen">#(\d+)</td>\s*<td class="cen"><a href="/pokemonpokopia/pokedex/([^"]+)\.shtml"><img src="([^"]+)"', h):
            n, slug, img = m.groups()
            if slug not in pokes:
                pokes[slug] = {'slug': slug, 'num': n, 'cat': cat, 'img': img}
    out = []
    for slug, p in pokes.items():
        h = ler(C + 'pk/' + nome_arq(slug) + '.html')
        m = re.search(r'<h1>#?(\d*)\s*(.*?)</h1>', h)
        p['name'] = T(m.group(2))
        ti = h.find('>Type</td>')
        seg = h[ti:h.find('</table>', ti)]
        p['types'] = re.findall(r'type/icon/[a-z]+\.png"\s+alt="([^"]+)"', seg)
        c = re.search(r'Classification</td>.*?<tr>.*?<td[^>]*>.*?</td>\s*<td class="fooinfo">(.*?)</td>', h, re.S)
        p['cls'] = T(c.group(1)) if c else ''
        si = h.find('>Ideal Habitat</td>')
        seg = h[si:h.find('</table><br', si)]
        p['spec'] = list(dict.fromkeys(re.findall(r'specialty/[^"]+\.png" alt="([^"]+)"', seg)))
        p['ideal'] = T(re.search(r'idealhabitat/[^"]+"><u>(.*?)</u>', seg).group(1)) if 'idealhabitat/' in seg else ''
        p['favs'] = [T(x) for x in re.findall(r'href="/pokemonpokopia/(?:favorites/[^"]+|flavors\.shtml)"><u>(.*?)</u>', seg)]
        uw = re.findall(r'<td class="cen" valign="top">\s*(Yes|No)\s*</td>', seg)
        p['water'] = uw[0] if uw else ''
        hs = []
        hi = h.find('Habitats & Locations')
        if hi > 0:
            seg = h[hi:h.find('</main>', hi)]
            for blk in re.split(r'(?=<tr>\s*<td class="fooevo"><a href="/pokemonpokopia/habitatdex/)', seg)[1:]:
                names = re.findall(r'<td class="fooevo"><a href="/pokemonpokopia/habitatdex/([^"]+)\.shtml">(.*?)</a>', blk)
                locs = re.findall(r'<b>Location</b>:(.*?)</td>', blk, re.S)
                rar = re.findall(r'<b>Rarity</b>:<br />(.*?)</td>', blk, re.S)
                tw = re.findall(r'<tr><td valign="top">(.*?)</td><td valign="top">(.*?)</tr>', blk, re.S)
                for i, (hslug, _) in enumerate(names):
                    L = [T(x) for x in re.findall(r'<u>(.*?)</u>', locs[i])] if i < len(locs) else []
                    extra = T(re.sub(r'<a.*?</a>', '', locs[i])) if i < len(locs) else ''
                    tm = [T(x) for x in tw[i][0].split('<br />') if T(x)] if i < len(tw) else []
                    we = [T(x) for x in tw[i][1].split('<br />') if T(x)] if i < len(tw) else []
                    hs.append({'h': hslug, 'loc': L + ([extra] if extra else []), 'rar': T(rar[i]) if i < len(rar) else '', 'time': tm, 'wx': we})
        p['hab'] = hs
        if p['name'] == 'Paldean Wooper' and not p['types']:
            p['types'] = ['Poison', 'Ground']
        out.append(p)
    return out


def linhas(t):
    return [re.findall(r'<td[^>]*>(.*?)</td>', r, re.S) for r in re.findall(r'<tr.*?</tr>', t, re.S)]


def ler_habitats():
    habs = []
    h = ler(C + 'habitats.html')
    sec = 'main'
    for part in re.split(r'(<a name="(?:main|basin|event)"></a>)', h):
        m = re.match(r'<a name="(\w+)"', part)
        if m:
            sec = m.group(1)
            continue
        for m in re.finditer(r'<td class="cen">#(\d+)</td>\s*<td class="cen"><a href="habitatdex/([^"]+)\.shtml"><img src="([^"]+)".*?<u>(.*?)</u>.*?<td class="fooinfo">(.*?)</td>', part, re.S):
            n, slug, img, name, desc = m.groups()
            hh = ler(C + 'hb/' + nome_arq(slug) + '.html')
            ri = hh.find('Requirements</h2>')
            req = []
            if ri > 0:
                for r in linhas(hh[ri:hh.find('</table>', ri)])[1:]:
                    if len(r) >= 3:
                        req.append([T(r[1]), T(r[2])])
            habs.append({'slug': slug, 'num': n, 'cat': sec, 'name': T(name), 'desc': T(desc), 'img': '/pokemonpokopia/' + img, 'req': req})
    return habs


# ---------------- 3. Itens, receitas e comidas ----------------
def secoes(h):
    parts = re.split(r'<a name="([^"]+)"></a>List of ([^<]+)</h2>', h)
    for i in range(1, len(parts), 3):
        yield parts[i + 1].strip(), parts[i + 2]


def linhas_topo(seg):
    """Linhas <tr> do primeiro dextable, ignorando tabelas aninhadas."""
    seg = seg[seg.find('<table class="dextable"'):]
    out, depth, cur = [], 0, None
    for m in re.finditer(r'<(/?)(table|tr)\b[^>]*>', seg):
        cl, tag = m.groups()
        if tag == 'table':
            depth += -1 if cl else 1
            if depth == 0:
                break
        elif depth == 1:
            if not cl:
                cur = m.end()
            elif cur is not None:
                out.append(seg[cur:m.start()])
                cur = None
    return out


def celulas(r):
    out, depth, start = [], 0, None
    for m in re.finditer(r'<(/?)(td|table)\b[^>]*>', r):
        cl, tag = m.groups()
        if tag == 'table':
            depth += -1 if cl else 1
            continue
        if depth:
            continue
        if not cl:
            start = m.end()
        elif start is not None:
            out.append(r[start:m.start()])
            start = None
    return out


def ler_itens():
    items = {}
    for cat, seg in secoes(ler(C + 'items.html')):
        for r in linhas_topo(seg)[1:]:
            c = celulas(r)
            if len(c) < 5:
                continue
            m = re.search(r'items/([^"]+)\.shtml', c[0])
            img = re.search(r'src="([^"]+)"', c[0])
            if not m:
                continue
            items[m.group(1)] = {'slug': m.group(1), 'name': T(c[1]), 'cat': cat, 'desc': T(c[2]), 'tag': T(c[3]),
                                 'loc': [T(x) for x in re.split(r'<br\s*/?>', c[4]) if T(x)],
                                 'img': '/pokemonpokopia/' + img.group(1) if img else ''}
    for cat, seg in secoes(ler(C + 'crafting.html')):
        for r in linhas_topo(seg)[1:]:
            c = celulas(r)
            if len(c) < 4:
                continue
            m = re.search(r'items/([^"]+)\.shtml', c[0])
            if not m:
                continue
            s = m.group(1)
            if s not in items:
                items[s] = {'slug': s, 'name': T(c[1]), 'cat': cat, 'desc': '', 'tag': '', 'loc': [], 'img': '/pokemonpokopia/items/' + s + '.png'}
            items[s]['craft'] = [[T(a), b] for a, b in re.findall(r'<u>(.*?)</u></a>\s*\*\s*(\d+)', c[3])]
            items[s]['how'] = [T(x) for x in re.split(r'<br\s*/?>', c[2]) if T(x)]
    h = ler(C + 'cooking.html')
    meals = []
    for r in linhas_topo(h[h.find('List of Meals cookable'):])[1:]:
        c = celulas(r)
        if len(c) < 5:
            continue
        img = re.search(r'src="([^"]+)"', c[0])
        meals.append({'name': T(c[1]), 'desc': T(c[2]), 'pp': T(c[3]), 'main': T(c[4]),
                      'sec': ' '.join(T(x) for x in c[5:]), 'img': img.group(1) if img else ''})
    return list(items.values()), meals


# ---------------- 4. Missões ----------------
def ler_missoes():
    h = open(C + 'g8req.html', encoding='utf-8', errors='replace').read()
    tabs = re.findall(r'<table.*?</table>', h, re.S)
    reqs = []
    for t in tabs:
        rows = re.findall(r'<tr.*?</tr>', t, re.S)
        if not rows or [T(x) for x in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', rows[0], re.S)][:3] != ['Request', 'Description', 'Location']:
            continue
        kind = 'Importante' if not reqs else 'Geral'
        for r in rows[1:]:
            c = [T(x) for x in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)]
            if len(c) >= 3:
                reqs.append({'name': c[0], 'desc': c[1], 'loc': c[2], 'kind': kind})
    th = ler(C + 'teaminitiationchallenge.html')
    ti = th.find('List of Challenges')
    tic = []
    for r in re.findall(r'<tr>(.*?)</tr>', th[ti:th.find('</table>', ti)], re.S)[1:]:
        c = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        if len(c) >= 3:
            tic.append({'n': T(c[0]), 'req': [T(x) for x in re.split(r'<br\s*/?>', c[1]) if T(x)],
                        'notes': T(c[2]) if len(c) > 3 else '', 'reward': T(c[-1]) if len(c) > 3 else T(c[2])})
    return reqs, tic


# ---------------- 5. Imagens e atlas ----------------
def atlas(itens, cols, box, saida):
    bw, bh = box
    rows = (len(itens) + cols - 1) // cols
    A = Image.new('RGBA', (cols * bw, rows * bh), (0, 0, 0, 0))
    idx = {}
    for k, (chave, arq) in enumerate(itens):
        try:
            im = Image.open(arq).convert('RGBA')
        except Exception:
            idx[chave] = -1
            continue
        im.thumbnail((bw, bh), Image.LANCZOS)
        A.paste(im, ((k % cols) * bw + (bw - im.width) // 2, (k // cols) * bh + (bh - im.height) // 2), im)
        idx[chave] = k
    A.save(os.path.join(RAIZ, saida), 'WEBP', quality=82, method=6)
    return idx


def main():
    if '--novo' in sys.argv and os.path.isdir(C):
        shutil.rmtree(C)
    coletar_paginas()
    pk, hb = ler_pokemon(), ler_habitats()
    it, meals = ler_itens()
    reqs, tic = ler_missoes()
    img = lambda tipo, nome: C + 'img/' + tipo + '/' + nome_arq(nome) + '.png'
    print('Baixando imagens…')
    baixar_varios([(SER + p['img'], img('pk', p['slug'])) for p in pk] +
                  [(SER + h['img'], img('hb', h['slug'])) for h in hb] +
                  [(SER + i['img'], img('it', i['slug'])) for i in it] +
                  [(SER + '/pokemonpokopia/' + m['img'], img('it', 'meal_' + m['img'].split('/')[-1][:-4])) for m in meals])
    print('Montando atlas de imagens…')
    ipk = atlas([(p['slug'], img('pk', p['slug'])) for p in pk], 20, (72, 72), 'pk.webp')
    ihb = atlas([(h['slug'], img('hb', h['slug'])) for h in hb], 16, (96, 67), 'hb.webp')
    mk = lambda m: 'meal_' + m['img'].split('/')[-1][:-4]
    iit = atlas([(i['slug'], img('it', i['slug'])) for i in it] + [(mk(m), img('it', mk(m))) for m in meals], 50, (44, 44), 'it.webp')
    for p in pk: p['s'] = ipk[p['slug']]; del p['img']
    for h in hb: h['s'] = ihb[h['slug']]; del h['img']
    for i in it: i['s'] = iit[i['slug']]; del i['img']
    for m in meals: m['s'] = iit[mk(m)]; del m['img']
    data = {'pokemon': pk, 'habitats': hb, 'items': it, 'meals': meals, 'requests': reqs, 'tic': tic}
    json.dump(data, open(os.path.join(RAIZ, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'Pronto: {len(pk)} Pokémon, {len(hb)} habitats, {len(it)} itens, {len(meals)} comidas, {len(reqs)} missões, {len(tic)} desafios.')
    print('Lembre de aumentar VERSION em sw.js antes de publicar.')


if __name__ == '__main__':
    main()
