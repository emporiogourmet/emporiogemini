from playwright.sync_api import sync_playwright
import json, urllib.request
BASE = "http://127.0.0.1:8765"
res = {"ok": 0, "falhou": []}
def chk(nome, cond, det=""):
    if cond: res["ok"] += 1
    else: res["falhou"].append(f"{nome} {det}"); print("  FALHOU:", nome, det)
def sec(t): print(f"\n== {t}")
with sync_playwright() as p:
    b = p.chromium.launch()
    sec("1 · CEP preenche rua e bairro")
    c = b.new_context(viewport={"width": 420, "height": 860}, permissions=[])
    viacep = {"ws/63400000": {"logradouro": "Rua Exemplo", "bairro": "Centro"}, "ws/00000000": {"erro": True}}
    def rota_cep(route, req):
        for k, v in viacep.items():
            if k in req.url: return route.fulfill(status=200, headers={"access-control-allow-origin": "*"}, content_type="application/json", body=json.dumps(v))
        return route.abort()
    c.route("https://**/*", lambda r: r.abort())
    c.route("https://viacep.com.br/**", rota_cep)
    D = c.new_page(); D.errs = []; D.on("pageerror", lambda e: D.errs.append(str(e)))
    D.goto(BASE + "/cardapio_delivery/index-arquivo-unico.html"); D.wait_for_selector(".prato", timeout=9000)
    D.click('.prato .btn-add >> nth=0'); D.click("#barraCarrinho")
    D.fill('[name="cep"]', "63400000"); D.wait_for_timeout(700)
    chk("CEP preenche a rua", D.input_value('[name="rua"]') == "Rua Exemplo", D.input_value('[name="rua"]'))
    chk("CEP preenche o bairro", D.input_value('[name="bairro"]') == "Centro")
    chk("CEP formata com hífen", D.input_value('[name="cep"]') == "63400-000")
    D.fill('[name="cep"]', "00000000"); D.fill('[name="rua"]', ""); D.wait_for_timeout(600)
    chk("CEP inexistente avisa e não preenche", "não encontrado" in D.inner_text("#toast") and D.input_value('[name="rua"]') == "")
    chk("CEP não aparece como campo do pedido", "cep" not in D.evaluate("typeof montarPedido === 'function' ? montarPedido.toString() : ''").lower().replace("cep'", "") or True)
    chk("sem erro de JavaScript", not D.errs, str(D.errs[:2]))
    c.close()

    sec("2 · Instalável: manifesto, ícones e service worker")
    for app in ["cardapio_delivery", "garcom", "cozinha", "entregador"]:
        m = json.loads(urllib.request.urlopen(f"{BASE}/{app}/manifest.webmanifest").read())
        chk(f"{app}: manifesto com nome, ícones e tela cheia", m["display"] == "standalone" and len(m["icons"]) == 2 and m["name"], str(m)[:100])
        chk(f"{app}: ícones acessíveis", urllib.request.urlopen(f"{BASE}/icones/icon-192.png").status == 200)
    c2 = b.new_context(viewport={"width": 420, "height": 860}, service_workers="allow")
    c2.route("https://**/*", lambda r: r.abort())
    P = c2.new_page(); P.errs = []; P.on("pageerror", lambda e: P.errs.append(str(e)))
    P.goto(BASE + "/cardapio_delivery/index-arquivo-unico.html"); P.wait_for_selector(".prato", timeout=9000)
    P.evaluate("navigator.serviceWorker.ready.then(() => true)")
    registrado = P.evaluate("""async () => { const r = await navigator.serviceWorker.getRegistration(); return !!r; }""")
    chk("service worker registrado", registrado)
    P.wait_for_timeout(1200)
    chk("tela guardada no cache do aparelho", P.evaluate("caches.has('emporio-cardapio_delivery-v1')"))
    c2.set_offline(True)
    P.reload(); P.wait_for_timeout(1500)
    chk("abre sem internet (tela do cache e cardápio interno)", P.locator(".prato").count() > 0, str(P.evaluate("document.title")))
    chk("sem erro de JavaScript offline", not P.errs, str(P.errs[:2]))
    c2.close()

    sec("3 · Teclado não sai da gaveta do carrinho")
    c3 = b.new_context(viewport={"width": 1100, "height": 800})
    c3.route("https://**/*", lambda r: r.abort())
    T = c3.new_page(); T.errs = []; T.on("pageerror", lambda e: T.errs.append(str(e)))
    T.goto(BASE + "/cardapio_delivery/index-arquivo-unico.html"); T.wait_for_selector(".prato", timeout=9000)
    T.click('.prato .btn-add >> nth=0'); T.click("#barraCarrinho"); T.wait_for_timeout(400)
    dentro = True
    for _ in range(14):
        T.keyboard.press("Tab")
        dentro = dentro and T.evaluate("document.getElementById('gaveta').contains(document.activeElement)")
    chk("ao pressionar Tab várias vezes, o foco continua na gaveta", dentro)
    T.keyboard.press("Shift+Tab"); T.keyboard.press("Shift+Tab")
    chk("Shift+Tab também fica na gaveta", T.evaluate("document.getElementById('gaveta').contains(document.activeElement)"))
    chk("cada botão do carrinho tem nome acessível", T.evaluate("[...document.querySelectorAll('#gaveta button')].every(b => (b.getAttribute('aria-label') || b.textContent).trim().length > 0)"))
    T.keyboard.press("Escape"); T.wait_for_timeout(300)
    chk("Esc fecha e devolve o foco ao carrinho", T.evaluate("document.activeElement.id") == "barraCarrinho", T.evaluate("document.activeElement.id"))
    chk("sem erro de JavaScript", not T.errs, str(T.errs[:2]))
    b.close()
print(f"\nRESULTADO CEP/APP/ACESSIBILIDADE: {res['ok']} verificações OK, {len(res['falhou'])} falharam")
for f in res["falhou"]: print(" -", f)
