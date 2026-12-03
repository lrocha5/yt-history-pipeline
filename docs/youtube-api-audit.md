# YouTube API Services: Audit and Quota Extension Form (rascunho)

Formulário: https://support.google.com/youtube/contact/yt_api_form
Escolha: "I would like to request an audit of my API Client to remove the private upload restriction" (ou a opção de auditoria de compliance equivalente que aparecer).

Pré-requisitos que o Google costuma pedir:
- Uma página pública de Política de Privacidade e de Termos para o "API client". Pode ser uma página simples no seu site (ex.: developmentrocha.com/erased-page/privacy).
- Número do projeto do Google Cloud (Console → página inicial do projeto).
- Vídeo curto ou screenshots mostrando o fluxo (o workflow do GitHub rodando + o vídeo agendado no Studio).

## Respostas sugeridas (em inglês)

**Organization / developer name:** Lucas Rocha (individual developer)

**API client name:** The Erased Page publishing pipeline

**Describe your API client:**
An internal, single-user publishing tool for my own YouTube channel "The Erased Page" (@erasedpagehistory).
It runs on a schedule in GitHub Actions under my account. It produces an original documentary-style history
video (researched script, fact-check, narration, motion graphics I own) and uploads it to my own channel as a
scheduled private video using videos.insert, then sets the custom thumbnail with thumbnails.set.
No other users, no public sign-up, no access to anyone else's channel or data.

**Which API methods do you use?** videos.insert, thumbnails.set, videos.update (metadata fixes), videos.list (own channel only).

**How many channels?** One, owned by me.

**Expected daily usage:** 1 to 2 uploads per day; well under the default quota.

**Do you store YouTube data?** Only the video IDs and publish times of my own uploads, kept in my private Git repository.

**Does any human review content before publishing?** Videos are uploaded as private with a scheduled publish time,
so I can review and edit or cancel each one in YouTube Studio before it goes public.

**Authorized user data:** OAuth refresh token for my own Google account, stored as an encrypted GitHub Actions secret.
