--[[
  Ficha FFd20 - temas visuais.

  O gerador do layout marca cada controle com um "papel" (painel, título,
  campo, botão...). Cada form traz uma tabela ROLES (papel -> nomes de
  controles) e SIZES (nome -> tamanho base da fonte). FFD.applyTheme pinta
  tudo a partir das cores salvas na ficha (campos th_*), que começam com
  os valores do tema escolhido e podem ser ajustadas uma a uma.
]]

require("ffd20.lua");

local FFD = FFD;
local N, S, trim = FFD.N, FFD.S, FFD.trim;

-- chaves de cor editáveis (campo th_<id>)
FFD.THEME_KEYS = {
	{id = "bg",        nome = "Fundo"},
	{id = "panel",     nome = "Painel"},
	{id = "edge",      nome = "Borda do painel"},
	{id = "title",     nome = "Títulos"},
	{id = "text",      nome = "Texto"},
	{id = "muted",     nome = "Rótulos"},
	{id = "field",     nome = "Campo"},
	{id = "fieldEdge", nome = "Borda do campo"},
	{id = "accent",    nome = "Destaque"},
	{id = "accentText",nome = "Texto do destaque"},
	{id = "rule",      nome = "Linhas"},
	{id = "hp",        nome = "Barra de PV"},
	{id = "mp",        nome = "Barra de MP"},
	{id = "lb",        nome = "Limit Break"},
	{id = "xp",        nome = "Barra de XP"},
};

-- números editáveis (campo th_<id>)
FFD.THEME_NUMS = {"gloss", "radius", "border", "panelOp"};

FFD.FONTS = {
	{id = "classico", nome = "Marcellus SC + Barlow",  title = "Marcellus SC",     body = "FFd20 Barlow"},
	{id = "condensado", nome = "Barlow (só)",          title = "FFd20 Barlow",     body = "FFd20 Barlow"},
	-- fontes pixel são pequenas para o mesmo tamanho em pontos: escala própria e sem negrito
	{id = "retro",    nome = "Pixel (retrô)",          title = "VT323",            body = "Jersey 10",
	 titleScale = 1.25, bodyScale = 1.2, noBold = true},
	{id = "sistema",  nome = "Fonte do sistema",       title = nil,                body = nil},
};
FFD.FONT = {};
for _, f in ipairs(FFD.FONTS) do FFD.FONT[f.id] = f; end;

