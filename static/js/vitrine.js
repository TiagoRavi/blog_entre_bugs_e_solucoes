/* =========================================================
   VITRINE — carrossel de ofertas de parceiros (app parceiros)

   - Passa sozinho a cada 6 s.
   - Pausa com o mouse em cima, com foco do teclado, fora da tela
     e com a aba em segundo plano.
   - Botão de pausa (acessibilidade: conteúdo que se move sozinho
     precisa poder ser parado).
   - Quem pediu menos animação no sistema começa com ele parado.
   - No celular, dá para arrastar com o dedo (scroll-snap).
   ========================================================= */

(function () {
  const INTERVAL = 6000;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function setup(root) {
    if (root.dataset.vitrineReady) return;
    root.dataset.vitrineReady = "1";

    const track = root.querySelector("[data-vitrine-track]");
    const slides = Array.from(track.children);
    const dots = Array.from(root.querySelectorAll("[data-vitrine-dot]"));
    const pauseButton = root.querySelector("[data-vitrine-pause]");

    if (slides.length < 2) return;

    let index = 0;
    let timer = null;
    let userPaused = reduceMotion;
    let hovering = false;
    let focused = false;
    let onScreen = true;

    function markCurrent() {
      slides.forEach(function (slide, i) {
        const current = i === index;
        slide.setAttribute("aria-hidden", current ? "false" : "true");
        // Ofertas fora da tela não recebem foco pelo Tab.
        slide.querySelectorAll("a").forEach(function (link) {
          if (current) link.removeAttribute("tabindex");
          else link.setAttribute("tabindex", "-1");
        });
      });

      dots.forEach(function (dot, i) {
        if (i === index) dot.setAttribute("aria-current", "true");
        else dot.removeAttribute("aria-current");
      });
    }

    function goTo(i) {
      index = (i + slides.length) % slides.length;
      track.scrollTo({
        left: index * track.clientWidth,
        behavior: reduceMotion ? "auto" : "smooth",
      });
      markCurrent();
    }

    function stop() {
      clearInterval(timer);
      timer = null;
    }

    function update() {
      const shouldRun = !userPaused && !hovering && !focused && onScreen && !document.hidden;

      if (shouldRun && !timer) {
        timer = setInterval(function () {
          goTo(index + 1);
        }, INTERVAL);
      } else if (!shouldRun) {
        stop();
      }
    }

    // Reinicia a contagem depois de uma ação do leitor.
    function restart() {
      stop();
      update();
    }

    function updatePauseButton() {
      if (!pauseButton) return;
      pauseButton.setAttribute("aria-pressed", userPaused ? "true" : "false");
      pauseButton.setAttribute(
        "aria-label",
        userPaused ? root.dataset.labelPlay : root.dataset.labelPause
      );
      root.classList.toggle("is-paused", userPaused);
    }

    root.querySelector("[data-vitrine-prev]")?.addEventListener("click", function () {
      goTo(index - 1);
      restart();
    });

    root.querySelector("[data-vitrine-next]")?.addEventListener("click", function () {
      goTo(index + 1);
      restart();
    });

    dots.forEach(function (dot, i) {
      dot.addEventListener("click", function () {
        goTo(i);
        restart();
      });
    });

    pauseButton?.addEventListener("click", function () {
      userPaused = !userPaused;
      updatePauseButton();
      restart();
    });

    // Arrastar com o dedo: descobre a oferta visível ao fim da rolagem.
    let scrollEnd = null;
    track.addEventListener(
      "scroll",
      function () {
        clearTimeout(scrollEnd);
        scrollEnd = setTimeout(function () {
          const visible = Math.round(track.scrollLeft / track.clientWidth);
          if (visible !== index) {
            index = visible;
            markCurrent();
            restart();
          }
        }, 120);
      },
      { passive: true }
    );

    root.addEventListener("mouseenter", function () { hovering = true; update(); });
    root.addEventListener("mouseleave", function () { hovering = false; update(); });
    root.addEventListener("focusin", function () { focused = true; update(); });
    root.addEventListener("focusout", function (event) {
      if (!root.contains(event.relatedTarget)) {
        focused = false;
        update();
      }
    });
    document.addEventListener("visibilitychange", update);

    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        onScreen = entries[0].isIntersecting;
        update();
      }).observe(root);
    }

    // Mantém a oferta atual alinhada se a largura da tela mudar.
    window.addEventListener("resize", function () {
      track.scrollTo({ left: index * track.clientWidth, behavior: "auto" });
    });

    markCurrent();
    updatePauseButton();
    update();
  }

  function init() {
    document.querySelectorAll("[data-vitrine]").forEach(setup);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
