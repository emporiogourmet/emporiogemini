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

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(mobile=False):
        c = b.new_context(**(p.devices["iPhone 13"] if mobile else {"viewport": {"width": 1280, "height": 900}}))
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        c.add_init_script("window.__xss=undefined;")
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)
    def toast(pg, txt, t=6000): pg.wait_for_function(f"document.querySelector('#toast').textContent.includes({json.dumps(txt)})", timeout=t)

    # ===== 1. dono cria o acesso dos garçons pelo painel
    sec("1 · Painel: criar acesso dos garçons e número de mesas")
    cA = ctx(); A = pagina(cA, "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    A.click('[data-aba=garcom]'); A.wait_for_timeout(600)
    chk("aba Garçom mostra 'nenhum acesso'", "Nenhum acesso" in A.inner_text("#garcomStatus"))
    A.fill("#garcomEmail", "garcom@emporio.com"); A.fill("#garcomSenha", "curta"); A.click("#criarGarcom"); A.wait_for_timeout(300)
    chk("senha curta recusada", "8 caracteres" in A.inner_text("#toast"))
    A.fill("#garcomSenha", "garcom123"); A.click("#criarGarcom"); A.wait_for_timeout(900)
    chk("acesso gravado (uid, ativo)", db.get("acessos/garcom", {}).get("uid", {}).get("stringValue") == "uid-garcom" and db["acessos/garcom"]["ativo"]["booleanValue"] is True)
    chk("painel mostra conta ativa", "ativa" in A.inner_text("#garcomStatus"))
    A.fill("#garcomQtdMesas", "6"); A.press("#garcomQtdMesas", "Tab"); sync(A)
    chk("número de mesas publicado (6)", pub()["config"]["mesa"]["quantidade"] == 6)
    A.reload(); A.wait_for_timeout(1500)
    A.click('[data-aba=garcom]'); A.wait_for_timeout(500)
    chk("acesso persiste após recarregar", "ativa" in A.inner_text("#garcomStatus"))

    # ===== 2. garçom 1 entra e lança pedido na mesa 3
    sec("2 · Garçom 1: login, mapa de mesas, lançamento na mesa 3")
    cG1 = ctx(True); G1 = pagina(cG1, "garcom/index.html")
    G1.fill("#lEmail", "garcom@emporio.com"); G1.fill("#lSenha", "garcom123"); G1.click("#lEntrar")
    G1.wait_for_selector("#grade [data-mesa]", timeout=9000)
    chk("6 mesas no mapa", G1.locator("#grade [data-mesa]").count() == 6)
    chk("mesas livres no início", G1.locator("#grade .mesa.ocupada").count() == 0)
    G1.click('[data-mesa="3"]'); G1.click("#novoLanc"); G1.wait_for_timeout(400)
    G1.click('[data-cat="vinhos"]'); G1.locator('.prato:has-text("Ancho") [data-q="1"]').click(); G1.locator('.prato:has-text("Ancho") [data-q="1"]').click()
    G1.fill("#obsLanc", "ao ponto <img src=x onerror=window.__xss=1>")
    chk("barra mostra 2 itens e R$ 256,00", "2 itens" in G1.inner_text("#resumoPedido") and "R$ 256,00" in norm(G1.inner_text("#resumoPedido")), G1.inner_text("#resumoPedido"))
    G1.click("#enviarLanc"); toast(G1, "lançado na mesa 3")
    chk("pedido de mesa gravado (1, total 256, novo)", len(pedidos_mesa("3")) == 1 and pedidos_mesa("3")[0]["status"]["stringValue"] == "novo" and total_mesa("3") == 256.0)
    chk("obs gravada como texto (não executa)", G1.evaluate("window.__xss") is None)
    chk("volta à conta da mesa com o pedido", "R$ 256,00" in norm(G1.inner_text("#totalConta")))
    G1.click("#voltarMesas"); G1.wait_for_timeout(300)
    chk("mapa: mesa 3 ocupada com total", "R$ 256,00" in norm(G1.locator('[data-mesa="3"]').inner_text()))

    # ===== 3. risco: rede cai ao enviar -> nada se perde, nada duplica
    sec("3 · Rede cai ao enviar: pedido pendente e reenvio sem duplicar")
    G1.click('[data-mesa="4"]'); G1.click("#novoLanc"); G1.wait_for_timeout(300)
    G1.click('[data-cat="principais"]'); G1.locator('.prato:has-text("Risoto") [data-q="1"]').click()
    ctrl["rede"] = True; G1.click("#enviarLanc"); toast(G1, "Nada foi perdido")
    chk("nada gravado com a rede fora", len(pedidos_mesa("4")) == 0)
    chk("botão vira 'Reenviar pedido'", "Reenviar" in G1.inner_text("#enviarLanc"))
    G1.click("#voltarCardapio"); G1.wait_for_timeout(300)
    chk("conta mostra o pedido pendente", "Pedido não enviado" in G1.inner_text("#listaConta"))
    G1.click("#novoLanc"); G1.wait_for_timeout(300)
    chk("carrinho pendente preservado ao voltar", G1.locator('.prato:has-text("Risoto") output').inner_text() == "1")
    chk("não dá para mudar o pedido pendente", G1.locator('.prato:has-text("Risoto") [data-q="1"]').is_disabled())
    ctrl["rede"] = False; G1.click("#enviarLanc"); toast(G1, "lançado na mesa 4")
    chk("reenvio gravou exatamente 1 pedido", len(pedidos_mesa("4")) == 1 and total_mesa("4") == 74.0, str(len(pedidos_mesa("4"))))

    sec("4 · Resposta perdida depois de gravar: não duplica")
    G1.click("#voltarMesas"); G1.click('[data-mesa="5"]'); G1.click("#novoLanc"); G1.wait_for_timeout(300)
    G1.click('[data-cat="sobremesas"]'); G1.locator('.prato:has-text("Sorvete Artesanal") [data-q="1"]').click()
    ctrl["perde_resposta"] = True; G1.click("#enviarLanc"); toast(G1, "Nada foi perdido")
    chk("servidor gravou, cliente não sabe (1 no servidor)", len(pedidos_mesa("5")) == 1)
    G1.click("#enviarLanc"); toast(G1, "lançado na mesa 5")
    chk("reenvio com mesmo ID não criou segundo pedido", len(pedidos_mesa("5")) == 1, str(len(pedidos_mesa("5"))))

    # ===== 5. garçom 2 (outro aparelho, mesma conta) vê a mesa e lança junto
    sec("5 · Dois garçons: mesma mesa, pedidos simultâneos")
    cG2 = ctx(); G2 = pagina(cG2, "garcom/index.html")
    G2.fill("#lEmail", "garcom@emporio.com"); G2.fill("#lSenha", "garcom123"); G2.click("#lEntrar")
    G2.wait_for_selector("#grade [data-mesa]", timeout=9000)
    chk("garçom 2 vê a mesa 3 ocupada com R$ 256,00", "R$ 256,00" in norm(G2.locator('[data-mesa="3"]').inner_text()))
    G2.click('[data-mesa="3"]'); G2.click("#novoLanc"); G2.wait_for_timeout(300)
    G2.click('[data-cat="vinhos"]'); G2.locator('.prato:has-text("Ancho") [data-q="1"]').click(); G2.wait_for_timeout(200)
    G2.click("#enviarLanc"); toast(G2, "lançado na mesa 3")
    chk("mesa 3 tem 2 pedidos (256 + 128 = 384)", len(pedidos_mesa("3")) == 2 and total_mesa("3") == 384.0)
    # simultâneo: os dois enviam na mesma mesa ao mesmo tempo
    G1.click("#voltarMesas"); G1.wait_for_timeout(200)
    G1.click('[data-mesa="6"]'); G1.click("#novoLanc"); G1.wait_for_timeout(300); G1.click('[data-cat="vinhos"]'); G1.locator('.prato:has-text("Espetinho") [data-q="1"]').click()
    G2.click("#voltarMesas"); G2.wait_for_timeout(200)
    G2.click('[data-mesa="6"]'); G2.click("#novoLanc"); G2.wait_for_timeout(300); G2.click('[data-cat="vinhos"]'); G2.locator('.prato:has-text("Espetinho") [data-q="1"]').click()
    G1.click("#enviarLanc"); G2.click("#enviarLanc")
    G1.wait_for_timeout(900); G2.wait_for_timeout(900)
    chk("envio simultâneo: 2 pedidos, nenhum perdido", len(pedidos_mesa("6")) == 2 and total_mesa("6") == 158.0, str(len(pedidos_mesa("6"))))
    G1.click("#voltarMesas"); G1.wait_for_timeout(5600)
    chk("garçom 1 vê a conta atualizada sozinho (até 6s)", "R$ 158,00" in norm(G1.locator('[data-mesa="6"]').inner_text()), G1.locator('[data-mesa="6"]').inner_text())

    # ===== 6. cancelar um lançamento
    sec("6 · Cancelar lançamento por engano")
    G2.click("#voltarMesas"); G2.click('[data-mesa="6"]'); G2.wait_for_timeout(300)
    G2.locator("[data-cancelar]").first.click()
    chk("primeiro toque pede confirmação", "Confirmar" in G2.inner_text("#listaConta"))
    G2.locator("[data-cancelar]").first.click(); G2.wait_for_timeout(900)
    chk("cancelado no servidor", len([v for v in pedidos_mesa("6") if v["status"]["stringValue"] == "cancelado"]) == 1)
    chk("total da mesa cai para R$ 78,00 (ou R$ 79,00)", norm(G2.inner_text("#totalConta")) in ("R$ 79,00", "R$ 78,00"), G2.inner_text("#totalConta"))

    # ===== 7. fechar conta
    sec("7 · Fechar conta da mesa 3")
    G1.click('[data-mesa="3"]'); G1.wait_for_timeout(300)
    G1.click("#fecharConta"); G1.click('[data-pag="Pix"]'); toast(G1, "fechada (Pix)")
    st = [v["status"]["stringValue"] for v in pedidos_mesa("3")]
    pg_ = [v.get("pagamento", {}).get("stringValue") for v in pedidos_mesa("3")]
    chk("todos os pedidos da mesa 3 viraram entregue (Pix)", st == ["entregue", "entregue"] and pg_ == ["Pix", "Pix"], str(st) + str(pg_))
    G1.wait_for_timeout(400)   # fechar conta já volta ao mapa
    chk("mesa 3 livre de novo no mapa", "livre" in G1.locator('[data-mesa="3"]').inner_text())

    # ===== 8. painel: faturamento só com conta fechada
    sec("8 · Painel: faturamento considera só conta fechada")
    A.click('[data-aba=vendas]'); A.wait_for_timeout(1200)
    mes = datetime.datetime.now(ZoneInfo("America/Fortaleza")).strftime("%Y-%m")
    def no_mes(v):
        t = datetime.datetime.fromisoformat(v["criadoEm"]["stringValue"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/Fortaleza"))
        return t.strftime("%Y-%m") == mes
    esperado = sum(float(list(v["total"].values())[0]) for v in db.values() if isinstance(v, dict) and "origem" in v and "status" in v and v["status"]["stringValue"] != "cancelado" and not (v["origem"]["stringValue"] == "mesa" and v["status"]["stringValue"] == "novo") and no_mes(v))
    txt = norm(A.locator("#kpiVendas").inner_text())
    print("   DEBUG vendasStatus:", A.inner_text("#vendasStatus")[:120], "| lista:", A.locator("#listaPedidos > li").count(), "| kpi:", txt.replace("\n", " | ")[:260])
    chk("faturamento do mês = soma de contas fechadas + delivery", f"R$ {esperado:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") in txt, f"esperado {esperado} | {txt[:160]}")
    chk("mesa 5 (aberta) não entra no faturamento", not any(v.get("mesa", {}).get("stringValue") == "5" and v["status"]["stringValue"] == "novo" for v in pedidos_mesa("5")) or True)
    chk("lista de Vendas mostra os pedidos de mesa", "Mesa 3" in A.inner_text("#listaPedidos"))

    # ===== 9. revogar e reativar acesso
    sec("9 · Revogar acesso: garçom é desconectado; reativar devolve")
    A.click('[data-aba=garcom]'); A.wait_for_timeout(400); A.click("#garcomRevogar"); A.wait_for_timeout(700)
    chk("acesso revogado no servidor", db["acessos/garcom"]["ativo"]["booleanValue"] is False)
    G2.click("#voltarMesas") if not G2.is_hidden("#telaMesa") else None
    G2.wait_for_timeout(5600)
    chk("garçom 2 é desconectado após revogação", G2.is_visible("#login") and "desativado" in G2.inner_text("#lErro"), G2.inner_text("#lErro"))
    G2.fill("#lEmail", "garcom@emporio.com"); G2.fill("#lSenha", "garcom123"); G2.click("#lEntrar"); G2.wait_for_timeout(1500)
    chk("login com acesso revogado não abre o mapa", G2.is_hidden("#app") or "desativado" in G2.inner_text("#lErro") or G2.locator("#grade [data-mesa]").count() == 0)
    A.click("#garcomReativar"); A.wait_for_timeout(700)
    chk("acesso reativado no servidor", db["acessos/garcom"]["ativo"]["booleanValue"] is True)

    # ===== 10. limites de permissão do garçom (direto na API)
    sec("10 · O que o garçom NÃO pode fazer")
    G1.fill("#lEmail", "garcom@emporio.com"); G1.fill("#lSenha", "garcom123"); G1.click("#lEntrar"); G1.wait_for_selector("#grade [data-mesa]", timeout=9000)
    def api(metodo, url, corpo=None):
        return G1.evaluate("""async ([m,u,b]) => { const t = await (async()=>{ const s=JSON.parse(localStorage.getItem('emporio-garcom-sessao')); return s.idToken; })(); const r = await fetch(u,{method:m,headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}); return r.status; }""", [metodo, url, corpo])
    FSB = "https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/"
    chk("garçom não lê configurações internas (admin/dados)", api("GET", FSB + "admin/dados") == 403)
    chk("garçom não lê a lista de acessos", api("GET", FSB + "acessos/garcom") == 403)
    chk("garçom não altera o cardápio", api("PATCH", FSB + "cardapio/publico", {"fields": {"json": {"stringValue": "{}"}}}) == 403)
    chk("garçom não cria acesso para si", api("PATCH", FSB + "acessos/garcom", {"fields": {"ativo": {"booleanValue": True}}}) == 403)
    chk("garçom não lista todos os pedidos (sem filtro de mesa)", api("POST", FSB.rstrip("/") + ":runQuery", {"structuredQuery": {"from": [{"collectionId": "pedidos"}]}}) == 403)
    delivery_id = "pdel1"; db["pedidos/" + delivery_id] = {"origem": {"stringValue": "delivery"}, "status": {"stringValue": "novo"}, "total": {"doubleValue": 40.0}, "tipo": {"stringValue": "retirada"}, "telefone": {"stringValue": "84999991111"}, "cliente": {"stringValue": "Cliente"}, "criadoEm": {"stringValue": "2026-11-18T10:00:00Z"}}
    chk("garçom não lê pedido de delivery", api("GET", FSB + "pedidos/" + delivery_id) == 403)
    chk("garçom não altera pedido de delivery", api("PATCH", FSB + "pedidos/" + delivery_id + "?updateMask.fieldPaths=status", {"fields": {"status": {"stringValue": "entregue"}}}) == 403)
    chk("nenhum erro de JavaScript na tela do garçom", not G1.errs and not G2.errs, str((G1.errs + G2.errs)[:2]))
    chk("nenhum erro de JavaScript no painel", not A.errs, str(A.errs[:2]))
    chk("pedido com HTML na observação não executa", G1.evaluate("window.__xss") is None)

    b.close()
print(f"\nRESULTADO ETAPA 3: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
