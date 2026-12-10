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
- **Jobs**: quantos quiser, cada um com cor, nível, BBA (total/3/4/1/2), TR boa/ruim,
  DV, pontos de perícia e conjuração (completa 9º, parcial 6º, menor 4º) com o
  atributo. Marque **sub job** e o nível vira metade do nível de personagem
  (mín. 1); ele não soma BBA/TR/PV/perícias e, se o job principal conjura, dá
  metade do MP bônus.
- **PV** (média PFS, máximo ou **rolado**: cada job ganha o campo "DV rolados"
  e um botão que rola o dado de vida e anota o resultado; o 1º nível é máximo,
  a menos que a mesa marque "Rolar também o 1º nível"; Con, classe favorecida,
  Robusto, morto-vivo usa Car), **MP** (MP da tabela + bônus por atributo e maior nível de
  magia, tabela do FFd20), **Limit Break** (usos 1 + 1 a cada 4 níveis, limiar de
  50% configurável, Recuperar, bloqueio por Cursed).
- **CA**/toque/surpreso com regras de acúmulo, Des máxima, penalidade de
  armadura e de carga (vale a pior), falha de magia somada.
- **TR, BBA iterativo, BMC, DMC, iniciativa, deslocamento** (reduzido por
  armadura média/pesada ou carga), perícias (graduações usadas/disponíveis,
  +3 de classe, só treinada, armadura, tamanho em Voo/Furtividade). A lista
  padrão inclui Dirigir, Navegar, Pilotar, Consertar e Conhecimento (Tecnologia);
  o botão "Lista padrão" acrescenta só as que faltam.
- **Ataques**: bônus por tipo, atributo de ataque e de dano (For, For×1,5,
  For×0,5, Car para Swordskills...), iterativos, flanco, investida, Ataque
  Poderoso, Mira Mortal, Especialização. Em **Modificar**, cada ataque tem
  bônus de talentos/itens/magias (ataque e dano), duas armas (com e sem
  talento, arma leve), Tiro Rápido, Tiro Múltiplo, ataques extras com
  penalidade, limite de iterativos, incrementos de distância, arco composto,
  dano extra, precisão e energia (não multiplicam), bônus de confirmação e
  dano extra no crítico. Os modificadores ligados aparecem embaixo do ataque.
  Com a CA do alvo preenchida, a rolagem diz se acertou, confirma ameaça e rola
  o dano crítico. Munição desconta sozinha.
- **Magias**: custo = nível + MP extra (limitado ao maior nível de magia),
  CD por job, cor do job de origem, "Conjurar" gasta o MP, rola falha por
  armadura (todas as magias no FFd20), ataque de toque e dano. Silenciado
  impede.
- **Dano com afinidade elemental**: fraqueza ×1,5, forte ×0,5 (mín. 1, depois da
  resistência), imune, absorve; PV temporário absorve primeiro; dano não letal.
- **Buffs temporários** (aba Personagem): ataque, dano, CA, TR (todas ou cada
  uma), perícias, testes de atributo, iniciativa, deslocamento, CD e nível de
  conjurador, mais Haste, Cursed e Silence. **Nível negativo** tira 1 de
  ataques, BMC, DMC, TR, perícias, testes e NC, e 5 PV máximos por nível. O
  resumo dos bônus ativos aparece no cabeçalho.
- **Itens mágicos** (wondrous items): uma linha por espaço do corpo (cabeça,
  testa, olhos, pescoço, ombros, torso, corpo, cintura, punhos, mãos, dois
  anéis, pés) e itens sem espaço. Cada item tem até 3 efeitos com tipo de
  bônus; equipados, entram nos cálculos sem acumular bônus do mesmo tipo (dois
  anéis de proteção: vale o maior). Cargas por dia, ativação no chat, preço, NC
  e peso. Dois itens no mesmo espaço ficam marcados em vermelho.
- **Companheiros** (avatares, eidolons, animais, montarias): lista à esquerda e
  ficha completa à direita, com avatar, atributos, PV/MP com dano (com
  afinidades) e cura, CA/toque/surpreso, TR, BBA, BMC, DMC, iniciativa,
  ataques próprios (naturais primários e secundários, armas, quantidade) e
  perícias, tudo calculado e com rolagem.
- **Descanso**: 8 h ou dia inteiro (dobro), recupera MP (NC + mod. por job),
  PV, Limit Breaks e usos diários.
- **Itens** com "Usar" (Poção, Ether: rola e aplica em PV ou MP), carga, gil,
  Materia com AP.

## Escolhas visíveis (e Freelancer)

Tudo o que vem de um job carrega a **cor do job** (faixa à esquerda em
magias, habilidades e Limit Breaks). A aba Habilidades separa três listas:

- **Habilidades e talentos de classe** (habilidade de classe, talento de
  classe como Mage Talent, comando de sub job, ligada a Limit Break);
- **Feats**, os talentos gerais do PF1e, com a **fonte** de cada um. Só os de
  fonte "Nível" contam no limite de 1 + 1 a cada 2 níveis; feats bônus (o
  extra do Hume no 1º nível, os de classe) aparecem como "+N bônus";
- **Raça e traços**.

Todas têm origem, **"Equipada"** e usos. Na aba Jobs, **Espaços equip.** define
quantas podem ficar equipadas ao mesmo tempo; o contador fica vermelho se
passar. Isso cobre o Freelancer (habilidades de outros jobs equipadas) e
qualquer job com escolhas trocáveis, sem uma aba separada. As regras exatas do
Freelancer não estão no código: confira no site e ajuste os espaços.

## Aparência

Aba **Aparência**: 29 temas prontos (Cristal, Pergaminho, Ébano & Ouro, Mako,
Ivalice, Moogle, Carmesim, Alto contraste, Geada, Crepúsculo, Chocobo, Tonberry,
Coeurl, Eorzea, Aeons, Blitzball, Triple Triad, Kefka, Sephiroth, Bahamut, Ifrit,
Cactuar, Malboro, Gold Saucer, Midgar, Zanarkand, Magitek, Lua Vermelha,
Retrô 16-bit), cada cor ajustável (amostra com paleta ou código #RRGGBB),
fontes, zoom, tamanho do texto, cantos, borda, brilho, opacidade dos painéis,
imagem de fundo e abas opcionais (Magia, Itens mágicos, Materia, Companheiros)
que podem sumir. As opções de chat (falar como o personagem, rolagens
secretas, aviso de Limit Break) também ficam aqui.

A fonte **Pixel (retrô)** usa Jersey 10 no texto e VT323 nos títulos, em
tamanho maior que as outras fontes e sem negrito, para continuar legível.

Fichas da versão anterior são convertidas ao abrir: a lista única de
habilidades é dividida nas três novas e os efeitos antigos são removidos.

## Testes

```
python3 tools/ffd20/build_sheet.py --preview /tmp/ffd20.png   # gera .lfm e prévias
python3 tools/ffd20/test_engine.py                            # regras e rolagens
rdk c                                                         # compila
python3 tools/ffd20/test_forms.py plugins/FFd20_Sheet/output/rdkObjs   # forms compilados
```

Fontes: Marcellus SC, Barlow Condensed, VT323 e Jersey 10 (SIL Open Font License 1.1,
licenças em `fonts/`). A Barlow Condensed vai com o nome interno trocado para
"FFd20 Barlow" (versão modificada permitida pela OFL, só o nome mudou): com o nome
original, o Windows a agrupava na família "Barlow" e a ficha caía na fonte padrão.