FFD.THEMES = {
	{id = "cristal", nome = "Cristal",
	 bg = "#05060F", panel = "#1B2A78", edge = "#E8ECF8", title = "#FFE7A3", text = "#F4F6FF", muted = "#A9B4E6",
	 field = "#0F1A55", fieldEdge = "#5A6BC0", accent = "#F2C14E", accentText = "#1A1300", rule = "#8C9BE0",
	 hp = "#4CC46B", mp = "#4C9BF0", lb = "#F08A2E", xp = "#C9A7F5",
	 gloss = 18, radius = 6, border = 2, panelOp = 100, fonte = "classico"},

	{id = "pergaminho", nome = "Pergaminho",
	 bg = "#2B2118", panel = "#EFE2C4", edge = "#7A5A35", title = "#5B2A12", text = "#2A1D12", muted = "#7C6446",
	 field = "#F8F0DC", fieldEdge = "#B59A70", accent = "#8E2B1F", accentText = "#FFF4E0", rule = "#B59A70",
	 hp = "#4F8A3A", mp = "#3D6AA8", lb = "#B5542A", xp = "#7A4C8E",
	 gloss = 0, radius = 2, border = 1, panelOp = 100, fonte = "classico"},

	{id = "ebano", nome = "Ébano & Ouro",
	 bg = "#0A0A0A", panel = "#151412", edge = "#B8963E", title = "#E3C878", text = "#ECE6D6", muted = "#9A9078",
	 field = "#0E0D0B", fieldEdge = "#5E4F2A", accent = "#C9A24A", accentText = "#120E04", rule = "#5E4F2A",
	 hp = "#6BAF5B", mp = "#5B8FD9", lb = "#E0913A", xp = "#B79BE0",
	 gloss = 6, radius = 0, border = 1, panelOp = 100, fonte = "classico"},

	{id = "mako", nome = "Mako",
	 bg = "#030B09", panel = "#0B1F1A", edge = "#2FD6A2", title = "#7CFFD4", text = "#DDF7EE", muted = "#6FA796",
	 field = "#061512", fieldEdge = "#1F6F5A", accent = "#2FD6A2", accentText = "#02140F", rule = "#1F6F5A",
	 hp = "#56D364", mp = "#3FB8E8", lb = "#F2A33A", xp = "#9C8CF0",
	 gloss = 10, radius = 3, border = 1, panelOp = 92, fonte = "condensado"},

	{id = "ivalice", nome = "Ivalice",
	 bg = "#1E1A14", panel = "#3A3326", edge = "#C7B08A", title = "#F1DEB4", text = "#F4EBDA", muted = "#B7A687",
	 field = "#2A2419", fieldEdge = "#7D6C4F", accent = "#D98E48", accentText = "#1E1206", rule = "#7D6C4F",
	 hp = "#7DBA5B", mp = "#6C9FD6", lb = "#D9773E", xp = "#B79BD0",
	 gloss = 8, radius = 4, border = 1, panelOp = 100, fonte = "classico"},

	{id = "moogle", nome = "Moogle",
	 bg = "#F5EEF2", panel = "#FFFFFF", edge = "#D9B8C8", title = "#B23A62", text = "#3A2A33", muted = "#94788A",
	 field = "#FBF5F8", fieldEdge = "#E3C6D4", accent = "#E2557F", accentText = "#FFFFFF", rule = "#EBD3DE",
	 hp = "#5DBB72", mp = "#5A8EE0", lb = "#F08A4B", xp = "#A77BDB",
	 gloss = 0, radius = 10, border = 1, panelOp = 100, fonte = "condensado"},

	{id = "carmesim", nome = "Carmesim",
	 bg = "#0C0405", panel = "#2A0C10", edge = "#C23B45", title = "#FFC2B0", text = "#F7E6E6", muted = "#B98A8C",
	 field = "#1A0608", fieldEdge = "#6E1D24", accent = "#E04A3F", accentText = "#FFF3F0", rule = "#6E1D24",
	 hp = "#61C06B", mp = "#5C8FE6", lb = "#F2A93B", xp = "#C79BF0",
	 gloss = 12, radius = 4, border = 2, panelOp = 100, fonte = "classico"},

	{id = "contraste", nome = "Alto contraste",
	 bg = "#000000", panel = "#000000", edge = "#FFFFFF", title = "#FFFF00", text = "#FFFFFF", muted = "#D0D0D0",
	 field = "#000000", fieldEdge = "#FFFFFF", accent = "#FFFF00", accentText = "#000000", rule = "#FFFFFF",
	 hp = "#00FF66", mp = "#33B5FF", lb = "#FF9900", xp = "#FF66FF",
	 gloss = 0, radius = 0, border = 2, panelOp = 100, fonte = "condensado"},

	{id = "geada", nome = "Geada",
	 bg = "#C9D8E6", panel = "#EEF4FA", edge = "#7FA3C4", title = "#1F4E79", text = "#1B2A3A", muted = "#5D7690",
	 field = "#FFFFFF", fieldEdge = "#A9C2DA", accent = "#2F7DC0", accentText = "#FFFFFF", rule = "#B8CCE0",
	 hp = "#3FA36B", mp = "#3A7BD5", lb = "#E07A3A", xp = "#8A6FD1",
	 gloss = 14, radius = 8, border = 1, panelOp = 96, fonte = "classico"},

	{id = "crepusculo", nome = "Crepúsculo",
	 bg = "#0D0A1A", panel = "#221A3D", edge = "#8C6FD6", title = "#FFC58A", text = "#EDE7FA", muted = "#A497C8",
	 field = "#17112C", fieldEdge = "#4E3F86", accent = "#FF8A5C", accentText = "#1A0B05", rule = "#4E3F86",
	 hp = "#5CCB8A", mp = "#5AA2F0", lb = "#FF8A5C", xp = "#D08CF0",
	 gloss = 10, radius = 5, border = 1, panelOp = 100, fonte = "condensado"},

	{id = "chocobo", nome = "Chocobo",
	 bg = "#E3B93A", panel = "#FFF6D6", edge = "#C98B1E", title = "#7A4508", text = "#3A2A10", muted = "#7E6230",
	 field = "#FFFBEA", fieldEdge = "#E2C27A", accent = "#A85208", accentText = "#FFFFFF", rule = "#EBD49A",
	 hp = "#4E9F3D", mp = "#3A7BD5", lb = "#E0631A", xp = "#8E62C9",
	 gloss = 14, radius = 10, border = 1, panelOp = 100, fonte = "classico"},

	{id = "tonberry", nome = "Tonberry",
	 bg = "#0A110B", panel = "#1B2A1D", edge = "#6E8F55", title = "#F2C66B", text = "#E4EBD8", muted = "#97A88A",
	 field = "#111B12", fieldEdge = "#3F5A37", accent = "#F2A93B", accentText = "#1A1002", rule = "#3F5A37",
	 hp = "#7CC45E", mp = "#5A9BD8", lb = "#F2A93B", xp = "#B494D8",
	 gloss = 6, radius = 3, border = 1, panelOp = 100, fonte = "classico"},

	{id = "coeurl", nome = "Coeurl",
	 bg = "#0E0C14", panel = "#25213A", edge = "#9AA7C9", title = "#E8E1F5", text = "#EDEAF5", muted = "#A39CBB",
	 field = "#18152A", fieldEdge = "#4A4566", accent = "#5FD0FF", accentText = "#04121A", rule = "#4A4566",
	 hp = "#5CCB7A", mp = "#5FD0FF", lb = "#FFD84D", xp = "#C48CF0",
	 gloss = 12, radius = 6, border = 1, panelOp = 100, fonte = "condensado"},

	{id = "eorzea", nome = "Eorzea",
	 bg = "#070B14", panel = "#121A2B", edge = "#8C7A4E", title = "#E9D8A6", text = "#E6E8EE", muted = "#959EB3",
	 field = "#0C1220", fieldEdge = "#3A4560", accent = "#D9B66A", accentText = "#120D02", rule = "#2E3850",
	 hp = "#6CC06A", mp = "#4FA3E8", lb = "#E8A33D", xp = "#B59BE0",
	 gloss = 8, radius = 2, border = 1, panelOp = 96, fonte = "classico"},

	{id = "aeons", nome = "Aeons",
	 bg = "#051317", panel = "#0F2E36", edge = "#7FD8E0", title = "#C9F5FF", text = "#E3F6F8", muted = "#8DBCC2",
	 field = "#0A2228", fieldEdge = "#2D6670", accent = "#E8A6F0", accentText = "#1F0A24", rule = "#2D6670",
	 hp = "#5FD18C", mp = "#6FB8FF", lb = "#F0B35A", xp = "#E8A6F0",
	 gloss = 18, radius = 8, border = 1, panelOp = 94, fonte = "classico"},

	{id = "blitzball", nome = "Blitzball",
	 bg = "#0A4C8A", panel = "#E8F6FF", edge = "#1E88E5", title = "#0B3D6E", text = "#10263D", muted = "#4A6888",
	 field = "#FFFFFF", fieldEdge = "#9BC9EF", accent = "#E89A00", accentText = "#1F1300", rule = "#BFDDF5",
	 hp = "#2FA866", mp = "#1E88E5", lb = "#F26B1D", xp = "#8A5CD6",
	 gloss = 20, radius = 12, border = 2, panelOp = 100, fonte = "condensado"},

	{id = "tripletriad", nome = "Triple Triad",
	 bg = "#1A1410", panel = "#F3EAD7", edge = "#B23A3A", title = "#22367F", text = "#2A2018", muted = "#76674F",
	 field = "#FFF9EC", fieldEdge = "#C9B48E", accent = "#B23A3A", accentText = "#FFFFFF", rule = "#D6C4A0",
	 hp = "#4E9A3A", mp = "#2A55B8", lb = "#C4572A", xp = "#7A4C9E",
	 gloss = 4, radius = 6, border = 2, panelOp = 100, fonte = "classico"},

	{id = "kefka", nome = "Kefka",
	 bg = "#1B0B22", panel = "#3A1240", edge = "#F5D328", title = "#FF6FAE", text = "#FFF2FA", muted = "#CFA0D1",
	 field = "#2A0C30", fieldEdge = "#8A3D92", accent = "#F5D328", accentText = "#2A0A20", rule = "#8A3D92",
	 hp = "#6BE37A", mp = "#4FC3FF", lb = "#FF4F4F", xp = "#F5D328",
	 gloss = 16, radius = 10, border = 2, panelOp = 100, fonte = "condensado"},

	{id = "sephiroth", nome = "Sephiroth",
	 bg = "#050506", panel = "#121316", edge = "#C9CED6", title = "#E7ECF2", text = "#DDE1E6", muted = "#8E949D",
	 field = "#0B0C0E", fieldEdge = "#3A3E45", accent = "#6BE39A", accentText = "#021208", rule = "#2A2D33",
	 hp = "#6BE39A", mp = "#7AA8E8", lb = "#D9DEE6", xp = "#9C8FD0",
	 gloss = 4, radius = 0, border = 1, panelOp = 100, fonte = "classico"},

	{id = "bahamut", nome = "Bahamut",
	 bg = "#07070D", panel = "#171826", edge = "#6A5ACD", title = "#FFD38A", text = "#E8E6F2", muted = "#9894B5",
	 field = "#0F1019", fieldEdge = "#3A3760", accent = "#FF7A3D", accentText = "#1A0800", rule = "#3A3760",
	 hp = "#5CC97A", mp = "#6A8CFF", lb = "#FF7A3D", xp = "#A98CF0",
	 gloss = 10, radius = 4, border = 2, panelOp = 100, fonte = "classico"},

	{id = "ifrit", nome = "Ifrit",
	 bg = "#120503", panel = "#2B0E08", edge = "#FF6A2A", title = "#FFC36B", text = "#FBE6D8", muted = "#C59A84",
	 field = "#1C0805", fieldEdge = "#7A2A14", accent = "#FF6A2A", accentText = "#1A0500", rule = "#6B2412",
	 hp = "#7CCB5A", mp = "#5C9BE6", lb = "#FFB13B", xp = "#D68CE0",
	 gloss = 14, radius = 4, border = 2, panelOp = 100, fonte = "classico"},

	{id = "cactuar", nome = "Cactuar",
	 bg = "#D9B878", panel = "#FFF4DC", edge = "#4E9A3A", title = "#2B6620", text = "#33281A", muted = "#7A6650",
	 field = "#FFFAEE", fieldEdge = "#D8C08C", accent = "#357A26", accentText = "#FFFFFF", rule = "#E6D2A6",
	 hp = "#3F8A2E", mp = "#3577C8", lb = "#E0732A", xp = "#9460C0",
	 gloss = 10, radius = 14, border = 1, panelOp = 100, fonte = "condensado"},

	{id = "malboro", nome = "Malboro",
	 bg = "#10140A", panel = "#2A2F17", edge = "#9DB33A", title = "#E1F08A", text = "#EEF2DA", muted = "#A8AF8B",
	 field = "#1B200E", fieldEdge = "#535F25", accent = "#C062E0", accentText = "#1A0622", rule = "#535F25",
	 hp = "#9DCC3A", mp = "#5AA0D8", lb = "#E8A63A", xp = "#C062E0",
	 gloss = 8, radius = 8, border = 1, panelOp = 100, fonte = "condensado"},

	{id = "goldsaucer", nome = "Gold Saucer",
	 bg = "#120826", panel = "#261246", edge = "#FFD447", title = "#FFE98A", text = "#F5EEFF", muted = "#BCA8DC",
	 field = "#1A0C33", fieldEdge = "#5B3A8E", accent = "#FF4FA3", accentText = "#2A0016", rule = "#5B3A8E",
	 hp = "#5BE38A", mp = "#4FB8FF", lb = "#FFD447", xp = "#FF4FA3",
	 gloss = 24, radius = 10, border = 2, panelOp = 100, fonte = "condensado"},

	{id = "midgar", nome = "Midgar",
	 bg = "#0B0C0B", panel = "#1F201E", edge = "#A66A3F", title = "#E8B27A", text = "#E2E3DE", muted = "#959690",
	 field = "#151614", fieldEdge = "#4A443C", accent = "#D9822B", accentText = "#170A00", rule = "#3E3A33",
	 hp = "#8FD35A", mp = "#58A6D6", lb = "#D9822B", xp = "#A890D0",
	 gloss = 4, radius = 1, border = 1, panelOp = 100, fonte = "condensado"},

	{id = "zanarkand", nome = "Zanarkand",
	 bg = "#05070F", panel = "#10172B", edge = "#FF9F43", title = "#FFD8A8", text = "#E6ECFA", muted = "#909CBC",
	 field = "#0A1020", fieldEdge = "#33406A", accent = "#4FD1FF", accentText = "#02121A", rule = "#2A3558",
	 hp = "#5CD68A", mp = "#4FD1FF", lb = "#FF9F43", xp = "#B79CFF",
	 gloss = 16, radius = 6, border = 1, panelOp = 92, fonte = "classico"},

	{id = "magitek", nome = "Magitek",
	 bg = "#0D0F12", panel = "#22262C", edge = "#B07D4F", title = "#F0C987", text = "#E8E4DC", muted = "#A09B90",
	 field = "#16191D", fieldEdge = "#4A4F57", accent = "#E0566B", accentText = "#1A0306", rule = "#3B4048",
	 hp = "#7CC46A", mp = "#5FA8E0", lb = "#E0566B", xp = "#B48CD8",
	 gloss = 12, radius = 2, border = 2, panelOp = 100, fonte = "retro"},

	{id = "lunar", nome = "Lua Vermelha",
	 bg = "#08040A", panel = "#1E0F1A", edge = "#D94A5A", title = "#F6C9D0", text = "#F3E6EA", muted = "#AE8F99",
	 field = "#140A12", fieldEdge = "#5C2234", accent = "#D94A5A", accentText = "#1A0205", rule = "#4A1C2B",
	 hp = "#6CCB7A", mp = "#7A9CF0", lb = "#F2A33A", xp = "#C99BE0",
	 gloss = 10, radius = 5, border = 1, panelOp = 100, fonte = "classico"},

	{id = "retro", nome = "Retrô 16-bit",
	 bg = "#000000", panel = "#1018A0", edge = "#FFFFFF", title = "#FFFFFF", text = "#FFFFFF", muted = "#B8C0FF",
	 field = "#000060", fieldEdge = "#8890F0", accent = "#FFFFFF", accentText = "#1018A0", rule = "#8890F0",
	 hp = "#40E040", mp = "#40A0FF", lb = "#FF8020", xp = "#E080FF",
	 gloss = 22, radius = 4, border = 3, panelOp = 100, fonte = "retro"},
};
FFD.THEME = {};
for _, t in ipairs(FFD.THEMES) do FFD.THEME[t.id] = t; end;

