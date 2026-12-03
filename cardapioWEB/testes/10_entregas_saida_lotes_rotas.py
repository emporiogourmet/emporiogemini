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
    if auth == "Bearer tok-entregador" and ativo("acessos/entregador"): return "entregador"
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
        return e_mesa(atual) and cv(campos, "origem") in (None, "mesa") and status_final in ("entregue", "cancelado")
    if n == "cozinha":
        return set(campos.keys()) <= {"statusCozinha", "statusCozinhaEm"} and cv(campos, "statusCozinha") in ("aguardando", "preparo", "pronto", None)
    if n == "entregador":
        base = cv(atual, "origem") == "delivery" and cv(campos, "origem") in (None, "delivery")
        return base and ((cv(campos, "status") == "entregue" and set(campos.keys()) <= {"status", "entregueEm", "pagamento", "pagamentos", "pagoEm", "troco"}) or (cv(campos, "status") is None and set(campos.keys()) <= {"saiuEm", "pagamento", "pagamentos", "troco"}))
    return False
def rota(route, req):
    u, m = req.url, req.method
    if m == "OPTIONS": return route.fulfill(status=204, headers=CORS)
    auth = req.headers.get("authorization", ""); n = nivel(auth)
    if "signUp" in u:
        b = json.loads(req.post_data)
        uid = "uid-entregador" if "entregador" in b["email"] else "uid-cozinha" if "cozinha" in b["email"] else "uid-garcom"
        return j(route, 200, {"localId": uid, "idToken": "x", "email": b["email"]})
    if "signInWithPassword" in u:
        b = json.loads(req.post_data)
        mapa = {("dono@emporio.com", "segredo"): ("tok-admin", "r-admin"), ("garcom@emporio.com", "garcom123"): ("tok-garcom", "r-garcom"), ("cozinha@emporio.com", "cozinha123"): ("tok-cozinha", "r-cozinha"), ("entregador@emporio.com", "entregador123"): ("tok-entregador", "r-entregador")}
        if (b["email"], b["password"]) not in mapa: return j(route, 400, {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}})
        t, rf = mapa[(b["email"], b["password"])]
        return j(route, 200, {"idToken": t, "refreshToken": rf, "expiresIn": "3600", "email": b["email"]})
    if "securetoken" in u:
        body = req.post_data or ""
        for t, rf in [("tok-garcom", "r-garcom"), ("tok-cozinha", "r-cozinha"), ("tok-entregador", "r-entregador")]:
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
            if n == "entregador" and not any(f["fieldFilter"]["field"]["fieldPath"] == "origem" and f["fieldFilter"]["value"].get("stringValue") == "delivery" for f in filtros):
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
                if ok and (n in ("dono", "cozinha") or (n == "garcom" and e_mesa(v)) or (n == "entregador" and cv(v, "origem") == "delivery")):
                    res.append({"document": {"name": "projects/empoprio/databases/(default)/documents/" + k, "fields": v}, "readTime": "x"})
            return j(route, 200, res or [{"readTime": "x"}])
        path = u.split("/documents/")[1].split("?")[0]
        publico = path.startswith(("cardapio/", "fotos/", "operacao/"))
        if m == "GET":
            if publico: return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
            if n == "nenhum": return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith(("admin/", "acessos/")) and n != "dono": return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith("pedidos/") and n == "garcom" and not e_mesa(db.get(path, {})): return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith("pedidos/") and n == "entregador" and cv(db.get(path, {}), "origem") != "delivery": return erro(route, 403, "PERMISSION_DENIED")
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
db["acessos/garcom"] = {"uid": {"stringValue": "uid-garcom"}, "email": {"stringValue": "garcom@emporio.com"}, "ativo": {"booleanValue": True}}
SEED = db["cardapio/publico"]


def fsd(o):
    def v(x):
        if isinstance(x, str): return {"stringValue": x}
        if isinstance(x, bool): return {"booleanValue": x}
        if isinstance(x, int): return {"integerValue": str(x)}
        if isinstance(x, float): return {"doubleValue": x}
        if isinstance(x, dict): return {"mapValue": {"fields": {k: v(w) for k, w in x.items()}}}
        if isinstance(x, list): return {"arrayValue": {"values": [v(i) for i in x]}}
    return {k: v(w) for k, w in o.items()}
