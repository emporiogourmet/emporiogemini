from playwright.sync_api import sync_playwright
import pathlib, json, datetime
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent
FZ = ZoneInfo("America/Fortaleza")
db = {}; ctrl = {"rede": False}
CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
def j(route, st, body): route.fulfill(status=st, headers=CORS, content_type="application/json", body=json.dumps(body))
def erro(route, st, msg): j(route, st, {"error": {"status": msg, "message": msg}})
def ativo(path): return db.get(path, {}).get("ativo", {}).get("booleanValue") is True
def nivel(auth):
    if auth == "Bearer tok-admin": return "dono"
    if auth == "Bearer tok-garcom" and ativo("acessos/garcom"): return "garcom"
    if auth == "Bearer tok-cozinha" and ativo("acessos/cozinha"): return "cozinha"
    return "nenhum"
def cv(f, k): return (f.get(k) or {}).get("stringValue")
def e_mesa(f): return cv(f, "origem") == "mesa"
def pode_criar(n, f):
    if n == "dono": return True
    if n == "garcom": return e_mesa(f) and cv(f, "status") == "novo" and cv(f, "statusCozinha") == "aguardando"
    return (cv(f, "origem") == "delivery" and cv(f, "status") == "novo" and cv(f, "statusCozinha") == "aguardando"
            and "total" in f and float(list(f["total"].values())[0]) > 0 and len(cv(f, "telefone") or "") >= 8)
def pode_atualizar(n, path, campos):
    if n == "dono": return True
    atual = db.get(path, {})
    if n == "garcom":
        status_final = cv(campos, "status") or cv(atual, "status")   # como a regra enxerga o documento após a escrita
        if not e_mesa(atual) or cv(campos, "origem") not in (None, "mesa"): return False
        return (status_final in ("entregue", "cancelado") and set(campos.keys()) <= {"status", "pagamento", "fechadoEm"}) or set(campos.keys()) <= {"servidoEm"}
    if n == "cozinha":
        return set(campos.keys()) <= {"statusCozinha", "statusCozinhaEm"} and cv(campos, "statusCozinha") in ("aguardando", "preparo", "pronto", None)
    return False
