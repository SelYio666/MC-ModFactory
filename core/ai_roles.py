import copy
from .roles import check_role

_CF = {"id", "name", "color", "hair", "power", "guard", "switchTicks", "startPoints", "killsPerPoint", "tree"}
_GATE = ("dodge", "charge", "ultimate")

def _tree(t, gates):
    if not isinstance(t, list) or not 1 <= len(t) <= 8:
        raise ValueError("技能树需包含 1–8 个节点")
    for n in t:
        if not isinstance(n, dict):
            raise ValueError("技能节点应为对象")
        if n.get("effect") in _GATE and n["effect"] not in gates:
            raise ValueError("武器未提供战技 "+n["effect"])
    return copy.deepcopy(t)


def _char(data, base, gates):
    if set(data) - _CF or not {"id", "name"} <= set(data): raise ValueError("角色字段非法或缺少id/name")
    r = copy.deepcopy(base)
    r.update(copy.deepcopy(data))
    r["tree"] = _tree(r["tree"], gates)
    r.pop("model", None)
    r.pop("skin", None)
    if isinstance(r.get("hud"), dict): r["hud"]["color"] = r["color"]
    return r

def apply_role(kind, data, base, gates):
    g = set(gates)
    if not isinstance(data, dict): raise ValueError("data须为对象")
    if kind == "character": r = _char(data, base, g)
    elif kind == "tree" and set(data) == {"tree"}:
        r = copy.deepcopy(base)
        r["tree"] = _tree(data["tree"], g)
    elif kind == "tree": raise ValueError("tree类型仅接收tree字段")
    else: raise ValueError("未知kind:" + str(kind))
    check_role(r)
    return r

def role_spec(kind, gates):
    gs = "/".join(g for g in _GATE if g in gates)
    fx = "power(1-40)/guard(1-30)/heal(1-10)/energy(1-20)" + ("/" + gs + "(值1,每种最多一次)" if gs else "")
    tr = "树1-8节点{id,name,parent,cost,effect,value} id同规则且不重复，name≤18字，parent为空串或前面节点id，cost整数1-20，effect和整数value必填，范围为" + fx + "，禁未知字段。"
    exn = '{"id":"n1","name":"铁拳","parent":"","cost":2,"effect":"power","value":5}'
    if kind == "tree": return '只输出{"tree":[...]}。' + tr + '例 {"tree":[' + exn + ']}'
    if kind == "character": return '只输出角色JSON，仅含id,name,color,hair,power,guard,switchTicks,startPoints,killsPerPoint,tree（id、name必填） id小写字母开头[a-z0-9_]，≤48，name 1-24字，color与hair均为 #RRGGBB，power 0-50，guard 0-40，switchTicks 5-600，startPoints 0-99，killsPerPoint 1-100，' + tr + '例 {"id":"hero_1","name":"铁卫","color":"#3366CC","hair":"#442E57","power":20,"guard":10,"switchTicks":60,"startPoints":3,"killsPerPoint":2,"tree":[' + exn + ']}'
    raise ValueError("未知kind:" + str(kind))
