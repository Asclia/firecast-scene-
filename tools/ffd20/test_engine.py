#!/usr/bin/env python3
"""
Testa o motor da Ficha FFd20 (regras, rolagens, temas) contra um SDK
simulado, com um personagem de exemplo. Também confere, de forma estática,
se os nomes de controles usados nos scripts dos .lfm existem.

  python3 tools/ffd20/test_engine.py
"""
import os
import re
import sys
import glob

from lupa import lua54

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLUGIN = os.path.join(ROOT, "plugins", "FFd20_Sheet")

MOCK = r'''
MOCK = {log = {}, timers = {}, chat = {}, rollQueue = {}}
function mlog(s) MOCK.log[#MOCK.log + 1] = tostring(s) end
function showMessage(m) mlog("MSG: " .. tostring(m)) end
function setTimeout(fn, ms) MOCK.timers[#MOCK.timers + 1] = fn; return #MOCK.timers end
function MOCK.runTimers() local t = MOCK.timers; MOCK.timers = {}; for _, fn in ipairs(t) do fn() end end
Log = {e = function(tag, m) mlog("LOGE " .. tostring(m)); error("Log.e: " .. tostring(m)) end, d = function() end}

-- NDB: nós são tabelas com filhos em listas
local meta = {}
local function newNode(parent, name)
  return {__parent = parent, __name = name, __children = {}}
end
NDB = {}
function NDB.newRoot() return newNode(nil, "root") end
function NDB.getChildNodes(list)
  local out = {}
  for _, c in ipairs(rawget(list, "__children") or {}) do out[#out + 1] = c end
  return out
end
function NDB.deleteNode(n)
  local p = n.__parent
  for i, c in ipairs(p.__children) do if c == n then table.remove(p.__children, i) break end end
  if rawget(p, n.__name) == n then rawset(p, n.__name, nil) end
end
function NDB.getRoot(n) while n.__parent ~= nil do n = n.__parent end return n end
function NDB.getParent(n) return n.__parent end
function NDB.beginUpdate() end
function NDB.endUpdate() end

-- como no Firecast: uma lista só existe depois de criada (sheet.pericias é nil numa ficha nova)
function NDB.createChildNode(parent, name)
  local n = newNode(parent, name)
  table.insert(parent.__children, n)
  if rawget(parent, name) == nil and name ~= "item" then rawset(parent, name, n) end
  return n
end
function NDB.copy(dest, src)
  for k, v in pairs(src) do
    if type(k) == "string" and k:sub(1, 2) ~= "__" and type(v) ~= "table" then dest[k] = v end
  end
end
function newSheet() return NDB.newRoot() end
-- atalho dos testes: cria um item numa lista (criando a lista se preciso)
function add(node, list) return NDB.createChildNode(FFD.listNode(node, list), "item") end

-- rolagens determinísticas: fila de resultados de d20 / outros
local function rollExpr(expr)
  local total, ops = 0, {}
  local s = tostring(expr):gsub("%s", "")
  for sign, term in s:gmatch("([%+%-]?)([^%+%-]+)") do
    local q, f = term:match("^(%d*)[dD](%d+)$")
    local v = 0
    if q then
      q = tonumber(q) or 1; f = tonumber(f)
      local res = {}
      for i = 1, q do
        local r = table.remove(MOCK.rollQueue, 1) or math.ceil(f / 2)
        res[#res + 1] = r; v = v + r
      end
      ops[#ops + 1] = {tipo = "dado", quantidade = q, face = f, resultados = res}
    else
      v = tonumber((term:gsub("[%(%)]", ""))) or 0
    end
    if sign == "-" then v = -v end
    total = total + v
  end
  return total, {resultado = total, ops = ops}
end

Firecast = {}
function Firecast.getMesaDe(s) return MOCK.mesa end
function Firecast.interpretarRolagem(e)
  local r = {}
  function r:rolarLocalmente() local t, roll = rollExpr(e); r.resultado = t; r.ops = roll.ops end
  return r
end

local chat = {}
function chat:rolarDados(expr, msg, cb)
  local t, roll = rollExpr(expr)
  mlog(string.format("ROLL %s [%s] = %d", tostring(msg), expr, t))
  if cb then cb(roll) end
end
function chat:enviarMensagem(m) mlog("CHAT " .. m) end
MOCK.mesa = {chat = chat, meuJogador = {id = 1, isMestre = false}, jogadores = {}}

Dialogs = {}
function Dialogs.confirmYesNo(q, cb) mlog("CONFIRM " .. q); cb(MOCK.answer ~= false) end
function Dialogs.choose(p, o, cb) cb(true, 1, o[1]) end
function Dialogs.inputQuery(c, p, i, cb) cb(MOCK.input or "0") end

function require(name) end
'''


