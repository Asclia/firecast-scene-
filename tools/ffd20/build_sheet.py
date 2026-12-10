#!/usr/bin/env python3
"""
Gera os .lfm da Ficha FFd20 (plugins/FFd20_Sheet) a partir de um layout
absoluto descrito aqui em Python, e uma prévia PNG aproximada do layout.

Cada controle visual recebe um "papel" (painel, título, campo, botão...)
e um nome único; o gerador escreve no <script> de cada form as tabelas
ROLES e SIZES que o ffd20_theme.lua usa para pintar a ficha em tempo real.

Uso:  python3 tools/ffd20/build_sheet.py [--preview saida.png]
"""

import os
import re
import sys
from collections import defaultdict
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLUGIN = os.path.join(ROOT, "plugins", "FFd20_Sheet")
DATATYPE = "MikashiNomura.FFd20.Ficha"

W = 1080          # largura lógica da ficha
PAGE_Y = 206      # onde começam as páginas das abas

# ----------------------------------------------------------------------------
# Listas lidas do motor Lua (para não divergir)
# ----------------------------------------------------------------------------

LUA = open(os.path.join(PLUGIN, "ffd20.lua"), encoding="utf-8").read()


def lua_block(name):
    m = re.search(r"FFD\.%s = \{(.*?)\n\};" % name, LUA, re.S)
    return m.group(1)


ELEMENTS = re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)",\s*cor = "(#\w+)"\}', lua_block("ELEMENTS"))
BONUS_TYPES = re.findall(r'"([^"]+)"', re.search(r"FFD\.BONUS_TYPES = \{(.*?)\};", LUA, re.S).group(1))
HAB_LISTS = {k: re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)"\}', v)
             for k, v in re.findall(r'\n\t(\w+) = \{(.*?)\n\t\},', lua_block("HAB_LISTS"), re.S)}
FEAT_FONTES = re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)"\}', lua_block("FEAT_FONTES"))
MAGIC_SLOTS = re.findall(r'\{id = "(\w*)",\s*nome = "([^"]+)"\}', lua_block("MAGIC_SLOTS"))
BUFF_TARGETS = re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)"\}', lua_block("BUFF_TARGETS"))
SIZES_L = re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)"', lua_block("SIZES"))
AFF = ["fogo", "gelo", "vento", "terra", "raio", "agua", "sagrado", "sombra"]
AFF_ITEMS = ["normal", "fraqueza ×1,5", "forte ×0,5", "imune", "absorve"]
ELEM = {e[0]: e for e in ELEMENTS}

THEME_LUA = open(os.path.join(PLUGIN, "ffd20_theme.lua"), encoding="utf-8").read()
THEME_KEYS = re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)"\}', re.search(r"FFD\.THEME_KEYS = \{(.*?)\n\};", THEME_LUA, re.S).group(1))
THEMES = re.findall(r'\{id = "(\w+)", nome = "([^"]+)",', re.search(r"FFD\.THEMES = \{(.*?)\n\};", THEME_LUA, re.S).group(1))
FONTS = re.findall(r'\{id = "(\w+)",\s*nome = "([^"]+)",\s*title', THEME_LUA)

# cores do tema padrão (só para a prévia PNG)
_PV_ID = os.environ.get("FFD_PREVIEW_THEME", "cristal")
PREVIEW = dict(re.findall(r'(\w+) = "(#[0-9A-Fa-f]{6})"',
                          re.search(r'\{id = "%s",(.*?)\},' % _PV_ID, THEME_LUA.split("FFD.THEMES = {")[1], re.S).group(1)))


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lua_list(items):
    return "{" + ", ".join(lua_str(i) for i in items) + "}"


def attr(v):
    return escape(str(v), {'"': "&quot;"})


# ----------------------------------------------------------------------------
# Construtor de forms
# ----------------------------------------------------------------------------

