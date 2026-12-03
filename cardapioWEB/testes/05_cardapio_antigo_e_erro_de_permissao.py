from playwright.sync_api import sync_playwright
import pathlib, json, datetime
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent
db = {}; escritas = []; ctrl = {"rede": False, "perde_resposta": False, "negar_criar": False}
CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
def j(route, st, body): route.fulfill(status=st, headers=CORS, content_type="application/json", body=json.dumps(body))
def erro(route, st, msg): j(route, st, {"error": {"status": msg, "message": msg}})
def nivel(auth):
    if auth == "Bearer tok-admin": return "dono"
    if auth == "Bearer tok-garcom" and db.get("acessos/garcom", {}).get("ativo", {}).get("booleanValue"): return "garcom"
    return "nenhum"
def campo(f, k): return f.get(k, {})
def pedido_de(path): return db.get(path)
def e_mesa(f): return campo(f, "origem").get("stringValue") == "mesa"
def pode_criar(n, f, auth_ok):
    if n == "dono": return True
    if n == "garcom" and e_mesa(f) and campo(f, "status").get("stringValue") == "novo": return True
    fl = f
    return (fl.get("origem", {}).get("stringValue") == "delivery" and fl.get("status", {}).get("stringValue") == "novo"
            and "total" in fl and float(list(fl["total"].values())[0]) > 0 and fl.get("tipo", {}).get("stringValue") in ("entrega", "retirada")
            and len(fl.get("telefone", {}).get("stringValue", "")) >= 8)
def pode_atualizar(n, path, novo_status):
    if n == "dono": return True
    atual = db.get(path, {})
    return n == "garcom" and campo(atual, "origem").get("stringValue") == "mesa" and novo_status in ("entregue", "cancelado")
def rota(route, req):
    u, m = req.url, req.method
    if m == "OPTIONS": return route.fulfill(status=204, headers=CORS)
    auth = req.headers.get("authorization", ""); n = nivel(auth)
    if "signUp" in u:
        b = json.loads(req.post_data)
        if any(v.get("email", {}).get("stringValue") == b["email"] for k, v in db.items() if k == "acessos/garcom"):
            pass
        return j(route, 200, {"localId": "uid-garcom", "idToken": "tok-novo", "email": b["email"]})
    if "signInWithPassword" in u:
        b = json.loads(req.post_data)
        if b["email"] == "dono@emporio.com" and b["password"] == "segredo": return j(route, 200, {"idToken": "tok-admin", "refreshToken": "r-admin", "expiresIn": "3600", "email": b["email"]})
        if b["email"] == "garcom@emporio.com" and b["password"] == "garcom123": return j(route, 200, {"idToken": "tok-garcom", "refreshToken": "r-garcom", "expiresIn": "3600", "email": b["email"]})
        return j(route, 400, {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}})
    if "securetoken" in u:
        body = req.post_data or ""
        if "r-garcom" in body: return j(route, 200, {"id_token": "tok-garcom", "refresh_token": "r-garcom", "expires_in": "3600"})
        return j(route, 200, {"id_token": "tok-admin", "refresh_token": "r-admin", "expires_in": "3600"})
    if "firestore.googleapis.com" in u:
        if n == "garcom" and ctrl["rede"]: return route.abort()
        if u.endswith(":commit"):
            body = json.loads(req.post_data)
            for w in body["writes"]:
                path = w["update"]["name"].split("/documents/")[1]
                if path not in db: return erro(route, 404, "NOT_FOUND")
                if not pode_atualizar(n, path, w["update"]["fields"]["status"]["stringValue"]): return erro(route, 403, "PERMISSION_DENIED")
            for w in body["writes"]:
                path = w["update"]["name"].split("/documents/")[1]
                for k2, v2 in w["update"]["fields"].items(): db[path][k2] = v2
                escritas.append(("commit", path))
            return j(route, 200, {"writeResults": [{}] * len(body["writes"])})
        if u.endswith(":runQuery"):
            body = json.loads(req.post_data)["structuredQuery"]
            where = body.get("where")
            filtros = [] if not where else (where["compositeFilter"]["filters"] if "compositeFilter" in where else [where])
            if n == "nenhum": return erro(route, 403, "PERMISSION_DENIED")
            if n == "garcom" and not any(f["fieldFilter"]["field"]["fieldPath"] == "origem" and f["fieldFilter"]["value"].get("stringValue") == "mesa" for f in filtros):
                return erro(route, 403, "PERMISSION_DENIED")
            res = []
            for k, v in db.items():
                if not k.startswith("pedidos/"): continue
                ok = True
                for f in filtros:
                    fp = f["fieldFilter"]["field"]["fieldPath"]; val = f["fieldFilter"]["value"].get("stringValue"); op = f["fieldFilter"]["op"]
                    atual = campo(v, fp).get("stringValue")
                    if atual is None: ok = False; continue
                    if op == "EQUAL" and atual != val: ok = False
                    if op == "GREATER_THAN_OR_EQUAL" and not atual >= val: ok = False
                    if op == "LESS_THAN" and not atual < val: ok = False
                if ok and (n == "dono" or e_mesa(v)): res.append({"document": {"name": "projects/empoprio/databases/(default)/documents/" + k, "fields": v}, "readTime": "x"})
            return j(route, 200, res or [{"readTime": "x"}])
        path = u.split("/documents/")[1].split("?")[0]
        publico = path.startswith(("cardapio/", "fotos/", "operacao/"))
        if m == "GET":
            if publico: return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
            if n == "nenhum": return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith(("admin/", "acessos/")) and n != "dono": return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith("pedidos/") and n == "garcom" and not e_mesa(db.get(path, {})): return erro(route, 403, "PERMISSION_DENIED")
            return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
        if m == "PATCH":
            body = json.loads(req.post_data); fields = body.get("fields", {}); mask = "updateMask" in u
            excl = "currentDocument.exists=false" in u; exists_true = "currentDocument.exists=true" in u
            if path.startswith(("acessos/", "admin/", "cardapio/", "operacao/", "fotos/")):
                if n != "dono": return erro(route, 403, "PERMISSION_DENIED")
                if mask and path not in db: return erro(route, 404, "NOT_FOUND")
                if mask: [db[path].__setitem__(k2, v2) for k2, v2 in fields.items()]
                else: db[path] = fields
                return j(route, 200, {"name": path, "fields": db[path]})
            if path.startswith("pedidos/"):
                existe = path in db
                if excl and existe: return erro(route, 409, "ALREADY_EXISTS")
                if exists_true and not existe: return erro(route, 404, "NOT_FOUND")
                if existe:
                    novo = fields.get("status", {}).get("stringValue")
                    if not pode_atualizar(n, path, novo or ""): return erro(route, 403, "PERMISSION_DENIED")
                    if mask:
                        for k2, v2 in fields.items(): db[path][k2] = v2
                    else:
                        db[path] = fields
                else:
                    if ctrl["negar_criar"] or not pode_criar(n, fields, True): return erro(route, 403, "PERMISSION_DENIED")
                    db[path] = fields
                escritas.append(("pedido", path))
                if ctrl["perde_resposta"]:
                    ctrl["perde_resposta"] = False
                    return route.abort()
                return j(route, 200, {"name": path, "fields": db[path]})
    route.fulfill(status=200, body="")

