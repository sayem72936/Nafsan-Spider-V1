#!/usr/bin/env python3
"""Builds NafsanSpider_Controller.aia - an MIT App Inventor project (Android).

Import it at https://ai2.appinventor.mit.edu  ->  Projects -> Import project (.aia)
Then Build -> Android App (.apk) and install it on the phone.

The app sends the single-character commands of Arduino/NafsanSpiderV1/NafsanSpiderV1.ino over
Bluetooth (HC-05 / HC-06). Movement buttons drive while held and stop when released; the held
command is repeated every 200 ms so the robot's connection-lost failsafe stays happy.
"""
import json
import os
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = "NafsanSpider_Controller"

ORANGE, DARKBG, PANEL, RED, CYAN, GREY, WHITE, PURPLE = (
    "&HFFFF6D00", "&HFF12161F", "&HFF263238", "&HFFD50000", "&HFF00B8D4", "&HFF455A64", "&HFFFFFFFF",
    "&HFF6A1B9A")

_uuid = [1000]


def comp(ctype, name, version, **props):
    _uuid[0] += 7919
    d = {"$Name": name, "$Type": ctype, "$Version": str(version), "Uuid": str(_uuid[0])}
    d.update({k: str(v) for k, v in props.items()})
    return d


def button(name, text, color=ORANGE, width=-1030, height=80, size=28, **kw):
    return comp("Button", name, 6, Text=text, BackgroundColor=color, TextColor=WHITE, FontBold="True",
                FontSize=size, Shape=1, Width=width, Height=height, **kw)


def hrow(name, children, **kw):
    d = comp("HorizontalArrangement", name, 3, AlignHorizontal=3, AlignVertical=2, Width=-2, **kw)
    d["$Components"] = children
    return d


def label(name, text, size=14, color=WHITE, bold=False, **kw):
    p = dict(Text=text, FontSize=size, TextColor=color, TextAlignment=1, Width=-2)
    if bold:
        p["FontBold"] = "True"
    p.update(kw)
    return comp("Label", name, 4, **p)


def gap(name, h=10):
    return comp("Label", name, 4, Height=h, Width=-2, Text="")


def spacer(name, w=6):
    return comp("Label", name, 4, Width=w, Text="")


# name, text, command, colour.  Held buttons: drive while pressed.
DPAD = [
    [("btnFL", "↖", "G", PANEL), ("btnF", "▲", "F", ORANGE), ("btnFR", "↗", "I", PANEL)],
    [("btnL", "⟲", "L", ORANGE), ("btnStop", "■", "S", RED), ("btnR", "⟳", "R", ORANGE)],
    [("btnBL", "↙", "H", PANEL), ("btnB", "▼", "B", ORANGE), ("btnBR", "↘", "J", PANEL)],
]
HOLD = [b for row in DPAD for b in row if b[2] != "S"] + [("btnCrabL", "◀ CRAB", "Y", PANEL),
                                                          ("btnCrabR", "CRAB ▶", "T", PANEL)]
# one-shot buttons: name, text, command, status text (None = no status change)
ACTIONS = [("btnStand", "STAND", "P", "Standing"), ("btnSit", "SIT", "O", "Resting"),
           ("btnWave", "WAVE", "W", "Waving hello"), ("btnDance", "DANCE", "E", "Dancing"),
           ("btnPush", "PUSH-UPS", "Z", "Push-ups"),
           ("btnManual", "MANUAL", "M", "Manual"), ("btnAvoid", "AUTO AVOID", "A", "Auto obstacle avoid"),
           ("btnLower", "BODY ▼", "u", None), ("btnHigher", "BODY ▲", "U", None),
           ("btnCal", "CALIBRATE", "C", "Calibrate: all servos at 90°")]