def rota(route, req):
    u, m = req.url, req.method
    if m == "OPTIONS": return route.fulfill(status=204, headers=CORS)
    auth = req.headers.get("authorization", ""); n = nivel(auth)
    if "signUp" in u:
        b = json.loads(req.post_data)
        return j(route, 200, {"localId": "uid-cozinha" if "cozinha" in b["email"] else "uid-garcom", "idToken": "x", "email": b["email"]})
    if "signInWithPassword" in u:
        b = json.loads(req.post_data)
        mapa = {("dono@emporio.com", "segredo"): ("tok-admin", "r-admin"), ("garcom@emporio.com", "garcom123"): ("tok-garcom", "r-garcom"), ("cozinha@emporio.com", "cozinha123"): ("tok-cozinha", "r-cozinha")}
        if (b["email"], b["password"]) not in mapa: return j(route, 400, {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}})
        t, rf = mapa[(b["email"], b["password"])]
        return j(route, 200, {"idToken": t, "refreshToken": rf, "expiresIn": "3600", "email": b["email"]})
    if "securetoken" in u:
        body = req.post_data or ""
        for t, rf in [("tok-garcom", "r-garcom"), ("tok-cozinha", "r-cozinha")]:
            if rf in body: return j(route, 200, {"id_token": t, "refresh_token": rf, "expires_in": "3600"})
        return j(route, 200, {"id_token": "tok-admin", "refresh_token": "r-admin", "expires_in": "3600"})
    if "firestore.googleapis.com" in u:
        if n in ("garcom", "cozinha") and ctrl["rede"]: return route.abort()
        if u.endswith(":commit"):
            body = json.loads(req.post_data)
            for w in body["writes"]:
                path = w["update"]["name"].split("/documents/")[1]
                if path not in db: return erro(route, 404, "NOT_FOUND")
                if not pode_atualizar(n, path, w["update"]["fields"]): return erro(route, 403, "PERMISSION_DENIED")
            for w in body["writes"]:
                path = w["update"]["name"].split("/documents/")[1]
                db[path].update(w["update"]["fields"])
            return j(route, 200, {"writeResults": [{}] * len(body["writes"])})
        if u.endswith(":runQuery"):
            if n == "nenhum": return erro(route, 403, "PERMISSION_DENIED")
            body = json.loads(req.post_data)["structuredQuery"]; where = body.get("where")
            # regra real do Firestore: igualdades em campos diferentes + ordenação por outro campo exigem índice composto
            if where and "compositeFilter" in where:
                fl = where["compositeFilter"]["filters"]
                igualdades = [f["fieldFilter"]["field"]["fieldPath"] for f in fl if f["fieldFilter"]["op"] == "EQUAL"]
                if len(igualdades) > 1 and body.get("orderBy"):
                    return erro(route, 400, "FAILED_PRECONDITION: The query requires an index.")
            filtros = [] if not where else (where["compositeFilter"]["filters"] if "compositeFilter" in where else [where])
            if n == "garcom" and not any(f["fieldFilter"]["field"]["fieldPath"] == "origem" and f["fieldFilter"]["value"].get("stringValue") == "mesa" for f in filtros):
                return erro(route, 403, "PERMISSION_DENIED")
            res = []
            for k, v in db.items():
                if not k.startswith("pedidos/"): continue
                ok = True
                for f in filtros:
                    fp = f["fieldFilter"]["field"]["fieldPath"]; val = f["fieldFilter"]["value"].get("stringValue"); op = f["fieldFilter"]["op"]; at = cv(v, fp)
                    if at is None: ok = False; continue
                    if op == "EQUAL" and at != val: ok = False
                    if op == "GREATER_THAN_OR_EQUAL" and not at >= val: ok = False
                    if op == "LESS_THAN" and not at < val: ok = False
                if ok and (n in ("dono", "cozinha") or (n == "garcom" and e_mesa(v))):
                    res.append({"document": {"name": "projects/empoprio/databases/(default)/documents/" + k, "fields": v}, "readTime": "x"})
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
                if mask: db.setdefault(path, {}).update(fields)
                else: db[path] = fields
                return j(route, 200, {"name": path, "fields": db[path]})
            if path.startswith("pedidos/"):
                existe = path in db
                if excl and existe: return erro(route, 409, "ALREADY_EXISTS")
                if exists_true and not existe: return erro(route, 404, "NOT_FOUND")
                if existe:
                    if not pode_atualizar(n, path, fields): return erro(route, 403, "PERMISSION_DENIED")
                    if mask: db[path].update(fields)
                    else: db[path] = fields
                else:
                    if not pode_criar(n, fields): return erro(route, 403, "PERMISSION_DENIED")
                    db[path] = fields
                return j(route, 200, {"name": path, "fields": db[path]})
    route.fulfill(status=200, body="")

def pub(): return json.loads(db["cardapio/publico"]["json"]["stringValue"])
def pedido(id_): return db.get("pedidos/" + id_, {})
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")

# ----- estado inicial do cardápio (publicado pelo painel nas etapas anteriores)
db["cardapio/publico"] = {"json": {"stringValue": json.dumps({"pratos": [
    {"id": "v1", "categoria": "vinhos", "nome": "Ancho na Brasa", "preco": 128, "descricao": "x", "foto": "", "destaque": True, "dias": None, "ingredientes": [], "adicionais": [
        {"id": "g1", "nome": "Ponto", "obrigatorio": True, "multiplo": False, "opcoes": [{"id": "o1", "nome": "Mal passado", "preco": 0}, {"id": "o2", "nome": "Bem passado", "preco": 0}]}]},
    {"id": "c1", "categoria": "principais", "nome": "Camarões ao Alho", "preco": 62, "descricao": "y", "foto": "", "destaque": False, "dias": None, "ingredientes": [], "adicionais": []}],
    "categorias": [{"id": "vinhos", "nome": "Vinhos & Grelhados", "sub": ""}, {"id": "principais", "nome": "Pratos Principais", "sub": ""}],
    "config": {"mesa": {"quantidade": 4}, "horario": {"fuso": "America/Fortaleza", "dias": [{"aberto": True, "de": "00:00", "ate": "23:59"}] * 7}, "delivery": {"whatsapp": "558491846192", "taxaEntrega": 8, "pedidoMinimo": 0, "pagCartao": True, "pagDinheiro": True, "pagPix": True, "respeitarHorario": False}}}, ensure_ascii=False)}}
