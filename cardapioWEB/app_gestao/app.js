/* =====================================================
   EMPORIO GOURMET · PAINEL DE GESTÃO
   ===================================================== */

window.__painelOk = true;

const CONFIG = {
  chave: 'emporio-cardapio-dados',      // chave de armazenamento no navegador
  chaveSessao: 'emporio-painel-ok'
};

const CATEGORIAS_PADRAO = [
  { id: 'entradas',   nome: 'Entradas',           sub: 'Para começar com elegância', ativo: true },
  { id: 'principais', nome: 'Pratos Principais',  sub: 'Receitas autorais, preparadas na hora', ativo: true },
  { id: 'vinhos',     nome: 'Vinhos & Grelhados', sub: 'Brasa, fogo e a harmonização certa', ativo: true },
  { id: 'sobremesas', nome: 'Sobremesas',         sub: 'O encerramento perfeito', ativo: true }
];
const CATEGORIAS = [];   // espelha dados.categorias (ver sincCategorias)

const IMG = id => `https://images.unsplash.com/${id}?auto=format&fit=crop&w=400&q=70`;

/* ====== CONFIGURAÇÕES PADRÃO ====== */
function configPadrao() {
  const horario = { fuso: 'America/Fortaleza', dias: [0, 1, 2, 3, 4, 5, 6].map(i => ({ aberto: i !== 1, de: '19:00', ate: '23:30' })) };
  return {
    restaurante: { nome: 'Emporio Gourmet', telefone: '', whatsappContato: '', instagram: '', mapa: '', endereco: '', horario: resumoHorario(horario) },
    delivery: { ativo: true, respeitarHorario: true, whatsapp: '', taxaEntrega: 8, taxaPorBairro: false, bairros: [], pedidoMinimo: 40, tempoEstimado: '40 a 60 min', freteGratisAcima: 0, pagPix: true, pagCartao: true, pagDinheiro: true },
    mesa: { aviso: 'Cardápio para consulta no salão. Consulte o garçom para fazer seu pedido.', mostrarDestaques: true, mostrarFotos: true, quantidade: 10 },
    horario,
    taxasPagamento: { pix: 0, dinheiro: 0, debito: 1.5, credito: 3 },   // % cobrada pelas maquininhas (interno)
    sistema: { urlMesa: '../cardapio_local/cardapio-mesa.html', urlDelivery: '../cardapio_delivery/index-arquivo-unico.html', urlGarcom: '../garcom/index.html', urlCozinha: '../cozinha/index.html', urlEntregador: '../entregador/index.html', notas: '' }
  };
}
function mesclar(d) {   // garante que dados antigos ganhem as novas configurações
  const p = configPadrao();
  d.config = d.config || {};
  Object.keys(p).forEach(s => { d.config[s] = { ...p[s], ...(d.config[s] || {}) }; });
  const c = d.config;   // troca valores de exemplo de versões antigas pelos atuais
  if (c.sistema.urlMesa === '../cardapio-mesa.html') c.sistema.urlMesa = p.sistema.urlMesa;
  if (c.sistema.urlDelivery === '../cardapio delivery/index.html') c.sistema.urlDelivery = p.sistema.urlDelivery;
  if (c.delivery.whatsapp === '5588999999999') c.delivery.whatsapp = '';
  if (c.restaurante.horario === 'Ter a Dom, 18h às 23h') c.restaurante.horario = p.restaurante.horario;
  delete c.sistema.pin;
  if (!Array.isArray(d.categorias) || !d.categorias.length) d.categorias = CATEGORIAS_PADRAO.map(x => ({ ...x }));
  d.categorias.forEach(x => { if (x.ativo === undefined) x.ativo = true; });
  d.pratos.forEach(x => { if (x.dias === undefined) x.dias = null; });
  if (!Array.isArray(c.delivery.bairros)) c.delivery.bairros = [];
  c.delivery.bairros.forEach((b, i) => { if (!b.id) b.id = 'b' + i + Date.now().toString(36); });
  if (!c.horario || !Array.isArray(c.horario.dias) || c.horario.dias.length !== 7) c.horario = p.horario;
  return d;
}

/* ====== DADOS INICIAIS (cardápio padrão) ====== */
function dadosPadrao() {
  const nomes = ['Filé mignon','Rúcula','Parmesão','Alcaparras','Azeite trufado','Pão de fermentação natural','Burrata','Tomate confit','Manjericão','Camarão','Alho','Limão siciliano','Arroz arbóreo','Cogumelos','Salmão','Maracujá','Baroa','Aspargos','Massa fresca','Funghi secchi','Creme de leite','Ancho','Batata rústica','Linguiça artesanal','Frango','Chocolate belga','Sorvete de baunilha','Doce de leite','Banana','Castanhas','Pistache','Frutas vermelhas'];
  const ingredientes = nomes.map((nome, i) => ({ id: 'i' + (i + 1), nome, ativo: true }));
  const id = n => ingredientes.find(x => x.nome === n).id;
  const P = (pid, cat, nome, preco, desc, img, ings, destaque) =>
    ({ id: pid, cat, nome, preco, desc, img: IMG(img), ingredientes: ings.map(id), destaque: !!destaque, ativo: true, dias: null });
  return {
    versao: 3,
    config: configPadrao(),
    categorias: CATEGORIAS_PADRAO.map(x => ({ ...x })),
    ingredientes,
    pratos: [
      P('e1','entradas','Carpaccio de Filé Mignon',48,'Lâminas finas de filé, rúcula, lascas de parmesão, alcaparras e azeite trufado.','photo-1546069901-ba9599a7e63c',['Filé mignon','Rúcula','Parmesão','Alcaparras','Azeite trufado']),
      P('e2','entradas','Bruschetta Burrata',42,'Pão de fermentação natural, burrata cremosa, tomate confit e manjericão fresco.','photo-1482049016688-2d3e1b311543',['Pão de fermentação natural','Burrata','Tomate confit','Manjericão']),
      P('e3','entradas','Camarões ao Alho e Ervas',62,'Camarões salteados na manteiga clarificada com alho dourado e limão siciliano.','photo-1559847844-5315695dadae',['Camarão','Alho','Limão siciliano'],true),
      P('p1','principais','Risoto de Cogumelos Frescos',74,'Arroz arbóreo, mix de cogumelos, vinho branco, manteiga e parmesão envelhecido.','photo-1476224203421-9ac39bcb3327',['Arroz arbóreo','Cogumelos','Parmesão']),
      P('p2','principais','Salmão ao Molho de Maracujá',89,'Filé de salmão selado, purê de baroa, aspargos e redução de maracujá.','photo-1414235077428-338989a2e8c0',['Salmão','Maracujá','Baroa','Aspargos'],true),
      P('p3','principais','Fettuccine ao Funghi',68,'Massa fresca da casa, creme de leite, funghi secchi e toque de noz-moscada.','photo-1565299624946-b28f40a0ae38',['Massa fresca','Funghi secchi','Creme de leite']),
      P('v1','vinhos','Ancho na Brasa',128,'400 g de ancho maturado, batatas rústicas, farofa de alho e vinagrete da casa.','photo-1544025162-d76694265947',['Ancho','Batata rústica','Alho'],true),
      P('v2','vinhos','Espetinho Misto Gourmet',79,'Filé, frango e linguiça artesanal grelhados, com mandioca e molho chimichurri.','photo-1555939594-58d7cb561ad1',['Filé mignon','Frango','Linguiça artesanal']),
      P('v3','vinhos','Vinho Tinto Reserva (garrafa)',149,'Seleção do sommelier, encorpado, com notas de frutas negras.','photo-1510812431401-41d2bd2722f3',[]),
      P('s1','sobremesas','Petit Gâteau de Chocolate',36,'Bolo quente de chocolate belga com centro cremoso e sorvete de baunilha.','photo-1488477181946-6428a0291777',['Chocolate belga','Sorvete de baunilha'],true),
      P('s2','sobremesas','Panqueca de Doce de Leite',32,'Massa leve, doce de leite artesanal, banana caramelizada e castanhas.','photo-1567620905732-2d1ec7ab7445',['Doce de leite','Banana','Castanhas']),
      P('s3','sobremesas','Sorvete Artesanal',28,'Três bolas à escolha: baunilha, pistache ou frutas vermelhas, com calda quente.','photo-1563805042-7684c019e1cb',['Sorvete de baunilha','Pistache','Frutas vermelhas'])
    ]
  };
}

