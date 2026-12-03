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

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(mobile=False, geo=False):
        c = b.new_context(**(p.devices["iPhone 13"] if mobile else {"viewport": {"width": 1280, "height": 900}}))
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        if geo:
            c.grant_permissions(["geolocation"]); c.set_geolocation({"latitude": -6.3972, "longitude": -38.8269, "accuracy": 12})
        c.add_init_script("window.__abertos=[];window.open=function(u){window.__abertos.push(u);return null};")
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)

    sec("1 · Painel: criar o acesso do entregador")
    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    db["cardapio/publico"] = SEED_PUB   # o painel publica o padrão no primeiro acesso; restaura o cardápio de teste
    A.click('[data-aba=garcom]'); A.wait_for_timeout(500)
    chk("cartão do entregador aparece", A.is_visible("#entregadorNovo"))
    A.fill("#entregadorEmail", "entregador@emporio.com"); A.fill("#entregadorSenha", "entregador123"); A.click("#criarEntregador"); A.wait_for_timeout(900)
    chk("acesso do entregador gravado", db.get("acessos/entregador", {}).get("uid", {}).get("stringValue") == "uid-entregador" and db["acessos/entregador"]["ativo"]["booleanValue"] is True)

    sec("2 · Cliente: localização atual no pedido de entrega")
    D = pagina(ctx(True, True), "cardapio_delivery/index-arquivo-unico.html"); D.wait_for_selector(".prato"); D.wait_for_timeout(400)
    D.click('.aba:has-text("Pratos Principais")'); D.locator('.prato:has-text("Camarões") .btn-add').click(); D.click("#barraCarrinho")
    chk("botão de localização aparece para entrega", D.is_visible("#usarLocal"))
    D.fill("[name=nome]", "Maria"); D.fill("[name=telefone]", "(84) 99999-1111"); D.fill("[name=rua]", "Rua das Flores, 120"); D.fill("[name=bairro]", "Centro")
    D.click("#usarLocal"); D.wait_for_timeout(900)
    chk("confirma a localização recebida", "Localização recebida" in D.inner_text("#localStatus"), D.inner_text("#localStatus"))
    D.select_option("[name=pagamento]", "Pix"); D.click("#enviar"); D.wait_for_timeout(700)
    ped = [k for k, v in db.items() if k.startswith("pedidos/") and v.get("origem", {}).get("stringValue") == "delivery"]
    pv = db[ped[0]] if ped else {}
    loc = pv.get("localizacao", {}).get("mapValue", {}).get("fields", {})
    chk("pedido grava a localização (lat/lng do aparelho)", abs(float(loc.get("lat", {}).get("doubleValue", 0)) + 6.3972) < 0.0001 and abs(float(loc.get("lng", {}).get("doubleValue", 0)) + 38.8269) < 0.0001, str(loc)[:160])
    chk("mensagem do WhatsApp traz o link do mapa", any("maps.google.com" in u or "google.com/maps" in u for u in D.evaluate("window.__abertos") or []) or "google.com/maps" in norm(D.evaluate("decodeURIComponent((window.__abertos[0]||'').split('text=')[1]||'')")))
    D.click('#barraCarrinho') if False else None
    D.locator('.prato:has-text("Camarões") .btn-add').click() if D.locator('.prato:has-text("Camarões") .btn-add').count() else None
    D.click("#barraCarrinho"); D.click("label:has(input[value=retirada])"); chk("retirada esconde o botão de localização", D.is_hidden("#blocoLocal"))
    D.keyboard.press("Escape")
    D2 = pagina(ctx(True, False), "cardapio_delivery/index-arquivo-unico.html"); D2.wait_for_selector(".prato"); D2.wait_for_timeout(300)
    D2.click('.aba:has-text("Pratos Principais")'); D2.locator('.prato:has-text("Camarões") .btn-add').click(); D2.click("#barraCarrinho")
    D2.fill("[name=nome]", "Carlos"); D2.fill("[name=telefone]", "84988887777"); D2.fill("[name=rua]", "Av. Central, 5"); D2.fill("[name=bairro]", "Alto")
    D2.click("#enviar"); D2.wait_for_timeout(600)
    chk("sem permissão de localização o pedido continua válido", len([k for k, v in db.items() if k.startswith("pedidos/") and v.get("cliente", {}).get("stringValue") == "Carlos"]) == 1)

    sec("3 · Cozinha marca como pronto e aparece para o entregador")
    for k in ped: db[k]["statusCozinha"] = {"stringValue": "pronto"}; db[k]["statusCozinhaEm"] = {"stringValue": AGORA}
    db["pedidos/mesa_pronta"] = fsd({"origem": "mesa", "mesa": "3", "tipo": "mesa", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": AGORA, "criadoEm": AGORA, "cliente": "Mesa 3", "itens": [{"nome": "Camarões", "qtd": 1, "preco": 62.0}], "total": 62.0, "subtotal": 62.0, "taxa": 0.0, "obs": "", "pagamento": "", "telefone": "", "troco": "", "endereco": "", "complemento": "", "bairro": ""})
    E = pagina(ctx(True), "entregador/index.html")
    E.fill("#lEmail", "entregador@emporio.com"); E.fill("#lSenha", "entregador123"); E.click("#lEntrar"); E.wait_for_selector(".entrega", timeout=9000)
    lista = E.inner_text("#lista")
    chk("entrega aparece com nome, endereço e bairro", "Maria" in lista and "Rua das Flores, 120" in lista and "Centro" in lista, lista[:200])
    chk("pedido de mesa NÃO aparece para o entregador", "Mesa 3" not in lista)
    chk("pedido que não está pronto NÃO aparece (Carlos ainda aguardando)", "Carlos" not in lista)
    chk("pagamento Pix aparece no cartão da entrega", "Pix" in lista and "Forma de pagamento" not in lista or "Pix" in lista)
    rota_url = E.locator('.entrega a:has-text("Rota até este cliente")').first.get_attribute("href")
    chk("rota abre no Google Maps com a localização do cliente", rota_url.startswith("https://www.google.com/maps/dir/") and "destination=-6.3972%2C-38.8269" in rota_url, rota_url)
    chk("botão de ligar com o código do Brasil", E.locator('.entrega a:has-text("Ligar")').first.get_attribute("href") == "tel:+5584999991111")

    sec("4 · Marcar como entregue (duplo toque)")
    E.locator('[data-finalizar]').first.click(); E.wait_for_timeout(200)
    chk("primeiro toque pede confirmação", "Confirmar" in E.inner_text("#lista"))
    E.locator('[data-finalizar]').first.click(); E.wait_for_timeout(900)
    chk("entrega gravada como entregue, com a hora", db[ped[0]]["status"]["stringValue"] == "entregue" and "entregueEm" in db[ped[0]])
    chk("entrega entregue sai da lista", "Maria" not in E.inner_text("#lista"))
    chk("faturamento do painel reconhece a entrega (status entregue)", db[ped[0]]["status"]["stringValue"] == "entregue")

    sec("5 · O entregador NÃO pode fazer mais nada")
    tok = E.evaluate("JSON.parse(localStorage.getItem('emporio-entregador-sessao')).idToken")
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    def api(metodo, url, corpo=None):
        return E.evaluate("""async ([m,u,b,t]) => { const r = await fetch(u,{method:m,headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return r.status; }""", [metodo, url, corpo, tok])
    d2 = [k for k in db if k.startswith("pedidos/") and db[k].get("cliente", {}).get("stringValue") == "Carlos"][0].split("/")[1]
    chk("não altera o valor do pedido", api("PATCH", FSB + "pedidos/" + d2 + "?updateMask.fieldPaths=total&updateMask.fieldPaths=status", {"fields": {"total": {"doubleValue": 1}, "status": {"stringValue": "entregue"}}}) == 403)
    chk("não marca entrega junto com alteração de valor", api("PATCH", FSB + "pedidos/" + d2 + "?updateMask.fieldPaths=status&updateMask.fieldPaths=total", {"fields": {"status": {"stringValue": "entregue"}, "total": {"doubleValue": 1}}}) == 403)
    chk("não marca como entregue um pedido de mesa", api("PATCH", FSB + "pedidos/mesa_pronta?updateMask.fieldPaths=status", {"fields": {"status": {"stringValue": "entregue"}}}) == 403)
    chk("não lê pedidos de mesa", api("GET", FSB + "pedidos/mesa_pronta") == 403)
    chk("não cancela o pedido (só pode marcar entregue)", api("PATCH", FSB + "pedidos/" + d2 + "?updateMask.fieldPaths=status", {"fields": {"status": {"stringValue": "cancelado"}}}) == 403)
    chk("não lê configurações nem acessos", api("GET", FSB + "admin/dados") == 403 and api("GET", FSB + "acessos/garcom") == 403)
    chk("não altera o cardápio", api("PATCH", FSB + "cardapio/publico", {"fields": {"json": {"stringValue": "{}"}}}) == 403)
    chk("nenhum erro de JavaScript", not E.errs and not D.errs and not A.errs, str((E.errs + D.errs + A.errs)[:2]))
    b.close()
print(f"\nRESULTADO ENTREGADOR: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
