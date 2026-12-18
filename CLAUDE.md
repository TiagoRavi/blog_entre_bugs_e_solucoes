# CLAUDE.md

Blog "Entre Bugs e Soluções" (entrebugsesolucoes.com.br). Django 5.2, Python 3.12, PostgreSQL, Redis, Cloudinary, WhiteNoise. O projeto é desenvolvido localmente e o deploy roda numa VPS com Docker Compose. A monetização é por Google AdSense e links de afiliado. Código, comentários, `verbose_name` e mensagens ficam em português.

## Estrutura

- `config/`: settings em `settings/base.py`, `dev.py`, `prod.py` e `test.py`. O `urls.py` raiz cuida de sitemap, robots, ads.txt, IndexNow, `/health/` e upload do TinyMCE.
- `blog/`: o núcleo. Models `Post`, `Category`, `FAQ`, `CTA` e `PostRedirect` (301 de `/posts/<slug-antigo>/` para outro artigo, usado ao juntar artigos). `PostTranslation` é legado: as traduções foram removidas e o model só existe para redirecionar os endereços antigos. Também tem os sitemaps do site inteiro, os context processors (`seo`, `monetization`, menu), os signals de cache e IndexNow, a tag `{% adsense_slot %}` (`templatetags/monetization.py`) e o comando `create_admin`.
- `pages/`: páginas institucionais e legais (sem models), redirecionamentos 301 dos antigos `/en/` e `/es/` (`pages/legacy.py`) e handlers 404/500.
- `ebooks/`: catálogo de ebooks gratuitos (Google Drive) e pagos (próprios ou de afiliado).
- `parceiros/`: banners de afiliado (imagem + link). "Topo / carrossel" vira a vitrine (até 5 ofertas, `static/js/vitrine.js`, imagens 4:1 e 8:5 no celular) no topo dos artigos, abaixo da hero na home e no topo do blog e das categorias. "Meio do conteúdo" e "Barra lateral" mostram um banner cada, só nos artigos. A escolha fica em `parceiros/selectors.py`: fixado no post, depois categoria, depois geral; maior prioridade primeiro e empates sorteados. Home e blog usam só os gerais.
- `newsletter/`: model `Subscriber` e um endpoint de inscrição. O formulário do site envia direto para a Brevo e não usa esse endpoint.
- `roadmap/`: Markdown de planejamento. Não é app.

## Convenções

- **Acesso a dados via selectors** (`<app>/selectors.py`). As views só tratam HTTP.
- **Post publicado** = `status="published"` e `published_at <= now`. Use `Post.objects.published()` ou os selectors. Uma data futura agenda o post.
- `Post.save()` gera slug e resumo, sincroniza `published_at` e normaliza o ID do YouTube. Não duplique essa lógica.
- `Post.get_absolute_url()` retorna a URL do artigo (`/posts/<slug>/`).
- **Idioma:** o site é só em português (`LANGUAGES` tem só `pt-br`, sem `LocaleMiddleware` nem `i18n_patterns`). As versões em inglês e espanhol foram removidas em 12/2026. Qualquer `/en/...` ou `/es/...` passa por `pages/legacy.py`: 301 para a página equivalente em português, ou 404. Não recrie traduções nem `hreflang`. As tags `{% translate %}` que sobraram nos templates são inofensivas.
- **Cache:** as views públicas usam `cache_page`. Os signals limpam o cache inteiro quando um Post, uma categoria ou um ebook muda.
- **Nunca coloque `{% csrf_token %}` em template público** (cabeçalho, sidebar, listagens, post). O token faz a resposta variar por cookie, o que anula o cache, e vaza para terceiros quando o form aponta para fora (ex.: Brevo). O teste `CacheablePagesTest` garante isso.
- **Nunca leia cookies no template** (ex.: `request.COOKIES`) em página cacheada. A versão cacheada vale para todos os visitantes. O vídeo do YouTube é inserido por JavaScript (`static/js/cookies.js`).
- **Monetização:**
  - Os IDs de AdSense e GA vêm do settings (`ADSENSE_CLIENT_ID`, `GA_MEASUREMENT_ID`, `ADSENSE_SLOTS`). Em dev e test eles ficam vazios e nenhum script de anúncio carrega. Nunca escreva IDs direto no template.
  - Blocos de anúncio entram com `{% load monetization %}{% adsense_slot "nome" %}`. Bloco novo precisa de uma chave nova em `ADSENSE_SLOTS` e de CSS com `min-height` (para evitar CLS).
  - Todo link de afiliado leva `rel="sponsored nofollow"`. Os CTAs usam `CTA.link_rel`, e os ebooks usam `purchase_is_affiliate`.
  - O conteúdo do post é exibido pelo filtro `prepare_content` (`blog/utils/content.py`), que troca `<h1>` por `<h2>` e põe `rel="sponsored nofollow"` nos links que batem com `AFFILIATE_LINK_PATTERNS` (settings). Rede de afiliado nova precisa de um padrão novo ali.
  - O aviso de transparência aparece se `has_affiliate_links=True`, se o conteúdo tiver link de afiliado detectado ou se houver um CTA de afiliado ativo.
  - Banners de afiliado: classes CSS `recomendacao*` e imagens em `parceiros/`. Nunca use "ad", "banner" ou "sponsor" em classes ou caminhos de imagem, porque bloqueadores de anúncio escondem esses nomes. Banner exibido também liga o aviso de transparência.
  - `www.` redireciona com 301 para o domínio de `SITE_URL` (`config/middleware.py`).
  - `static/js/tracking.js` envia `affiliate_click` (qualquer `a[rel~=sponsored]`) e `ebook_download` ao GA4.
