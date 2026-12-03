from playwright.sync_api import sync_playwright
import pathlib, json, re, datetime, urllib.parse
from zoneinfo import ZoneInfo
R = pathlib.Path(__file__).resolve().parent.parent
db = {}; escritas = []
CORS = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
def j(route, st, body): route.fulfill(status=st, headers=CORS, content_type="application/json", body=json.dumps(body))
def rota(route, req):
    u, m = req.url, req.method
    if m == "OPTIONS": return route.fulfill(status=204, headers=CORS)
    auth = req.headers.get("authorization", "")
    if "signInWithPassword" in u:
        b = json.loads(req.post_data)
        if b["password"] != "segredo": return j(route, 400, {"error": {"message": "INVALID_LOGIN_CREDENTIALS"}})
        return j(route, 200, {"idToken": "tok-admin", "refreshToken": "r1", "expiresIn": "3600", "email": b["email"]})
    if "securetoken" in u: return j(route, 200, {"id_token": "tok-admin", "refresh_token": "r1", "expires_in": "3600"})
    if "firestore.googleapis.com" in u:
        if u.endswith(":runQuery"):
            return j(route, 200, [{"readTime": "x"}]) if auth == "Bearer tok-admin" else j(route, 403, {})
        path = u.split("/documents/")[1].split("?")[0]; publico = path.startswith(("cardapio/", "fotos/", "operacao/"))
        if m == "GET":
            if not publico and auth != "Bearer tok-admin": return j(route, 403, {})
            return j(route, 200, {"name": path, "fields": db[path]}) if path in db else j(route, 404, {})
        if m == "PATCH":
            if auth != "Bearer tok-admin": return j(route, 403, {})
            db[path] = json.loads(req.post_data)["fields"]; escritas.append(path); return j(route, 200, {"name": path, "fields": db[path]})
    route.fulfill(status=200, body="")
def pub(): return json.loads(db["cardapio/publico"]["json"]["stringValue"])
norm = lambda s: s.replace("\xa0", " ")
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
FZ = ZoneInfo("America/Fortaleza")
def quando(dia, h, mi=0): return datetime.datetime(2026, 11, dia, h, mi, tzinfo=FZ)   # 18=qua 19=qui 21=sáb 22=dom 23=seg