-- --------------------------------------------------------------------
-- Cores: utilidades
-- --------------------------------------------------------------------

local function parseHex(c)
	c = S(c):gsub("^#", ""):gsub("^0x", "");
	if #c == 3 or #c == 4 then
		c = c:gsub(".", "%0%0");
	end;
	local r, g, b = tonumber(c:sub(1, 2), 16), tonumber(c:sub(3, 4), 16), tonumber(c:sub(5, 6), 16);
	if r == nil or g == nil or b == nil then return nil; end;
	local a = (#c >= 8) and tonumber(c:sub(7, 8), 16) or 255;
	return r, g, b, a;
end;

local function hex(r, g, b, a)
	local function cl(v) return math.max(0, math.min(255, math.floor(v + 0.5))); end;
	local s = string.format("#%02X%02X%02X", cl(r), cl(g), cl(b));
	if a ~= nil and a < 255 then s = s .. string.format("%02X", cl(a)); end;
	return s;
end;

function FFD.withAlpha(c, alpha01)
	local r, g, b = parseHex(c);
	if r == nil then return c; end;
	return hex(r, g, b, 255 * alpha01);
end;

function FFD.mix(c1, c2, t)
	local r1, g1, b1 = parseHex(c1);
	local r2, g2, b2 = parseHex(c2);
	if r1 == nil or r2 == nil then return c1; end;
	return hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t);