def pub(): return json.loads(db["cardapio/publico"]["json"]["stringValue"])
def pedidos_mesa(n): return [v for k, v in db.items() if k.startswith("pedidos/") and v.get("origem", {}).get("stringValue") == "mesa" and v.get("mesa", {}).get("stringValue") == n]
def total_mesa(n): return sum(float(list(v["total"].values())[0]) for v in pedidos_mesa(n) if v["status"]["stringValue"] == "novo")

res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")


# publicação ANTIGA do cardápio: pratos sem a lista de categorias
pratos = [{"id": "v1", "categoria": "vinhos", "nome": "Ancho na Brasa", "preco": 128, "descricao": "x", "foto": "", "destaque": True, "dias": None, "ingredientes": []},
          {"id": "s1", "categoria": "sobremesas", "nome": "Sorvete", "preco": 28, "descricao": "y", "foto": "", "destaque": False, "dias": None, "ingredientes": []}]
db["cardapio/publico"] = {"json": {"stringValue": json.dumps({"pratos": pratos, "config": {"mesa": {"quantidade": 3}, "horario": {"fuso": "America/Fortaleza"}}})}}
db["acessos/garcom"] = {"uid": {"stringValue": "uid-garcom"}, "email": {"stringValue": "garcom@emporio.com"}, "ativo": {"booleanValue": True}}
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
with sync_playwright() as p:
    b = p.chromium.launch()
    c = b.new_context(**p.devices["iPhone 13"]); c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
    G = c.new_page(); G.errs = []; G.on("pageerror", lambda e: G.errs.append(str(e))); G.goto((R/"garcom/index.html").as_uri())
    print("== cardápio antigo (sem categorias)")
    G.fill("#lEmail", "garcom@emporio.com"); G.fill("#lSenha", "garcom123"); G.click("#lEntrar"); G.wait_for_selector("#grade [data-mesa]", timeout=9000)
    G.click('[data-mesa="1"]'); G.click("#novoLanc"); G.wait_for_timeout(400)
    chk("pratos aparecem mesmo sem categorias publicadas", G.locator("#pratosCardapio .prato").count() == 1, G.inner_text("#pratosCardapio")[:120])
    G.locator('.prato:has-text("Ancho") [data-q="1"]').click()
    G.click("#enviarLanc"); G.wait_for_function("document.querySelector('#toast').textContent.length>0", timeout=6000)
    G.wait_for_timeout(500)
    chk("pedido lançado com cardápio antigo", len([v for k, v in db.items() if k.startswith("pedidos/") and v.get("mesa", {}).get("stringValue") == "1"]) == 1, G.inner_text("#toast"))
    print("== permissão negada: mensagem real aparece")
    ctrl["negar_criar"] = True
    G.click("#voltarMesas"); G.click('[data-mesa="2"]'); G.click("#novoLanc"); G.wait_for_timeout(300)
    G.click('[data-cat="sobremesas"]'); G.locator('.prato:has-text("Sorvete") [data-q="1"]').click(); G.click("#enviarLanc")
    G.wait_for_function("document.querySelector('#toast').textContent.includes('PERMISSION')", timeout=6000)
    chk("erro mostra o código do Firebase", "PERMISSION_DENIED" in G.inner_text("#toast"), G.inner_text("#toast"))
    chk("nada perdido: botão 'Reenviar pedido'", "Reenviar" in G.inner_text("#enviarLanc"))
    chk("sem erros de JavaScript", not G.errs, str(G.errs[:2]))
    b.close()
print(f"\nRESULTADO: {res['ok']} OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
