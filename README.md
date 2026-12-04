# The Erased Page: pipeline automático (v2, cinematográfico)

Canal: **The Erased Page** · [@erasedpagehistory](https://www.youtube.com/@erasedpagehistory)
Documentários de 25 a 30 min em inglês, estrutura de jornada do herói, ilustrações pintadas em movimento,
narrador britânico com emoção e trilha dramática. Tudo roda no GitHub Actions, com o seu computador desligado.

## O que acontece todo dia (06:17 de São Paulo)

| Etapa | Ferramenta | Arquivo |
|---|---|---|
| 1. Pega o próximo tema | Python | `channel/topics.yaml` |
| 2. Pesquisa + plano na jornada do herói (12 estágios, personagens, cenários) | Claude Code (sua assinatura) | `prompts/outline.md` |
| 3. Escreve 4 atos (~4.000 palavras) com ~150 shots: imagem, câmera, atmosfera, emoção | Claude Code | `prompts/act.md` |
| 4. Fact-check: fatos, citações, anacronismos nas imagens | Claude Code | `prompts/factcheck.md` |
| 5. Narração britânica com emoção (tags [whispers], [gravely]...) | ElevenLabs v4 via AI Gateway | `pipeline/tts.py` |
| 6. Trilha por capítulo, conforme o clima, com ducking sob a voz | Kevin MacLeod CC BY | `pipeline/music.py` |
| 7. Ilustrações pintadas, com personagens consistentes | FLUX 3.1 via AI Gateway | `pipeline/images.py` |
| 8. Montagem: câmera, dissolves, partículas, grão, letterbox, legendas, capítulos | HyperFrames | `pipeline/compose.py` |
| 9. Render 1080p30 + 3 thumbnails (Test & compare) | HyperFrames + Chrome | `pipeline/render.py` |
| 10. Publica agendado ou entrega no Drive, com créditos da trilha | YouTube API / Drive | `pipeline/publish.py` |

## Aprovação antes de cada vídeo (ligada por padrão)
1. Às 06:17 o pipeline escreve o roteiro completo e renderiza só os primeiros ~45 s (voz, trilha, arte e thumbs reais).
2. Abre uma issue **"Aprovar prévia: <título>"** com o link do vídeo da prévia e as 3 thumbnails.
3. Você comenta:
   - `/approve` → renderiza o episódio completo (~3 h) e publica; o link do vídeo aparece na própria issue.
   - `/reject o que mudar` → a nota vai para `channel/feedback.md`, vira regra para todos os roteiros, e uma nova prévia é gerada.
   - `/rerender` → refaz só a prévia, reaproveitando o mesmo roteiro.
4. Enquanto houver prévia pendente, nenhum episódio novo é iniciado.

Para desligar a aprovação: variável `REQUIRE_APPROVAL=false`. Duração da prévia: `PREVIEW_SECONDS` (padrão 45).

## Custo estimado por episódio de ~27 min

| Item | Custo |
|---|---|
| Voz ElevenLabs v4 (~24 mil caracteres a US$0,08/mil) | ~US$1,90 |
| ~150 ilustrações FLUX 3.1 fast (US$0,0075 cada) + 3 thumbs | ~US$1,15 |
| Trilha | US$0 |
| GitHub Actions (~3 h/dia) | US$0 com repo público; ~US$20/mês em repo privado (passa dos 2.000 min grátis) |
| **Total** | **~US$3 por vídeo, ~US$90/mês** + plano Claude |

Modo econômico (~US$0,50 por vídeo): variáveis `TTS_MODEL=google/gemini-3.8-flash-tts`, `TTS_VOICE=Charon`,
`IMAGE_PROVIDER=cloudflare` (FLUX schnell, cota grátis diária da Cloudflare). Menos emoção e menos detalhe.

## Secrets (Settings → Secrets and variables → Actions)

| Secret | Para quê | Como conseguir |
|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Roteiro e fact-check | `claude setup-token` no seu computador (plano Max recomendado) |
| `AI_GATEWAY_API_KEY` | Voz + ilustrações | vercel.com → AI Gateway → API Keys → Create (adicione créditos) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN` | Drive / YouTube | `scripts/google_auth.py` (veja abaixo) |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Só no modo econômico | dash.cloudflare.com → Workers AI |

Variável `PUBLISH_MODE`: `none` (artifact por 14 dias), `drive` (pasta pronta no Drive) ou `youtube`
(só depois da auditoria da API; antes disso o YouTube trava uploads via API como privados).

### Google (Drive / YouTube)
1. console.cloud.google.com → projeto novo → ativar YouTube Data API v3 e Google Drive API
2. Tela de consentimento OAuth: Externo, seu e-mail como teste, **Publicar app** (senão o token expira em 7 dias)
3. Credenciais → ID do cliente OAuth → App para computador → baixar JSON
4. `pip install google-auth-oauthlib && python scripts/google_auth.py client_secret.json` e escolha o canal The Erased Page
5. Salve os 3 valores como secrets

## Testes
- Actions → Daily episode → Run workflow → marque **smoke**: renderiza a cena-amostra do Geta. Com `AI_GATEWAY_API_KEY`
  presente usa voz e ilustrações reais; sem a chave usa silêncio e silhuetas.
- Local, sem rede: `python -m pipeline.run --script-file tests/fixtures/sample_script.json --tts dummy --images placeholder --publish none`
- Prévia sem render: adicione `--no-render` (gera voz, trilha, ilustrações e thumbnails).

## Proteções de monetização
- Fact-check obrigatório; episódio que não se sustenta vai para `failed` no backlog.
- Roteiro original por episódio, jornada do herói adaptada à história real, ~150 cenas únicas (contra "inauthentic content").
- Arte original gerada, fontes OFL, GSAP grátis, trilha CC BY creditada, flag de conteúdo sintético ativada no upload.
