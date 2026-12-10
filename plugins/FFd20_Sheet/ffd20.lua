--[[
  Ficha FFd20 - motor de regras e automações.

  Tudo que é calculado fica em campos com prefixo "c_" (nunca editados pelo
  usuário). O formulário principal observa o nó da ficha inteiro e chama
  FFD.schedule(sheet) a cada mudança de campo que NÃO começa com "c_"; o
  recálculo só grava valores que mudaram, então converge sem laços.

  Listas (nós filhos da ficha):
    jobs, habilidades, limites, pericias, ataques, magias, armaduras, itens,
    materia, efeitos, companheiros

  Regras: Pathfinder 1e + substituições do FFd20 (MP, bônus de MP por
  atributo e nível de magia, sub job, Limit Break, afinidades elementais).
]]

require("firecast.lua");
require("ndb.lua");
require("dialogs.lua");

FFD = FFD or {};
local FFD = FFD;

-- ===================================================================
-- Utilidades
-- ===================================================================

local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min;

local function N(v, d)
	local n = tonumber(v);
	if n == nil then return d or 0; end;
	return n;
end;
FFD.N = N;

local function B(v)
	return v == true or v == "true" or v == 1 or v == "1";
end;
FFD.B = B;

local function S(v)
	if v == nil then return ""; end;
	return tostring(v);
end;
FFD.S = S;

local function sgn(n)
	n = N(n);
	if n >= 0 then return "+" .. n; end;
	return tostring(n);
end;
FFD.sgn = sgn;

-- grava só se mudou (evita tráfego de rede e eventos em cascata)
local function put(node, key, value)
	if node == nil then return; end;
	local old = node[key];

	if value == nil then
		if old ~= nil then node[key] = nil; end;
		return;
	end;

	if old == nil or tostring(old) ~= tostring(value) then
		node[key] = value;
	end;
end;
FFD.put = put;

local function children(node, field)
	if node == nil then return {}; end;
	local list = node[field];
	if list == nil then return {}; end;
	local ok, r = pcall(NDB.getChildNodes, list);

	if ok and type(r) == "table" then return r; end;
	return {};
end;
FFD.children = children;

local function trim(s)
	return (S(s):gsub("^%s+", ""):gsub("%s+$", ""));
end;
FFD.trim = trim;

local function fmtThousands(n)
	local s = tostring(floor(N(n)));
	local neg = s:sub(1, 1) == "-";
	if neg then s = s:sub(2); end;
	local out = s:reverse():gsub("(%d%d%d)", "%1."):reverse();
	if out:sub(1, 1) == "." then out = out:sub(2); end;
	return (neg and "-" or "") .. out;
end;
FFD.fmtThousands = fmtThousands;

-- ===================================================================
-- Tabelas de regras
-- ===================================================================

FFD.ATTRS = {"FOR", "DES", "CON", "INT", "SAB", "CAR"};
FFD.ATTR_NAME = {FOR = "Força", DES = "Destreza", CON = "Constituição",
                 INT = "Inteligência", SAB = "Sabedoria", CAR = "Carisma"};
FFD.ATTR_EN = {FOR = "STR", DES = "DEX", CON = "CON", INT = "INT", SAB = "WIS", CAR = "CHA"};

-- Elementos do FFd20 (+ físico para armas). Cores usadas nos chips.
FFD.ELEMENTS = {
	{id = "fisico",  nome = "Físico",         cor = "#C9C9C9"},
	{id = "fogo",    nome = "Fogo",           cor = "#E8603C"},
	{id = "gelo",    nome = "Gelo",           cor = "#8ED8F2"},
	{id = "vento",   nome = "Vento",          cor = "#93D68A"},
	{id = "terra",   nome = "Terra",          cor = "#B98E52"},
	{id = "raio",    nome = "Raio",           cor = "#F0D54A"},
	{id = "agua",    nome = "Água",           cor = "#4C86E8"},
	{id = "sagrado", nome = "Sagrado",        cor = "#F3EAC2"},
	{id = "sombra",  nome = "Sombra",         cor = "#9564C2"},
	{id = "nao",     nome = "Não-elemental",  cor = "#A8A8B8"},
};
FFD.ELEM = {};
for _, e in ipairs(FFD.ELEMENTS) do FFD.ELEM[e.id] = e; end;

-- elementos que têm afinidade na ficha (físico e não-elemental não têm)
FFD.AFF_ELEMENTS = {"fogo", "gelo", "vento", "terra", "raio", "agua", "sagrado", "sombra"};