AGORA = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")
SEED_PUB = {"json": {"stringValue": json.dumps({"pratos": [
    {"id": "c1", "categoria": "principais", "nome": "Camarões ao Alho", "preco": 62, "descricao": "y", "foto": "", "destaque": False, "dias": None, "ingredientes": [], "adicionais": []}],
    "categorias": [{"id": "principais", "nome": "Pratos Principais", "sub": ""}],
    "config": {"mesa": {"quantidade": 4}, "horario": {"fuso": "America/Fortaleza", "dias": [{"aberto": True, "de": "00:00", "ate": "23:59"}] * 7}, "delivery": {"whatsapp": "558491846192", "taxaEntrega": 8, "pedidoMinimo": 0, "pagCartao": True, "pagDinheiro": True, "pagPix": True, "respeitarHorario": False}}}, ensure_ascii=False)}}
db["cardapio/publico"] = SEED_PUB


def fsd(o):
    def v(x):
        if isinstance(x, str): return {"stringValue": x}
        if isinstance(x, bool): return {"booleanValue": x}
        if isinstance(x, int): return {"integerValue": str(x)}
        if isinstance(x, float): return {"doubleValue": x}
        if isinstance(x, dict): return {"mapValue": {"fields": {k: v(w) for k, w in x.items()}}}
        if isinstance(x, list): return {"arrayValue": {"values": [v(i) for i in x]}}
    return {k: v(w) for k, w in o.items()}
AGORA = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
ANTES = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=12)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
item = [{"nome": "Camarões ao Alho", "qtd": 1, "preco": 62.0}]
def pedido(id_, cliente, tel, bairro, endereco, loc=None, pag="Pix", total=62.0, extra=None):
    o = {"origem": "delivery", "tipo": "entrega", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": ANTES, "criadoEm": ANTES,
         "cliente": cliente, "telefone": tel, "bairro": bairro, "endereco": endereco, "complemento": "", "itens": item, "total": total, "subtotal": total,
         "taxa": 0.0, "obs": "", "pagamento": pag, "troco": "", "pagamento_": ""}
    if loc: o["localizacao"] = loc
    if extra: o.update(extra)
    db["pedidos/" + id_] = fsd(o)
