# Pokopia Planner

Planner e tracker de **Pokémon Pokopia**: Pokédex, habitats, itens (com receitas), missões e um planner com lista de materiais.
Site estático (HTML + JS puro, sem framework e sem build), instalável no celular como app (PWA).

## Estrutura

| Arquivo | O que é |
|---|---|
| `index.html` | O site inteiro: visual (CSS), telas e lógica (JS) |
| `data.json` | Dados do jogo (Pokémon, habitats, itens, missões) |
| `pk.webp`, `hb.webp`, `it.webp` | Folhas de sprites (Pokémon, habitats, itens) |
| `manifest.webmanifest`, `sw.js`, `icons/` | Partes do PWA (instalar e funcionar offline) |
| `vercel.json` | Configuração de cache na Vercel |
| `scripts/atualizar_dados.py` | Baixa e reconstrói `data.json` e as imagens |

## Rodar no seu computador

Precisa de um servidor local (abrir o arquivo direto com duplo clique não carrega o `data.json`):

```bash
python -m http.server 8000
```

Depois abra http://localhost:8000

## Atualizar os dados do jogo

```bash
pip install pillow
python scripts/atualizar_dados.py
```

Use `--novo` para apagar o cache e baixar tudo de novo. Depois **aumente `VERSION` em `sw.js`** (ex.: `v1` → `v2`), senão o app no celular continua com a versão antiga guardada.

## Publicar

Cada `git push` na branch `main` publica sozinho na Vercel.

## Onde fica o progresso

O progresso é salvo no **navegador de cada aparelho** (localStorage). Celular e PC não sincronizam sozinhos:
use **Planner → Backup** para baixar o arquivo e **Restaurar arquivo** no outro aparelho.

## Fontes

Dados e imagens: [Serebii.net](https://www.serebii.net/pokemonpokopia/) e [Game8](https://game8.co/games/Pokemon-Pokopia) (missões).
Pokémon © Nintendo / Creatures / GAME FREAK. Projeto de fã, sem fins comerciais.
