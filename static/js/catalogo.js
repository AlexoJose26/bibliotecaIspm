
(function () {
    "use strict";

    const Catalogo = {
        inicializado: false,

        normalizar(valor) {
            return String(valor || "")
                .toLocaleLowerCase("pt-PT")
                .normalize("NFD")
                .replace(/[\u0300-\u036f]/g, "")
                .replace(/\s+/g, " ")
                .trim();
        },

        iniciar() {
            if (this.inicializado) {
                return;
            }

            this.inicializado = true;

            this.iniciarPesquisa();
            this.iniciarFiltros();
            this.iniciarVisualizacao();
            this.iniciarLimpezaPesquisa();
            this.iniciarFormularios();
            this.iniciarDetalhes();
            this.iniciarConfirmacoes();
        },

        iniciarPesquisa() {
            const search = document.getElementById("catalogSearch");
            const grid = document.getElementById("catalogGrid");

            if (!search || !grid) {
                return;
            }

            const cards = Array.from(
                grid.querySelectorAll(".catalog-book-card")
            );

            const category = document.getElementById("catalogCategory");
            const sort = document.getElementById("catalogSort");
            const resultTotal = document.getElementById("catalogResultTotal");
            const noResults = document.getElementById("catalogNoResults");
            const activeFilters = document.getElementById("catalogActiveFilters");
            const filterDescription = document.getElementById("catalogFilterDescription");
            const clearSearch = document.getElementById("catalogClearSearch");

            /*
             * Não executar filtros locais se a página estiver
             * a utilizar exclusivamente a pesquisa do servidor.
             */
            if (!cards.length) {
                return;
            }

            /*
             * Evita inicializações duplicadas.
             */
            if (grid.dataset.searchInitialized === "true") {
                return;
            }

            grid.dataset.searchInitialized = "true";

            /*
             * Guarda a ordem original dos cartões.
             */
            const ordemOriginal = new Map(
                cards.map((card, index) => [card, index])
            );

            /*
             * Preenche categorias automaticamente apenas
             * quando o select ainda não possui opções.
             */
            if (category && category.options.length <= 1) {
                const categorias = new Map();

                cards.forEach((card) => {
                    const elemento = card.querySelector(
                        ".catalog-book-category"
                    );

                    const nome = elemento
                        ? elemento.textContent.trim()
                        : "";

                    const chave = this.normalizar(nome);

                    if (chave && !categorias.has(chave)) {
                        categorias.set(chave, nome);
                    }
                });

                Array.from(categorias.entries())
                    .sort((a, b) =>
                        a[1].localeCompare(b[1], "pt-PT")
                    )
                    .forEach(([chave, nome]) => {
                        const option = document.createElement("option");

                        option.value = chave;
                        option.textContent = nome;

                        category.appendChild(option);
                    });
            }

            const obterAno = (card) => {
                const ano = Number.parseInt(card.dataset.year, 10);

                return Number.isNaN(ano) ? 0 : ano;
            };

            const obterTextoPesquisa = (card) => {
                return this.normalizar([
                    card.dataset.title,
                    card.dataset.author,
                    card.dataset.category,
                    card.dataset.isbn,
                    card.dataset.publisher,
                    card.dataset.course,
                    card.textContent
                ].join(" "));
            };

            const atualizarContagem = (total) => {
                if (!resultTotal) {
                    return;
                }

                resultTotal.textContent =
                    `${total} ${total === 1 ? "livro" : "livros"}`;
            };

            const atualizarFiltrosAtivos = (termo, categoria) => {
                if (!activeFilters || !filterDescription) {
                    return;
                }

                const existemFiltros = Boolean(termo || categoria);

                activeFilters.hidden = !existemFiltros;

                if (!existemFiltros) {
                    filterDescription.textContent = "";
                    return;
                }

                const descricoes = [];

                if (termo) {
                    descricoes.push(
                        `Pesquisa: "${search.value.trim()}"`
                    );
                }

                if (categoria && category) {
                    const opcao = category.options[
                        category.selectedIndex
                    ];

                    descricoes.push(
                        `Categoria: ${opcao ? opcao.textContent : categoria}`
                    );
                }

                filterDescription.textContent = descricoes.join(" · ");
            };

            const ordenarCards = (lista, criterio) => {
                return lista.sort((a, b) => {
                    const tituloA = this.normalizar(a.dataset.title);
                    const tituloB = this.normalizar(b.dataset.title);

                    const autorA = this.normalizar(a.dataset.author);
                    const autorB = this.normalizar(b.dataset.author);

                    switch (criterio) {
                        case "title-desc":
                            return tituloB.localeCompare(tituloA, "pt-PT");

                        case "author":
                            return autorA.localeCompare(autorB, "pt-PT");

                        case "year-desc":
                            return (
                                obterAno(b) - obterAno(a) ||
                                tituloA.localeCompare(tituloB, "pt-PT")
                            );

                        case "year-asc":
                            return (
                                obterAno(a) - obterAno(b) ||
                                tituloA.localeCompare(tituloB, "pt-PT")
                            );

                        case "original":
                            return ordemOriginal.get(a) - ordemOriginal.get(b);

                        default:
                            return tituloA.localeCompare(tituloB, "pt-PT");
                    }
                });
            };

            const atualizar = () => {
                const termo = this.normalizar(search.value);
                const categoriaEscolhida = category
                    ? this.normalizar(category.value)
                    : "";

                const criterio = sort ? sort.value : "title";

                const filtrados = cards.filter((card) => {
                    const texto = obterTextoPesquisa(card);

                    const correspondePesquisa =
                        !termo || texto.includes(termo);

                    const categoriaCard = this.normalizar(
                        card.dataset.category ||
                        card.querySelector(".catalog-book-category")?.textContent
                    );

                    const correspondeCategoria =
                        !categoriaEscolhida ||
                        categoriaCard === categoriaEscolhida;

                    return correspondePesquisa && correspondeCategoria;
                });

                ordenarCards(filtrados, criterio);

                const visiveis = new Set(filtrados);

                cards.forEach((card) => {
                    card.hidden = !visiveis.has(card);
                });

                filtrados.forEach((card) => {
                    grid.appendChild(card);
                });

                atualizarContagem(filtrados.length);

                if (noResults) {
                    noResults.hidden = filtrados.length !== 0;
                }

                atualizarFiltrosAtivos(
                    termo,
                    categoriaEscolhida
                );

                if (clearSearch) {
                    clearSearch.hidden = !search.value.trim();
                }
            };

            const limparFiltros = () => {
                search.value = "";

                if (category) {
                    category.value = "";
                }

                if (sort) {
                    sort.value = "title";
                }

                atualizar();
                search.focus();
            };

            search.addEventListener("input", atualizar);

            if (category) {
                category.addEventListener("change", atualizar);
            }

            if (sort) {
                sort.addEventListener("change", atualizar);
            }

            if (clearSearch) {
                clearSearch.addEventListener("click", () => {
                    search.value = "";
                    atualizar();
                    search.focus();
                });
            }

            [
                document.getElementById("catalogResetFilters"),
                document.getElementById("catalogEmptyReset")
            ].forEach((button) => {
                if (button) {
                    button.addEventListener("click", limparFiltros);
                }
            });

            atualizar();
        },

        iniciarFiltros() {
            /*
             * Os filtros GET do Django são enviados normalmente
             * para o servidor. Não são substituídos por filtros locais.
             */
            document.querySelectorAll(
                "[data-catalog-filter-form]"
            ).forEach((form) => {
                if (form.dataset.initialized === "true") {
                    return;
                }

                form.dataset.initialized = "true";

                form.addEventListener("keydown", (event) => {
                    if (
                        event.key === "Enter" &&
                        event.target.matches("input")
                    ) {
                        form.requestSubmit();
                    }
                });
            });
        },

        iniciarVisualizacao() {
            const grid = document.getElementById("catalogGrid");

            if (!grid) {
                return;
            }

            const botoes = document.querySelectorAll(
                ".catalog-view-button"
            );

            botoes.forEach((button) => {
                if (button.dataset.initialized === "true") {
                    return;
                }

                button.dataset.initialized = "true";

                button.addEventListener("click", () => {
                    const modo = button.dataset.view;

                    if (!modo) {
                        return;
                    }

                    const lista = modo === "list";

                    grid.classList.toggle(
                        "catalog-list-view",
                        lista
                    );

                    botoes.forEach((item) => {
                        const ativo = item === button;

                        item.classList.toggle("active", ativo);
                        item.setAttribute(
                            "aria-pressed",
                            String(ativo)
                        );
                    });
                });
            });
        },

        iniciarLimpezaPesquisa() {
            document.querySelectorAll(
                "[data-catalog-clear]"
            ).forEach((button) => {
                if (button.dataset.initialized === "true") {
                    return;
                }

                button.dataset.initialized = "true";

                button.addEventListener("click", () => {
                    const targetId = button.dataset.catalogClear;
                    const campo = document.getElementById(targetId);

                    if (!campo) {
                        return;
                    }

                    campo.value = "";
                    campo.focus();

                    campo.dispatchEvent(
                        new Event("input", { bubbles: true })
                    );
                });
            });
        },

        iniciarFormularios() {
            document.querySelectorAll(
                ".catalog-form-card form, .catalog-service-form"
            ).forEach((form) => {
                if (form.dataset.initialized === "true") {
                    return;
                }

                form.dataset.initialized = "true";

                form.addEventListener("submit", () => {
                    const submitButtons = form.querySelectorAll(
                        'button[type="submit"], input[type="submit"]'
                    );

                    submitButtons.forEach((button) => {
                        if (button.dataset.noLoading === "true") {
                            return;
                        }

                        button.disabled = true;

                        if (button.tagName === "BUTTON") {
                            button.dataset.originalText =
                                button.innerHTML;

                            button.innerHTML =
                                '<span class="spinner-border spinner-border-sm" aria-hidden="true"></span> A processar...';
                        }
                    });
                });
            });
        },

        iniciarDetalhes() {
            /*
             * Permite expandir e recolher blocos informativos
             * sem depender de código inline nos templates.
             */
            document.querySelectorAll(
                "[data-catalog-toggle]"
            ).forEach((button) => {
                if (button.dataset.initialized === "true") {
                    return;
                }

                button.dataset.initialized = "true";

                button.addEventListener("click", () => {
                    const targetId = button.dataset.catalogToggle;
                    const target = document.getElementById(targetId);

                    if (!target) {
                        return;
                    }

                    const vaiAbrir = target.hidden;

                    target.hidden = !vaiAbrir;

                    button.setAttribute(
                        "aria-expanded",
                        String(vaiAbrir)
                    );
                });
            });
        },

        iniciarConfirmacoes() {
            document.querySelectorAll(
                "[data-confirm]"
            ).forEach((elemento) => {
                if (elemento.dataset.initialized === "true") {
                    return;
                }

                elemento.dataset.initialized = "true";

                elemento.addEventListener("click", (event) => {
                    const mensagem =
                        elemento.dataset.confirm ||
                        "Tem a certeza de que pretende continuar?";

                    if (!window.confirm(mensagem)) {
                        event.preventDefault();
                    }
                });
            });
        }
    };

    function iniciar() {
        Catalogo.iniciar();
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciar,
            { once: true }
        );
    } else {
        iniciar();
    }
})();