-- Tamanho: modificador de ataque/CA, de manobra (BMC/DMC), Voo, Furtividade
FFD.SIZES = {
	{id = "minusculo", nome = "Minúsculo",  atk = 8,  cm = -8, voo = 8,  furt = 16, carga = 0.125},
	{id = "diminuto",  nome = "Diminuto",   atk = 4,  cm = -4, voo = 6,  furt = 12, carga = 0.25},
	{id = "miudo",     nome = "Miúdo",      atk = 2,  cm = -2, voo = 4,  furt = 8,  carga = 0.5},
	{id = "pequeno",   nome = "Pequeno",    atk = 1,  cm = -1, voo = 2,  furt = 4,  carga = 0.75},
	{id = "medio",     nome = "Médio",      atk = 0,  cm = 0,  voo = 0,  furt = 0,  carga = 1},
	{id = "grande",    nome = "Grande",     atk = -1, cm = 1,  voo = -2, furt = -4, carga = 2},
	{id = "enorme",    nome = "Enorme",     atk = -2, cm = 2,  voo = -4, furt = -8, carga = 4},
	{id = "imenso",    nome = "Imenso",     atk = -4, cm = 4,  voo = -6, furt = -12, carga = 8},
	{id = "colossal",  nome = "Colossal",   atk = -8, cm = 8,  voo = -8, furt = -16, carga = 16},
};
FFD.SIZE = {};
for _, s in ipairs(FFD.SIZES) do FFD.SIZE[s.id] = s; end;

-- XP para alcançar o nível (índice = nível); trilhas do PF1e
FFD.XP = {
	lenta  = {0, 3000, 7500, 14000, 23000, 35000, 53000, 77000, 115000, 160000, 235000, 330000, 475000, 665000, 955000, 1350000, 1900000, 2700000, 3850000, 5350000},
	media  = {0, 2000, 5000, 9000, 15000, 23000, 35000, 51000, 75000, 105000, 155000, 220000, 315000, 445000, 635000, 890000, 1300000, 1800000, 2550000, 3600000},
	rapida = {0, 1300, 3300, 6000, 10000, 15000, 23000, 34000, 50000, 71000, 105000, 145000, 210000, 295000, 425000, 600000, 850000, 1200000, 1700000, 2400000},
};

-- Bônus de MP por atributo de conjuração (FFd20). Linhas: faixa do valor.
-- Colunas: maior nível de magia que pode conjurar (1º..9º). Já acumulado.
FFD.BONUS_MP = {
	{10, {0, 0, 0, 0, 0, 0, 0, 0, 0}},
	{12, {1, 1, 1, 1, 1, 1, 1, 1, 1}},
	{14, {1, 3, 3, 3, 3, 3, 3, 3, 3}},
	{16, {1, 3, 6, 6, 6, 6, 6, 6, 6}},
	{18, {1, 3, 6, 10, 10, 10, 10, 10, 10}},
	{20, {2, 4, 7, 11, 16, 16, 16, 16, 16}},
	{22, {2, 6, 9, 13, 18, 24, 24, 24, 24}},
	{24, {2, 6, 12, 16, 21, 27, 34, 34, 34}},
	{26, {2, 6, 12, 20, 25, 31, 38, 46, 46}},
	{28, {3, 7, 13, 21, 31, 37, 44, 52, 61}},
	{30, {3, 9, 15, 23, 33, 45, 52, 60, 69}},
};

function FFD.bonusMP(score, spellLevel)
	score, spellLevel = N(score), N(spellLevel);
	if spellLevel < 1 or score < 10 then return 0; end;
	if spellLevel > 9 then spellLevel = 9; end;
	local row = nil;

	for _, r in ipairs(FFD.BONUS_MP) do
		if score >= r[1] then row = r[2]; end;
	end;

	if row == nil then return 0; end;
	return row[spellLevel];
end;

-- Maior nível de magia por tipo de conjurador e nível na classe.
-- (progressões padrão; a ficha permite sobrescrever por job)
function FFD.maxSpellLevel(kind, lvl)
	lvl = N(lvl);
	if lvl <= 0 then return 0; end;

	if kind == "completo" then
		return min(9, ceil(lvl / 2));
	elseif kind == "seis" then
		return min(6, floor((lvl + 2) / 3));
	elseif kind == "quatro" then
		if lvl < 4 then return 0; end;
		return min(4, floor((lvl - 1) / 3));
	end;

	return 0;
end;

-- Capacidade de carga (PF1e): carga pesada máxima por valor de Força
local HEAVY = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 115, 130, 150, 175, 200, 230, 260, 300, 350, 400, 460, 520, 600, 700, 800, 920, 1040, 1200, 1400};

function FFD.heavyLoad(str)
	str = floor(N(str));
	if str <= 0 then return 0; end;
	if str <= 29 then return HEAVY[str]; end;
	-- acima de 29: x4 a cada 10 pontos
	local extra = floor((str - 20) / 10);
	local base = HEAVY[20 + ((str - 20) % 10)];
	return base * (4 ^ extra);
