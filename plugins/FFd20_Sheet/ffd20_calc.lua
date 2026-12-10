--[[
  Ficha FFd20 - recálculo de todos os campos "c_".
  Chamado (com debounce) pelo observador do formulário principal.
]]

require("ffd20.lua");

local FFD = FFD;
local N, B, S, put, children, sgn, trim = FFD.N, FFD.B, FFD.S, FFD.put, FFD.children, FFD.sgn, FFD.trim;
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min;

-- ===================================================================
-- Efeitos (buffs / status): soma com regras de acúmulo do PF1e
-- ===================================================================

local ARMORISH = {armadura = true, escudo = true, natural = true};
local CMD_TYPES = {["circunstância"] = true, ["deflexão"] = true, ["esquiva"] = true, ["intuição"] = true,
                   ["sorte"] = true, ["moral"] = true, ["sagrado"] = true, ["sem tipo"] = true};

local function collectBuffs(sheet)
	-- acc[alvo][tipo] = {pos = maior/soma, neg = soma}
	local acc = {};
	local flags = {extraAtq = false, semLimite = false, silencio = false, ativos = {}};

	for _, e in ipairs(children(sheet, "efeitos")) do
		if B(e.ativo) then
			local tipo = S(e.tipo);
			if tipo == "" then tipo = "sem tipo"; end;
			flags.ativos[#flags.ativos + 1] = trim(e.nome);
			if B(e.extraAtq) then flags.extraAtq = true; end;
			if B(e.semLimite) then flags.semLimite = true; end;
			if B(e.silencio) then flags.silencio = true; end;

			for _, t in ipairs(FFD.BUFF_TARGETS) do
				local v = N(e[t.id]);

				if v ~= 0 then
					acc[t.id] = acc[t.id] or {};
					local slot = acc[t.id][tipo] or {pos = 0, neg = 0};
					acc[t.id][tipo] = slot;

					if v < 0 then
						slot.neg = slot.neg + v;
					elseif FFD.STACKS[tipo] then
						slot.pos = slot.pos + v;
					else
						slot.pos = max(slot.pos, v);
					end;
				end;
			end;
		end;
	end;

	local function total(target, filter)
		local sum = 0;

		for tipo, slot in pairs(acc[target] or {}) do
			if filter == nil or filter(tipo, slot) then
				sum = sum + slot.pos + slot.neg;
			end;
		end;

		return sum;
	end;

	local Bf = {};

	for _, t in ipairs(FFD.BUFF_TARGETS) do
		Bf[t.id] = total(t.id);
	end;

	Bf.ca_toque = total("ca", function(tipo) return not ARMORISH[tipo]; end);
	-- surpreso: perde bônus positivos de esquiva
	Bf.ca_esquivaPos = 0;
	if acc.ca and acc.ca["esquiva"] then Bf.ca_esquivaPos = acc.ca["esquiva"].pos; end;
	Bf.ca_dmc = total("ca", function(tipo) return CMD_TYPES[tipo]; end);

	return Bf, flags;
end;

-- ===================================================================
-- Recálculo principal
-- ===================================================================

local function attrModOf(mods, a, undeadCon)
	if a == nil or a == "" or a == "nenhum" then return 0; end;
	return mods[a] or 0;
end;

local function speedTxt(ft)
	ft = N(ft);
	if ft <= 0 then return "—"; end;
	local m = string.format("%.1f", ft * 0.3):gsub("%.0$", ""):gsub("%.", ",");
	return string.format("%d ft · %d q · %s m", ft, floor(ft / 5), m);
end;

function FFD.recalc(sheet)
	if sheet == nil then return; end;

	local Bf, flags = collectBuffs(sheet);
	local size = FFD.sizeOf(sheet);

	-- ---------------- Atributos ----------------
	local mods, scores = {}, {};

	for _, a in ipairs(FFD.ATTRS) do
		local base = sheet[a .. "base"];
		local total;

		if base == nil or S(base) == "" then
			total = nil;
		else
			total = N(base) + N(sheet[a .. "racial"]) + N(sheet[a .. "aprim"]) + N(sheet[a .. "inerente"])
			        + N(sheet[a .. "outros"]) + N(sheet[a .. "temp"]) + N(Bf[a]) - N(sheet[a .. "pen"]);
		end;

		local score = total or 10;
		local mod = floor((score - 10) / 2);
		scores[a], mods[a] = score, mod;
		put(sheet, "c_" .. a, total ~= nil and total or "");
		put(sheet, "c_" .. a .. "Mod", mod);
		put(sheet, "c_" .. a .. "ModTxt", total ~= nil and sgn(mod) or "—");
	end;

	local undead = B(sheet.mortoVivo);
	local hpAttr = undead and "CAR" or "CON";

	-- ---------------- Jobs ----------------
	local jobs = children(sheet, "jobs");
	local charLevel, bab, fortB, refB, vonB, skillPts = 0, 0, 0, 0, 0, 0;
	local hpDice, mpTotal = 0, 0;
	local firstDone = false;
	local hpMode = S(sheet.opcPV);
	if hpMode == "" then hpMode = "pfs"; end;

	-- 1ª passada: nível de personagem e se há conjurador principal
	local primaryCaster = false;

	for _, j in ipairs(jobs) do
		if not B(j.subjob) then
			charLevel = charLevel + max(0, floor(N(j.nivel)));
			if S(j.conj) ~= "" and S(j.conj) ~= "nenhum" then primaryCaster = true; end;
		end;
	end;

	local subLevel = max(1, floor(charLevel / 2));
	local casters = {};
	local resumo, resumoSub = {}, {};

	for _, j in ipairs(jobs) do
		local isSub = B(j.subjob);
		local lvl = isSub and subLevel or max(0, floor(N(j.nivel)));
		put(j, "c_nivel", lvl);

		local nome = trim(j.nome);
		if nome == "" then nome = "Job"; end;

		if isSub then
			resumoSub[#resumoSub + 1] = nome .. " " .. lvl;
		elseif lvl > 0 then
			resumo[#resumo + 1] = nome .. " " .. lvl;
		end;

		-- BBA, TR, perícias e PV vêm só das classes "de verdade" (não do sub job)
		local jbab, jf, jr, jv, jhp = 0, 0, 0, 0, 0;

		if not isSub and lvl > 0 then
			local prog = S(j.bba);
			if prog == "total" then jbab = lvl;
			elseif prog == "metade" then jbab = floor(lvl / 2);
			else jbab = floor(lvl * 3 / 4); end;

			local function save(kind)
				if S(kind) == "boa" then return 2 + floor(lvl / 2); end;
				return floor(lvl / 3);
			end;

			jf, jr, jv = save(j.fort), save(j.ref), save(j.von);

			local hd = N(j.dv, 8);
			local avg = floor(hd / 2) + 1;

			if hpMode == "max" then
				jhp = hd * lvl;
			elseif hpMode == "rolado" then
				jhp = (firstDone and 0 or hd) + N(j.pvRolados);
			else
				if firstDone then jhp = avg * lvl; else jhp = hd + avg * (lvl - 1); end;
			end;

			firstDone = true;
			skillPts = skillPts + max(1, N(j.pts, 2) + (mods.INT or 0)) * lvl;
		end;

		bab, fortB, refB, vonB, hpDice = bab + jbab, fortB + jf, refB + jr, vonB + jv, hpDice + jhp;
		put(j, "c_bba", jbab);
		put(j, "c_tr", string.format("%s / %s / %s", sgn(jf), sgn(jr), sgn(jv)));
		put(j, "c_pv", jhp);

		-- Conjuração
		local kind = S(j.conj);
		local sl, bonus, jmp = 0, 0, 0;

		if kind ~= "" and kind ~= "nenhum" and lvl > 0 then
			local manual = tonumber(j.nvMagiaManual);
			sl = manual or FFD.maxSpellLevel(kind, lvl);
			local ca = S(j.atrConj);
			if ca == "" then ca = "INT"; end;
			bonus = FFD.bonusMP(scores[ca], sl);

			if isSub and primaryCaster then
				bonus = floor(bonus / 2);
			end;

			jmp = N(j.mpTabela) + bonus;
			mpTotal = mpTotal + jmp;

			local cmod = mods[ca] or 0;
			casters[#casters + 1] = {node = j, nome = nome, nc = lvl + N(Bf.nc), sl = sl, attr = ca, mod = cmod,
			                         cd = 10 + cmod + N(Bf.cd) + N(sheet.cdOutros), mp = jmp, cor = S(j.cor)};
			put(j, "c_info", string.format("NC %d · %s %s · CD %d + nível · Magia até %dº",
				lvl + N(Bf.nc), ca, sgn(cmod), 10 + cmod + N(Bf.cd) + N(sheet.cdOutros), sl));
		else
			put(j, "c_info", isSub and ("Sub job: nível " .. lvl .. " (metade do nível de personagem)") or "");
		end;

		put(j, "c_nvMagia", sl);
		put(j, "c_bonusMP", bonus);
		put(j, "c_mp", jmp);
	end;

	put(sheet, "c_nivel", charLevel);
	put(sheet, "c_nivelSub", subLevel);
	local jr = table.concat(resumo, " · ");
	if #resumoSub > 0 then jr = jr .. (jr ~= "" and "  ·  " or "") .. "sub " .. table.concat(resumoSub, ", "); end;
	if jr == "" then jr = "Sem job — adicione na aba Jobs"; end;
	put(sheet, "c_jobsResumo", jr);

	-- ---------------- PV / MP / Limit Break ----------------
	local lvlForCon = charLevel;
	local toughness = B(sheet.robusto) and max(3, charLevel) or 0;
	local pvMax = hpDice + (mods[hpAttr] or 0) * lvlForCon + N(sheet.fcbPV) + toughness + N(sheet.pvOutros);
	if charLevel == 0 then pvMax = N(sheet.pvOutros); end;
	put(sheet, "c_pvMax", pvMax);
	put(sheet, "c_pvDados", hpDice);
	put(sheet, "c_pvDetalhe", string.format("Dados %d · %s %s×%d · Favorecida %d · Robusto %d · Outros %d",
		hpDice, hpAttr, sgn(mods[hpAttr] or 0), lvlForCon, N(sheet.fcbPV), toughness, N(sheet.pvOutros)));

	if sheet.pvAtual == nil or S(sheet.pvAtual) == "" then
		put(sheet, "pvAtual", pvMax);
	end;

	local pvAtual = N(sheet.pvAtual);
	put(sheet, "c_pvTxt", string.format("%d / %d", pvAtual, pvMax));
	put(sheet, "c_pvBarra", max(0, min(pvAtual, pvMax)));
	put(sheet, "c_pvBarraMax", max(1, pvMax));

	local mpMax = mpTotal + N(sheet.mpExtra);
	put(sheet, "c_mpMax", mpMax);

	if sheet.mpAtual == nil or S(sheet.mpAtual) == "" then
		put(sheet, "mpAtual", mpMax);
	end;

	put(sheet, "c_mpTxt", string.format("%d / %d", N(sheet.mpAtual), mpMax));
	put(sheet, "c_mpBarra", max(0, min(N(sheet.mpAtual), mpMax)));
	put(sheet, "c_mpBarraMax", max(1, mpMax));
	put(sheet, "c_temMP", mpMax > 0 and "1" or "0");

	local lbMax = (charLevel >= 1) and (1 + floor((charLevel - 1) / 4)) or 0;
	lbMax = lbMax + N(sheet.lbExtra);
	local lbRest = max(0, lbMax - N(sheet.lbUsados));
	local pct = N(sheet.lbLimiar, 50);
	local limiar = floor(pvMax * pct / 100);
	put(sheet, "c_lbMax", lbMax);
	put(sheet, "c_lbRest", lbRest);
	put(sheet, "c_lbTxt", string.format("%d / %d", lbRest, lbMax));
	put(sheet, "c_lbLimiar", limiar);

	local lbState;
	if flags.semLimite then
		lbState = "bloqueado";
		put(sheet, "c_lbEstado", "AMALDIÇOADO");
	elseif lbRest <= 0 then
		lbState = "esgotado";
		put(sheet, "c_lbEstado", "SEM USOS");
	elseif pvMax > 0 and pvAtual <= limiar then
		lbState = "pronto";
		put(sheet, "c_lbEstado", "LIMIT PRONTO");
	else
		lbState = "espera";
		put(sheet, "c_lbEstado", string.format("PV ≤ %d", limiar));
	end;

	put(sheet, "c_lbState", lbState);

	-- ---------------- Proteção, carga e CA ----------------
	local best = {armadura = 0, escudo = 0, natural = 0, ["deflexão"] = 0};
	local dodge, otherAC, acp, asf, maxDex, slow, weight = 0, 0, 0, 0, 99, false, 0;
	local armorNames = {};

	for _, a in ipairs(children(sheet, "armaduras")) do
		weight = weight + N(a.peso) * max(1, N(a.qtd, 1));

		if B(a.equipado) then
			local val = N(a.bonus) + N(a.aprim);
			local t = S(a.tipoCA);
			if t == "" then t = "armadura"; end;

			if best[t] ~= nil then
				best[t] = max(best[t], val);
			elseif t == "esquiva" then
				dodge = dodge + val;
			else
				otherAC = otherAC + val;
			end;

			acp = acp + math.abs(N(a.pen));
			asf = asf + N(a.falha);

			if a.maxDes ~= nil and S(a.maxDes) ~= "" then
				maxDex = min(maxDex, N(a.maxDes));
			end;

			local cat = S(a.categoria);
			if cat == "media" or cat == "pesada" then slow = true; end;
			armorNames[#armorNames + 1] = trim(a.nome);
		end;
	end;

	for _, it in ipairs(children(sheet, "itens")) do
		if not B(it.semPeso) then
			weight = weight + N(it.peso) * N(it.qtd, 1);
		end;
	end;

	weight = weight + N(sheet.pesoOutros);

	local strScore = scores.FOR + N(sheet.cargaFor);
	local heavy = FFD.heavyLoad(strScore) * (size.carga or 1) * (B(sheet.quadrupede) and 1.5 or 1);
	local light, medium = floor(heavy / 3), floor(heavy * 2 / 3);
	local loadState = "leve";

	if weight > heavy then loadState = "sobrecarga";
	elseif weight > medium then loadState = "pesada";
	elseif weight > light then loadState = "media"; end;

	local loadDex, loadAcp = 99, 0;
	if loadState == "media" then loadDex, loadAcp = 3, 3; slow = true;
	elseif loadState == "pesada" or loadState == "sobrecarga" then loadDex, loadAcp = 1, 6; slow = true; end;

	acp = max(acp, loadAcp);   -- penalidade da carga não acumula com a da armadura (usa a pior)
	maxDex = min(maxDex, loadDex);

	put(sheet, "c_peso", (tostring(floor(weight * 10 + 0.5) / 10):gsub("%.0$", "")));
	put(sheet, "c_cargaLeve", light);
	put(sheet, "c_cargaMedia", medium);
	put(sheet, "c_cargaPesada", floor(heavy));
	put(sheet, "c_cargaBarra", min(weight, heavy));
	put(sheet, "c_cargaBarraMax", max(1, heavy));
	local LOADN = {leve = "Leve", media = "Média", pesada = "Pesada", sobrecarga = "SOBRECARGA"};
	put(sheet, "c_cargaEstado", LOADN[loadState]);
	put(sheet, "c_acp", acp);
	put(sheet, "c_acpTxt", acp > 0 and ("-" .. acp) or "0");
	put(sheet, "c_falha", asf);
	put(sheet, "c_falhaTxt", asf .. "%");
	put(sheet, "c_maxDes", maxDex < 99 and maxDex or "—");
	put(sheet, "c_armadurasTxt", #armorNames > 0 and table.concat(armorNames, ", ") or "nenhuma equipada");

	local dexMod = mods.DES or 0;
	local dexAC = min(dexMod, maxDex);
	local natural = best.natural + N(sheet.caNatural);
	local deflect = best["deflexão"];
	dodge = dodge + N(sheet.caEsquiva);
	local acOther = otherAC + N(sheet.caOutros);

	local ac = 10 + best.armadura + best.escudo + natural + deflect + dodge + dexAC + size.atk + acOther + Bf.ca;
	local touch = 10 + deflect + dodge + dexAC + size.atk + acOther + Bf.ca_toque;
	local ff = ac - dodge - Bf.ca_esquivaPos;
	if not B(sheet.esquivaSobrenatural) and dexAC > 0 then ff = ff - dexAC; end;

	put(sheet, "c_ca", ac);
	put(sheet, "c_caToque", touch);
	put(sheet, "c_caSurpreso", ff);
	put(sheet, "c_caDetalhe", string.format("10 + Arm %d + Esc %d + Des %d + Tam %d + Nat %d + Defl %d + Esq %d + Outros %d%s",
		best.armadura, best.escudo, dexAC, size.atk, natural, deflect, dodge, acOther,
		Bf.ca ~= 0 and (" + Efeitos " .. Bf.ca) or ""));

	-- ---------------- Ataque base, TR, iniciativa, manobras ----------------
	put(sheet, "c_bba", bab);
	local iters = {};
	local b = bab;
	repeat
		iters[#iters + 1] = sgn(b);
		b = b - 5;
	until b <= 0 or #iters >= 4;
	put(sheet, "c_bbaTxt", table.concat(iters, "/"));

	local function saveTotal(base, attr, key)
		return base + (mods[attr] or 0) + N(sheet[key .. "Res"]) + N(sheet[key .. "Outros"]) + N(sheet[key .. "Temp"])
		       + Bf.tr + N(Bf[key]);
	end;

	local fort = saveTotal(fortB, hpAttr, "fort");
	local ref = saveTotal(refB, "DES", "ref");
	local von = saveTotal(vonB, "SAB", "von");
	put(sheet, "c_fortBase", fortB); put(sheet, "c_refBase", refB); put(sheet, "c_vonBase", vonB);
	put(sheet, "c_fortAtr", mods[hpAttr] or 0); put(sheet, "c_refAtr", dexMod); put(sheet, "c_vonAtr", mods.SAB or 0);
	put(sheet, "c_fortEf", Bf.tr + Bf.fort); put(sheet, "c_refEf", Bf.tr + Bf.ref); put(sheet, "c_vonEf", Bf.tr + Bf.von);
	put(sheet, "c_fort", fort); put(sheet, "c_ref", ref); put(sheet, "c_von", von);
	put(sheet, "c_fortTxt", sgn(fort)); put(sheet, "c_refTxt", sgn(ref)); put(sheet, "c_vonTxt", sgn(von));
	put(sheet, "c_fortNome", undead and "Fortitude (Car)" or "Fortitude");

	local ini = dexMod + N(sheet.iniOutros) + Bf.ini;
	put(sheet, "c_ini", ini);
	put(sheet, "c_iniTxt", sgn(ini));

	local cmb = bab + (mods.FOR or 0) + size.cm + N(sheet.bmcOutros);
	local cmd = 10 + bab + (mods.FOR or 0) + dexMod + size.cm + dodge + deflect + N(sheet.dmcOutros) + Bf.ca_dmc;
	put(sheet, "c_bmc", cmb); put(sheet, "c_bmcTxt", sgn(cmb));
	put(sheet, "c_dmc", cmd);

	-- Deslocamento
	local baseSpeed = N(sheet.deslocBase, 30);
	local speed = (slow and not B(sheet.semReducao)) and FFD.reducedSpeed(baseSpeed) or baseSpeed;
	speed = max(0, speed + Bf.desl);
	put(sheet, "c_desl", speed);
	put(sheet, "c_deslTxt", speedTxt(speed));
	put(sheet, "c_deslCurto", speed .. " ft");

	-- ---------------- Perícias ----------------
	local ranksUsed = 0;
	local fly, stealth = size.voo, size.furt;

	for _, p in ipairs(children(sheet, "pericias")) do
		local grad = N(p.grad);
		ranksUsed = ranksUsed + grad;
		local a = S(p.atr);
		if a == "" then a = "INT"; end;
		local am = attrModOf(mods, a);
		local cls = (B(p.classe) and grad > 0) and 3 or 0;
		local pen = B(p.acp) and -acp or 0;
		local sz = 0;
		if S(p.tam) == "voo" then sz = fly; elseif S(p.tam) == "furt" then sz = stealth; end;
		local total = grad + am + cls + N(p.outros) + pen + sz + Bf.per;
		put(p, "c_total", total);
		put(p, "c_totalTxt", sgn(total));
		put(p, "c_atrMod", sgn(am));
		local untrained = B(p.treinada) and grad <= 0;
		put(p, "c_bloqueada", untrained and "1" or "0");
		put(p, "c_detalhe", string.format("Grad %d + %s %s + Classe %d + Outros %d%s%s%s", grad, a, sgn(am), cls, N(p.outros),
			pen ~= 0 and (" + Armadura " .. pen) or "", sz ~= 0 and (" + Tamanho " .. sgn(sz)) or "",
			Bf.per ~= 0 and (" + Efeitos " .. sgn(Bf.per)) or ""));
	end;

	local ranksTotal = skillPts + N(sheet.fcbPericia) + (B(sheet.habilidoso) and charLevel or 0) + N(sheet.gradExtra);
	put(sheet, "c_gradUsadas", ranksUsed);
	put(sheet, "c_gradTotal", ranksTotal);
	put(sheet, "c_gradTxt", string.format("%d / %d", ranksUsed, ranksTotal));
	put(sheet, "c_gradSobra", ranksTotal - ranksUsed);

	-- ---------------- Ataques ----------------
	local paSteps = 1 + floor(bab / 4);
	local function attackBonusFor(a)
		local tipo = S(a.tipo);
		if tipo == "" then tipo = "corpo"; end;
		local atr = S(a.atrAtq);
		if atr == "" then atr = (tipo == "dist" or tipo == "toqueDist") and "DES" or "FOR"; end;

		local bonus = bab + attrModOf(mods, atr) + size.atk + N(a.aprim) + N(a.atqOutros) + Bf.atq + N(sheet.atqSituacional);
		if B(a.naoProf) then bonus = bonus - 4; end;
		if B(sheet.flanco) and (tipo == "corpo" or tipo == "toque") then bonus = bonus + 2; end;
		if B(sheet.investida) and (tipo == "corpo" or tipo == "toque") then bonus = bonus + 2; end;
		if B(sheet.defensivo) then bonus = bonus - 4; end;
		if B(sheet.expertise) then bonus = bonus - paSteps; end;

		local dmgMult = 1;
		local da = S(a.atrDano);
		if da == "" then da = (tipo == "dist" or tipo == "toqueDist") and "nenhum" or "FOR"; end;

		if B(sheet.atqPoderoso) and (tipo == "corpo") then
			bonus = bonus - paSteps;
		elseif B(sheet.miraMortal) and (tipo == "dist") then
			bonus = bonus - paSteps;
		end;

		local dmgAttr = 0;
		local fm = mods.FOR or 0;
		if da == "FOR" then dmgAttr = fm;
		elseif da == "FOR15" then dmgAttr = fm > 0 and floor(fm * 1.5) or fm; dmgMult = 1.5;
		elseif da == "FOR05" then dmgAttr = fm > 0 and floor(fm / 2) or fm; dmgMult = 0.5;
		elseif da ~= "nenhum" then dmgAttr = mods[da] or 0; end;

		local dmgBonus = dmgAttr + N(a.aprim) + N(a.danoOutros) + Bf.dano;

		if B(sheet.atqPoderoso) and tipo == "corpo" then
			dmgBonus = dmgBonus + floor(2 * paSteps * dmgMult);
		elseif B(sheet.miraMortal) and tipo == "dist" then
			dmgBonus = dmgBonus + 2 * paSteps;
		end;

		return bonus, dmgBonus, tipo;
	end;
	FFD._attackBonusFor = attackBonusFor;

	for _, a in ipairs(children(sheet, "ataques")) do
		local bonus, dmgBonus, tipo = attackBonusFor(a);
		local list = {};

		if B(a.unico) or tipo == "toque" or tipo == "toqueDist" then
			list[1] = bonus;
		else
			local n = 1;
			if bab >= 6 then n = 2; end;
			if bab >= 11 then n = 3; end;
			if bab >= 16 then n = 4; end;

			for i = 1, n do list[#list + 1] = bonus - 5 * (i - 1); end;
		end;

		if flags.extraAtq and not B(a.unico) then table.insert(list, 1, bonus); end;
		local txt = {};
		for i, v in ipairs(list) do txt[i] = sgn(v); end;

		put(a, "c_atq", bonus);
		put(a, "c_atqTxt", table.concat(txt, "/"));
		put(a, "c_atqLista", table.concat(list, ","));

		local dice = trim(a.danoDados);
		local dmg = dice;
		if dmgBonus ~= 0 or dice == "" then dmg = dmg .. (dmgBonus >= 0 and (dice ~= "" and "+" or "") or "") .. dmgBonus; end;
		put(a, "c_danoBonus", dmgBonus);
		local extra = trim(a.danoExtra);
		local el = FFD.ELEM[S(a.elemento)];
		local tx = dmg;
		if extra ~= "" then tx = tx .. " + " .. extra; end;
		if el ~= nil and el.id ~= "fisico" then tx = tx .. " " .. el.nome:lower(); end;
		put(a, "c_danoTxt", tx);

		local cm = N(a.critMin, 20);
		local mult = N(a.critMult, 2);
		put(a, "c_critTxt", (cm < 20 and (cm .. "–20") or "20") .. "/×" .. mult);
		put(a, "c_cor", el ~= nil and el.cor or FFD.ELEM.fisico.cor);
	end;

	-- ---------------- Magias ----------------
	local byName = {};
	for _, c in ipairs(casters) do byName[c.nome:lower()] = c; end;
	local maxSLAll = 0;
	for _, c in ipairs(casters) do maxSLAll = max(maxSLAll, c.sl); end;

	for _, m in ipairs(children(sheet, "magias")) do
		local lvl = max(0, N(m.nivel));
		local c = byName[trim(m.origem):lower()] or casters[1];
		local cap = c and c.sl or maxSLAll;
		local extra = min(max(0, N(m.mpExtra)), cap);
		local cost = lvl + extra;
		if m.custoManual ~= nil and S(m.custoManual) ~= "" then cost = N(m.custoManual); end;
		local dc = (c and c.cd or (10 + N(Bf.cd))) + lvl + N(m.cdOutros);
		put(m, "c_custo", cost);
		put(m, "c_custoTxt", cost .. " MP");
		put(m, "c_cd", dc);
		put(m, "c_cdTxt", "CD " .. dc);
		local cor = c and c.cor or "";
		local jc = FFD.jobColor(sheet, m.origem);
		put(m, "c_cor", jc or (cor ~= "" and cor or "#888888"));
		local el = FFD.ELEM[S(m.elemento)];
		put(m, "c_elCor", el and el.cor or "#00000000");
		put(m, "c_nivelTxt", lvl == 0 and "0" or (lvl .. "º"));
		put(m, "c_acima", (c ~= nil and lvl > c.sl) and "1" or "0");
	end;

	for i = 1, 4 do
		local c = casters[i];
		if c then
			put(sheet, "c_cj" .. i .. "Nome", c.nome);
			put(sheet, "c_cj" .. i .. "Info", string.format("NC %d · %s %s · CD base %d · Concentração %s · até %dº · %d MP",
				c.nc, c.attr, sgn(c.mod), c.cd, sgn(c.nc + c.mod), c.sl, c.mp));
			put(sheet, "c_cj" .. i .. "Cor", c.cor ~= "" and c.cor or "#888888");
		else
			put(sheet, "c_cj" .. i .. "Nome", "");
			put(sheet, "c_cj" .. i .. "Info", "");
			put(sheet, "c_cj" .. i .. "Cor", "#00000000");
		end;
	end;

	put(sheet, "c_nConj", #casters);
	put(sheet, "c_silencio", flags.silencio and "1" or "0");

	-- ---------------- Habilidades / talentos ----------------
	local feats, equipped = 0, 0;

	for _, h in ipairs(children(sheet, "habilidades")) do
		if FFD.FEAT_TYPES[S(h.tipo)] and not B(h.bonus) then feats = feats + 1; end;
		if B(h.equipada) then equipped = equipped + 1; end;
		local t = FFD.HAB_TIPO[S(h.tipo)];
		put(h, "c_tipoNome", t and t.nome or "—");
		put(h, "c_cor", FFD.jobColor(sheet, h.origem) or "#00000000");
		local um = N(h.usosMax);
		put(h, "c_usosTxt", um > 0 and string.format("%d/%d", max(0, um - N(h.usados)), um) or "");
	end;

	local featsMax = ceil(charLevel / 2) + N(sheet.talentosBonus);
	put(sheet, "c_talTxt", string.format("%d / %d", feats, featsMax));
	put(sheet, "c_talSobra", featsMax - feats);
	put(sheet, "c_aumentos", floor(charLevel / 4));
	local slots = N(sheet.espacos);
	put(sheet, "c_espTxt", slots > 0 and string.format("%d / %d", equipped, slots) or tostring(equipped));
	put(sheet, "c_espExcesso", (slots > 0 and equipped > slots) and "1" or "0");

	for _, l in ipairs(children(sheet, "limites")) do
		put(l, "c_cor", FFD.jobColor(sheet, l.origem) or "#00000000");
	end;

	-- ---------------- Matéria ----------------
	for _, m in ipairs(children(sheet, "materia")) do
		local apMax = N(m.apMax);
		put(m, "c_apTxt", apMax > 0 and string.format("%s / %s AP", FFD.fmtThousands(m.ap), FFD.fmtThousands(apMax)) or "");
		put(m, "c_apBarra", min(N(m.ap), max(1, apMax)));
		put(m, "c_apBarraMax", max(1, apMax));
		local MT = {magia = "#4C9C5A", comando = "#D9C43D", suporte = "#4C86E8", independente = "#B05BD0", invocacao = "#D9503C"};
		put(m, "c_cor", MT[S(m.tipo)] or "#888888");
	end;

	-- ---------------- Efeitos ----------------
	local parts = {};
	for _, t in ipairs(FFD.BUFF_TARGETS) do
		local v = Bf[t.id];
		if v ~= 0 then parts[#parts + 1] = t.nome .. " " .. sgn(v); end;
	end;
	if flags.extraAtq then parts[#parts + 1] = "ataque extra"; end;
	if flags.semLimite then parts[#parts + 1] = "sem Limit Break"; end;
	if flags.silencio then parts[#parts + 1] = "silenciado"; end;
	put(sheet, "c_efeitosResumo", #parts > 0 and table.concat(parts, " · ") or "Nenhum efeito ativo.");
	put(sheet, "c_efeitosAtivos", #flags.ativos > 0 and table.concat(flags.ativos, ", ") or "");
	put(sheet, "c_nEfeitos", #flags.ativos);

	-- ---------------- XP ----------------
	local track = FFD.XP[S(sheet.xpTrilha)] or FFD.XP.media;
	local xp = N(sheet.xp);
	local xpLevel = 1;
	for i = 1, 20 do if xp >= track[i] then xpLevel = i; end; end;
	local nextLvl = min(20, max(charLevel, 1) + 1);
	local nextXP = track[nextLvl];
	local prevXP = track[max(1, nextLvl - 1)];
	put(sheet, "c_xpProx", nextXP);
	put(sheet, "c_xpTxt", FFD.fmtThousands(xp) .. " / " .. FFD.fmtThousands(nextXP));
	put(sheet, "c_xpBarra", max(0, min(xp, nextXP) - prevXP));
	put(sheet, "c_xpBarraMax", max(1, nextXP - prevXP));
	put(sheet, "c_xpAviso", (xpLevel > charLevel and charLevel > 0) and ("XP de nível " .. xpLevel .. "!") or "");

	-- ---------------- Bloqueios ----------------
	put(sheet, "c_sobrecarga", loadState == "sobrecarga" and "1" or "0");
end;

-- ===================================================================
-- Agendamento (debounce) — várias mudanças seguidas = um recálculo
-- ===================================================================

local pending = setmetatable({}, {__mode = "k"});
local listeners = setmetatable({}, {__mode = "k"});

-- forms podem pedir para serem avisados depois de cada recálculo
function FFD.onRecalc(sheet, fn)
	if sheet == nil then return; end;
	listeners[sheet] = listeners[sheet] or {};
	table.insert(listeners[sheet], fn);
end;

function FFD.offRecalc(sheet, fn)
	local l = listeners[sheet];
	if l == nil then return; end;
	for i = #l, 1, -1 do if l[i] == fn then table.remove(l, i); end; end;
end;

function FFD.recalcNow(sheet)
	pending[sheet] = nil;

	local ok, err = pcall(function()
		NDB.beginUpdate(sheet);
		local ok2, err2 = pcall(FFD.recalc, sheet);
		NDB.endUpdate(sheet);
		if not ok2 then error(err2); end;
	end);

	if not ok then
		if Log ~= nil and Log.e ~= nil then pcall(Log.e, "FFd20", tostring(err)); end;
	end;

	for _, fn in ipairs(listeners[sheet] or {}) do pcall(fn, sheet); end;
end;

function FFD.schedule(sheet)
	if sheet == nil or pending[sheet] then return; end;
	pending[sheet] = true;

	setTimeout(function()
		if pending[sheet] then FFD.recalcNow(sheet); end;
	end, 40);
end;
