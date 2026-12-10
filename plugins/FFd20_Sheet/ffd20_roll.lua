--[[
  Ficha FFd20 - rolagens e ações (ataques, magias, Limit Break, dano com
  afinidade elemental, descanso, itens, dados de vida, companheiros).
]]

require("ffd20.lua");
require("ffd20_calc.lua");

local FFD = FFD;
local N, B, S, put, children, sgn, trim = FFD.N, FFD.B, FFD.S, FFD.put, FFD.children, FFD.sgn, FFD.trim;
local listNode = FFD.listNode;
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min;

-- ===================================================================
-- Chat
-- ===================================================================

local function roomOf(sheet)
	local ok, mesa = pcall(Firecast.getMesaDe, sheet);
	if ok then return mesa; end;
	return nil;
end;

local function chatOf(sheet)
	local mesa = roomOf(sheet);
	if mesa ~= nil then return mesa.chat; end;
	return nil;
end;

local function charName(sheet)
	local n = trim(sheet.nome);
	if n == "" then n = "Personagem"; end;
	return n;
end;
FFD.charName = charName;

-- parâmetros de envio (falar como o personagem / rolagem só para o mestre)
local function sendParams(sheet)
	local params = nil;

	if B(sheet.opcComoPersonagem) then
		params = params or {};
		params.impersonation = {mode = "character", name = charName(sheet)};
		local av = S(sheet.avatar);
		if av ~= "" then params.impersonation.avatar = av; end;
	end;

	if B(sheet.opcSecreta) then
		local mesa = roomOf(sheet);

		if mesa ~= nil then
			local ids = {};
			pcall(function()
				ids[#ids + 1] = mesa.meuJogador.id;
				for _, j in ipairs(mesa.jogadores or {}) do
					if j.isMestre and j.id ~= mesa.meuJogador.id then ids[#ids + 1] = j.id; end;
				end;
			end);

			params = params or {};
			params.visibility = {mode = "recipients", recipients = ids};
		end;
	end;

	return params;
end;

-- Envia texto ao chat (ou mostra localmente se a ficha estiver fora de uma mesa)
function FFD.say(sheet, text)
	local chat = chatOf(sheet);

	if chat == nil then
		showMessage(text);
		return;
	end;

	local params = sendParams(sheet);

	if params ~= nil and chat.asyncSendStd ~= nil then
		local ok = pcall(function() chat:asyncSendStd(text, params); end);
		if ok then return; end;
	end;

	chat:enviarMensagem(text);
end;

-- d20 natural de uma rolagem já feita (primeiro grupo de d20)
local function naturalD20(roll)
	if roll == nil or roll.ops == nil then return nil; end;

	for _, op in ipairs(roll.ops) do
		if op.tipo == "dado" and tonumber(op.face) == 20 and op.resultados ~= nil then
			return tonumber(op.resultados[1]);
		end;
	end;

	return nil;
end;
FFD.naturalD20 = naturalD20;

-- Rola e chama cb(total, rolagem). Funciona fora da mesa (rolagem local).
function FFD.roll(sheet, expr, msg, cb)
	expr = S(expr);
	local chat = chatOf(sheet);

	if chat == nil then
		local r = Firecast.interpretarRolagem(expr);
		r:rolarLocalmente();
		showMessage((msg or "") .. "\n" .. expr .. " = " .. tostring(r.resultado));
		if cb then cb(r.resultado, r); end;
		return;
	end;

	local params = sendParams(sheet);

	if params ~= nil and chat.asyncRoll ~= nil then
		local ok = pcall(function()
			chat:asyncRoll(expr, msg, params):thenDo(function(total, roll)
				if type(total) == "table" and roll == nil then
					roll = total;
					total = roll.resultado;
				end;
				if cb then cb(N(total), roll); end;
			end);
		end);

		if ok then return; end;
	end;

	chat:rolarDados(expr, msg, function(roll)
		if cb then cb(N(roll and roll.resultado), roll); end;
	end);
end;

local function withMod(dice, mod)
	mod = N(mod);
	if mod > 0 then return dice .. "+" .. mod; end;
	if mod < 0 then return dice .. mod; end;
	return dice;
end;
FFD.withMod = withMod;

-- executa funções em sequência: cada passo recebe "next"
local function seq(steps)
	local i = 0;
	local function nxt()
		i = i + 1;
		local s = steps[i];
		if s ~= nil then s(nxt); end;
	end;
	nxt();
end;

-- " de fogo", " não-elemental" ou "" (físico)
local function elText(id)
	local el = FFD.ELEM[S(id)];
	if el == nil or el.id == "fisico" then return ""; end;
	if el.id == "nao" then return " não-elemental"; end;
	return " de " .. el.nome:lower();
end;
FFD.elText = elText;

local function tag(text)
	return "[§B]" .. text .. "[§B]";
end;

-- ===================================================================
-- Testes simples
-- ===================================================================

function FFD.rollAttr(sheet, a)
	FFD.recalcNow(sheet);
	local mod = N(sheet["c_" .. a .. "Mod"]);
	FFD.roll(sheet, withMod("1d20", mod + N(sheet.testeSituacional)),
		"Teste de " .. FFD.ATTR_NAME[a] .. " — " .. charName(sheet));
end;

function FFD.rollSave(sheet, key)
	FFD.recalcNow(sheet);
	local names = {fort = "Fortitude", ref = "Reflexos", von = "Vontade"};
	local extra = trim(sheet[key .. "Cond"]);
	FFD.roll(sheet, withMod("1d20", N(sheet["c_" .. key]) + N(sheet.testeSituacional)),
		names[key] .. " — " .. charName(sheet) .. (extra ~= "" and ("  (" .. extra .. ")") or ""));
end;

function FFD.rollInit(sheet)
	FFD.recalcNow(sheet);
	FFD.roll(sheet, withMod("1d20", N(sheet.c_ini)), "Iniciativa — " .. charName(sheet), function(total)
		put(sheet, "iniRolada", total);
	end);
end;

function FFD.rollCMB(sheet)
	FFD.recalcNow(sheet);
	FFD.roll(sheet, withMod("1d20", N(sheet.c_bmc) + N(sheet.atqSituacional)), "Manobra de combate (BMC) — " .. charName(sheet));
end;

function FFD.rollSkill(sheet, p)
	if p == nil then return; end;
	FFD.recalcNow(sheet);
	local nome = trim(p.nome);
	if nome == "" then nome = "Perícia"; end;

	if S(p.c_bloqueada) == "1" then
		FFD.say(sheet, charName(sheet) .. " não pode usar " .. nome .. " sem treino.");
		return;
	end;

	FFD.roll(sheet, withMod("1d20", N(p.c_total) + N(sheet.testeSituacional)), nome .. " — " .. charName(sheet));
end;

function FFD.rollConcentration(sheet, idx)
	FFD.recalcNow(sheet);
	local casters = {};

	for _, j in ipairs(children(sheet, "jobs")) do
		if S(j.conj) ~= "" and S(j.conj) ~= "nenhum" and N(j.c_nivel) > 0 then casters[#casters + 1] = j; end;
	end;

	local j = casters[idx or 1];
	if j == nil then return; end;
	local a = S(j.atrConj); if a == "" then a = "INT"; end;
	FFD.roll(sheet, withMod("1d20", N(j.c_nivel) + N(sheet["c_" .. a .. "Mod"]) + N(sheet.concOutros)),
		"Concentração (" .. trim(j.nome) .. ") — " .. charName(sheet));
end;

-- ===================================================================
-- Ataques
-- ===================================================================

-- multiplica uma fórmula de dados para o crítico: "1d8" x3 -> "3d8"
local function multiplyDice(dice, mult)
	dice = trim(dice);
	if dice == "" then return ""; end;
	local out, ok = {}, true;

	for sign, term in dice:gmatch("([%+%-]?)%s*([^%+%-]+)") do
		term = trim(term);
		local q, f = term:match("^(%d*)[dD](%d+)$");

		if q ~= nil then
			out[#out + 1] = sign .. (N(q, 1) * mult) .. "d" .. f;
		elseif tonumber(term) ~= nil then
			out[#out + 1] = sign .. (N(term) * mult);
		else
			ok = false;
		end;
	end;

	if not ok then
		local t = {};
		for i = 1, mult do t[i] = "(" .. dice .. ")"; end;
		return table.concat(t, "+");
	end;

	local s = table.concat(out, "+"):gsub("%+%+", "+"):gsub("%+%-", "-");
	if s:sub(1, 1) == "+" then s = s:sub(2); end;
	return s;
end;
FFD.multiplyDice = multiplyDice;

local function damageExpr(a, mult)
	mult = mult or 1;
	local dice = trim(a.danoDados);
	local bonus = N(a.c_danoBonus) * mult;
	local expr = dice ~= "" and multiplyDice(dice, mult) or "0";
	expr = withMod(expr, bonus);
	-- dados extras, precisão e energia não multiplicam no crítico
	for _, k in ipairs({"danoExtra", "precisao", "energia"}) do
		local extra = trim(a[k]);
		if extra ~= "" then expr = expr .. "+" .. extra; end;
	end;
	if mult > 1 then
		local cx = trim(a.critExtra);
		if cx ~= "" then expr = expr .. "+" .. cx; end;
	end;
	return expr;
end;
FFD.damageExpr = damageExpr;

-- who: nome de quem ataca (personagem ou companheiro)
local function attackWith(sheet, a, full, who)
	local nome = trim(a.nome);
	if nome == "" then nome = "Ataque"; end;
	local bonuses = {};

	for v in S(a.c_atqLista):gmatch("[^,]+") do bonuses[#bonuses + 1] = N(v); end;
	if #bonuses == 0 then bonuses[1] = N(a.c_atq); end;
	local tipo = S(a.tipo);
	local ranged = (tipo == "dist" or tipo == "toqueDist");
	if not full then
		-- ataque simples: Tiro Rápido e ataques extras (ex.: Rajada) só existem no ataque total
		local b1 = bonuses[1];
		if B(a.tiroRapido) and ranged then b1 = b1 + 2; end;
		if N(a.atqExtraQtd) > 0 then b1 = b1 + math.abs(N(a.atqExtraPen)); end;
		bonuses = {b1};
	end;

	local ac = tonumber(sheet.caAlvo);
	local critMin = N(a.critMin, 20);
	local mult = N(a.critMult, 2);
	local conf = N(a.critConf);
	local elTxt = elText(a.elemento);
	local usesAmmo = ranged and a.municao ~= nil and S(a.municao) ~= "";
	local manyshot = B(a.tiroMultiplo) and ranged and full;
	local steps = {};

	for i, bonus in ipairs(bonuses) do
		steps[#steps + 1] = function(nxt)
			-- Tiro Múltiplo: o primeiro ataque dispara duas flechas
			local arrows = (manyshot and i == 1) and 2 or 1;

			if usesAmmo then
				local am = N(a.municao);
				if am < arrows then
					FFD.say(sheet, who .. ": sem munição para " .. nome .. ".");
					return;
				end;
				a.municao = am - arrows;
			end;

			local label = nome .. (#bonuses > 1 and (" #" .. i) or "") .. " — " .. who;
			if ac ~= nil then label = label .. " (CA " .. ac .. ")"; end;

			FFD.roll(sheet, withMod("1d20", bonus), label, function(total, roll)
				local nat = naturalD20(roll) or 0;
				local hit = nil;
				if ac ~= nil then hit = (nat == 20) or (nat ~= 1 and total >= ac); end;
				if nat == 1 then hit = false; end;
				local threat = nat >= critMin and hit ~= false;

				if hit == false then
					FFD.say(sheet, "↳ errou" .. (nat == 1 and " (1 natural)" or "") .. ".");
					nxt();
					return;
				end;

				-- segunda flecha do Tiro Múltiplo: dano normal, nunca crítico
				local function extraArrow(done)
					if arrows < 2 then done(); return; end;
					FFD.roll(sheet, damageExpr(a, 1), "Dano da 2ª flecha (Tiro Múltiplo)" .. elTxt, function() done(); end);
				end;

				if not threat then
					FFD.roll(sheet, damageExpr(a, 1), "Dano" .. elTxt .. (hit == nil and " (se acertar)" or ""), function()
						extraArrow(nxt);
					end);
					return;
				end;

				-- ameaça: confirma antes de rolar o dano
				FFD.roll(sheet, withMod("1d20", bonus + conf), "Confirmação de crítico (ameaça " .. nat .. ")", function(ct, croll)
					local cnat = naturalD20(croll) or 0;
					local confirmed = nil;
					if ac ~= nil then confirmed = (cnat == 20) or (cnat ~= 1 and ct >= ac); end;

					if confirmed == false then
						FFD.say(sheet, "↳ crítico não confirmado.");
						FFD.roll(sheet, damageExpr(a, 1), "Dano" .. elTxt, function() extraArrow(nxt); end);
						return;
					end;

					if confirmed == true then
						FFD.roll(sheet, damageExpr(a, mult), "Dano CRÍTICO ×" .. mult .. elTxt, function() extraArrow(nxt); end);
						return;
					end;

					-- sem CA do alvo: o mestre decide qual vale
					FFD.roll(sheet, damageExpr(a, 1), "Dano normal" .. elTxt .. " (se não confirmar)", function()
						FFD.roll(sheet, damageExpr(a, mult), "Dano CRÍTICO ×" .. mult .. elTxt .. " (se confirmar)", function()
							extraArrow(nxt);
						end);
					end);
				end);
			end);
		end;
	end;

	seq(steps);
end;

function FFD.attack(sheet, a, full)
	if a == nil then return; end;
	FFD.recalcNow(sheet);
	attackWith(sheet, a, full, charName(sheet));
end;

-- ===================================================================
-- Magias
-- ===================================================================

local function primaryAttackBonus(sheet, ranged)
	local bab = N(sheet.c_bba);
	local size = FFD.sizeOf(sheet);
	local mod = ranged and N(sheet.c_DESMod) or N(sheet.c_FORMod);
	return bab + mod + size.atk;
end;

function FFD.castSpell(sheet, m)
	if m == nil then return; end;
	FFD.recalcNow(sheet);

	local nome = trim(m.nome);
	if nome == "" then nome = "Magia"; end;

	if S(sheet.c_silencio) == "1" then
		showMessage(charName(sheet) .. " está silenciado e não pode conjurar.");
		return;
	end;

	local cost = N(m.c_custo);
	local mp = N(sheet.mpAtual);

	local function go()
		sheet.mpAtual = mp - cost;
		local asf = N(sheet.c_falha);
		local lvl = N(m.nivel);
		local parts = {tag(charName(sheet)) .. " conjura " .. tag(nome)};
		local info = {};
		info[#info + 1] = (lvl == 0 and "truque" or (lvl .. "º nível")) .. ", " .. cost .. " MP";
		local save = trim(m.resistencia);
		if save ~= "" and save:lower() ~= "nenhuma" then info[#info + 1] = save .. " CD " .. N(m.c_cd); end;
		if B(m.rm) then info[#info + 1] = "RM sim"; end;
		local el = FFD.ELEM[S(m.elemento)];
		if el ~= nil and el.id ~= "fisico" then info[#info + 1] = el.nome; end;
		local rng = trim(m.alcance);
		if rng ~= "" then info[#info + 1] = rng; end;
		parts[#parts + 1] = "(" .. table.concat(info, " · ") .. ")";
		local efeito = trim(m.efeito);
		if efeito ~= "" then parts[#parts + 1] = "— " .. efeito; end;

		local steps = {};

		if asf > 0 then
			steps[#steps + 1] = function(nxt)
				FFD.roll(sheet, "1d100", "Falha de magia por armadura (" .. asf .. "%)", function(total)
					if total <= asf then
						FFD.say(sheet, "↳ " .. nome .. " falhou por causa da armadura (" .. total .. " ≤ " .. asf .. "). O MP foi gasto.");
						return;
					end;
					nxt();
				end);
			end;
		end;

		steps[#steps + 1] = function(nxt)
			FFD.say(sheet, table.concat(parts, " "));
			nxt();
		end;

		local atk = S(m.ataque);

		if atk == "toque" or atk == "toqueDist" or atk == "raio" then
			steps[#steps + 1] = function(nxt)
				local bonus = primaryAttackBonus(sheet, atk ~= "toque") + N(m.atqOutros) + N(sheet.atqSituacional);
				FFD.roll(sheet, withMod("1d20", bonus), "Ataque de toque" .. (atk == "toque" and "" or " à distância") .. " — " .. nome,
					function() nxt(); end);
			end;
		end;

		local dano = trim(m.dano);

		if dano ~= "" then
			steps[#steps + 1] = function(nxt)
				FFD.roll(sheet, dano, (S(m.danoTipo) == "cura" and "Cura" or "Dano") ..
					elText(m.elemento) .. " — " .. nome, function() nxt(); end);
			end;
		end;

		seq(steps);
	end;

	if cost > mp then
		Dialogs.confirmYesNo(string.format("MP insuficiente para %s (%d de %d). Conjurar mesmo assim?", nome, mp, cost),
			function(yes) if yes then go(); end; end);
		return;
	end;

	if S(m.c_acima) == "1" then
		Dialogs.confirmYesNo(nome .. " está acima do nível de magia que o job conjura. Conjurar mesmo assim?",
			function(yes) if yes then go(); end; end);
		return;
	end;

	go();
end;

-- ===================================================================
-- Limit Break
-- ===================================================================

function FFD.useLimit(sheet, l)
	FFD.recalcNow(sheet);
	local nome = l and trim(l.nome) or "Limit Break";
	if nome == "" then nome = "Limit Break"; end;
	local state = S(sheet.c_lbState);

	local function go()
		sheet.lbUsados = N(sheet.lbUsados) + 1;
		local txt = "⚡ " .. tag(charName(sheet)) .. " usa o Limit Break " .. tag(nome);
		local extra = {};
		if l ~= nil then
			local acao = trim(l.acao); if acao ~= "" then extra[#extra + 1] = acao; end;
			local dur = trim(l.duracao); if dur ~= "" then extra[#extra + 1] = dur; end;
		end;
		if #extra > 0 then txt = txt .. " (" .. table.concat(extra, " · ") .. ")"; end;
		local ef = l and trim(l.efeito) or "";
		if ef ~= "" then txt = txt .. " — " .. ef; end;
		FFD.say(sheet, txt);

		local f = l and trim(l.formula) or "";
		if f ~= "" then FFD.roll(sheet, f, nome); end;
	end;

	if state == "bloqueado" then
		showMessage(charName(sheet) .. " está Amaldiçoado (Cursed) e não pode usar Limit Breaks.");
	elseif state == "esgotado" then
		showMessage("Sem usos de Limit Break restantes hoje.");
	elseif state ~= "pronto" then
		Dialogs.confirmYesNo(string.format("O Limit Break exige PV ≤ %d (agora %d). Usar mesmo assim?",
			N(sheet.c_lbLimiar), N(sheet.pvAtual)), function(yes) if yes then go(); end; end);
	else
		go();
	end;
end;

-- Recuperar (Recuperate): gasta 1 uso de Limit Break, cura o maior entre Con e 1/4 do PV máx.
function FFD.recuperate(sheet)
	FFD.recalcNow(sheet);

	if N(sheet.c_lbRest) <= 0 then
		showMessage("Sem usos de Limit Break para Recuperar.");
		return;
	end;

	if S(sheet.c_lbState) == "bloqueado" then
		showMessage("Amaldiçoado (Cursed): não pode gastar usos de Limit Break.");
		return;
	end;

	local con = FFD.N(sheet.c_CON, 10);
	local amount = max(con, floor(N(sheet.c_pvMax) / 4));
	sheet.lbUsados = N(sheet.lbUsados) + 1;
	local before = N(sheet.pvAtual);
	local after = min(N(sheet.c_pvMax), before + amount);
	sheet.pvAtual = after;
	FFD.say(sheet, "✚ " .. tag(charName(sheet)) .. " usa Recuperar: +" .. (after - before) .. " PV (" .. after .. "/" .. N(sheet.c_pvMax) .. ").");
end;

-- ===================================================================
-- PV: dano com afinidade elemental, cura, PV temporário
-- ===================================================================

-- Calcula o dano final contra a própria ficha. Retorna valor (negativo = cura por absorção) e explicação.
function FFD.affinityDamage(sheet, amount, element)
	amount = max(0, floor(N(amount)));
	local el = FFD.ELEM[S(element)];
	if el == nil or el.id == "fisico" or el.id == "nao" then return amount, ""; end;

	local aff = S(sheet["af_" .. el.id]);
	local res = N(sheet["afr_" .. el.id]);

	if aff == "imune" then return 0, "imune a " .. el.nome:lower(); end;
	if aff == "absorve" then return -amount, "absorve " .. el.nome:lower(); end;

	local notes = {};
	local d = amount;

	if res > 0 then
		d = max(0, d - res);
		notes[#notes + 1] = "resistência " .. res;
	end;

	if aff == "forte" and d > 0 then
		d = max(1, floor(d / 2));
		notes[#notes + 1] = "forte (½)";
	elseif aff == "fraco" then
		d = floor(d * 1.5);
		notes[#notes + 1] = "fraqueza (×1,5)";
	end;

	return d, table.concat(notes, ", ");
end;

function FFD.applyDamage(sheet, amount, element, nonlethal)
	FFD.recalcNow(sheet);
	local d, why = FFD.affinityDamage(sheet, amount, element);
	local elTxt = elText(element);
	local pvMax = N(sheet.c_pvMax);

	if d < 0 then
		local before = N(sheet.pvAtual);
		sheet.pvAtual = min(pvMax, before - d);
		FFD.say(sheet, string.format("%s absorve %d%s: +%d PV (%d/%d).", charName(sheet), -d, elTxt,
			N(sheet.pvAtual) - before, N(sheet.pvAtual), pvMax));
		return;
	end;

	if nonlethal then
		sheet.pvNaoLetal = N(sheet.pvNaoLetal) + d;
		FFD.say(sheet, string.format("%s sofre %d de dano não letal%s%s.", charName(sheet), d, elTxt,
			why ~= "" and (" (" .. why .. ")") or ""));
		return;
	end;

	local temp = N(sheet.pvTemp);
	local fromTemp = min(temp, d);
	if fromTemp > 0 then sheet.pvTemp = temp - fromTemp; end;
	local rest = d - fromTemp;
	sheet.pvAtual = N(sheet.pvAtual) - rest;
	local now = N(sheet.pvAtual);
	local tail = "";
	if now <= 0 then
		tail = now == 0 and " — INCAPACITADO" or (now <= -FFD.N(sheet.c_CON, 10) and " — MORTO" or " — MORRENDO");
	end;

	FFD.say(sheet, string.format("%s sofre %d de dano%s%s%s. PV %d/%d%s", charName(sheet), d, elTxt,
		why ~= "" and (" (" .. why .. ")") or "", fromTemp > 0 and (", " .. fromTemp .. " no PV temporário") or "",
		now, pvMax, tail));
	FFD.recalcNow(sheet);

	if S(sheet.c_lbState) == "pronto" and B(sheet.opcAvisoLB) then
		FFD.say(sheet, "⚡ " .. charName(sheet) .. " pode usar Limit Break!");
	end;
end;

function FFD.heal(sheet, amount)
	amount = max(0, floor(N(amount)));
	FFD.recalcNow(sheet);
	local pvMax = N(sheet.c_pvMax);
	local before = N(sheet.pvAtual);
	sheet.pvAtual = min(pvMax, before + amount);
	-- cura também remove dano não letal na mesma quantidade
	if N(sheet.pvNaoLetal) > 0 then sheet.pvNaoLetal = max(0, N(sheet.pvNaoLetal) - amount); end;
	FFD.say(sheet, string.format("%s recupera %d PV (%d/%d).", charName(sheet), N(sheet.pvAtual) - before, N(sheet.pvAtual), pvMax));
end;

function FFD.setTempHP(sheet, amount)
	amount = max(0, floor(N(amount)));
	-- PV temporários não acumulam: fica o maior
	if amount > N(sheet.pvTemp) then sheet.pvTemp = amount; end;
end;

function FFD.spendMP(sheet, amount)
	sheet.mpAtual = N(sheet.mpAtual) - N(amount);
end;

function FFD.gainMP(sheet, amount)
	FFD.recalcNow(sheet);
	sheet.mpAtual = min(N(sheet.c_mpMax), N(sheet.mpAtual) + N(amount));
end;

-- ===================================================================
-- Dados de vida rolados
-- ===================================================================

-- rola 1 DV do job e anota em "pvRolagens" (a ficha soma tudo)
function FFD.rollHitDie(sheet, job)
	if job == nil then return; end;
	local hd = N(job.dv, 8);
	local nome = trim(job.nome); if nome == "" then nome = "Job"; end;

	FFD.roll(sheet, "1d" .. hd, "Dado de vida (" .. nome .. ") — " .. charName(sheet), function(total)
		local cur = trim(job.pvRolagens);
		job.pvRolagens = cur == "" and tostring(total) or (cur .. ", " .. total);
	end);
end;

-- ===================================================================
-- Descanso
-- ===================================================================

function FFD.rest(sheet, fullDay)
	FFD.recalcNow(sheet);
	local mult = fullDay and 2 or 1;
	local mpGain = 0;

	for _, j in ipairs(children(sheet, "jobs")) do
		if S(j.conj) ~= "" and S(j.conj) ~= "nenhum" and N(j.c_nivel) > 0 then
			local a = S(j.atrConj); if a == "" then a = "INT"; end;
			mpGain = mpGain + max(0, N(j.c_nivel) + N(sheet["c_" .. a .. "Mod"]));
		end;
	end;

	mpGain = mpGain * mult;
	local hpGain = max(1, N(sheet.c_nivel)) * mult;
	local pvMax, mpMax = N(sheet.c_pvMax), N(sheet.c_mpMax);
	local pv0, mp0 = N(sheet.pvAtual), N(sheet.mpAtual);

	NDB.beginUpdate(sheet);
	sheet.pvAtual = min(pvMax, pv0 + hpGain);
	sheet.mpAtual = min(mpMax, mp0 + mpGain);
	sheet.pvNaoLetal = 0;
	sheet.lbUsados = 0;

	for lst in pairs(FFD.HAB_LISTS) do
		for _, h in ipairs(children(sheet, lst)) do
			if S(h.recarga) == "dia" or S(h.recarga) == "" then h.usados = 0; end;
		end;
	end;

	for _, it in ipairs(children(sheet, "itensMagicos")) do
		if S(it.recarga) == "dia" then it.cargasUsadas = 0; end;
	end;
	NDB.endUpdate(sheet);

	FFD.say(sheet, string.format("☾ %s descansa%s: +%d PV, +%d MP, Limit Breaks e usos diários renovados.",
		charName(sheet), fullDay and " um dia inteiro" or "",
		N(sheet.pvAtual) - pv0, N(sheet.mpAtual) - mp0));
end;

-- ===================================================================
-- Habilidades e itens
-- ===================================================================

function FFD.useAbility(sheet, h)
	if h == nil then return; end;
	local nome = trim(h.nome);
	if nome == "" then nome = "Habilidade"; end;
	local um = N(h.usosMax);

	if um > 0 then
		local used = N(h.usados);
		if used >= um then
			showMessage("Sem usos restantes de " .. nome .. ".");
			return;
		end;
		h.usados = used + 1;
	end;

	local txt = tag(charName(sheet)) .. " usa " .. tag(nome);
	local acao = trim(h.acao);
	if acao ~= "" then txt = txt .. " (" .. acao .. ")"; end;
	local resumo = trim(h.resumo);
	if resumo ~= "" then txt = txt .. " — " .. resumo; end;
	FFD.say(sheet, txt);

	local f = trim(h.formula);
	if f ~= "" then FFD.roll(sheet, f, nome); end;
end;

function FFD.useItem(sheet, it)
	if it == nil then return; end;
	local nome = trim(it.nome);
	if nome == "" then nome = "Item"; end;
	local q = N(it.qtd, 1);

	if q <= 0 then
		showMessage("Não há " .. nome .. " no inventário.");
		return;
	end;

	it.qtd = q - 1;
	local f = trim(it.efeito);
	local alvo = S(it.efeitoAlvo);

	if f == "" then
		FFD.say(sheet, tag(charName(sheet)) .. " usa " .. tag(nome) .. ". Restam " .. (q - 1) .. ".");
		return;
	end;

	FFD.roll(sheet, f, charName(sheet) .. " usa " .. nome, function(total)
		if alvo == "pv" then FFD.heal(sheet, total);
		elseif alvo == "mp" then
			FFD.gainMP(sheet, total);
			FFD.say(sheet, string.format("%s recupera MP (%d/%d).", charName(sheet), N(sheet.mpAtual), N(sheet.c_mpMax)));
		end;
	end);
end;

-- ===================================================================
-- Perícias padrão do FFd20 (PF1e + Drive, Navigate, Pilot, Repair,
-- Conhecimento (Tecnologia))
-- ===================================================================

FFD.DEFAULT_SKILLS = {
	{"Acrobacia", "DES", acp = true, en = "Acrobatics"},
	{"Arte da Fuga", "DES", acp = true, en = "Escape Artist"},
	{"Atuação ( )", "CAR", en = "Perform"},
	{"Avaliação", "INT", en = "Appraise"},
	{"Blefar", "CAR", en = "Bluff"},
	{"Cavalgar", "DES", acp = true, en = "Ride"},
	{"Conhecimento (Arcano)", "INT", tr = true, en = "Knowledge (Arcana)"},
	{"Conhecimento (Engenharia)", "INT", tr = true, en = "Knowledge (Engineering)"},
	{"Conhecimento (Geografia)", "INT", tr = true, en = "Knowledge (Geography)"},
	{"Conhecimento (História)", "INT", tr = true, en = "Knowledge (History)"},
	{"Conhecimento (Local)", "INT", tr = true, en = "Knowledge (Local)"},
	{"Conhecimento (Masmorras)", "INT", tr = true, en = "Knowledge (Dungeoneering)"},
	{"Conhecimento (Natureza)", "INT", tr = true, en = "Knowledge (Nature)"},
	{"Conhecimento (Nobreza)", "INT", tr = true, en = "Knowledge (Nobility)"},
	{"Conhecimento (Planos)", "INT", tr = true, en = "Knowledge (Planes)"},
	{"Conhecimento (Religião)", "INT", tr = true, en = "Knowledge (Religion)"},
	{"Conhecimento (Tecnologia)", "INT", tr = true, en = "Knowledge (Technology)"},
	{"Consertar", "INT", en = "Repair"},
	{"Cura", "SAB", en = "Heal"},
	{"Diplomacia", "CAR", en = "Diplomacy"},
	{"Disfarce", "CAR", en = "Disguise"},
	{"Dirigir", "DES", acp = true, en = "Drive"},
	{"Adestrar Animais", "CAR", tr = true, en = "Handle Animal"},
	{"Escalar", "FOR", acp = true, en = "Climb"},
	{"Furtividade", "DES", acp = true, tam = "furt", en = "Stealth"},
	{"Identificar Magia", "INT", tr = true, en = "Spellcraft"},
	{"Intimidação", "CAR", en = "Intimidate"},
	{"Linguística", "INT", tr = true, en = "Linguistics"},
	{"Natação", "FOR", acp = true, en = "Swim"},
	{"Navegar", "INT", en = "Navigate"},
	{"Ofício ( )", "INT", en = "Craft"},
	{"Operar Mecanismo", "DES", acp = true, tr = true, en = "Disable Device"},
	{"Percepção", "SAB", en = "Perception"},
	{"Pilotar", "DES", acp = true, en = "Pilot"},
	{"Prestidigitação", "DES", acp = true, tr = true, en = "Sleight of Hand"},
	{"Profissão ( )", "SAB", tr = true, en = "Profession"},
	{"Sentir Motivação", "SAB", en = "Sense Motive"},
	{"Sobrevivência", "SAB", en = "Survival"},
	{"Usar Instrumento Mágico", "CAR", tr = true, en = "Use Magic Device"},
	{"Voo", "DES", acp = true, tam = "voo", en = "Fly"},
};

-- adiciona as perícias padrão que ainda não existem (pelo nome)
function FFD.seedSkills(sheet, force)
	if sheet == nil then return 0; end;
	if not force and B(sheet.periciasIniciadas) then return 0; end;

	local list = listNode(sheet, "pericias");
	if list == nil then return 0; end;
	local have = {};

	for _, p in ipairs(children(sheet, "pericias")) do
		have[trim(p.nome):lower()] = true;
	end;

	local added = 0;
	NDB.beginUpdate(sheet);

	for _, sk in ipairs(FFD.DEFAULT_SKILLS) do
		if not have[sk[1]:lower()] then
			local p = NDB.createChildNode(list, "item");

			if p ~= nil then
				p.nome = sk[1];
				p.atr = sk[2];
				p.acp = sk.acp == true;
				p.treinada = sk.tr == true;
				p.tam = sk.tam;
				p.en = sk.en;
				added = added + 1;
			end;
		end;
	end;

	sheet.periciasIniciadas = true;
	NDB.endUpdate(sheet);
	return added;
end;

-- ===================================================================
-- Itens mágicos (wondrous items e afins)
-- ===================================================================

function FFD.seedMagicSlots(sheet)
	if sheet == nil or B(sheet.itensMagicosIniciados) then return; end;
	local list = listNode(sheet, "itensMagicos");
	if list == nil then return; end;
	NDB.beginUpdate(sheet);
	sheet.itensMagicosIniciados = true;

	for _, sl in ipairs(FFD.MAGIC_SLOTS) do
		if sl.id ~= "" then
			local it = NDB.createChildNode(list, "item");
			if it ~= nil then it.slot = sl.id; end;
		end;
	end;

	NDB.endUpdate(sheet);
end;

function FFD.useMagicItem(sheet, it)
	if it == nil then return; end;
	local nome = trim(it.nome);
	if nome == "" then nome = "Item mágico"; end;
	local cm = N(it.cargasMax);

	if cm > 0 then
		local used = N(it.cargasUsadas);
		if used >= cm then
			showMessage("Sem cargas restantes em " .. nome .. ".");
			return;
		end;
		it.cargasUsadas = used + 1;
	end;

	local txt = tag(charName(sheet)) .. " ativa " .. tag(nome);
	if cm > 0 then txt = txt .. string.format(" (%d/%d cargas)", cm - N(it.cargasUsadas), cm); end;
	local ef = trim(it.ativacao);
	if ef ~= "" then txt = txt .. " — " .. ef; end;
	FFD.say(sheet, txt);

	local f = trim(it.formula);
	if f ~= "" then FFD.roll(sheet, f, nome); end;
end;

-- ===================================================================
-- Companheiros (avatares, eidolons, animais, montarias)
-- ===================================================================

local function compName(c)
	local n = trim(c.nome);
	if n == "" then n = "Companheiro"; end;
	return n;
end;
FFD.compName = compName;

function FFD.compAttr(sheet, c, a)
	if c == nil then return; end;
	FFD.recalcCompanion(c);
	FFD.roll(sheet, withMod("1d20", N(c["c_" .. a .. "Mod"])), "Teste de " .. FFD.ATTR_NAME[a] .. " — " .. compName(c));
end;

function FFD.compSave(sheet, c, key)
	if c == nil then return; end;
	FFD.recalcCompanion(c);
	local names = {fort = "Fortitude", ref = "Reflexos", von = "Vontade"};
	FFD.roll(sheet, withMod("1d20", N(c["c_" .. key])), names[key] .. " — " .. compName(c));
end;

function FFD.compInit(sheet, c)
	if c == nil then return; end;
	FFD.recalcCompanion(c);
	FFD.roll(sheet, withMod("1d20", N(c.c_ini)), "Iniciativa — " .. compName(c));
end;

function FFD.compCMB(sheet, c)
	if c == nil then return; end;
	FFD.recalcCompanion(c);
	FFD.roll(sheet, withMod("1d20", N(c.c_bmc)), "Manobra de combate (BMC) — " .. compName(c));
end;

function FFD.compSkill(sheet, c, p)
	if c == nil or p == nil then return; end;
	FFD.recalcCompanion(c);
	local nome = trim(p.nome); if nome == "" then nome = "Perícia"; end;
	FFD.roll(sheet, withMod("1d20", N(p.c_total)), nome .. " — " .. compName(c));
end;

function FFD.compAttack(sheet, c, a, full)
	if c == nil or a == nil then return; end;
	FFD.recalcCompanion(c);
	attackWith(sheet, a, full, compName(c));
end;

function FFD.compDamage(sheet, c, amount, element)
	if c == nil then return; end;
	local d, why = FFD.affinityDamage(c, amount, element);
	local pvMax = N(c.pvMax);
	local before = N(c.pv);
	c.pv = min(pvMax, before - d);
	if d < 0 then
		FFD.say(sheet, string.format("%s absorve %d%s: PV %d/%d.", compName(c), -d, elText(element), N(c.pv), pvMax));
	else
		FFD.say(sheet, string.format("%s sofre %d de dano%s%s. PV %d/%d%s", compName(c), d, elText(element),
			why ~= "" and (" (" .. why .. ")") or "", N(c.pv), pvMax, N(c.pv) <= 0 and " — CAIU" or ""));
	end;
	FFD.recalcCompanion(c);
end;

function FFD.compHeal(sheet, c, amount)
	if c == nil then return; end;
	local pvMax = N(c.pvMax);
	local before = N(c.pv);
	c.pv = min(pvMax, before + max(0, floor(N(amount))));
	FFD.say(sheet, string.format("%s recupera %d PV (%d/%d).", compName(c), N(c.pv) - before, N(c.pv), pvMax));
	FFD.recalcCompanion(c);
end;

-- ===================================================================
-- Ficha nova e migração de versões antigas
-- ===================================================================

-- tipo antigo (lista única "habilidades") -> lista nova e tipo
local MIGRATE = {
	talento = {"feats", "geral"}, combate = {"feats", "combate"}, meta = {"feats", "meta"},
	classe = {"habClasse", "classe"}, jobtal = {"habClasse", "jobtal"}, comando = {"habClasse", "comando"},
	racial = {"racas", "racial"}, traco = {"racas", "traco"},
};

function FFD.migrate(sheet)
	if sheet == nil then return; end;
	local old = children(sheet, "habilidades");

	if #old > 0 then
		NDB.beginUpdate(sheet);

		for _, h in ipairs(old) do
			local m = MIGRATE[S(h.tipo)] or {"habClasse", "outro"};
			local n = NDB.createChildNode(listNode(sheet, m[1]), "item");

			if n ~= nil then
				NDB.copy(n, h);
				n.tipo = m[2];
				if m[1] == "feats" then n.fonte = B(h.bonus) and "outro" or "nivel"; end;
				NDB.deleteNode(h);
			end;
		end;

		NDB.endUpdate(sheet);
	end;

	-- efeitos antigos não são mais usados (os buffs ficam na aba Personagem)
	for _, e in ipairs(children(sheet, "efeitos")) do NDB.deleteNode(e); end;
	FFD.seedMagicSlots(sheet);
end;

-- valores iniciais de uma ficha nova
function FFD.initSheet(sheet)
	if sheet == nil then return; end;

	if not B(sheet.iniciada) then
		NDB.beginUpdate(sheet);
		sheet.iniciada = true;
		if sheet.tamanho == nil then sheet.tamanho = "medio"; end;
		if sheet.xpTrilha == nil then sheet.xpTrilha = "media"; end;
		if sheet.deslocBase == nil then sheet.deslocBase = 30; end;
		if sheet.lbLimiar == nil then sheet.lbLimiar = 50; end;
		if sheet.opcPV == nil then sheet.opcPV = "pfs"; end;
		for _, a in ipairs(FFD.ATTRS) do
			if sheet[a .. "base"] == nil then sheet[a .. "base"] = 10; end;
		end;
		NDB.endUpdate(sheet);
		if sheet.th_preset == nil and FFD.loadPreset ~= nil then
			FFD.loadPreset(sheet, "cristal");
			sheet.th_escolha = "cristal";
		end;
	end;

	FFD.seedSkills(sheet);
	FFD.migrate(sheet);
end;