with sync_playwright() as p:
    b = p.chromium.launch()
    def ctx(t=None):
        c = b.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        c.route("**/*", lambda r, q: rota(r, q) if "googleapis.com" in q.url else r.continue_())
        c.clock.set_fixed_time(t or quando(18, 22)); c.add_init_script("window.__abertos=[];window.open=function(u){window.__abertos.push(u);return null};")
        return c
    def pagina(c, caminho):
        pg = c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e))); pg.goto((R/caminho.split("#")[0]).as_uri()); return pg
    def salvo(pg): pg.wait_for_function("document.querySelector('#nuvemStatus').textContent.includes('Salvo na nuvem')", timeout=9000)
    def sync(pg):
        pg.wait_for_function("!document.querySelector('#nuvemStatus').textContent.includes('Salvando')", timeout=9000); pg.wait_for_timeout(250); salvo(pg)
    def tab(pg, n): pg.click(f'[data-aba={n}]')
    def sw(loc): loc.evaluate("e=>e.click()")
    def cfg(pg, path, valor):
        c = pg.locator(f'[data-cfg="{path}"]'); c.fill(valor); c.press("Tab")
    def mesa(t=None):
        c = ctx(t); m = pagina(c, "cardapio_local/cardapio-mesa.html"); m.wait_for_selector(".prato, .secao-sub"); m.wait_for_timeout(500); return c, m
    def deliv(t=None):
        c = ctx(t); d = pagina(c, "cardapio_delivery/index-arquivo-unico.html"); d.wait_for_selector(".prato"); d.wait_for_timeout(500); return c, d
    def cartao(t=None):
        c = ctx(t); r = pagina(c, "index.html"); r.wait_for_timeout(1000); return c, r

    cA = ctx(); A = pagina(cA, "app_gestao/index.html")
    A.fill("#loginEmail", "dono@emporio.com"); A.fill("#loginSenha", "segredo"); A.click("#entrar"); salvo(A)

    sec("1 · WhatsApp dos pedidos e contatos")
    chk("WhatsApp vazio por padrão + alerta no dashboard", "WhatsApp dos pedidos" in A.inner_text("#alertas"))
    c, d = deliv(); d.locator(".btn-add").first.click(); d.click("#barraCarrinho"); d.fill("[name=nome]", "Ana"); d.fill("[name=telefone]", "84999991111"); d.click("label:has(input[value=retirada])"); d.click("#enviar"); d.wait_for_timeout(300)
    chk("delivery sem número configurado não envia pedido", "indisponíveis" in d.inner_text("#toast") and d.evaluate("window.__abertos.length") == 0); c.close()
    tab(A, "delivery"); chk("botão 'testar WhatsApp' oculto sem número", not A.is_visible("#testarWa"))
    cfg(A, "delivery.whatsapp", "+55 (84) 91111-2222"); sync(A)
    chk("número de pedidos salvo só com dígitos", pub()["config"]["delivery"]["whatsapp"] == "5584911112222")
    chk("botão de teste aponta para o número", "wa.me/5584911112222" in A.get_attribute("#testarWa", "href"))
    tab(A, "sistema"); cfg(A, "restaurante.instagram", "@emporiogourmet"); cfg(A, "restaurante.mapa", "maps.app.goo.gl/abc123"); cfg(A, "restaurante.whatsappContato", "5584977776666"); sync(A)
    c, r = cartao()
    chk("cartão: WhatsApp de contato próprio", "wa.me/5584977776666" in r.get_attribute("[data-wa]", "href"))
    chk("cartão: Instagram a partir de @usuário", r.get_attribute("[data-instagram]", "href") == "https://instagram.com/emporiogourmet")
    chk("cartão: mapa recebe https://", r.get_attribute("[data-mapa]", "href") == "https://maps.app.goo.gl/abc123"); c.close()
    cfg(A, "restaurante.whatsappContato", ""); cfg(A, "restaurante.instagram", ""); cfg(A, "restaurante.mapa", ""); sync(A)
    c, r = cartao()
    chk("cartão: sem contato próprio usa o número do delivery", "wa.me/5584911112222" in r.get_attribute("[data-wa]", "href"))
    chk("cartão: Instagram e mapa vazios ficam ocultos", not r.is_visible("[data-instagram]") and not r.is_visible("[data-mapa]")); c.close()

    sec("2 · Horário de funcionamento")
    tab(A, "horarios"); chk("7 dias na grade", A.locator(".hora-linha").count() == 7)
    chk("resumo padrão", "Terça a Domingo • 19h às 23h30" in A.inner_text("#resumoHorario"))
    sw(A.locator('[data-hor=aberto][data-dia="1"]')); chk("abrir segunda muda o resumo", "Segunda a Domingo" in A.inner_text("#resumoHorario"))
    sw(A.locator('[data-hor=aberto][data-dia="1"]')); sync(A)
    chk("horário público (7 dias + fuso)", len(pub()["config"]["horario"]["dias"]) == 7 and pub()["config"]["horario"]["fuso"] == "America/Fortaleza")
    for rotulo, t, esperado in [("qua 22h", quando(18, 22), "Aberto agora · até 23h30"), ("qua 15h", quando(18, 15), "Fechado agora · abre hoje às 19h"), ("seg 20h (fecha às segundas)", quando(23, 20), "Fechado agora · abre amanhã às 19h"), ("qua 23h45", quando(18, 23, 45), "Fechado agora · abre amanhã às 19h")]:
        c, r = cartao(t); chk(f"cartão {rotulo}", esperado in r.inner_text("body"), r.inner_text(".footer-hours")); c.close()
    c, d = deliv(quando(18, 15)); chk("delivery fechado: aviso com próxima abertura", "abre hoje às 19h" in d.inner_text(".pausa"))
    d.locator(".btn-add").first.click(); d.click("#barraCarrinho"); d.fill("[name=nome]", "Ana"); d.fill("[name=telefone]", "84999991111"); d.click("label:has(input[value=retirada])"); d.click("#enviar"); d.wait_for_timeout(300)
    chk("delivery fechado bloqueia o envio", "fechados" in d.inner_text("#toast") and d.evaluate("window.__abertos.length") == 0); c.close()
    c, d = deliv(quando(18, 22)); chk("delivery aberto: sem aviso", d.locator(".pausa").count() == 0); c.close()
    tab(A, "delivery"); sw(A.locator('[data-cfg="delivery.respeitarHorario"]')); sync(A)
    c, d = deliv(quando(18, 15)); chk("com 'respeitar horário' desligado o delivery abre fora do horário", d.locator(".pausa").count() == 0); c.close()
    sw(A.locator('[data-cfg="delivery.respeitarHorario"]')); sync(A)
    tab(A, "horarios"); sab = '[data-dia="6"]'
    A.locator(f'[data-hor=ate]{sab}').fill("02:00"); A.locator(f'[data-hor=ate]{sab}').press("Tab"); A.locator(f'[data-hor=de]{sab}').fill("18:00"); A.locator(f'[data-hor=de]{sab}').press("Tab"); sync(A)
    c, r = cartao(quando(22, 1)); chk("horário que passa da meia-noite (sáb 18h–2h): domingo 1h aberto", "Aberto agora · até 2h" in r.inner_text("body"), r.inner_text(".footer-hours")); c.close()
    c, r = cartao(quando(22, 3)); chk("domingo 3h fechado, abre hoje às 19h", "abre hoje às 19h" in r.inner_text("body")); c.close()
    chk("resumo agrupa horários diferentes", "Terça a Sexta • 19h às 23h30 | Sábado • 18h às 2h | Domingo" in A.inner_text("#resumoHorario") or "Sábado • 18h às 2h" in A.inner_text("#resumoHorario"), A.inner_text("#resumoHorario"))
    A.locator(f'[data-hor=de]{sab}').fill("19:00"); A.locator(f'[data-hor=de]{sab}').press("Tab"); A.locator(f'[data-hor=ate]{sab}').fill("23:30"); A.locator(f'[data-hor=ate]{sab}').press("Tab"); sync(A)
    A.locator('[data-hor=de][data-dia="2"]').fill(""); A.locator('[data-hor=de][data-dia="2"]').press("Tab"); chk("horário vazio é recusado", "horário válido" in A.inner_text("#toast"))

    sec("3 · Taxa por bairro")
    tab(A, "delivery"); chk("lista de bairros oculta antes de ligar", not A.is_visible("#blocoBairros"))
    sw(A.locator('[data-cfg="delivery.taxaPorBairro"]')); chk("lista de bairros aparece", A.is_visible("#blocoBairros"))
    for n, t in [("Centro", "5"), ("Praia", "10,5"), ("Sítio", "15")]: A.fill("#novoBairro", n); A.fill("#novaTaxaBairro", t); A.click("#addBairro")
    A.fill("#novoBairro", "centro"); A.fill("#novaTaxaBairro", "1"); A.click("#addBairro"); chk("bairro duplicado recusado", "já existe" in A.inner_text("#toast"))
    A.fill("#novoBairro", "X"); A.fill("#novaTaxaBairro", "abc"); A.click("#addBairro"); chk("taxa inválida recusada", "taxa válida" in A.inner_text("#toast"))
    sw(A.locator('#listaBairros li', has_text="Sítio" ).locator("input[data-acao=toggle-bairro]")) if False else sw(A.locator('[data-acao=toggle-bairro]').nth(2)); sync(A)
    chk("3 bairros salvos, 1 desativado", len(pub()["config"]["delivery"]["bairros"]) == 3 and pub()["config"]["delivery"]["bairros"][2]["ativo"] is False)
    c, d = deliv(); chk("delivery: infos mostram 'por bairro'", "por bairro" in d.inner_text("#infos"))
    opcoes = d.eval_on_selector_all("select[name=bairro] option", "o=>o.map(x=>x.textContent)")
    chk("lista de bairros no formulário (sem o desativado)", len(opcoes) == 3 and "Praia" in opcoes[2] and not any("Sítio" in x for x in opcoes), str(opcoes))
    d.locator('.prato:has-text("Camarões") .btn-add').click(); d.click("#barraCarrinho")
    chk("sem bairro escolhido: 'Escolha o bairro'", d.inner_text("#tTaxa") == "Escolha o bairro")
    d.select_option("select[name=bairro]", "Praia"); d.wait_for_timeout(150); chk("taxa do bairro Praia = 10,50", norm(d.inner_text("#tTaxa")) == "R$ 10,50" and norm(d.inner_text("#tTotal")) == "R$ 72,50")
    d.fill("[name=nome]", "Ana"); d.fill("[name=telefone]", "84999991111"); d.fill("[name=rua]", "Rua B, 1"); d.select_option("select[name=bairro]", ""); d.click("#enviar"); chk("exige escolher o bairro", "bairro" in d.inner_text("#erro").lower())
    d.select_option("select[name=bairro]", "Praia"); d.click("#enviar"); d.wait_for_timeout(300); msg = norm(urllib.parse.unquote(d.evaluate("window.__abertos[0]||''")))
    chk("mensagem com bairro e taxa; número dos pedidos", "wa.me/5584911112222" in d.evaluate("window.__abertos[0]||''") and "Rua B, 1, Praia" in msg and "Taxa de entrega: R$ 10,50" in msg, msg[:160]); c.close()
    cfg(A, "delivery.freteGratisAcima", "50"); sync(A)
    c, d = deliv(); d.locator('.prato:has-text("Camarões") .btn-add').click(); d.click("#barraCarrinho"); d.select_option("select[name=bairro]", "Praia"); d.wait_for_timeout(150)
    chk("frete grátis vale junto com taxa por bairro", norm(d.inner_text("#tTaxa")) == "R$ 0,00"); c.close()
    cfg(A, "delivery.freteGratisAcima", "0"); sw(A.locator('[data-cfg="delivery.taxaPorBairro"]')); sync(A)

    sec("4 · Categorias e ordem")
    def linha_cat(nome): return A.locator("#listaCats li", has=A.locator(f'[data-catcampo=nome][value="{nome}"]'))
    def nomes_cat(): return A.eval_on_selector_all("#listaCats [data-catcampo=nome]", "e=>e.map(x=>x.value)")
    tab(A, "categorias"); chk("4 categorias listadas", A.locator("#listaCats li").count() == 4)
    A.fill("#novaCat", "Menu Executivo"); A.click("#addCat"); chk("categoria adicionada", A.locator("#listaCats li").count() == 5)
    A.fill("#novaCat", "menu executivo"); A.click("#addCat"); chk("categoria duplicada recusada", "já existe" in A.inner_text("#toast"))
    linha_cat("Sobremesas").locator("[data-acao=cat-subir]").click(); A.wait_for_timeout(200)
    chk("subir Sobremesas: passa a ficar antes de Vinhos", nomes_cat()[2] == "Sobremesas", str(nomes_cat()))
    el = A.locator('[data-catcampo=nome]').first; el.fill("Para Começar"); el.press("Tab"); A.wait_for_timeout(200)
    A.locator('[data-catcampo=sub]').first.fill("Entradas da casa"); A.locator('[data-catcampo=sub]').first.press("Tab"); A.wait_for_timeout(200)
    chk("renomear categoria", "Para Começar" in nomes_cat())
    el = A.locator('[data-catcampo=nome]').first; el.fill(""); el.press("Tab"); A.wait_for_timeout(200)
    chk("nome vazio recusado (volta ao anterior)", A.locator('[data-catcampo=nome]').first.input_value() == "Para Começar")
    tab(A, "pratos"); A.click("#novoPrato"); A.fill("#formPrato [name=nome]", "Executivo do Dia"); A.fill("#formPrato [name=preco]", "29,90"); A.select_option("#formPrato [name=cat]", label="Menu Executivo"); A.click("#salvarPrato"); sync(A)
    c, m = mesa(); abas = m.locator(".aba").all_inner_texts()
    chk("mesa: ordem e nomes das abas conforme o painel", abas == ["Destaques", "Para Começar", "Pratos Principais", "Sobremesas", "Vinhos & Grelhados", "Menu Executivo"], str(abas))
    m.click('.aba:has-text("Para Começar")'); chk("mesa: subtítulo da categoria", "Entradas da casa" in m.inner_text(".secao-sub")); c.close()
    c, d = deliv(); chk("delivery: mesmas abas, na mesma ordem", d.locator(".aba").all_inner_texts() == abas); c.close()
    tab(A, "categorias"); linha_cat("Menu Executivo").locator("[data-acao=cat-excluir]").click(); A.wait_for_timeout(300)
    chk("excluir categoria com pratos é bloqueado", "Mova ou exclua" in A.inner_text("#toast"))
    linha_cat("Menu Executivo").locator("input[data-acao=toggle-cat]").evaluate("e=>e.click()"); sync(A)
    c, m = mesa(); chk("categoria desativada some dos cardápios", "Menu Executivo" not in m.locator(".aba").all_inner_texts()); c.close()
    linha_cat("Menu Executivo").locator("input[data-acao=toggle-cat]").evaluate("e=>e.click()"); sync(A)
    tab(A, "pratos"); A.locator("#listaPratos li", has_text="Executivo do Dia").locator("[data-acao=excluir-prato]").click(); A.click("#pgSim"); A.wait_for_timeout(300)
    tab(A, "categorias"); linha_cat("Menu Executivo").locator("[data-acao=cat-excluir]").click(); A.click("#pgSim"); A.wait_for_timeout(300)
    chk("categoria vazia pode ser excluída", A.locator("#listaCats li").count() == 4)
    A.fill("#novaCat", "<img src=x onerror=window.__xss=1>"); A.click("#addCat"); sync(A)
    c, m = mesa(); m.click('.aba >> nth=1'); m.wait_for_timeout(300)
    print("   DEBUG xss mesa=", m.evaluate("window.__xss"), "painel=", A.evaluate("window.__xss"), "abas=", m.locator(".aba").all_inner_texts()); chk("nome de categoria com HTML não executa (painel e cardápio)", m.evaluate("window.__xss") is None and A.evaluate("window.__xss") is None); c.close()
    tab(A, "categorias"); linha_cat("<img src=x onerror=window.__xss=1>").locator("[data-acao=cat-excluir]").click(); A.click("#pgSim"); A.wait_for_timeout(300)
    chk("categoria de teste removida", nomes_cat() == ["Para Começar", "Pratos Principais", "Sobremesas", "Vinhos & Grelhados"], str(nomes_cat())); sync(A)
    sec("5 · Ordem dos pratos")
    tab(A, "pratos"); A.select_option("#filtroCat", "vinhos")
    ant = A.eval_on_selector_all("#listaPratos h3", "e=>e.map(x=>x.textContent)"); A.locator("[data-acao=descer-prato]").first.click(); A.wait_for_timeout(200)
    dep = A.eval_on_selector_all("#listaPratos h3", "e=>e.map(x=>x.textContent)"); chk("descer o primeiro prato de Vinhos & Grelhados", dep[0] == ant[1] and dep[1] == ant[0], f"{ant} -> {dep}")
    A.fill("#busca", "a"); chk("setas somem durante a busca", A.locator("[data-acao=subir-prato]").count() == 0); A.fill("#busca", ""); A.select_option("#filtroCat", ""); sync(A)
    c, m = mesa(); m.click('.aba:has-text("Vinhos")'); m.wait_for_timeout(250); chk("mesa respeita a nova ordem", m.eval_on_selector_all(".prato h3", "e=>e.map(x=>x.textContent)")[0] == dep[0]); c.close()

    sec("6 · Dias da semana por prato")
    ancho = A.locator("#listaPratos li", has_text="Ancho na Brasa"); ancho.locator("[data-acao=editar-prato]").click()
    for dia in ["0", "1", "2", "3", "4", "5"]: A.uncheck(f'#diasChecks input[value="{dia}"]')
    A.click("#salvarPrato"); sync(A)
    chk("seleção de dias publicada", [x for x in pub()["pratos"] if x["nome"] == "Ancho na Brasa"][0]["dias"] == [6])
    chk("painel: 'Serve: Sáb' e 'Não é servido hoje' (quarta)", "Serve: Sáb" in ancho.inner_text() and "Não é servido hoje" in ancho.inner_text())
    chk("dashboard: 11/12 disponíveis hoje", A.evaluate("document.querySelector('.kpi strong')") is not None and (tab(A, "dashboard") or True) and A.locator("#kpis .kpi strong").first.inner_text().strip() == "11/12")
    c, m = mesa(quando(18, 22)); m.click('.aba:has-text("Vinhos")'); chk("quarta: Ancho não aparece na mesa", "Ancho" not in m.inner_text("#conteudo")); c.close()
    c, d = deliv(quando(18, 22)); d.click('.aba:has-text("Vinhos")'); chk("quarta: Ancho não aparece no delivery", "Ancho" not in d.inner_text("#conteudo")); c.close()
    c, m = mesa(quando(21, 20)); m.click('.aba:has-text("Vinhos")'); chk("sábado: Ancho aparece", "Ancho" in m.inner_text("#conteudo")); c.close()
    tab(A, "pratos"); A.locator("#listaPratos li", has_text="Ancho na Brasa").locator("[data-acao=editar-prato]").click(); A.click("#diasChecks input >> nth=0")
    for dia in ["0", "1", "2", "3", "4", "5"]: A.uncheck(f'#diasChecks input[value="{dia}"]') if A.is_checked(f'#diasChecks input[value="{dia}"]') else None
    for dia in ["0", "1", "2", "3", "4", "5", "6"]: A.check(f'#diasChecks input[value="{dia}"]')
    A.click("#salvarPrato"); sync(A); chk("marcar todos os dias volta ao normal (sem restrição)", [x for x in pub()["pratos"] if x["nome"] == "Ancho na Brasa"][0]["dias"] is None)
    A.locator("#listaPratos li", has_text="Ancho na Brasa").locator("[data-acao=editar-prato]").click()
    for dia in ["0", "1", "2", "3", "4", "5", "6"]: A.uncheck(f'#diasChecks input[value="{dia}"]')
    A.click("#salvarPrato"); chk("exige ao menos um dia", "ao menos um dia" in A.inner_text("#erroPrato")); A.click('[data-fechar] >> nth=1') if False else A.keyboard.press("Escape")

    sec("7 · Esgotado hoje")
    cam = A.locator("#listaPratos li", has_text="Camarões"); cam.locator("[data-acao=esgotar-prato]").click(); A.wait_for_timeout(500)
    est = json.loads(db["operacao/estado"]["json"]["stringValue"])
    chk("estado do dia gravado", est["dia"] == "2026-11-18" and "e3" in est["esgotados"], str(est))
    chk("painel: selo e botão 'Voltar ao cardápio'", "Esgotado hoje" in cam.inner_text() and "Voltar ao cardápio" in cam.inner_text())
    c, d = deliv(quando(18, 22)); card = d.locator('.prato:has-text("Camarões")')
    chk("delivery: botão desabilitado 'Esgotado hoje'", card.locator("button:disabled").count() == 1 and "Esgotado hoje" in card.inner_text()); c.close()
    c, m = mesa(quando(18, 22)); chk("mesa: aviso '(esgotado hoje)'", "esgotado hoje" in m.locator('.prato:has-text("Camarões")').inner_text()); c.close()
    c, d = deliv(quando(19, 12)); chk("dia seguinte: volta ao normal sozinho", d.locator('.prato:has-text("Camarões") .btn-add:not([disabled])').count() == 1); c.close()
    A.reload(); A.wait_for_timeout(1800); tab(A, "pratos")
    chk("recarregar o painel mantém o 'esgotado hoje'", "Voltar ao cardápio" in A.locator("#listaPratos li", has_text="Camarões").inner_text())
    A.locator("#listaPratos li", has_text="Camarões").locator("[data-acao=esgotar-prato]").click(); A.wait_for_timeout(500)
    chk("voltar ao cardápio limpa o item", json.loads(db["operacao/estado"]["json"]["stringValue"])["esgotados"] == [])

    sec("8 · Regras e sessão")
    chk("nenhum erro de JavaScript no painel", not A.errs, str(A.errs[:2]))
    cM = ctx(); cM.close()
    b.close()
print(f"\nRESULTADO ETAPA 1: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