end;

function FFD.luminance(c)
	local r, g, b = parseHex(c);
	if r == nil then return 0; end;
	return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
end;

-- --------------------------------------------------------------------
-- Tema efetivo de uma ficha
-- --------------------------------------------------------------------

function FFD.themeOf(sheet)
	local base = FFD.THEME[S(sheet and sheet.th_preset)] or FFD.THEMES[1];
	local t = {};

	for k, v in pairs(base) do t[k] = v; end;

	if sheet ~= nil then
		for _, k in ipairs(FFD.THEME_KEYS) do
			local v = trim(sheet["th_" .. k.id]);
			if v ~= "" and parseHex(v) ~= nil then t[k.id] = v; end;
		end;

		for _, k in ipairs(FFD.THEME_NUMS) do
			local v = tonumber(sheet["th_" .. k]);
			if v ~= nil then t[k] = v; end;
		end;

		local f = S(sheet.th_fonte);
		if FFD.FONT[f] then t.fonte = f; end;
	end;

	local font = FFD.FONT[t.fonte] or FFD.FONTS[1];
	t.fontTitle = font.title;
	t.fontBody = font.body;
	t.titleScale = font.titleScale or 1;
	t.bodyScale = font.bodyScale or 1;
	t.noBold = font.noBold == true;
	t.textScale = math.max(70, math.min(160, N(sheet and sheet.th_texto, 100))) / 100;
	t.dark = FFD.luminance(t.panel) < 0.5;
	return t;
