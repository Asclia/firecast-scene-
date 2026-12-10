#!/usr/bin/env python3
"""
Executa os forms COMPILADOS da Ficha FFd20 (output/rdkObjs/*.lfm.lua, gerados
pelo `rdk c`) contra um GUI simulado: liga uma ficha, dispara todos os
eventos (cliques, dataLinks, abas, ordenação, troca de tema) e acusa erros
de execução nos scripts.

  python3 tools/ffd20/test_forms.py <pasta rdkObjs>
"""
import os
import sys
import glob

from lupa import lua54

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PLUGIN = os.path.join(ROOT, "plugins", "FFd20_Sheet")

sys.path.insert(0, HERE)
import test_engine  # noqa: E402  (reaproveita o SDK simulado)

GUI_MOCK = r'''
GUI = {}
function GUI.fromHandle(h) return h end
function _gui_assignInitialParentForForm() end
function lfm_setPropAsString(o, k, v) o._props[k] = v end
ALL = {}
local objMeta = {}
objMeta.__index = function(t, k)
  if type(k) == "string" then
    if k == "addEventListener" then
      return function(self, name, fn) self._ev[name] = self._ev[name] or {}; table.insert(self._ev[name], fn); return #self._ev[name] end
    end
    if k == "append" then
      return function(self)
        local s = FORM_SHEET[self] or SHEET
        local list = FFD.listNode(s, self._props.field)
        local n = NDB.createChildNode(list, "item")
        for _, fn in ipairs(self._ev.onItemAdded or {}) do fn(n, nil) end
        return n
      end
    end
    if k:match("^set%u") then
      local prop = k:sub(4, 4):lower() .. k:sub(5)
      return function(self, v) self._props[prop] = v end
    end
    if k:match("^get%u") then
      local prop = k:sub(4, 4):lower() .. k:sub(5)
      return function(self) return self._props[prop] end
    end
    if k == "destroy" or k == "beginUpdate" or k == "endUpdate" or k == "show" or k == "close" or k == "sort"
       or k == "dropDown" or k == "_oldLFMDestroy" then
      return function() end
    end
    return t._props[k]
  end
end
function _obj_newObject(kind)
  local o = setmetatable({_kind = kind, _ev = {}, _props = {}}, objMeta)
  ALL[#ALL + 1] = o
  return o
end

local loaded = {}
function require(name)
  if name == "rrpgObjs.lua" then return {beginObjectsLoading = function() end, endObjectsLoading = function() end} end
  if name == "utils.lua" then return {tryFinally = function(a, b) a(); b() end} end
  return true
end
utils = {compareStringPtBr = function(a, b) a, b = tostring(a or ""), tostring(b or ""); if a < b then return -1 elseif a > b then return 1 end return 0 end}
Firecast.registrarForm = function() end
Firecast.registrarDataType = function() end
OBSERVERS = {}
function NDB.newObserver(n) local o = {enabled = true, node = n}; OBSERVERS[#OBSERVERS + 1] = o; return o end
FORM_SHEET = setmetatable({}, {__mode = "k"})

function fire(o, name, ...)
  local ok_all = true
  for _, fn in ipairs(o._ev[name] or {}) do
    local ok, err = pcall(fn, ...)
    if not ok then mlog("FAIL evento " .. name .. " em " .. tostring(o._props.name) .. ": " .. tostring(err)); ok_all = false end
  end
  return ok_all
end
'''

