# Emporio Gourmet · sistema de cardápio, pedidos e gestão

Sistema para o restaurante, feito em HTML, CSS e JavaScript, com banco de dados no Firebase
(plano gratuito). Hospedado como site estático (GitHub Pages).

## Telas

| Pasta | Quem usa | O que faz |
|---|---|---|
| `index.html` | Clientes | Cartão de visitas, com contatos e horário do painel |
| `cardapio_local/` | Clientes no salão | Cardápio da mesa, somente consulta |
| `cardapio_delivery/` | Clientes | Pedidos para entrega ou retirada, por WhatsApp e no sistema |
| `garcom/` | Garçons | Mapa de mesas, lançamento de pedidos, fechamento de conta, prontos |
| `cozinha/` | Cozinha | Pedidos novos, em preparo e prontos |
| `entregador/` | Entregadores | Entregas prontas, rotas, saída e entrega |
| `app_gestao/` | Dono | Cardápio, preços, horários, pedidos e faturamento, acessos, histórico e cópias |

Cada tela de equipe pode ser instalada no celular (botão "Adicionar à tela inicial").

## Arquivos importantes

- `firestore.rules`: regras de acesso ao banco. Publicar no Firebase (Firestore → Regras).
  Trocar `COLE_AQUI_SEU_UID` pelo UID da conta do dono.
- `cardapio-nuvem.js`: leitura do cardápio publicado, usada pelo cartão e pelos cardápios.
- `icones/`, `*/manifest.webmanifest`, `*/sw.js`: instalação como app e uso sem internet.
- `testes/`: baterias de teste. Ver `testes/README.md`.

## Publicação

1. Publicar o `firestore.rules` no Firebase.
2. Enviar os arquivos ao repositório do GitHub (mantendo as pastas).
3. No painel de gestão, publicar o cardápio (aba Backup, "Publicar agora").

## Segurança

- Cada função tem uma conta própria, criada no painel de gestão e revogável a qualquer momento.
- As regras do Firebase limitam cada conta ao que ela precisa fazer (ver `firestore.rules`).
- O cliente nunca vê telefone, endereço ou dados de outros pedidos.

## Pagamentos

- O sistema **não processa pagamentos online**. Não há campo de cartão, nem conta bancária, nem gravação de dados de pagamento.
- O cliente escolhe a forma de pagamento no pedido (Pix, cartão ou dinheiro), e o pagamento é combinado com o restaurante.
- O entregador registra as formas usadas na entrega (inclusive mais de uma, como Pix e dinheiro) e confirma o recebimento.
- As taxas das maquininhas são cadastradas no painel de gestão (aba "Restaurante, contatos e sistema") e usadas no valor líquido após taxas.
- Se um dia for necessário pagamento online, o caminho seguro é um provedor de pagamentos com a tela hospedada por ele, o que exige um servidor próprio.
