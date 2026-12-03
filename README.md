# Radar Noronha

Página pública do Radar Noronha (Além Mar Transportes e Navegação), atualizada automaticamente a partir da Central de Operações.

## Janelas do cais

A aba **Janelas do cais** prevê atracações e desatracações no Porto de Santo Antônio considerando:
- as regras do cais aprendidas dos boletins (`perfil_cais.json`, gerado por `estudo_cais.py` a partir do export do WhatsApp; precisa do `build_data.py` do pipeline da Central): até 2 barcos, barcos que ocupam o cais sozinhos, médios e pequenos;
- a maré do porto (`mare.py` + `mare_constantes.json`, análise harmônica);
- a permanência típica e a janela de maré de cada barco, recalculadas a cada atualização a partir de `viagens.json` e `programacao.json`.

`build_site.py` roda `janelas.py` sozinho e grava `janelas_cais.json`. O simulador de cenários e o "melhor horário de saída" rodam no navegador (`janelas_sim.js`, mesma lógica de `janelas.py`); os cenários ficam só no navegador de quem os criou. Horários em hora de Noronha (UTC−2), o relógio dos boletins.

## Página e pipeline

- `pagina.html` é a página do Radar mantida aqui; `build_site.py` usa ela no lugar da página que vier como argumento.
- `pipeline/` tem a mesma leitura da conversa usada na Central de Operações: `bash pipeline/run.sh _chat.txt central.json saida/` e depois `python3 -I build_site.py pagina.html saida/ . "DD/MM/AA HH:MM"`.
  `eventos.py` lê as mensagens soltas do porto, comandantes e agências (atracou, saiu do cais, fundeou, saiu de Recife/Natal).
- Médias que aparecem no painel deixam de fora valores impossíveis (`excluido_da_media` em `viagens.json`); as previsões usam o valor típico (mediana), que acertou mais nos testes.
