/* Emporio Gourmet · leitura pública do cardápio no Firebase (Firestore via REST).
   Usado pelo cartão de visitas, pelo cardápio da mesa e pelo delivery.
   Se este arquivo não carregar, cada página continua funcionando com seus dados internos. */
(function () {
  var BASE = 'https://firestore.googleapis.com/v1/projects/empoprio/databases/(default)/documents/';
  var CACHE = 'emporio-publico', FOTO = 'emporio-foto-';

  function esc(t) {
    return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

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

  // Busca o cardápio publicado. Em caso de falha usa a última cópia guardada neste aparelho.
  function carregar() {
    var ctrl = new AbortController();
    var t = setTimeout(function () { ctrl.abort(); }, 3500);
    return fetch(BASE + 'cardapio/publico', { signal: ctrl.signal })
      .then(function (r) { clearTimeout(t); if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        var txt = j.fields.json.stringValue;
        try { localStorage.setItem(CACHE, txt); } catch (e) { /* sem espaço */ }
        return JSON.parse(txt);
      })
      .catch(function () {
        clearTimeout(t);
        try { var c = localStorage.getItem(CACHE); if (c) return JSON.parse(c); } catch (e) { /* ignora */ }
        return null;
      });
  }

  // Pratos "esgotados hoje" (marcados no painel). Só valem no dia em que foram marcados; sem cópia guardada de propósito.
  function carregarEstado(fuso) {
    var ctrl = new AbortController();
    var t = setTimeout(function () { ctrl.abort(); }, 2500);
    return fetch(BASE + 'operacao/estado', { signal: ctrl.signal })
      .then(function (r) { clearTimeout(t); if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        var e = JSON.parse(j.fields.json.stringValue);
        return e.dia === agoraEm(fuso).ymd && Array.isArray(e.esgotados) ? e.esgotados : [];
      })
      .catch(function () { clearTimeout(t); return []; });
  }

  // Converte os pratos publicados para o formato usado pelas páginas.
  function paraPratos(d) {
    return (d.pratos || []).map(function (p) {
      return { id: p.id, cat: p.categoria, nome: esc(p.nome), desc: esc(p.descricao), preco: Number(p.preco) || 0, img: p.foto || '', destaque: !!p.destaque, dias: Array.isArray(p.dias) ? p.dias : null, adic: Array.isArray(p.adicionais) ? p.adicionais : [] };
    });
  }

  function paraCategorias(d) {
    return (d.categorias || []).map(function (c) { return { id: c.id, nome: String(c.nome || ''), sub: String(c.sub || '') }; });
  }

  // Fotos enviadas pelo painel ficam em documentos próprios ("foto:ID"); o ID muda a cada foto nova, então o cache nunca fica velho.
  var cacheFotosMem = {};
  function srcFoto(ref) {
    var id = ref.slice(5);
    if (cacheFotosMem[id]) return Promise.resolve(cacheFotosMem[id]);
    return fetch(BASE + 'fotos/' + encodeURIComponent(id))
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) {
        var u = j.fields.d.stringValue;
        cacheFotosMem[id] = u;
        return u;
      });
  }

  function resolverImagens(raiz) {
    (raiz || document).querySelectorAll('img[data-foto]').forEach(function (img) {
      srcFoto(img.getAttribute('data-foto')).then(function (u) { img.src = u; }).catch(function () { img.remove(); });
    });
  }

  // ---- Pedidos: gravação com fila local (nada se perde se a internet cair) ----
  var PEND = 'emporio-pedidos-pendentes';
  function fsValor(v) {   // JavaScript -> formato do Firestore
    if (v === null || v === undefined) return { nullValue: null };
    if (typeof v === 'string') return { stringValue: v };
    if (typeof v === 'number') return Number.isInteger(v) ? { integerValue: String(v) } : { doubleValue: v };
    if (typeof v === 'boolean') return { booleanValue: v };
    if (Array.isArray(v)) return { arrayValue: { values: v.map(fsValor) } };
    var f = {}; Object.keys(v).forEach(function (k) { f[k] = fsValor(v[k]); });
    return { mapValue: { fields: f } };
  }
  function lerPend() { try { return JSON.parse(localStorage.getItem(PEND) || '[]'); } catch (e) { return []; } }
  function gravarPend(a) { try { localStorage.setItem(PEND, JSON.stringify(a)); } catch (e) { /* sem espaço */ } }
  // Tenta enviar tudo o que está na fila. Só sai da fila quando o servidor confirma.
  function enviarPedidos() {
    var fila = lerPend();
    if (!fila.length) return Promise.resolve(0);
    return Promise.all(fila.map(function (p) {
      var corpo = { fields: fsValor((function (x) { var c = {}; Object.keys(x).forEach(function (k) { if (k !== 'id') c[k] = x[k]; }); return c; })(p)).mapValue.fields };
      return fetch(BASE + 'pedidos?documentId=' + encodeURIComponent(p.id), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
        .then(function (r) { return (r.ok || r.status === 409) ? p.id : null; }).catch(function () { return null; });
    })).then(function (ids) {
      var ok = ids.filter(Boolean);
      gravarPend(lerPend().filter(function (p) { return ok.indexOf(p.id) < 0; }));
      return ok.length;
    });
  }
  function registrarPedido(p) { var fila = lerPend(); fila.push(p); gravarPend(fila); return enviarPedidos(); }

  window.CardapioNuvem = { enviarPedidos: enviarPedidos, registrarPedido: registrarPedido, fsValor: fsValor, lerPend: lerPend,  carregar: carregar, carregarEstado: carregarEstado, paraPratos: paraPratos, paraCategorias: paraCategorias, esc: esc, resolverImagens: resolverImagens, estadoHorario: estadoHorario, agoraEm: agoraEm, fmtHora: fmtHora };
})();
