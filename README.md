# The Erased Page: pipeline automático

Canal: **The Erased Page** · [@erasedpagehistory](https://www.youtube.com/@erasedpagehistory)
Nicho: história apagada de propósito, mistérios com fontes primárias, catástrofes esquecidas (EN-US).

Tudo roda no GitHub Actions. Seu computador pode estar desligado.

## O que acontece todo dia (06:17 de São Paulo)

| Etapa | Ferramenta | Arquivo |
|---|---|---|
| 1. Pega o próximo tema do backlog | Python | `channel/topics.yaml` |
| 2. Pesquisa e escreve o roteiro (~12 min) | Claude Code headless (sua assinatura) | `prompts/script.md` |
| 3. Checagem de fatos, citações e fontes | Claude Code | `prompts/factcheck.md` |
| 4. Narração | Kokoro-82M (open source, CPU) | `pipeline/tts.py` |
| 5. Monta as cenas (papel, tarja de censura) | HyperFrames HTML | `pipeline/compose.py`, `templates/` |
| 6. Renderiza 1080p30 + thumbnail 1280x720 | HyperFrames + Chrome | `pipeline/render.py` |
| 7. Publica agendado (22:00 UTC) ou entrega no Drive | YouTube Data API / Drive | `pipeline/publish.py` |
| 8. Salva roteiro, fact-check e backlog no repo | git | `episodes/` |

Toda semana (domingo) o Claude pesquisa novos temas e reordena o backlog (`weekly-topics.yml`).

Benchmark: ~4 min de render por minuto de vídeo num runner de 2 núcleos. Um episódio de 12 min leva ~50 min
de render, então 1 vídeo por dia cabe nos 2.000 minutos grátis do GitHub Free.

## Configuração (uma vez)

### 1. Token do Claude
No seu computador, com o Claude Code instalado:
```bash
claude setup-token
```
Salve o valor em **Settings → Secrets and variables → Actions → New repository secret** como `CLAUDE_CODE_OAUTH_TOKEN`.
Plano recomendado: Max. O Pro não tem limite suficiente para roteiros longos com pesquisa.

### 2. Google Cloud (upload e Drive)
1. console.cloud.google.com → novo projeto `erased-page-pipeline`
2. APIs e serviços → ativar **YouTube Data API v3** e **Google Drive API**
3. Tela de consentimento OAuth: tipo Externo, adicione seu e-mail como usuário de teste, depois **Publicar app** (senão o token expira em 7 dias)
4. Credenciais → Criar ID do cliente OAuth → **App para computador** → baixar o JSON
5. No seu computador: `pip install google-auth-oauthlib && python scripts/google_auth.py client_secret.json`
   Escolha o canal **The Erased Page** quando o Google perguntar.
6. Salve os 3 valores impressos como secrets: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`

### 3. Modo de publicação (variável `PUBLISH_MODE`)
Em **Settings → Secrets and variables → Actions → Variables**:

| Valor | Quando usar |
|---|---|
| `none` | Padrão. O vídeo fica como artifact do workflow por 14 dias |
| `drive` | Antes da auditoria. Cria uma pasta por episódio no Drive (opcional: `DRIVE_FOLDER_ID`) com vídeo, thumb, título, descrição e horário sugerido. Você agenda no Studio em 2 min |
| `youtube` | **Só depois de aprovado na auditoria da API.** Antes disso o YouTube trava os uploads como privados, sem recurso |

Rascunho do formulário de auditoria: `docs/youtube-api-audit.md`.

### 4. Canal
- Verifique o telefone do canal em youtube.com/verify (libera thumbnails personalizadas e vídeos >15 min)
- Studio → Personalização: banner, foto e descrição (textos em `channel/branding.md`)

## Rodar à mão
Actions → **Daily episode** → Run workflow (dá para escolher o tema e o modo de publicação).

Teste local de render, sem Claude e sem TTS:
```bash
python -m pipeline.run --script-file tests/fixtures/sample_script.json --tts dummy --publish none
```

## Regras que protegem a monetização
- Fact-check obrigatório antes da narração; se a história central não se sustenta, o episódio falha e vai para `failed` no backlog
- 5 estruturas narrativas em rodízio e 9 tipos de cena, sem repetir 3 seguidas (contra "inauthentic content")
- Zero imagem ou trecho de terceiros: todo visual é gerado; fontes OFL; GSAP com licença gratuita; trilha de fundo gerada por ruído
