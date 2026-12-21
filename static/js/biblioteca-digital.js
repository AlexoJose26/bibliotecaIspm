(() => {
  "use strict";


  function initDigitalHeroNavbar(page) {
    const header = document.querySelector("body > .site-header");
    const hero = page.querySelector(".digital-hero");

    if (!header || !hero) {
      return;
    }

    let animationFrame = null;
    let isDestroyed = false;

    function updateNavbarPosition() {
      animationFrame = null;

      if (isDestroyed) {
        return;
      }

      const heroRect = hero.getBoundingClientRect();
      const headerHeight = header.offsetHeight;
      const heroBottomDocument = window.scrollY + heroRect.bottom;

      if (heroRect.bottom > headerHeight) {
        header.style.setProperty("position", "fixed", "important");
        header.style.setProperty("top", "0px", "important");
      } else {
        header.style.setProperty("position", "absolute", "important");
        header.style.setProperty(
          "top",
          `${Math.max(0, heroBottomDocument - headerHeight)}px`,
          "important"
        );
      }

      header.style.setProperty("left", "0", "important");
      header.style.setProperty("right", "0", "important");
      header.style.setProperty("width", "100%", "important");
      header.style.setProperty("z-index", "2000", "important");
    }

    function scheduleUpdate() {
      if (animationFrame !== null || isDestroyed) {
        return;
      }

      animationFrame = window.requestAnimationFrame(updateNavbarPosition);
    }

    window.addEventListener("scroll", scheduleUpdate, { passive: true });
    window.addEventListener("resize", scheduleUpdate, { passive: true });

    if ("ResizeObserver" in window) {
      const observer = new ResizeObserver(scheduleUpdate);
      observer.observe(hero);
      observer.observe(header);
      page.digitalNavbarObserver = observer;
    }

    if (document.fonts?.ready) {
      document.fonts.ready.then(scheduleUpdate);
    }

    page.digitalNavbarCleanup = function () {
      isDestroyed = true;

      window.removeEventListener("scroll", scheduleUpdate);
      window.removeEventListener("resize", scheduleUpdate);

      page.digitalNavbarObserver?.disconnect();

      delete page.digitalNavbarObserver;
      delete page.digitalNavbarCleanup;

      if (animationFrame !== null) {
        window.cancelAnimationFrame(animationFrame);
      }
    };

    updateNavbarPosition();
  }

  function initDigitalLibrary() {
    const page = document.querySelector(".digital-page");

    if (!page || page.dataset.initialized === "true") {
      return;
    }

    page.dataset.initialized = "true";


    const form = page.querySelector("#digitalSearchForm");
    const input = page.querySelector("#digitalSearchInput");
    const searchButton = page.querySelector("#digitalSearchButton");
    const statusBox = page.querySelector("#digitalStatus");
    const resultsBox = page.querySelector("#digitalResults");
    const resultsHeading = page.querySelector("#digitalResultsHeading");
    const resultsCount = page.querySelector("#digitalResultsCount");
    const searchUrl = page.dataset.searchUrl;

    const readerModal = page.querySelector("#digitalReaderModal");
    const readerTitle = page.querySelector("#digitalReaderTitle");
    const readerFrame = page.querySelector("#digitalReaderFrame");
    const readerLoading = page.querySelector("#digitalReaderLoading");
    const readerMessage = page.querySelector("#digitalReaderMessage");
    const readerMessageTitle = page.querySelector("#digitalReaderMessageTitle");
    const readerMessageText = page.querySelector("#digitalReaderMessageText");
    const readerFallbackLink = page.querySelector("#digitalReaderFallbackLink");
    const externalPreview = page.querySelector("#digitalExternalPreview");
    const closeReaderButton = page.querySelector("#digitalCloseReader");
    if (readerModal && readerModal.parentElement !== document.body) document.body.appendChild(readerModal);

    if (
      !form ||
      !input ||
      !searchButton ||
      !statusBox ||
      !resultsBox ||
      !resultsHeading ||
      !resultsCount ||
      !searchUrl ||
      !readerModal ||
      !readerFrame ||
      !readerLoading ||
      !readerMessage ||
      !readerMessageTitle ||
      !readerMessageText ||
      !readerFallbackLink ||
      !externalPreview ||
      !closeReaderButton
    ) {
      console.error("Biblioteca Digital: faltam elementos necessários.");
      page.dataset.initialized = "false";
      page.digitalNavbarCleanup?.();
      return;
    }

    let controller = null;
    let requestId = 0;
    let previousBodyOverflow = "";
    let readerTimer = null;
    let lastFocusedElement = null;

    function createElement(tag, className, text) {
      const element = document.createElement(tag);

      if (className) {
        element.className = className;
      }

      if (text !== undefined) {
        element.textContent = text;
      }

      return element;
    }

    function createIcon(className) {
      const icon = document.createElement("i");
      icon.className = className;
      icon.setAttribute("aria-hidden", "true");

      return icon;
    }

    function safeUrl(value) {
      if (!value || typeof value !== "string") return "";
      try {
        const normalized = value.trim().replace(
          /^http:\/\/(books\.google\.com|play\.google\.com)\//i,
          "https://$1/"
        );
        const url = new URL(normalized);
        if (url.protocol !== "https:") return "";
        return url.href;
      } catch {
        return "";
      }
    }

    function getReadingInformation(book) {
      const access = book.accessInfo || {};
      const volume = book.volumeInfo || {};
      const pdfData = access.pdf || {};

      const bookId = typeof book.id === "string"
        ? book.id.trim()
        : "";

      const pdfUrl = safeUrl(
        book.pdfUrl || pdfData.downloadLink || ""
      );

      const readerUrl = safeUrl(
        book.readerUrl ||
        access.webReaderLink ||
        volume.previewLink ||
        pdfUrl
      );

      let embeddedUrl = "";

      if (bookId) {
        const googleEmbed = new URL(
          "https://books.google.com/books"
        );

        googleEmbed.searchParams.set("id", bookId);
        googleEmbed.searchParams.set("printsec", "frontcover");
        googleEmbed.searchParams.set("output", "embed");

        embeddedUrl = googleEmbed.href;
      } else if (readerUrl) {
        embeddedUrl = readerUrl;
      }

      if (!embeddedUrl) {
        return null;
      }

      const isPdf = Boolean(pdfUrl);

      return {
        bookId,
        embeddedUrl,
        readerUrl,
        pdfUrl,
        externalUrl: readerUrl || pdfUrl || (bookId ? `https://books.google.com/books?id=${encodeURIComponent(bookId)}` : ""),
        label: isPdf
          ? "PDF disponível"
          : "Pré-visualização online",
        icon: isPdf
          ? "bi bi-file-earmark-pdf"
          : "bi bi-book-half"
      };
    }

    function getBookImage(book) {
      const images = book.volumeInfo?.imageLinks || {};

      return safeUrl(
        images.extraLarge ||
        images.large ||
        images.medium ||
        images.thumbnail ||
        images.smallThumbnail ||
        ""
      );
    }

    function createCover(book) {
      const info = book.volumeInfo || {};
      const imageUrl = getBookImage(book);

      if (imageUrl) {
        const image = createElement("img", "digital-book-cover");

        image.src = imageUrl;
        image.alt = "Capa de " + (info.title || "livro");
        image.loading = "lazy";
        image.decoding = "async";

        image.onerror = () => {
          const placeholder = createElement(
            "div",
            "digital-book-cover-placeholder"
          );

          placeholder.appendChild(createIcon("bi bi-book"));
          image.replaceWith(placeholder);
        };

        return image;
      }

      const placeholder = createElement(
        "div",
        "digital-book-cover-placeholder"
      );

      placeholder.appendChild(createIcon("bi bi-book"));

      return placeholder;
    }

    function showStatus(title, message, type = "info") {
      statusBox.replaceChildren();

      const iconBox = createElement("div", "digital-status-icon");

      if (type === "loading") {
        iconBox.appendChild(createElement("span", "digital-spinner"));
      } else {
        const iconClass = type === "error"
          ? "bi bi-exclamation-circle"
          : "bi bi-journal-text";

        iconBox.appendChild(createIcon(iconClass));
      }

      const content = createElement("div", "digital-status-content");

      content.append(
        createElement("strong", "", title),
        createElement("span", "", message)
      );

      statusBox.append(iconBox, content);
      statusBox.classList.toggle("is-error", type === "error");
      statusBox.hidden = false;
    }

    function setSearching(value) {
      searchButton.disabled = value;

      const buttonText = searchButton.querySelector("span");
      const buttonIcon = searchButton.querySelector("i");

      if (buttonText) {
        buttonText.textContent = value
          ? "A pesquisar..."
          : "Pesquisar";
      }

      if (buttonIcon) {
        buttonIcon.className = value
          ? "bi bi-arrow-repeat"
          : "bi bi-search";
      }

      page.querySelectorAll(".digital-course-chip").forEach(button => {
        button.disabled = value;
      });
    }
// Normaliza textos recebidos do Google Books e corrige mojibake conhecido.
    function normalizeBookText(value) {
      const text = String(value ?? "");

      if (!/[ÃÂâ]/.test(text)) {
        return text;
      }

      try {
        return decodeURIComponent(escape(text));
      } catch {
        return text;
      }
    }


    function createBookCard(book) {
      const info = book.volumeInfo || {};
      const reading = getReadingInformation(book);

      if (!reading) {
        return null;
      }

      const card = createElement("article", "digital-book-card");

      card.appendChild(createCover(book));

      const content = createElement("div", "digital-book-info");

      content.appendChild(
        createElement(
          "h3",
          "",
          normalizeBookText(info.title || "T\u00EDtulo n\u00E3o dispon\u00EDvel")
        )
      );

      const authors = Array.isArray(info.authors)
        ? info.authors.map(normalizeBookText).join(", ")
        : "Autor n\u00E3o identificado";

      content.appendChild(
        createElement("p", "digital-book-authors", authors)
      );

      const metadata = [];

      if (info.publishedDate) {
        metadata.push("Publicado em " + info.publishedDate);
      }

      if (info.publisher) {
        metadata.push(normalizeBookText(info.publisher));
      }

      if (metadata.length) {
        content.appendChild(
          createElement(
            "p",
            "digital-book-meta",
            metadata.join(" " + String.fromCharCode(183) + " ")
          )
        );
      }

      if (info.description) {
        const description = normalizeBookText(info.description)
          .replace(/<[^>]*>/g, " ")
          .replace(/\s+/g, " ")
          .trim();

        if (description) {
          content.appendChild(
            createElement(
              "p",
              "digital-book-description",
              description
            )
          );
        }
      }

      const label = createElement("span", "digital-reading-label");

      label.appendChild(createIcon(reading.icon));
      label.appendChild(document.createTextNode(reading.label));

      content.appendChild(label);

      const readButton = createElement(
        "button",
        "digital-read-button"
      );

      readButton.type = "button";
      readButton.appendChild(createIcon("bi bi-book-open"));
      readButton.appendChild(document.createTextNode(" Ler livro"));

      readButton.addEventListener("click", () => {
        openReader(normalizeBookText(info.title || "Leitura digital"), reading);
      });

      content.appendChild(readButton);
      card.appendChild(content);

      return card;
    }

    function showReaderMessage(title, message) {
      readerLoading.hidden = true;
      readerMessageTitle.textContent = title;
      readerMessageText.textContent = message;
      readerMessage.classList.add("is-visible");
    }

    function openReader(title, reading) {
      if (!reading || !reading.embeddedUrl) {
        return;
      }

      clearTimeout(readerTimer);
      lastFocusedElement = document.activeElement;
      readerTitle.textContent = title;

      readerMessage.classList.remove("is-visible");
      readerLoading.hidden = false;

      const externalUrl = reading.externalUrl || "";
      readerFallbackLink.href = externalUrl || "#";
      externalPreview.href = externalUrl || "#";
      externalPreview.hidden = !externalUrl;

      readerFrame.onload = null;
      readerFrame.onerror = null;
      readerFrame.removeAttribute("src");

      previousBodyOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";

      readerModal.classList.add("is-open");
      readerModal.setAttribute("aria-hidden", "false");

      if (window.matchMedia("(max-width: 700px)").matches) {
        showReaderMessage(
          "Leitura disponível no Google Books",
          "Para uma melhor experiência neste dispositivo, consulta esta publicação directamente no Google Books. A possibilidade de ler páginas depende da disponibilidade definida pelo Google e pelo editor."
        );
        closeReaderButton.focus();
        return;
      }

      readerFrame.onload = () => {
        clearTimeout(readerTimer);
        readerLoading.hidden = true;
      };

      readerFrame.onerror = () => {
        clearTimeout(readerTimer);
        showReaderMessage(
          "Pré-visualização indisponível",
          "Não foi possível carregar o visualizador incorporado. Consulta a publicação directamente no Google Books."
        );
      };

      readerFrame.src = reading.embeddedUrl;

      readerTimer = setTimeout(() => {
        if (!readerLoading.hidden) {
          showReaderMessage(
            "O livro está a demorar a carregar",
            "O Google Books não respondeu dentro do tempo esperado. Podes consultar a publicação através da ligação alternativa."
          );
        }
      }, 15000);

      closeReaderButton.focus();
    }

    function closeReader() {
      clearTimeout(readerTimer);

      readerModal.classList.remove("is-open");
      readerModal.setAttribute("aria-hidden", "true");

      readerFrame.onload = null;
      readerFrame.onerror = null;
      readerFrame.removeAttribute("src");

      readerMessage.classList.remove("is-visible");
      readerLoading.hidden = false;

      document.body.style.overflow = previousBodyOverflow;

      if (lastFocusedElement && document.contains(lastFocusedElement)) {
        lastFocusedElement.focus();
      } else {
        input.focus();
      }
    }

    closeReaderButton.addEventListener("click", closeReader);

    readerModal.addEventListener("click", event => {
      if (event.target === readerModal) {
        closeReader();
      }
    });

    document.addEventListener("keydown", event => {
      if (
        event.key === "Escape" &&
        readerModal.classList.contains("is-open")
      ) {
        closeReader();
      }
    });


    async function searchBooks(query, courseId = "") {
      const cleaned = query.trim();

      if (cleaned.length < 2) {
        showStatus(
          "Pesquisa demasiado curta",
          "Introduz pelo menos dois caracteres.",
          "error"
        );

        input.focus();
        return;
      }

      if (cleaned.length > 150) {
        showStatus(
          "Pesquisa demasiado longa",
          "A pesquisa não pode ultrapassar 150 caracteres.",
          "error"
        );

        return;
      }

      if (controller) {
        controller.abort();
      }

      controller = new AbortController();

      const currentRequest = ++requestId;

      setSearching(true);
      resultsBox.replaceChildren();
      resultsHeading.hidden = true;

      showStatus(
        "A pesquisar livros",
        "A procurar publicações disponíveis no Google Books...",
        "loading"
      );

      try {
        const url = new URL(searchUrl, window.location.origin);

        url.searchParams.set("q", cleaned);

        if (courseId) {
          url.searchParams.set("curso", courseId);
        }

        const response = await fetch(url.toString(), {
          method: "GET",
          headers: {
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest"
          },
          credentials: "same-origin",
          signal: controller.signal
        });

        let data;

        try {
          data = await response.json();
        } catch {
          throw new Error(
            "O servidor devolveu uma resposta inválida."
          );
        }

        if (currentRequest !== requestId) {
          return;
        }

        if (!response.ok || !data.success) {
          throw new Error(
            data.error || "Não foi possível efectuar a pesquisa."
          );
        }

        const books = Array.isArray(data.items)
          ? data.items
          : [];

        const readableBooks = books.filter(book => {
          return getReadingInformation(book) !== null;
        });

        if (!readableBooks.length) {
          showStatus(
            "Nenhuma publicação disponível",
            "Não foram encontrados livros com possibilidade de leitura online. Experimenta outro título, autor ou assunto."
          );

          return;
        }

        let displayed = 0;

        readableBooks.forEach(book => {
          const card = createBookCard(book);

          if (card) {
            resultsBox.appendChild(card);
            displayed++;
          }
        });

        if (!displayed) {
          showStatus(
            "Nenhum livro disponível",
            "Não foi possível apresentar publicações nesta pesquisa."
          );

          return;
        }

        statusBox.hidden = true;
        resultsHeading.hidden = false;

        resultsCount.textContent =
          displayed + (displayed === 1 ? " livro" : " livros");

      } catch (error) {
        if (error.name === "AbortError") {
          return;
        }

        if (currentRequest !== requestId) {
          return;
        }

        console.error(
          "Erro na pesquisa da Biblioteca Digital:",
          error
        );

        showStatus(
          "Não foi possível pesquisar",
          error.message || "Verifica a ligação e tenta novamente.",
          "error"
        );

      } finally {
        if (currentRequest === requestId) {
          setSearching(false);
        }
      }
    }


    form.addEventListener("submit", event => {
      event.preventDefault();
      searchBooks(input.value);
    });



    page.querySelectorAll(
      ".digital-course-chip[data-query]"
    ).forEach(button => {
      button.addEventListener("click", () => {
        input.value = button.dataset.query || "";

        const courseId = button.dataset.courseId || "";

        searchBooks(input.value, courseId);

        page.querySelector("#digitalSearchSection")?.scrollIntoView({
          behavior: window.matchMedia(
            "(prefers-reduced-motion: reduce)"
          ).matches
            ? "auto"
            : "smooth",
          block: "start"
        });
      });
    });
  }


  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      initDigitalLibrary
    );
  } else {
    initDigitalLibrary();
  }
})();