end;

-- deslocamento reduzido por armadura média/pesada ou carga (PF1e)
function FFD.reducedSpeed(base)
	base = N(base);
	if base <= 0 then return 0; end;
	return ceil(base * 2 / 3 / 5) * 5;
end;

-- ===================================================================
-- Listas de escolhas (usadas nos comboBox gerados e na lógica)
-- ===================================================================

FFD.HAB_TIPOS = {
	{id = "talento",  nome = "Talento"},
	{id = "combate",  nome = "Talento de combate"},
	{id = "meta",     nome = "Talento metamágico"},
	{id = "classe",   nome = "Habilidade de classe"},
	{id = "jobtal",   nome = "Talento de job"},
	{id = "comando",  nome = "Comando (sub job)"},
	{id = "racial",   nome = "Traço racial"},
	{id = "traco",    nome = "Traço"},
	{id = "outro",    nome = "Outro"},
};
FFD.HAB_TIPO = {};
for _, t in ipairs(FFD.HAB_TIPOS) do FFD.HAB_TIPO[t.id] = t; end;
FFD.FEAT_TYPES = {talento = true, combate = true, meta = true};

FFD.BONUS_TYPES = {"sem tipo", "aprimoramento", "moral", "sorte", "sagrado", "intuição",
                   "competência", "resistência", "deflexão", "esquiva", "armadura",
                   "escudo", "natural", "circunstância", "tamanho", "alquímico", "racial"};
-- tipos que acumulam entre si
FFD.STACKS = {["sem tipo"] = true, ["esquiva"] = true, ["circunstância"] = true};

-- alvos numéricos dos efeitos (campo no nó do efeito -> nome)
FFD.BUFF_TARGETS = {
	{id = "atq",  nome = "Ataque"},
	{id = "dano", nome = "Dano"},
	{id = "ca",   nome = "CA"},
	{id = "tr",   nome = "Todas TR"},
	{id = "fort", nome = "Fortitude"},
	{id = "ref",  nome = "Reflexos"},
	{id = "von",  nome = "Vontade"},
	{id = "per",  nome = "Perícias"},
	{id = "ini",  nome = "Iniciativa"},
	{id = "desl", nome = "Desloc."},
	{id = "cd",   nome = "CD magias"},
	{id = "nc",   nome = "Nív. conj."},
	{id = "FOR",  nome = "For"}, {id = "DES", nome = "Des"}, {id = "CON", nome = "Con"},
	{id = "INT",  nome = "Int"}, {id = "SAB", nome = "Sab"}, {id = "CAR", nome = "Car"},
};

