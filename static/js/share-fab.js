document.addEventListener("DOMContentLoaded", () => {
  const fab = document.querySelector(".share-fab");
  if (!fab) return;

  const toggle = fab.querySelector(".share-fab__toggle");
  const menu = fab.querySelector(".share-fab__menu");
  const items = fab.querySelectorAll(".share-fab__item");

  const closeFab = () => {
    fab.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
  };

  const openFab = () => {
    fab.classList.add("is-open");
    toggle.setAttribute("aria-expanded", "true");
    items[0]?.focus();
  };

  // Toggle via clique
  toggle.addEventListener("click", (e) => {
    e.stopPropagation();

    const isOpen = fab.classList.contains("is-open");
    isOpen ? closeFab() : openFab();
  });

  // Fecha ao clicar fora
  document.addEventListener("click", (e) => {
    if (!fab.contains(e.target)) {
      closeFab();
    }
  });

  // Fecha com ESC
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeFab();
      toggle.focus();
    }
  });

  // Some ao rolar para baixo (lendo) e volta ao rolar para cima
  // ou perto do fim da página. Aberto, nunca some.
  let lastY = window.scrollY;
  let ticking = false;

  const updateTuck = () => {
    const y = window.scrollY;
    const nearEnd = window.innerHeight + y >= document.documentElement.scrollHeight - 200;
    const goingDown = y > lastY + 4;
    const goingUp = y < lastY - 4;

    if (fab.classList.contains("is-open") || nearEnd || y < 200 || goingUp) {
      fab.classList.remove("is-tucked");
    } else if (goingDown) {
      fab.classList.add("is-tucked");
    }

    lastY = y;
    ticking = false;
  };

  window.addEventListener(
    "scroll",
    () => {
      if (!ticking) {
        window.requestAnimationFrame(updateTuck);
        ticking = true;
      }
    },
    { passive: true }
  );

  // Controle de navegação por teclado
  fab.addEventListener("keydown", (e) => {
    if (!fab.classList.contains("is-open")) return;

    const currentIndex = Array.from(items).indexOf(document.activeElement);

    if (e.key === "ArrowDown") {
      e.preventDefault();
      items[(currentIndex + 1) % items.length]?.focus();
    }

    if (e.key === "ArrowUp") {
      e.preventDefault();
      items[(currentIndex - 1 + items.length) % items.length]?.focus();
    }
  });
});