/* ====== HORÁRIOS (mesmo código da biblioteca dos cardápios) ====== */
/*TEMPO-INICIO*/
  var DIAS_CURTOS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
  // Data e hora atuais no fuso do restaurante (e não no do aparelho do cliente).
  function agoraEm(fuso) {
    var f = new Intl.DateTimeFormat('en-US', { timeZone: fuso || 'America/Fortaleza', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', weekday: 'short', hourCycle: 'h23' });
    var o = {};
    f.formatToParts(new Date()).forEach(function (p) { o[p.type] = p.value; });
    return { ymd: o.year + '-' + o.month + '-' + o.day, dow: { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 }[o.weekday], min: parseInt(o.hour, 10) * 60 + parseInt(o.minute, 10) };
  }
  function paraMin(hhmm) { var p = String(hhmm || '').split(':'); return (parseInt(p[0], 10) || 0) * 60 + (parseInt(p[1], 10) || 0); }
  function fmtHora(hhmm) { var p = String(hhmm || '0:00').split(':'); return parseInt(p[0], 10) + 'h' + (p[1] && p[1] !== '00' ? p[1] : ''); }
  // h = { dias: [7 itens a partir de domingo: { aberto, de:'19:00', ate:'23:30' }] }. Aceita horário que passa da meia-noite.
  function estadoHorario(h, fuso) {
    if (!h || !h.dias || h.dias.length !== 7 || !h.dias.some(function (d) { return d.aberto; })) return { configurado: false, aberto: true, texto: '' };
    var n = agoraEm(fuso), d = h.dias[n.dow], ontem = h.dias[(n.dow + 6) % 7], m = n.min, aberto = false, ate = null;
    if (d.aberto) { var de = paraMin(d.de), a = paraMin(d.ate); if (de < a ? (m >= de && m < a) : (m >= de)) { aberto = true; ate = d.ate; } }
    if (!aberto && ontem.aberto && paraMin(ontem.ate) < paraMin(ontem.de) && m < paraMin(ontem.ate)) { aberto = true; ate = ontem.ate; }
    if (aberto) return { configurado: true, aberto: true, texto: 'Aberto agora · até ' + fmtHora(ate) };
    for (var i = 0; i < 8; i++) {
      var dia = h.dias[(n.dow + i) % 7];
      if (!dia.aberto || (i === 0 && m >= paraMin(dia.de))) continue;
      return { configurado: true, aberto: false, texto: 'Fechado agora · abre ' + (i === 0 ? 'hoje' : i === 1 ? 'amanhã' : DIAS_CURTOS[(n.dow + i) % 7]) + ' às ' + fmtHora(dia.de) };
    }
    return { configurado: true, aberto: false, texto: 'Fechado agora' };
  }
  /*TEMPO-FIM*/

/* ====== UTILITÁRIOS ====== */
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const brl = v => Number(v).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const novoId = p => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
const nomeCat = id => (CATEGORIAS.find(c => c.id === id) || {}).nome || id;
const ingPorId = id => dados.ingredientes.find(i => i.id === id);

function avisar(msg) {
  const t = $('#toast');
  t.textContent = msg; t.classList.add('ativo');
  clearTimeout(avisar.t);
  avisar.t = setTimeout(() => t.classList.remove('ativo'), 2600);
}

/* ====== ARMAZENAMENTO ====== */
let dados;

function valido(d) {
  return d && Array.isArray(d.pratos) && Array.isArray(d.ingredientes);
}
function carregar() {
  try {
    const d = JSON.parse(localStorage.getItem(CONFIG.chave));
    if (valido(d)) return mesclar(d);
  } catch (e) { /* usa o padrão */ }
  return dadosPadrao();
}
function salvar() {
  try { localStorage.setItem(CONFIG.chave, JSON.stringify(dados)); }
  catch (e) { avisar('Não foi possível salvar neste navegador.'); }
  agendarPublicacao();
}

/* Ingredientes desativados que impedem o prato de ser servido */
const faltas = p => p.ingredientes.map(ingPorId).filter(i => i && !i.ativo);
let estadoOp = { dia: '', esgotados: [] };   // "esgotado hoje" (vale só no dia marcado)
const fusoP = () => (dados.config.horario && dados.config.horario.fuso) || 'America/Fortaleza';
const agoraP = () => agoraEm(fusoP());
const diaOkP = p => !p.dias || p.dias.includes(agoraP().dow);
const esgotadoP = p => estadoOp.dia === agoraP().ymd && estadoOp.esgotados.includes(p.id);
const disponivel = p => p.ativo && faltas(p).length === 0 && diaOkP(p) && !esgotadoP(p);

/* ====== RENDERIZAÇÃO ====== */
function renderTudo() {
  sincCategorias();
  montarSeletoresCategoria();
  $('#nPratos').textContent = dados.pratos.length;
  $('#nIng').textContent = dados.ingredientes.length;
  renderPratos();
  renderIngredientes();
  renderDash();
  renderPrecos();
  renderCategorias();
  renderHorarios();
  renderBairros();
  atualizarLinks();
}

function renderPratos() {
  const termo = $('#busca').value.trim().toLowerCase();
  const cat = $('#filtroCat').value;
  const st = $('#filtroStatus').value;
  const livre = !termo && !st;   // setas de ordem só sem busca/filtro de situação
  const lista = pratosOrdenados().filter(p =>
    (!termo || p.nome.toLowerCase().includes(termo)) &&
    (!cat || p.cat === cat) &&
    (!st || (st === 'ativo' && p.ativo) || (st === 'inativo' && !p.ativo) || (st === 'falta' && faltas(p).length))
  );
  $('#listaPratos').innerHTML = lista.length ? lista.map(p => {
    const f = faltas(p);
    const selos = [
      `<span class="selo">${esc(nomeCat(p.cat))}</span>`,
      p.destaque ? '<span class="selo">Destaque</span>' : '',
      !p.ativo ? '<span class="selo alerta">Desativado</span>' : '',
      f.length ? `<span class="selo alerta">Falta: ${esc(f.map(i => i.nome).join(', '))}</span>` : '',
      p.dias ? `<span class="selo">Serve: ${esc(p.dias.slice().sort((x, y) => (x + 6) % 7 - (y + 6) % 7).map(i => DIAS_CURTOS[i][0].toUpperCase() + DIAS_CURTOS[i].slice(1)).join(', '))}</span>` : '',
      p.ativo && !diaOkP(p) ? '<span class="selo alerta">Não é servido hoje</span>' : '',
      esgotadoP(p) ? '<span class="selo alerta">Esgotado hoje</span>' : '',
      disponivel(p) ? '<span class="selo ok">Disponível</span>' : ''
    ].join('');
    return `<li class="linha ${disponivel(p) ? '' : 'off'}">
      ${p.img ? `<img class="thumb" src="${esc(p.img)}" alt="" loading="lazy" onerror="this.outerHTML='<div class=&quot;thumb sem-foto&quot;>EG</div>'">` : '<div class="thumb sem-foto">EG</div>'}
      <div class="dados">
        <h3>${esc(p.nome)}</h3>
        <span class="preco">${brl(p.preco)}</span>
        <div class="selos">${selos}</div>
      </div>
      <div class="acoes-linha">
        <label class="sw" title="Ativar ou desativar prato">
          <input type="checkbox" data-acao="toggle-prato" data-id="${p.id}" ${p.ativo ? 'checked' : ''} aria-label="Prato ativo: ${esc(p.nome)}"><i></i>
        </label>
        <div class="botoes">
          ${livre ? `<button class="btn fino" data-acao="subir-prato" data-id="${p.id}" aria-label="Mover ${esc(p.nome)} para cima">▲</button><button class="btn fino" data-acao="descer-prato" data-id="${p.id}" aria-label="Mover ${esc(p.nome)} para baixo">▼</button>` : ''}
          <button class="btn fino" data-acao="esgotar-prato" data-id="${p.id}">${esgotadoP(p) ? 'Voltar ao cardápio' : 'Esgotado hoje'}</button>
          <button class="btn fino" data-acao="editar-prato" data-id="${p.id}">Editar</button>
          <button class="btn fino perigo" data-acao="excluir-prato" data-id="${p.id}">Excluir</button>
        </div>
      </div>
    </li>`;
  }).join('') : '<li class="vazio">Nenhum prato encontrado.</li>';
}

function renderIngredientes() {
  const ordenados = [...dados.ingredientes].sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
  $('#listaIng').innerHTML = ordenados.length ? ordenados.map(i => {
    const usos = dados.pratos.filter(p => p.ingredientes.includes(i.id)).length;
    return `<li class="linha ing ${i.ativo ? '' : 'off'}">
      <div class="dados">
        <h3>${esc(i.nome)}</h3>
        <span class="meta">${usos} ${usos === 1 ? 'prato usa' : 'pratos usam'} este ingrediente${i.ativo ? '' : ' · desativado'}</span>
      </div>
      <div class="acoes-linha">
        <label class="sw" title="Ativar ou desativar ingrediente">
          <input type="checkbox" data-acao="toggle-ing" data-id="${i.id}" ${i.ativo ? 'checked' : ''} aria-label="Ingrediente ativo: ${esc(i.nome)}"><i></i>
        </label>
        <div class="botoes">
          <button class="btn fino" data-acao="renomear-ing" data-id="${i.id}">Renomear</button>
          <button class="btn fino perigo" data-acao="excluir-ing" data-id="${i.id}">Excluir</button>
        </div>
      </div>
    </li>`;
  }).join('') : '<li class="vazio">Nenhum ingrediente cadastrado.</li>';
}

/* ====== AÇÕES: PRATOS ====== */
function renderChecks(selecionados) {
  const ord = [...dados.ingredientes].sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
  $('#checksIng').innerHTML = ord.length ? ord.map(i => `
    <label class="chk ${i.ativo ? '' : 'off'}">
      <input type="checkbox" value="${i.id}" ${selecionados.includes(i.id) ? 'checked' : ''}>
      <span>${esc(i.nome)}${i.ativo ? '' : ' (desativado)'}</span>
    </label>`).join('') : '<p class="meta">Cadastre um ingrediente abaixo.</p>';
}
const marcados = () => $$('#checksIng input:checked').map(c => c.value);

/* ====== FOTO DO PRATO (envio do aparelho ou URL) ====== */
let fotoTemp = '';

function atualizarPrevia() {
  const im = $('#fotoPrev');
  im.hidden = !fotoTemp; $('#fotoVazia').hidden = !!fotoTemp; $('#fotoRemover').hidden = !fotoTemp;
  if (fotoTemp) im.src = fotoTemp;
  $('#fotoInfo').textContent = fotoTemp.startsWith('data:')
    ? `Foto enviada do aparelho (${Math.round(fotoTemp.length * 0.75 / 1024)} KB).`
    : 'Escolha da galeria ou tire uma foto agora (no celular). Ela é reduzida automaticamente. Você também pode arrastar uma imagem para cá.';
}

function comprimirImagem(arq, max = 900) {   // reduz e converte para JPEG leve
  return new Promise((res, rej) => {
    const fr = new FileReader();
    fr.onerror = () => rej();
    fr.onload = () => {
      const img = new Image();
      img.onerror = () => rej();
      img.onload = () => {
        const k = Math.min(1, max / Math.max(img.width, img.height));
        const cv = document.createElement('canvas');
        cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
        const x = cv.getContext('2d');
        x.fillStyle = '#fff'; x.fillRect(0, 0, cv.width, cv.height);
        x.drawImage(img, 0, 0, cv.width, cv.height);
        let q = 0.82, out = cv.toDataURL('image/jpeg', q);
        while (out.length > 280000 && q > 0.45) { q -= 0.1; out = cv.toDataURL('image/jpeg', q); }
        res(out);
      };
      img.src = fr.result;
    };
    fr.readAsDataURL(arq);
  });
}

async function receberFoto(arq) {
  if (!arq) return;
  if (!arq.type.startsWith('image/')) return avisar('Escolha um arquivo de imagem (JPG ou PNG).');
  try {
    fotoTemp = await comprimirImagem(arq);
    $('#formPrato').img.value = '';
    atualizarPrevia(); avisar('Foto carregada.');
  } catch (e) { avisar('Não foi possível ler essa imagem. Tente JPG ou PNG.'); }
}

/* ====== ADICIONAIS E VARIAÇÕES (editor no cadastro do prato) ====== */
let adicTemp = [];
function renderAdic() {
  $('#adicLista').innerHTML = adicTemp.map((g, gi) => `
    <div class="grupo-adic">
      <div class="linha-g">
        <input type="text" data-ga="nome" data-gi="${gi}" value="${esc(g.nome)}" placeholder="Nome do grupo (ex.: Ponto)" maxlength="40" aria-label="Nome do grupo">
        <label class="chk"><input type="checkbox" data-ga="obrig" data-gi="${gi}" ${g.obrigatorio ? 'checked' : ''}> Obrigatório</label>
        <label class="chk"><input type="checkbox" data-ga="mult" data-gi="${gi}" ${g.multiplo ? 'checked' : ''}> Pode escolher vários</label>
        <button type="button" class="btn fino perigo" data-ga="rmgrupo" data-gi="${gi}">Remover grupo</button>
      </div>
      ${g.opcoes.map((o, oi) => `<div class="linha-o">
        <input type="text" data-ga="onome" data-gi="${gi}" data-oi="${oi}" value="${esc(o.nome)}" placeholder="Opção (ex.: Ao ponto)" maxlength="40" aria-label="Nome da opção">
        <span class="campo-p">+R$ <input type="text" inputmode="decimal" data-ga="opreco" data-gi="${gi}" data-oi="${oi}" value="${fmtNum(Number(o.preco || 0).toFixed(2))}" style="width:90px" aria-label="Acréscimo"></span>
        <button type="button" class="btn fino perigo" data-ga="rmopc" data-gi="${gi}" data-oi="${oi}" aria-label="Remover opção">×</button>
      </div>`).join('')}
      <button type="button" class="btn fino" data-ga="addopc" data-gi="${gi}">+ opção</button>
    </div>`).join('');
}
function lerAdic() {   // valida e devolve os grupos prontos para salvar (ou uma mensagem de erro)
  const grupos = [];
  for (const g of adicTemp) {
    const nome = (g.nome || '').trim();
    if (!nome) return { erro: 'Dê um nome a cada grupo de adicionais.' };
    const opcoes = [];
    for (const o of g.opcoes) {
      const on = (o.nome || '').trim();
      if (!on) continue;
      const preco = parseNum(String(o.preco ?? '0'));
      if (preco === null || preco < 0) return { erro: `Preço inválido na opção "${on}" do grupo "${nome}".` };
      opcoes.push({ id: o.id || novoId('o'), nome: on, preco: Math.round(preco * 100) / 100 });
    }
    if (!opcoes.length) return { erro: `O grupo "${nome}" precisa de pelo menos uma opção.` };
    grupos.push({ id: g.id || novoId('g'), nome, obrigatorio: !!g.obrigatorio, multiplo: !!g.multiplo, opcoes });
  }
  return { grupos };
}
$('#addGrupo')?.addEventListener('click', () => { adicTemp.push({ id: novoId('g'), nome: '', obrigatorio: false, multiplo: false, opcoes: [{ id: novoId('o'), nome: '', preco: 0 }] }); renderAdic(); });
document.addEventListener('input', e => {
  const c = e.target, d = c.dataset;
  if (!d.ga || !c.closest('#adicLista')) return;
  const g = adicTemp[Number(d.gi)];
  if (d.ga === 'nome') g.nome = c.value;
  if (d.ga === 'onome') g.opcoes[Number(d.oi)].nome = c.value;
  if (d.ga === 'opreco') g.opcoes[Number(d.oi)].preco = c.value;
});
document.addEventListener('change', e => {
  const c = e.target, d = c.dataset;
  if (!d.ga || !c.closest('#adicLista')) return;
  const g = adicTemp[Number(d.gi)];
  if (d.ga === 'obrig') { g.obrigatorio = c.checked; renderAdic(); }
  if (d.ga === 'mult') { g.multiplo = c.checked; renderAdic(); }
});
document.addEventListener('click', e => {
  const b = e.target.closest('[data-ga]');
  if (!b || !b.closest('#adicLista') || b.tagName === 'INPUT') return;   // campos são tratados no 'change'
  const d = b.dataset, gi = Number(d.gi);
  if (d.ga === 'rmgrupo') adicTemp.splice(gi, 1);
  if (d.ga === 'addopc') adicTemp[gi].opcoes.push({ id: novoId('o'), nome: '', preco: 0 });
  if (d.ga === 'rmopc') adicTemp[gi].opcoes.splice(Number(d.oi), 1);
  renderAdic();
});

function abrirPrato(id) {
  const f = $('#formPrato');
  const p = id ? dados.pratos.find(x => x.id === id) : null;
  f.dataset.id = id || '';
  $('#dlgTitulo').textContent = p ? 'Editar prato' : 'Novo prato';
  f.nome.value = p ? p.nome : '';
  f.cat.value = p ? p.cat : CATEGORIAS[0].id;
  f.preco.value = p ? String(p.preco).replace('.', ',') : '';
  f.desc.value = p ? p.desc : '';
  fotoTemp = p ? p.img : '';
  if ($('#fotoArq')) $('#fotoArq').value = '';
  f.img.value = /^https?:/i.test(fotoTemp) ? fotoTemp : '';
  atualizarPrevia();
  f.destaque.checked = p ? p.destaque : false;
  f.ativo.checked = p ? p.ativo : true;
  $('#ingRapido').value = '';
  $('#erroPrato').hidden = true;
  $$('#formPrato .invalido').forEach(e => e.classList.remove('invalido'));
  renderChecks(p ? p.ingredientes : []);
  adicTemp = p && Array.isArray(p.adicionais) ? JSON.parse(JSON.stringify(p.adicionais)) : [];
  renderAdic();
  renderDias(p && p.dias ? p.dias : [0, 1, 2, 3, 4, 5, 6]);
  $('#dlgPrato').showModal();
  f.nome.focus();
}

function erroPrato(msg, campo) {
  $('#erroPrato').textContent = msg; $('#erroPrato').hidden = false;
  $$('#formPrato .invalido').forEach(e => e.classList.remove('invalido'));
  if (campo) { campo.classList.add('invalido'); campo.focus(); }
}

function salvarPrato() {
  const f = $('#formPrato');
  const nome = f.nome.value.trim();
  const preco = parseFloat(f.preco.value.replace(/\./g, '').replace(',', '.'));
  if (!nome) return erroPrato('Informe o nome do prato.', f.nome);
  if (!(preco >= 0) || isNaN(preco)) return erroPrato('Informe um preço válido. Ex.: 48,90', f.preco);
  const url = fotoTemp;
  if (url && !/^(https?:\/\/|data:image\/)/i.test(url)) return erroPrato('O endereço da foto deve começar com http:// ou https://', f.img);

  const adic = lerAdic();
  if (adic.erro) return erroPrato(adic.erro);
  const diasSel = $$('#diasChecks input:checked').map(x => Number(x.value));
  if (!diasSel.length) return erroPrato('Escolha ao menos um dia da semana (ou desative o prato).', $('#diasChecks input'));
  const reg = {
    dias: diasSel.length === 7 ? null : diasSel,
    adicionais: adic.grupos,
    nome, cat: f.cat.value, preco: Math.round(preco * 100) / 100,
    desc: f.desc.value.trim(), img: url, ingredientes: marcados(),
    destaque: f.destaque.checked, ativo: f.ativo.checked
  };
  if (f.dataset.id) {
    Object.assign(dados.pratos.find(p => p.id === f.dataset.id), reg);
    avisar('Prato atualizado.');
  } else {
    dados.pratos.push({ id: novoId('p'), ...reg });
    avisar('Prato adicionado.');
  }
  salvar(); renderTudo();
  $('#dlgPrato').close();
}

/* ====== AÇÕES: INGREDIENTES ====== */
function criarIngrediente(nome) {
  nome = nome.trim();
  if (!nome) return null;
  const existente = dados.ingredientes.find(i => i.nome.toLowerCase() === nome.toLowerCase());
  if (existente) { avisar('Esse ingrediente já existe.'); return existente; }
  const novo = { id: novoId('i'), nome, ativo: true };
  dados.ingredientes.push(novo);
  salvar();
  return novo;
}

/* ====== DIÁLOGO PRÓPRIO (substitui confirm/prompt, que alguns ambientes bloqueiam) ====== */
function perguntar(titulo, msg, { input = null, ok = 'Confirmar' } = {}) {
  return new Promise(res => {
    const d = $('#dlgPergunta'), campo = $('#pgInput');
    $('#pgTitulo').textContent = titulo;
    $('#pgMsg').textContent = msg;
    $('#pgSim').textContent = ok;
    campo.hidden = input === null;
    if (input !== null) campo.value = input;
    let feito = false;
    const fim = v => { if (feito) return; feito = true; d.close(); res(v); };
    $('#pgSim').onclick = () => fim(input !== null ? campo.value : true);
    $('#pgNao').onclick = () => fim(null);
    campo.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); $('#pgSim').click(); } };
    d.oncancel = () => fim(null);
    d.showModal();
    (input !== null ? campo : $('#pgSim')).focus();
  });
}

