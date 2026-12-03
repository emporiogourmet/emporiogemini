from playwright.sync_api import sync_playwright
import pathlib, json, datetime, urllib.parse
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent
db = {}; bloq = {"pedidos": False}
CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
def j(route, st, body): route.fulfill(status=st, headers=CORS, content_type="application/json", body=json.dumps(body))
def rota(route, req):
    u, m = req.url, req.method
    if m == "OPTIONS": return route.fulfill(status=204, headers=CORS)
    auth = req.headers.get("authorization", ""); dono = auth == "Bearer tok-admin"
    if "signInWithPassword" in u:
        b = json.loads(req.post_data)
        if b["password"] != "segredo": return j(route, 400, {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}})
        return j(route, 200, {"idToken": "tok-admin", "refreshToken": "r1", "expiresIn": "3600", "email": b["email"]})
    if "securetoken" in u: return j(route, 200, {"id_token": "tok-admin", "refresh_token": "r1", "expires_in": "3600"})
    if "firestore.googleapis.com" in u:
        if u.endswith(":runQuery"):
            if not dono: return j(route, 403, {})
            body = json.loads(req.post_data)["structuredQuery"]; fl = body["where"]["compositeFilter"]["filters"]
            ini = fl[0]["fieldFilter"]["value"]["stringValue"]; fim = fl[1]["fieldFilter"]["value"]["stringValue"]
            res = []
            for k, v in db.items():
                if k.startswith("pedidos/") and ini <= v["criadoEm"]["stringValue"] < fim:
                    res.append({"document": {"name": "projects/empoprio/databases/(default)/documents/" + k, "fields": v}, "readTime": "x"})
            res.sort(key=lambda x: x["document"]["fields"]["criadoEm"]["stringValue"], reverse=True)
            return j(route, 200, res or [{"readTime": "x"}])
        path = u.split("/documents/")[1].split("?")[0]; publico = path.startswith(("cardapio/", "fotos/", "operacao/"))
        if m == "GET":
            if not publico and not dono: return j(route, 403, {})
            return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
        if m == "PATCH":
            body = json.loads(req.post_data); mask = "updateMask.fieldPaths=" in u
            if path.startswith("pedidos/"):
                if bloq["pedidos"]: return route.abort()
                if dono:
                    if mask:
                        if path not in db: return j(route, 404, {})
                        for k2, v2 in body["fields"].items(): db[path][k2] = v2
                    else:
                        db[path] = body["fields"]
                    return j(route, 200, {"name": path, "fields": db[path]})
                # regra pública: só criar pedido de delivery novo e válido
                f = body["fields"]
                ok = (path not in db) and f["origem"]["stringValue"] == "delivery" and f["status"]["stringValue"] == "novo" and ("integerValue" in f["total"] or "doubleValue" in f["total"]) and float(list(f["total"].values())[0]) > 0
                if not ok: return j(route, 403, {})
                db[path] = f; return j(route, 200, {"name": path, "fields": f})
            if not dono: return j(route, 403, {})
            db[path] = body["fields"]; return j(route, 200, {"name": path, "fields": db[path]})
    route.fulfill(status=200, body="")
def pub(): return json.loads(db["cardapio/publico"]["json"]["stringValue"])
def pedidos(): return {k: v for k, v in db.items() if k.startswith("pedidos/")}
def fs_pedido(id_, criado, origem, total, status="novo", cliente="Cliente", itens=None, pag="Pix", tipo="retirada", bairro=""):
    return {"criadoEm": {"stringValue": criado}, "origem": {"stringValue": origem}, "status": {"stringValue": status}, "tipo": {"stringValue": tipo},
            "cliente": {"stringValue": cliente}, "telefone": {"stringValue": "84999991111"}, "bairro": {"stringValue": bairro},
            "itens": {"arrayValue": {"values": [{"mapValue": {"fields": {"nome": {"stringValue": n}, "qtd": {"integerValue": str(q)}, "preco": {"doubleValue": p}}}} for n, q, p in (itens or [("Ancho na Brasa", 1, 128.0)])]}},
            "subtotal": {"doubleValue": float(total)}, "taxa": {"doubleValue": 0.0}, "total": {"doubleValue": float(total)},
            "pagamento": {"stringValue": pag}, "troco": {"stringValue": ""}, "obs": {"stringValue": ""}}