DRIVER = r'''
local function count(prefix) local n = 0 for _, l in ipairs(MOCK.log) do if l:sub(1, #prefix) == prefix then n = n + 1 end end return n end

-- ficha principal
SHEET = newSheet()
local first = #ALL + 1
local form = newfrmFFd20()
local last = #ALL
form:setNodeObject(SHEET)
fire(form, "onScopeNodeChanged")
fire(form, "onNodeReady")
MOCK.runTimers()
mlog("INFO ficha ligada: " .. #NDB.getChildNodes(SHEET.pericias) .. " perícias semeadas; tema " .. tostring(SHEET.th_preset))
assert(form._ffdTabs and form._ffdTabs[1].label ~= nil, "abas não resolvidas")

-- um job e alguns itens via recordList:append
local function lst(name) return form[name] end
local j = lst("lstJobs"):append(); j.nome = "Mago Vermelho"; j.nivel = 6; j.conj = "seis"; j.atrConj = "CAR"; j.mpTabela = 10
for _, n in ipairs({"lstAtaques", "lstLimites", "lstHab", "lstFeats", "lstTracos", "lstMagias", "lstArm", "lstItens",
                    "lstMateria", "lstMagicos", "lstComp"}) do
  local node = lst(n):append(); node.nome = "Teste " .. n
end
-- companheiro selecionado: o dataScopeBox passa a apontar para ele
local comp = NDB.getChildNodes(SHEET.companheiros)[1]
form.lstComp.selectedNode = comp
fire(form.lstComp, "onSelect")
if form.boxComp.node ~= comp or form.boxComp.visible ~= true then mlog("FAIL seleção do companheiro") end
FORM_SHEET[form.lstCompAtq] = comp
FORM_SHEET[form.lstCompPer] = comp
local catk = form.lstCompAtq:append(); catk.nome = "Garra"; catk.danoDados = "1d6"
form.lstCompPer:append().nome = "Percepção"
comp.FOR = 16; comp.pvMax = 30
SHEET.CARbase = 16
OBSERVERS[#OBSERVERS].onDeepChanged(SHEET, "CARbase")
MOCK.runTimers()
mlog("INFO c_mpMax=" .. tostring(SHEET.c_mpMax) .. " c_jobsResumo=" .. tostring(SHEET.c_jobsResumo))

-- todos os eventos de todos os controles do form principal
MOCK.input = "3"
for i = first, last do
  local o = ALL[i]
  for name, _ in pairs(o._ev) do
    if name == "onClick" then fire(o, name, {})
    elseif name == "onChange" then fire(o, name, nil, nil, nil)
    elseif name == "onCompare" then
      local a, b = NDB.createChildNode(FFD.listNode(SHEET, "magias"), "item"), NDB.createChildNode(FFD.listNode(SHEET, "magias"), "item")
      a.nivel = 2; b.nivel = 1; fire(o, name, a, b); NDB.deleteNode(a); NDB.deleteNode(b)
    end
  end
  MOCK.runTimers()
end

-- abas
for _, t in ipairs(form._ffdTabs) do FFD.selectTab(form, t.id) end
SHEET.th_ocultar_magia = true
FFD.selectTab(form, "magia")
OBSERVERS[#OBSERVERS].onDeepChanged(SHEET, "th_ocultar_magia")
MOCK.runTimers()
if form._ffdActiveTab ~= "geral" then mlog("FAIL aba escondida continuou ativa") end
if form.tab_magia.visible ~= false then mlog("FAIL aba magia deveria sumir") end

-- temas
for _, t in ipairs(FFD.THEMES) do
  FFD.loadPreset(SHEET, t.id)
  OBSERVERS[#OBSERVERS].onDeepChanged(SHEET, "th_preset")
  MOCK.runTimers()
end
SHEET.th_zoom = 150
OBSERVERS[#OBSERVERS].onDeepChanged(SHEET, "th_zoom")
MOCK.runTimers()
if form.root.scale ~= 1.5 then mlog("FAIL zoom: " .. tostring(form.root.scale)) end

form.lstComp.selectedNode = nil
fire(form.lstComp, "onEndEnumeration")
if form.lstComp.selectedNode == nil then mlog("FAIL primeiro companheiro não foi selecionado") end
SHEET.opcPV = "rolado"
FFD.recalcNow(SHEET)

-- forms dos itens
local items = {
  {newfrmFFJob, "jobs"}, {newfrmFFPericia, "pericias"}, {newfrmFFAtaque, "ataques"}, {newfrmFFMagia, "magias"},
  {newfrmFFHab, "habClasse"}, {newfrmFFFeat, "feats"}, {newfrmFFTraco, "racas"}, {newfrmFFLimite, "limites"},
  {newfrmFFArmadura, "armaduras"}, {newfrmFFItem, "itens"}, {newfrmFFMateria, "materia"}, {newfrmFFItemMag, "itensMagicos"},
  {newfrmFFCompSel, "companheiros"}, {newfrmFFCompAtaque, "ataques", comp}, {newfrmFFCompPericia, "pericias", comp},
}
for _, it in ipairs(items) do
  local f0 = #ALL + 1
  local f = it[1]()
  local f1 = #ALL
  local node = NDB.createChildNode(FFD.listNode(it[3] or SHEET, it[2]), "item")
  node.nome = "Item"; node.origem = "Mago Vermelho"; node.nivel = 1
  f:setNodeObject(node)
  fire(f, "onScopeNodeChanged"); fire(f, "onNodeReady")
  if f._ffdSheet ~= SHEET then mlog("FAIL " .. it[2] .. " não achou a raiz") end
  MOCK.answer = false
  for i = f0, f1 do
    local o = ALL[i]
    for name, _ in pairs(o._ev) do
      if name == "onClick" then fire(o, name, {})
      elseif name == "onChange" then fire(o, name, nil, nil, nil) end
    end
    MOCK.runTimers()
  end
  MOCK.answer = nil
  if it[2] == "jobs" and f.zRol.visible ~= true then mlog("FAIL DV rolados deveria aparecer no modo rolado") end
  -- repinta pelo registro (troca de tema depois do form existir) e atualiza pelo recálculo
  FFD.rethemeChildren(SHEET)
  FFD.refreshChildren(SHEET)
end

mlog("INFO forms ok; mensagens no chat: " .. count("CHAT") .. ", rolagens: " .. count("ROLL"))
'''


def main():
    objs = sys.argv[1] if len(sys.argv) > 1 else None
    if not objs or not os.path.isdir(objs):
        print("uso: test_forms.py <pasta output/rdkObjs>")
        sys.exit(2)
    lua = lua54.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(test_engine.MOCK)
    for f in ["ffd20.lua", "ffd20_calc.lua", "ffd20_roll.lua", "ffd20_theme.lua"]:
        lua.execute(open(os.path.join(PLUGIN, f), encoding="utf-8").read())
    lua.execute(GUI_MOCK)
    for path in sorted(glob.glob(os.path.join(objs, "*.lfm.lua"))):
        lua.execute(open(path, encoding="utf-8").read())
    try:
        lua.execute(DRIVER)
    except Exception as e:  # erro fora de pcall
        print("ERRO:", e)
    log = list(lua.eval("MOCK.log").values())
    fails = [l for l in log if l.startswith(("FAIL", "LOGE"))]
    for l in log:
        if l.startswith(("FAIL", "LOGE", "INFO")):
            print("  ", l)
    print("%d falhas" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