/* ====== EVENTOS ====== */
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-acao]');
  if (!b || b.type === 'checkbox') return;
  const { acao, id } = b.dataset;

  if (acao === 'editar-prato') abrirPrato(id);

  if (acao === 'toggle-delivery') {
    const d = dados.config.delivery;
    d.ativo = !d.ativo; salvar(); renderDash(); renderCfg();
    avisar(d.ativo ? 'Delivery retomado.' : 'Delivery pausado.');
  }

  if (acao === 'excluir-prato') {
    const p = dados.pratos.find(x => x.id === id);
    if (await perguntar('Confirmar', `Excluir o prato "${p.nome}"? Esta ação não pode ser desfeita.\n\nDica: para só tirar do cardápio por um tempo, use o interruptor para desativar.`)) {
      dados.pratos = dados.pratos.filter(x => x.id !== id);
      salvar(); renderTudo(); avisar('Prato excluído.');
    }
  }

  if (acao === 'renomear-ing') {
    const i = ingPorId(id);
    const nome = await perguntar('Renomear ingrediente', 'Novo nome do ingrediente:', { input: i.nome, ok: 'Salvar' });
    if (nome && nome.trim()) { i.nome = nome.trim(); salvar(); renderTudo(); avisar('Ingrediente renomeado.'); }
  }

  if (acao === 'excluir-ing') {
    const i = ingPorId(id);
    const usos = dados.pratos.filter(p => p.ingredientes.includes(id)).length;
    const aviso = usos ? `\n\nEle será removido de ${usos} ${usos === 1 ? 'prato' : 'pratos'}.` : '';
    if (await perguntar('Confirmar', `Excluir o ingrediente "${i.nome}"?${aviso}\n\nDica: para só indicar que acabou, desative-o.`)) {
      dados.ingredientes = dados.ingredientes.filter(x => x.id !== id);
      dados.pratos.forEach(p => { p.ingredientes = p.ingredientes.filter(x => x !== id); });
      salvar(); renderTudo(); avisar('Ingrediente excluído.');
    }
  }
});

document.addEventListener('change', e => {
  const c = e.target;
  if (c.dataset.cfg) salvarCampo(c);
  if (c.dataset.preco) salvarPreco(c);
  if (c.dataset.acao === 'toggle-prato') {
    const p = dados.pratos.find(x => x.id === c.dataset.id);
    p.ativo = c.checked; salvar(); renderTudo();
    avisar(p.ativo ? 'Prato ativado.' : 'Prato desativado.');
  }
  if (c.dataset.acao === 'toggle-ing') {
    const i = ingPorId(c.dataset.id);
    i.ativo = c.checked; salvar(); renderTudo();
    avisar(i.ativo ? 'Ingrediente ativado.' : 'Ingrediente desativado. Pratos que o usam ficaram indisponíveis.');
  }
});

document.addEventListener('keydown', e => {
  if (e.key !== 'Enter' || e.target.tagName !== 'INPUT' || ['checkbox', 'file'].includes(e.target.type)) return;
  const id = e.target.id, form = e.target.closest('form');
  if (!form || id === 'ingRapido') return;
  e.preventDefault();
  if (form.id === 'formPin') $('#entrar').click();
  if (form.id === 'formIng') $('#addIng').click();
  if (form.id === 'formPrato') salvarPrato();
});

/* ====== NAVEGAÇÃO, LINKS E UTILITÁRIOS ====== */
function abrirAba(n) {
  $$('.aba').forEach(x => x.setAttribute('aria-selected', x.dataset.aba === n));
  $$('main > section').forEach(s => { s.hidden = s.id !== 'aba-' + n; });
  window.scrollTo(0, 0);
  if (n === 'vendas') carregarVendas(mesAtual || undefined);
  if (n === 'dashboard') carregarHoje();
  if (n === 'garcom') { carregarAcessoGarcom(); carregarAcessoCozinha(); carregarAcessoEntregador(); }
  if (n === 'historico') renderHistorico();
}
function atualizarTestarWa() {
  const n = dados.config.delivery.whatsapp, el = $('#testarWa');
  el.hidden = !n; el.href = 'https://wa.me/' + n + '?text=' + encodeURIComponent('Teste do delivery — ' + dados.config.restaurante.nome);
}
function atualizarLinks() {
  atualizarTestarWa();
  $$('[data-url]').forEach(l => { const k = { mesa: 'urlMesa', delivery: 'urlDelivery', garcom: 'urlGarcom', cozinha: 'urlCozinha', entregador: 'urlEntregador' }[l.dataset.url]; l.href = dados.config.sistema[k] || '#'; });
}
function parseNum(s) {
  s = String(s).trim();
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
  const n = parseFloat(s);
  return isNaN(n) ? null : n;
}
const fmtNum = n => String(n).replace('.', ',');
const getP = (o, p) => p.split('.').reduce((x, k) => x && x[k], o);
const setP = (o, p, v) => { const ks = p.split('.'), u = ks.pop(); ks.reduce((x, k) => x[k], o)[u] = v; };

/* ====== DASHBOARD ====== */
function renderDash() {
  const P = dados.pratos, disp = P.filter(disponivel), off = P.filter(p => !p.ativo);
  const falta = P.filter(p => p.ativo && faltas(p).length);
  const media = P.length ? P.reduce((s, p) => s + p.preco, 0) / P.length : 0;
  const kpis = [
    ['Disponíveis hoje', `${disp.length}/${P.length}`], ['Desativados', off.length], ['Sem ingrediente', falta.length],
    ['Preço médio', brl(media)], ['Ingredientes desativados', dados.ingredientes.filter(i => !i.ativo).length],
    ['Em destaque', P.filter(p => p.destaque && disponivel(p)).length]
  ];
  $('#kpis').innerHTML = kpis.map(([t, v]) => `<div class="kpi"><span>${t}</span><strong>${v}</strong></div>`).join('');

  const max = Math.max(1, ...CATEGORIAS.map(c => P.filter(p => p.cat === c.id).length));
  $('#grafCat').innerHTML = CATEGORIAS.map(c => {
    const n = P.filter(p => p.cat === c.id).length, d = P.filter(p => p.cat === c.id && disponivel(p)).length;
    return `<div class="barra-g"><span>${esc(c.nome)}</span><div class="trilho"><div class="preenche" style="width:${n / max * 100}%"><div class="disp" style="width:${n ? d / n * 100 : 0}%"></div></div></div><b>${d}/${n}</b></div>`;
  }).join('') + '<p class="meta">Barra clara: cadastrados. Barra dourada: disponíveis agora.</p>';

  const al = [
    ...(dados.config.delivery.whatsapp ? [] : ['<li><b>WhatsApp dos pedidos</b> não foi definido (aba Delivery): o delivery não consegue enviar pedidos</li>']),
    ...P.filter(p => p.ativo && esgotadoP(p)).map(p => `<li><b>${esc(p.nome)}</b> está esgotado hoje</li>`),
    ...P.filter(p => p.ativo && !diaOkP(p) && !esgotadoP(p)).map(p => `<li><b>${esc(p.nome)}</b> não é servido hoje</li>`),
    ...falta.map(p => `<li><b>${esc(p.nome)}</b> indisponível: falta ${esc(faltas(p).map(i => i.nome).join(', '))}</li>`),
    ...off.map(p => `<li><b>${esc(p.nome)}</b> está desativado</li>`),
    ...P.filter(p => p.ativo && !p.img).map(p => `<li><b>${esc(p.nome)}</b> está sem foto</li>`)
  ];
  $('#alertas').innerHTML = al.length ? al.slice(0, 8).join('') + (al.length > 8 ? `<li>+ ${al.length - 8} avisos</li>` : '') : '<li class="ok">Tudo em ordem.</li>';

  const uso = dados.ingredientes.map(i => ({ i, n: P.filter(p => p.ingredientes.includes(i.id)).length })).filter(x => x.n).sort((x, y) => y.n - x.n).slice(0, 6);
  const mx = Math.max(1, ...uso.map(x => x.n));
  $('#topIng').innerHTML = uso.length ? uso.map(x => `<div class="barra-g"><span>${esc(x.i.nome)}</span><div class="trilho"><div class="preenche" style="width:${x.n / mx * 100}%"><div class="disp" style="width:100%"></div></div></div><b>${x.n}</b></div>`).join('') : '<p class="meta">Nenhum ingrediente em uso.</p>';

  const d = dados.config.delivery, hr = dados.config.horario, eh = estadoHorario(hr, hr.fuso);
  const fechadoPeloHorario = d.respeitarHorario && eh.configurado && !eh.aberto;
  const est = !d.ativo ? ['alerta', 'Delivery pausado (manual)'] : fechadoPeloHorario ? ['alerta', 'Delivery fechado pelo horário'] : ['ok', 'Delivery aberto'];
  $('#operacao').innerHTML = `<p class="op ${est[0]}"><b>${est[1]}</b>
    <button class="btn fino" type="button" data-acao="toggle-delivery">${d.ativo ? 'Pausar' : 'Retomar'}</button></p>
    <p class="meta">${esc(eh.configurado ? eh.texto : 'Horário de funcionamento não configurado')}</p>
    <dl class="op-l">
      <div><dt>Taxa de entrega</dt><dd>${d.taxaPorBairro ? 'Por bairro (' + d.bairros.filter(b => b.ativo !== false).length + ')' : brl(d.taxaEntrega)}</dd></div>
      <div><dt>Pedido mínimo</dt><dd>${brl(d.pedidoMinimo)}</dd></div>
      <div><dt>Tempo estimado</dt><dd>${esc(d.tempoEstimado) || '—'}</dd></div>
      <div><dt>WhatsApp dos pedidos</dt><dd>${esc(d.whatsapp) || '—'}</dd></div>
    </dl>`;
}

/* ====== PREÇOS ====== */
function renderPrecos() {
  $('#listaPrecos').innerHTML = dados.pratos.map(p => `<li class="linha preco-l">
    <div class="dados"><h3>${esc(p.nome)}</h3><span class="meta">${esc(nomeCat(p.cat))}</span></div>
    <label class="campo-p">R$ <input type="text" inputmode="decimal" data-preco="${p.id}" value="${fmtNum(p.preco.toFixed(2))}" aria-label="Preço de ${esc(p.nome)}"></label>
  </li>`).join('');
}
function salvarPreco(c) {
  const v = parseNum(c.value), p = dados.pratos.find(x => x.id === c.dataset.preco);
  if (v === null || v < 0) { avisar('Informe um preço válido.'); c.value = fmtNum(p.preco.toFixed(2)); return; }
  p.preco = Math.round(v * 100) / 100; c.value = fmtNum(p.preco.toFixed(2));
  salvar(); renderPratos(); renderDash(); avisar('Preço atualizado.');
}
async function aplicarReajuste() {
  const pct = parseNum($('#precoPct').value), cat = $('#precoCat').value;
  if (pct === null || pct === 0 || pct < -90 || pct > 200) return avisar('Informe uma porcentagem entre -90 e 200 (diferente de 0).');
  const alvo = dados.pratos.filter(p => !cat || p.cat === cat);
  if (!alvo.length) return avisar('Nenhum prato nessa categoria.');
  const ok = await perguntar('Reajustar preços', `Aplicar ${pct > 0 ? '+' : ''}${fmtNum(pct)}% em ${alvo.length} ${alvo.length === 1 ? 'prato' : 'pratos'}${cat ? ' (' + nomeCat(cat) + ')' : ''}?`, { ok: 'Aplicar' });
  if (!ok) return;
  alvo.forEach(p => { p.preco = Math.max(0, Math.round(p.preco * (1 + pct / 100) * 100) / 100); });
  salvar(); $('#precoPct').value = ''; renderTudo(); avisar('Reajuste aplicado.');
}

