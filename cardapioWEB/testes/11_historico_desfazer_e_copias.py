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
        return base and ((cv(campos, "status") == "entregue" and set(campos.keys()) <= {"status", "entregueEm"}) or (cv(campos, "status") is None and set(campos.keys()) <= {"saiuEm"}))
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
        colec_req = None
        if u.endswith(":runQuery"):
            try: colec_req = json.loads(req.post_data)["structuredQuery"]["from"][0]["collectionId"]
            except Exception: colec_req = None
        if colec_req in ("historico", "backups"):
            if n != "dono": return erro(route, 403, "PERMISSION_DENIED")
            colec = colec_req
            docs = [(k, v) for k, v in db.items() if k.startswith(colec + "/")]
            docs.sort(key=lambda kv: cv(kv[1], "criadoEm") or "", reverse=True)
            res_ = [{"document": {"name": "projects/empoprio/databases/(default)/documents/" + k, "fields": v}, "readTime": "x"} for k, v in docs]
            return j(route, 200, res_ or [{"readTime": "x"}])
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
            if path.startswith(("historico/", "backups/")) and n != "dono": return erro(route, 403, "PERMISSION_DENIED")
            if publico: return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
            if n == "nenhum": return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith(("admin/", "acessos/")) and n != "dono": return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith("pedidos/") and n == "garcom" and not e_mesa(db.get(path, {})): return erro(route, 403, "PERMISSION_DENIED")
            if path.startswith("pedidos/") and n == "entregador" and cv(db.get(path, {}), "origem") != "delivery": return erro(route, 403, "PERMISSION_DENIED")
            return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
        if m == "PATCH":
            body = json.loads(req.post_data); fields = body.get("fields", {}); mask = "updateMask" in u
            excl = "currentDocument.exists=false" in u; exists_true = "currentDocument.exists=true" in u
            if path.startswith(("acessos/", "admin/", "cardapio/", "operacao/", "fotos/", "historico/", "backups/")):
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
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
HOJE = datetime.datetime.now(ZoneInfo("America/Fortaleza")).strftime("%Y-%m-%d")
def historicos(): return sorted([(v["criadoEm"]["stringValue"], k, v) for k, v in db.items() if k.startswith("historico/")], reverse=True)
def preco_admin(pid): return [x for x in json.loads(db["admin/dados"]["json"]["stringValue"])["pratos"] if x["id"] == pid][0]["preco"]
def preco_publico(pid): return [x for x in pub()["pratos"] if x["id"] == pid][0]["preco"]

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx():
        c = b.new_context(viewport={"width": 1280, "height": 900})
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e) + " || " + str(getattr(e, "stack", "")).replace(chr(10), " / ")[:600])); pg.add_init_script("window.addEventListener('error', e => { (window.__stk = window.__stk || []).push((e.error && e.error.stack) || e.message); }); window.addEventListener('unhandledrejection', e => { (window.__stk = window.__stk || []).push('REJ ' + ((e.reason && e.reason.stack) || e.reason)); });"); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)
    def mudar_preco(pg, pid, valor):
        pg.click('[data-aba=precos]'); pg.fill(f'[data-preco="{pid}"]', valor); pg.press(f'[data-preco="{pid}"]', "Tab"); sync(pg); pg.wait_for_timeout(600)

    A = pagina(ctx(), "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    A.reload(); A.wait_for_timeout(1800)   # segundo acesso do dia: gera a cópia do dia antes de qualquer alteração

    sec("1 · Cópia diária")
    chk("cópia do dia criada no acesso", ("backups/" + HOJE) in db, str([k for k in db if k.startswith("backups")]))
    chk("cópia guarda o cardápio completo", "json" in db.get("backups/" + HOJE, {}) and "pratos" in db["backups/" + HOJE]["json"]["stringValue"])
    chk("cópia não é recriada no mesmo dia", db.get("backups/" + HOJE, {}).get("criadoEm") is not None)

    sec("2 · Alterações geram histórico com resumo")
    preco_antes = preco_admin("v1")
    mudar_preco(A, "v1", "150")
    chk("preço alterado publicado", preco_admin("v1") == 150.0 and preco_publico("v1") == 150.0)
    h = historicos()
    chk("histórico registra a mudança de preço", any("Preço de Ancho na Brasa: R$ 128,00 → R$ 150,00" in norm(r["stringValue"]) for x in h for r in x[2]["resumo"]["arrayValue"]["values"]), str([x[0] for x in h]))
    chk("histórico guarda quem fez a alteração", h and h[0][2]["usuario"]["stringValue"] == "dono@emporio.com")
    chk("histórico guarda a versão anterior (para desfazer)", h and "antes" in h[0][2])
    A.click('[data-aba=pratos]'); A.click("#novoPrato"); A.fill("#formPrato [name=nome]", "Novo Teste"); A.fill("#formPrato [name=preco]", "10"); A.select_option("#formPrato [name=cat]", "sobremesas"); A.click("#salvarPrato"); sync(A); A.wait_for_timeout(600)
    h = historicos()
    chk("histórico registra o prato criado", any("Prato criado: Novo Teste" in [r["stringValue"] for r in x[2]["resumo"]["arrayValue"]["values"]] for x in h))
    A.click('[data-aba=historico]'); A.wait_for_timeout(900)
    chk("tela mostra as alterações com resumo", "Prato criado: Novo Teste" in norm(A.inner_text("#listaHistorico")) and "R$ 150,00" in norm(A.inner_text("#listaHistorico")), norm(A.inner_text("#listaHistorico"))[:200])

    sec("3 · Desfazer volta a versão anterior, uma alteração por vez")
    A.click("#desfazerUltima"); A.wait_for_timeout(300)
    chk("confirmação mostra o que será desfeito", "Prato criado: Novo Teste" in norm(A.inner_text("#pgMsg")), norm(A.inner_text("#pgMsg"))[:200])
    A.click("#pgSim"); sync(A); A.wait_for_timeout(700)
    chk("desfazer removeu só o prato criado", not any(x["nome"] == "Novo Teste" for x in json.loads(db["admin/dados"]["json"]["stringValue"])["pratos"]))
    chk("o preço alterado continua (150)", preco_admin("v1") == 150.0)
    chk("alteração desfeita fica marcada", any(x[2].get("desfeito", {}).get("booleanValue") for x in historicos()))
    A.click("#desfazerUltima"); A.wait_for_timeout(300); A.click("#pgSim"); sync(A); A.wait_for_timeout(700)
    chk("segundo desfazer volta o preço para 128", preco_admin("v1") == preco_antes and preco_publico("v1") == preco_antes, str(preco_admin("v1")))
    A.click("#desfazerUltima"); A.wait_for_timeout(500)
    chk("sem mais alterações para desfazer, avisa", "Não há alteração" in A.inner_text("#toast"))

    sec("4 · Restaurar uma cópia do dia")
    mudar_preco(A, "v1", "99")
    chk("preço mudou para 99 antes de restaurar", preco_admin("v1") == 99.0)
    A.click('[data-aba=historico]'); A.wait_for_timeout(900)
    A.locator('[data-acao=restaurar-backup]').first.click(); A.wait_for_timeout(300)
    chk("confirmação de restauração", "Restaurar cópia" in A.inner_text("#pgTitulo") or "cópia" in A.inner_text("#pgMsg").lower())
    A.click("#pgSim"); sync(A); A.wait_for_timeout(800)
    chk("cópia restaura o preço de antes (128)", preco_admin("v1") == preco_antes and preco_publico("v1") == preco_antes, str(preco_admin("v1")))

    sec("5 · Permissões")
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    chk("dono lê o histórico", A.evaluate("""async (u) => { const r = await fetch(u,{headers:{Authorization:'Bearer tok-admin'}}); return r.status; }""", FSB + "historico/" + historicos()[0][1].split("/")[1]) == 200)
    chk("sem permissão não lê o histórico", A.evaluate("""async (u) => { const r = await fetch(u,{headers:{Authorization:'Bearer tok-nenhum'}}); return r.status; }""", FSB + "historico/" + historicos()[0][1].split("/")[1]) == 403)
    chk("sem permissão não lê as cópias", A.evaluate("""async (u) => { const r = await fetch(u,{headers:{Authorization:'Bearer tok-nenhum'}}); return r.status; }""", FSB + "backups/" + HOJE) == 403)
    chk("nenhum erro de JavaScript no painel", not A.errs, str(A.errs[:2]))
    b.close()
print(f"\nRESULTADO HISTÓRICO E CÓPIAS: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
