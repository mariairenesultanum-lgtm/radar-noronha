# Como atualizar o Radar Noronha (para bots e automações)

Siga exatamente estes passos. **Não edite os arquivos .json à mão e não tente interpretar a conversa por conta própria:** o pipeline deste repositório já lê os boletins, os alertas de manobra e as mensagens soltas do porto, dos comandantes e das agências, corrige horários e calcula as previsões. Se você montar os dados de outro jeito, as médias, as janelas do cais e as previsões ficam erradas.

## 1. Pegar a conversa

- Exporte o grupo de WhatsApp **Navios Noronha**, **sem mídia**, com a conversa inteira (desde o início).
- Use o arquivo `_chat.txt`. Cada linha de mensagem precisa começar assim (formato do export do iPhone):
  `[02/12/2026, 20:48:53] Nome: texto da mensagem`
  Se o arquivo vier em outro formato (por exemplo `02/12/2026 20:48 - Nome: texto`, do Android), **pare e avise**: o leitor só entende o formato acima.
- Coloque o arquivo na raiz do repositório como `_chat.txt`. Ele **nunca** deve ser enviado ao GitHub (o `.gitignore` já impede; não force).

## 2. Preparar o repositório

- Repositório: `mariairenesultanum-lgtm/radar-noronha`.
- O site é publicado a partir da branch **`claude/site`**, não da `main`. Trabalhe sempre nela:
  ```
  git fetch origin
  git checkout -B claude/site origin/claude/site
  ```
- Precisa só de Python 3 (sem bibliotecas extras) e bash.

## 3. Rodar o pipeline

Na raiz do repositório:
```
bash pipeline/run.sh _chat.txt pipeline/central.json saida/
python3 -I build_site.py pagina.html saida/ . "DD/MM/AA HH:MM"
```
- No segundo comando, troque `DD/MM/AA HH:MM` pela data e hora atuais de Recife (ex.: `03/12/26 08:15`).
- O aviso `aviso: trecho não encontrado: Registre na Central de Operações.` é normal.
- `pipeline/central.json` tem o cadastro da frota e a lista `registros` (vazia por padrão). Não mude a frota. Veja o item 6 para registrar eventos manuais.

## 4. Conferir antes de enviar

Não envie se algum destes falhar:
- `viagens.json` tem pelo menos 800 viagens e não tem menos viagens que a versão anterior;
- `situacao_atual.json` tem pelo menos 1 linha e o campo `boletim` é o horário do último boletim da conversa;
- `janelas_cais.json` existe e tem a lista `previsoes`;
- nenhum arquivo `.json` contém nome de pessoa nem texto de mensagem do WhatsApp (o campo `boletim_por` deve estar vazio).

## 5. Enviar

```
git add -A
git commit -m "Atualização DD/MM HH:MM"
git push origin claude/site
```
- Nunca faça push na `main`, nunca use `--force` e não abra pull request.
- Envie só o que o `build_site.py` gerou ou alterou (index.html e os .json). Não envie `_chat.txt` nem a pasta `saida/`.
- O GitHub Pages publica em 1 a 2 minutos.

## 6. (Opcional) Informações que não estão na conversa

Se você souber de um evento que ainda não apareceu no grupo, acrescente em `registros` no `pipeline/central.json` antes do passo 3, e tire depois que o grupo confirmar:
```json
{"id": "reg-1", "embarcacao": "PORTO VALE XXI", "tipo": "saida_continente", "quando": "2026-12-03T17:00", "origem": "Recife", "obs": "", "status": "ativo"}
```
- `tipo`: `saida_continente`, `chegada_fundeio`, `atracacao`, `desatracacao`, `prog_atracacao` (atracação programada) ou `prog_desatracacao`.
- `quando`: horário de Noronha (1 h a mais que Recife), formato `AAAA-MM-DDTHH:MM`.
- `embarcacao`: nome exatamente como no cadastro (ex.: `ALRO`, `AMBIPAR 440`, `PORTO VALE XXI`).
- `status` precisa ser `"ativo"` (outro valor faz o registro ser ignorado).
- Nunca coloque nome de pessoa.

## O que não fazer

- Não reescrever `viagens.json`, `situacao_atual.json`, `programacao.json` ou `janelas_cais.json` diretamente.
- Não alterar `pagina.html`, `perfil_cais.json`, `mare_constantes.json` ou os scripts, a não ser que a Irene peça.
- Não apagar o histórico: o pipeline precisa da conversa inteira, não só das mensagens novas.
