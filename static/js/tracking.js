/* =========================================================
   EVENTOS DE MONETIZAÇÃO (Google Analytics 4)

   - affiliate_click: clique em link com rel="sponsored"
     (CTAs de afiliado, links marcados no editor, compra de ebook,
     banners do app parceiros: link_placement=banner_<posição>,
     partner=<nome do banner>)
   - ebook_download: clique em "Baixar" de ebook gratuito
   - cta_click: clique em links com data-cta (ex.: botões da hero)

   Os eventos respeitam o Consent Mode: sem consentimento, o GA4
   só recebe sinais anônimos (sem cookies).
   No GA4, marque "affiliate_click" como evento-chave para ver
   quais artigos geram cliques em afiliados.
   ========================================================= */

document.addEventListener("click", function (event) {
  if (typeof window.gtag !== "function") return;

  const target = event.target;

  if (!(target instanceof Element)) return;

  const link = target.closest("a[href]");

  if (!link) return;

  const rel = (link.getAttribute("rel") || "").toLowerCase().split(/\s+/);

  if (rel.includes("sponsored")) {
    let host = "";

    try {
      host = new URL(link.href).hostname;
    } catch (error) {
      host = "";
    }

    window.gtag("event", "affiliate_click", {
      link_url: link.href,
      link_domain: host,
      link_text: (link.textContent || "").trim().slice(0, 100),
      link_placement: link.dataset.affiliate || "content",
      partner: link.dataset.partner || "",
      page_path: window.location.pathname
    });

    return;
  }

  if (link.hasAttribute("data-cta")) {
    window.gtag("event", "cta_click", {
      cta: link.dataset.cta,
      page_path: window.location.pathname
    });

    return;
  }

  if (link.hasAttribute("data-ebook-download")) {
    window.gtag("event", "ebook_download", {
      ebook: link.dataset.ebookDownload,
      page_path: window.location.pathname
    });
  }
});