def build_scm():
    comps = [
        label("lblTitle", "NAFSAN SPIDER V1", 28, ORANGE, True),
        label("lblSub", "4-legged walking robot", 13, "&HFF90A4AE"),
        gap("gap1", 6),
        hrow("rowConn", [
            comp("ListPicker", "lpConnect", 9, Text="CONNECT", BackgroundColor=CYAN, TextColor=WHITE,
                 FontBold="True", FontSize=16, Shape=1, Width=-1046, Height=50,
                 Title="Pick your HC-05 / HC-06"),
            spacer("sp0", 10),
            button("btnDisconnect", "DISCONNECT", GREY, -1046, 50, 16),
        ]),
        label("lblStatus", "● Not connected", 15, "&HFFFF5252", True),
        label("lblTele", "Eyes -- cm   Battery --", 15, CYAN, True),
        gap("gap2", 8),
    ]
    for i, row in enumerate(DPAD):
        kids = []
        for j, (n, t, _c, col) in enumerate(row):
            kids.append(button(n, t, col, -1028, 78, 30))
            if j < 2:
                kids.append(spacer(f"sp{i}{j}", 8))
        comps.append(hrow(f"rowPad{i}", kids))
        comps.append(gap(f"gapPad{i}", 7))
    comps += [
        hrow("rowCrab", [button("btnCrabL", "◀ CRAB", PANEL, -1046, 56, 16), spacer("spc", 10),
                         button("btnCrabR", "CRAB ▶", PANEL, -1046, 56, 16)]),
        gap("gap3", 6),
        label("lblSpeed", "Speed: 7", 15, WHITE, True),
        comp("Slider", "sldSpeed", 2, MinValue=1, MaxValue=10, ThumbPosition=7, Width=-1090,
             ColorLeft=ORANGE, ColorRight=GREY),
        gap("gap4", 6),
        hrow("rowAct1", [button("btnStand", "STAND", PURPLE, -1031, 52, 13), spacer("spa1"),
                         button("btnSit", "SIT", PURPLE, -1031, 52, 13), spacer("spa2"),
                         button("btnWave", "WAVE", PURPLE, -1031, 52, 13)]),
        gap("gap5", 6),
        hrow("rowAct2", [button("btnDance", "DANCE", PURPLE, -1031, 52, 13), spacer("spa3"),
                         button("btnPush", "PUSH-UPS", PURPLE, -1031, 52, 13), spacer("spa4"),
                         button("btnHorn", "HORN", PANEL, -1031, 52, 13)]),
        gap("gap6", 6),
        hrow("rowModes", [button("btnManual", "MANUAL", PANEL, -1031, 52, 13), spacer("spm1"),
                          button("btnAvoid", "AUTO AVOID", PANEL, -1031, 52, 13), spacer("spm2"),
                          button("btnGait", "GAIT: TROT", PANEL, -1031, 52, 13)]),
        gap("gap7", 6),
        hrow("rowBody", [button("btnLower", "BODY ▼", GREY, -1031, 48, 13), spacer("spb1"),
                         button("btnHigher", "BODY ▲", GREY, -1031, 48, 13), spacer("spb2"),
                         button("btnCal", "CALIBRATE", GREY, -1031, 48, 12)]),
        label("lblMode", "Mode: Manual", 14, "&HFF90A4AE"),
        comp("BluetoothClient", "BluetoothClient1", 5, DelimiterByte=10),
        comp("Clock", "Clock1", 3, TimerInterval=200),
    ]
    form = comp("Form", "Screen1", 27, AppName=PROJ, Title="NAFSAN Spider V1", BackgroundColor=DARKBG,
                AlignHorizontal=3, Scrollable="True", ScreenOrientation="portrait", Sizing="Responsive",
                VersionName="1.0", PrimaryColor=ORANGE, PrimaryColorDark="&HFFE65100", AccentColor=CYAN,
                Theme="AppTheme", ShowListsAsJson="True")
    form["Uuid"] = "0"
    form["$Components"] = comps
    data = {"authURL": ["ai2.appinventor.mit.edu"], "YaVersion": "208", "Source": "Form", "Properties": form}
    return "#|\n$JSON\n" + json.dumps(data, ensure_ascii=True) + "\n|#"


# ---------------------------------------------------------------- blocks
def text(t):
    return f'<block type="text"><field name="TEXT">{escape(t)}</field></block>'


def num(n):
    return f'<block type="math_number"><field name="NUM">{n}</field></block>'


def boolean(b):
    return f'<block type="logic_boolean"><field name="BOOL">{"TRUE" if b else "FALSE"}</field></block>'


def nxt(stmts):
    if not stmts:
        return ""
    head, rest = stmts[0], stmts[1:]
    if rest:
        head = head[: -len("</block>")] + f"<next>{nxt(rest)}</next></block>"
    return head


def event(ctype, inst, ev, body, x=0, y=0):
    return (f'<block type="component_event" x="{x}" y="{y}"><mutation component_type="{ctype}" '
            f'is_generic="false" instance_name="{inst}" event_name="{ev}"></mutation>'
            f'<field name="COMPONENT_SELECTOR">{inst}</field>'
            f'<statement name="DO">{nxt(body)}</statement></block>')


def setp(ctype, inst, prop, value):
    return (f'<block type="component_set_get"><mutation component_type="{ctype}" set_or_get="set" '
            f'property_name="{prop}" is_generic="false" instance_name="{inst}"></mutation>'
            f'<field name="COMPONENT_SELECTOR">{inst}</field><field name="PROP">{prop}</field>'
            f'<value name="VALUE">{value}</value></block>')


