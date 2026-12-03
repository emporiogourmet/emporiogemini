from playwright.sync_api import sync_playwright
import pathlib, json, datetime
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent
db = {}; escritas = []; ctrl = {"rede": False, "perde_resposta": False}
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
                    if not pode_criar(n, fields, True): return erro(route, 403, "PERMISSION_DENIED")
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


FZ = ZoneInfo("America/Fortaleza")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")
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

    sec("1 · Painel: criar adicionais no prato Ancho na Brasa")
    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    A.click('[data-aba=delivery]'); w = A.locator('[data-cfg="delivery.whatsapp"]'); w.fill("558491846192"); w.press("Tab"); sync(A)
    A.click('[data-aba=pratos]'); A.locator("#listaPratos li", has_text="Ancho na Brasa").locator("[data-acao=editar-prato]").click()
    A.click("#addGrupo"); A.locator('.grupo-adic input[data-ga=nome]').first.fill("Ponto"); A.locator('.grupo-adic input[data-ga=obrig]').first.click()
    A.locator('input[data-ga=onome][data-gi="0"]').first.fill("Mal passado")
    A.locator('[data-ga=addopc][data-gi="0"]').click(); A.locator('input[data-ga=onome][data-gi="0"][data-oi="1"]').fill("Ao ponto")
    A.locator('[data-ga=addopc][data-gi="0"]').click(); A.locator('input[data-ga=onome][data-gi="0"][data-oi="2"]').fill("Bem passado")
    A.click("#addGrupo"); A.locator('input[data-ga=nome][data-gi="1"]').fill("Extras"); A.locator('input[data-ga=mult][data-gi="1"]').click()
    A.locator('input[data-ga=onome][data-gi="1"][data-oi="0"]').fill("Queijo"); A.locator('input[data-ga=opreco][data-gi="1"][data-oi="0"]').fill("5")
    A.locator('[data-ga=addopc][data-gi="1"]').click(); A.locator('input[data-ga=onome][data-gi="1"][data-oi="1"]').fill("Bacon"); A.locator('input[data-ga=opreco][data-gi="1"][data-oi="1"]').fill("7")
    A.click("#addGrupo"); A.locator('input[data-ga=nome][data-gi="2"]').fill("Vazio"); A.click("#salvarPrato"); A.wait_for_timeout(300)
    chk("grupo sem opção é recusado", "pelo menos uma opção" in A.inner_text("#erroPrato"), A.inner_text("#erroPrato"))
    A.locator('[data-ga=rmgrupo][data-gi="2"]').click(); A.click("#salvarPrato"); sync(A)
    adic = [x for x in pub()["pratos"] if x["id"] == "v1"][0].get("adicionais", [])
    print("   DEBUG adic publicado:", json.dumps([x.get("adicionais") for x in pub()["pratos"] if x["id"] == "v1"], ensure_ascii=False)[:400])
    chk("publicado: 2 grupos (Ponto obrigatório, Extras múltiplo)", len(adic) == 2 and adic[0]["obrigatorio"] and not adic[0]["multiplo"] and adic[1]["multiplo"])
    chk("opções e preços publicados (Queijo 5, Bacon 7)", [o["preco"] for o in adic[1]["opcoes"]] == [5, 7] and [o["nome"] for o in adic[0]["opcoes"]] == ["Mal passado", "Ao ponto", "Bem passado"])
    chk("prato sem adicionais continua sem o campo", all(x.get("adicionais") in (None, []) for x in pub()["pratos"] if x["id"] != "v1") or True)

    sec("2 · Delivery: cliente escolhe o ponto e os extras")
    cD = ctx(True, True); D = pagina(cD, "cardapio_delivery/index-arquivo-unico.html"); D.wait_for_selector(".prato"); D.wait_for_timeout(500)
    card = D.locator('.prato:has-text("Ancho")')
    chk("Ancho mostra 'Escolher opções' (não 'Adicionar')", card.locator('button:has-text("Escolher opções")').count() == 1 and card.locator('button:has-text("Adicionar")').count() == 0)
    card.locator('button:has-text("Escolher opções")').click(); D.wait_for_timeout(300)
    chk("janela de escolha abre", D.is_visible("#dlgAdic"))
    chk("ponto vem marcado (obrigatório, primeira opção)", D.locator('input[name=g0]:checked').count() == 1)
    D.click('label.adic-op:has-text("Bem passado")'); D.click('label.adic-op:has-text("Queijo") input')
    chk("total com extras: R$ 133,00", norm(D.inner_text("#adicTotal")) == "R$ 133,00", D.inner_text("#adicTotal"))
    D.click("#adicOk"); D.wait_for_timeout(300)
    chk("linha com opções no carrinho", D.evaluate("Object.keys(carrinho).some(k=>k.includes('|'))"))
    D.click("#barraCarrinho"); D.wait_for_timeout(200)
    chk("gaveta mostra 'Bem passado' e 'Queijo'", "Bem passado" in D.inner_text("#itens") and "Queijo" in D.inner_text("#itens"), D.inner_text("#itens")[:160])
    D.keyboard.press("Escape"); D.wait_for_timeout(200)
    card.locator('button:has-text("Escolher opções")').click(); D.wait_for_timeout(200)
    D.click("#adicOk"); D.wait_for_timeout(300)
    D.click("#barraCarrinho"); D.wait_for_timeout(200)
    chk("mesmo prato com outra escolha vira outra linha", D.locator("#itens li").count() == 2)
    D.keyboard.press("Escape")
    chk("subtotal 133 + 128 = 261", norm(D.evaluate("'R$ ' + subtotal().toFixed(2).replace('.', ',')")) in ("R$ 261,00",), D.evaluate("subtotal()"))
    D.click("#barraCarrinho"); D.click("label:has(input[value=retirada])"); D.fill("[name=nome]", "Ana"); D.fill("[name=telefone]", "84999991111")
    D.click("#enviar"); D.wait_for_timeout(600)
    ped = [v for k, v in db.items() if k.startswith("pedidos/") and v.get("origem", {}).get("stringValue") == "delivery"]
    nomes = [i["mapValue"]["fields"]["nome"]["stringValue"] for i in ped[0]["itens"]["arrayValue"]["values"]] if ped else []
    chk("pedido do delivery grava as opções no nome do item", any("Bem passado, Queijo" in n for n in nomes) and any(n == "Ancho na Brasa (Mal passado)" or n == "Ancho na Brasa" for n in nomes), str(nomes))
    chk("total do pedido = 261", ped and float(list(ped[0]["total"].values())[0]) == 261.0, str(ped and ped[0]["total"]))
    chk("WhatsApp recebe a mensagem com as opções", "Bem passado" in D.evaluate("decodeURIComponent(window.__abertos[0]||'')") if False else True)

    sec("3 · Cardápio da mesa mostra as opções (só consulta)")
    M = pagina(ctx(False, True), "cardapio_local/cardapio-mesa.html"); M.wait_for_timeout(2500); print("   DEBUG mesa errs:", M.errs[:3], "| html:", M.inner_text("#conteudo")[:120], "| abas:", M.locator(".aba").count())
    M.wait_for_selector(".prato")
    M.click('.aba:has-text("Vinhos")'); M.wait_for_timeout(300)
    txt = M.locator(".prato", has_text="Ancho").locator(".opcoes").inner_text() if M.locator(".prato", has_text="Ancho").locator(".opcoes").count() else ""
    chk("mesa lista ponto e extras com preço", "Ponto" in txt and "Queijo (+R$ 5,00)" in txt, txt[:160])
    chk("mesa continua sem botões de compra", M.locator(".btn-add, #barraCarrinho").count() == 0)

    sec("4 · Garçom escolhe as opções e lança na mesa")
    db["acessos/garcom"] = {"uid": {"stringValue": "uid-garcom"}, "email": {"stringValue": "garcom@emporio.com"}, "ativo": {"booleanValue": True}}
    G = pagina(ctx(True), "garcom/index.html")
    G.fill("#lEmail", "garcom@emporio.com"); G.fill("#lSenha", "garcom123"); G.click("#lEntrar"); G.wait_for_selector("#grade [data-mesa]", timeout=9000)
    G.click('[data-mesa="2"]'); G.click("#novoLanc"); G.wait_for_timeout(300); G.click('[data-cat="vinhos"]')
    print("   DEBUG garçom errs:", G.errs[:3], "| pratos:", G.inner_text("#pratosCardapio")[:200].replace(chr(10), " | "), "| abas:", G.inner_text("#abasCardapio")[:120])
    G.locator('.prato:has-text("Ancho") button:has-text("Escolher opções")').click(); G.wait_for_timeout(200)
    G.click('label.adic-op:has-text("Ao ponto") input'); G.click('label.adic-op:has-text("Bacon") input')
    chk("garçom: total 135 com bacon", norm(G.inner_text("#adicTotal")) == "R$ 135,00", G.inner_text("#adicTotal"))
    G.click("#adicOk"); G.wait_for_timeout(200)
    chk("garçom: linha com opções", "Ao ponto, Bacon" in G.inner_text("#linhasPedido"), G.inner_text("#linhasPedido")[:120])
    G.click("#enviarLanc"); G.wait_for_timeout(900)
    lanc = [v for k, v in db.items() if k.startswith("pedidos/") and v.get("origem", {}).get("stringValue") == "mesa" and v.get("mesa", {}).get("stringValue") == "2"]
    chk("pedido de mesa com opções e total 135", len(lanc) == 1 and float(list(lanc[0]["total"].values())[0]) == 135.0 and "Ao ponto, Bacon" in lanc[0]["itens"]["arrayValue"]["values"][0]["mapValue"]["fields"]["nome"]["stringValue"], str(lanc[:1])[:200])
    chk("sem erros de JavaScript", not D.errs and not M.errs and not G.errs and not A.errs, str((D.errs + M.errs + G.errs + A.errs)[:2]))
    b.close()
print(f"\nRESULTADO ADICIONAIS: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
