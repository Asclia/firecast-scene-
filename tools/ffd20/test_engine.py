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
function NDB.createChildNode(list, name)
  local n = newNode(list, name)
  table.insert(list.__children, n)
  return n
end
function NDB.deleteNode(n)
  local p = n.__parent
  for i, c in ipairs(p.__children) do if c == n then table.remove(p.__children, i) break end end
end
function NDB.getRoot(n) while n.__parent ~= nil do n = n.__parent end return n end
function NDB.getParent(n) return n.__parent end
function NDB.beginUpdate() end
function NDB.endUpdate() end

-- listas da ficha são criadas sob demanda (como no Firecast)
LISTS = {jobs=1, habilidades=1, limites=1, pericias=1, ataques=1, magias=1, armaduras=1, itens=1, materia=1, efeitos=1, companheiros=1}
function newSheet()
  local s = NDB.newRoot()
  return setmetatable(s, {__index = function(t, k)
    if LISTS[k] then local l = newNode(t, k); rawset(t, k, l); return l end
    return nil
  end})
end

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
eq("perícias padrão", #NDB.getChildNodes(s.pericias), #FFD.DEFAULT_SKILLS)
s.INTbase = 16; s.INTracial = 2; s.DESbase = 14; s.CONbase = 12
local j = NDB.createChildNode(s.jobs, "item")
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
local sj = NDB.createChildNode(s.jobs, "item")
sj.nome = "Mago Branco"; sj.subjob = true; sj.conj = "completo"; sj.atrConj = "SAB"; sj.mpTabela = 2
s.SABbase = 14
FFD.recalcNow(s)
eq("sub job nível 2", sj.c_nivel, 2)
eq("nível não muda com sub job", s.c_nivel, 5)
eq("sub job bônus MP metade (Sab 14, 1º → 1 → 0)", sj.c_bonusMP, 0)
eq("MP com sub", s.c_mpMax, 16)

-- magia
local m = NDB.createChildNode(s.magias, "item")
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
local a = NDB.createChildNode(s.armaduras, "item")
a.nome = "Gibão"; a.equipado = true; a.bonus = 3; a.falha = 20; a.maxDes = 4; a.pen = 1; a.categoria = "leve"; a.peso = 10
FFD.recalcNow(s)
eq("CA com armadura", s.c_ca, 15)
eq("falha 20%", s.c_falha, 20)
MOCK.rollQueue = {10}
FFD.castSpell(s, m)
eq("falhou mas gastou MP", s.mpAtual, 10)

-- silêncio
local ef = FFD.addStatus(s, 17)
eq("preset 17 é Silenced", ef.nome, "Silenced (Silêncio)")
FFD.recalcNow(s)
eq("silenciado", s.c_silencio, "1")
FFD.castSpell(s, m)
eq("silenciado não gasta", s.mpAtual, 10)
NDB.deleteNode(ef)

-- Haste: +1 ataque e ataque extra
local h = FFD.addStatus(s, 1)
FFD.recalcNow(s)
eq("CA com Haste (esquiva)", s.c_ca, 16)
eq("surpreso perde esquiva e Des", s.c_caSurpreso, 13)

-- ataque
s.FORbase = 12
local at = NDB.createChildNode(s.ataques, "item")
at.nome = "Cajado"; at.tipo = "corpo"; at.danoDados = "1d6"; at.critMult = 2
FFD.recalcNow(s)
eq("ataque BBA2+For1+Haste1", at.c_atq, 4)
eq("lista com ataque extra", at.c_atqLista, "4,4")
s.caAlvo = 15
MOCK.rollQueue = {20, 3, 12, 4}  -- ameaça, dano, confirma (12+4=16 ≥ 15), crítico
FFD.attack(s, at, false)
eq("multiplyDice", FFD.multiplyDice("1d8+2", 3), "3d8+6")
NDB.deleteNode(h)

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
local c = FFD.addStatus(s, 16)
FFD.recalcNow(s)
eq("Cursed bloqueia", s.c_lbState, "bloqueado")
NDB.deleteNode(c)

-- Doom e próxima rodada
MOCK.rollQueue = {1, 1}
local d = FFD.addStatus(s, 15)
eq("Doom 2d4 = 2", d.duracao, 2)
local p = FFD.addStatus(s, 11)  -- Poisoned 1d6
MOCK.rollQueue = {3}
local before = tonumber(s.pvAtual)
FFD.nextRound(s)
eq("veneno 3", tonumber(s.pvAtual), before - 3)
eq("Doom 1", d.duracao, 1)
MOCK.rollQueue = {2}
FFD.nextRound(s)
eq("Doom acabou", d.ativo, false)
eq("rodada 2", s.rodada, 2)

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
local it = NDB.createChildNode(s.itens, "item")
it.nome = "Ether"; it.qtd = 2; it.efeito = "1d4+3"; it.efeitoAlvo = "mp"
s.mpAtual = 1
MOCK.rollQueue = {2}
FFD.useItem(s, it)
eq("ether +5 MP", s.mpAtual, 6)
eq("ether consumido", it.qtd, 1)

-- habilidades: espaços equipados (Freelancer)
s.espacos = 2
for i = 1, 3 do local hb = NDB.createChildNode(s.habilidades, "item"); hb.tipo = "classe"; hb.equipada = true end
local ft = NDB.createChildNode(s.habilidades, "item"); ft.tipo = "talento"
FFD.recalcNow(s)
eq("espaços 3/2", s.c_espTxt, "3 / 2")
eq("excesso", s.c_espExcesso, "1")
eq("talentos 1/3", s.c_talTxt, "1 / 3")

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
eq("título fonte", form.zT2.fontFamily, "Barlow Condensed")
eq("form claro", form.theme, "light")
s.th_texto = 120
FFD.applyTheme(form, {T = {"zT2"}}, {zT2 = 15}, s)
eq("texto 120%", form.zT2.fontSize, 18)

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