- **Segurança:**
  - O conteúdo dos posts e as respostas do FAQ passam por `sanitize_html` (`nh3`, em `blog/utils/content.py`), dentro de `prepare_content` e do filtro `safe_html`. Nunca exiba HTML do banco com `|safe` ou `mark_safe` sem passar por ele. Tag ou atributo novo do editor precisa entrar em `ALLOWED_TAGS`/`ALLOWED_ATTRIBUTES`.
  - O login (admin) é protegido pelo `django-axes`: 5 erros por usuário + IP bloqueiam por 30 min. O IP real vem do último item do `X-Forwarded-For` (`config/security.py`). Nos testes o axes fica desligado (`AXES_ENABLED = False`); os testes de bloqueio ligam com `override_settings`.
  - `SecurityHeadersMiddleware` (`config/middleware.py`) envia CSP e `Permissions-Policy`. A CSP não restringe scripts (AdSense/GA); formulário que envia para outro domínio precisa entrar em `form-action`.
  - Alertas por e-mail (erro 500 e bloqueio do axes) ligam só com `EMAIL_HOST` e `DJANGO_ADMINS` no `.env` (veja o README).
  - O container roda como o usuário `app`: o `entrypoint.sh` começa como root só para ajustar o dono de `/app/staticfiles` e troca de usuário com `setpriv`.
- **SEO:**
  - Todo objeto com URL pública entra no sitemap (`blog/sitemaps.py`).
  - Para juntar dois artigos, cadastre um `PostRedirect` (admin: "Redirecionamentos de artigos") do slug que sai para o artigo que fica. Ele vale antes do artigo antigo (mesmo publicado), tira o slug antigo do sitemap, limpa o cache e avisa o IndexNow. O destino precisa estar publicado. Trocar o slug de um post publicado cria o `PostRedirect` sozinho (`blog/signals.py`). Categorias renomeadas vão em `CategoryPostListView.RENAMED`.
  - **Sem conteúdo duplicado:** ao salvar um post, o admin avisa se já existe outro com título parecido (`blog/utils/similarity.py`, `get_similar_posts`). Antes de criar um post, procure um existente com a mesma intenção de busca e prefira melhorá-lo. Categoria sem post publicado fica fora do sitemap.
  - O post tem JSON-LD (`BlogPosting` + `FAQPage`) gerado em `build_structured_data` (`blog/views.py`).
  - Páginas de busca recebem `noindex` pelo bloco `meta_robots`.
- Só existe um `<main>` por página, e ele fica no `base.html`. Templates filhos usam `<div>`/`<article>`.
- Estilo: blocos separados por comentários `# ====...` e docstrings em português. `black`/`isort` (linha 88) estão configurados, mas boa parte do código ainda não está formatada. Formate só os arquivos que você alterar, para não gerar diffs enormes.
- **CSS:** cada arquivo entra com seu próprio `<link>` no `base.html` (sem `@import`, que atrasa a renderização). A ordem é `tokens.css` → `base.css` → `layout.css` → `components.css` → `blog.css` → `pages.css`. Arquivo novo precisa de um `<link>` ali. Use as variáveis de `tokens.css`.

## Settings e variáveis de ambiente

- `manage.py` usa `config.settings.dev` por padrão. `wsgi.py` e a imagem Docker usam `config.settings.prod`.
- `dev.py` usa PostgreSQL (`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` com padrão `db`, `POSTGRES_PORT`) e não carrega o `.env`.
- `prod.py` carrega o `.env` e exige `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` e `DATABASE_URL`. A lista completa de opcionais está no README.
- Em produção, `staticfiles_storage.url()` exige o manifest do `collectstatic`. Nunca chame essa função na importação de um módulo (ex.: em `urls.py`).
- Nunca leia nem copie o `.env` ou o `.env.example`.

## Comandos

```bash
# Testes (SQLite em memória, sem rede)
python manage.py test --settings=config.settings.test
python manage.py test blog.tests.test_monetization --settings=config.settings.test

# Migrações
python manage.py makemigrations --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test

# Dev local (precisa de Postgres)
python manage.py runserver

# Docker
docker volume create entre_bugs_e_solucoes_postgres_data
docker volume create entre_bugs_e_solucoes_static_volume
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```

## Deploy

- VPS: `git pull && docker compose up -d --build`. O `entrypoint.sh` espera o banco, roda `collectstatic`, depois `migrate`, `create_admin` e `clear_cache` (para o HTML antigo não ficar 15 min no cache), e por fim inicia o Gunicorn. O container `web` escuta em `127.0.0.1:8000`, atrás do proxy reverso.
- O CI (`.github/workflows/tests.yml`) roda check, migrações e testes a cada push na `main` e em PRs.
- Salvar um post publicado avisa o IndexNow em segundo plano, depois do commit. Isso fica desligado em dev e test (`INDEXNOW_ENABLED`).