/* ====== CONFIGURAÇÕES (delivery, mesa, sistema) ====== */
const CAMPOS = {
  delivery: [
    { p: 'delivery.ativo', t: 'switch', l: 'Receber pedidos de delivery' },
    { p: 'delivery.respeitarHorario', t: 'switch', l: 'Fechar o delivery automaticamente fora do horário de funcionamento' },
    { p: 'delivery.whatsapp', t: 'fone', l: 'WhatsApp que recebe os pedidos do delivery', d: 'É para este número que o cliente é levado ao finalizar o pedido. Somente números, com DDI e DDD (Brasil = 55). Ex.: 5584999999999' },
    { p: 'delivery.taxaEntrega', t: 'num', l: 'Taxa de entrega padrão (R$)', d: 'Usada quando a taxa por bairro está desligada.' },
    { p: 'delivery.taxaPorBairro', t: 'switch', l: 'Cobrar taxa diferente por bairro (lista logo abaixo)' },
    { p: 'delivery.pedidoMinimo', t: 'num', l: 'Pedido mínimo (R$)' },
    { p: 'delivery.freteGratisAcima', t: 'num', l: 'Frete grátis acima de (R$)', d: 'Use 0 para não oferecer frete grátis.' },
    { p: 'delivery.tempoEstimado', t: 'texto', l: 'Tempo estimado de entrega', d: 'Ex.: 40 a 60 min' },
    { t: 'titulo', l: 'Formas de pagamento aceitas' },
    { p: 'delivery.pagPix', t: 'switch', l: 'Pix' },
    { p: 'delivery.pagCartao', t: 'switch', l: 'Cartão na entrega' },
    { p: 'delivery.pagDinheiro', t: 'switch', l: 'Dinheiro' }
  ],
  mesa: [
    { p: 'mesa.aviso', t: 'area', l: 'Aviso exibido no topo do cardápio da mesa' },
    { p: 'mesa.mostrarDestaques', t: 'switch', l: 'Exibir a aba Destaques' },
    { p: 'mesa.mostrarFotos', t: 'switch', l: 'Exibir fotos dos pratos' },
    { p: 'mesa.quantidade', t: 'num', l: 'Número de mesas do salão', d: 'Quantas mesas aparecem na tela do garçom.' }
  ],
  sistema: [
    { p: 'restaurante.nome', t: 'texto', l: 'Nome do restaurante' },
    { t: 'titulo', l: 'Contatos (usados no cartão de visitas)' },
    { p: 'restaurante.whatsappContato', t: 'fone', l: 'WhatsApp de contato', d: 'Botão de WhatsApp do cartão de visitas. Deixe vazio para usar o número dos pedidos do delivery.' },
    { p: 'restaurante.instagram', t: 'texto', l: 'Instagram', d: 'Ex.: @emporiogourmet ou o link completo. Vazio = o botão fica oculto.' },
    { p: 'restaurante.mapa', t: 'texto', l: 'Link da localização (Google Maps)', d: 'Cole o link de "Compartilhar" do Google Maps. Vazio = o botão fica oculto.' },
    { p: 'restaurante.telefone', t: 'fone', l: 'Telefone do restaurante', d: 'Somente números, com DDD.' },
    { p: 'restaurante.endereco', t: 'texto', l: 'Endereço do restaurante' },
    { t: 'titulo', l: 'Taxas das maquininhas (para o valor líquido)' },
    { p: 'taxasPagamento.pix', t: 'num', l: 'Pix (%)', d: 'Porcentagem cobrada sobre o valor recebido. Use 0 se não houver taxa.' },
    { p: 'taxasPagamento.dinheiro', t: 'num', l: 'Dinheiro (%)', d: 'Normalmente 0.' },
    { p: 'taxasPagamento.debito', t: 'num', l: 'Cartão de débito (%)', d: 'Conforme o contrato da maquininha. Ex.: 1,5' },
    { p: 'taxasPagamento.credito', t: 'num', l: 'Cartão de crédito (%)', d: 'Conforme o contrato da maquininha. Ex.: 3' },
    { t: 'titulo', l: 'Sistema' },
    { p: 'sistema.urlMesa', t: 'texto', l: 'Endereço do cardápio da mesa', d: 'Caminho ou link usado nos atalhos do painel.' },
    { p: 'sistema.urlDelivery', t: 'texto', l: 'Endereço da área de delivery', d: 'Caminho ou link usado nos atalhos do painel.' },
    { p: 'sistema.urlGarcom', t: 'texto', l: 'Endereço da tela do garçom', d: 'Caminho ou link usado nos atalhos do painel.' },
    { p: 'sistema.urlCozinha', t: 'texto', l: 'Endereço da tela da cozinha', d: 'Caminho ou link usado nos atalhos do painel.' },
    { p: 'sistema.urlEntregador', t: 'texto', l: 'Endereço da tela do entregador', d: 'Caminho ou link usado nos atalhos do painel.' },
    { p: 'sistema.notas', t: 'area', l: 'Anotações do sistema', d: 'Espaço livre para lembretes da equipe.' }
  ]
};
function campoHTML(c) {
  if (c.t === 'titulo') return `<h3 class="sub-t">${c.l}</h3>`;
  const d = c.d ? `<small>${esc(c.d)}</small>` : '';
  if (c.t === 'switch') return `<label class="sw-row"><span class="sw"><input type="checkbox" data-cfg="${c.p}"><i></i></span>${c.l}</label>`;
  if (c.t === 'area') return `<label class="campo">${c.l}<textarea rows="2" data-cfg="${c.p}"></textarea>${d}</label>`;
  const im = c.t === 'texto' ? '' : ` inputmode="${c.t === 'fone' ? 'tel' : 'decimal'}"`;
  return `<label class="campo">${c.l}<input type="text" data-cfg="${c.p}" data-tipo="${c.t}"${im}>${d}</label>`;
}
function renderCfg() {
  Object.keys(CAMPOS).forEach(k => { $('#cfg-' + k).innerHTML = CAMPOS[k].map(campoHTML).join(''); });
  $$('[data-cfg]').forEach(el => {
    const v = getP(dados.config, el.dataset.cfg);
    if (el.type === 'checkbox') el.checked = !!v;
    else el.value = el.dataset.tipo === 'num' ? fmtNum(v ?? 0) : (v ?? '');
  });
}
function salvarCampo(c) {
  const path = c.dataset.cfg;
  let v;
  if (c.type === 'checkbox') v = c.checked;
  else if (c.dataset.tipo === 'num') {
    v = parseNum(c.value);
    if (v === null || v < 0) { avisar('Informe um valor numérico válido.'); c.value = fmtNum(getP(dados.config, path)); return; }
    c.value = fmtNum(v);
  } else if (c.dataset.tipo === 'fone') { v = c.value.replace(/\D/g, ''); c.value = v; }
  else v = c.value.trim();
  setP(dados.config, path, v);
  salvar(); renderDash(); atualizarLinks(); renderBairros(); avisar('Configuração salva.');
}

/* ====== ETAPA 1: categorias, ordem, esgotados, horários e bairros ====== */
function sincCategorias() { CATEGORIAS.length = 0; (dados.categorias || []).forEach(c => CATEGORIAS.push(c)); }
function montarSeletoresCategoria() {
  const ops = CATEGORIAS.map(c => `<option value="${esc(c.id)}">${esc(c.nome)}</option>`).join('');
  [['#filtroCat', '<option value="">Todas as categorias</option>'], ['#precoCat', '<option value="">Todas as categorias</option>'], ['#formPrato [name=cat]', '']].forEach(([s, pre]) => {
    const el = $(s), v = el.value; el.innerHTML = pre + ops;
    if ([...el.options].some(o => o.value === v)) el.value = v;
  });
}
const idxCat = id => { const i = CATEGORIAS.findIndex(c => c.id === id); return i < 0 ? 999 : i; };
const pratosOrdenados = () => [...dados.pratos].sort((x, y) => idxCat(x.cat) - idxCat(y.cat));   // ordenação estável: mantém a ordem manual dentro da categoria

function moverPrato(id, dir) {
  const p = dados.pratos.find(x => x.id === id), grupo = dados.pratos.filter(x => x.cat === p.cat);
  const j = grupo.indexOf(p) + dir;
  if (j < 0 || j >= grupo.length) return;
  const a1 = dados.pratos.indexOf(p), b1 = dados.pratos.indexOf(grupo[j]);
  [dados.pratos[a1], dados.pratos[b1]] = [dados.pratos[b1], dados.pratos[a1]];
  salvar(); renderPratos();
}
function moverCategoria(id, dir) {
  const i = dados.categorias.findIndex(x => x.id === id), j = i + dir;
  if (j < 0 || j >= dados.categorias.length) return;
  [dados.categorias[i], dados.categorias[j]] = [dados.categorias[j], dados.categorias[i]];
  salvar(); renderTudo();
}
function renderCategorias() {
  $('#listaCats').innerHTML = CATEGORIAS.map((c, i) => {
    const n = dados.pratos.filter(p => p.cat === c.id).length;
    return `<li class="linha cat-l ${c.ativo === false ? 'off' : ''}">
      <div class="dados">
        <input type="text" class="cat-in" data-catcampo="nome" data-id="${esc(c.id)}" value="${esc(c.nome)}" maxlength="40" aria-label="Nome da categoria">
        <input type="text" class="cat-in" data-catcampo="sub" data-id="${esc(c.id)}" value="${esc(c.sub || '')}" maxlength="80" placeholder="Frase abaixo do título (opcional)" aria-label="Frase abaixo do título de ${esc(c.nome)}">
        <span class="meta">${n} ${n === 1 ? 'prato' : 'pratos'}${c.ativo === false ? ' · oculta nos cardápios' : ''}</span>
      </div>
      <div class="acoes-linha">
        <label class="sw" title="Mostrar esta categoria nos cardápios"><input type="checkbox" data-acao="toggle-cat" data-id="${esc(c.id)}" ${c.ativo !== false ? 'checked' : ''} aria-label="Categoria ativa: ${esc(c.nome)}"><i></i></label>
        <div class="botoes">
          <button class="btn fino" data-acao="cat-subir" data-id="${esc(c.id)}" ${i === 0 ? 'disabled' : ''} aria-label="Mover ${esc(c.nome)} para cima">▲</button>
          <button class="btn fino" data-acao="cat-descer" data-id="${esc(c.id)}" ${i === CATEGORIAS.length - 1 ? 'disabled' : ''} aria-label="Mover ${esc(c.nome)} para baixo">▼</button>
          <button class="btn fino perigo" data-acao="cat-excluir" data-id="${esc(c.id)}">Excluir</button>
        </div>
      </div>
    </li>`;
  }).join('');
}

const ORDEM_DIAS = [1, 2, 3, 4, 5, 6, 0], NOMES_DIAS = ['Domingo', 'Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado'];
function renderDias(sel) {
  $('#diasChecks').innerHTML = ORDEM_DIAS.map(i => `<label class="chk"><input type="checkbox" value="${i}" ${sel.includes(i) ? 'checked' : ''}> ${DIAS_CURTOS[i][0].toUpperCase() + DIAS_CURTOS[i].slice(1)}</label>`).join('');
}
function resumoHorario(h) {   // "Terça a Domingo • 19h às 23h30"
  const grupos = [];
  ORDEM_DIAS.forEach((dia, pos) => {
    const d = h.dias[dia];
    if (!d.aberto) return;
    const g = grupos[grupos.length - 1];
    if (g && g.fim === pos - 1 && g.de === d.de && g.ate === d.ate) g.fim = pos; else grupos.push({ ini: pos, fim: pos, de: d.de, ate: d.ate });
  });
  return grupos.map(g => {
    const x = NOMES_DIAS[ORDEM_DIAS[g.ini]].replace('-feira', ''), y = NOMES_DIAS[ORDEM_DIAS[g.fim]].replace('-feira', '');
    return (g.ini === g.fim ? x : g.fim === g.ini + 1 ? x + ' e ' + y : x + ' a ' + y) + ' • ' + fmtHora(g.de) + ' às ' + fmtHora(g.ate);
  }).join(' | ') || 'Fechado';
}
function renderHorarios() {
  const h = dados.config.horario;
  $('#gradeHorario').innerHTML = ORDEM_DIAS.map(i => {
    const d = h.dias[i], off = d.aberto ? '' : 'disabled';
    return `<div class="hora-linha ${d.aberto ? '' : 'off'}">
      <label class="sw-row"><span class="sw"><input type="checkbox" data-hor="aberto" data-dia="${i}" ${d.aberto ? 'checked' : ''}><i></i></span>${NOMES_DIAS[i]}</label>
      <span class="hora-campos"><input type="time" data-hor="de" data-dia="${i}" value="${d.de}" ${off} aria-label="Abre ${NOMES_DIAS[i]}"><span>às</span><input type="time" data-hor="ate" data-dia="${i}" value="${d.ate}" ${off} aria-label="Fecha ${NOMES_DIAS[i]}"></span>
    </div>`;
  }).join('');
  $('#fusoSel').value = h.fuso;
  const e = estadoHorario(h, h.fuso);
  $('#resumoHorario').textContent = 'Será exibido assim: ' + resumoHorario(h);
  $('#estadoHorario').textContent = 'Agora: ' + (e.configurado ? e.texto : 'horário não configurado');
}
function renderBairros() {
  const d = dados.config.delivery;
  $('#blocoBairros').hidden = !d.taxaPorBairro;
  $('#listaBairros').innerHTML = d.bairros.map(b => `<li class="linha bairro-l ${b.ativo === false ? 'off' : ''}">
    <div class="dados">
      <input type="text" class="cat-in" data-bcampo="nome" data-id="${esc(b.id)}" value="${esc(b.nome)}" maxlength="50" aria-label="Nome do bairro">
      <label class="campo-p">R$ <input type="text" inputmode="decimal" data-bcampo="taxa" data-id="${esc(b.id)}" value="${fmtNum(Number(b.taxa).toFixed(2))}" aria-label="Taxa de ${esc(b.nome)}"></label>
    </div>
    <div class="acoes-linha">
      <label class="sw" title="Atender este bairro"><input type="checkbox" data-acao="toggle-bairro" data-id="${esc(b.id)}" ${b.ativo !== false ? 'checked' : ''} aria-label="Bairro ativo: ${esc(b.nome)}"><i></i></label>
      <button class="btn fino perigo" data-acao="bairro-excluir" data-id="${esc(b.id)}">Excluir</button>
    </div>
  </li>`).join('') || '<li class="vazio">Nenhum bairro cadastrado.</li>';
}

async function alternarEsgotado(id) {
  const antes = JSON.stringify(estadoOp), hoje = agoraP().ymd;
  if (estadoOp.dia !== hoje) estadoOp = { dia: hoje, esgotados: [] };
  const i = estadoOp.esgotados.indexOf(id);
  if (i >= 0) estadoOp.esgotados.splice(i, 1); else estadoOp.esgotados.push(id);
  renderTudo();
  try { await fsGravar('operacao/estado', 'json', JSON.stringify(estadoOp)); avisar(i >= 0 ? 'Prato voltou ao cardápio.' : 'Prato marcado como esgotado hoje.'); }
  catch (e) { estadoOp = JSON.parse(antes); renderTudo(); avisar(e.status === 403 ? 'Sem permissão: atualize as regras do Firestore (instruções na conversa).' : 'Não foi possível salvar agora. Tente de novo.'); }
}
async function carregarEstadoOp() {
  try {
    const t = await fsLer('operacao/estado', 'json');
    if (t) { const e = JSON.parse(t); if (e && Array.isArray(e.esgotados)) estadoOp = { dia: e.dia || '', esgotados: e.esgotados }; }
    renderTudo();
  } catch (e) { /* sem permissão ou sem conexão: segue sem a lista */ }
}