class Form:
    def __init__(self, name, kind="item", width=None, height=None, title=None):
        self.name = name
        self.kind = kind
        self.width = width
        self.height = height
        self.title = title
        self.out = []
        self.roles = defaultdict(list)
        self.sizes = {}
        self.n = 0
        self.depth = 2
        self.origin = [(0, 0)]
        self.prev = []           # (tipo, x, y, w, h, papel, texto, extra)
        self.scripts = []
        self.events = []
        self.lists = []

    # ---- básicos ----
    def nm(self, role):
        self.n += 1
        return "z%s%d" % (role, self.n)

    def emit(self, s):
        self.out.append("  " * self.depth + s)

    def abs(self, x, y):
        ox, oy = self.origin[-1]
        return ox + x, oy + y

    def reg(self, role, name, size=None):
        self.roles[role].append(name)
        if size is not None:
            self.sizes[name] = size

    def pv(self, kind, x, y, w, h, role, text="", **extra):
        ax, ay = self.abs(x, y)
        self.prev.append((kind, ax, ay, w, h, role, text, extra))

    @staticmethod
    def attrs(d):
        return " ".join('%s="%s"' % (k, attr(v)) for k, v in d.items() if v is not None)

    def tag(self, tag, d, body=None, children=None):
        if body is None and children is None:
            self.emit("<%s %s/>" % (tag, self.attrs(d)))
        else:
            self.emit("<%s %s>" % (tag, self.attrs(d)))
            self.depth += 1
            if body:
                for ev, code in body:
                    self.event(ev, code)
            if children:
                children()
            self.depth -= 1
            self.emit("</%s>" % tag)

    def event(self, name, code):
        self.emit('<event name="%s"><![CDATA[%s]]></event>' % (name, code))

    # ---- containers ----
    def group(self, x, y, w, h, name=None, visible=True, tag="layout"):
        f = self

        class G:
            def __enter__(s):
                d = {"name": name, "left": x, "top": y, "width": w, "height": h}
                if not visible:
                    d["visible"] = "false"
                f.emit("<%s %s>" % (tag, f.attrs(d)))
                f.depth += 1
                ax, ay = f.abs(x, y)
                f.origin.append((ax, ay))
                f.prev.append(("group_start", ax, ay, w, h, name, "", {"visible": visible}))
                return s

            def __exit__(s, *a):
                f.origin.pop()
                f.depth -= 1
                f.emit("</%s>" % tag)
                f.prev.append(("group_end", 0, 0, 0, 0, name, "", {}))

        return G()

    # ---- peças visuais ----
    def panel(self, x, y, w, h, title=None, role="P", gloss=True, right=None):
        n = self.nm(role)
        self.reg(role, n)
        self.tag("rectangle", {"name": n, "left": x, "top": y, "width": w, "height": h, "color": "#1B2A78",
                               "strokeColor": "#E8ECF8", "strokeSize": 2, "xradius": 6, "yradius": 6,
                               "cornerType": "round", "hitTest": "false"})
        self.pv("rect", x, y, w, h, role)
        if gloss:
            g = self.nm("G")
            self.reg("G", g)
            gh = min(h // 2, 46)
            self.tag("image", {"name": g, "left": x + 2, "top": y + 2, "width": w - 4, "height": gh,
                               "src": "/images/gloss.png", "style": "stretch", "hitTest": "false", "opacity": 0.18})
            self.pv("gloss", x + 2, y + 2, w - 4, gh, "G")
        if title:
            self.title_(x + 12, y + 6, w - 24 - (right or 0), title)
            r = self.nm("R")
            self.reg("R", r)
            self.tag("horzLine", {"name": r, "left": x + 10, "top": y + 30, "width": w - 20, "strokeColor": "#8C9BE0", "strokeSize": 1})
            self.pv("line", x + 10, y + 30, w - 20, 1, "R")
        return x + 12, y + (38 if title else 10)

    def subpanel(self, x, y, w, h):
        n = self.nm("Q")
        self.reg("Q", n)
        self.tag("rectangle", {"name": n, "left": x, "top": y, "width": w, "height": h, "color": "#22307E",
                               "strokeColor": "#5A6BC0", "strokeSize": 1, "xradius": 4, "yradius": 4,
                               "cornerType": "round", "hitTest": "false"})
        self.pv("rect", x, y, w, h, "Q")

    def title_(self, x, y, w, text, size=15):
        n = self.nm("T")
        self.reg("T", n, size)
        self.tag("label", {"name": n, "left": x, "top": y, "width": w, "height": 22, "text": text,
                           "fontSize": size, "fontFamily": "Marcellus SC", "fontColor": "#FFE7A3",
                           "textTrimming": "none", "wordWrap": "false", "hitTest": "false"})
        self.pv("text", x, y, w, 22, "T", text, size=size)
        return n

    def label(self, x, y, w, text=None, field=None, role="C", size=11, h=None, align="leading", hint=None,
              onclick=None, name=None, bold=False, wrap=False, vert=None):
        n = name or self.nm(role)
        self.reg(role, n, size)
        if bold:
            self.reg("BOLD", n)
        h = h or (size + 8)
        d = {"name": n, "left": x, "top": y, "width": w, "height": h, "text": text, "field": field,
             "fontSize": size, "horzTextAlign": align, "vertTextAlign": vert or "center",
             "textTrimming": "character" if not wrap else None, "wordWrap": "true" if wrap else "false",
             "hint": hint, "fontStyle": "bold" if bold else None, "hitTest": "true" if (onclick or hint) else "false"}
        if onclick:
            d["cursor"] = "handPoint"
        self.tag("label", d, body=[("onClick", onclick)] if onclick else None)
        self.pv("text", x, y, w, h, role, text if text is not None else "{%s}" % field, size=size, align=align, click=bool(onclick))
        return n

    def cap(self, x, y, w, text, align="leading", size=11, role="C", **k):
        return self.label(x, y, w, text=text, role=role, size=size, align=align, **k)

    def val(self, x, y, w, field, size=14, align="leading", role="V", **k):
        return self.label(x, y, w, field=field, role=role, size=size, align=align, **k)

    def big(self, x, y, w, field, size=24, align="center", **k):
        return self.label(x, y, w, field=field, role="X", size=size, align=align, h=size + 10, **k)

    def field(self, x, y, w, field, h=24, kind="text", align="leading", prompt=None, size=13, name=None, hint=None, readonly=False):
        r = self.nm("F")
        self.reg("F", r)
        self.tag("rectangle", {"name": r, "left": x, "top": y, "width": w, "height": h, "color": "#0F1A55",
                               "strokeColor": "#5A6BC0", "strokeSize": 1, "xradius": 3, "yradius": 3,
                               "cornerType": "round", "hitTest": "false"})
        n = name or self.nm("E")
        self.reg("E", n, size)
        self.tag("edit", {"name": n, "left": x + 3, "top": y + 1, "width": w - 6, "height": h - 2, "field": field,
                          "transparent": "true", "fontSize": size, "horzTextAlign": align,
                          "type": kind if kind != "text" else None, "textPrompt": prompt, "hint": hint,
                          "readOnly": "true" if readonly else None})
        self.pv("field", x, y, w, h, "F", prompt or "", align=align)
        return n

    def num(self, x, y, w, field, h=24, size=13, prompt=None, hint=None, name=None, kind="number"):
        return self.field(x, y, w, field, h=h, kind=kind, align="center", size=size, prompt=prompt, hint=hint, name=name)

    def combo(self, x, y, w, field, items, values=None, h=24, size=13, name=None, hint=None, onchange=None):
        r = self.nm("F")
        self.reg("F", r)
        self.tag("rectangle", {"name": r, "left": x, "top": y, "width": w, "height": h, "color": "#0F1A55",
                               "strokeColor": "#5A6BC0", "strokeSize": 1, "xradius": 3, "yradius": 3,
                               "cornerType": "round", "hitTest": "false"})
        n = name or self.nm("E")
        self.reg("E", n, size)
        d = {"name": n, "left": x + 2, "top": y + 1, "width": w - 4, "height": h - 2, "field": field,
             "items": lua_list(items), "values": lua_list(values) if values else None,
             "transparent": "true", "fontSize": size, "hint": hint}
        self.tag("comboBox", d, body=[("onChange", onchange)] if onchange else None)
        self.pv("field", x, y, w, h, "F", items[0] if items else "", combo=True)
        return n

    def check(self, x, y, w, field, text="", h=22, size=12, hint=None, name=None):
        n = name or self.nm("CHK")
        self.reg("CHK", n, size)
        self.tag("checkBox", {"name": n, "left": x, "top": y, "width": w, "height": h, "field": field,
                              "text": text, "fontSize": size, "hint": hint})
        self.pv("check", x, y, w, h, "CHK", text)
        return n

    def button(self, x, y, w, text, code, h=26, kind="K", size=13, hint=None, name=None):
        r = name or self.nm(kind)
        self.reg(kind, r)
        self.tag("rectangle", {"name": r, "left": x, "top": y, "width": w, "height": h,
                               "color": "#F2C14E" if kind == "B" else "#FFFFFF0A",
                               "strokeColor": "#F2C14E" if kind == "B" else "#8C9BE0", "strokeSize": 1,
                               "xradius": 3, "yradius": 3, "cornerType": "round", "cursor": "handPoint",
                               "hint": hint}, body=[("onClick", code)])
        t = self.nm(kind + "T")
        self.reg(kind + "T", t, size)
        self.tag("label", {"name": t, "left": x, "top": y, "width": w, "height": h, "text": text, "fontSize": size,
                           "horzTextAlign": "center", "vertTextAlign": "center", "hitTest": "false",
                           "wordWrap": "false", "textTrimming": "none"})
        self.pv("button", x, y, w, h, kind, text)
        return r

    def bar(self, x, y, w, h, field, fmax, role):
        t = self.nm("TRK")
        self.reg("TRK", t)
        self.tag("rectangle", {"name": t, "left": x, "top": y, "width": w, "height": h, "color": "#0A1240",
                               "strokeColor": "#5A6BC0", "strokeSize": 1, "xradius": 2, "yradius": 2,
                               "cornerType": "round", "hitTest": "false"})
        n = self.nm(role)
        self.reg(role, n)
        self.tag("progressBar", {"name": n, "left": x + 2, "top": y + 2, "width": w - 4, "height": h - 4,
                                 "field": field, "fieldMax": fmax, "color": "#4CC46B", "colorMode": "hl",
                                 "mouseGlow": "false", "hitTest": "false"})
        self.pv("bar", x, y, w, h, role)
        return n

    def icon(self, x, y, w, h, data):
        n = self.nm("ICO")
        self.reg("ICO", n)
        self.tag("path", {"name": n, "left": x, "top": y, "width": w, "height": h, "data": data, "mode": "fit",
                          "color": "#F4F6FF", "hitTest": "false"})
        self.pv("stripe", x, y, w, h, "ICO", color="#A9B4E6")

    def text_editor(self, x, y, w, h, field, size=13, name=None):
        r = self.nm("F")
        self.reg("F", r)
        self.tag("rectangle", {"name": r, "left": x, "top": y, "width": w, "height": h, "color": "#0F1A55",
                               "strokeColor": "#5A6BC0", "strokeSize": 1, "xradius": 3, "yradius": 3,
                               "cornerType": "round", "hitTest": "false"})
        n = name or self.nm("E")
        self.reg("E", n, size)
        self.tag("textEditor", {"name": n, "left": x + 3, "top": y + 3, "width": w - 6, "height": h - 6,
                                "field": field, "transparent": "true", "fontSize": size})
        self.pv("field", x, y, w, h, "F", "")
        return n

    def rich(self, x, y, w, h, field):
        n = self.nm("RICH")
        self.reg("RICH", n)
        self.tag("richEdit", {"name": n, "left": x, "top": y, "width": w, "height": h, "field": field,
                              "backgroundColor": "#0F1A55", "defaultFontColor": "#F4F6FF", "defaultFontSize": 13,
                              "showToolbar": "true"})
        self.pv("field", x, y, w, h, "F", "texto rico")
        return n

    def color(self, x, y, w, field, h=24, hint=None):
        n = self.nm("CC")
        self.tag("colorComboBox", {"name": n, "left": x, "top": y, "width": w, "height": h, "field": field,
                                   "useAlpha": "false", "hint": hint})
        self.pv("color", x, y, w, h, "CC")
        return n

    def swatch(self, x, y, w, h, name, code, color="#888888"):
        """Amostra de cor clicável (o colorComboBox não abria no Firecast)."""
        self.tag("rectangle", {"name": name, "left": x, "top": y, "width": w, "height": h, "color": color,
                               "strokeColor": "#FFFFFF80", "strokeSize": 1, "xradius": 3, "yradius": 3,
                               "cornerType": "round", "cursor": "handPoint", "hint": "Escolher cor"},
                 body=[("onClick", code)])
        self.pv("color", x, y, w, h, "CC")
        return name

    def stripe(self, x, y, w, h, color="#888888", name=None):
        n = name or self.nm("S")
        self.tag("rectangle", {"name": n, "left": x, "top": y, "width": w, "height": h, "color": color,
                               "strokeSize": 0, "xradius": 2, "yradius": 2, "cornerType": "round", "hitTest": "false"})
        self.pv("stripe", x, y, w, h, "S", color=color)
        return n

    def image(self, x, y, w, h, field, name=None, editable=True):
        r = self.nm("F")
        self.reg("F", r)
        self.tag("rectangle", {"name": r, "left": x, "top": y, "width": w, "height": h, "color": "#0F1A55",
                               "strokeColor": "#5A6BC0", "strokeSize": 1, "xradius": 4, "yradius": 4,
                               "cornerType": "round", "hitTest": "false"})
        n = name or self.nm("IMG")
        self.tag("image", {"name": n, "left": x + 2, "top": y + 2, "width": w - 4, "height": h - 4, "field": field,
                           "editable": "true" if editable else "false", "style": "autoFit", "animate": "true"})
        self.pv("field", x, y, w, h, "F", "imagem")
        return n

    def record_list(self, x, y, w, h, field, template, layout="vertical", sort=None, name=None, item_form=None,
                    onselect=None, onend=None):
        n = name or self.nm("L")
        ev = []
        if sort:
            ev.append(("onCompare", sort))
        if onselect:
            ev.append(("onSelect", onselect))
        if onend:
            ev.append(("onEndEnumeration", onend))
        ev.append(("onItemAdded", "self:_ffdListChanged();"))
        ev.append(("onItemRemoved", "self:_ffdListChanged();"))
        self.tag("recordList", {"name": n, "left": x, "top": y, "width": w, "height": h, "field": field,
                                "templateForm": template, "layout": layout, "autoHeight": "false",
                                "minQt": 0, "selectable": "true" if onselect else "false"}, body=ev)
        self.pv("list", x, y, w, h, "L", template, form=item_form, layout=layout)
        self.lists.append(n)
        return n

    def popup(self, name, w, h, build, title=None):
        """Popup com painel próprio. build(f) desenha o conteúdo em coordenadas locais."""
        self.emit('<popup %s>' % self.attrs({"name": name, "width": w, "height": h, "backOpacity": "0.35",
                                            "drawContainer": "false"}))
        self.depth += 1
        saved_prev = self.prev
        self.prev = []
        self.origin.append((0, 0))
        self.panel(0, 0, w, h, title=title)
        build(self)
        self.origin.pop()
        self.popups_prev = getattr(self, "popups_prev", {})
        self.popups_prev[name] = (w, h, self.prev)
        self.prev = saved_prev
        self.depth -= 1
        self.emit("</popup>")

    def datalink(self, fields, code, defaults=None):
        d = {"fields": lua_list(fields)} if len(fields) > 1 else {"field": fields[0]}
        if defaults:
            d["defaultValues" if len(fields) > 1 else "defaultValue"] = lua_list(defaults) if len(fields) > 1 else defaults[0]
        self.tag("dataLink", d, body=[("onChange", code)])

    # ---- saída ----
    def roles_lua(self):
        parts = []
        for role in sorted(self.roles):
            parts.append("%s = {%s}" % (role, ", ".join('"%s"' % n for n in self.roles[role])))
        sizes = ", ".join("%s = %d" % (k, v) for k, v in sorted(self.sizes.items()))
        return "local ROLES = {%s};\nlocal SIZES = {%s};" % (", ".join(parts), sizes)

    def render(self):
        d = {"name": self.name}
        if self.kind == "sheet":
            d.update({"formType": "sheetTemplate", "dataType": DATATYPE, "title": self.title, "align": "client", "theme": "dark"})
        else:
            d.update({"width": self.width, "height": self.height, "theme": "dark", "margins": "{top=2, bottom=2, left=2, right=2}"})
        head = ['<?xml version="1.0" encoding="UTF-8"?>',
                "<!-- Gerado por tools/ffd20/build_sheet.py. Edite o gerador, não este arquivo. -->",
                "<form %s>" % self.attrs(d),
                "  <script><![CDATA[",
                self.roles_lua()]
        head += self.scripts
        head.append("  ]]></script>")
        body = self.out
        tail = ['  <event name="%s"><![CDATA[%s]]></event>' % (n, c) for n, c in self.events]
        return "\n".join(head + body + tail + ["</form>", ""])


# ----------------------------------------------------------------------------
# Trechos de Lua comuns
# ----------------------------------------------------------------------------

ITEM_SCRIPT = r'''
require("ffd20.lua"); require("ffd20_calc.lua"); require("ffd20_roll.lua"); require("ffd20_theme.lua");
local root = nil;

local function attach()
	if sheet == nil then return; end;
	local r = NDB.getRoot(sheet);
	if r == root then return; end;
	if root ~= nil then FFD.unregisterItemForm(root, self); end;
	root = r;
	self._ffdSheet = r;
	FFD.registerItemForm(r, self, ROLES, SIZES);
end;

function self:_root() return root or (sheet and NDB.getRoot(sheet)); end;

-- dono de uma lista aninhada (ex.: o companheiro de um ataque de companheiro)
function self:_comp()
	local l = sheet and NDB.getParent(sheet);
	return l and NDB.getParent(l);
end;

function self:_ffdListChanged() end;

function self:_remove(what)
	local node = sheet;
	if node == nil then return; end;
	Dialogs.confirmYesNo("Remover " .. what .. "?", function(ok)
		if ok then NDB.deleteNode(node); end;
	end);
end;

function self:_jobMenu(cb, fieldName)
	if sheet == nil then return; end;
	local names = FFD.jobNames(self:_root());
	if #names == 0 then showMessage("Cadastre os jobs na aba Jobs primeiro."); return; end;
	Dialogs.choose("Origem (job)", names, function(ok, idx, txt)
		if ok and sheet ~= nil then sheet[fieldName] = names[idx] or txt; end;
	end);
end;

function self:_pop(pop, anchor)
	if sheet == nil then return; end;
	pop:setNodeObject(sheet);
	pop:show("bottom", anchor);
end;
'''

ITEM_EVENTS = [("onScopeNodeChanged", "attach();"), ("onNodeReady", "attach();")]


def job_origin(f, x, y, w, fieldname="origem", h=24):
    """Campo de origem (job) com botão que lista os jobs cadastrados."""
    f.field(x, y, w - 22, fieldname, h=h, prompt="origem")
    f.button(x + w - 20, y, 20, "", "self:_jobMenu(nil, '%s');" % fieldname, h=h, size=11, hint="Escolher entre os jobs")
    f.icon(x + w - 15, y + h // 2 - 3, 10, 6, "M 0 0 L 10 0 L 5 6 Z")


def stripe_link(f, name, field):
    f.datalink([field], 'local c = sheet and sheet.%s; if c == nil or c == "" then c = "#00000000"; end; self.%s.color = c;' % (field, name))


PALETTE_W, PALETTE_H = 12 * 30 + 20, 40 + 6 * 26 + 50


def palette(p, note, hexfield=None):
    """Paleta de cores clicáveis (o colorComboBox não abre no Firecast). Chama self:_corEscolher(cor)."""
    import colorsys
    cols, sw, sh, gap = 12, 26, 22, 4
    cores = []
    for v in (0.95, 0.80, 0.62, 0.45, 0.28):          # linhas: do claro ao escuro
        for i in range(cols - 1):
            r, g, b = colorsys.hsv_to_rgb(i / (cols - 1), 0.55 if v > 0.7 else 0.75, v)
            cores.append("#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255)))
        cores.append("#%02X%02X%02X" % ((round(v * 255),) * 3))
    cores += ["#000000", "#FFFFFF", "#05060F", "#1B2A78", "#F2C14E", "#FFE7A3",
              "#2FD6A2", "#C23B45", "#EFE2C4", "#5B2A12", "#E2557F", "#8890F0"]
    for k, c in enumerate(cores):
        p.swatch(12 + (k % cols) * (sw + gap), 40 + (k // cols) * (sh + gap), sw, sh, "pc%d" % k,
                 'self:_corEscolher("%s");' % c, color=c)
    y = 40 + ((len(cores) + cols - 1) // cols) * (sh + gap) + 6
    if hexfield:
        p.cap(12, y + 3, 60, "Código", size=11)
        p.field(72, y, 100, hexfield, prompt="#RRGGBB", size=12)
        p.cap(180, y + 3, 180, note, size=10, wrap=True, h=30)
    else:
        p.cap(12, y + 3, 350, note, size=10, wrap=True, h=30)


def item_header(f, x, y, cols):
    """Rótulos de colunas acima de uma lista: cols = [(x, w, texto, align)]"""
    for cx, cw, txt, al in cols:
        f.cap(x + cx, y, cw, txt, align=al, size=10)


# ----------------------------------------------------------------------------
# Forms das listas
# ----------------------------------------------------------------------------

FORMS = {}


def new_item(name, w, h):
    f = Form(name, width=w, height=h)
    f.scripts.append(ITEM_SCRIPT)
    f.events.extend(ITEM_EVENTS)
    FORMS[name] = f
    return f


# --- Jobs -------------------------------------------------------------------
JOB_COLS = []


def build_job():
    f = new_item("frmFFJob", 1020, 70)
    f.subpanel(0, 0, 1020, 68)
    s = f.stripe(0, 0, 6, 68, name="zStripe")
    stripe_link(f, "zStripe", "cor")
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 6
        return cx

    cx = col(46, "Cor")
    f.swatch(cx, 6, 46, 24, "zCorJob", "self:_pop(self.popCorJob, self.zCorJob);")
    stripe_link(f, "zCorJob", "cor")
    f.popup("popCorJob", PALETTE_W, PALETTE_H, lambda p: palette(p, "Cor do job: aparece em magias, habilidades e Limit Breaks.", "cor"),
            title="Cor do job")
    f.scripts.append('''
function self:_corEscolher(c)
	if sheet ~= nil then sheet.cor = c; end;
	self.popCorJob:close();
end;''')
    f.field(col(150, "Job", "leading"), 6, 150, "nome", prompt="Nome do job")
    f.num(col(42, "Nível"), 6, 42, "nivel")
    f.check(col(64, "Sub job"), 7, 64, "subjob", "sub", hint="Sub job: nível = metade do nível de personagem (mín. 1)")
    f.combo(col(78, "BBA"), 6, 78, "bba", ["Total", "¾", "½"], ["total", "34", "metade"])
    f.combo(col(58, "Fort"), 6, 58, "fort", ["boa", "ruim"], ["boa", "ruim"])
    f.combo(col(58, "Ref"), 6, 58, "ref", ["boa", "ruim"], ["boa", "ruim"])
    f.combo(col(58, "Von"), 6, 58, "von", ["boa", "ruim"], ["boa", "ruim"])
    f.combo(col(58, "DV"), 6, 58, "dv", ["d6", "d8", "d10", "d12"], ["6", "8", "10", "12"])
    f.num(col(40, "Pts"), 6, 40, "pts", hint="Pontos de perícia por nível (sem Int)")
    f.combo(col(110, "Conjuração"), 6, 110, "conj", ["—", "Completa (9º)", "Parcial (6º)", "Menor (4º)"],
            ["nenhum", "completo", "seis", "quatro"])
    f.combo(col(58, "Atrib."), 6, 58, "atrConj", ["INT", "SAB", "CAR"], ["INT", "SAB", "CAR"])
    f.num(col(52, "MP tab."), 6, 52, "mpTabela", hint="MP da tabela da classe no nível atual")
    f.button(1020 - 30, 6, 24, "×", 'self:_remove("este job");', h=24, hint="Remover")
    # linha 2
    f.val(12, 38, 360, "c_info", size=12, role="A")
    f.cap(376, 38, 26, "TR", size=10, align="trailing")
    f.val(406, 38, 96, "c_tr", size=12)
    f.cap(504, 38, 24, "PV", size=10, align="trailing")
    f.val(532, 38, 34, "c_pv", size=12)
    f.cap(568, 38, 24, "MP", size=10, align="trailing")
    f.val(596, 38, 34, "c_mp", size=12)
    f.cap(632, 38, 58, "nív. mág.", size=10, align="trailing")
    f.num(694, 38, 34, "nvMagiaManual", h=22, size=12, hint="Sobrescreve o nível máximo de magia (deixe vazio para automático)")
    # só aparece com "PV por nível: Rolado" (aba Jobs)
    with f.group(736, 36, 282, 26, name="zRol", visible=False):
        f.cap(0, 2, 70, "DV rolados", size=10, align="trailing")
        f.field(74, 2, 140, "pvRolagens", h=22, size=12, prompt="ex.: 5, 7, 3", name="zRolF")
        f.button(218, 2, 58, "Rolar", "FFD.rollHitDie(self:_root(), sheet);", h=22, size=11,
                 hint="Rola 1 dado de vida deste job e anota o resultado")
    f.scripts.append('''
self._ffdRefresh = function()
	local r = self:_root();
	if r == nil or sheet == nil then return; end;
	local rolado = FFD.S(r.c_pvRolado) == "1" and not FFD.B(sheet.subjob);
	self.zRol.visible = rolado;
	local info = FFD.S(sheet.c_rolInfo);
	self.zRolF.hint = "Um número por nível (separe com vírgula). " .. info;
	self.zRolF.fontColor = info:find("confira", 1, true) and "#FF5A4E" or FFD.themeOf(r).text;
end;''')
    JOB_COLS.extend(cols)
    return f


# --- Perícias ----------------------------------------------------------------
SKILL_W = 508


def build_skill():
    f = new_item("frmFFPericia", SKILL_W, 30)
    f.check(2, 4, 22, "classe", "", hint="Perícia de classe (+3 com 1 graduação)")
    f.field(26, 3, 196, "nome", prompt="Perícia")
    f.combo(226, 3, 56, "atr", ["FOR", "DES", "CON", "INT", "SAB", "CAR"], ["FOR", "DES", "CON", "INT", "SAB", "CAR"])
    f.num(286, 3, 40, "grad", hint="Graduações")
    f.num(330, 3, 40, "outros", hint="Outros bônus")
    f.label(374, 1, 56, field="c_totalTxt", role="X", size=17, align="center", h=28, name="zTotal",
            onclick="FFD.rollSkill(self:_root(), sheet);", hint="Rolar")
    f.label(432, 3, 16, text="", role="A", size=12, align="center", name="zFlag")
    f.button(450, 3, 26, "…", "self:_pop(self.popPer, self.zTotal);", h=24, size=12, hint="Detalhes")
    f.button(480, 3, 24, "×", 'self:_remove("esta perícia");', h=24, size=12)
    f.datalink(["treinada", "acp", "c_bloqueada"], '''
		if sheet == nil then return; end;
		local t = {};
		if FFD.B(sheet.treinada) then t[#t + 1] = "*"; end;
		if FFD.B(sheet.acp) then t[#t + 1] = "•"; end;
		self.zFlag.text = table.concat(t);
		self.zFlag.hint = (FFD.B(sheet.treinada) and "Só treinada. " or "") .. (FFD.B(sheet.acp) and "Sofre penalidade de armadura." or "");
		self.zTotal.opacity = (sheet.c_bloqueada == "1") and 0.4 or 1;''')

    def pop(p):
        p.cap(12, 38, 200, "Detalhamento", size=11)
        p.val(12, 56, 396, "c_detalhe", size=12, wrap=True, h=36)
        p.check(12, 96, 150, "treinada", "Só treinada")
        p.check(170, 96, 220, "acp", "Penalidade de armadura")
        p.cap(12, 126, 120, "Tamanho afeta", size=11)
        p.combo(132, 124, 120, "tam", ["—", "Voo", "Furtividade"], ["", "voo", "furt"])
        p.cap(12, 156, 120, "Nome (inglês)", size=11)
        p.field(132, 154, 276, "en", prompt="ex.: Acrobatics")
    f.popup("popPer", 420, 194, pop, title="Perícia")
    return f


# --- Ataques -----------------------------------------------------------------
ATK_COLS = []
TWF = [("—", ""), ("Principal −6", "m6"), ("Principal (outra leve) −4", "m4"), ("Inábil −10", "o10"),
       ("Inábil leve −8", "o8"), ("Com talento −4", "t4"), ("Com talento, leve −2", "t2")]


def build_attack():
    f = new_item("frmFFAtaque", 1020, 84)
    f.subpanel(0, 0, 1020, 82)
    f.stripe(0, 0, 6, 82, name="zStripe")
    stripe_link(f, "zStripe", "c_cor")
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 6
        return cx

    f.field(col(170, "Ataque", "leading"), 6, 170, "nome", prompt="Arma / ataque")
    f.combo(col(104, "Tipo"), 6, 104, "tipo", ["Corpo a corpo", "Distância", "Toque", "Toque dist."], ["corpo", "dist", "toque", "toqueDist"])
    f.combo(col(56, "Atq."), 6, 56, "atrAtq", ["auto", "FOR", "DES", "CON", "INT", "SAB", "CAR"], ["", "FOR", "DES", "CON", "INT", "SAB", "CAR"],
            hint="Atributo do ataque (auto: For corpo a corpo, Des à distância)")
    f.combo(col(74, "Dano"), 6, 74, "atrDano", ["auto", "For", "For ×1,5", "For ×0,5", "Des", "Car", "Int", "Sab", "nenhum"],
            ["", "FOR", "FOR15", "FOR05", "DES", "CAR", "INT", "SAB", "nenhum"], hint="Atributo no dano (Swordskills usam Car)")
    f.num(col(40, "Aprim."), 6, 40, "aprim", hint="Bônus de aprimoramento (ataque e dano)")
    f.num(col(40, "+Atq"), 6, 40, "atqOutros", hint="Outros bônus de ataque")
    f.field(col(78, "Dados"), 6, 78, "danoDados", align="center", prompt="1d8")
    f.num(col(40, "+Dano"), 6, 40, "danoOutros")
    f.combo(col(104, "Elemento"), 6, 104, "elemento", [e[1] for e in ELEMENTS], [e[0] for e in ELEMENTS])
    f.num(col(38, "Dec."), 6, 38, "critMin", prompt="20", hint="Margem de ameaça (ex.: 19 para 19–20)")
    f.num(col(38, "×"), 6, 38, "critMult", prompt="2", hint="Multiplicador de crítico")
    f.button(1020 - 120, 6, 88, "Modificar", "self:_pop(self.popAtk, self.zMore);", h=24, name="zMore",
             hint="Talentos, itens, magias, duas armas, Tiro Rápido, dano extra...")
    f.button(1020 - 30, 6, 24, "×", 'self:_remove("este ataque");', h=24)
    # linha 2
    f.button(12, 36, 84, "Atacar", "FFD.attack(self:_root(), sheet, false);", h=24, kind="B", hint="Um ataque")
    f.button(100, 36, 100, "Ataque total", "FFD.attack(self:_root(), sheet, true);", h=24, hint="Todos os ataques do turno")
    f.val(210, 36, 180, "c_atqTxt", size=16, role="A", h=24, bold=True)
    f.cap(392, 36, 40, "dano", size=10, align="trailing", h=24)
    f.val(436, 36, 250, "c_danoTxt", size=13, h=24)
    f.cap(688, 36, 46, "crítico", size=10, align="trailing", h=24)
    f.val(738, 36, 130, "c_critTxt", size=13, h=24)
    f.cap(870, 36, 70, "munição", size=10, align="trailing", h=24)
    f.num(944, 36, 50, "municao", h=24, hint="Deixe vazio se não usar munição")
    # linha 3: modificadores ligados
    f.val(12, 62, 1000, "c_modsTxt", size=11, role="C", h=18)

    def pop(p):
        # coluna 1: quantidade de ataques
        p.cap(12, 36, 220, "Ataques", size=12, role="A")
        p.check(12, 56, 230, "unico", "Ataque único (sem iterativos)")
        p.check(12, 80, 230, "naoProf", "Sem proficiência (−4)")
        p.check(12, 104, 230, "tiroRapido", "Tiro Rápido (+1 ataque, −2; à distância)")
        p.check(12, 128, 230, "tiroMultiplo", "Tiro Múltiplo (2 flechas no 1º; à distância)")
        p.cap(12, 156, 150, "Limite de iterativos", size=11)
        p.num(170, 154, 50, "limiteIter", hint="Máximo de ataques pelo BBA (vazio = todos)")
        p.cap(12, 184, 150, "Ataques extras", size=11)
        p.num(120, 182, 44, "atqExtraQtd", hint="Ex.: Rajada de Golpes, armas naturais extras")
        p.cap(166, 184, 12, "−", size=11, align="center")
        p.num(180, 182, 40, "atqExtraPen", hint="Penalidade em todos os ataques por causa dos extras")
        p.cap(12, 212, 150, "Duas armas", size=11)
        p.combo(12, 230, 208, "duasArmas", [t[0] for t in TWF], [t[1] for t in TWF])
        p.cap(12, 260, 150, "Incrementos de distância", size=11)
        p.num(170, 258, 50, "incrementos", hint="−2 por incremento depois do primeiro")
        p.cap(12, 288, 150, "Arco composto (For)", size=11)
        p.num(170, 286, 50, "composto", hint="Limite de For no dano; For menor que o limite = −2 no ataque")

        # coluna 2: bônus por fonte
        x2 = 250
        p.cap(x2, 36, 230, "Bônus por fonte", size=12, role="A")
        p.cap(x2 + 90, 56, 50, "Ataque", size=10, align="center")
        p.cap(x2 + 146, 56, 50, "Dano", size=10, align="center")
        for i, (t, a, d) in enumerate([("Talentos", "talAtq", "talDano"), ("Itens", "itAtq", "itDano"),
                                       ("Magias", "mgAtq", "mgDano")]):
            y = 74 + i * 30
            p.cap(x2, y + 3, 86, t, size=11)
            p.num(x2 + 90, y, 50, a)
            p.num(x2 + 146, y, 50, d)
        p.cap(x2, 168, 230, "Alcance / notas", size=11)
        p.field(x2, 186, 196, "alcance", prompt="ex.: 30 ft, alcance 10 ft")
        p.text_editor(x2, 216, 196, 94, "notas", size=12)

        # coluna 3: dano e crítico
        x3 = 470
        p.cap(x3, 36, 230, "Dano extra (não multiplica)", size=12, role="A")
        p.cap(x3, 58, 90, "Dados extras", size=11)
        p.field(x3 + 96, 56, 110, "danoExtra", align="center", prompt="1d6")
        p.cap(x3, 88, 90, "Precisão", size=11)
        p.field(x3 + 96, 86, 110, "precisao", align="center", prompt="ataque furtivo")
        p.cap(x3, 118, 90, "Energia", size=11)
        p.field(x3 + 96, 116, 50, "energia", align="center", prompt="1d6")
        p.combo(x3 + 150, 116, 56, "energiaEl", [e[1][:4] for e in ELEMENTS], [e[0] for e in ELEMENTS])
        p.cap(x3, 156, 230, "Crítico", size=12, role="A")
        p.cap(x3, 178, 90, "Confirmação", size=11)
        p.num(x3 + 96, 176, 50, "critConf", hint="Bônus só na rolagem de confirmação")
        p.cap(x3, 208, 90, "Dano no crítico", size=11)
        p.field(x3 + 96, 206, 110, "critExtra", align="center", prompt="ex.: 1d10")
        p.cap(x3, 240, 210, "Detalhamento do bônus", size=11)
        p.val(x3, 258, 210, "c_atqDetalhe", size=10, wrap=True, h=52)
    f.popup("popAtk", 694, 322, pop, title="Modificadores do ataque")
    ATK_COLS.extend(cols)
    return f


# --- Magias ------------------------------------------------------------------
SPELL_COLS = []


def build_spell():
    f = new_item("frmFFMagia", 1020, 32)
    f.subpanel(0, 0, 1020, 30)
    f.stripe(0, 0, 6, 30, name="zStripe")
    stripe_link(f, "zStripe", "c_cor")
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 6
        return cx

    f.num(col(36, "Nív."), 3, 36, "nivel")
    f.field(col(200, "Magia", "leading"), 3, 200, "nome", prompt="Nome da magia")
    job_origin(f, col(130, "Job", "leading"), 3, 130)
    ex = col(110, "Elemento")
    f.stripe(ex, 6, 4, 18, name="zEl")
    stripe_link(f, "zEl", "c_elCor")
    f.combo(ex + 6, 3, 104, "elemento", ["—"] + [e[1] for e in ELEMENTS[1:]], [""] + [e[0] for e in ELEMENTS[1:]])
    f.val(col(56, "Custo"), 3, 56, "c_custoTxt", size=13, align="center", h=24, role="A")
    f.num(col(40, "+MP"), 3, 40, "mpExtra", hint="MP extra (metamagia/feats). Limitado ao maior nível de magia.")
    f.val(col(56, "CD"), 3, 56, "c_cdTxt", size=13, align="center", h=24)
    f.field(col(150, "Resistência", "leading"), 3, 150, "resistencia", prompt="Von anula / nenhuma")
    f.button(col(90, ""), 3, 90, "Conjurar", "FFD.castSpell(self:_root(), sheet);", h=24, kind="B")
    f.button(1020 - 58, 3, 26, "…", "self:_pop(self.popMag, self.zMore);", h=24, name="zMore", hint="Detalhes")
    f.button(1020 - 30, 3, 24, "×", 'self:_remove("esta magia");', h=24)

    def pop(p):
        rows = [("Escola", "escola"), ("Tempo", "tempo"), ("Alcance", "alcance"), ("Alvo / área", "alvo"), ("Duração", "duracao")]
        for i, (t, fld) in enumerate(rows):
            p.cap(12, 40 + i * 30, 90, t, size=11)
            p.field(100, 38 + i * 30, 200, fld)
        p.check(12, 192, 200, "rm", "Resistência à magia")
        p.cap(320, 40, 110, "Ataque", size=11)
        p.combo(430, 38, 130, "ataque", ["nenhum", "toque", "toque à dist.", "raio"], ["", "toque", "toqueDist", "raio"])
        p.cap(320, 70, 110, "Dano / cura", size=11)
        p.field(430, 68, 80, "dano", align="center", prompt="3d6")
        p.combo(514, 68, 46, "danoTipo", ["dano", "cura"], ["dano", "cura"])
        p.cap(320, 100, 110, "Custo manual", size=11)
        p.num(430, 98, 50, "custoManual", hint="Sobrescreve o custo calculado")
        p.cap(320, 130, 110, "CD outros", size=11)
        p.num(430, 128, 50, "cdOutros")
        p.cap(320, 160, 110, "Ataque outros", size=11)
        p.num(430, 158, 50, "atqOutros")
        p.cap(12, 222, 200, "Efeito (vai para o chat)", size=11)
        p.text_editor(12, 240, 548, 96, "efeito")
    f.popup("popMag", 574, 350, pop, title="Magia")
    SPELL_COLS.extend(cols)
    return f


# --- Habilidades de classe, feats, raça e traços -------------------------------
HAB_COLS = {}
HAB_FORMS = {"habClasse": "frmFFHab", "feats": "frmFFFeat", "racas": "frmFFTraco"}


def build_ability(lst):
    f = new_item(HAB_FORMS[lst], 1020, 32)
    f.subpanel(0, 0, 1020, 30)
    f.stripe(0, 0, 6, 30, name="zStripe")
    stripe_link(f, "zStripe", "c_cor")
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 6
        return cx

    tipos = HAB_LISTS[lst]
    f.combo(col(150, "Tipo", "leading"), 3, 150, "tipo", [t[1] for t in tipos], [t[0] for t in tipos])
    f.field(col(250 if lst != "racas" else 330, "Nome", "leading"), 3, 250 if lst != "racas" else 330, "nome", prompt="Nome")
    if lst == "feats":
        f.combo(col(116, "Fonte", "leading"), 3, 116, "fonte", [t[1] for t in FEAT_FONTES], [t[0] for t in FEAT_FONTES],
                hint="Só feats de 'Nível' contam no limite de 1 + 1 a cada 2 níveis")
    if lst != "racas":
        job_origin(f, col(130, "Job", "leading"), 3, 130)
    if lst == "habClasse":
        f.num(col(36, "Nív."), 3, 36, "nivel", hint="Nível do job em que a habilidade foi obtida")
    f.check(col(80, "Equipada"), 4, 80, "equipada", "equipada",
            hint="Marque o que está equipado/ativo agora. Conta contra os Espaços (aba Jobs) — útil para Freelancer.")
    ux = col(96, "Usos")
    f.num(ux, 3, 40, "usados", hint="Usados")
    f.cap(ux + 40, 3, 14, "/", align="center", h=24)
    f.num(ux + 56, 3, 40, "usosMax", hint="Usos por dia/recarga (vazio = ilimitado)")
    if lst != "feats":
        f.combo(col(84, "Recarga"), 3, 84, "recarga", ["dia", "encontro", "manual"], ["dia", "encontro", "manual"])
    f.button(col(56, ""), 3, 56, "Usar", "FFD.useAbility(self:_root(), sheet);", h=24)
    f.button(1020 - 58, 3, 26, "…", "self:_pop(self.popHab, self.zMore);", h=24, name="zMore")
    f.button(1020 - 30, 3, 24, "×", 'self:_remove("este item");', h=24)

    def pop(p):
        p.cap(12, 40, 80, "Ação", size=11)
        p.field(90, 38, 170, "acao", prompt="padrão, rápida...")
        p.cap(270, 40, 80, "Fórmula", size=11)
        p.field(340, 38, 160, "formula", prompt="ex.: 2d6+4")
        p.cap(12, 70, 300, "Resumo (vai para o chat)", size=11)
        p.field(12, 88, 488, "resumo")
        p.cap(12, 120, 300, "Pré-requisitos / descrição", size=11)
        p.text_editor(12, 138, 488, 110, "descricao")
    title = {"habClasse": "Habilidade de classe", "feats": "Feat", "racas": "Traço"}[lst]
    f.popup("popHab", 512, 262, pop, title=title)
    HAB_COLS[lst] = cols
    return f


# --- Limit Breaks -------------------------------------------------------------
LB_COLS = []


def build_limit():
    f = new_item("frmFFLimite", 1020, 32)
    f.subpanel(0, 0, 1020, 30)
    f.stripe(0, 0, 6, 30, name="zStripe")
    stripe_link(f, "zStripe", "c_cor")
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 6
        return cx

    f.field(col(220, "Limit Break", "leading"), 3, 220, "nome", prompt="Nome")
    job_origin(f, col(130, "Job", "leading"), 3, 130)
    f.field(col(110, "Ação"), 3, 110, "acao", align="center", prompt="padrão")
    f.field(col(150, "Duração"), 3, 150, "duracao", align="center", prompt="1 rodada + 1/4 níveis")
    f.field(col(110, "Fórmula"), 3, 110, "formula", align="center", prompt="—")
    f.button(col(80, ""), 3, 80, "Usar", "FFD.useLimit(self:_root(), sheet);", h=24, kind="B")
    f.button(1020 - 58, 3, 26, "…", "self:_pop(self.popLB, self.zMore);", h=24, name="zMore")
    f.button(1020 - 30, 3, 24, "×", 'self:_remove("este Limit Break");', h=24)

    def pop(p):
        p.cap(12, 40, 300, "Efeito (vai para o chat)", size=11)
        p.text_editor(12, 58, 476, 120, "efeito")
    f.popup("popLB", 500, 192, pop, title="Limit Break")
    LB_COLS.extend(cols)
    return f


# --- Proteção -------------------------------------------------------------------
ARM_COLS = []


def build_armor():
    f = new_item("frmFFArmadura", 680, 30)
    x = 4
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 5
        return cx

    f.check(col(22, "Eq."), 4, 22, "equipado", "", hint="Equipado")
    f.field(col(168, "Item", "leading"), 3, 168, "nome", prompt="Armadura / escudo / anel")
    f.combo(col(92, "Bônus de"), 3, 92, "tipoCA", ["armadura", "escudo", "natural", "deflexão", "esquiva", "outro"],
            ["armadura", "escudo", "natural", "deflexão", "esquiva", "outro"])
    f.combo(col(74, "Categoria"), 3, 74, "categoria", ["—", "leve", "média", "pesada", "escudo"], ["", "leve", "media", "pesada", "escudo"])
    f.num(col(36, "CA"), 3, 36, "bonus")
    f.num(col(36, "Apr."), 3, 36, "aprim")
    f.num(col(36, "Des"), 3, 36, "maxDes", hint="Des máxima (vazio = sem limite)")
    f.num(col(36, "Pen."), 3, 36, "pen", hint="Penalidade de armadura")
    f.num(col(38, "Falha"), 3, 38, "falha", hint="Falha de magia (%) — afeta TODAS as magias no FFd20")
    f.num(col(40, "Peso"), 3, 40, "peso", kind="float")
    f.button(680 - 28, 3, 24, "×", 'self:_remove("este item");', h=24)
    ARM_COLS.extend(cols)
    return f


# --- Inventário -----------------------------------------------------------------
INV_COLS = []


def build_item():
    f = new_item("frmFFItem", 680, 30)
    x = 4
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 5
        return cx

    f.field(col(212, "Item", "leading"), 3, 212, "nome", prompt="Item")
    f.num(col(40, "Qtd"), 3, 40, "qtd", prompt="1")
    f.num(col(44, "Peso"), 3, 44, "peso", kind="float")
    f.check(col(22, "S/P"), 4, 22, "semPeso", "", hint="Sem peso: não conta na carga (guardado em outro lugar)")
    f.field(col(80, "Efeito"), 3, 80, "efeito", align="center", prompt="2d8+5")
    f.combo(col(62, "Em"), 3, 62, "efeitoAlvo", ["—", "PV", "MP"], ["", "pv", "mp"], hint="Usar aplica o resultado em PV ou MP")
    f.button(col(60, ""), 3, 60, "Usar", "FFD.useItem(self:_root(), sheet);", h=24)
    f.button(680 - 56, 3, 24, "…", "self:_pop(self.popIt, self.zMore);", h=24, name="zMore")
    f.button(680 - 28, 3, 24, "×", 'self:_remove("este item");', h=24)

    def pop(p):
        p.cap(12, 40, 300, "Descrição", size=11)
        p.text_editor(12, 58, 376, 100, "descricao")
    f.popup("popIt", 400, 172, pop, title="Item")
    INV_COLS.extend(cols)
    return f


# --- Materia --------------------------------------------------------------------
def build_materia():
    f = new_item("frmFFMateria", 334, 92)
    f.subpanel(0, 0, 334, 90)
    f.stripe(6, 8, 10, 74, name="zStripe")
    stripe_link(f, "zStripe", "c_cor")
    f.field(24, 6, 196, "nome", prompt="Materia")
    f.combo(224, 6, 106, "tipo", ["Magia", "Comando", "Suporte", "Independente", "Invocação"],
            ["magia", "comando", "suporte", "independente", "invocacao"])
    f.cap(24, 36, 40, "Nível", size=10)
    f.num(64, 34, 36, "nivel", h=22, size=12)
    f.cap(104, 36, 70, "Equipada em", size=10)
    f.field(176, 34, 154, "equipadaEm", h=22, size=12, prompt="arma / armadura")
    f.num(24, 62, 70, "ap", h=22, size=12, hint="AP atual")
    f.num(98, 62, 70, "apMax", h=22, size=12, hint="AP para o próximo nível")
    f.bar(172, 66, 126, 14, "c_apBarra", "c_apBarraMax", "XP")
    f.button(302, 60, 28, "×", 'self:_remove("esta materia");', h=24)
    return f


# --- Itens mágicos (wondrous items) ----------------------------------------------
MAG_COLS = []


def build_magic_item():
    f = new_item("frmFFItemMag", 1020, 32)
    f.subpanel(0, 0, 1020, 30)
    f.stripe(0, 0, 6, 30, name="zStripe")
    f.datalink(["c_conflito", "equipado"], '''
		if sheet == nil then return; end;
		local c = "#00000000";
		if sheet.c_conflito == "1" then c = "#E0524A"; elseif FFD.B(sheet.equipado) then c = "#4CC46B"; end;
		self.zStripe.color = c;
		self.zStripe.hint = sheet.c_conflito == "1" and "Dois itens equipados no mesmo espaço" or "";''')
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 6
        return cx

    f.combo(col(104, "Espaço", "leading"), 3, 104, "slot", [m[1] for m in MAGIC_SLOTS], [m[0] for m in MAGIC_SLOTS])
    f.check(col(24, "Eq."), 4, 24, "equipado", "", hint="Equipado: os efeitos contam na ficha")
    f.field(col(230, "Item", "leading"), 3, 230, "nome", prompt="vazio")
    f.val(col(372, "Efeitos", "leading"), 3, 372, "c_efeitos", size=12, role="A", h=24)
    cx_ = col(96, "Cargas")
    f.num(cx_, 3, 40, "cargasUsadas", hint="Cargas usadas")
    f.cap(cx_ + 40, 3, 14, "/", align="center", h=24)
    f.num(cx_ + 56, 3, 40, "cargasMax", hint="Cargas por dia (vazio = sem cargas)")
    f.button(col(60, ""), 3, 60, "Usar", "FFD.useMagicItem(self:_root(), sheet);", h=24, hint="Ativar (gasta 1 carga)")
    f.button(1020 - 58, 3, 26, "…", "self:_pop(self.popMag, self.zMore);", h=24, name="zMore", hint="Efeitos e detalhes")
    f.button(1020 - 30, 3, 24, "×", 'self:_remove("este item");', h=24)

    def pop(p):
        p.cap(12, 36, 300, "Efeitos na ficha (quando equipado)", size=12, role="A")
        alvos = [("", "—")] + BUFF_TARGETS
        for k in range(1, 4):
            y = 56 + (k - 1) * 30
            p.combo(12, y, 150, "alvo%d" % k, [a[1] for a in alvos], [a[0] for a in alvos])
            p.num(168, y, 46, "valor%d" % k)
            p.combo(220, y, 140, "tipo%d" % k, BONUS_TYPES, BONUS_TYPES)
        p.cap(12, 148, 350, "Bônus do mesmo tipo não acumulam (vale o maior), como no PF1e.", size=10, wrap=True, h=28)
        x2 = 380
        for i, (t, fld, kind) in enumerate([("NC", "nc", "number"), ("Preço", "preco", "text"), ("Peso", "peso", "float")]):
            p.cap(x2, 58 + i * 30, 50, t, size=11)
            p.field(x2 + 52, 56 + i * 30, 100, fld, align="center", kind=kind)
        p.cap(x2, 150, 60, "Recarga", size=11)
        p.combo(x2 + 52, 148, 100, "recarga", ["manual", "dia"], ["manual", "dia"])
        p.cap(12, 182, 300, "Ativação (vai para o chat)", size=11)
        p.field(12, 200, 380, "ativacao", prompt="ex.: lança Haste em si mesmo")
        p.field(400, 200, 132, "formula", align="center", prompt="fórmula")
        p.cap(12, 232, 300, "Descrição", size=11)
        p.text_editor(12, 250, 520, 90, "descricao", size=12)
    f.popup("popMag", 546, 354, pop, title="Item mágico")
    MAG_COLS.extend(cols)
    return f


# --- Companheiros ---------------------------------------------------------------
def build_comp_selector():
    f = new_item("frmFFCompSel", 236, 50)
    f.subpanel(0, 0, 236, 48)
    f.image(4, 4, 40, 40, "avatar", name="zAv", editable=False)
    f.val(50, 4, 150, "nome", size=14, h=22)
    f.val(50, 26, 150, "c_resumo", size=10, role="C", h=18)
    f.button(206, 12, 24, "×", 'self:_remove("este companheiro");', h=24)
    return f


COMP_ATK_COLS = []


def build_comp_attack():
    f = new_item("frmFFCompAtaque", 772, 60)
    f.subpanel(0, 0, 772, 58)
    f.stripe(0, 0, 6, 58, name="zStripe")
    stripe_link(f, "zStripe", "c_cor")
    x = 12
    cols = []

    def col(w, title, al="center"):
        nonlocal x
        cols.append((x, w, title, al))
        cx = x
        x += w + 5
        return cx

    f.field(col(138, "Ataque", "leading"), 4, 138, "nome", prompt="Garra, Mordida...")
    f.combo(col(100, "Tipo"), 4, 100, "tipo", ["Natural prim.", "Natural sec.", "Arma", "Distância"],
            ["primario", "secundario", "arma", "dist"], hint="Secundário: −5 no ataque e metade da For no dano")
    f.combo(col(54, "Atq."), 4, 54, "atr", ["auto", "FOR", "DES", "CON", "INT", "SAB", "CAR"], ["", "FOR", "DES", "CON", "INT", "SAB", "CAR"])
    f.num(col(36, "Qtd"), 4, 36, "qtd", prompt="1", hint="Quantos ataques iguais (2 garras = 2)")
    f.num(col(36, "+Atq"), 4, 36, "outros")
    f.field(col(64, "Dados"), 4, 64, "danoDados", align="center", prompt="1d6")
    f.combo(col(66, "Dano"), 4, 66, "atrDano", ["auto", "For", "For ×1,5", "For ×0,5", "nenhum"], ["", "FOR", "FOR15", "FOR05", "nenhum"])
    f.num(col(36, "+Dano"), 4, 36, "danoOutros")
    f.combo(col(88, "Elemento"), 4, 88, "elemento", [e[1] for e in ELEMENTS], [e[0] for e in ELEMENTS])
    f.num(col(34, "Dec."), 4, 34, "critMin", prompt="20")
    f.num(col(30, "×"), 4, 30, "critMult", prompt="2")
    f.button(772 - 28, 4, 24, "×", 'self:_remove("este ataque");', h=24)
    f.button(12, 32, 74, "Atacar", "FFD.compAttack(self:_root(), self:_comp(), sheet, false);", h=22, kind="B", size=12)
    f.button(90, 32, 90, "Ataque total", "FFD.compAttack(self:_root(), self:_comp(), sheet, true);", h=22, size=12)
    f.val(188, 32, 150, "c_atqTxt", size=14, role="A", h=22, bold=True)
    f.cap(340, 32, 36, "dano", size=10, align="trailing", h=22)
    f.val(380, 32, 220, "c_danoTxt", size=12, h=22)
    f.cap(602, 32, 44, "crítico", size=10, align="trailing", h=22)
    f.val(650, 32, 110, "c_critTxt", size=12, h=22)
    COMP_ATK_COLS.extend(cols)
    return f


def build_comp_skill():
    f = new_item("frmFFCompPericia", 372, 30)
    f.field(2, 3, 170, "nome", prompt="Perícia")
    f.combo(176, 3, 58, "atr", ["—", "FOR", "DES", "CON", "INT", "SAB", "CAR"], ["", "FOR", "DES", "CON", "INT", "SAB", "CAR"],
            hint="Atributo somado (deixe — se o bônus já for o total)")
    f.num(238, 3, 40, "bonus", hint="Graduações + outros (sem o atributo, se escolheu um)")
    f.label(282, 1, 56, field="c_totalTxt", role="X", size=16, align="center", h=28,
            onclick="FFD.compSkill(self:_root(), self:_comp(), sheet);", hint="Rolar")
    f.button(342, 3, 24, "×", 'self:_remove("esta perícia");', h=24, size=12)
    return f


# ----------------------------------------------------------------------------
# Form principal
# ----------------------------------------------------------------------------

TABS = [
    ("geral", "Personagem", None),
    ("combate", "Combate", None),
    ("jobs", "Jobs", None),
    ("pericias", "Perícias", None),
    ("hab", "Habilidades", None),
    ("magia", "Magia", "opt"),
    ("itens", "Itens", None),
    ("magicos", "Itens mágicos", "opt"),
    ("materia", "Materia", "opt"),
    ("comp", "Companheiros", "opt"),
    ("notas", "Notas", None),
    ("tema", "Aparência", None),
]


def tab_width(t):
    return 16 + int(len(t) * 8.0)


def build_main():
    f = Form("frmFFd20", kind="sheet", title="Final Fantasy d20")
    FORMS[f.name] = f
    H = {"h": 0}

    # fundo e imagem de fundo ficam fora do scrollBox
    bg = f.nm("BG")
    f.reg("BG", bg)
    f.tag("rectangle", {"name": bg, "align": "client", "color": "#05060F", "strokeSize": 0, "hitTest": "false"})
    f.tag("image", {"name": "bgImg", "align": "client", "field": "th_bgImg", "style": "autoFit", "opacity": 0.35,
                    "hitTest": "false", "editable": "false", "visible": "false"})
    f.emit('<scrollBox name="sbx" align="client">')
    f.depth += 1
    f.tag("layout", {"name": "spacer", "left": 0, "top": 0, "width": W, "height": 100, "hitTest": "false"})
    f.emit('<layout name="root" left="0" top="0" width="%d" height="100">' % W)
    f.depth += 1

    # ------------------------------------------------------------ cabeçalho
    f.panel(8, 8, W - 16, 184)
    f.image(20, 20, 136, 160, "avatar", name="imgAvatar")
    # identidade
    f.field(168, 20, 360, "nome", h=34, size=22, prompt="Nome do personagem", name="zNome")
    f.val(170, 58, 360, "c_jobsResumo", size=13, role="A", h=20)
    f.cap(170, 82, 40, "Raça", size=10)
    f.field(206, 80, 150, "raca", h=22, size=12)
    f.cap(362, 82, 40, "Nível", size=10)
    f.big(400, 76, 50, "c_nivel", size=20)
    f.label(456, 82, 72, field="c_xpAviso", role="A", size=11, align="trailing", wrap=True, h=30)
    f.cap(170, 114, 30, "XP", size=10)
    f.bar(200, 116, 258, 12, "c_xpBarra", "c_xpBarraMax", "XP")
    f.button(462, 110, 66, "+ XP", '''
		Dialogs.inputQuery("Experiência", "XP ganho (use negativo para remover):", "", function(v)
			local n = tonumber(v);
			if n ~= nil and sheet ~= nil then sheet.xp = (tonumber(sheet.xp) or 0) + n; end;
		end);''', h=22, size=12, hint="Somar XP")
    f.val(200, 130, 258, "c_xpTxt", size=11, role="C", align="center", h=16)
    f.cap(170, 152, 44, "Bônus", size=10)
    f.label(214, 148, 314, field="c_buffsResumo", role="C", size=10, wrap=True, h=32,
            hint="Buffs temporários, nível negativo e itens mágicos equipados (aba Personagem / Itens mágicos)")

    # PV / MP / LB
    x0 = 542
    f.cap(x0, 18, 40, "PV", size=12, bold=True)
    f.big(x0 + 40, 12, 150, "c_pvTxt", size=20, align="leading", name="zPvTxt")
    f.label(x0 + 194, 18, 112, field="pvTemp", role="A", size=11, align="trailing", hint="PV temporários", name="zTemp")
    f.bar(x0, 44, 306, 14, "c_pvBarra", "c_pvBarraMax", "HP")
    f.button(x0, 62, 74, "Dano", "self:_dano(false);", h=22, size=12, hint="Sofrer dano (com elemento e afinidades)")
    f.button(x0 + 78, 62, 74, "Cura", "self:_dano(true);", h=22, size=12)
    f.button(x0 + 156, 62, 72, "Temp.", '''
		Dialogs.inputQuery("PV temporários", "Quantos PV temporários?", "", function(v) FFD.setTempHP(sheet, v); end);''', h=22, size=12)
    f.button(x0 + 232, 62, 74, "Descanso", "self:_descanso();", h=22, size=12, hint="8 horas ou dia inteiro")

    f.cap(x0, 94, 40, "MP", size=12, bold=True, name="zMpCap")
    f.big(x0 + 40, 88, 150, "c_mpTxt", size=20, align="leading", name="zMpTxt")
    f.bar(x0, 120, 306, 14, "c_mpBarra", "c_mpBarraMax", "MP")
    f.button(x0, 138, 74, "− MP", '''
		Dialogs.inputQuery("Gastar MP", "Quanto MP gastar?", "1", function(v) FFD.spendMP(sheet, v); end);''', h=22, size=12)
    f.button(x0 + 78, 138, 74, "+ MP", '''
		Dialogs.inputQuery("Recuperar MP", "Quanto MP recuperar?", "", function(v) FFD.gainMP(sheet, v); end);''', h=22, size=12)
    f.cap(x0 + 158, 140, 148, "", size=11, align="trailing", name="zSilence")

    # coluna da direita: Limit Break + defesas rápidas
    x1 = 864
    f.subpanel(x1, 16, 200, 62)
    f.label(x1 + 8, 20, 120, text="LIMIT", role="T", size=13)
    f.big(x1 + 120, 16, 72, "c_lbTxt", size=17, align="trailing", hint="Usos de Limit Break restantes / por dia")
    f.label(x1 + 8, 42, 120, field="c_lbEstado", role="A", size=12, name="zLbEstado", bold=True, h=18)
    f.stripe(x1 + 1, 74, 198, 3, name="zLbGlow", color="#F08A2E")
    f.button(x1 + 128, 46, 64, "Recup.", "FFD.recuperate(sheet);", h=22, size=11, hint="Recuperar: gasta 1 uso, cura o maior entre Con e 1/4 do PV máx.")

    def statbox(x, y, w, cap, field, click=None, hint=None, size=20):
        f.subpanel(x, y, w, 46)
        f.cap(x, y + 2, w, cap, size=10, align="center")
        f.label(x, y + 16, w, field=field, role="X", size=size, align="center", h=28, onclick=click, hint=hint)

    statbox(x1, 84, 62, "CA", "c_ca", hint="CA normal")
    statbox(x1 + 69, 84, 62, "Toque", "c_caToque")
    statbox(x1 + 138, 84, 62, "Surpr.", "c_caSurpreso")
    statbox(x1, 136, 62, "Inic.", "c_iniTxt", click="FFD.rollInit(sheet);", hint="Rolar iniciativa")
    statbox(x1 + 69, 136, 62, "Desl.", "c_deslCurto", size=15)
    statbox(x1 + 138, 136, 62, "BBA", "c_bba")

    # ------------------------------------------------------------ abas
    tx = 14
    tabs_lua = []
    for tid, txt, opt in TABS:
        w = tab_width(txt)
        lab = "tab_" + tid
        f.label(tx, 198 - 4, w, text=txt, role="TAB", size=13, align="center", h=26, name=lab,
                onclick='FFD.selectTab(self, "%s");' % tid)
        f.stripe(tx + 6, 198 + 20, w - 12, 3, name="mk_" + tid, color="#F2C14E")
        tabs_lua.append('{id = "%s", w = %d, opt = %s}' % (tid, w, "true" if opt else "nil"))
        tx += w + 4

    pages = {}

    def page(tid):
        pages[tid] = True
        return f.group(0, PAGE_Y + 22, W, 900, name="pg_" + tid, visible=(tid == "geral"))

    Y = 0   # dentro de cada página

    # =========================== PERSONAGEM ===========================
    with page("geral"):
        cx, cy = f.panel(8, Y, 560, 330, title="Atributos")
        cols = [(0, 90, "", "leading"), (96, 46, "Base", "center"), (146, 46, "Racial", "center"), (196, 46, "Aprim.", "center"),
                (246, 46, "Inerente", "center"), (296, 46, "Outros", "center"), (346, 46, "Temp.", "center"),
                (396, 46, "Penal.", "center"), (448, 46, "Total", "center"), (498, 40, "Mod", "center")]
        item_header(f, cx, cy, cols)
        names = {"FOR": "Força", "DES": "Destreza", "CON": "Constituição", "INT": "Inteligência", "SAB": "Sabedoria", "CAR": "Carisma"}
        for i, a in enumerate(["FOR", "DES", "CON", "INT", "SAB", "CAR"]):
            y = cy + 20 + i * 44
            f.label(cx, y + 2, 90, text=a, role="T", size=17, h=24, onclick='FFD.rollAttr(sheet, "%s");' % a,
                    hint="Rolar teste de " + names[a])
            f.cap(cx, y + 24, 90, names[a], size=9, h=12)
            for j, suf in enumerate(["base", "racial", "aprim", "inerente", "outros", "temp", "pen"]):
                f.num(cx + 96 + j * 50, y + 4, 46, a + suf, h=28, size=14 if suf == "base" else 13)
            f.big(cx + 448, y, 46, "c_" + a, size=20)
            f.label(cx + 498, y, 40, field="c_%sModTxt" % a, role="A", size=20, align="center", h=32, bold=True,
                    onclick='FFD.rollAttr(sheet, "%s");' % a)

        # identidade
        cx, cy = f.panel(580, Y, 492, 330, title="Identidade")
        rows = [("Jogador", "jogador"), ("Alinhamento", "alinhamento"), ("Divindade", "divindade"), ("Terra natal", "origem"),
                ("Idade", "idade"), ("Gênero", "genero"), ("Altura", "altura"), ("Peso", "pesoCorpo"),
                ("Olhos", "olhos"), ("Cabelo", "cabelo")]
        for i, (t, fld) in enumerate(rows):
            col_, row = i % 2, i // 2
            x = cx + col_ * 236
            y = cy + row * 34
            f.cap(x, y + 3, 78, t, size=11)
            f.field(x + 78, y, 150, fld, h=26)
        y = cy + 5 * 34
        f.cap(cx, y + 3, 78, "Tamanho", size=11)
        f.combo(cx + 78, y, 150, "tamanho", [s[1] for s in SIZES_L], [s[0] for s in SIZES_L])
        f.cap(cx + 236, y + 3, 78, "Desloc. base", size=11)
        f.num(cx + 314, y, 60, "deslocBase", h=26, prompt="30")
        f.cap(cx + 380, y + 3, 40, "ft", size=11)
        f.cap(cx, y + 36, 200, "Idiomas", size=11)
        f.text_editor(cx, y + 54, 464, 62, "idiomas", size=12)

        # progressão
        Y2 = Y + 342
        cx, cy = f.panel(8, Y2, 560, 208, title="Progressão")
        f.cap(cx, cy + 3, 70, "XP atual", size=11)
        f.num(cx + 70, cy, 110, "xp", h=26)
        f.cap(cx + 190, cy + 3, 60, "Trilha", size=11)
        f.combo(cx + 240, cy, 110, "xpTrilha", ["Lenta", "Média", "Rápida"], ["lenta", "media", "rapida"])
        f.cap(cx + 360, cy + 3, 80, "Próximo", size=11)
        f.val(cx + 420, cy, 110, "c_xpProx", size=14, h=26)

        def info(x, y, t, fld, hint=None):
            f.subpanel(x, y, 128, 54)
            f.cap(x, y + 4, 128, t, size=10, align="center")
            f.label(x, y + 20, 128, field=fld, role="X", size=18, align="center", h=28, hint=hint)

        info(cx, cy + 38, "Feats por nível", "c_featTxt", "Feats de nível escolhidos / disponíveis (1 + 1 a cada 2 níveis). "
             "Feats bônus (raça, classe) ficam fora dessa conta.")
        info(cx + 134, cy + 38, "Graduações", "c_gradTxt", "Graduações usadas / disponíveis")
        info(cx + 268, cy + 38, "Aumentos de atrib.", "c_aumentos", "Aumentos de atributo (1 a cada 4 níveis)")
        info(cx + 402, cy + 38, "Espaços equipados", "c_espTxt", "Habilidades marcadas como equipadas / espaços")
        f.cap(cx, cy + 104, 230, "Bônus situacional em testes", size=11)
        f.num(cx + 230, cy + 100, 50, "testeSituacional", h=26, hint="Somado a testes de atributo, TR e perícias até você apagar")

        cx, cy = f.panel(580, Y2, 492, 208, title="Buffs temporários", right=90)
        f.button(1072 - 96, Y2 + 6, 80, "Limpar", '''
			Dialogs.confirmYesNo("Zerar os buffs temporários e o nível negativo?", function(ok)
				if not ok or sheet == nil then return; end;
				NDB.beginUpdate(sheet);
				for _, k in ipairs(FFD.TEMP_BUFFS) do sheet["bf_" .. k] = nil; end;
				sheet.nvNeg = nil; sheet.bf_haste = false; sheet.bf_cursed = false; sheet.bf_silencio = false;
				NDB.endUpdate(sheet);
			end);''', h=24, size=12)
        grid = [[("bf_atq", "Ataque"), ("bf_dano", "Dano"), ("bf_ca", "CA"), ("bf_tr", "Todas TR"), ("bf_fort", "Fort"),
                 ("bf_ref", "Ref"), ("bf_von", "Von")],
                [("bf_per", "Perícias"), ("bf_teste", "Testes atr."), ("bf_ini", "Inic."), ("bf_desl", "Desl. ft"),
                 ("bf_cd", "CD mag."), ("bf_nc", "NC"), ("nvNeg", "Nív. neg.")]]
        hints = {"nvNeg": "Nível negativo: −1 em ataques, BMC, DMC, TR, perícias, testes e NC; −5 PV cada",
                 "bf_teste": "Testes de atributo", "bf_nc": "Nível de conjurador", "bf_cd": "CD das magias"}
        for r, row in enumerate(grid):
            for i, (fld, t) in enumerate(row):
                x = cx + i * 67
                y = cy + r * 48
                f.cap(x, y, 62, t, size=10, align="center", hint=hints.get(fld))
                f.num(x, y + 16, 62, fld, h=26, size=14, hint=hints.get(fld))
        f.check(cx, cy + 98, 100, "bf_haste", "Haste", hint="+1 ataque, +1 CA (esquiva), +1 Ref, +30 ft, 1 ataque extra no ataque total")
        f.check(cx + 106, cy + 98, 150, "bf_cursed", "Cursed (sem LB)", hint="Impede Limit Breaks")
        f.check(cx + 262, cy + 98, 150, "bf_silencio", "Silence", hint="Impede magias")
        f.label(cx, cy + 124, 466, field="c_buffsResumo", role="A", size=11, wrap=True, h=36)

    # =========================== COMBATE ===========================
    with page("combate"):
        cx, cy = f.panel(8, Y, 346, 262, title="Defesa")
        for i, (t, fld) in enumerate([("CA", "c_ca"), ("Toque", "c_caToque"), ("Surpreso", "c_caSurpreso")]):
            f.subpanel(cx + i * 108, cy, 100, 58)
            f.cap(cx + i * 108, cy + 3, 100, t, size=11, align="center")
            f.big(cx + i * 108, cy + 18, 100, fld, size=24)
        f.label(cx, cy + 64, 322, field="c_caDetalhe", role="C", size=10, wrap=True, h=30)
        for i, (t, fld) in enumerate([("Natural", "caNatural"), ("Esquiva", "caEsquiva"), ("Outros", "caOutros")]):
            f.cap(cx + i * 108, cy + 100, 56, t, size=11)
            f.num(cx + i * 108 + 56, cy + 98, 44, fld, h=24)
        f.check(cx, cy + 128, 322, "esquivaSobrenatural", "Esquiva sobrenatural (mantém Des surpreso)")
        for i, (t, fld) in enumerate([("Des máx.", "c_maxDes"), ("Penalidade", "c_acpTxt"), ("Falha mág.", "c_falhaTxt")]):
            f.cap(cx + i * 108, cy + 156, 100, t, size=10, align="center")
            f.val(cx + i * 108, cy + 172, 100, fld, size=15, align="center", h=22)
        f.label(cx, cy + 196, 322, field="c_armadurasTxt", role="C", size=10, h=16)

        cx, cy = f.panel(362, Y, 360, 262, title="Testes de resistência")
        heads = [(96, 36, "Base"), (136, 36, "Atr."), (176, 40, "Resist."), (220, 40, "Outros"), (264, 40, "Temp."), (306, 36, "Efeit.")]
        for hx, hw, ht in heads:
            f.cap(cx + hx, cy, hw, ht, size=10, align="center")
        for i, (key, nm_) in enumerate([("fort", "Fortitude"), ("ref", "Reflexos"), ("von", "Vontade")]):
            y = cy + 18 + i * 58
            f.label(cx - 4, y, 54, field="c_%sTxt" % key, role="X", size=22, align="center", h=32,
                    onclick='FFD.rollSave(sheet, "%s");' % key, hint="Rolar")
            f.label(cx + 48, y + 4, 50, text=nm_[:4] + ".", role="T", size=13, onclick='FFD.rollSave(sheet, "%s");' % key,
                    hint=nm_)
            f.val(cx + 96, y + 4, 36, "c_%sBase" % key, size=13, align="center", h=24)
            f.val(cx + 136, y + 4, 36, "c_%sAtr" % key, size=13, align="center", h=24)
            f.num(cx + 176, y + 4, 40, key + "Res", hint="Bônus de resistência (itens)")
            f.num(cx + 220, y + 4, 40, key + "Outros")
            f.num(cx + 264, y + 4, 40, key + "Temp")
            f.val(cx + 306, y + 4, 36, "c_%sEf" % key, size=13, align="center", h=24)
            f.field(cx + 48, y + 32, 288, key + "Cond", h=20, size=11, prompt="condicional (ex.: +2 contra veneno)")

        cx, cy = f.panel(730, Y, 342, 262, title="Ofensiva")
        f.cap(cx, cy + 4, 90, "Ataque base", size=11)
        f.val(cx + 90, cy, 140, "c_bbaTxt", size=18, role="X", h=28)
        f.cap(cx, cy + 38, 90, "BMC", size=11)
        f.label(cx + 90, cy + 32, 60, field="c_bmcTxt", role="X", size=20, h=30, onclick="FFD.rollCMB(sheet);", hint="Rolar manobra")
        f.cap(cx + 160, cy + 38, 50, "outros", size=10)
        f.num(cx + 206, cy + 34, 40, "bmcOutros")
        f.cap(cx, cy + 72, 90, "DMC", size=11)
        f.val(cx + 90, cy + 66, 60, "c_dmc", size=20, role="X", h=30)
        f.cap(cx + 160, cy + 72, 50, "outros", size=10)
        f.num(cx + 206, cy + 68, 40, "dmcOutros")
        f.cap(cx, cy + 106, 90, "Iniciativa", size=11)
        f.label(cx + 90, cy + 100, 60, field="c_iniTxt", role="X", size=20, h=30, onclick="FFD.rollInit(sheet);", hint="Rolar iniciativa")
        f.cap(cx + 160, cy + 106, 50, "outros", size=10)
        f.num(cx + 206, cy + 102, 40, "iniOutros")
        f.cap(cx, cy + 140, 90, "Deslocamento", size=11)
        f.val(cx + 90, cy + 136, 230, "c_deslTxt", size=14, h=26)
        f.check(cx, cy + 166, 300, "semReducao", "Armadura/carga não reduz deslocamento")
        f.cap(cx, cy + 194, 140, "Concentração extra", size=11)
        f.num(cx + 140, cy + 190, 40, "concOutros")

        # situação
        Y2 = Y + 270
        cx, cy = f.panel(8, Y2, 1064, 76, title="Situação do turno", right=360)
        opts = [("flanco", "Flanqueando +2"), ("investida", "Investida +2"), ("defensivo", "Def. total −4"),
                ("expertise", "Especialização"), ("atqPoderoso", "Ataque Poderoso"), ("miraMortal", "Mira Mortal")]
        for i, (fld, t) in enumerate(opts):
            f.check(cx + i * 124, cy, 122, fld, t, size=12)
        f.cap(cx + 750, cy + 2, 74, "Atq. sit.", size=11, align="trailing")
        f.num(cx + 828, cy, 40, "atqSituacional", hint="Bônus/penalidade temporário em todos os ataques")
        f.cap(cx + 872, cy + 2, 92, "CA do alvo", size=11, align="trailing")
        f.num(cx + 968, cy, 72, "caAlvo", hint="Se preenchido, as rolagens dizem se acertou e confirmam crítico")

        # ataques
        Y3 = Y2 + 84
        cx, cy = f.panel(8, Y3, 1064, 420, title="Ataques", right=120)
        f.button(1072 - 128, Y3 + 6, 112, "+ Ataque", 'self.lstAtaques:append();', h=24, size=12)
        item_header(f, 18, cy, ATK_COLS)
        f.record_list(18, cy + 16, 1044, 420 - 38 - 24, "ataques", "frmFFAtaque", name="lstAtaques", item_form="frmFFAtaque")

        # afinidades
        Y4 = Y3 + 428
        cx, cy = f.panel(8, Y4, 1064, 104, title="Afinidades elementais")
        for i, el in enumerate(AFF):
            e = ELEM[el]
            x = cx + i * 130
            f.stripe(x, cy + 2, 6, 58, color=e[2])
            f.cap(x + 10, cy, 110, e[1], size=12)
            f.combo(x + 10, cy + 18, 114, "af_" + el, AFF_ITEMS,
                    ["", "fraco", "forte", "imune", "absorve"], size=12, h=22)
            f.cap(x + 10, cy + 44, 60, "resist.", size=10)
            f.num(x + 66, cy + 42, 58, "afr_" + el, h=20, size=11)
        H["combate"] = Y4 + 112

    # =========================== JOBS ===========================
    with page("jobs"):
        cx, cy = f.panel(8, Y, 1064, 300, title="Jobs", right=120)
        f.button(1072 - 128, Y + 6, 112, "+ Job", 'self.lstJobs:append();', h=24, size=12)
        item_header(f, 18, cy, JOB_COLS)
        f.record_list(18, cy + 16, 1044, 300 - 38 - 22, "jobs", "frmFFJob", name="lstJobs", item_form="frmFFJob")

        Y2 = Y + 308
        cx, cy = f.panel(8, Y2, 520, 260, title="Totais")
        tot = [("Nível de personagem", "c_nivel"), ("Nível do sub job", "c_nivelSub"), ("PV máximos", "c_pvMax"),
               ("MP máximos", "c_mpMax"), ("Limit Breaks / dia", "c_lbMax"), ("Limiar do Limit", "c_lbLimiar")]
        for i, (t, fld) in enumerate(tot):
            x = cx + (i % 3) * 166
            y = cy + (i // 3) * 64
            f.subpanel(x, y, 160, 58)
            f.cap(x, y + 4, 160, t, size=10, align="center")
            f.big(x, y + 20, 160, fld, size=22)
        f.label(cx, cy + 134, 496, field="c_pvDetalhe", role="C", size=11, wrap=True, h=34)
        f.label(cx, cy + 166, 496, field="c_pvRolAviso", role="A", size=11, h=18)
        f.cap(cx, cy + 186, 496, "Sub job: nível = metade do nível de personagem (mín. 1). Ele não soma BBA, TR, PV nem perícias; "
                                 "se o job principal conjura, o sub job dá metade do MP bônus.", size=10, wrap=True, h=30)

        cx, cy = f.panel(536, Y2, 536, 260, title="Regras e opções")
        f.cap(cx, cy + 3, 110, "PV por nível", size=12, role="A")
        f.combo(cx + 110, cy, 150, "opcPV", ["Média (PFS)", "Máximo", "Rolado"], ["pfs", "max", "rolado"],
                hint="Rolado: cada job ganha um campo 'DV rolados' com botão para rolar")
        f.check(cx + 270, cy + 1, 240, "opcPV1Rolado", "Rolar também o 1º nível", size=11,
                hint="Por padrão o 1º nível de personagem é o máximo do dado")
        opts = [("fcbPV", "PV classe fav."), ("fcbPericia", "Perícia classe fav."), ("pvOutros", "PV outros"),
                ("mpExtra", "MP extra"), ("lbExtra", "Limit extra"), ("lbLimiar", "Limiar LB %"),
                ("cdOutros", "CD outros"), ("gradExtra", "Graduações extra"), ("espacos", "Espaços equip.")]
        for i, (fld, t) in enumerate(opts):
            x = cx + (i % 3) * 170
            y = cy + 32 + (i // 3) * 30
            f.cap(x, y + 3, 110, t, size=11)
            f.num(x + 110, y, 50, fld, hint="Espaços para habilidades equipadas (Freelancer, por exemplo)" if fld == "espacos" else None)
        f.check(cx, cy + 126, 250, "robusto", "Robusto (Toughness)")
        f.check(cx + 256, cy + 126, 250, "habilidoso", "Habilidoso (+1 grad./nível)")
        f.check(cx, cy + 152, 250, "mortoVivo", "Morto-vivo (Car no PV e Fort)")
        f.check(cx + 256, cy + 152, 250, "quadrupede", "Quadrúpede (carga ×1,5)")

        Y3 = Y2 + 268
        cx, cy = f.panel(8, Y3, 1064, 260, title="Limit Breaks", right=440)
        f.label(1072 - 452, Y3 + 8, 110, field="c_lbTxt", role="X", size=16, align="trailing", h=22)
        f.cap(1072 - 338, Y3 + 10, 52, "usados", size=10, align="trailing")
        f.num(1072 - 282, Y3 + 6, 40, "lbUsados", h=24)
        f.button(1072 - 236, Y3 + 6, 100, "Recuperar", "FFD.recuperate(sheet);", h=24, size=12)
        f.button(1072 - 128, Y3 + 6, 112, "+ Limit Break", 'self.lstLimites:append();', h=24, size=12)
        item_header(f, 18, cy, LB_COLS)
        f.record_list(18, cy + 16, 1044, 260 - 38 - 22, "limites", "frmFFLimite", name="lstLimites", item_form="frmFFLimite")
        H["jobs"] = Y3 + 260

    # =========================== PERÍCIAS ===========================
    with page("pericias"):
        cx, cy = f.panel(8, Y, 1064, 720, title="Perícias", right=560)
        f.cap(1072 - 570, Y + 9, 80, "Graduações", size=11, align="trailing")
        f.label(1072 - 486, Y + 6, 90, field="c_gradTxt", role="X", size=16, align="center", h=24)
        f.cap(1072 - 392, Y + 9, 56, "ACP", size=11, align="trailing")
        f.val(1072 - 332, Y + 6, 40, "c_acpTxt", size=15, align="center", h=24)
        f.button(1072 - 284, Y + 6, 148, "Lista padrão", '''
			local n = FFD.seedSkills(sheet, true);
			if n > 0 then showMessage(n .. " perícias do FFd20 adicionadas.");
			else showMessage("Todas as perícias padrão do FFd20 já estão na lista."); end;''', h=24, size=12,
                 hint="Adiciona as perícias do FFd20 que faltam (não duplica)")
        f.button(1072 - 128, Y + 6, 112, "+ Perícia", 'self.lstPericias:append();', h=24, size=12)
        hdr = [(2, 22, "Cl.", "center"), (26, 196, "Perícia", "leading"), (226, 56, "Atr.", "center"), (286, 40, "Grad.", "center"),
               (330, 40, "Outros", "center"), (374, 56, "Total", "center")]
        item_header(f, 18, cy, hdr)
        item_header(f, 18 + SKILL_W + 12, cy, hdr)
        f.record_list(18, cy + 16, 1044, 720 - 38 - 44, "pericias", "frmFFPericia", layout="horizontalTiles",
                      name="lstPericias", item_form="frmFFPericia",
                      sort='return utils.compareStringPtBr(nodeA.nome or "", nodeB.nome or "");')
        f.cap(cx, Y + 720 - 26, 1000, "* só treinada   • penalidade de armadura   Cl. = perícia de classe (+3 com graduação)   "
                                       "Clique no total para rolar.", size=11)
        H["pericias"] = Y + 720

    # =========================== HABILIDADES ===========================
    def sort_by(lst):
        order = ", ".join('%s = %d' % (t[0], i + 1) for i, t in enumerate(HAB_LISTS[lst]))
        return '''local o = {%s};
				local a, b = o[nodeA.tipo or ""] or 99, o[nodeB.tipo or ""] or 99;
				if a ~= b then return a - b; end;
				return utils.compareStringPtBr(nodeA.nome or "", nodeB.nome or "");''' % order

    with page("hab"):
        # habilidades e talentos de classe (inclui comandos de sub job e escolhas de Freelancer)
        cx, cy = f.panel(8, Y, 1064, 320, title="Habilidades e talentos de classe", right=470)
        f.cap(1072 - 474, Y + 9, 120, "Equipadas / espaços", size=11, align="trailing",
              hint="Habilidades marcadas como equipadas (nas três listas) / Espaços equip. (aba Jobs)")
        f.label(1072 - 350, Y + 6, 90, field="c_espTxt", role="X", size=16, align="center", h=24, name="zEsp")
        f.button(1072 - 244, Y + 6, 104, "Ordenar", "self.lstHab:sort();", h=24, size=12, hint="Agrupa por tipo e nome")
        f.button(1072 - 136, Y + 6, 120, "+ Habilidade", 'self.lstHab:append();', h=24, size=12)
        item_header(f, 18, cy, HAB_COLS["habClasse"])
        f.record_list(18, cy + 16, 1044, 320 - 38 - 24, "habClasse", "frmFFHab", name="lstHab", item_form="frmFFHab",
                      sort=sort_by("habClasse"))

        # feats (talentos gerais do PF1e)
        Yf = Y + 328
        cx, cy = f.panel(8, Yf, 1064, 260, title="Feats", right=560)
        f.cap(1072 - 570, Yf + 9, 110, "Por nível", size=11, align="trailing",
              hint="Feats com fonte 'Nível' / 1 + 1 a cada 2 níveis de personagem")
        f.label(1072 - 456, Yf + 6, 80, field="c_featTxt", role="X", size=16, align="center", h=24, name="zFeat")
        f.label(1072 - 372, Yf + 6, 120, field="c_featBonusTxt", role="A", size=12, h=24,
                hint="Feats bônus (racial, de classe, outros) não contam no limite")
        f.button(1072 - 244, Yf + 6, 104, "Ordenar", "self.lstFeats:sort();", h=24, size=12)
        f.button(1072 - 136, Yf + 6, 120, "+ Feat", 'self.lstFeats:append();', h=24, size=12)
        item_header(f, 18, cy, HAB_COLS["feats"])
        f.record_list(18, cy + 16, 1044, 260 - 38 - 24, "feats", "frmFFFeat", name="lstFeats", item_form="frmFFFeat",
                      sort=sort_by("feats"))

        # raça e traços
        Yr = Yf + 268
        cx, cy = f.panel(8, Yr, 1064, 210, title="Raça e traços", right=260)
        f.button(1072 - 244, Yr + 6, 104, "Ordenar", "self.lstTracos:sort();", h=24, size=12)
        f.button(1072 - 136, Yr + 6, 120, "+ Traço", 'self.lstTracos:append();', h=24, size=12)
        item_header(f, 18, cy, HAB_COLS["racas"])
        f.record_list(18, cy + 16, 1044, 210 - 38 - 24, "racas", "frmFFTraco", name="lstTracos", item_form="frmFFTraco",
                      sort=sort_by("racas"))
        f.cap(8, Yr + 216, 1064, "Feat = talento geral do PF1e (Ataque Poderoso, Iniciativa Aprimorada...). Talento de classe = escolha "
                                 "do job (Mage Talent, Dragoon Talent...). A faixa colorida mostra o job de origem.", size=11)
        H["hab"] = Yr + 240

    # =========================== MAGIA ===========================
    with page("magia"):
        cx, cy = f.panel(8, Y, 352, 190, title="Magia")
        f.big(cx, cy, 200, "c_mpTxt", size=26, align="leading")
        f.bar(cx, cy + 38, 328, 14, "c_mpBarra", "c_mpBarraMax", "MP")
        f.cap(cx, cy + 60, 40, "MP", size=11)
        f.num(cx + 34, cy + 58, 60, "mpAtual", hint="MP atual")
        f.button(cx + 100, cy + 58, 110, "Descanso 8h", "FFD.rest(sheet, false);", h=24, size=12,
                 hint="Recupera Nível de conjurador + mod. por job, PV = nível, renova Limit Break e usos diários")
        f.button(cx + 214, cy + 58, 114, "Dia inteiro", "FFD.rest(sheet, true);", h=24, size=12, hint="Recuperação em dobro")
        f.label(cx, cy + 92, 328, field="c_silencio", role="A", size=12, name="zSil", h=20)
        f.cap(cx, cy + 112, 328, "Custo = nível da magia + MP extra. Toda magia sofre falha por armadura no FFd20.", size=10, wrap=True, h=30)

        cx, cy = f.panel(368, Y, 704, 190, title="Conjuradores")
        for i in range(4):
            y = cy + i * 36
            f.stripe(cx, y + 2, 5, 28, name="zCj%dCor" % i)
            f.val(cx + 12, y + 2, 140, "c_cj%dNome" % (i + 1), size=14, role="T", h=28)
            f.val(cx + 156, y + 2, 430, "c_cj%dInfo" % (i + 1), size=12, h=28)
            f.button(cx + 590, y + 3, 90, "Concentr.", "FFD.rollConcentration(sheet, %d);" % (i + 1), h=24, size=11,
                     name="zCjB%d" % i, hint="Rolar concentração")

        cx, cy = f.panel(8, Y + 198, 1064, 520, title="Magias conhecidas", right=260)
        f.button(1072 - 248, Y + 204, 112, "Ordenar", "self.lstMagias:sort();", h=24, size=12)
        f.button(1072 - 128, Y + 204, 112, "+ Magia", 'self.lstMagias:append();', h=24, size=12)
        item_header(f, 18, cy, SPELL_COLS)
        f.record_list(18, cy + 16, 1044, 520 - 38 - 22, "magias", "frmFFMagia", name="lstMagias", item_form="frmFFMagia",
                      sort='''local a, b = tonumber(nodeA.nivel) or 99, tonumber(nodeB.nivel) or 99;
				if a ~= b then return a - b; end;
				return utils.compareStringPtBr(nodeA.nome or "", nodeB.nome or "");''')
        H["magia"] = Y + 718

    # =========================== ITENS ===========================
    with page("itens"):
        cx, cy = f.panel(8, Y, 700, 230, title="Proteção", right=120)
        f.button(708 - 128, Y + 6, 112, "+ Proteção", 'self.lstArm:append();', h=24, size=12)
        item_header(f, 18, cy, ARM_COLS)
        f.record_list(18, cy + 16, 680, 230 - 38 - 22, "armaduras", "frmFFArmadura", name="lstArm", item_form="frmFFArmadura")

        cx, cy = f.panel(716, Y, 356, 230, title="Carga e gil")
        f.big(cx, cy, 160, "c_peso", size=24, align="leading")
        f.cap(cx + 100, cy + 10, 60, "lb", size=11)
        f.val(cx + 160, cy + 4, 172, "c_cargaEstado", size=16, role="A", align="trailing", h=24)
        f.bar(cx, cy + 36, 332, 12, "c_cargaBarra", "c_cargaBarraMax", "LB")
        for i, (t, fld) in enumerate([("leve", "c_cargaLeve"), ("média", "c_cargaMedia"), ("pesada", "c_cargaPesada")]):
            f.cap(cx + i * 112, cy + 52, 50, t, size=10)
            f.val(cx + i * 112 + 46, cy + 50, 60, fld, size=13, h=20)
        f.cap(cx, cy + 80, 110, "Força p/ carga", size=11)
        f.num(cx + 110, cy + 78, 46, "cargaFor", hint="Ajuste de Força só para carga")
        f.cap(cx + 170, cy + 80, 110, "Peso extra", size=11)
        f.num(cx + 260, cy + 78, 72, "pesoOutros", kind="float")
        f.cap(cx, cy + 122, 40, "Gil", size=14, bold=True)
        f.field(cx + 44, cy + 116, 170, "gil", h=30, kind="number", align="trailing", size=17)
        f.button(cx + 222, cy + 118, 110, "± Gil", '''
			Dialogs.inputQuery("Gil", "Quanto gil somar (negativo para gastar)?", "", function(v)
				local n = tonumber(v);
				if n ~= nil and sheet ~= nil then sheet.gil = (tonumber(sheet.gil) or 0) + n; end;
			end);''', h=26, size=12)
        f.cap(cx, cy + 158, 332, "A penalidade de carga não acumula com a da armadura (vale a pior).", size=10, wrap=True, h=28)

        cx, cy = f.panel(8, Y + 238, 700, 480, title="Inventário", right=120)
        f.button(708 - 128, Y + 244, 112, "+ Item", 'self.lstItens:append();', h=24, size=12)
        item_header(f, 18, cy, INV_COLS)
        f.record_list(18, cy + 16, 680, 480 - 38 - 22, "itens", "frmFFItem", name="lstItens", item_form="frmFFItem")

        cx, cy = f.panel(716, Y + 238, 356, 480, title="Tesouros e notas")
        f.text_editor(cx, cy, 332, 480 - 50, "tesouros", size=12)
        H["itens"] = Y + 718

    # =========================== ITENS MÁGICOS ===========================
    with page("magicos"):
        cx, cy = f.panel(8, Y, 1064, 720, title="Itens mágicos", right=260)
        f.button(1072 - 244, Y + 6, 104, "Ordenar", "self.lstMagicos:sort();", h=24, size=12, hint="Pela ordem do corpo")
        f.button(1072 - 136, Y + 6, 120, "+ Item mágico", 'self.lstMagicos:append();', h=24, size=12)
        item_header(f, 18, cy, MAG_COLS)
        f.record_list(18, cy + 16, 1044, 720 - 38 - 50, "itensMagicos", "frmFFItemMag", name="lstMagicos", item_form="frmFFItemMag",
                      sort='''local a, b = FFD.SLOT_ORDER[nodeA.slot or ""] or 99, FFD.SLOT_ORDER[nodeB.slot or ""] or 99;
				if a ~= b then return a - b; end;
				return utils.compareStringPtBr(nodeA.nome or "", nodeB.nome or "");''')
        f.cap(cx, Y + 720 - 32, 1040, "Equipados, os efeitos entram nos cálculos (bônus do mesmo tipo não acumulam). Faixa verde = "
                                       "equipado; vermelha = dois itens no mesmo espaço. Peso conta na carga.", size=11, wrap=True, h=28)
        H["magicos"] = Y + 720

    # =========================== MATERIA ===========================
    with page("materia"):
        cx, cy = f.panel(8, Y, 1064, 720, title="Materia", right=360)
        f.check(1072 - 360, Y + 7, 230, "materiaVarias", "Várias sintonizadas", hint="Só informativo: a regra de sintonia fica com a mesa")
        f.button(1072 - 128, Y + 6, 112, "+ Materia", 'self.lstMateria:append();', h=24, size=12)
        f.record_list(18, cy, 1044, 720 - 38 - 12, "materia", "frmFFMateria", layout="horizontalTiles", name="lstMateria",
                      item_form="frmFFMateria")
        H["materia"] = Y + 720

    # =========================== COMPANHEIROS ===========================
    with page("comp"):
        cx, cy = f.panel(8, Y, 250, 940, title="Companheiros")
        f.button(cx, cy, 226, "+ Companheiro", '''
			local n = self.lstComp:append();
			if n ~= nil then self.lstComp.selectedNode = n; end;''', h=26, size=12, kind="B")
        f.record_list(cx - 4, cy + 34, 236, 940 - 38 - 44, "companheiros", "frmFFCompSel", name="lstComp", item_form="frmFFCompSel",
                      onselect='''
				local n = self.lstComp.selectedNode;
				self.boxComp.node = n;
				self.boxComp.visible = n ~= nil;
				self.zCompVazio.visible = n == nil;''',
                      onend='''
				if self.lstComp.selectedNode == nil and sheet ~= nil then
					local nodes = NDB.getChildNodes(FFD.listNode(sheet, "companheiros"));
					if nodes[1] ~= nil then self.lstComp.selectedNode = nodes[1]; end;
				end;''')
        f.label(268, Y + 40, 800, text="Crie um companheiro (avatar, eidolon, animal, montaria) e selecione-o na lista.",
                role="C", size=13, align="center", name="zCompVazio")
        with f.group(266, Y, 806, 940, name="boxComp", visible=False, tag="dataScopeBox"):
            # identidade e recursos
            cx, cy = f.panel(0, 0, 806, 190, title="Ficha")
            f.image(cx, cy, 120, 138, "avatar")
            f.field(cx + 130, cy, 290, "nome", h=30, size=18, prompt="Nome")
            f.field(cx + 426, cy, 170, "tipo", h=30, prompt="avatar, eidolon, animal...")
            f.combo(cx + 602, cy, 180, "tamanho", [s_[1] for s_ in SIZES_L], [s_[0] for s_ in SIZES_L])
            f.cap(cx + 130, cy + 38, 60, "Espécie", size=11)
            f.field(cx + 190, cy + 36, 160, "raca", h=24)
            f.cap(cx + 358, cy + 38, 30, "DV", size=11)
            f.field(cx + 386, cy + 36, 90, "dv", h=24, align="center", prompt="4d10")
            f.cap(cx + 484, cy + 38, 70, "Alinham.", size=11)
            f.field(cx + 552, cy + 36, 230, "alinhamento", h=24)
            # PV
            f.cap(cx + 130, cy + 70, 30, "PV", size=12, bold=True)
            f.big(cx + 160, cy + 64, 150, "c_pvTxt", size=18, align="leading")
            f.bar(cx + 130, cy + 96, 300, 12, "c_pvBarra", "c_pvBarraMax", "HP")
            f.cap(cx + 314, cy + 70, 30, "atual", size=10, align="trailing")
            f.num(cx + 348, cy + 66, 44, "pv", h=24)
            f.cap(cx + 394, cy + 70, 32, "máx", size=10, align="trailing")
            f.num(cx + 430, cy + 66, 44, "pvMax", h=24)
            f.button(cx + 130, cy + 114, 70, "Dano", "self:_compDano(false);", h=24, size=12)
            f.button(cx + 204, cy + 114, 70, "Cura", "self:_compDano(true);", h=24, size=12)
            # MP
            f.cap(cx + 500, cy + 70, 30, "MP", size=12, bold=True)
            f.big(cx + 530, cy + 64, 110, "c_mpTxt", size=18, align="leading")
            f.bar(cx + 500, cy + 96, 282, 12, "c_mpBarra", "c_mpBarraMax", "MP")
            f.cap(cx + 640, cy + 70, 30, "atual", size=10, align="trailing")
            f.num(cx + 674, cy + 66, 40, "mp", h=24)
            f.cap(cx + 716, cy + 70, 26, "máx", size=10, align="trailing")
            f.num(cx + 744, cy + 66, 38, "mpMax", h=24)
            f.cap(cx + 290, cy + 118, 490, "Clique nos valores em destaque (atributos, TR, BMC, iniciativa) para rolar.", size=10)

            # atributos
            cx, cy = f.panel(0, 198, 236, 290, title="Atributos")
            for i, a in enumerate(["FOR", "DES", "CON", "INT", "SAB", "CAR"]):
                y = cy + i * 40
                f.label(cx, y, 60, text=a, role="T", size=16, h=30, onclick='FFD.compAttr(sheet, self.boxComp.node, "%s");' % a,
                        hint="Rolar teste")
                f.num(cx + 64, y + 2, 60, a, h=28, size=14)
                f.label(cx + 132, y, 72, field="c_%sModTxt" % a, role="A", size=18, align="center", h=30, bold=True,
                        onclick='FFD.compAttr(sheet, self.boxComp.node, "%s");' % a)

            # defesa
            cx, cy = f.panel(244, 198, 290, 290, title="Defesa")
            for i, (t, fld) in enumerate([("CA", "c_ca"), ("Toque", "c_caToque"), ("Surpr.", "c_caSurpreso")]):
                f.subpanel(cx + i * 90, cy, 84, 52)
                f.cap(cx + i * 90, cy + 2, 84, t, size=10, align="center")
                f.big(cx + i * 90, cy + 16, 84, fld, size=20)
            for i, (fld, t) in enumerate([("caNatural", "Nat."), ("caArmadura", "Arm."), ("caDeflexao", "Defl."),
                                         ("caEsquiva", "Esq."), ("caOutros", "Out.")]):
                f.cap(cx + i * 53, cy + 58, 48, t, size=10, align="center")
                f.num(cx + i * 53, cy + 74, 48, fld, h=24)
            for i, (key, t) in enumerate([("fort", "Fort"), ("ref", "Ref"), ("von", "Von")]):
                y = cy + 108 + i * 34
                f.label(cx, y, 56, field="c_%sTxt" % key, role="X", size=18, align="center", h=28,
                        onclick='FFD.compSave(sheet, self.boxComp.node, "%s");' % key, hint="Rolar")
                f.label(cx + 58, y + 2, 50, text=t, role="T", size=13, h=24,
                        onclick='FFD.compSave(sheet, self.boxComp.node, "%s");' % key)
                f.cap(cx + 112, y + 4, 36, "base", size=10, align="trailing")
                f.num(cx + 150, y + 2, 40, key + "Base", h=24)
                f.cap(cx + 192, y + 4, 34, "out.", size=10, align="trailing")
                f.num(cx + 228, y + 2, 38, key + "Outros", h=24)
            f.cap(cx, cy + 208, 160, "Bônus em todas as TR", size=10)
            f.num(cx + 160, cy + 206, 40, "trOutros", h=22)
            f.check(cx, cy + 230, 230, "mortoVivo", "Morto-vivo (Car na Fort)", size=11, h=20)

            # ofensiva
            cx, cy = f.panel(542, 198, 264, 290, title="Ofensiva")
            f.cap(cx, cy + 4, 70, "BBA", size=11)
            f.num(cx + 70, cy, 50, "bba", h=26)
            rows = [("BMC", "c_bmcTxt", "bmcOutros", "FFD.compCMB(sheet, self.boxComp.node);"),
                    ("DMC", "c_dmc", "dmcOutros", None),
                    ("Inic.", "c_iniTxt", "iniOutros", "FFD.compInit(sheet, self.boxComp.node);")]
            for i, (t, fld, o, click) in enumerate(rows):
                y = cy + 34 + i * 34
                f.cap(cx, y + 4, 70, t, size=11)
                f.label(cx + 70, y, 60, field=fld, role="X", size=18, h=28, onclick=click, hint="Rolar" if click else None)
                f.cap(cx + 132, y + 4, 40, "outros", size=10, align="trailing")
                f.num(cx + 176, y + 2, 50, o, h=24)
            f.cap(cx, cy + 142, 80, "Desloc.", size=11)
            f.field(cx + 70, cy + 140, 170, "desl", h=24, prompt="30 ft, voo 60 ft")
            f.cap(cx, cy + 172, 80, "Espaço", size=11)
            f.field(cx + 70, cy + 170, 170, "espaco", h=24, prompt="5 ft / alcance 5 ft")
            f.cap(cx, cy + 202, 80, "Sentidos", size=11)
            f.field(cx + 70, cy + 200, 170, "sentidos", h=24, prompt="visão no escuro 60 ft")

            # ataques
            cx, cy = f.panel(0, 496, 806, 220, title="Ataques", right=130)
            f.button(806 - 130, 502, 114, "+ Ataque", 'self.lstCompAtq:append();', h=24, size=12)
            item_header(f, 10, cy, COMP_ATK_COLS)
            f.record_list(10, cy + 16, 786, 220 - 38 - 24, "ataques", "frmFFCompAtaque", name="lstCompAtq",
                          item_form="frmFFCompAtaque")

            # perícias, especiais, afinidades
            cx, cy = f.panel(0, 724, 396, 216, title="Perícias", right=120)
            f.button(396 - 124, 730, 108, "+ Perícia", 'self.lstCompPer:append();', h=24, size=12)
            f.record_list(10, cy, 380, 216 - 38 - 10, "pericias", "frmFFCompPericia", name="lstCompPer",
                          item_form="frmFFCompPericia",
                          sort='return utils.compareStringPtBr(nodeA.nome or "", nodeB.nome or "");')
            cx, cy = f.panel(404, 724, 402, 216, title="Habilidades especiais e notas")
            f.text_editor(cx, cy, 378, 108, "especiais", size=12)
            f.cap(cx, cy + 114, 200, "Afinidades", size=11)
            for i, el in enumerate(AFF):
                e = ELEM[el]
                x = cx + (i % 4) * 95
                y = cy + 132 + (i // 4) * 24
                f.stripe(x, y + 2, 4, 18, color=e[2])
                f.combo(x + 6, y, 86, "af_" + el, [e[1][:5] + ": " + t for t in ["normal", "fraco", "forte", "imune", "absorve"]],
                        ["", "fraco", "forte", "imune", "absorve"], size=11, h=22)
        H["comp"] = Y + 940

    # =========================== NOTAS ===========================
    with page("notas"):
        cx, cy = f.panel(8, Y, 528, 720, title="História e aparência")
        f.rich(cx, cy, 504, 720 - 50, "historia")
        cx, cy = f.panel(544, Y, 528, 720, title="Anotações")
        f.rich(cx, cy, 504, 720 - 50, "anotacoes")
        H["notas"] = Y + 720

    # =========================== APARÊNCIA ===========================
    with page("tema"):
        cx, cy = f.panel(8, Y, 528, 330, title="Tema")
        f.cap(cx, cy + 4, 90, "Tema pronto", size=11)
        f.combo(cx + 90, cy, 200, "th_escolha", [t[1] for t in THEMES], [t[0] for t in THEMES])
        f.button(cx + 296, cy, 208, "Aplicar tema", '''
			local id = sheet.th_escolha or "cristal";
			FFD.loadPreset(sheet, id);''', h=24, size=12, kind="B", hint="Copia as cores do tema para os campos abaixo (você pode ajustar depois)")
        f.cap(cx, cy + 36, 90, "Fontes", size=11)
        f.combo(cx + 90, cy + 32, 200, "th_fonte", [x[1] for x in FONTS], [x[0] for x in FONTS])
        nums = [("th_zoom", "Zoom %", "100"), ("th_texto", "Texto %", "100"), ("th_radius", "Cantos", None),
                ("th_border", "Borda", None), ("th_gloss", "Brilho %", None), ("th_panelOp", "Painel %", "100")]
        for i, (fld, t, p) in enumerate(nums):
            x = cx + (i % 3) * 168
            y = cy + 70 + (i // 3) * 32
            f.cap(x, y + 3, 70, t, size=11)
            f.num(x + 70, y, 60, fld, prompt=p)
        f.cap(cx, cy + 140, 200, "Imagem de fundo", size=11)
        f.image(cx, cy + 158, 200, 112, "th_bgImg", name="imgBgPick")
        f.cap(cx + 212, cy + 160, 90, "Opacidade %", size=11)
        f.num(cx + 302, cy + 158, 60, "th_bgImgOp", prompt="35")
        f.cap(cx + 212, cy + 192, 290, "Esconder abas que a mesa não usa", size=11)
        f.check(cx + 212, cy + 210, 140, "th_ocultar_magia", "Magia", size=11)
        f.check(cx + 356, cy + 210, 140, "th_ocultar_materia", "Materia", size=11)
        f.check(cx + 212, cy + 232, 140, "th_ocultar_magicos", "Itens mágicos", size=11)
        f.check(cx + 356, cy + 232, 140, "th_ocultar_comp", "Companheiros", size=11)

        cx, cy = f.panel(544, Y, 528, 330, title="Cores")
        for i, (kid, t) in enumerate(THEME_KEYS):
            x = cx + (i % 2) * 252
            y = cy + (i // 2) * 34
            f.cap(x, y + 4, 110, t, size=11)
            f.swatch(x + 110, y, 40, 24, "sw_" + kid, 'self:_corAbrir("%s");' % kid)
            f.field(x + 156, y, 82, "th_" + kid, prompt="#RRGGBB", size=12)

        cx, cy = f.panel(8, Y + 338, 1064, 130, title="Amostra")
        f.cap(cx, cy, 120, "Rótulo", size=11)
        f.val(cx + 120, cy, 160, "nome", size=14)
        f.field(cx + 300, cy - 2, 200, "th_amostra", prompt="campo editável")
        f.button(cx + 510, cy - 2, 120, "Botão", 'showMessage("Botão comum");', h=26)
        f.button(cx + 640, cy - 2, 120, "Destaque", 'showMessage("Botão de destaque");', h=26, kind="B")
        f.bar(cx, cy + 36, 240, 14, "c_pvBarra", "c_pvBarraMax", "HP")
        f.bar(cx + 260, cy + 36, 240, 14, "c_mpBarra", "c_mpBarraMax", "MP")
        f.bar(cx + 520, cy + 36, 240, 14, "c_xpBarra", "c_xpBarraMax", "XP")
        f.cap(cx, cy + 60, 1000, "As cores ficam salvas na ficha: todos na mesa veem o mesmo visual. Fontes: Marcellus SC, Barlow "
                                 "Condensed (como FFd20 Barlow), VT323 e Jersey 10 (SIL Open Font License), embutidas no plugin.", size=10, wrap=True, h=30)

        cx, cy = f.panel(8, Y + 476, 1064, 132, title="Chat e rolagens")
        f.check(cx, cy, 500, "opcComoPersonagem", "Enviar mensagens como o personagem (nome e avatar)")
        f.check(cx, cy + 26, 500, "opcSecreta", "Rolagens secretas (só eu e o mestre)")
        f.check(cx, cy + 52, 500, "opcAvisoLB", "Avisar no chat quando o Limit Break ficar disponível")
        f.cap(cx + 520, cy, 520, "Clique no nome de um atributo, TR, perícia ou na iniciativa para rolar. Valores calculados ficam "
                                 "em destaque; o resto é editável. Fora de uma mesa, as rolagens aparecem numa janela.",
              size=11, wrap=True, h=60)
        H["tema"] = Y + 608

    page_h = max(v for v in H.values()) + 30
    total_h = PAGE_Y + 22 + page_h

    # popup de dano/cura
    def pop(p):
        p.cap(12, 42, 70, "Valor", size=11)
        p.num(80, 38, 80, "dmgValor", h=28, size=16)
        p.cap(170, 42, 70, "Elemento", size=11)
        p.combo(238, 38, 150, "dmgElem", [e[1] for e in ELEMENTS], [e[0] for e in ELEMENTS])
        p.check(12, 74, 200, "dmgNL", "Dano não letal")
        p.button(12, 104, 120, "Sofrer dano", '''
			FFD.applyDamage(sheet, sheet.dmgValor, sheet.dmgElem, FFD.B(sheet.dmgNL));
			self.popDano:close();''', h=28, kind="B")
        p.button(140, 104, 120, "Curar", '''
			FFD.heal(sheet, sheet.dmgValor);
			self.popDano:close();''', h=28)
        p.button(268, 104, 120, "Prévia", '''
			local d, why = FFD.affinityDamage(sheet, sheet.dmgValor, sheet.dmgElem);
			showMessage("Dano final: " .. d .. (why ~= "" and ("  (" .. why .. ")") or ""));''', h=28, hint="Mostra o dano depois das afinidades")
        p.cap(12, 140, 376, "Fraqueza ×1,5 · forte ×0,5 (mín. 1) depois da resistência · imune 0 · absorve cura. "
                            "PV temporários absorvem primeiro.", size=10, wrap=True, h=30)
    f.popup("popDano", 400, 180, pop, title="Dano e cura")

    # paleta de cores do tema
    f.popup("popCor", PALETTE_W, PALETTE_H, lambda p: palette(p, "Ou digite o código (#RRGGBB) no campo ao lado da amostra."),
            title="Escolher cor")

    f.depth -= 1
    f.emit("</layout>")
    f.depth -= 1
    f.emit("</scrollBox>")

    # ajusta alturas
    out = "\n".join(f.out)
    out = out.replace('name="root" left="0" top="0" width="%d" height="100"' % W,
                      'name="root" left="0" top="0" width="%d" height="%d"' % (W, total_h))
    f.out = out.split("\n")
    for tid in pages:
        f.out = [l.replace('name="pg_%s" left="0" top="%d" width="%d" height="900"' % (tid, PAGE_Y + 22, W),
                           'name="pg_%s" left="0" top="%d" width="%d" height="%d"' % (tid, PAGE_Y + 22, W, page_h)) for l in f.out]
    f.total_h = total_h

    f.scripts.append(MAIN_SCRIPT.replace("@W@", str(W)).replace("@H@", str(total_h))
                     .replace("@TABS@", "{\n\t\t" + ",\n\t\t".join(tabs_lua) + "\n\t}"))
    # o nó ainda pode estar carregando aqui: só solta o anterior; quem liga é o onNodeReady
    f.events.append(("onScopeNodeChanged", "self:_ffdDetach();"))
    f.events.append(("onNodeReady", "self:_ffdAttach();"))
    return f


MAIN_SCRIPT = r'''
require("ffd20.lua"); require("ffd20_calc.lua"); require("ffd20_roll.lua"); require("ffd20_theme.lua");
local W, H = @W@, @H@;
local observer = nil;
local attached = nil;
local themePending = false;

local TABDEFS = @TABS@;
self._ffdActiveTab = "geral";

-- os controles só existem depois deste script: resolve as abas na hora de usar
local function resolveTabs()
	if self._ffdTabs ~= nil then return; end;
	local tabs = {};
	for _, d in ipairs(TABDEFS) do
		tabs[#tabs + 1] = {id = d.id, w = d.w, opt = d.opt, label = self["tab_" .. d.id], mark = self["mk_" .. d.id],
		                   page = self["pg_" .. d.id]};
	end;
	self._ffdTabs = tabs;
end;

function self:_ffdListChanged() if sheet ~= nil then FFD.schedule(sheet); end; end;

local function applyZoom()
	local z = math.max(50, math.min(200, tonumber(sheet and sheet.th_zoom) or 100)) / 100;
	self.root.scale = z;
	self.spacer.width = W * z;
	self.spacer.height = H * z;
end;

local function applyBg()
	local img = FFD.S(sheet and sheet.th_bgImg);
	self.bgImg.visible = img ~= "";
	self.bgImg.opacity = math.max(0, math.min(100, tonumber(sheet and sheet.th_bgImgOp) or 35)) / 100;
end;

local function layoutTabs()
	resolveTabs();
	local x = 14;
	local activeHidden = false;

	for _, t in ipairs(self._ffdTabs) do
		local hidden = t.opt and sheet ~= nil and FFD.B(sheet["th_ocultar_" .. t.id]);
		t.label.visible = not hidden;
		if hidden then
			t.mark.visible = false;
			if self._ffdActiveTab == t.id then activeHidden = true; end;
		else
			t.label.left = x;
			t.mark.left = x + 6;
			x = x + t.w + 4;
		end;
	end;

	if activeHidden then FFD.selectTab(self, "geral"); end;
end;

-- estado visual que depende de valores calculados (cores de alerta)
local function paintState()
	if sheet == nil then return; end;
	local t = FFD.themeOf(sheet);
	local st = FFD.S(sheet.c_lbState);
	local col = t.muted;
	if st == "pronto" then col = t.lb; elseif st == "bloqueado" then col = "#B04BE0"; elseif st == "esgotado" then col = t.muted; end;
	self.zLbEstado.fontColor = col;
	self.zLbGlow.color = (st == "pronto") and t.lb or FFD.withAlpha(t.lb, 0.25);

	local pv, pvMax = FFD.N(sheet.pvAtual), FFD.N(sheet.c_pvMax);
	self.zPvTxt.fontColor = (pv <= 0) and "#FF5A4E" or ((pvMax > 0 and pv <= FFD.N(sheet.c_lbLimiar)) and t.lb or t.text);
	self.zTemp.text = FFD.N(sheet.pvTemp) > 0 and ("+" .. FFD.N(sheet.pvTemp) .. " temp") or "";
	if FFD.N(sheet.pvNaoLetal) > 0 then self.zTemp.text = self.zTemp.text .. "  NL " .. FFD.N(sheet.pvNaoLetal); end;

	local hasMP = FFD.S(sheet.c_temMP) == "1";
	self.zMpTxt.opacity = hasMP and 1 or 0.35;
	self.zSilence.text = FFD.S(sheet.c_silencio) == "1" and "SILENCIADO" or "";
	self.zSil.text = FFD.S(sheet.c_silencio) == "1" and "Silenciado: não pode conjurar." or "";

	for i = 0, 3 do
		local c = FFD.S(sheet["c_cj" .. (i + 1) .. "Cor"]);
		self["zCj" .. i .. "Cor"].color = c ~= "" and c or "#00000000";
		self["zCjB" .. i].visible = FFD.S(sheet["c_cj" .. (i + 1) .. "Nome"]) ~= "";
	end;

	self.zEsp.fontColor = FFD.S(sheet.c_espExcesso) == "1" and "#FF5A4E" or t.text;
	self.zFeat.fontColor = FFD.S(sheet.c_featExcesso) == "1" and "#FF5A4E" or t.text;
end;

local function paintSwatches()
	local t = FFD.themeOf(sheet);
	for _, k in ipairs(FFD.THEME_KEYS) do
		local sw = self["sw_" .. k.id];
		if sw ~= nil then pcall(function() sw.color = t[k.id]; end); end;
	end;
end;

function self:_corAbrir(key)
	self._corKey = key;
	local sw = self["sw_" .. key];
	self.popCor:show("bottom", sw);
end;

function self:_corEscolher(c)
	if sheet ~= nil and self._corKey ~= nil then sheet["th_" .. self._corKey] = c; end;
	self.popCor:close();
end;

local function retheme()
	themePending = false;
	if sheet == nil then return; end;
	self._ffdSheet = sheet;
	FFD.applyTheme(self, ROLES, SIZES, sheet);
	paintSwatches();
	FFD.rethemeChildren(sheet);
	applyZoom();
	applyBg();
	layoutTabs();
	paintState();
end;

local function scheduleTheme()
	if themePending then return; end;
	themePending = true;
	setTimeout(retheme, 30);
end;

local function onRecalc(s)
	FFD.refreshChildren(s);
	paintState();
end;

-- reordena a lista quando muda o campo que define a ordem (nível da magia, tipo
-- da habilidade, espaço do item). O nome fica de fora: a linha pularia enquanto
-- a pessoa digita; para ele há o botão Ordenar e a ordenação ao adicionar.
local RESORT_KEYS = {nivel = true, tipo = true, slot = true};
local RESORT_LISTS = {magias = "lstMagias", habClasse = "lstHab", feats = "lstFeats", racas = "lstTracos",
                      itensMagicos = "lstMagicos"};
local resortPending = {};

local function scheduleResort(node)
	if sheet == nil or node == nil then return; end;
	local parent = NDB.getParent(node);
	if parent == nil or NDB.getParent(parent) ~= sheet then return; end;

	for field, ctrl in pairs(RESORT_LISTS) do
		if sheet[field] == parent and not resortPending[ctrl] then
			resortPending[ctrl] = true;
			setTimeout(function()
				resortPending[ctrl] = nil;
				local c = self[ctrl];
				if c ~= nil then pcall(function() c:sort(); end); end;
			end, 50);
		end;
	end;
end;

function self:_ffdDetach()
	if sheet == attached then return; end;
	if observer ~= nil then observer.enabled = false; observer = nil; end;
	if attached ~= nil then FFD.offRecalc(attached, onRecalc); end;
	attached = nil;
end;

-- chamado no onNodeReady: escrever no NDB antes disso dá "NodeDatabase is still loading"
function self:_ffdAttach()
	if sheet == attached then return; end;

	self:_ffdDetach();
	attached = sheet;
	if sheet == nil then return; end;

	resolveTabs();
	FFD.initSheet(sheet);
	observer = NDB.newObserver(sheet);

	observer.onDeepChanged = function(node, attribute)
		local a = tostring(attribute or "");
		if a:sub(1, 2) == "c_" then return; end;
		if a:sub(1, 3) == "th_" then scheduleTheme(); return; end;
		if RESORT_KEYS[a] then scheduleResort(node); end;
		FFD.schedule(sheet);
	end;

	observer.onDeepChildAdded = function() FFD.schedule(sheet); end;
	observer.onDeepChildRemoved = function() FFD.schedule(sheet); end;

	FFD.onRecalc(sheet, onRecalc);
	FFD.selectTab(self, self._ffdActiveTab or "geral");
	retheme();
	FFD.recalcNow(sheet);
end;

function self:_dano(heal)
	if sheet == nil then return; end;
	self.popDano:show("bottom", self.zPvTxt);
end;

-- dano/cura no companheiro selecionado (popups não pegam o escopo do dataScopeBox)
function self:_compDano(heal)
	local c = self.boxComp.node;
	if c == nil or sheet == nil then return; end;

	if heal then
		Dialogs.inputQuery("Curar " .. FFD.compName(c), "Quantos PV?", "", function(v) FFD.compHeal(sheet, c, v); end);
		return;
	end;

	local names = {};
	for i, e in ipairs(FFD.ELEMENTS) do names[i] = e.nome; end;
	Dialogs.choose("Elemento do dano", names, function(ok, idx)
		if not ok then return; end;
		local el = FFD.ELEMENTS[idx] and FFD.ELEMENTS[idx].id or "fisico";
		Dialogs.inputQuery("Dano em " .. FFD.compName(c), "Quanto dano?", "", function(v) FFD.compDamage(sheet, c, v, el); end);
	end);
end;

function self:_descanso()
	Dialogs.choose("Descanso", {"8 horas (noite)", "Dia inteiro de repouso"}, function(ok, idx)
		if ok and sheet ~= nil then FFD.rest(sheet, idx == 2); end;
	end);
end;
'''


# ----------------------------------------------------------------------------
# Prévia PNG
# ----------------------------------------------------------------------------

SAMPLE = {
    "c_pvTxt": "38 / 52", "pvTemp": "+5 temp", "c_mpTxt": "21 / 30", "c_lbTxt": "2 / 2", "c_lbEstado": "PV até 26",
    "c_jobsResumo": "Mago Vermelho 6 · sub Ladrão 3", "c_nivel": "6", "c_xpTxt": "17.400 / 23.000",
    "c_buffsResumo": "Ataque +2 · CA +2 · Reflexos +1 · Desloc. +30 · ataque extra", "c_featTxt": "3 / 3",
    "c_featBonusTxt": "+1 bônus", "c_modsTxt": "Haste · +1d6 precisão", "c_efeitos": "CA +1 deflexão · Todas TR +1 resistência",
    "c_cargasTxt": "", "c_resumo": "PV 30/42 · CA 19", "c_rolInfo": "", "c_pvRolAviso": "", "c_ca": "18", "c_caToque": "13", "c_caSurpreso": "15", "c_iniTxt": "+4",
    "c_deslCurto": "30 ft", "c_bba": "+4", "c_FOR": "12", "c_DES": "16", "c_CON": "14", "c_INT": "12", "c_SAB": "10",
    "c_CAR": "17", "c_FORModTxt": "+1", "c_DESModTxt": "+3", "c_CONModTxt": "+2", "c_INTModTxt": "+1", "c_SABModTxt": "+0",
    "c_CARModTxt": "+3", "c_xpProx": "23.000", "c_gradTxt": "30 / 36", "c_aumentos": "1",
    "c_espTxt": "4 / 5", "c_caDetalhe": "10 + Arm 4 + Esc 0 + Des 3 + Tam 0 + Nat 0 + Defl 1 + Esq 0 + Outros 0",
    "c_maxDes": "4", "c_acpTxt": "-1", "c_falhaTxt": "15%", "c_armadurasTxt": "Couro batido, Anel de proteção",
    "c_fortTxt": "+6", "c_refTxt": "+8", "c_vonTxt": "+4", "c_fortBase": "2", "c_refBase": "5", "c_vonBase": "2",
    "c_fortAtr": "2", "c_refAtr": "3", "c_vonAtr": "0", "c_fortEf": "0", "c_refEf": "1", "c_vonEf": "0",
    "c_bbaTxt": "+4", "c_bmcTxt": "+5", "c_dmc": "18", "c_deslTxt": "30 ft · 6 q · 9 m", "c_nivelSub": "3",
    "c_pvMax": "52", "c_mpMax": "30", "c_lbMax": "2", "c_lbLimiar": "26",
    "c_pvDetalhe": "Dados 40 · CON +2×6 · Favorecida 0 · Robusto 0 · Outros 0", "c_info": "NC 6 · CAR +3 · CD 13 + nível · Magia até 2º",
    "c_tr": "+5 / +2 / +2", "c_pv": "40", "c_mp": "21", "c_totalTxt": "+9", "c_atqTxt": "+8 / +8", "c_danoTxt": "1d6+1 fogo",
    "c_critTxt": "18–20/×2", "c_custoTxt": "2 MP", "c_cdTxt": "CD 15", "c_mpTxt2": "", "c_cj1Nome": "Mago Vermelho",
    "c_cj1Info": "NC 6 · CAR +3 · CD base 13 · Concentração +9 · até 2º · 21 MP", "c_peso": "38,5", "c_cargaEstado": "Leve",
    "c_cargaLeve": "43", "c_cargaMedia": "86", "c_cargaPesada": "130", "c_xpAviso": "", "nome": "Ashe",
    "c_silencio": "",
}


def preview(main, path, tab="geral"):
    from PIL import Image, ImageDraw, ImageFont
    fontdir = "/tmp/claude-0/s/717786337467/scratchpad/fonts"

    def font(role, size):
        fn = "MarcellusSC-Regular.ttf" if role in ("T", "X", "TAB") else "FFd20Barlow-Regular.ttf"
        p = os.path.join(PLUGIN, "fonts", fn)
        if not os.path.exists(p):
            p = os.path.join(fontdir, fn)
        try:
            return ImageFont.truetype(p, int(size * 1.33))
        except Exception:
            return ImageFont.load_default()

    T = PREVIEW

    def lum(c):
        c = c.lstrip("#")
        return (0.2126 * int(c[0:2], 16) + 0.7152 * int(c[2:4], 16) + 0.0722 * int(c[4:6], 16)) / 255

    def tab_on(T):  # igual a FFD.readableOn
        for k in ("title", "accent", "edge", "text", "panel"):
            if abs(lum(T[k]) - lum(T["bg"])) >= 0.4:
                return T[k]
        return "#FFFFFF" if lum(T["bg"]) < 0.5 else "#000000"
    H_ = main.total_h
    img = Image.new("RGB", (W, H_), T["bg"])
    d = ImageDraw.Draw(img, "RGBA")

    def hexc(c, a=255):
        c = c.lstrip("#")
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)

    def draw(items, ox=0, oy=0, depth=0):
        hidden = 0
        for kind, x, y, w, h, role, text, ex in items:
            if kind == "group_start":
                if hidden or (role and role.startswith("pg_") and role != "pg_" + tab):
                    hidden += 1
                continue
            if kind == "group_end":
                if hidden:
                    hidden -= 1
                continue
            if hidden:
                continue
            x += ox
            y += oy
            if kind == "rect":
                if role == "P":
                    d.rounded_rectangle([x, y, x + w, y + h], 6, fill=hexc(T["panel"]), outline=hexc(T["edge"]), width=2)
                else:
                    d.rounded_rectangle([x, y, x + w, y + h], 3, fill=(255, 255, 255, 14), outline=hexc(T["fieldEdge"], 120))
            elif kind == "gloss":
                for i in range(h):
                    a = int(46 * (1 - i / h))
                    d.line([x, y + i, x + w, y + i], fill=(255, 255, 255, a))
            elif kind == "line":
                d.line([x, y, x + w, y], fill=hexc(T["rule"]))
            elif kind == "text":
                col = {"T": T["title"], "C": T["muted"], "V": T["text"], "X": T["text"], "A": T["accent"], "TAB": tab_on(T)}.get(role, T["text"])
                f_ = font(role, ex.get("size", 12))
                if text.startswith("{") and text.endswith("}"):
                    text = SAMPLE.get(text[1:-1], "—" if text[1:3] == "c_" else "")
                bb = d.textbbox((0, 0), text, font=f_)
                tw = bb[2] - bb[0]
                tx = x if ex.get("align") in (None, "leading") else (x + (w - tw) / 2 if ex.get("align") == "center" else x + w - tw)
                d.text((tx, y + (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f_, fill=hexc(col))
            elif kind == "field":
                d.rounded_rectangle([x, y, x + w, y + h], 3, fill=hexc(T["field"]), outline=hexc(T["fieldEdge"]))
                if text:
                    f_ = font("E", 11)
                    d.text((x + 5, y + 4), text, font=f_, fill=hexc(T["muted"], 140))
                if ex.get("combo"):
                    d.polygon([(x + w - 12, y + h / 2 - 2), (x + w - 6, y + h / 2 - 2), (x + w - 9, y + h / 2 + 2)], fill=hexc(T["muted"]))
            elif kind == "check":
                d.rectangle([x + 2, y + 5, x + 14, y + 17], outline=hexc(T["text"]))
                d.text((x + 20, y + 3), text, font=font("CHK", 11), fill=hexc(T["text"]))
            elif kind == "button":
                if role == "B":
                    d.rounded_rectangle([x, y, x + w, y + h], 3, fill=hexc(T["accent"]))
                    col = T["accentText"]
                else:
                    d.rounded_rectangle([x, y, x + w, y + h], 3, fill=(255, 255, 255, 10), outline=hexc(T["rule"]))
                    col = T["text"]
                f_ = font("BT", 12)
                bb = d.textbbox((0, 0), text, font=f_)
                d.text((x + (w - (bb[2] - bb[0])) / 2, y + (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f_, fill=hexc(col))
            elif kind == "bar":
                d.rounded_rectangle([x, y, x + w, y + h], 2, fill=hexc(T["field"]), outline=hexc(T["fieldEdge"]))
                c = {"HP": T["hp"], "MP": T["mp"], "LB": T["lb"], "XP": T["xp"]}[role]
                d.rectangle([x + 2, y + 2, x + 2 + (w - 4) * 0.66, y + h - 2], fill=hexc(c))
            elif kind == "stripe":
                d.rectangle([x, y, x + w, y + h], fill=hexc(ex.get("color", "#888888")))
            elif kind == "color":
                d.rectangle([x, y, x + w, y + h], fill=(200, 80, 80, 255), outline=hexc(T["fieldEdge"]))
            elif kind == "list":
                d.rectangle([x, y, x + w, y + h], outline=hexc(T["fieldEdge"], 90))
                sub = FORMS.get(ex.get("form"))
                if sub is not None:
                    iy, ix = y, x
                    for _ in range(3):
                        draw(sub.prev, ix, iy, depth + 1)
                        if ex.get("layout") == "horizontalTiles" and ix + 2 * sub.width + 8 <= x + w:
                            ix += sub.width + 8
                        else:
                            ix = x
                            iy += sub.height + 4
                        if iy + sub.height > y + h:
                            break

    draw(main.prev)
    img.convert("RGB").save(path)


# ----------------------------------------------------------------------------

def main():
    build_job()
    build_skill()
    build_attack()
    build_spell()
    for lst in ("habClasse", "feats", "racas"):
        build_ability(lst)
    build_limit()
    build_armor()
    build_item()
    build_materia()
    build_magic_item()
    build_comp_selector()
    build_comp_attack()
    build_comp_skill()
    m = build_main()

    files = {"frmFFd20": "ficha.lfm", "frmFFJob": "item_job.lfm", "frmFFPericia": "item_pericia.lfm",
             "frmFFAtaque": "item_ataque.lfm", "frmFFMagia": "item_magia.lfm", "frmFFHab": "item_habilidade.lfm",
             "frmFFFeat": "item_feat.lfm", "frmFFTraco": "item_traco.lfm",
             "frmFFLimite": "item_limite.lfm", "frmFFArmadura": "item_armadura.lfm", "frmFFItem": "item_item.lfm",
             "frmFFMateria": "item_materia.lfm", "frmFFItemMag": "item_magico.lfm",
             "frmFFCompSel": "item_comp_lista.lfm", "frmFFCompAtaque": "item_comp_ataque.lfm",
             "frmFFCompPericia": "item_comp_pericia.lfm"}
    # .lfm de versões antigas que não existem mais
    for old in ("item_efeito.lfm", "item_companheiro.lfm"):
        p = os.path.join(PLUGIN, old)
        if os.path.exists(p):
            os.remove(p)
    for name, f in FORMS.items():
        with open(os.path.join(PLUGIN, files[name]), "w", encoding="utf-8") as fh:
            fh.write(f.render())

    args = sys.argv[1:]
    if "--preview" in args:
        out = args[args.index("--preview") + 1]
        tabs = [t[0] for t in TABS]
        for t in tabs:
            preview(m, out.replace(".png", "_%s.png" % t), tab=t)
    print("ok:", len(FORMS), "forms; altura", m.total_h)


if __name__ == "__main__":
    main()
