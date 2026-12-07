/* =========================================================
   BLOCOS DE CÓDIGO DO ARTIGO

   Envolve cada <pre> do conteúdo numa caixa com uma barra:
   nome da linguagem (da classe language-xxx do TinyMCE) e botão
   "Copiar". Os textos vêm de data-* em .post-content (traduzidos).
   Sem JavaScript, o <pre> continua normal.
   ========================================================= */

(function () {
  const LANGUAGES = {
    python: "Python",
    py: "Python",
    javascript: "JavaScript",
    js: "JavaScript",
    typescript: "TypeScript",
    ts: "TypeScript",
    html: "HTML",
    markup: "HTML",
    css: "CSS",
    json: "JSON",
    sql: "SQL",
    bash: "Terminal",
    shell: "Terminal",
    sh: "Terminal",
    powershell: "PowerShell",
    yaml: "YAML",
    yml: "YAML",
    django: "Django",
    java: "Java",
    c: "C",
    cpp: "C++",
    csharp: "C#",
    php: "PHP",
    go: "Go",
    rust: "Rust",
  };

  function languageOf(pre, labels) {
    const el = pre.querySelector("code") || pre;
    const match = (el.className + " " + pre.className).match(/language-([\w+#-]+)/);

    if (!match) return "";

    const key = match[1].toLowerCase();

    if (key === "text" || key === "plaintext" || key === "txt" || key === "output") {
      return labels.output;
    }

    return LANGUAGES[key] || key.toUpperCase();
  }

  function copy(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }

    // Plano B (http local, navegadores antigos).
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();

    try {
      document.execCommand("copy");
      return Promise.resolve();
    } catch (error) {
      return Promise.reject(error);
    } finally {
      area.remove();
    }
  }

  function enhance(content) {
    const labels = {
      copy: content.dataset.copyLabel || "Copiar",
      copied: content.dataset.copiedLabel || "Copiado!",
      copyAria: content.dataset.copyAria || "Copiar código",
      output: content.dataset.outputLabel || "Saída",
    };

    content.querySelectorAll("pre").forEach(function (pre) {
      if (pre.closest(".code-block")) return;

      const block = document.createElement("div");
      block.className = "code-block";

      const bar = document.createElement("div");
      bar.className = "code-block__bar";

      const lang = document.createElement("span");
      lang.className = "code-block__lang";
      lang.textContent = languageOf(pre, labels);

      const button = document.createElement("button");
      button.type = "button";
      button.className = "code-block__copy";
      button.textContent = labels.copy;
      button.setAttribute("aria-label", labels.copyAria);

      button.addEventListener("click", function () {
        const code = (pre.querySelector("code") || pre).innerText.replace(/\n+$/, "");

        copy(code).then(function () {
          button.textContent = labels.copied;
          button.classList.add("is-copied");

          setTimeout(function () {
            button.textContent = labels.copy;
            button.classList.remove("is-copied");
          }, 2000);
        });
      });

      bar.append(lang, button);
      pre.parentNode.insertBefore(block, pre);
      block.append(bar, pre);
    });
  }

  function init() {
    document.querySelectorAll(".post-content").forEach(enhance);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