document.addEventListener('click', async e => {
  const b = e.target.closest('[data-acao]');
  if (!b || b.type === 'checkbox') return;
  const { acao, id } = b.dataset;
  if (acao === 'pedido-status') mudarStatus(id, b.dataset.status);
  if (acao === 'restaurar-backup') restaurarBackup(id);
  if (acao === 'subir-prato') moverPrato(id, -1);
  if (acao === 'descer-prato') moverPrato(id, 1);
  if (acao === 'esgotar-prato') alternarEsgotado(id);
  if (acao === 'cat-subir') moverCategoria(id, -1);
  if (acao === 'cat-descer') moverCategoria(id, 1);
  if (acao === 'cat-excluir') {
    const c = dados.categorias.find(x => x.id === id);
    if (dados.pratos.some(p => p.cat === id)) return avisar('Mova ou exclua os pratos desta categoria antes de excluí-la.');
    if (dados.categorias.length === 1) return avisar('É preciso manter ao menos uma categoria.');
    if (await perguntar('Excluir categoria', `Excluir a categoria "${c.nome}"?`, { ok: 'Excluir' })) { dados.categorias = dados.categorias.filter(x => x.id !== id); salvar(); renderTudo(); avisar('Categoria excluída.'); }
  }
  if (acao === 'bairro-excluir') {
    const bo = dados.config.delivery.bairros.find(x => x.id === id);
    if (await perguntar('Excluir bairro', `Excluir o bairro "${bo.nome}"?`, { ok: 'Excluir' })) { dados.config.delivery.bairros = dados.config.delivery.bairros.filter(x => x.id !== id); salvar(); renderTudo(); avisar('Bairro excluído.'); }
  }
});
document.addEventListener('change', e => {
  const c = e.target, d = c.dataset;
  if (d.acao === 'toggle-cat') { dados.categorias.find(x => x.id === d.id).ativo = c.checked; salvar(); renderTudo(); }
  if (d.acao === 'toggle-bairro') { dados.config.delivery.bairros.find(x => x.id === d.id).ativo = c.checked; salvar(); renderTudo(); }
  if (d.catcampo) {
    const cat = dados.categorias.find(x => x.id === d.id), v = c.value.trim();
    if (d.catcampo === 'nome' && !v) { c.value = cat.nome; return avisar('O nome da categoria não pode ficar vazio.'); }
    cat[d.catcampo] = v; salvar(); renderTudo();
  }
  if (d.bcampo) {
    const b = dados.config.delivery.bairros.find(x => x.id === d.id);
    if (d.bcampo === 'nome') { if (!c.value.trim()) { c.value = b.nome; return avisar('O nome do bairro não pode ficar vazio.'); } b.nome = c.value.trim(); }
    else { const v = parseNum(c.value); if (v === null || v < 0) { c.value = fmtNum(Number(b.taxa).toFixed(2)); return avisar('Informe uma taxa válida.'); } b.taxa = Math.round(v * 100) / 100; c.value = fmtNum(b.taxa.toFixed(2)); }
    salvar(); renderDash();
  }
  if (d.hor) {
    const dia = dados.config.horario.dias[Number(d.dia)];
    if (d.hor === 'aberto') dia.aberto = c.checked;
    else if (!c.value) { renderHorarios(); return avisar('Informe um horário válido.'); } else dia[d.hor] = c.value;
    dados.config.restaurante.horario = resumoHorario(dados.config.horario);
    salvar(); renderHorarios(); renderDash();
  }
  if (c.id === 'fusoSel') { dados.config.horario.fuso = c.value; salvar(); renderHorarios(); renderDash(); }
});

/* ====== ETAPA 2: VENDAS ====== */
let pedidosMes = [], mesAtual = '';
const rotuloOrigem = p => p.origem === 'mesa' ? 'Mesa ' + (p.mesa || '') : p.tipo === 'entrega' ? 'Entrega' + (p.bairro ? ' · ' + p.bairro : '') : 'Retirada';

async function carregarVendas(mes) {
  mesAtual = mes || mesAtual || agoraP().ymd.slice(0, 7);
  $('#mesVendas').value = mesAtual;
  $('#vendasStatus').textContent = 'Carregando pedidos…';
  try {
    const { ini, fim } = intervaloMes(mesAtual);
    pedidosMes = await fsConsultar('pedidos', 'criadoEm', ini, fim);
    $('#vendasStatus').textContent = `${pedidosMes.length} ${pedidosMes.length === 1 ? 'pedido' : 'pedidos'} em ${mesAtual}. Pedidos cancelados não entram no faturamento.`;
  } catch (e) {
    pedidosMes = [];
    $('#vendasStatus').textContent = e.status === 403 ? 'Sem permissão para ler os pedidos. Atualize as regras do Firestore (arquivo firestore.rules).' : 'Não foi possível carregar os pedidos agora.';
  }
  renderVendas();
}

async function carregarHoje() {   // indicadores do dia no Dashboard
  try {
    const hoje = agoraP().ymd, { ini, fim } = intervaloMes(hoje.slice(0, 7));
    const d = ativosP(await fsConsultar('pedidos', 'criadoEm', ini, fim)).filter(p => ymdLocal(p.criadoEm) === hoje);
    $('#kpisHoje').innerHTML = [['Faturamento hoje', brl(somaPedidos(d))], ['Pedidos hoje', d.length]].map(([t, v]) => `<div class="kpi"><span>${t}</span><strong>${v}</strong></div>`).join('');
  } catch (e) { $('#kpisHoje').innerHTML = ''; }
}

function renderVendas() {
  const ativos = ativosP(pedidosMes), hoje = agoraP().ymd;
  const dHoje = ativos.filter(p => ymdLocal(p.criadoEm) === hoje), totHoje = somaPedidos(dHoje);
  $('#kpiVendas').innerHTML = [
    ['Faturamento hoje', brl(totHoje)], ['Pedidos hoje', dHoje.length],
    ['Ticket médio hoje', dHoje.length ? brl(totHoje / dHoje.length) : '—'],
    ['Faturamento do mês', brl(somaPedidos(ativos))], ['Pedidos do mês', ativos.length],
    ['Cancelados no mês', pedidosMes.filter(p => p.status === 'cancelado').length],
    ['Taxas das maquininhas', brl(ativosP(pedidosMes).reduce((s, p) => s + taxasDoPedido(p), 0))],
    ['Valor líquido após taxas', brl(somaPedidos(ativosP(pedidosMes)) - ativosP(pedidosMes).reduce((s, p) => s + taxasDoPedido(p), 0))],
    ['Pronto → servido (média)', (() => { const t = pedidosMes.filter(p => p.origem === 'mesa' && p.statusCozinhaEm && p.servidoEm).map(p => (Date.parse(p.servidoEm) - Date.parse(p.statusCozinhaEm)) / 60000).filter(m => m >= 0); return t.length ? Math.round(t.reduce((s, m) => s + m, 0) / t.length) + ' min' : '—'; })()],
    ['Entrega média (saída → entregue)', (() => { const t = pedidosMes.filter(p => p.origem !== 'mesa' && p.saiuEm && p.entregueEm).map(p => (Date.parse(p.entregueEm) - Date.parse(p.saiuEm)) / 60000).filter(m => m >= 0); return t.length ? Math.round(t.reduce((s, m) => s + m, 0) / t.length) + ' min' : '—'; })()]
  ].map(([t, v]) => `<div class="kpi"><span>${t}</span><strong>${v}</strong></div>`).join('');

  const { dias } = intervaloMes(mesAtual || hoje.slice(0, 7));
  const porDia = Array(dias + 1).fill(0);
  ativos.forEach(p => { const dia = Number(ymdLocal(p.criadoEm).slice(8)); porDia[dia] += Number(p.total) || 0; });
  const max = Math.max(1, ...porDia);
  $('#grafDias').innerHTML = `<div class="colunas">${porDia.slice(1).map((v, i) => `<div class="col" title="Dia ${i + 1}: ${brl(v)}"><i style="height:${v / max * 100}%"></i><span>${i + 1}</span></div>`).join('')}</div><p class="meta">Passe o mouse sobre uma barra para ver o valor do dia.</p>`;

  const org = {}, pag = {};
  ativos.forEach(p => {
    const o = p.origem === 'mesa' ? 'Mesa' : 'Delivery', k = p.pagamento || 'Não informado';
    org[o] = (org[o] || 0) + (Number(p.total) || 0); pag[k] = (pag[k] || 0) + (Number(p.total) || 0);
  });
  const barras = obj => { const mx = Math.max(1, ...Object.values(obj)); return Object.entries(obj).sort((x, y) => y[1] - x[1]).map(([k, v]) => `<div class="barra-g"><span>${esc(k)}</span><div class="trilho"><div class="preenche" style="width:${v / mx * 100}%"><div class="disp" style="width:100%"></div></div></div><b>${brl(v)}</b></div>`).join('') || '<p class="meta">Sem vendas no mês.</p>'; };
  $('#grafPag').innerHTML = '<p class="meta">Por origem</p>' + barras(org) + '<p class="meta" style="margin-top:12px">Por forma de pagamento</p>' + barras(pag);

  const itens = {};
  ativos.forEach(p => (p.itens || []).forEach(i => {
    const q = Number(i.qtd) || 0, k = i.nome || '—';
    itens[k] = itens[k] || { qtd: 0, valor: 0 }; itens[k].qtd += q; itens[k].valor += q * (Number(i.preco) || 0);
  }));
  $('#topItens').innerHTML = Object.entries(itens).sort((x, y) => y[1].qtd - x[1].qtd || y[1].valor - x[1].valor).slice(0, 10)
    .map(([n, v]) => `<div class="op-l compacto"><div><dt>${esc(n)}</dt><dd>${v.qtd}× · ${brl(v.valor)}</dd></div></div>`).join('') || '<p class="meta">Sem vendas no mês.</p>';

  const f = $('#filtroPedidos').value;
  $('#listaPedidos').innerHTML = pedidosMes.filter(p => !f || p.status === f).map(p => {
    const dia = ymdLocal(p.criadoEm), itensTxt = (p.itens || []).map(i => `${i.qtd}× ${i.nome}`).join(', ');
    const cor = p.status === 'cancelado' ? 'alerta' : p.status === 'entregue' ? 'ok' : '';
    const botoes = p.origem === 'mesa' && p.status === 'novo'
      ? `<button class="btn fino perigo" data-acao="pedido-status" data-id="${esc(p.id)}" data-status="cancelado">Cancelar</button>`
      : p.status === 'novo'
      ? `<button class="btn fino" data-acao="pedido-status" data-id="${esc(p.id)}" data-status="entregue">Marcar entregue</button><button class="btn fino perigo" data-acao="pedido-status" data-id="${esc(p.id)}" data-status="cancelado">Cancelar</button>`
      : `<button class="btn fino" data-acao="pedido-status" data-id="${esc(p.id)}" data-status="novo">Reabrir</button>`;
    return `<li class="linha ${p.status === 'cancelado' ? 'off' : ''}">
      <div class="dados">
        <h3>${esc(p.cliente || 'Sem nome')} <span class="meta">· ${dia.slice(8)}/${dia.slice(5, 7)} ${hmLocal(p.criadoEm)}</span></h3>
        <span class="meta">${esc(rotuloOrigem(p))} · ${esc(pagamentoTxt(p))}${p.troco ? ' (troco para R$ ' + esc(p.troco) + ')' : ''}</span>
        <div class="meta">${esc(itensTxt)}${p.obs ? ' · Obs.: ' + esc(p.obs) : ''}</div>
        <div class="selos"><span class="selo ${cor}">${esc(p.status)}</span></div>
      </div>
      <div class="acoes-linha"><span class="preco">${brl(p.total)}</span><div class="botoes">${botoes}</div></div>
    </li>`;
  }).join('') || '<li class="vazio">Nenhum pedido neste filtro.</li>';
}

async function mudarStatus(id, status) {
  const p = pedidosMes.find(x => x.id === id);
  if (!p) return;
  const antes = p.status;
  p.status = status; renderVendas();
  try {
    await fsReq('PATCH', 'pedidos/' + encodeURIComponent(id) + '?updateMask.fieldPaths=status', { fields: { status: { stringValue: status } } });
    avisar(status === 'cancelado' ? 'Pedido cancelado. Ele sai do faturamento.' : 'Pedido atualizado.');
  } catch (e) { p.status = antes; renderVendas(); avisar('Não foi possível atualizar o pedido agora.'); }
}

