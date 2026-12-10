# Ficha Final Fantasy d20

Ficha de personagem para FFd20 (Pathfinder 1e + regras do finalfantasyd20.com)
no Firecast. Baseada na ficha oficial de Pathfinder do Firecast e na ficha de
FFd20 do Roll20, com mais cálculos automáticos.

**Instalar:** dois cliques no `.rpk`, ou `rdk p` (uma vez) e `rdk i` nesta pasta.
Depois, crie um personagem e escolha a ficha "Final Fantasy d20".

Os `.lfm` são **gerados**: edite `tools/ffd20/build_sheet.py` e rode
`python3 tools/ffd20/build_sheet.py`. As regras ficam em `ffd20*.lua`.

## O que é automático

- **Atributos** (base, racial, aprimoramento, inerente, outros, temporário,
  penalidade) → valor e modificador. Clique no nome para rolar.
- **Jobs**: quantos quiser, cada um com cor, nível, BBA (total/¾/½), TR boa/ruim,
  DV, pontos de perícia e conjuração (completa 9º, parcial 6º, menor 4º) com o
  atributo. Marque **sub job** e o nível vira metade do nível de personagem
  (mín. 1); ele não soma BBA/TR/PV/perícias e, se o job principal conjura, dá
  metade do MP bônus.
- **PV** (média PFS, máximo ou rolado; Con, classe favorecida, Robusto,
  morto-vivo usa Car), **MP** (MP da tabela + bônus por atributo e maior nível de
  magia, tabela do FFd20), **Limit Break** (usos 1 + 1 a cada 4 níveis, limiar de
  50% configurável, Recuperar, bloqueio por Cursed).
- **CA**/toque/surpreso com regras de acúmulo, Des máxima, penalidade de
  armadura e de carga (vale a pior), falha de magia somada.
- **TR, BBA iterativo, BMC, DMC, iniciativa, deslocamento** (reduzido por
  armadura média/pesada ou carga), perícias (graduações usadas/disponíveis,
  +3 de classe, só treinada, armadura, tamanho em Voo/Furtividade). A lista
  padrão inclui Dirigir, Navegar, Pilotar, Consertar e Conhecimento (Tecnologia).
- **Ataques**: bônus por tipo, atributo de ataque e de dano (For, For×1,5,
  For×½, Car para Swordskills...), iterativos, Haste, flanco, investida,
  Ataque Poderoso, Mira Mortal, Especialização. Com a CA do alvo preenchida, a
  rolagem diz se acertou, confirma ameaça e rola o dano crítico (dados extras
  não multiplicam). Munição desconta sozinha.
- **Magias**: custo = nível + MP extra (limitado ao maior nível de magia),
  CD por job, cor do job de origem, "Conjurar" gasta o MP, rola falha por
  armadura (todas as magias no FFd20), ataque de toque e dano. Silenciado
  impede.
- **Dano com afinidade elemental**: fraqueza ×1,5, forte ½ (mín. 1, depois da
  resistência), imune, absorve; PV temporário absorve primeiro; dano não letal.
- **Efeitos**: status do FFd20 e condições do PF1e prontos (Haste, Protect,
  Slow, Berserk, Poison, Burning, Doom com 2d4 rodadas, Cursed, Silence...).
  Cada efeito soma nos números respeitando os tipos de bônus. "Próxima rodada"
  desconta durações e aplica dano/cura por rodada.
- **Descanso**: 8 h ou dia inteiro (dobro), recupera MP (NC + mod. por job),
  PV, Limit Breaks e usos diários.
- **Itens** com "Usar" (Poção, Ether: rola e aplica em PV ou MP), carga, gil,
  Matéria com AP.

## Escolhas visíveis (e Freelancer)

Tudo o que vem de um job carrega a **cor do job** (faixa à esquerda em
magias, habilidades e Limit Breaks). Habilidades têm tipo (talento, de
combate, metamágico, de classe, talento de job, comando, racial, traço),
origem, **"Equipada"** e usos. Na aba Jobs, **Espaços equip.** define quantas
habilidades podem ficar equipadas ao mesmo tempo; o contador fica vermelho se
passar. Isso cobre o Freelancer (habilidades de outros jobs equipadas) e
qualquer job com escolhas trocáveis, sem uma aba separada. As regras exatas do
Freelancer não estão no código: confira no site e ajuste os espaços.

## Aparência

Aba **Aparência**: 9 temas prontos (Cristal, Pergaminho, Ébano & Ouro, Mako,
Ivalice, Moogle, Carmesim, Alto contraste, Retrô 16-bit), cada cor ajustável,
fontes, zoom, tamanho do texto, cantos, borda, brilho, opacidade dos painéis,
imagem de fundo e abas opcionais (Magia, Matéria, Efeitos) que podem sumir.

## Testes

```
python3 tools/ffd20/build_sheet.py --preview /tmp/ffd20.png   # gera .lfm e prévias
python3 tools/ffd20/test_engine.py                            # regras e rolagens
rdk c                                                         # compila
python3 tools/ffd20/test_forms.py plugins/FFd20_Sheet/output/rdkObjs   # forms compilados
```

Fontes: Marcellus SC, Barlow Condensed e VT323 (SIL Open Font License 1.1,
licenças em `fonts/`).
