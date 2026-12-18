# Entre Bugs e Soluções

Blog em **Django 5.2** sobre programação, bugs reais e soluções práticas, publicado em [entrebugsesolucoes.com.br](https://entrebugsesolucoes.com.br). Ele é monetizado com Google AdSense e links de afiliado.

Stack: Python 3.12, PostgreSQL 16, Redis 7, Cloudinary (imagens), WhiteNoise (estáticos), Gunicorn, Docker.

---

## Desenvolvimento local

### Com Docker (recomendado)

```bash
docker volume create entre_bugs_e_solucoes_postgres_data
docker volume create entre_bugs_e_solucoes_static_volume

docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```

Acesse http://127.0.0.1:8000.

### Sem Docker

Você precisa de um PostgreSQL rodando localmente.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

export POSTGRES_DB=blog POSTGRES_USER=... POSTGRES_PASSWORD=... POSTGRES_HOST=localhost

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver        # usa config.settings.dev
```

Em desenvolvimento, **AdSense, Analytics e IndexNow ficam desligados**. Impressões e cliques próprios contam como tráfego inválido no AdSense.

---

## Testes

```bash
python manage.py test --settings=config.settings.test
```

As settings de teste usam SQLite em memória e não fazem chamadas de rede. O GitHub Actions roda a mesma suíte a cada push na `main` e a cada pull request (`.github/workflows/tests.yml`).

---

## Deploy (VPS)

O deploy roda na VPS com `docker compose`. O container `web` escuta em `127.0.0.1:8000`, atrás do proxy reverso da VPS.

```bash
git pull
docker compose up -d --build
docker compose logs -f web
```

Ao subir, o `entrypoint.sh` faz o seguinte, em ordem:

1. espera o Postgres responder;
2. roda `collectstatic`;
3. roda `migrate`;
4. roda `create_admin`;
5. inicia o Gunicorn.

A imagem define `DJANGO_SETTINGS_MODULE=config.settings.prod`.

### Variáveis de ambiente (`.env` na VPS)

Obrigatórias em produção:

| Variável | Exemplo |
|---|---|
| `DJANGO_SECRET_KEY` | chave longa e aleatória |
| `DJANGO_ALLOWED_HOSTS` | `entrebugsesolucoes.com.br,www.entrebugsesolucoes.com.br` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://entrebugsesolucoes.com.br` |
| `DATABASE_URL` | `postgres://usuario:senha@db:5432/blog` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | usadas pelo container `db` |
| `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` | credenciais do Cloudinary |

Opcionais:

| Variável | Para que serve |
|---|---|
| `REDIS_URL` | cache em Redis (ex.: `redis://redis:6379/0`). Sem ela, o cache fica em memória |
| `ADSENSE_CLIENT_ID` | padrão `ca-pub-5960956644380983` |
| `GA_MEASUREMENT_ID` | padrão `G-Z2V7ET28GR` |
| `ADSENSE_SLOT_POST_CONTENT` | ID do bloco de anúncio no fim do artigo |
| `ADSENSE_SLOT_POST_SIDEBAR` | ID do bloco na lateral do artigo (desktop) |
| `ADSENSE_SLOT_POST_LIST` | ID do bloco nas listagens |
| `INDEXNOW_ENABLED` | `false` desliga o aviso ao IndexNow |
| `GUNICORN_WORKERS` | padrão 3 |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` | criam o admin no primeiro deploy |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | SMTP para alertas (ex.: Brevo, `smtp-relay.brevo.com`, porta 587) |
| `SERVER_EMAIL` | remetente dos alertas (precisa estar validado no provedor) |
| `DJANGO_ADMINS` | e-mails que recebem alertas de erro 500 e de bloqueio no login do admin, separados por vírgula. Os alertas só ligam com `EMAIL_HOST` e `DJANGO_ADMINS` juntos |

---

## Monetização

### Google AdSense

- Os **anúncios automáticos** são ativados no painel do AdSense e só dependem do script carregado no `base.html`.
- Os **blocos manuais** são criados no painel (Anúncios → Por bloco de anúncios). Para ativar um bloco, copie o `data-ad-slot` para a variável `ADSENSE_SLOT_*` correspondente. Bloco sem ID não aparece.
- O `/ads.txt` é gerado a partir de `ADSENSE_CLIENT_ID`.
- O consentimento usa o Consent Mode v2: tudo começa negado até o visitante aceitar no banner. Para visitantes do Espaço Econômico Europeu, Reino Unido e Suíça, o Google exige um CMP certificado. Ative em AdSense → Privacidade e mensagens → Mensagens do GDPR.

### Links de afiliado

- **No texto do artigo:** use Inserir link → Rel → "Afiliado (sponsored nofollow)".
- **Em CTAs:** marque "Link de afiliado" no cadastro do CTA.
- **Em ebooks de terceiros:** marque "Link de compra é de afiliado".
- **No post:** marque "Contém links de afiliado" para exibir o aviso de transparência no topo do artigo.
- Os cliques em links `rel="sponsored"` chegam ao GA4 como evento `affiliate_click`, e os downloads de ebook como `ebook_download`. No GA4, marque `affiliate_click` como evento-chave.

---

## Estrutura

```
config/            settings (base, dev, prod, test), urls, upload do TinyMCE
blog/              posts, categorias, FAQ, CTAs, SEO, sitemap
pages/             páginas institucionais e redirecionamentos de /en/ e /es/
ebooks/            catálogo de ebooks
newsletter/        model de inscritos (o formulário do site usa a Brevo)
templates/         base, includes globais, páginas legais
static/            CSS em camadas (tokens → base → layout → components) e JS
```
