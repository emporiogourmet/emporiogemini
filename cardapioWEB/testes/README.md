# Testes

As baterias testam as telas de ponta a ponta (navegador real, com Playwright) contra um
**Firebase simulado**. Nada é gravado no projeto real.

```bash
pip install playwright && python -m playwright install chromium
python3 testes/rodar_todos.py
```

| Arquivo | O que cobre |
|---|---|
| 01 | Cardápio da mesa, delivery, cartão de visitas e painel base |
| 02 | Horários, taxa por bairro, categorias, ordem e dias da semana |
| 03 | Pedidos do delivery, faturamento, histórico do mês e exportação |
| 04 | Acesso do garçom, mapa de mesas, lançamento, fila offline e fechamento |
| 05 | Cardápio publicado no formato antigo e mensagens de erro reais |
| 06 | Adicionais e variações em todas as telas |
| 07 | Cozinha: andamento do preparo e limites de permissão |
| 08 | Busca de pratos e lista de prontos do garçom |
| 09 | Entregador: rota, localização do cliente e entrega |
| 10 | Saída para entrega, lotes por bairro e rota com várias paradas |
| 11 | Histórico de alterações, desfazer e cópias diárias |
| 12 | Botão "Servido na mesa" e indicadores de tempo |
| 13 | CEP, instalação como app (offline) e foco no teclado |
| 14 | Pagamento combinado pelo entregador, calculadora de troco, taxas das maquininhas e valor líquido |

Os testes de permissão simulam as regras do Firestore. Eles **não substituem** o teste com o
projeto real: depois de publicar `firestore.rules`, confira no site que cada tela abre e
grava o que deve.