end;

-- copia um tema pronto para os campos editáveis (o usuário ajusta depois)
function FFD.loadPreset(sheet, id)
	local p = FFD.THEME[id];
	if p == nil or sheet == nil then return; end;
	NDB.beginUpdate(sheet);
	sheet.th_preset = id;
	for _, k in ipairs(FFD.THEME_KEYS) do sheet["th_" .. k.id] = p[k.id]; end;
	for _, k in ipairs(FFD.THEME_NUMS) do sheet["th_" .. k] = p[k]; end;
	sheet.th_fonte = p.fonte;
	NDB.endUpdate(sheet);
end;

-- --------------------------------------------------------------------
-- Aplicação
-- --------------------------------------------------------------------

local function set(ctrl, prop, value)
	if ctrl == nil or value == nil then return; end;
	pcall(function() ctrl[prop] = value; end);
end;

local function each(form, roles, role, fn)
	local list = roles[role];
	if list == nil then return; end;

	for _, name in ipairs(list) do
		local c = form[name];
		if c ~= nil then fn(c, name); end;
	end;
end;

-- Pinta um form. sheet = nó raiz da ficha (de onde vêm as cores).
function FFD.applyTheme(form, roles, sizes, sheet)
	if form == nil or roles == nil then return; end;
	local t = FFD.themeOf(sheet);
	local radius, border = N(t.radius), N(t.border);
	local panelColor = FFD.withAlpha(t.panel, N(t.panelOp, 100) / 100);
	local fr = math.max(0, math.floor(radius * 0.6));
	local scale = t.textScale;

	set(form, "theme", t.dark and "dark" or "light");

	-- "Fonte do sistema": volta à fonte padrão da plataforma, lida de um controle
	-- que ainda não recebeu fonte embutida (a primeira pintura do form).
	if form._ffdSysFont == nil then
		local known = {};
		for _, f in ipairs(FFD.FONTS) do
			if f.title then known[f.title] = true; end;
			if f.body then known[f.body] = true; end;
		end;
		for _, role in ipairs({"C", "V", "E", "A"}) do
			for _, n in ipairs(roles[role] or {}) do
				local c = form[n];
				local ok, fam = pcall(function() return c and c.fontFamily; end);
				if ok and type(fam) == "string" and fam ~= "" and not known[fam] then
					form._ffdSysFont = fam;
					break;
				end;
			end;
			if form._ffdSysFont then break; end;
		end;
		form._ffdSysFont = form._ffdSysFont or FFD._sysFont or false;
		if form._ffdSysFont then FFD._sysFont = FFD._sysFont or form._ffdSysFont; end;
	end;

	local function font(c, name, family, cap)
		if family == nil and form._ffdSysFont then family = form._ffdSysFont; end;
		if family ~= nil then set(c, "fontFamily", family); end;
		local base = sizes and sizes[name];
		local fs = (family ~= nil and family == t.fontTitle) and t.titleScale or t.bodyScale;
		if cap ~= nil then fs = math.min(fs, cap); end;
		if base ~= nil then set(c, "fontSize", math.floor(base * scale * fs + 0.5)); end;
	end;

	-- negrito: some nas fontes pixel (fica borrado), volta nas outras
	each(form, roles, "BOLD", function(c) set(c, "fontStyle", t.noBold and "" or "bold"); end);

	each(form, roles, "BG", function(c) set(c, "color", t.bg); end);

	each(form, roles, "P", function(c)
		set(c, "color", panelColor);
		set(c, "strokeColor", t.edge);
		set(c, "strokeSize", border);
		set(c, "xradius", radius);
		set(c, "yradius", radius);
	end);

	-- painel interno (sub-blocos dentro de painéis)
	each(form, roles, "Q", function(c)
		set(c, "color", FFD.withAlpha(FFD.mix(t.panel, t.text, 0.06), N(t.panelOp, 100) / 100));
		set(c, "strokeColor", FFD.mix(t.panel, t.edge, 0.35));
		set(c, "strokeSize", 1);
		set(c, "xradius", fr);
		set(c, "yradius", fr);
	end);

	each(form, roles, "G", function(c) set(c, "opacity", N(t.gloss) / 100); set(c, "visible", N(t.gloss) > 0); end);

	each(form, roles, "T", function(c, n) set(c, "fontColor", t.title); font(c, n, t.fontTitle); end);
	each(form, roles, "R", function(c) set(c, "strokeColor", t.rule); end);
	each(form, roles, "C", function(c, n) set(c, "fontColor", t.muted); font(c, n, t.fontBody); end);
	each(form, roles, "V", function(c, n) set(c, "fontColor", t.text); font(c, n, t.fontBody); end);
	each(form, roles, "X", function(c, n) set(c, "fontColor", t.text); font(c, n, t.fontTitle); end);
	each(form, roles, "A", function(c, n) set(c, "fontColor", t.accent); font(c, n, t.fontBody); end);

	each(form, roles, "F", function(c)
		set(c, "color", t.field);
		set(c, "strokeColor", t.fieldEdge);
		set(c, "strokeSize", 1);
		set(c, "xradius", fr);
		set(c, "yradius", fr);
	end);

	each(form, roles, "E", function(c, n) set(c, "fontColor", t.text); font(c, n, t.fontBody); end);

	each(form, roles, "B", function(c)
		set(c, "color", t.accent);
		set(c, "strokeColor", t.accent);
		set(c, "xradius", fr);
		set(c, "yradius", fr);
	end);
	each(form, roles, "BT", function(c, n) set(c, "fontColor", t.accentText); font(c, n, t.fontBody); end);

	each(form, roles, "K", function(c)
		set(c, "color", FFD.withAlpha(t.text, 0.04));
		set(c, "strokeColor", FFD.mix(t.panel, t.edge, 0.6));
		set(c, "xradius", fr);
		set(c, "yradius", fr);
	end);
	each(form, roles, "KT", function(c, n) set(c, "fontColor", t.text); font(c, n, t.fontBody); end);

	each(form, roles, "ICO", function(c) set(c, "color", t.text); end);

	each(form, roles, "CHK", function(c, n) set(c, "fontColor", t.text); font(c, n, t.fontBody); end);

	for _, bar in ipairs({"hp", "mp", "lb", "xp"}) do
		each(form, roles, bar:upper(), function(c) set(c, "color", t[bar]); end);
	end;

	-- trilho das barras
	each(form, roles, "TRK", function(c)
		set(c, "color", FFD.mix(t.field, t.bg, 0.3));
		set(c, "strokeColor", t.fieldEdge);
		set(c, "xradius", 2);
		set(c, "yradius", 2);
	end);

	each(form, roles, "RICH", function(c)
		set(c, "backgroundColor", t.field);
		set(c, "defaultFontColor", t.text);
	end);

	-- abas: texto (o sublinhado/ativo é pintado por FFD.paintTabs)
	-- abas têm largura fixa: a escala da fonte pixel é limitada para o texto caber
	each(form, roles, "TAB", function(c, n) font(c, n, t.fontTitle, 1.12); end);

	if form._ffdTabs ~= nil then FFD.paintTabs(form, t); end;
	if form._ffdAfterTheme ~= nil then pcall(form._ffdAfterTheme, t); end;
