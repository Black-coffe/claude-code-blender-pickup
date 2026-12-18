"""Rules a reader can check without Blender, on the object script's source (Python ast):
  contract      objects.<name> exists in contract.yaml
  literals      every number typed in the script is one of checks.literals_allowed
                (all others belong in contract.yaml); numbers inside strings do not count
  vertex_lists  no hand-typed vertex lists: a list or tuple of 3+ points written as numbers
  global_random no call on the module-level random generator (random.random(), random.uniform(),
                ...): use random.Random(seed) with a seed from the contract
"""
import ast

RANDOM_FUNCS = {"random", "uniform", "randint", "randrange", "choice", "choices", "shuffle",
                "sample", "gauss", "normalvariate", "triangular", "seed"}


def _num(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _num(node.operand)
        return None if v is None else (-v if isinstance(node.op, ast.USub) else v)
    return None


def run(script, name, C):
    src = open(script, encoding="utf-8").read()
    tree = ast.parse(src, script)
    allowed = set(C["checks"]["literals_allowed"])
    literals, vertex_lists, global_random = [], [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and _num(node) is not None and node.value not in allowed:
            literals.append(f"line {node.lineno}: {node.value!r}")
        if isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) >= 3:
            pts = [e for e in node.elts if isinstance(e, (ast.List, ast.Tuple)) and len(e.elts) in (2, 3)
                   and all(_num(x) is not None for x in e.elts)]
            if len(pts) >= 3:
                vertex_lists.append(f"line {node.lineno}: {len(pts)} points typed in")
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "random"
                and node.func.attr in RANDOM_FUNCS):
            global_random.append(f"line {node.lineno}: random.{node.func.attr}()")
    has_section = name in C.get("objects", {})
    green = has_section and not literals and not vertex_lists and not global_random
    return {"green": green, "contract_section": f"objects.{name}" if has_section else f"objects.{name} MISSING",
            "literals": literals, "vertex_lists": vertex_lists, "global_random": global_random}