function exportarCSV() {
  const cab = ['Data', 'Hora', 'Cliente', 'Telefone', 'Origem', 'Itens', 'Subtotal', 'Taxa', 'Total', 'Pagamento', 'Troco', 'Observações', 'Status'];
  const linhas = pedidosMes.map(p => [ymdLocal(p.criadoEm), hmLocal(p.criadoEm), p.cliente, p.telefone, rotuloOrigem(p),
    (p.itens || []).map(i => `${i.qtd}x ${i.nome}`).join('; '), fmtNum(Number(p.subtotal || 0).toFixed(2)), fmtNum(Number(p.taxa || 0).toFixed(2)),
    fmtNum(Number(p.total || 0).toFixed(2)), p.pagamento, p.troco, p.obs, p.status]);
  const csv = [cab, ...linhas].map(l => l.map(c => '"' + String(c ?? '').replace(/"/g, '""') + '"').join(';')).join('\r\n');
  baixarArquivo('\ufeff' + csv, `pedidos-${mesAtual}.csv`, 'text/csv');
}

/* ====== ETAPA 3: ACESSO DOS GARÇONS (uma conta compartilhada, criada e revogada aqui) ====== */
let garcomAcesso = null;
const fsValorP = v => {
  if (v === null || v === undefined) return { nullValue: null };
  if (typeof v === 'string') return { stringValue: v };
  if (typeof v === 'boolean') return { booleanValue: v };
  if (typeof v === 'number') return Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v };
  if (Array.isArray(v)) return { arrayValue: { values: v.map(fsValorP) } };
  const f = {}; Object.keys(v).forEach(k => { f[k] = fsValorP(v[k]); }); return { mapValue: { fields: f } };
};

async function carregarAcessoGarcom() {
  try {
    const j = await fsReq('GET', 'acessos/garcom');
    garcomAcesso = j && j.fields ? fromFS({ mapValue: { fields: j.fields } }) : null;
  } catch (e) { garcomAcesso = null; $('#garcomStatus').textContent = e.status === 403 ? 'Sem permissão para ver os acessos.' : 'Não foi possível carregar os acessos agora.'; return; }
  renderAcessoGarcom();
}
function renderAcessoGarcom() {
  const tem = !!garcomAcesso;
  $('#garcomStatus').textContent = !tem ? 'Nenhum acesso criado ainda.'
    : `Conta: ${garcomAcesso.email} · ${garcomAcesso.ativo ? 'ativa' : 'revogada (os garçons não conseguem entrar)'}`;
  $('#garcomNovo').hidden = tem;
  $('#garcomRevogar').hidden = !(tem && garcomAcesso.ativo);
  $('#garcomReativar').hidden = !(tem && !garcomAcesso.ativo);
  if ($('#garcomTrocar')) $('#garcomTrocar').hidden = !tem;
  $('#garcomQtdMesas').value = dados.config.mesa.quantidade ?? 10;
}
async function criarAcessoGarcom() {
  const email = $('#garcomEmail').value.trim(), senha = $('#garcomSenha').value;
  if (!email || senha.length < 8) return avisar('Informe um e-mail e uma senha com pelo menos 8 caracteres.');
  const r = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=${FB.apiKey}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password: senha, returnSecureToken: true }) });
  const j = await r.json();
  if (!r.ok) return avisar(j.error && j.error.message === 'EMAIL_EXISTS' ? 'Esse e-mail já tem uma conta. Use outro e-mail.' : 'Não foi possível criar o acesso agora.');
  try {
    await fsReq('PATCH', 'acessos/garcom', { fields: fsValorP({ uid: j.localId, email, ativo: true, criadoEm: new Date().toISOString() }).mapValue.fields });
    $('#garcomSenha').value = ''; $('#garcomEmail').value = '';
    await carregarAcessoGarcom(); avisar('Acesso criado. Os garçons entram com este e-mail e senha.');
  } catch (e) { avisar('A conta foi criada, mas não consegui salvar o acesso. Tente de novo.'); }
}
async function alterarAcessoGarcom(ativo) {
  try {
    await fsReq('PATCH', 'acessos/garcom?updateMask.fieldPaths=ativo', { fields: { ativo: { booleanValue: ativo } } });
    garcomAcesso.ativo = ativo; renderAcessoGarcom();
    avisar(ativo ? 'Acesso reativado.' : 'Acesso revogado. Os garçons já não conseguem entrar.');
  } catch (e) { avisar('Não foi possível alterar o acesso agora.'); }
}

/* ====== ACESSO DA COZINHA (mesmo fluxo do acesso dos garçons) ====== */
let cozinhaAcesso = null;
async function carregarAcessoCozinha() {
  try {
    const j = await fsReq('GET', 'acessos/cozinha');
    cozinhaAcesso = j && j.fields ? fromFS({ mapValue: { fields: j.fields } }) : null;
  } catch (e) { cozinhaAcesso = null; $('#cozinhaStatus').textContent = e.status === 403 ? 'Sem permissão para ver os acessos.' : 'Não foi possível carregar os acessos agora.'; return; }
  renderAcessoCozinha();
}
function renderAcessoCozinha() {
  const tem = !!cozinhaAcesso;
  $('#cozinhaStatus').textContent = !tem ? 'Nenhum acesso criado ainda.'
    : `Conta: ${cozinhaAcesso.email} · ${cozinhaAcesso.ativo ? 'ativa' : 'revogada (a cozinha não consegue entrar)'}`;
  $('#cozinhaNovo').hidden = tem;
  $('#cozinhaRevogar').hidden = !(tem && cozinhaAcesso.ativo);
  $('#cozinhaReativar').hidden = !(tem && !cozinhaAcesso.ativo);
  if ($('#cozinhaTrocar')) $('#cozinhaTrocar').hidden = !tem;
}
async function criarAcessoCozinha() {
  const email = $('#cozinhaEmail').value.trim(), senha = $('#cozinhaSenha').value;
  if (!email || senha.length < 8) return avisar('Informe um e-mail e uma senha com pelo menos 8 caracteres.');
  const r = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=${FB.apiKey}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password: senha, returnSecureToken: true }) });
  const j = await r.json();
  if (!r.ok) return avisar(j.error && j.error.message === 'EMAIL_EXISTS' ? 'Esse e-mail já tem uma conta. Use outro e-mail.' : 'Não foi possível criar o acesso agora.');
  try {
    await fsReq('PATCH', 'acessos/cozinha', { fields: fsValorP({ uid: j.localId, email, ativo: true, criadoEm: new Date().toISOString() }).mapValue.fields });
    $('#cozinhaSenha').value = ''; $('#cozinhaEmail').value = '';
    await carregarAcessoCozinha(); avisar('Acesso criado. A cozinha entra com este e-mail e senha.');
  } catch (e) { avisar('A conta foi criada, mas não consegui salvar o acesso. Tente de novo.'); }
}
async function alterarAcessoCozinha(ativo) {
  try {
    await fsReq('PATCH', 'acessos/cozinha?updateMask.fieldPaths=ativo', { fields: { ativo: { booleanValue: ativo } } });
    cozinhaAcesso.ativo = ativo; renderAcessoCozinha();
    avisar(ativo ? 'Acesso reativado.' : 'Acesso revogado. A cozinha já não consegue entrar.');
  } catch (e) { avisar('Não foi possível alterar o acesso agora.'); }
}

/* ====== ACESSO DO ENTREGADOR (mesmo fluxo do acesso dos garçons) ====== */
let entregadorAcesso = null;
async function carregarAcessoEntregador() {
  try {
    const j = await fsReq('GET', 'acessos/entregador');
    entregadorAcesso = j && j.fields ? fromFS({ mapValue: { fields: j.fields } }) : null;
  } catch (e) { entregadorAcesso = null; $('#entregadorStatus').textContent = e.status === 403 ? 'Sem permissão para ver os acessos.' : 'Não foi possível carregar os acessos agora.'; return; }
  renderAcessoEntregador();
}
function renderAcessoEntregador() {
  const tem = !!entregadorAcesso;
  $('#entregadorStatus').textContent = !tem ? 'Nenhum acesso criado ainda.'
    : `Conta: ${entregadorAcesso.email} · ${entregadorAcesso.ativo ? 'ativa' : 'revogada (o entregador não consegue entrar)'}`;
  $('#entregadorNovo').hidden = tem;
  $('#entregadorRevogar').hidden = !(tem && entregadorAcesso.ativo);
  $('#entregadorReativar').hidden = !(tem && !entregadorAcesso.ativo);
  if ($('#entregadorTrocar')) $('#entregadorTrocar').hidden = !tem;
}
async function criarAcessoEntregador() {
  const email = $('#entregadorEmail').value.trim(), senha = $('#entregadorSenha').value;
  if (!email || senha.length < 8) return avisar('Informe um e-mail e uma senha com pelo menos 8 caracteres.');
  const r = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=${FB.apiKey}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password: senha, returnSecureToken: true }) });
  const j = await r.json();
  if (!r.ok) return avisar(j.error && j.error.message === 'EMAIL_EXISTS' ? 'Esse e-mail já tem uma conta. Use outro e-mail.' : 'Não foi possível criar o acesso agora.');
  try {
    await fsReq('PATCH', 'acessos/entregador', { fields: fsValorP({ uid: j.localId, email, ativo: true, criadoEm: new Date().toISOString() }).mapValue.fields });
    $('#entregadorSenha').value = ''; $('#entregadorEmail').value = '';
    await carregarAcessoEntregador(); avisar('Acesso criado. O entregador entra com este e-mail e senha.');
  } catch (e) { avisar('A conta foi criada, mas não consegui salvar o acesso. Tente de novo.'); }
}
async function alterarAcessoEntregador(ativo) {
  try {
    await fsReq('PATCH', 'acessos/entregador?updateMask.fieldPaths=ativo', { fields: { ativo: { booleanValue: ativo } } });
    entregadorAcesso.ativo = ativo; renderAcessoEntregador();
    avisar(ativo ? 'Acesso reativado.' : 'Acesso revogado. O entregador já não consegue entrar.');
  } catch (e) { avisar('Não foi possível alterar o acesso agora.'); }
}

function iniciar() {
  dados = dadosInicial || carregar();

  // Categorias nos seletores
  sincCategorias(); montarSeletoresCategoria();

  // Abas
  $$('.aba').forEach(b => b.addEventListener('click', () => abrirAba(b.dataset.aba)));

  // Filtros
  ['#busca', '#filtroCat', '#filtroStatus'].forEach(s => $(s).addEventListener('input', renderPratos));

  // Prato
  $('#novoPrato').addEventListener('click', () => abrirPrato(null));
  $('#salvarPrato').addEventListener('click', salvarPrato);
  $$('[data-fechar]').forEach(b => b.addEventListener('click', () => $('#dlgPrato').close()));
  $('#addIngRapido').addEventListener('click', () => {
    const marcadosAntes = marcados();
    const n = criarIngrediente($('#ingRapido').value);
    if (!n) return;
    if (!marcadosAntes.includes(n.id)) marcadosAntes.push(n.id);
    renderChecks(marcadosAntes);
    $('#ingRapido').value = '';
    renderTudo();
  });
  $('#ingRapido').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); $('#addIngRapido').click(); } });

  // Ingredientes
  $('#addIng').addEventListener('click', () => {
    const antes = dados.ingredientes.length;
    const n = criarIngrediente($('#novoIng').value);
    if (n && dados.ingredientes.length > antes) { $('#novoIng').value = ''; renderTudo(); avisar('Ingrediente adicionado.'); }   // se já existia, o aviso "já existe" permanece
  });

  // Backup e publicação
  const baixar = (conteudo, nome, tipo) => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([conteudo], { type: tipo }));
    a.download = nome; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  $('#publicarAgora').addEventListener('click', () => { clearTimeout(timerPub); estadoNuvem('Salvando…'); publicar(); });
  $('#baixarJson').addEventListener('click', () => baixar(JSON.stringify(dados, null, 2), 'cardapio-backup.json', 'application/json'));
  $('#importar').addEventListener('change', async e => {
    const arq = e.target.files[0]; if (!arq) return;
    try {
      const d = JSON.parse(await arq.text());
      if (!valido(d)) throw new Error();
      if (await perguntar('Confirmar', 'Substituir o cardápio atual pelo backup selecionado?')) { dados = mesclar(d); salvar(); renderCfg(); renderTudo(); avisar('Backup importado.'); }
    } catch (err) { avisar('Arquivo de backup inválido.'); }
    e.target.value = '';
  });
  $('#restaurar').addEventListener('click', async () => {
    if (await perguntar('Confirmar', 'Restaurar o cardápio padrão? Todas as suas alterações serão perdidas.')) { dados = dadosPadrao(); salvar(); renderCfg(); renderTudo(); avisar('Cardápio padrão restaurado.'); }
  });

  // Foto do prato
  $('#fotoArq').addEventListener('change', e => { const arq = e.target.files[0]; e.target.value = ''; receberFoto(arq); });
  $('#formPrato').img.addEventListener('input', e => { fotoTemp = e.target.value.trim(); atualizarPrevia(); });
  $('#fotoRemover').addEventListener('click', () => { fotoTemp = ''; $('#formPrato').img.value = ''; atualizarPrevia(); });
  $('#fotoPrev').addEventListener('error', () => { $('#fotoPrev').hidden = true; $('#fotoVazia').hidden = false; });
  const caixa = $('#fotoBox');
  caixa.addEventListener('dragover', e => { e.preventDefault(); caixa.classList.add('arrastando'); });
  caixa.addEventListener('dragleave', () => caixa.classList.remove('arrastando'));
  caixa.addEventListener('drop', e => { e.preventDefault(); caixa.classList.remove('arrastando'); receberFoto(e.dataTransfer.files[0]); });

  // Garçom
  $('#criarGarcom').addEventListener('click', criarAcessoGarcom);
  $('#criarCozinha').addEventListener('click', criarAcessoCozinha);
  $('#cozinhaRevogar').addEventListener('click', () => alterarAcessoCozinha(false));
  $('#cozinhaReativar').addEventListener('click', () => alterarAcessoCozinha(true));
  $('#criarEntregador').addEventListener('click', criarAcessoEntregador);
  $('#entregadorRevogar').addEventListener('click', () => alterarAcessoEntregador(false));
  $('#entregadorReativar').addEventListener('click', () => alterarAcessoEntregador(true));
  $('#garcomRevogar').addEventListener('click', () => alterarAcessoGarcom(false));
  $('#garcomReativar').addEventListener('click', () => alterarAcessoGarcom(true));
  $('#garcomTrocar')?.addEventListener('click', async () => {
    if (await perguntar('Trocar conta dos garçons', 'A conta anterior deixará de ter acesso e você poderá cadastrar um novo e-mail e senha abaixo.', { ok: 'Trocar' })) {
      garcomAcesso = null; renderAcessoGarcom();
    }
  });
  $('#cozinhaTrocar')?.addEventListener('click', async () => {
    if (await perguntar('Trocar conta da cozinha', 'A conta anterior deixará de ter acesso e você poderá cadastrar um novo e-mail e senha abaixo.', { ok: 'Trocar' })) {
      cozinhaAcesso = null; renderAcessoCozinha();
    }
  });
  $('#entregadorTrocar')?.addEventListener('click', async () => {
    if (await perguntar('Trocar conta do entregador', 'A conta anterior deixará de ter acesso e você poderá cadastrar um novo e-mail e senha abaixo.', { ok: 'Trocar' })) {
      entregadorAcesso = null; renderAcessoEntregador();
    }
  });
  $('#garcomQtdMesas').addEventListener('change', e => { const v = parseInt(e.target.value, 10); if (!(v >= 1 && v <= 100)) { avisar('Informe entre 1 e 100 mesas.'); e.target.value = dados.config.mesa.quantidade; return; } dados.config.mesa.quantidade = v; salvar(); atualizarLinks(); renderCfg(); avisar('Número de mesas atualizado.'); });

  // Histórico e cópias
  $('#desfazerUltima').addEventListener('click', desfazerUltima);

  // Vendas
  $('#mesVendas').addEventListener('change', e => { if (e.target.value) carregarVendas(e.target.value); });
  $('#recarregarVendas').addEventListener('click', () => carregarVendas(mesAtual));
  $('#filtroPedidos').addEventListener('change', renderVendas);
  $('#exportCsv').addEventListener('click', exportarCSV);

  // Categorias e bairros novos
  const novaCat = () => {
    const nome = $('#novaCat').value.trim();
    if (!nome) return avisar('Digite o nome da categoria.');
    if (dados.categorias.some(c => c.nome.toLowerCase() === nome.toLowerCase())) return avisar('Essa categoria já existe.');
    dados.categorias.push({ id: novoId('c'), nome, sub: '', ativo: true });
    $('#novaCat').value = ''; salvar(); renderTudo(); avisar('Categoria adicionada.');
  };
  $('#addCat').addEventListener('click', novaCat);
  $('#novaCat').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); novaCat(); } });
  $('#addBairro').addEventListener('click', () => {
    const nome = $('#novoBairro').value.trim(), taxa = parseNum($('#novaTaxaBairro').value || '0');
    if (!nome) return avisar('Digite o nome do bairro.');
    if (taxa === null || taxa < 0) return avisar('Informe uma taxa válida.');
    if (dados.config.delivery.bairros.some(b => b.nome.toLowerCase() === nome.toLowerCase())) return avisar('Esse bairro já existe.');
    dados.config.delivery.bairros.push({ id: novoId('b'), nome, taxa: Math.round(taxa * 100) / 100, ativo: true });
    $('#novoBairro').value = ''; $('#novaTaxaBairro').value = ''; salvar(); renderTudo(); avisar('Bairro adicionado.');
  });

  // Preços, configurações e segurança
  $('#aplicarPct').addEventListener('click', aplicarReajuste);
  $('#resetSenha').addEventListener('click', async () => {
    try {
      const r = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key=${FB.apiKey}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ requestType: 'PASSWORD_RESET', email: sessao.email }) });
      if (!r.ok) throw new Error();
      avisar('E-mail de redefinição enviado para ' + sessao.email + '.');
    } catch (e) { avisar('Não foi possível enviar o e-mail agora.'); }
  });
  renderCfg();
  renderTudo();
}