end;

-- --------------------------------------------------------------------
-- Abas próprias (labels + páginas que trocam de visibilidade)
-- form._ffdTabs = {{label = ctrl, page = ctrl, mark = ctrl, id = "..."}, ...}
-- --------------------------------------------------------------------

-- primeira cor da lista que se lê bem sobre o fundo (as abas ficam sobre th_bg,
-- não sobre o painel: em temas claros com fundo escuro o título sumia)
function FFD.readableOn(bg, ...)
	local lb = FFD.luminance(bg);
	for _, c in ipairs({...}) do
		if c ~= nil and math.abs(FFD.luminance(c) - lb) >= 0.4 then return c; end;
	end;
	return lb < 0.5 and "#FFFFFF" or "#000000";
end;

function FFD.paintTabs(form, t)
	if form._ffdTabs == nil then return; end;
	t = t or FFD.themeOf(form._ffdSheet);
	local active = form._ffdActiveTab;
	local tabOn = FFD.readableOn(t.bg, t.title, t.accent, t.edge, t.text, t.panel);
	local tabOff = FFD.mix(tabOn, t.bg, 0.3);

	for _, tab in ipairs(form._ffdTabs) do
		local on = tab.id == active;
		set(tab.label, "fontColor", on and tabOn or tabOff);
		set(tab.mark, "color", t.accent);
		set(tab.mark, "visible", on);
	end;