db["acessos/cozinha"] = {"uid": {"stringValue": "uid-cozinha"}, "email": {"stringValue": "cozinha@emporio.com"}, "ativo": {"booleanValue": True}}
db["acessos/garcom"] = {"uid": {"stringValue": "uid-garcom"}, "email": {"stringValue": "garcom@emporio.com"}, "ativo": {"booleanValue": True}}
SEED = db["cardapio/publico"]


def fsd(o):
    def v(x):
        if isinstance(x, str): return {"stringValue": x}
        if isinstance(x, bool): return {"booleanValue": x}
        if isinstance(x, int): return {"integerValue": str(x)}
        if isinstance(x, float): return {"doubleValue": x}
        if isinstance(x, list): return {"arrayValue": {"values": [v(i) for i in x]}}
        return {"mapValue": {"fields": {k: v(w) for k, w in x.items()}}}
    return {k: v(w) for k, w in o.items()}
AGORA = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
base_itens = [{"nome": "Camarões ao Alho", "qtd": 2, "preco": 62.0}]
db["pedidos/pr_mesa2"] = fsd({"origem": "mesa", "mesa": "2", "tipo": "mesa", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": AGORA, "criadoEm": AGORA, "cliente": "Mesa 2", "itens": [{"nome": "Ancho na Brasa", "qtd": 1, "preco": 128.0}], "total": 128.0, "subtotal": 128.0, "taxa": 0.0, "obs": "ao ponto", "pagamento": "", "telefone": "", "troco": "", "endereco": "", "complemento": "", "bairro": ""})
db["pedidos/pr_mesa4"] = fsd({"origem": "mesa", "mesa": "4", "tipo": "mesa", "status": "entregue", "statusCozinha": "pronto", "statusCozinhaEm": AGORA, "criadoEm": AGORA, "cliente": "Mesa 4", "itens": base_itens, "total": 124.0, "subtotal": 124.0, "taxa": 0.0, "obs": "", "pagamento": "Pix", "telefone": "", "troco": "", "endereco": "", "complemento": "", "bairro": ""})
db["pedidos/pr_delivery"] = fsd({"origem": "delivery", "tipo": "retirada", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": AGORA, "criadoEm": AGORA, "cliente": "Ana", "telefone": "84999991111", "itens": base_itens, "total": 124.0, "subtotal": 124.0, "taxa": 0.0, "obs": "", "pagamento": "Pix", "endereco": "", "complemento": "", "bairro": ""})


def fsd(o):
    def v(x):
        if isinstance(x, str): return {"stringValue": x}
        if isinstance(x, bool): return {"booleanValue": x}
        if isinstance(x, int): return {"integerValue": str(x)}
        if isinstance(x, float): return {"doubleValue": x}
        if isinstance(x, dict): return {"mapValue": {"fields": {k: v(w) for k, w in x.items()}}}
        if isinstance(x, list): return {"arrayValue": {"values": [v(i) for i in x]}}
    return {k: v(w) for k, w in o.items()}
ANTES = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=12)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
AGORA2 = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")
for _k in [k for k in db if k.startswith("pedidos/")]: del db[_k]   # só os pedidos desta bateria
db["pedidos/srv_mesa2"] = fsd({"origem": "mesa", "mesa": "2", "tipo": "mesa", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": ANTES, "criadoEm": ANTES, "cliente": "Mesa 2", "itens": [{"nome": "Ancho na Brasa", "qtd": 1, "preco": 128.0}], "total": 128.0, "subtotal": 128.0, "taxa": 0.0, "obs": "", "pagamento": "", "telefone": "", "troco": "", "endereco": "", "complemento": "", "bairro": ""})
db["pedidos/srv_delivery"] = fsd({"origem": "delivery", "tipo": "retirada", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": ANTES, "criadoEm": ANTES, "cliente": "Ana", "telefone": "84999991111", "itens": [{"nome": "Camarões", "qtd": 1, "preco": 62.0}], "total": 62.0, "subtotal": 62.0, "taxa": 0.0, "obs": "", "pagamento": "Pix", "endereco": "", "complemento": "", "bairro": ""})

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(mobile=False):
        c = b.new_context(**(p.devices["iPhone 13"] if mobile else {"viewport": {"width": 1280, "height": 900}}))
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg

    sec("1 · Garçom marca o prato como servido")
    G = pagina(ctx(True), "garcom/index.html")
    G.fill("#lEmail", "garcom@emporio.com"); G.fill("#lSenha", "garcom123"); G.click("#lEntrar"); G.wait_for_selector("#grade [data-mesa]", timeout=9000); G.wait_for_timeout(500)
    chk("contador mostra o prato pronto (1)", G.inner_text("#nProntos") == "1")
    G.click("#abrirProntos"); G.wait_for_timeout(300)
    chk("botão 'Servido na mesa' aparece", G.locator("[data-servido]").count() == 1)
    G.locator("[data-servido]").click(); G.wait_for_timeout(800)
    chk("hora de servido gravada no pedido de mesa", "servidoEm" in db["pedidos/srv_mesa2"])
    chk("pedido servido sai da lista do garçom", G.locator("[data-servido]").count() == 0 and "Nenhum pedido pronto" in G.inner_text("#listaProntos"))
    chk("contador zera", G.inner_text("#nProntos") == "0")
    chk("não mudou o status nem o valor do pedido", db["pedidos/srv_mesa2"]["status"]["stringValue"] == "novo" and float(list(db["pedidos/srv_mesa2"]["total"].values())[0]) == 128.0)

    sec("2 · Cozinha deixa de mostrar o prato servido")
    K = pagina(ctx(True), "cozinha/index.html")
    K.fill("#lEmail", "cozinha@emporio.com"); K.fill("#lSenha", "cozinha123"); K.press("#lSenha", "Enter")
    K.wait_for_selector("#app:not([hidden])", timeout=9000); K.wait_for_timeout(800)
    chk("cozinha não mostra o pedido servido", "Mesa 2" not in K.inner_text("#lista-pronto"), K.inner_text("#lista-pronto")[:120])

    sec("3 · Permissões do garçom continuam limitadas")
    tok = G.evaluate("JSON.parse(localStorage.getItem('emporio-garcom-sessao')).idToken")
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    def api(metodo, url, corpo=None):
        return G.evaluate("""async ([m,u,b,t]) => { const r = await fetch(u,{method:m,headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return r.status; }""", [metodo, url, corpo, tok])
    chk("garçom não marca servido em pedido de delivery", api("PATCH", FSB + "pedidos/srv_delivery?updateMask.fieldPaths=servidoEm", {"fields": {"servidoEm": {"stringValue": AGORA2}}}) == 403)
    chk("garçom não muda o status junto com servido", api("PATCH", FSB + "pedidos/srv_mesa2?updateMask.fieldPaths=servidoEm&updateMask.fieldPaths=status", {"fields": {"servidoEm": {"stringValue": AGORA2}, "status": {"stringValue": "entregue"}}}) == 403)
    chk("garçom não altera o andamento da cozinha", api("PATCH", FSB + "pedidos/srv_mesa2?updateMask.fieldPaths=statusCozinha", {"fields": {"statusCozinha": {"stringValue": "preparo"}}}) == 403)

    sec("4 · Painel de vendas mostra pronto → servido")
    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar")
    A.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)
    A.click('[data-aba=vendas]'); A.wait_for_timeout(1200)
    chk("indicador 'Pronto → servido' aparece com um tempo", "Pronto → servido" in norm(A.inner_text("#kpiVendas")) and "min" in norm(A.inner_text("#kpiVendas")).split("Pronto → servido")[1][:40], norm(A.inner_text("#kpiVendas"))[-200:])
    chk("sem erros de JavaScript", not G.errs and not K.errs and not A.errs, str((G.errs + K.errs + A.errs)[:2]))
    b.close()
print(f"\nRESULTADO SERVIDO: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