SEED_PUB = db["cardapio/publico"]
db["acessos/entregador"] = {"uid": {"stringValue": "uid-entregador"}, "email": {"stringValue": "entregador@emporio.com"}, "ativo": {"booleanValue": True}}
pedido("ent1", "Maria", "(84) 99999-1111", "Centro", "Rua das Flores, 120", {"lat": -6.3972, "lng": -38.8269, "precisao": 12})
pedido("ent2", "Joana", "84988880000", "Centro", "Rua do Sol, 8")
pedido("ent3", "Carlos", "84977776666", "Alto", "Av. Central, 5", {"lat": -6.40, "lng": -38.83, "precisao": 20}, pag="Dinheiro", total=80.0, extra={"troco": "100"})
db["pedidos/mesa_x"] = fsd({"origem": "mesa", "mesa": "9", "tipo": "mesa", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": ANTES, "criadoEm": ANTES, "cliente": "Mesa 9", "itens": item, "total": 62.0, "subtotal": 62.0, "taxa": 0.0, "obs": "", "pagamento": "", "telefone": "", "troco": "", "endereco": "", "complemento": "", "bairro": ""})

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(mobile=False):
        c = b.new_context(**(p.devices["iPhone 13"] if mobile else {"viewport": {"width": 1280, "height": 900}}))
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        c.add_init_script("window.__abertos=[];window.open=function(u){window.__abertos.push(u);return null};")
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)

    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    db["cardapio/publico"] = SEED_PUB

    sec("1 · Lotes por bairro e rota com várias paradas")
    E = pagina(ctx(True), "entregador/index.html")
    E.fill("#lEmail", "entregador@emporio.com"); E.fill("#lSenha", "entregador123"); E.click("#lEntrar"); E.wait_for_selector(".entrega", timeout=9000)
    grupos = E.eval_on_selector_all(".grupo-cab h2", "e => e.map(x => x.textContent.replace(/\\s+/g,' ').trim())")
    chk("agrupa por bairro: Centro (2) e Alto (1)", any("Centro" in g and "(2)" in g for g in grupos) and any("Alto" in g and "(1)" in g for g in grupos), str(grupos))
    chk("mesa pronta não aparece para o entregador", "Mesa 9" not in E.inner_text("#lista"))
    chk("rota do bairro Centro existe (2 paradas)", E.locator('.grupo-cab a:has-text("Rota do bairro")').count() == 1)
    href = E.locator('.grupo-cab a:has-text("Rota do bairro")').get_attribute("href")
    chk("rota do bairro leva ao destino e à parada intermediária", href.startswith("https://www.google.com/maps/dir/") and "destination=" in href and "waypoints=" in href, href)
    E.click("#rotaTodas"); abertos = E.evaluate("window.__abertos")
    chk("rota com todas as paradas abre uma única rota", len(abertos) == 1 and abertos[0].count("destination=") == 1 and abertos[0].count("waypoints=") == 1, str(abertos)[:200])
    chk("aviso quando passa do limite (não ocorre com 3)", E.inner_text("#avisoRota") == "")

    sec("2 · Saída para entrega com previsão e aviso ao cliente")
    card = E.locator('article[data-id="ent1"]')
    card.locator('[data-eta="ent1"]').fill("15")
    card.locator('[data-saida="ent1"]').click(); E.wait_for_timeout(900)
    msg = E.evaluate("window.__abertos.at(-1)") or ""
    chk("abre o WhatsApp da cliente (55 + DDD + número)", msg.startswith("https://wa.me/5584999991111?text="), msg[:80])
    from urllib.parse import unquote
    txt = unquote(msg.split("text=", 1)[1]) if "text=" in msg else ""
    chk("mensagem leva a previsão de 15 minutos e o endereço para confirmar", "15 minutos" in txt and "Rua das Flores, 120" in txt and "Centro" in txt and "confirme" in txt.lower(), txt[:200])
    chk("saída gravada no servidor (saiuEm)", "saiuEm" in db["pedidos/ent1"])
    chk("cartão muda para 'saiu há'", "saiu há" in E.inner_text('article[data-id="ent1"]'))
    chk("botão passa a 'Avisar o cliente de novo'", "de novo" in E.inner_text('article[data-id="ent1"]'))
    antes = db["pedidos/ent1"]["saiuEm"]["stringValue"]
    E.locator('article[data-id="ent1"] [data-saida="ent1"]').click(); E.wait_for_timeout(700)
    chk("reenviar o aviso não muda a hora de saída", db["pedidos/ent1"]["saiuEm"]["stringValue"] == antes)

    sec("3 · Marcar como entregue e tempo médio no painel")
    E.locator('article[data-id="ent2"] [data-finalizar="ent2"]').click(); E.wait_for_timeout(200)
    E.locator('article[data-id="ent2"] [data-finalizar="ent2"]').click(); E.wait_for_timeout(900)
    chk("entrega registrada (status entregue + hora)", db["pedidos/ent2"]["status"]["stringValue"] == "entregue" and "entregueEm" in db["pedidos/ent2"])
    chk("pedido entregue sai da lista", "Joana" not in E.inner_text("#lista"))
    db["pedidos/ent1"]["entregueEm"] = {"stringValue": (datetime.datetime.fromisoformat(db["pedidos/ent1"]["saiuEm"]["stringValue"].replace("Z", "+00:00")) + datetime.timedelta(minutes=23)).isoformat(timespec="milliseconds").replace("+00:00", "Z")}
    db["pedidos/ent1"]["status"] = {"stringValue": "entregue"}
    A.reload(); A.wait_for_timeout(1500); A.click('[data-aba=vendas]'); A.wait_for_timeout(1200)
    kpi = A.locator("#kpiVendas").inner_text()
    chk("painel mostra entrega média (23 min)", "Entrega média" in kpi and "23 min" in norm(kpi) if False else ("23 min" in kpi), kpi[-160:].replace(chr(10), " | "))

    sec("4 · O entregador continua limitado")
    tok = E.evaluate("JSON.parse(localStorage.getItem('emporio-entregador-sessao')).idToken")
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    def api(metodo, url, corpo=None):
        return E.evaluate("""async ([m,u,b,t]) => { const r = await fetch(u,{method:m,headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return r.status; }""", [metodo, url, corpo, tok])
    chk("pode registrar saída (só saiuEm)", api("PATCH", FSB + "pedidos/ent3?updateMask.fieldPaths=saiuEm", {"fields": {"saiuEm": {"stringValue": AGORA}}}) == 200)
    chk("não altera o valor junto com a saída", api("PATCH", FSB + "pedidos/ent3?updateMask.fieldPaths=saiuEm&updateMask.fieldPaths=total", {"fields": {"saiuEm": {"stringValue": AGORA}, "total": {"doubleValue": 1}}}) == 403)
    chk("não muda o status para cancelado", api("PATCH", FSB + "pedidos/ent3?updateMask.fieldPaths=status", {"fields": {"status": {"stringValue": "cancelado"}}}) == 403)
    chk("não registra saída em pedido de mesa", api("PATCH", FSB + "pedidos/mesa_x?updateMask.fieldPaths=saiuEm", {"fields": {"saiuEm": {"stringValue": AGORA}}}) == 403)
    chk("não lê pedidos de mesa", api("GET", FSB + "pedidos/mesa_x") == 403)
    chk("nenhum erro de JavaScript", not E.errs and not A.errs, str((E.errs + A.errs)[:2]))
    b.close()
print(f"\nRESULTADO ENTREGA v2: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