def main():
    lua = lua54.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(MOCK)
    for f in ["ffd20.lua", "ffd20_calc.lua", "ffd20_roll.lua", "ffd20_theme.lua"]:
        lua.execute(open(os.path.join(PLUGIN, f), encoding="utf-8").read())

    lua.execute(TESTS)
    log = list(lua.eval("MOCK.log").values())
    fails = [l for l in log if l.startswith("FAIL") or l.startswith("LOGE")]
    for l in log:
        if l.startswith(("FAIL", "LOGE", "CHAT", "ROLL", "MSG", "CONFIRM", "INFO")):
            print("  ", l)
    print()
    static_ok = static_check()
    print("%d verificações falharam" % len(fails))
    sys.exit(1 if fails or not static_ok else 0)


TESTS = r'''
local function eq(name, got, want)
  if tostring(got) ~= tostring(want) then mlog("FAIL " .. name .. ": " .. tostring(got) .. " ~= " .. tostring(want))
  else mlog("ok " .. name) end
end

-- ---------------------------------------------------------------- Mago Negro 5 (exemplo da regra)
local s = newSheet()
FFD.initSheet(s)
eq("perícias padrão numa ficha nova", #NDB.getChildNodes(s.pericias), #FFD.DEFAULT_SKILLS)
eq("lista padrão de novo não duplica", FFD.seedSkills(s, true), 0)
NDB.deleteNode(NDB.getChildNodes(s.pericias)[1])
eq("lista padrão repõe a que falta", FFD.seedSkills(s, true), 1)
eq("espaços de itens mágicos", #NDB.getChildNodes(s.itensMagicos), 13)
-- ficha sem a lista (o bug relatado): o botão precisa funcionar
local nova = newSheet(); nova.periciasIniciadas = true
eq("botão em ficha sem lista", FFD.seedSkills(nova, true), #FFD.DEFAULT_SKILLS)
s.INTbase = 16; s.INTracial = 2; s.DESbase = 14; s.CONbase = 12
local j = add(s, "jobs")
j.nome = "Mago Negro"; j.nivel = 5; j.bba = "metade"; j.fort = "ruim"; j.ref = "ruim"; j.von = "boa"
j.dv = 6; j.pts = 4; j.conj = "completo"; j.atrConj = "INT"; j.mpTabela = 8; j.cor = "#4C3A9E"
s.pvAtual = nil; s.mpAtual = nil
FFD.recalcNow(s)
eq("nível", s.c_nivel, 5)
eq("Int 18 mod", s.c_INTMod, 4)
eq("magia máx. 3º", j.c_nvMagia, 3)
eq("bônus MP (Int 18, 3º)", j.c_bonusMP, 6)
eq("MP total 14", s.c_mpMax, 14)
eq("MP atual inicia cheio", s.mpAtual, 14)
eq("BBA", s.c_bba, 2)
eq("Von (2+2 + Sab 0)", s.c_von, 4)
eq("Fort (1 + Con 1)", s.c_fort, 2)
-- PV: 6 + 4*4 (média d6 = 4) = 22 + Con 1 * 5 = 27
eq("PV máx", s.c_pvMax, 27)
eq("LB máx (nv5 = 2)", s.c_lbMax, 2)
eq("limiar LB 50%", s.c_lbLimiar, 13)
eq("LB espera", s.c_lbState, "espera")
eq("CA 10 + Des 2", s.c_ca, 12)
eq("graduações (4+4)*5", s.c_gradTotal, 40)
eq("deslocamento", s.c_deslTxt, "30 ft · 6 q · 9 m")
eq("XP próximo", s.c_xpProx, 23000)

-- sub job conjurador com principal conjurador: metade do bônus
local sj = add(s, "jobs")
sj.nome = "Mago Branco"; sj.subjob = true; sj.conj = "completo"; sj.atrConj = "SAB"; sj.mpTabela = 2
s.SABbase = 14
FFD.recalcNow(s)
eq("sub job nível 2", sj.c_nivel, 2)
eq("nível não muda com sub job", s.c_nivel, 5)
eq("sub job bônus MP metade (Sab 14, 1º → 1 → 0)", sj.c_bonusMP, 0)
eq("MP com sub", s.c_mpMax, 16)

-- magia
local m = add(s, "magias")
m.nome = "Fira"; m.nivel = 2; m.origem = "Mago Negro"; m.elemento = "fogo"; m.dano = "4d6"; m.resistencia = "Ref metade"
FFD.recalcNow(s)
eq("custo 2", m.c_custo, 2)
eq("CD 10+2+4", m.c_cd, 16)
eq("cor do job na magia", m.c_cor, "#4C3A9E")
m.mpExtra = 9
FFD.recalcNow(s)
eq("MP extra limitado ao nível máx (3)", m.c_custo, 5)
m.mpExtra = 0
FFD.recalcNow(s)
MOCK.rollQueue = {}
FFD.castSpell(s, m)
eq("MP gasto", s.mpAtual, 12)

-- armadura com falha: rola d100
local a = add(s, "armaduras")
a.nome = "Gibão"; a.equipado = true; a.bonus = 3; a.falha = 20; a.maxDes = 4; a.pen = 1; a.categoria = "leve"; a.peso = 10
FFD.recalcNow(s)
eq("CA com armadura", s.c_ca, 15)
eq("falha 20%", s.c_falha, 20)
MOCK.rollQueue = {10}
FFD.castSpell(s, m)
eq("falhou mas gastou MP", s.mpAtual, 10)

-- silêncio
s.bf_silencio = true
FFD.recalcNow(s)
eq("silenciado", s.c_silencio, "1")
FFD.castSpell(s, m)
eq("silenciado não gasta", s.mpAtual, 10)
s.bf_silencio = false

-- Haste: +1 ataque e ataque extra
s.bf_haste = true
FFD.recalcNow(s)
eq("CA com Haste (esquiva)", s.c_ca, 16)
eq("surpreso perde esquiva e Des", s.c_caSurpreso, 13)

-- ataque
s.FORbase = 12
local at = add(s, "ataques")
at.nome = "Cajado"; at.tipo = "corpo"; at.danoDados = "1d6"; at.critMult = 2
FFD.recalcNow(s)
eq("ataque BBA2+For1+Haste1", at.c_atq, 4)
eq("lista com ataque extra", at.c_atqLista, "4,4")
s.caAlvo = 15
MOCK.rollQueue = {20, 3, 12, 4}  -- ameaça, dano, confirma (12+4=16 ≥ 15), crítico
FFD.attack(s, at, false)
eq("multiplyDice", FFD.multiplyDice("1d8+2", 3), "3d8+6")
s.bf_haste = false
s.caAlvo = nil

-- modificadores do ataque (como a ficha de PF)
at.talAtq = 1; at.talDano = 2; at.mgAtq = 1; at.duasArmas = "t2"; at.precisao = "1d6"; at.critExtra = "1d10"
FFD.recalcNow(s)
-- 2 + For 1 + tal 1 + mag 1 - 2 = 3
eq("ataque com talentos, magia e duas armas", at.c_atq, 3)
eq("dano For1 + tal2", at.c_danoBonus, 3)
eq("dano normal leva precisão", FFD.damageExpr(at, 1), "1d6+3+1d6")
eq("crítico: precisão não multiplica; extra do crítico", FFD.damageExpr(at, 2), "2d6+6+1d6+1d10")
eq("chips", at.c_modsTxt, "duas armas −2 · +1d6 precisão")
at.talAtq = nil; at.talDano = nil; at.mgAtq = nil; at.duasArmas = nil; at.precisao = nil; at.critExtra = nil
local arco = add(s, "ataques")
arco.nome = "Arco composto"; arco.tipo = "dist"; arco.danoDados = "1d8"; arco.composto = 3; arco.tiroRapido = true
s.DESbase = 14
FFD.recalcNow(s)
-- BBA 2 + Des 2 - 2 (Tiro Rápido) - 2 (For 1 < composto 3) = 0
eq("arco composto + Tiro Rápido", arco.c_atq, 0)
eq("Tiro Rápido dá ataque extra", arco.c_atqLista, "0,0")
eq("composto: dano com For até o limite", arco.c_danoBonus, 1)
arco.tiroMultiplo = true; FFD.recalcNow(s)
eq("Tiro Múltiplo marcado no 1º", arco.c_atqTxt, "+0×2/+0")
arco.tipo = "toqueDist"; FFD.recalcNow(s)
eq("toque dist. (arma de fogo) tem Tiro Rápido", arco.c_atqLista, "0,0")
arco.tipo = "corpo"; FFD.recalcNow(s)
eq("corpo a corpo avisa", tostring(arco.c_modsTxt):find("só valem") ~= nil, true)
NDB.deleteNode(arco)

-- dano com afinidades
s.af_fogo = "fraco"; s.af_gelo = "forte"; s.afr_gelo = 5; s.af_sombra = "absorve"
FFD.recalcNow(s)
local pv0 = tonumber(s.pvAtual)
eq("fraqueza 10 → 15", (FFD.affinityDamage(s, 10, "fogo")), 15)
eq("forte com resist: (12-5)/2 = 3", (FFD.affinityDamage(s, 12, "gelo")), 3)
eq("forte mínimo 1", (FFD.affinityDamage(s, 6, "gelo")), 1)
eq("absorve", (FFD.affinityDamage(s, 7, "sombra")), -7)
s.pvTemp = 4
FFD.applyDamage(s, 20, "fogo", false)
eq("temp primeiro: 30 - 4 = 26", tonumber(s.pvAtual), pv0 - 26)
eq("temp zerado", s.pvTemp, 0)
FFD.recalcNow(s)
eq("LB pronto ≤ 13", s.c_lbState, "pronto")
FFD.useLimit(s, nil)
eq("LB usado", s.lbUsados, 1)
FFD.recuperate(s)
eq("recuperar gasta uso", s.lbUsados, 2)
FFD.recalcNow(s)
eq("LB esgotado", s.c_lbState, "esgotado")

-- Cursed
s.bf_cursed = true
FFD.recalcNow(s)
eq("Cursed bloqueia", s.c_lbState, "bloqueado")
s.bf_cursed = false

-- buffs temporários e nível negativo
local tr0, pvm0, per0 = tonumber(s.c_fort), tonumber(s.c_pvMax), nil
s.bf_tr = 2; s.nvNeg = 1
FFD.recalcNow(s)
eq("TR +2 -1 nível negativo", tonumber(s.c_fort), tr0 + 1)
eq("nível negativo -5 PV", tonumber(s.c_pvMax), pvm0 - 5)
eq("resumo dos bônus", s.c_buffsResumo, "Ataque -1 · Todas TR +1 · Perícias -1 · Testes de atrib. -1 · Nív. conj. -1")
s.bf_tr = nil; s.nvNeg = nil

-- descanso
FFD.rest(s, false)
FFD.recalcNow(s)
eq("LB renovado", s.lbUsados, 0)
eq("MP + (5 + 4) + sub (2 + 2)", s.mpAtual, 16)

-- perícias: ACP aplicada em Acrobacia; treinada bloqueada
FFD.recalcNow(s)
for _, pn in ipairs(NDB.getChildNodes(s.pericias)) do
  if pn.nome == "Acrobacia" then eq("Acrobacia Des2 - acp1", pn.c_total, 1) end
  if pn.nome == "Operar Mecanismo" then eq("treinada bloqueada", pn.c_bloqueada, "1") end
end

-- itens
local it = add(s, "itens")
it.nome = "Ether"; it.qtd = 2; it.efeito = "1d4+3"; it.efeitoAlvo = "mp"
s.mpAtual = 1
MOCK.rollQueue = {2}
FFD.useItem(s, it)
eq("ether +5 MP", s.mpAtual, 6)
eq("ether consumido", it.qtd, 1)

-- habilidades: espaços equipados (Freelancer) contam nas três listas
s.espacos = 2
for i = 1, 2 do local hb = add(s, "habClasse"); hb.tipo = "classe"; hb.equipada = true end
local ft = add(s, "feats"); ft.tipo = "combate"; ft.equipada = true; ft.fonte = "nivel"
local fr = add(s, "feats"); fr.tipo = "geral"; fr.fonte = "racial"
FFD.recalcNow(s)
eq("espaços 3/2", s.c_espTxt, "3 / 2")
eq("excesso", s.c_espExcesso, "1")
eq("feats de nível 1/3", s.c_featTxt, "1 / 3")
eq("feat racial fora da conta", s.c_featBonusTxt, "+1 bônus")
eq("tipo do feat", ft.c_tipoNome, "Combate")

-- itens mágicos: equipado soma; mesmo tipo não acumula
local slots = NDB.getChildNodes(s.itensMagicos)
local anel1, anel2 = slots[11], slots[12]
local ca0 = tonumber(s.c_ca)
anel1.nome = "Anel de Proteção +1"; anel1.equipado = true; anel1.alvo1 = "ca"; anel1.valor1 = 1; anel1.tipo1 = "deflexão"
anel2.nome = "Anel de Proteção +2"; anel2.equipado = true; anel2.alvo1 = "ca"; anel2.valor1 = 2; anel2.tipo1 = "deflexão"
FFD.recalcNow(s)
eq("deflexão não acumula (vale +2)", tonumber(s.c_ca), ca0 + 2)
eq("texto dos efeitos", anel2.c_efeitos, "CA +2 deflexão")
anel2.slot = "anel1"
FFD.recalcNow(s)
eq("dois itens no mesmo espaço", anel2.c_conflito, "1")
anel1.cargasMax = 3
FFD.useMagicItem(s, anel1)
eq("carga gasta", anel1.cargasUsadas, 1)
anel1.equipado = false; anel2.equipado = false

-- companheiro (avatar) com ataques e perícias
local cp = add(s, "companheiros")
cp.nome = "Ifrit"; cp.FOR = 18; cp.DES = 12; cp.CON = 16; cp.bba = 4; cp.caNatural = 5; cp.pvMax = 40
cp.fortBase = 4; cp.af_fogo = "absorve"
local ca_ = add(cp, "ataques"); ca_.nome = "Garra"; ca_.qtd = 2; ca_.danoDados = "1d6"
local cb = add(cp, "ataques"); cb.nome = "Chifre"; cb.tipo = "secundario"; cb.danoDados = "1d4"
local cpr = add(cp, "pericias"); cpr.nome = "Percepção"; cpr.atr = "SAB"; cpr.bonus = 5
FFD.recalcNow(s)
eq("companheiro CA 10+1+5", cp.c_ca, 16)
eq("companheiro Fort 4+3", cp.c_fort, 7)
eq("PV inicia cheio", cp.pv, 40)
eq("garras: 2 ataques", ca_.c_atqLista, "8,8")
eq("secundário -5 e For/2", cb.c_atqTxt .. " " .. cb.c_danoTxt, "+3 1d4+2")
eq("perícia do companheiro", cpr.c_total, 5)
MOCK.rollQueue = {15, 4, 10, 3}
FFD.compAttack(s, cp, ca_, true)
FFD.compDamage(s, cp, 10, "fogo")
eq("Ifrit absorve fogo (cheio)", cp.pv, 40)
FFD.compDamage(s, cp, 12, "gelo")
eq("dano no companheiro", cp.pv, 28)
FFD.compHeal(s, cp, 5)
eq("cura no companheiro", cp.pv, 33)

-- carga
s.pesoOutros = 200
FFD.recalcNow(s)
eq("sobrecarga com For 12", s.c_cargaEstado, "SOBRECARGA")

-- tema
local t = FFD.themeOf(s)
eq("tema padrão", t.id, "cristal")
FFD.loadPreset(s, "moogle")
t = FFD.themeOf(s)
eq("moogle claro", t.dark, false)
s.th_accent = "#123456"
eq("cor ajustada", FFD.themeOf(s).accent, "#123456")
local form = {zP1 = {}, zT2 = {}, zBT3 = {}, zHP4 = {}}
FFD.applyTheme(form, {P = {"zP1"}, T = {"zT2"}, BT = {"zBT3"}, HP = {"zHP4"}}, {zT2 = 15}, s)
eq("painel pintado", form.zP1.color, "#FFFFFF")
eq("título fonte", form.zT2.fontFamily, "FFd20 Barlow")
eq("form claro", form.theme, "light")
s.th_texto = 120
FFD.applyTheme(form, {T = {"zT2"}}, {zT2 = 15}, s)
eq("texto 120%", form.zT2.fontSize, 18)

-- PV rolado
local r = newSheet()
FFD.initSheet(r)
r.CONbase = 14; r.opcPV = "rolado"
local rj = add(r, "jobs"); rj.nome = "Guerreiro"; rj.nivel = 3; rj.dv = 10; rj.bba = "total"
FFD.recalcNow(r)
eq("rolado sem rolagens: só o 1º nível", r.c_pvMax, 10 + 2 * 3)
eq("aviso de rolagens faltando", r.c_pvRolAviso ~= "", true)
MOCK.rollQueue = {7}
FFD.rollHitDie(r, rj)
MOCK.rollQueue = {4}
FFD.rollHitDie(r, rj)
eq("rolagens anotadas", rj.pvRolagens, "7, 4")
FFD.recalcNow(r)
eq("PV 10 + 7 + 4 + Con 6", r.c_pvMax, 27)
eq("sem aviso", r.c_pvRolAviso, "")
r.opcPV1Rolado = true; rj.pvRolagens = "6, 7, 4"
FFD.recalcNow(r)
eq("1º nível rolado também", r.c_pvMax, 23)

-- migração da versão anterior (lista única "habilidades" e efeitos)
local old = newSheet()
old.iniciada = true
local h1 = add(old, "habilidades"); h1.nome = "Power Attack"; h1.tipo = "combate"
local h2 = add(old, "habilidades"); h2.nome = "Toughness"; h2.tipo = "talento"; h2.bonus = true
local h3 = add(old, "habilidades"); h3.nome = "Black Magery"; h3.tipo = "classe"
local h4 = add(old, "habilidades"); h4.nome = "Darkvision"; h4.tipo = "racial"
add(old, "efeitos").nome = "Haste"
FFD.initSheet(old)
eq("migrou feats", #NDB.getChildNodes(old.feats), 2)
eq("feat bônus vira 'outro'", NDB.getChildNodes(old.feats)[2].fonte, "outro")
eq("migrou habilidade de classe", NDB.getChildNodes(old.habClasse)[1].nome, "Black Magery")
eq("migrou traço", NDB.getChildNodes(old.racas)[1].tipo, "racial")
eq("lista antiga vazia", #FFD.children(old, "habilidades"), 0)
eq("efeitos removidos", #FFD.children(old, "efeitos"), 0)

-- tema retrô: fonte pixel legível, sem negrito
FFD.loadPreset(s, "retro")
s.th_texto = 100
local rf = {zT1 = {}, zV2 = {}, zB3 = {}}
FFD.applyTheme(rf, {T = {"zT1"}, V = {"zV2"}, BOLD = {"zV2"}}, {zT1 = 15, zV2 = 12}, s)
eq("retrô: corpo Jersey 10", rf.zV2.fontFamily, "Jersey 10")
eq("retrô: corpo maior", rf.zV2.fontSize, 14)
eq("retrô: sem negrito", rf.zV2.fontStyle, "")

-- ficha vazia não quebra
local e = newSheet()
FFD.recalcNow(e)
eq("vazia: resumo", e.c_jobsResumo, "Sem job — adicione na aba Jobs")
mlog("INFO fim")
'''


def static_check():
    """Nomes usados como self.X nos scripts/eventos existem no form?"""
    ok = True
    for path in sorted(glob.glob(os.path.join(PLUGIN, "*.lfm"))):
        src = open(path, encoding="utf-8").read()
        names = set(re.findall(r'\sname="(\w+)"', src))
        used = set(re.findall(r'self\.(\w+)', src))
        methods = set(re.findall(r'function self[:.](\w+)', src)) | {"theme", "_ffdTabs", "_ffdActiveTab", "_ffdSheet",
                                                                    "_ffdRefresh", "_ffdAfterTheme"}
        missing = sorted(u for u in used - names - methods if not u.startswith("_"))
        dyn = {"zCj", "zCjB"}
        missing = [m for m in missing if m not in dyn]
        if missing:
            ok = False
            print("FALTANDO em %s: %s" % (os.path.basename(path), ", ".join(missing)))
    print("checagem estática:", "ok" if ok else "FALHOU")
    return ok


if __name__ == "__main__":
    main()