end;

function FFD.selectTab(form, id)
	form._ffdActiveTab = id;

	for _, tab in ipairs(form._ffdTabs or {}) do
		set(tab.page, "visible", tab.id == id);
	end;

	FFD.paintTabs(form);
end;

-- --------------------------------------------------------------------
-- Forms de itens das listas: registro para repintar quando o tema mudar
-- e para atualizar listas dependentes (nomes de jobs).
-- --------------------------------------------------------------------

local itemForms = setmetatable({}, {__mode = "k"});   -- root -> {form = {roles, sizes}}

function FFD.registerItemForm(root, form, roles, sizes)
	if root == nil or form == nil then return; end;
	local reg = itemForms[root];

	if reg == nil then
		reg = setmetatable({}, {__mode = "k"});
		itemForms[root] = reg;
	end;

	reg[form] = {roles = roles, sizes = sizes};
	FFD.applyTheme(form, roles, sizes, root);
	if form._ffdRefresh ~= nil then pcall(form._ffdRefresh); end;
end;

function FFD.unregisterItemForm(root, form)
	local reg = root and itemForms[root];
	if reg ~= nil then reg[form] = nil; end;
end;

function FFD.rethemeChildren(root)
	local reg = root and itemForms[root];
	if reg == nil then return; end;

	for form, info in pairs(reg) do
		pcall(FFD.applyTheme, form, info.roles, info.sizes, root);
	end;
end;

function FFD.refreshChildren(root)
	local reg = root and itemForms[root];
	if reg == nil then return; end;

	for form in pairs(reg) do
		if form._ffdRefresh ~= nil then pcall(form._ffdRefresh); end;
	end;
end;