def getp(ctype, inst, prop):
    return (f'<block type="component_set_get"><mutation component_type="{ctype}" set_or_get="get" '
            f'property_name="{prop}" is_generic="false" instance_name="{inst}"></mutation>'
            f'<field name="COMPONENT_SELECTOR">{inst}</field><field name="PROP">{prop}</field></block>')


def method(ctype, inst, meth, args=()):
    a = "".join(f'<value name="ARG{i}">{v}</value>' for i, v in enumerate(args))
    return (f'<block type="component_method"><mutation component_type="{ctype}" method_name="{meth}" '
            f'is_generic="false" instance_name="{inst}"></mutation>'
            f'<field name="COMPONENT_SELECTOR">{inst}</field>{a}</block>')


def gget(name):
    return f'<block type="lexical_variable_get"><field name="VAR">global {name}</field></block>'


def gset(name, value):
    return (f'<block type="lexical_variable_set"><field name="VAR">global {name}</field>'
            f'<value name="VALUE">{value}</value></block>')


def gdecl(name, value, x, y):
    return (f'<block type="global_declaration" x="{x}" y="{y}"><field name="NAME">{name}</field>'
            f'<value name="VALUE">{value}</value></block>')


def if_(cond, then, else_=None):
    m = '<mutation else="1"></mutation>' if else_ is not None else ""
    e = f'<statement name="ELSE">{nxt(else_)}</statement>' if else_ is not None else ""
    return (f'<block type="controls_if">{m}<value name="IF0">{cond}</value>'
            f'<statement name="DO0">{nxt(then)}</statement>{e}</block>')


def choose(cond, a, b):
    return (f'<block type="controls_choose"><value name="TEST">{cond}</value>'
            f'<value name="THENRETURN">{a}</value><value name="ELSERETURN">{b}</value></block>')


def compare(op, a, b):
    return (f'<block type="math_compare"><field name="OP">{op}</field>'
            f'<value name="A">{a}</value><value name="B">{b}</value></block>')


def minus(a, b):
    return (f'<block type="math_subtract"><value name="A">{a}</value><value name="B">{b}</value></block>')


def join(*parts):
    v = "".join(f'<value name="ADD{i}">{p}</value>' for i, p in enumerate(parts))
    return f'<block type="text_join"><mutation items="{len(parts)}"></mutation>{v}</block>'


def negate(v):
    return f'<block type="logic_negate"><value name="BOOL">{v}</value></block>'


def color(hexrgb):
    return f'<block type="color_black"><field name="COLOR">#{hexrgb}</field></block>'


def send(v):
    return (f'<block type="procedures_callnoreturn"><mutation name="send"><arg name="c"></arg></mutation>'
            f'<field name="PROCNAME">send</field><value name="ARG0">{v}</value></block>')


CONNECTED = getp("BluetoothClient", "BluetoothClient1", "IsConnected")


def status_mode(t):
    return setp("Label", "lblMode", "Text", text("Mode: " + t))