/* ====== FIREBASE (Firestore e login via REST) ====== */
const FB = { apiKey: 'AIzaSyBKJx04K3Ei8Sz-lr4csPN-Go33TehTL6s', projectId: 'empoprio' };
const FS = `https://firestore.googleapis.com/v1/projects/${FB.projectId}/databases/(default)/documents/`;
const CHAVE_SESSAO = 'emporio-sessao', CHAVE_PEND = 'emporio-pendente', CHAVE_FOTO = 'emporio-foto-';
let sessao = null, dadosInicial = null, publicarNovo = false, offline = false, timerPub = null, publicando = false, refazer = false;
const enviadas = new Set();   // IDs de fotos que já estão no servidor

function estadoNuvem(txt, tipo) { const e = $('#nuvemStatus'); if (e) { e.textContent = txt; e.className = 'nuvem ' + (tipo || ''); } }

function guardarSessao(j) {
  sessao = { idToken: j.idToken || j.id_token, refreshToken: j.refreshToken || j.refresh_token, exp: Date.now() + (parseInt(j.expiresIn || j.expires_in, 10) || 3600) * 1000, email: j.email || (sessao && sessao.email) || '' };
  try { localStorage.setItem(CHAVE_SESSAO, JSON.stringify(sessao)); } catch (e) { /* ignora */ }
}
async function authLogin(email, senha) {
  const r = await fetch(`https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=${FB.apiKey}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password: senha, returnSecureToken: true }) });
  const j = await r.json();
  if (!r.ok) throw Object.assign(new Error((j.error && j.error.message) || 'ERRO'), { auth: true });
  guardarSessao(j);
}
async function renovar() {
  const r = await fetch(`https://securetoken.googleapis.com/v1/token?key=${FB.apiKey}`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'grant_type=refresh_token&refresh_token=' + encodeURIComponent(sessao.refreshToken) });
  if (!r.ok) throw new Error('SESSAO');
  guardarSessao(await r.json());
}
async function token() {
  if (!sessao) throw new Error('SESSAO');
  if (Date.now() > sessao.exp - 60000) await renovar();
  return sessao.idToken;
}
async function fsReq(metodo, caminho, corpo) {
  const r = await fetch(FS + caminho, { method: metodo, headers: { Authorization: 'Bearer ' + await token(), 'Content-Type': 'application/json' }, body: corpo ? JSON.stringify(corpo) : undefined });
  if (r.status === 404) return null;
  if (!r.ok) throw Object.assign(new Error('FS' + r.status), { status: r.status });
  return r.json();
}
async function fsLer(caminho, campo) { const j = await fsReq('GET', caminho); return j && j.fields && j.fields[campo] ? j.fields[campo].stringValue : null; }
const fsGravar = (caminho, campo, valor) => fsReq('PATCH', caminho, { fields: { [campo]: { stringValue: valor } } });

function hash(s) {   // identifica a foto pelo conteúdo: mesma foto = mesmo ID, e o ID nunca muda de conteúdo
  let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
  for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(36);
}

/* Fotos: no servidor ficam em documentos próprios ("foto:ID"); na memória do painel são data URLs */
const cacheFotosPainel = new Map();
async function hidratar(d) {
  const refs = [...new Set(d.pratos.map(p => p.img).filter(i => i && i.startsWith('foto:')))];
  await Promise.all(refs.map(async ref => {
    const id = ref.slice(5);
    let url = cacheFotosPainel.get(id) || null;
    if (!url) {
      try { url = await fsLer('fotos/' + id, 'd'); if (url) cacheFotosPainel.set(id, url); } catch (e) { /* ignora */ }
    }
    if (url) enviadas.add(id);
    d.pratos.forEach(p => { if (p.img === ref) p.img = url || ''; });
  }));
}
async function serializar() {
  const c = JSON.parse(JSON.stringify(dados));
  for (const p of c.pratos) {
    if (p.img && p.img.startsWith('data:')) {
      const id = 'f' + hash(p.img);
      if (!enviadas.has(id)) { await fsGravar('fotos/' + id, 'd', p.img); enviadas.add(id); cacheFotosPainel.set(id, p.img); }
      p.img = 'foto:' + id;
    }
  }
  return c;
}
function montarPublico(c) {   // o que os clientes enxergam: só pratos disponíveis, sem dados internos
  const nomeIng = id => (c.ingredientes.find(i => i.id === id) || {}).nome;
  const catAtiva = id => c.categorias.some(x => x.id === id && x.ativo !== false);
  const ok = p => p.ativo && catAtiva(p.cat) && p.ingredientes.every(id => { const i = c.ingredientes.find(x => x.id === id); return !i || i.ativo; });
  const ordem = id => { const i = c.categorias.findIndex(x => x.id === id); return i < 0 ? 999 : i; };
  const { restaurante, delivery, mesa, horario } = c.config;
  return {
    atualizadoEm: new Date().toISOString(), config: { restaurante, delivery, mesa, horario },
    categorias: c.categorias.filter(x => x.ativo !== false).map(({ id, nome, sub }) => ({ id, nome, sub: sub || '' })),
    pratos: [...c.pratos].sort((x, y) => ordem(x.cat) - ordem(y.cat)).filter(ok).map(p => ({ id: p.id, categoria: p.cat, nome: p.nome, preco: p.preco, descricao: p.desc, foto: p.img, destaque: p.destaque, dias: p.dias || null, adicionais: p.adicionais || [], ingredientes: p.ingredientes.map(nomeIng).filter(Boolean) }))
  };
}

function marcarPendente(sim) { try { if (sim) localStorage.setItem(CHAVE_PEND, '1'); else localStorage.removeItem(CHAVE_PEND); } catch (e) { /* ignora */ } }
function agendarPublicacao() {
  if (!sessao || !dados) return;
  marcarPendente(true); estadoNuvem('Salvando…');
  clearTimeout(timerPub); timerPub = setTimeout(publicar, 1500);
}
let ultimoPublicadoTxt = null;   // versão publicada anteriormente (base do histórico e do desfazer)
let backupHoje = null;
async function publicar(semHistorico = false) {
  if (publicando) { refazer = true; return; }
  publicando = true;
  try {
    const c = await serializar();
    const novoTxt = JSON.stringify(c), antesTxt = ultimoPublicadoTxt;
    await fsGravar('admin/dados', 'json', novoTxt);
    ultimoPublicadoTxt = novoTxt;
    if (!semHistorico && antesTxt && antesTxt !== novoTxt) registrarHistorico(antesTxt, novoTxt);   // não espera: não atrasa a publicação
    await fsGravar('cardapio/publico', 'json', JSON.stringify(montarPublico(c)));
    marcarPendente(false); estadoNuvem('Salvo na nuvem ✓', 'ok');
  } catch (e) {
    estadoNuvem(e.status === 403 ? 'Sem permissão para salvar' : 'Sem conexão: guardado neste aparelho', 'erro');
  }
  publicando = false;
  if (refazer) { refazer = false; agendarPublicacao(); }
}

function lerLocal() { try { const d = JSON.parse(localStorage.getItem(CONFIG.chave)); return valido(d) ? mesclar(d) : null; } catch (e) { return null; } }
async function carregarNuvem() {
  const local = lerLocal();
  if (localStorage.getItem(CHAVE_PEND) === '1' && local) { publicarNovo = true; return local; }   // há alterações ainda não enviadas
  const txt = await fsLer('admin/dados', 'json');   // erro 403 = conta sem permissão
  if (txt) {
    const d = JSON.parse(txt);
    if (valido(d)) { ultimoPublicadoTxt = txt; await hidratar(d); mesclar(d); try { localStorage.setItem(CONFIG.chave, JSON.stringify(d)); } catch (e) { /* ignora */ } return d; }
  }
  publicarNovo = true;   // primeira vez: envia o que existe (ou o cardápio padrão)
  return local || dadosPadrao();
}

/* ====== HISTÓRICO, DESFAZER E CÓPIAS DIÁRIAS ====== */
const TAM_MAX_HISTORICO = 900000;   // limite de um documento no Firestore (≈1 MB)
function achatar(o, pre = '', out = {}) {
  Object.keys(o || {}).forEach(k => {
    const v = o[k], chave = pre ? pre + '.' + k : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) achatar(v, chave, out); else out[chave] = v;
  });
  return out;
}
function rotuloCfg(k) {
  const nomes = { 'delivery.whatsapp': 'WhatsApp dos pedidos', 'delivery.taxaEntrega': 'Taxa de entrega', 'delivery.pedidoMinimo': 'Pedido mínimo',
    'delivery.freteGratisAcima': 'Frete grátis acima de', 'delivery.tempoEstimado': 'Tempo estimado', 'delivery.ativo': 'Delivery ativo',
    'delivery.respeitarHorario': 'Fechar fora do horário', 'delivery.taxaPorBairro': 'Taxa por bairro', 'mesa.aviso': 'Aviso da mesa',
    'mesa.quantidade': 'Número de mesas', 'restaurante.nome': 'Nome do restaurante', 'restaurante.telefone': 'Telefone',
    'restaurante.endereco': 'Endereço', 'restaurante.instagram': 'Instagram', 'restaurante.mapa': 'Link do mapa' };
  return nomes[k] || k;
}
function valorCfg(v) {
  if (v === undefined || v === null || v === '') return '(vazio)';
  if (typeof v === 'boolean') return v ? 'sim' : 'não';
  if (typeof v === 'number') return fmtNum(v);
  return String(v).length > 60 ? String(v).slice(0, 57) + '…' : String(v);
}
function resumoMudancas(antes, depois) {
  let A, B; try { A = JSON.parse(antes); B = JSON.parse(depois); } catch (e) { return []; }
  const out = [];
  const pa = new Map((A.pratos || []).map(p => [p.id, p])), pb = new Map((B.pratos || []).map(p => [p.id, p]));
  pb.forEach((p, id) => {
    const o = pa.get(id);
    if (!o) { out.push(`Prato criado: ${p.nome}`); return; }
    if (o.nome !== p.nome) out.push(`Prato renomeado: ${o.nome} → ${p.nome}`);
    if (o.preco !== p.preco) out.push(`Preço de ${p.nome}: ${brl(o.preco)} → ${brl(p.preco)}`);
    if (!!o.ativo !== !!p.ativo) out.push(`${p.nome} ${p.ativo ? 'ativado' : 'desativado'}`);
    if (o.cat !== p.cat) out.push(`${p.nome} mudou de categoria`);
    if (JSON.stringify(o.ingredientes || []) !== JSON.stringify(p.ingredientes || [])) out.push(`Ingredientes de ${p.nome} alterados`);
    if (JSON.stringify(o.adicionais || []) !== JSON.stringify(p.adicionais || [])) out.push(`Adicionais de ${p.nome} alterados`);
    if (JSON.stringify(o.dias || null) !== JSON.stringify(p.dias || null)) out.push(`Dias em que ${p.nome} é servido alterados`);
    if ((o.desc || '') !== (p.desc || '') || (o.img || '') !== (p.img || '') || !!o.destaque !== !!p.destaque) out.push(`Descrição, foto ou destaque de ${p.nome} alterados`);
  });
  pa.forEach((p, id) => { if (!pb.has(id)) out.push(`Prato excluído: ${p.nome}`); });
  const ca = new Map((A.categorias || []).map(c => [c.id, c])), cb = new Map((B.categorias || []).map(c => [c.id, c]));
  cb.forEach((c, id) => {
    if (!ca.has(id)) out.push(`Categoria criada: ${c.nome}`);
    else if (ca.get(id).nome !== c.nome) out.push(`Categoria renomeada: ${ca.get(id).nome} → ${c.nome}`);
    else if (!!ca.get(id).ativo !== !!c.ativo) out.push(`Categoria ${c.nome} ${c.ativo ? 'exibida' : 'ocultada'}`);
  });
  ca.forEach((c, id) => { if (!cb.has(id)) out.push(`Categoria excluída: ${c.nome}`); });
  const ia = new Map((A.ingredientes || []).map(i => [i.id, i])), ib = new Map((B.ingredientes || []).map(i => [i.id, i]));
  ib.forEach((i, id) => {
    if (!ia.has(id)) out.push(`Ingrediente criado: ${i.nome}`);
    else if (!!ia.get(id).ativo !== !!i.ativo) out.push(`Ingrediente ${i.nome} ${i.ativo ? 'ativado' : 'desativado'}`);
  });
  ia.forEach((i, id) => { if (!ib.has(id)) out.push(`Ingrediente excluído: ${i.nome}`); });
  const fa = achatar(A.config || {}), fb = achatar(B.config || {});
  new Set([...Object.keys(fa), ...Object.keys(fb)]).forEach(k => {
    if (k === 'sistema.notas' || k.startsWith('horario.') && k !== 'horario.fuso' && k !== 'horario.dias') return;
    if (k === 'horario.dias' || k === 'delivery.bairros') { if (JSON.stringify(fa[k]) !== JSON.stringify(fb[k])) out.push(k === 'horario.dias' ? 'Horário de funcionamento alterado' : 'Bairros de entrega alterados'); return; }
    if (JSON.stringify(fa[k]) !== JSON.stringify(fb[k])) out.push(`${rotuloCfg(k)}: ${valorCfg(fa[k])} → ${valorCfg(fb[k])}`);
  });
  return out.length > 40 ? [...out.slice(0, 40), `… e mais ${out.length - 40} alterações`] : out;
}
async function registrarHistorico(antes, depois) {
  const resumo = resumoMudancas(antes, depois);
  if (!resumo.length) return;
  const corpo = { criadoEm: new Date().toISOString(), usuario: (sessao && sessao.email) || '', resumo, desfeito: false };
  if (antes.length < TAM_MAX_HISTORICO) corpo.antes = antes; else corpo.semDesfazer = true;
  const id = 'h' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  try { await fsReq('PATCH', 'historico/' + id, { fields: fsValorP(corpo).mapValue.fields }); }
  catch (e) { /* o histórico não pode impedir a publicação */ }
}
function ymdDoConteudo(txt) {   // data de hoje no fuso do restaurante, lida do próprio conteúdo (funciona antes de carregar a tela)
  let fuso = 'America/Fortaleza';
  try { fuso = JSON.parse(txt).config.horario.fuso || fuso; } catch (e) { /* usa o padrão */ }
  const o = {}; new Intl.DateTimeFormat('en-CA', { timeZone: fuso, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date()).forEach(p => { o[p.type] = p.value; });
  return o.year + '-' + o.month + '-' + o.day;
}
async function backupDiario(txt) {   // uma cópia por dia, feita no primeiro acesso do dia
  const hoje = txt ? ymdDoConteudo(txt) : null;
  if (!txt || backupHoje === hoje) return;
  backupHoje = hoje;
  try {
    const j = await fsReq('GET', 'backups/' + hoje);
    if (!j) await fsReq('PATCH', 'backups/' + hoje, { fields: fsValorP({ json: txt, criadoEm: new Date().toISOString(), usuario: (sessao && sessao.email) || '' }).mapValue.fields });
  } catch (e) { backupHoje = null; }
}
async function consultarColecao(nome, limite) {
  const corpo = { structuredQuery: { from: [{ collectionId: nome }], orderBy: [{ field: { fieldPath: 'criadoEm' }, direction: 'DESCENDING' }], limit: limite } };
  const r = await fetch(FS.slice(0, -1) + ':runQuery', { method: 'POST', headers: { Authorization: 'Bearer ' + await token(), 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
  if (!r.ok) throw Object.assign(new Error('FS' + r.status), { status: r.status });
  const linhas = await r.json();
  return linhas.filter(x => x.document).map(x => ({ id: x.document.name.split('/').pop(), ...fromFS({ mapValue: { fields: x.document.fields || {} } }) }));
}
async function restaurarTxt(txt, { historico = true } = {}) {   // volta os dados para uma versão guardada e publica
  const d = JSON.parse(txt);
  if (!valido(d)) throw new Error('VERSAO_INVALIDA');
  dados = mesclar(d);
  salvar(); clearTimeout(timerPub);   // evita uma segunda publicação com o mesmo conteúdo
  await hidratar(dados);
  renderCfg(); renderTudo();
  await publicar(!historico);
}
async function desfazerUltima() {
  let lista;
  try { lista = await consultarColecao('historico', 30); } catch (e) { return avisar('Não foi possível ler o histórico agora.'); }
  const alvo = lista.find(h => !h.desfeito && h.antes);
  if (!alvo) return avisar('Não há alteração que possa ser desfeita.');
  const ok = await perguntar('Desfazer última alteração', 'Os dados voltam ao estado anterior a esta alteração:\n\n' + alvo.resumo.slice(0, 6).join('\n') + (alvo.resumo.length > 6 ? '\n…' : ''), { ok: 'Desfazer' });
  if (!ok) return;
  try {
    await restaurarTxt(alvo.antes, { historico: false });
    await fsReq('PATCH', 'historico/' + encodeURIComponent(alvo.id) + '?updateMask.fieldPaths=desfeito', { fields: { desfeito: { booleanValue: true } } });
    avisar('Alteração desfeita.'); renderHistorico();
  } catch (e) { avisar('Não foi possível desfazer agora. Tente de novo.'); }
}
async function renderHistorico() {
  try {
    const h = await consultarColecao('historico', 30);
    $('#listaHistorico').innerHTML = h.map(x => `<li class="linha"><div class="dados">
        <h3>${esc(new Date(x.criadoEm).toLocaleString('pt-BR'))}</h3>
        <span class="meta">${esc(x.usuario || '')}${x.desfeito ? ' · desfeita' : ''}${x.semDesfazer ? ' · muito grande para desfazer' : ''}</span>
        <ul class="itens-h">${(x.resumo || []).map(r => `<li>${esc(r)}</li>`).join('')}</ul></div></li>`).join('')
      || '<li class="vazio">Nenhuma alteração registrada ainda.</li>';
  } catch (e) { $('#listaHistorico').innerHTML = '<li class="vazio">Não foi possível carregar o histórico.</li>'; }
  try {
    const bk = await consultarColecao('backups', 60);
    $('#listaBackups').innerHTML = bk.map(x => `<li class="linha"><div class="dados"><h3>${esc(x.id)}</h3>
        <span class="meta">gerada em ${esc(new Date(x.criadoEm).toLocaleString('pt-BR'))}${x.usuario ? ' · ' + esc(x.usuario) : ''}</span></div>
        <div class="acoes-linha"><button class="btn fino" type="button" data-acao="restaurar-backup" data-id="${esc(x.id)}">Restaurar esta cópia</button></div></li>`).join('')
      || '<li class="vazio">Nenhuma cópia ainda. A cópia do dia é feita no primeiro acesso.</li>';
  } catch (e) { $('#listaBackups').innerHTML = '<li class="vazio">Não foi possível carregar as cópias.</li>'; }
}
async function restaurarBackup(id) {
  let txt;
  try { txt = await fsLer('backups/' + encodeURIComponent(id), 'json'); } catch (e) { return avisar('Não foi possível abrir essa cópia.'); }
  if (!txt) return avisar('Essa cópia não existe mais.');
  const ok = await perguntar('Restaurar cópia de ' + id, 'Todo o cardápio e as configurações voltam ao estado dessa cópia. As alterações feitas depois dela serão substituídas.', { ok: 'Restaurar' });
  if (!ok) return;
  try { await restaurarTxt(txt, { historico: true }); avisar('Cópia restaurada.'); renderHistorico(); }
  catch (e) { avisar('Não foi possível restaurar agora.'); }
}

/* ====== VENDAS: leitura de pedidos por período ====== */
function fromFS(v) {
  if (!v) return null;
  if ('stringValue' in v) return v.stringValue;
  if ('integerValue' in v) return Number(v.integerValue);
  if ('doubleValue' in v) return Number(v.doubleValue);
  if ('booleanValue' in v) return v.booleanValue;
  if ('nullValue' in v) return null;
  if ('arrayValue' in v) return (v.arrayValue.values || []).map(fromFS);
  if ('mapValue' in v) { const o = {}, f = v.mapValue.fields || {}; Object.keys(f).forEach(k => { o[k] = fromFS(f[k]); }); return o; }
  return null;
}
async function fsConsultar(colecao, campo, ini, fim) {
  const faixa = op => ({ fieldFilter: { field: { fieldPath: campo }, op, value: { stringValue: op === 'LESS_THAN' ? fim : ini } } });
  const corpo = { structuredQuery: { from: [{ collectionId: colecao }],
    where: { compositeFilter: { op: 'AND', filters: [faixa('GREATER_THAN_OR_EQUAL'), faixa('LESS_THAN')] } },
    orderBy: [{ field: { fieldPath: campo }, direction: 'DESCENDING' }], limit: 1000 } };
  const r = await fetch(FS.slice(0, -1) + ':runQuery', { method: 'POST', headers: { Authorization: 'Bearer ' + await token(), 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });
  if (!r.ok) throw Object.assign(new Error('FS' + r.status), { status: r.status });
  const linhas = await r.json();
  return linhas.filter(x => x.document).map(x => ({ id: x.document.name.split('/').pop(), ...fromFS({ mapValue: { fields: x.document.fields || {} } }) }));
}
const OFFS = { 'America/Fortaleza': -3, 'America/Manaus': -4, 'America/Rio_Branco': -5, 'America/Noronha': -2 };   // fusos do Brasil (sem horário de verão)
const offP = () => OFFS[fusoP()] ?? -3;
const p2 = n => String(n).padStart(2, '0');
const localDe = iso => new Date(Date.parse(iso) + offP() * 3600000);
const ymdLocal = iso => { const d = localDe(iso); return d.getUTCFullYear() + '-' + p2(d.getUTCMonth() + 1) + '-' + p2(d.getUTCDate()); };
const hmLocal = iso => { const d = localDe(iso); return p2(d.getUTCHours()) + ':' + p2(d.getUTCMinutes()); };
function intervaloMes(mes) {   // do dia 1 à meia-noite do último dia, no horário do restaurante
  const [y, m] = mes.split('-').map(Number), off = offP();
  return { ini: new Date(Date.UTC(y, m - 1, 1) - off * 3600000).toISOString(), fim: new Date(Date.UTC(y, m, 1) - off * 3600000).toISOString(), dias: new Date(Date.UTC(y, m, 0)).getUTCDate() };
}
const METODO_TAXA = { 'Pix': 'pix', 'Dinheiro': 'dinheiro', 'Cartão débito': 'debito', 'Cartão crédito': 'credito' };
const taxaDe = metodo => Number((dados.config.taxasPagamento || {})[METODO_TAXA[metodo]]) || 0;
/* divisão do pagamento: a lista feita pelo entregador/garçom, ou o pagamento único (cartão sem tipo = crédito) */
function divisaoPagamento(p) {
  if (Array.isArray(p.pagamentos) && p.pagamentos.length) return p.pagamentos.map(x => ({ metodo: x.metodo, valor: Number(x.valor) || 0 }));
  const metodo = p.pagamento === 'Pix' ? 'Pix' : p.pagamento === 'Dinheiro' ? 'Dinheiro' : p.pagamento === 'Cartão débito' ? 'Cartão débito' : 'Cartão crédito';
  return [{ metodo, valor: Number(p.total) || 0 }];
}
const pagamentoTxt = p => divisaoPagamento(p).map(x => x.metodo + (divisaoPagamento(p).length > 1 ? ' R$ ' + fmtNum(x.valor.toFixed(2)) : '')).join(' + ');
const taxasDoPedido = p => divisaoPagamento(p).reduce((s, x) => s + x.valor * taxaDe(x.metodo) / 100, 0);
const ativosP = arr => arr.filter(p => p.status !== 'cancelado' && !(p.origem === 'mesa' && p.status === 'novo'));   // conta de mesa aberta ainda não é faturamento
const somaPedidos = arr => arr.reduce((s, p) => s + (Number(p.total) || 0), 0);
function baixarArquivo(conteudo, nome, tipo) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([conteudo], { type: tipo })); a.download = nome; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/* ====== ACESSO (login por e-mail e senha) ====== */
function erroLogin(m) { const e = $('#pinErro'); e.textContent = m; e.hidden = false; }
function msgLogin(e) {
  const c = e && e.message || '';
  if (/INVALID_LOGIN_CREDENTIALS|INVALID_PASSWORD|EMAIL_NOT_FOUND|INVALID_EMAIL/.test(c)) return 'E-mail ou senha incorretos.';
  if (/TOO_MANY_ATTEMPTS/.test(c)) return 'Muitas tentativas. Aguarde alguns minutos e tente de novo.';
  if (/OPERATION_NOT_ALLOWED/.test(c)) return 'Ative o login por e-mail/senha no Firebase (Authentication).';
  return 'Não foi possível entrar. Verifique a conexão.';
}
async function liberar() {
  estadoNuvem('Carregando…');
  try {
    try { dadosInicial = await carregarNuvem(); if (ultimoPublicadoTxt) backupDiario(ultimoPublicadoTxt); }   // cópia do dia: antes de qualquer alteração de hoje
    catch (e) { if (e.status === 403) throw e; dadosInicial = lerLocal() || dadosPadrao(); offline = true; }
    $('#bloqueio').hidden = true;
    iniciar();
    carregarEstadoOp();
    carregarHoje();
    $('#contaAtual').textContent = 'Conta conectada: ' + (sessao.email || '');
    if (publicarNovo) agendarPublicacao(); else if (offline) estadoNuvem('Sem conexão: usando dados deste aparelho', 'erro'); else estadoNuvem('Sincronizado ✓', 'ok');
  } catch (e) {
    erroLogin(e.status === 403 ? 'Esta conta não tem permissão para editar o cardápio. Confira o UID nas regras do Firestore.' : 'Não foi possível carregar os dados. Tente novamente.');
    sessao = null; try { localStorage.removeItem(CHAVE_SESSAO); } catch (_) { /* ignora */ }
    estadoNuvem('');
  }
}
$('#entrar').addEventListener('click', async () => {
  const email = $('#loginEmail').value.trim(), senha = $('#loginSenha').value, b = $('#entrar');
  $('#pinErro').hidden = true;
  if (!email || !senha) return erroLogin('Informe e-mail e senha.');
  b.disabled = true; b.textContent = 'Entrando…';
  try { await authLogin(email, senha); await liberar(); } catch (e) { erroLogin(msgLogin(e)); }
  b.disabled = false; b.textContent = 'Entrar';
});
$('#sair').addEventListener('click', () => {
  try { localStorage.removeItem(CHAVE_SESSAO); } catch (e) { /* ignora */ }
  location.reload();
});
(async () => {   // mantém conectado neste aparelho até clicar em "Sair"
  try {
    const s = JSON.parse(localStorage.getItem(CHAVE_SESSAO));
    if (s && s.refreshToken) { sessao = s; await token(); await liberar(); }
  } catch (e) { sessao = null; }
})();