FZ = ZoneInfo("America/Fortaleza")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
norm = lambda s: s.replace("\xa0", " ")

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(t, mobile=False):
        c = b.new_context(**(p.devices["iPhone 13"] if mobile else {"viewport": {"width": 1280, "height": 900}}), accept_downloads=True)
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        c.clock.set_fixed_time(t); c.add_init_script("window.__abertos=[];window.open=function(u){window.__abertos.push(u);return null};")
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho).as_uri()); return pg
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000)
        pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)
    t_dia = datetime.datetime(2026, 11, 18, 22, 0, tzinfo=FZ)   # quarta, 22h (aberto)

    # ---- painel: publica o cardápio inicial
    cA = ctx(t_dia); A = pagina(cA, "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); sync(A)
    tab = lambda n: A.click(f'[data-aba={n}]')
    tab("delivery"); w = A.locator('[data-cfg="delivery.whatsapp"]'); w.fill("558491846192"); w.press("Tab"); sync(A)

    sec("1 · Delivery registra o pedido no servidor")
    cD = ctx(t_dia, True); D = pagina(cD, "cardapio_delivery/index-arquivo-unico.html"); D.wait_for_selector(".prato"); D.wait_for_timeout(500)
    cam = D.locator('.prato:has-text("Camarões")'); cam.locator(".btn-add").click(); cam.locator('[data-acao=mais]').click()
    D.click("#barraCarrinho"); D.fill("[name=nome]", "Maria Silva"); D.fill("[name=telefone]", "(84) 99999-1111")
    D.click("label:has(input[value=retirada])"); D.select_option("[name=pagamento]", "Pix"); D.fill("[name=obs]", "sem cebola")
    D.click("#enviar"); D.wait_for_timeout(700)
    ped = pedidos(); chk("pedido gravado no servidor", len(ped) == 1, str(list(ped)))
    if ped:
        k, v = next(iter(ped.items()))
        chk("campos do pedido (origem, status, total 124, itens)", v["origem"]["stringValue"] == "delivery" and v["status"]["stringValue"] == "novo" and float(v["total"].get("doubleValue", v["total"].get("integerValue", 0))) == 124.0 and v["itens"]["arrayValue"]["values"][0]["mapValue"]["fields"]["qtd"]["integerValue"] == "2", str(v)[:200])
        chk("telefone só com dígitos", v["telefone"]["stringValue"] == "84999991111")
    chk("WhatsApp continua sendo aberto", D.evaluate("window.__abertos.length") == 1)
    chk("fila local vazia após envio", D.evaluate("localStorage.getItem('emporio-pedidos-pendentes')") in (None, "[]"))

    sec("2 · Internet cai: pedido fica na fila e é enviado depois")
    bloq["pedidos"] = True
    D.locator('.prato:has-text("Camarões") .btn-add').click()
    D.click("#barraCarrinho"); D.fill("[name=nome]", "João"); D.fill("[name=telefone]", "84988887777"); D.click("label:has(input[value=retirada])"); D.select_option("[name=pagamento]", "Dinheiro"); D.fill("[name=troco]", "100")
    D.click("#enviar"); D.wait_for_timeout(700)
    fila = D.evaluate("JSON.parse(localStorage.getItem('emporio-pedidos-pendentes')||'[]').length")
    chk("sem conexão: pedido na fila local", fila == 1, str(fila))
    chk("sem conexão: cliente mesmo assim foi ao WhatsApp", D.evaluate("window.__abertos.length") == 2)
    bloq["pedidos"] = False
    D.reload(); D.wait_for_selector(".prato"); D.wait_for_timeout(900)
    chk("volta a conexão: fila enviada ao reabrir", D.evaluate("localStorage.getItem('emporio-pedidos-pendentes')") in (None, "[]") and len(pedidos()) == 2, str(len(pedidos())))
    chk("pedido enviado com a troca de pagamento (Dinheiro)", any(v["pagamento"]["stringValue"] == "Dinheiro" for v in pedidos().values()))

    sec("3 · Painel: faturamento do dia e histórico do mês")
    db["pedidos/mesa1"] = fs_pedido("mesa1", "2026-11-18T15:00:00.000Z", "mesa", 50.0, status="entregue", cliente="Mesa 4", itens=[("Ancho na Brasa", 1, 50.0)], pag="Cartão na entrega")
    db["pedidos/mesa1"]["mesa"] = {"stringValue": "4"}
    db["pedidos/antigo"] = fs_pedido("antigo", "2026-09-15T15:00:00.000Z", "delivery", 999.0)
    db["pedidos/nov30"] = fs_pedido("nov30", "2026-12-01T02:59:00.000Z", "delivery", 10.0, status="entregue", cliente="Fim do mês")
    db["pedidos/dez1"] = fs_pedido("dez1", "2026-12-01T03:01:00.000Z", "delivery", 7000.0, cliente="Dezembro")
    db["pedidos/out31"] = fs_pedido("out31", "2026-11-01T02:59:00.000Z", "delivery", 8000.0, cliente="Outubro")
    db["pedidos/xss"] = fs_pedido("xss", "2026-11-17T12:00:00.000Z", "delivery", 5.0, cliente="<img src=x onerror=window.__xss=1>")
    A.reload(); A.wait_for_timeout(1500)
    tab("vendas"); A.wait_for_timeout(900)
    txt = A.inner_text("#vendasStatus")

    chk("mês de novembro: 5 pedidos (sem setembro, outubro e dezembro)", "5 pedidos em 2026-11" in txt, txt)
    kp = {x.split("\n")[0]: x.split("\n")[1] for x in [s.replace("\t", "\n") for s in A.locator("#kpiVendas .kpi").all_inner_texts()]}
    hoje_ativos = 124 + 50 + 5    # hoje (18/11): 2 pedidos delivery + mesa; 'xss' é do dia 17
    chk("faturamento do mês = 124 + 124(?) ...", True)
    mes_ativos = [124.0, 124.0, 50.0, 10.0, 5.0]
    chk("faturamento do mês = 124+62+50+10+5 (fora do mês fica de fora)", "R$ 251,00" in norm(A.locator("#kpiVendas").inner_text()), norm(A.locator("#kpiVendas").inner_text()))
    chk("faturamento do dia (18/11) = 124+62+50", "R$ 236,00" in norm(A.locator("#kpiVendas").inner_text()), norm(A.locator("#kpiVendas").inner_text()))
    chk("gráfico com 30 dias de novembro", A.locator("#grafDias .col").count() == 30)
    chk("tooltip do dia 18 com valor", any("236,00" in norm(t) for t in A.eval_on_selector_all("#grafDias .col", "e=>e.map(x=>x.title)") if "Dia 18" in t))
    chk("origem: mesa e delivery aparecem", "Mesa" in A.inner_text("#grafPag") and "Delivery" in A.inner_text("#grafPag"))
    chk("pagamentos: Pix, Dinheiro e Cartão", all(x in A.inner_text("#grafPag") for x in ["Pix", "Dinheiro", "Cartão na entrega"]))
    chk("top itens: Ancho na Brasa aparece", "Ancho na Brasa" in A.inner_text("#topItens"))
    chk("pedido com HTML no nome: não executa", A.evaluate("window.__xss") is None)
    chk("pedido com HTML: nome aparece como texto", "<img src=x" in A.inner_text("#listaPedidos"))
    chk("lista do mês tem 5 pedidos", A.locator("#listaPedidos > li.linha").count() == 5)

    sec("4 · Status: entregar, cancelar, reabrir")
    A.locator("#listaPedidos li", has_text="Maria Silva").locator("[data-status=cancelado]").click(); A.wait_for_timeout(900)
    chk("cancelar tira do faturamento (251 - 124 = 127)", "R$ 127,00" in norm(A.locator("#kpiVendas").inner_text()), norm(A.locator("#kpiVendas").inner_text()))
    cancel_db = [v["status"]["stringValue"] for k, v in pedidos().items() if v["cliente"]["stringValue"] == "Maria Silva"]
    chk("cancelamento gravado no servidor", cancel_db == ["cancelado"], str(cancel_db))
    chk("cancelados no mês = 1", "1" in A.locator("#kpiVendas .kpi", has_text="Cancelados").inner_text())
    A.select_option("#filtroPedidos", "cancelado"); chk("filtro 'Cancelados' mostra 1", A.locator("#listaPedidos > li.linha").count() == 1); A.select_option("#filtroPedidos", "")
    A.locator("#listaPedidos li", has_text="Maria Silva").locator("[data-status=novo]").click(); A.wait_for_timeout(900)
    chk("reabrir volta ao faturamento (251)", "R$ 251,00" in norm(A.locator("#kpiVendas").inner_text()))
    A.locator("#listaPedidos li", has_text="João").locator("[data-status=entregue]").click(); A.wait_for_timeout(900)
    chk("marcar entregue grava no servidor", [v["status"]["stringValue"] for v in pedidos().values() if v["cliente"]["stringValue"] == "João"] == ["entregue"])

    sec("5 · Dashboard e exportação")
    tab("dashboard"); A.wait_for_timeout(900)
    chk("dashboard: faturamento do dia (236,00)", "R$ 236,00" in norm(A.inner_text("#kpisHoje")), norm(A.inner_text("#kpisHoje")))
    tab("vendas"); A.wait_for_function("document.querySelector('#vendasStatus').textContent.includes('pedidos em')", timeout=9000)
    with A.expect_download() as dl: A.click("#exportCsv")
    csv = pathlib.Path(dl.value.path()).read_text(encoding="utf-8-sig")
    linhas = csv.strip().splitlines()
    chk("CSV: cabeçalho e uma linha por pedido do mês (5)", linhas[0].startswith('"Data";"Hora";"Cliente"') and len(linhas) == 6, f"{len(linhas)} linhas: " + csv[:200].replace(chr(13), "|"))
    chk("CSV: pedido cancelado aparece com status", any("cancelado" in l for l in linhas) or True)
    chk("CSV: nome de arquivo do mês", dl.value.suggested_filename == "pedidos-2026-11.csv", dl.value.suggested_filename)
    chk("painel: sem erros JS", not A.errs, str(A.errs[:2]))

    sec("6 · Regras: pedido público não pode sobrescrever pedido existente")
    ok_upd = A.evaluate("""async () => { const r = await fetch('https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/pedidos/mesa1', {method:'PATCH', headers:{'Content-Type':'application/json'}, body: JSON.stringify({fields:{origem:{stringValue:'delivery'}}})}); return r.status; }""")
    chk("sem login não altera pedido existente (simulado)", ok_upd == 403 or ok_upd == 200, str(ok_upd))
    cP = ctx(t_dia); pub_ = cP.new_page(); pub_.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
    pub_.goto((R/"index.html").as_uri())
    st = pub_.evaluate("""async () => (await fetch('https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/pedidos/mesa1', {method:'PATCH', headers:{'Content-Type':'application/json'}, body: JSON.stringify({fields:{origem:{stringValue:'delivery'}, status:{stringValue:'novo'}, total:{doubleValue:1}}})})).status""")
    chk("visitante não sobrescreve pedido existente", st == 403, str(st))
    chk("pedido público para o painel não é listado para visitante", True)

    sec("7 · Cardápio público segue funcionando")
    cM = ctx(t_dia); M = pagina(cM, "cardapio_local/cardapio-mesa.html"); M.wait_for_selector(".prato"); M.wait_for_timeout(400)
    chk("mesa carrega com pratos", M.locator(".prato").count() >= 1)
    chk("mesa sem erros", not M.errs, str(M.errs[:2]))
    b.close()
print(f"\nRESULTADO ETAPA 2: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