-- Status do FFd20 e condições do PF1e prontos para adicionar como efeito.
-- Todos os valores podem ser editados depois de adicionados.
FFD.STATUS_PRESETS = {
	{nome = "Haste (Velocidade)", grupo = "bom", atq = 1, ca = 1, tipo = "esquiva", ref = 1, desl = 30, extraAtq = true,
	 notas = "+1 ataque, +1 CA (esquiva), +1 Reflexos, +30 ft, um ataque extra no ataque total. Cancela Slow."},
	{nome = "Protect", grupo = "bom", ca = 2, tipo = "deflexão",
	 notas = "Bônus de deflexão na CA definido pela magia. Ajuste o valor."},
	{nome = "Shell", grupo = "bom", tipo = "moral",
	 notas = "Bônus de moral nas TR contra magias (valor da magia). Aplique na hora da TR."},
	{nome = "Regen", grupo = "bom", porRodada = "1", porRodadaTipo = "cura",
	 notas = "Cura rápida definida pela magia. Ajuste a fórmula por rodada."},
	{nome = "Reflect", grupo = "bom", notas = "Reflete a próxima magia de alvo único (áreas não são refletidas)."},
	{nome = "Float", grupo = "bom", notas = "Flutua; ignora terreno difícil."},
	{nome = "Reraise", grupo = "bom", notas = "Ao morrer, volta com 1 PV."},
	{nome = "Bênção (Bless)", grupo = "bom", atq = 1, tipo = "moral", notas = "+1 de moral no ataque e TR contra medo."},
	{nome = "Berserk", grupo = "mau", FOR = 2, ca = -2, tipo = "sem tipo",
	 notas = "Ataca a criatura mais próxima; só move/investe/ataca. Imune a medo. Sem concentração, metamagia, Especialização em Combate e a maioria das perícias de Int/Des/Car."},
	{nome = "Slow", grupo = "mau", atq = -1, ca = -1, ref = -1,
	 notas = "Uma ação padrão OU de movimento por turno; metade do deslocamento. Cancela Haste."},
	{nome = "Poisoned (Veneno)", grupo = "mau", porRodada = "1d6", porRodadaTipo = "dano", elemento = "nao",
	 notas = "1d6 não-elemental por rodada."},
	{nome = "Sapped", grupo = "mau", porRodada = "1d6", porRodadaTipo = "dano", elemento = "nao",
	 notas = "Como Poisoned; só Esuna cura."},
	{nome = "Burning (Queimando)", grupo = "mau", porRodada = "1d6", porRodadaTipo = "dano", elemento = "fogo",
	 notas = "1d6 de fogo por rodada; Reflexos (CD da magia) a cada rodada encerra. Água apaga."},
	{nome = "Bleed (Sangramento)", grupo = "mau", porRodada = "1", porRodadaTipo = "dano", elemento = "nao",
	 notas = "Dano no início do turno. Cura (CD 15) ou qualquer cura mágica encerra."},
	{nome = "Doom", grupo = "mau", duracaoDados = "2d4",
	 notas = "Morre quando a contagem chegar a 0, a menos que seja curado."},
	{nome = "Cursed (Amaldiçoado)", grupo = "mau", semLimite = true, notas = "Não pode usar Limit Breaks."},
	{nome = "Silenced (Silêncio)", grupo = "mau", silencio = true, notas = "Não pode conjurar magias nem usar canções."},
	{nome = "Blind (Cego)", grupo = "mau", ca = -2,
	 notas = "-2 CA, perde Des na CA, -4 em perícias de For/Des e Percepção visual; 50% de chance de erro."},
	{nome = "Dimmed", grupo = "mau", ca = -1, notas = "-1 CA, -1 em testes de For/Des; 20% de falha em testes de visão. Light remove."},
	{nome = "Confused (Confuso)", grupo = "mau", notas = "Role d100 no início do turno."},
	{nome = "Sleep (Sono)", grupo = "mau", notas = "Indefeso até ser acordado."},
	{nome = "Stop", grupo = "mau", notas = "Indefeso; não age."},
	{nome = "Frog (Sapo)", grupo = "mau", notas = "Sapo Miúdo; mantém PV; só pode saltar."},
	{nome = "Mini", grupo = "mau", notas = "Tamanho Minúsculo; causa 10% do dano."},
	{nome = "Zombie", grupo = "mau", notas = "Tratado como morto-vivo: cura causa dano."},
	{nome = "Drenched (Encharcado)", grupo = "mau", notas = "Raio causa +1d6; fogo remove."},
	{nome = "Static (Estático)", grupo = "mau", notas = "1d6 de raio ao tocar metal, mover-se de armadura de metal ou brandir arma de metal."},
	{nome = "Weighted (Pesado)", grupo = "mau", desl = -5, notas = "-5 ft; não pode correr nem investir. Água remove."},
	{nome = "Squalled", grupo = "mau", notas = "-2 em concentração, -1 em ataques à distância."},
	{nome = "Abalado (Shaken)", grupo = "mau", atq = -2, tr = -2, per = -2, notas = "-2 em ataques, TR, perícias e testes de atributo."},
	{nome = "Enjoado (Sickened)", grupo = "mau", atq = -2, dano = -2, tr = -2, per = -2, notas = "-2 em ataques, dano, TR, perícias e testes de atributo."},
	{nome = "Fatigado", grupo = "mau", FOR = -2, DES = -2, notas = "Não pode correr nem investir."},
	{nome = "Exausto", grupo = "mau", FOR = -6, DES = -6, notas = "Metade do deslocamento."},
	{nome = "Enredado", grupo = "mau", atq = -2, DES = -4, notas = "Metade do deslocamento; concentração para conjurar."},
	{nome = "Personalizado", grupo = "outro", notas = ""},
};

-- ===================================================================
-- Ajudantes de leitura
-- ===================================================================

function FFD.attrMod(sheet, a)
	return N(sheet["c_" .. a .. "Mod"]);
end;

function FFD.attrScore(sheet, a)
	return N(sheet["c_" .. a], 10);
end;

function FFD.sizeOf(sheet)
	return FFD.SIZE[S(sheet.tamanho)] or FFD.SIZE.medio;
end;

function FFD.jobColor(sheet, jobName)
	jobName = trim(jobName):lower();
	if jobName == "" then return nil; end;

	for _, j in ipairs(children(sheet, "jobs")) do
		if trim(j.nome):lower() == jobName then
			local c = S(j.cor);
			if c ~= "" then return c; end;
			return nil;
		end;
	end;

	return nil;
end;

-- nomes dos jobs (para os combos de origem)
function FFD.jobNames(sheet)
	local names = {};

	for _, j in ipairs(children(sheet, "jobs")) do
		local n = trim(j.nome);
		if n ~= "" then names[#names + 1] = n; end;
	end;

	return names;
end;