def build_bky():
    B = [gdecl("cmd", text("S"), 20, 20), gdecl("held", boolean(False), 20, 70),
         gdecl("trot", boolean(True), 20, 120)]

    body = if_(CONNECTED, [method("BluetoothClient", "BluetoothClient1", "SendText",
                                  ['<block type="lexical_variable_get"><field name="VAR">c</field></block>'])])
    B.append('<block type="procedures_defnoreturn" x="20" y="180"><mutation><arg name="c"></arg></mutation>'
             f'<field name="NAME">send</field><field name="VAR0">c</field>'
             f'<statement name="STACK">{body}</statement></block>')

    # connect / disconnect
    B.append(event("ListPicker", "lpConnect", "BeforePicking", [
        setp("ListPicker", "lpConnect", "Elements",
             getp("BluetoothClient", "BluetoothClient1", "AddressesAndNames"))], 20, 320))
    B.append(event("ListPicker", "lpConnect", "AfterPicking", [
        if_(method("BluetoothClient", "BluetoothClient1", "Connect",
                   [getp("ListPicker", "lpConnect", "Selection")]),
            [setp("Label", "lblStatus", "Text", text("● Connected - Spider ready")),
             setp("Label", "lblStatus", "TextColor", color("00E676")),
             send(text("#"))],
            [setp("Label", "lblStatus", "Text", text("● Connection failed - try again")),
             setp("Label", "lblStatus", "TextColor", color("FF5252"))])], 20, 420))
    B.append(event("Button", "btnDisconnect", "Click", [
        send(text("D")),
        method("BluetoothClient", "BluetoothClient1", "Disconnect"),
        setp("Label", "lblStatus", "Text", text("● Not connected")),
        setp("Label", "lblStatus", "TextColor", color("FF5252"))], 20, 640))

    # held movement buttons
    y = 760
    for name, _t, c, _col in HOLD:
        B.append(event("Button", name, "TouchDown", [
            gset("cmd", text(c)), gset("held", boolean(True)), send(text(c))], 20, y))
        B.append(event("Button", name, "TouchUp", [
            gset("held", boolean(False)), gset("cmd", text("S")), send(text("S")), send(text("S"))], 420, y))
        y += 110
    B.append(event("Button", "btnStop", "Click", [
        gset("held", boolean(False)), gset("cmd", text("S")), send(text("S"))], 20, y))

    # clock: repeat the held command + show the robot's telemetry line
    B.append(event("Clock", "Clock1", "Timer", [
        if_(gget("held"), [send(gget("cmd"))]),
        if_(CONNECTED, [
            if_(compare("GT", getp("BluetoothClient", "BluetoothClient1", "BytesAvailableToReceive"), num(0)),
                [setp("Label", "lblTele", "Text",
                      method("BluetoothClient", "BluetoothClient1", "ReceiveText", [num(-1)]))])])], 820, 20))

    # speed slider 1..10 -> '0'..'9'
    tp = ('<block type="lexical_variable_get"><mutation><eventparam name="thumbPosition"></eventparam>'
          '</mutation><field name="VAR">thumbPosition</field></block>')
    rounded = f'<block type="math_round"><field name="OP">ROUND</field><value name="NUM">{tp}</value></block>'
    B.append(event("Slider", "sldSpeed", "PositionChanged", [
        setp("Label", "lblSpeed", "Text", join(text("Speed: "), rounded)),
        send(minus(rounded, num(1)))], 820, 300))

    # one-shot actions
    y = 520
    for name, _t, c, st in ACTIONS:
        body = [send(text(c))]
        if st:
            body.append(status_mode(st))
        B.append(event("Button", name, "Click", body, 820, y))
        y += 90

    # gait toggle, horn
    B.append(event("Button", "btnGait", "Click", [
        gset("trot", negate(gget("trot"))),
        send(choose(gget("trot"), text("K"), text("k"))),
        setp("Button", "btnGait", "Text", choose(gget("trot"), text("GAIT: TROT"), text("GAIT: CREEP")))],
        820, y))
    B.append(event("Button", "btnHorn", "TouchDown", [send(text("V"))], 820, y + 160))
    B.append(event("Button", "btnHorn", "TouchUp", [send(text("v"))], 820, y + 220))
    B.append(event("Form", "Screen1", "Initialize", [
        setp("Clock", "Clock1", "TimerEnabled", boolean(True))], 820, y + 300))

    return ('<xml xmlns="https://developers.google.com/blockly/xml">' + "".join(B) +
            '<yacodeblocks ya-version="208" language-version="33"></yacodeblocks></xml>')


PROPS = f"""#
#NAFSAN Spider V1 Controller
main=appinventor.ai_nafsan.{PROJ}.Screen1
name={PROJ}
assets=../assets
source=../src
build=../build
versioncode=1
versionname=1.0
useslocation=False
aname=NAFSAN Spider
sizing=Responsive
showlistsasjson=True
tutorialurl=
subsetjson=
actionbar=True
theme=AppTheme
color.primary=&HFFFF6D00
color.primary.dark=&HFFE65100
color.accent=&HFF00B8D4
"""


def main():
    out = os.path.join(HERE, f"{PROJ}.aia")
    base = f"src/appinventor/ai_nafsan/{PROJ}/"
    scm, bky = build_scm(), build_bky()
    # sanity checks: valid JSON / XML, every button in the blocks exists on the screen
    import xml.dom.minidom
    xml.dom.minidom.parseString(bky)
    names = set()

    def walk(c):
        names.add(c["$Name"])
        for k in c.get("$Components", []):
            walk(k)
    walk(json.loads(scm.split("\n")[2])["Properties"])
    import re
    used = set(re.findall(r'instance_name="(\w+)"', bky))
    missing = used - names
    assert not missing, f"blocks use components that are not on the screen: {missing}"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("youngandroidproject/project.properties", PROPS)
        z.writestr(base + "Screen1.scm", scm)
        z.writestr(base + "Screen1.bky", bky)
    print(f"wrote {out}  ({len(names)} components, {bky.count('component_event')} event blocks)")


if __name__ == "__main__":
    main()
