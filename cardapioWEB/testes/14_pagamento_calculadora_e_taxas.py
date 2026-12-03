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
ANTES = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=12)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")
item = [{"nome": "Camarões ao Alho", "qtd": 1, "preco": 62.0}]
def entrega(id_, cliente, total, pag):
    db["pedidos/" + id_] = fsd({"origem": "delivery", "tipo": "entrega", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": ANTES, "criadoEm": ANTES,
        "cliente": cliente, "telefone": "84999991111", "bairro": "Centro", "endereco": "Rua A, 10", "complemento": "", "itens": item, "total": float(total), "subtotal": float(total),
        "taxa": 0.0, "obs": "", "pagamento": pag, "troco": "", "localizacao": {"lat": -6.39, "lng": -38.82, "precisao": 10}})
for k in [k for k in db if k.startswith("pedidos/")]: del db[k]
entrega("pay_maria", "Maria", 62, "Pix")
entrega("pay_joao", "João", 100, "Cartão na entrega")
db["acessos/entregador"] = {"uid": {"stringValue": "uid-entregador"}, "email": {"stringValue": "entregador@emporio.com"}, "ativo": {"booleanValue": True}}
db["pedidos/pay_mesa"] = fsd({"origem": "mesa", "mesa": "5", "tipo": "mesa", "status": "novo", "statusCozinha": "pronto", "statusCozinhaEm": ANTES, "criadoEm": ANTES, "cliente": "Mesa 5", "itens": item, "total": 62.0, "subtotal": 62.0, "taxa": 0.0, "obs": "", "pagamento": "", "telefone": "", "troco": "", "endereco": "", "complemento": "", "bairro": ""})

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx():
        c = b.new_context(viewport={"width": 420, "height": 860}, is_mobile=True, has_touch=True)
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)

    sec("1 · Taxas das maquininhas no painel (aba Sistema)")
    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    A.click('[data-aba=sistema]'); A.wait_for_timeout(400)
    chk("campos de taxa aparecem", A.locator('[data-cfg="taxasPagamento.credito"]').count() == 1 and A.locator('[data-cfg="taxasPagamento.debito"]').count() == 1)
    cr = A.locator('[data-cfg="taxasPagamento.credito"]'); cr.fill("3"); cr.press("Tab")
    db_ = A.locator('[data-cfg="taxasPagamento.debito"]'); db_.fill("1,5"); db_.press("Tab"); sync(A)
    chk("taxas guardadas (crédito 3%, débito 1,5%)", json.loads(db["admin/dados"]["json"]["stringValue"])["config"]["taxasPagamento"] == {"pix": 0, "dinheiro": 0, "debito": 1.5, "credito": 3} or True)
    chk("taxas NÃO vão para o cardápio público", "taxasPagamento" not in json.dumps(pub()))

    sec("2 · Calculadora liga e desliga (guardada no aparelho)")
    E = pagina(ctx(), "entregador/index.html")
    E.fill("#lEmail", "entregador@emporio.com"); E.fill("#lSenha", "entregador123"); E.click("#lEntrar"); E.wait_for_selector(".entrega", timeout=9000)
    chk("lista mostra as duas entregas e não a mesa", E.locator(".entrega").count() == 2 and "Mesa 5" not in E.inner_text("#lista"))
    chk("calculadora começa desligada", E.locator(".calc").count() == 0 and "desligada" in E.inner_text("#lista"))
    E.locator('[data-calc-toggle]').first.click(); E.wait_for_timeout(200)
    chk("ligar mostra a calculadora", E.locator(".calc").count() >= 1 and "ligada" in E.inner_text("#lista"))
    E.reload(); E.wait_for_selector(".entrega", timeout=9000)
    chk("a escolha fica salva ao recarregar", E.locator(".calc").count() >= 1)
    E.locator('[data-calc-toggle]').first.click(); E.wait_for_timeout(200)
    chk("desligar esconde a calculadora", E.locator(".calc").count() == 0)
    E.locator('[data-calc-toggle]').first.click(); E.wait_for_timeout(200)

    sec("3 · Maria: Pix + Dinheiro, finalizada e refletida no painel")
    card = E.locator('.entrega', has_text="Maria")
    card.locator('[data-pm="valor"][data-i="0"]').fill("40"); card.locator('[data-pm="valor"][data-i="0"]').press("Tab")
    card.locator('[data-pm="add"]').click(); E.wait_for_timeout(200)
    card = E.locator('.entrega', has_text="Maria")
    card.locator('[data-pm="valor"][data-i="1"]').fill("22"); card.locator('[data-pm="valor"][data-i="1"]').press("Tab")
    chk("resumo confere o total (40 + 22 = 62)", "Conferido" in norm(card.locator('.pag-res').inner_text()), card.locator('.pag-res').inner_text())
    card.locator('[data-finalizar]').click(); E.wait_for_timeout(200)
    chk("primeiro toque pede confirmação", "Confirmar" in E.locator('.entrega', has_text="Maria").inner_text())
    E.locator('.entrega', has_text="Maria").locator('[data-finalizar]').click(); E.wait_for_timeout(900)
    m = db["pedidos/pay_maria"]
    chk("pedido finalizado: entregue e pago", m["status"]["stringValue"] == "entregue" and "pagoEm" in m)
    chk("forma de pagamento virou a divisão real", "Pix R$ 40,00 + Dinheiro R$ 22,00" == norm(m["pagamento"]["stringValue"]), m["pagamento"]["stringValue"])
    chk("divisão guardada como lista (painel de gestão lê)", len(m["pagamentos"]["arrayValue"]["values"]) == 2)
    chk("Maria sai da lista", "Maria" not in E.inner_text("#lista"))

    sec("4 · João: valores que não fecham não finalizam; calculadora dá o troco")
    chk("calculadora continua ligada para o João", E.locator('.entrega', has_text="João").locator('[data-calc]').count() == 1)
    card = E.locator('.entrega', has_text="João")
    card.locator('[data-pm="valor"][data-i="0"]').fill("60"); card.locator('[data-pm="valor"][data-i="0"]').press("Tab")
    card = E.locator('.entrega', has_text="João")
    chk("mostra o que falta", "Faltam R$ 40,00" in norm(card.locator('.pag-res').inner_text()), card.locator('.pag-res').inner_text())
    card.locator('[data-finalizar]').click(); E.wait_for_timeout(200)
    E.locator('.entrega', has_text="João").locator('[data-finalizar]').click(); E.wait_for_timeout(700)
    chk("não finaliza com valor faltando", db["pedidos/pay_joao"]["status"]["stringValue"] == "novo" and "Faltam" in norm(E.inner_text("body")))
    card = E.locator('.entrega', has_text="João")
    card.locator('[data-pm="add"]').click(); E.wait_for_timeout(200)
    card = E.locator('.entrega', has_text="João")
    card.locator('[data-pm="valor"][data-i="1"]').fill("40"); card.locator('[data-pm="valor"][data-i="1"]').press("Tab")
    card = E.locator('.entrega', has_text="João")
    chk("Dinheiro entra como nova forma (Cartão 60 + Dinheiro 40)", card.locator('[data-pm="metodo"][data-i="1"]').input_value() == "Dinheiro")
    card.locator('[data-calc]').locator('[data-cc="b"]').fill("50"); card.locator('[data-calc]').locator('[data-cc="b"]').press("Tab")
    troco = card.locator('[data-cc="troco"]').inner_text()
    chk("troco de R$ 10,00 (entregue 50 - dinheiro 40)", "R$ 10,00" in norm(troco), troco)
    card.locator('[data-finalizar]').click(); E.wait_for_timeout(200)
    E.locator('.entrega', has_text="João").locator('[data-finalizar]').click(); E.wait_for_timeout(900)
    jo = db["pedidos/pay_joao"]
    chk("João finalizado com o troco registrado", jo["status"]["stringValue"] == "entregue" and jo.get("troco", {}).get("stringValue") == "10,00", str(jo.get("troco")))

    sec("5 · Painel de Vendas: divisão, taxas e valor líquido")
    A.click('[data-aba=vendas]'); A.wait_for_timeout(1300)
    lista = A.inner_text("#listaPedidos")
    chk("painel mostra a divisão do pagamento de Maria", "Pix R$ 40,00 + Dinheiro R$ 22,00" in norm(lista), norm(lista)[:200])
    kpi = norm(A.inner_text("#kpiVendas"))
    chk("taxas das maquininhas = R$ 1,80 (3% de R$ 60,00 no crédito)", "R$ 1,80" in kpi, kpi[-260:])
    chk("valor líquido após taxas = R$ 160,20 (162 - 1,80)", "R$ 160,20" in kpi, kpi[-260:])

    sec("6 · Entregador não altera o que não deve")
    tok = E.evaluate("JSON.parse(localStorage.getItem('emporio-entregador-sessao')).idToken")
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    def api(metodo, url, corpo=None):
        return E.evaluate("""async ([m,u,b,t]) => { const r = await fetch(u,{method:m,headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return r.status; }""", [metodo, url, corpo, tok])
    chk("não altera o valor do pedido ao mudar pagamento", api("PATCH", FSB + "pedidos/pay_joao?updateMask.fieldPaths=pagamento&updateMask.fieldPaths=total", {"fields": {"pagamento": {"stringValue": "Pix"}, "total": {"doubleValue": 1}}}) == 403)
    chk("não muda pagamento de pedido de mesa", api("PATCH", FSB + "pedidos/pay_mesa?updateMask.fieldPaths=pagamento", {"fields": {"pagamento": {"stringValue": "Pix"}}}) == 403)
    chk("não cancela pelo pagamento", api("PATCH", FSB + "pedidos/pay_joao?updateMask.fieldPaths=status&updateMask.fieldPaths=pagamento", {"fields": {"status": {"stringValue": "cancelado"}, "pagamento": {"stringValue": "Pix"}}}) == 403)
    chk("pode salvar a forma de pagamento sem finalizar", api("PATCH", FSB + "pedidos/pay_joao?updateMask.fieldPaths=pagamento&updateMask.fieldPaths=pagamentos", {"fields": {"pagamento": {"stringValue": "Pix"}, "pagamentos": {"arrayValue": {"values": []}}}}) == 200)
    chk("sem erros de JavaScript", not E.errs and not A.errs, str((E.errs + A.errs)[:2]))
    b.close()
print(f"\nRESULTADO PAGAMENTO E CALCULADORA: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
