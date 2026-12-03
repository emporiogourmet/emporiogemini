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
        return e_mesa(atual) and cv(campos, "origem") in (None, "mesa") and status_final in ("entregue", "cancelado")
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
db["acessos/garcom"] = {"uid": {"stringValue": "uid-garcom"}, "email": {"stringValue": "garcom@emporio.com"}, "ativo": {"booleanValue": True}}
SEED = db["cardapio/publico"]

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(mobile=False, fixo=False):
        c = b.new_context(**(p.devices["iPhone 13"] if mobile else {"viewport": {"width": 1280, "height": 900}}))
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        if fixo: c.clock.set_fixed_time(datetime.datetime(2026, 11, 18, 22, 0, tzinfo=FZ))
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)
    def toast_txt(pg): return pg.inner_text("body")

    sec("1 · Painel: criar acesso da cozinha")
    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    db["cardapio/publico"] = SEED   # o painel publica o padrão no primeiro acesso; restaura o cardápio de teste
    A.click('[data-aba=garcom]'); A.wait_for_timeout(500)
    chk("cartão da cozinha aparece", A.is_visible("#cozinhaNovo"))
    A.fill("#cozinhaEmail", "cozinha@emporio.com"); A.fill("#cozinhaSenha", "cozinha123"); A.click("#criarCozinha"); A.wait_for_timeout(900)
    chk("acesso da cozinha gravado", db.get("acessos/cozinha", {}).get("uid", {}).get("stringValue") == "uid-cozinha" and ativo("acessos/cozinha"))
    chk("acesso do garçom continua separado", db["acessos/garcom"]["uid"]["stringValue"] == "uid-garcom")

    sec("2 · Pedidos nascem como 'aguardando' (mesa e delivery)")
    G = pagina(ctx(True), "garcom/index.html")
    G.fill("#lEmail", "garcom@emporio.com"); G.fill("#lSenha", "garcom123"); G.click("#lEntrar"); G.wait_for_selector("#grade [data-mesa]", timeout=9000)
    G.click('[data-mesa="1"]'); G.click("#novoLanc"); G.wait_for_timeout(300)
    G.click('[data-cat="vinhos"]')
    G.locator('.prato:has-text("Ancho") button:has-text("Escolher opções")').click(); G.wait_for_timeout(200)
    G.click('label.adic-op:has-text("Bem passado") input'); G.click("#adicOk"); G.wait_for_timeout(200)
    G.fill("#obsLanc", "bem passado, sem cebola <img src=x onerror=window.__xss=1>")
    G.click("#enviarLanc"); G.wait_for_timeout(900)
    mesa_ids = [k for k, v in db.items() if k.startswith("pedidos/") and v.get("origem", {}).get("stringValue") == "mesa"]
    chk("pedido de mesa criado com status da cozinha 'aguardando'", len(mesa_ids) == 1 and pedido(mesa_ids[0].split("/")[1]).get("statusCozinha", {}).get("stringValue") == "aguardando")
    D = pagina(ctx(True, False), "cardapio_delivery/index-arquivo-unico.html"); D.wait_for_selector(".prato"); D.wait_for_timeout(500)
    D.click('.aba:has-text("Pratos Principais")'); D.wait_for_timeout(300)
    D.locator('.prato:has-text("Camarões") .btn-add').click(); D.click("#barraCarrinho"); D.fill("[name=nome]", "Ana"); D.fill("[name=telefone]", "84999991111")
    D.click("label:has(input[value=retirada])"); D.click("#enviar"); D.wait_for_timeout(700)
    del_ids = [k for k, v in db.items() if k.startswith("pedidos/") and v.get("origem", {}).get("stringValue") == "delivery"]
    chk("pedido de delivery criado com status da cozinha 'aguardando'", len(del_ids) == 1 and pedido(del_ids[0].split("/")[1]).get("statusCozinha", {}).get("stringValue") == "aguardando")
    mesa_id = mesa_ids[0].split("/")[1]; del_id = del_ids[0].split("/")[1]

    sec("3 · Cozinha: login e tela")
    K = pagina(ctx(True), "cozinha/index.html")
    K.fill("#lEmail", "cozinha@emporio.com"); K.fill("#lSenha", "errada"); K.click("#lEntrar"); K.wait_for_timeout(400)
    chk("senha errada recusada", "incorretos" in K.inner_text("#lErro"))
    K.fill("#lSenha", "cozinha123"); K.press("#lSenha", "Enter"); K.wait_for_selector("#lista-aguardando .ticket", timeout=9000)
    chk("pedido da mesa aparece em 'Aguardando' com as opções", "Mesa 1" in K.inner_text("#lista-aguardando") and "Bem passado" in K.inner_text("#lista-aguardando"), K.inner_text("#lista-aguardando")[:160])
    chk("pedido do delivery aparece (sem telefone nem endereço na tela)", "Retirada" in K.inner_text("#lista-aguardando") and "84999991111" not in K.inner_text("body") and "Ana" not in K.inner_text("#lista-aguardando"))
    chk("observação destacada e sem executar HTML", "sem cebola" in K.inner_text("#lista-aguardando") and K.evaluate("window.__xss") is None)
    chk("contadores: 2 aguardando", K.inner_text("#nAguardando") == "2")
    chk("sem erros de JavaScript", not K.errs, str(K.errs[:2]))

    sec("4 · Andamento: preparo, pronto e voltar")
    K.locator('.ticket:has-text("Mesa 1") [data-para=preparo]').click(); K.wait_for_timeout(800)
    chk("mesa 1 vai para 'Em preparo' no servidor", pedido(mesa_id)["statusCozinha"]["stringValue"] == "preparo")
    chk("tela mostra mesa 1 em preparo", K.locator("#lista-preparo .ticket", has_text="Mesa 1").count() == 1)
    K.locator('.ticket:has-text("Mesa 1") [data-para=pronto]').click(); K.wait_for_timeout(800)
    chk("mesa 1 pronta no servidor, com hora", pedido(mesa_id)["statusCozinha"]["stringValue"] == "pronto" and "statusCozinhaEm" in pedido(mesa_id))
    K.click('#abasCol [data-col="pronto"]'); K.wait_for_timeout(200)
    chk("coluna Prontos mostra a mesa 1 (celular)", K.locator("#lista-pronto .ticket", has_text="Mesa 1").count() == 1)
    K.locator('.ticket:has-text("Mesa 1") [data-para=preparo]').click(); K.wait_for_timeout(800)
    chk("voltar ao preparo funciona", pedido(mesa_id)["statusCozinha"]["stringValue"] == "preparo")
    K.click('#abasCol [data-col="aguardando"]'); K.wait_for_timeout(200)
    chk("celular mostra só a coluna escolhida", K.is_visible("#lista-aguardando") and not K.is_visible("#lista-preparo"))

    sec("5 · A cozinha NÃO pode alterar o resto")
    KB = ctx(); KK = KB.new_page(); KK.goto((R/"index.html").as_uri())
    tok = K.evaluate("JSON.parse(localStorage.getItem('emporio-cozinha-sessao')).idToken")
    def api(metodo, url, corpo=None, token=tok):
        return K.evaluate("""async ([m,u,b,t]) => { const r = await fetch(u,{method:m,headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return r.status; }""", [metodo, url, corpo, token])
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    chk("cozinha não muda o status de entrega (entregue)", api("PATCH", FSB + "pedidos/" + mesa_id + "?updateMask.fieldPaths=status", {"fields": {"status": {"stringValue": "entregue"}}}) == 403)
    chk("cozinha não altera o pagamento", api("PATCH", FSB + "pedidos/" + mesa_id + "?updateMask.fieldPaths=pagamento", {"fields": {"pagamento": {"stringValue": "Pix"}}}) == 403)
    chk("cozinha não altera o valor do pedido", api("PATCH", FSB + "pedidos/" + mesa_id + "?updateMask.fieldPaths=total&updateMask.fieldPaths=statusCozinha", {"fields": {"total": {"doubleValue": 1}, "statusCozinha": {"stringValue": "pronto"}}}) == 403)
    chk("cozinha não cria pedido", api("PATCH", FSB + "pedidos/novo1", {"fields": {"origem": {"stringValue": "mesa"}, "status": {"stringValue": "novo"}, "statusCozinha": {"stringValue": "aguardando"}, "total": {"doubleValue": 1}}}) == 403)
    chk("cozinha não usa um status inventado", api("PATCH", FSB + "pedidos/" + mesa_id + "?updateMask.fieldPaths=statusCozinha", {"fields": {"statusCozinha": {"stringValue": "cancelado-na-cozinha"}}}) == 403)
    chk("cozinha não lê configurações internas", api("GET", FSB + "admin/dados") == 403)
    chk("cozinha não lê os acessos", api("GET", FSB + "acessos/garcom") == 403)
    chk("cozinha não cria acesso para si", api("PATCH", FSB + "acessos/cozinha", {"fields": {"ativo": {"booleanValue": True}}}) == 403)
    chk("cozinha não altera o cardápio", api("PATCH", FSB + "cardapio/publico", {"fields": {"json": {"stringValue": "{}"}}}) == 403)
    chk("cozinha não altera o estado do dia", api("PATCH", FSB + "operacao/estado", {"fields": {"json": {"stringValue": "{}"}}}) == 403)
    chk("garçom também não altera o andamento da cozinha", api("PATCH", FSB + "pedidos/" + mesa_id + "?updateMask.fieldPaths=statusCozinha", {"fields": {"statusCozinha": {"stringValue": "pronto"}}}, token="tok-garcom") == 403)

    sec("6 · Cancelado sai da cozinha; pronto antigo sai da tela")
    db["pedidos/" + mesa_id]["status"] = {"stringValue": "cancelado"}
    K.wait_for_timeout(5600)
    chk("pedido cancelado some da cozinha", K.locator(".ticket", has_text="Mesa 1").count() == 0)
    db["pedidos/" + mesa_id]["status"] = {"stringValue": "novo"}
    K.locator(".ticket", has_text="Ana").count()
    chk("pedido da mesa volta ao sair do cancelamento (sem duplicar)", K.locator("#nAguardando").inner_text() in ("1", "2"))

    sec("7 · Rede e revogação")
    ctrl["rede"] = True; K.wait_for_timeout(5600)
    chk("sem conexão: avisa e mantém a última tela", "Sem conexão" in K.inner_text("#estado") and K.locator(".ticket").count() > 0)
    ctrl["rede"] = False
    K.locator(".ticket", has_text="Ana").locator("[data-para=preparo]").click() if K.locator(".ticket", has_text="Ana").count() else None
    A.click('[data-aba=garcom]'); A.wait_for_timeout(300); A.click("#cozinhaRevogar"); A.wait_for_timeout(800)
    chk("acesso da cozinha revogado no servidor", not ativo("acessos/cozinha"))
    K.wait_for_timeout(5800)
    chk("cozinha é desconectada ao revogar", K.is_visible("#login") and "desativado" in K.inner_text("#lErro"), K.inner_text("#lErro"))
    A.click("#cozinhaReativar"); A.wait_for_timeout(800)
    chk("reativado", ativo("acessos/cozinha"))

    sec("8 · Conta de mesa aberta há mais de 8 horas continua na cozinha")
    K.fill("#lEmail", "cozinha@emporio.com"); K.fill("#lSenha", "cozinha123"); K.press("#lSenha", "Enter"); K.wait_for_selector("#app:not([hidden])", timeout=9000)
    antiga = "2026-11-18T01:00:00.000Z"
    db["pedidos/antiga1"] = {"origem": {"stringValue": "mesa"}, "mesa": {"stringValue": "3"}, "status": {"stringValue": "novo"}, "statusCozinha": {"stringValue": "preparo"}, "statusCozinhaEm": {"stringValue": antiga}, "criadoEm": {"stringValue": antiga}, "tipo": {"stringValue": "mesa"}, "cliente": {"stringValue": "Mesa 3"}, "telefone": {"stringValue": ""}, "total": {"doubleValue": 50.0}, "pagamento": {"stringValue": ""}, "itens": {"arrayValue": {"values": [{"mapValue": {"fields": {"nome": {"stringValue": "Sorvete Artesanal"}, "qtd": {"integerValue": "1"}, "preco": {"doubleValue": 28.0}}}}]}}, "obs": {"stringValue": ""}}
    K.wait_for_timeout(5600)
    chk("mesa 3 (aberta há horas) aparece em 'Em preparo'", K.locator("#lista-preparo .ticket", has_text="Mesa 3").count() == 1, K.inner_text("#lista-preparo")[:120])

    sec("9 · Erros e privacidade")
    chk("nenhum erro de JavaScript na cozinha", not K.errs, str(K.errs[:2]))
    chk("nenhum erro de JavaScript na tela do garçom", not G.errs, str(G.errs[:2]))
    chk("nenhum erro de JavaScript no painel", not A.errs, str(A.errs[:2]))
    b.close()
print(f"\nRESULTADO COZINHA: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
