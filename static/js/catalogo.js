
(function () {
    "use strict";

    function iniciarCatalogo() {
        const grid = document.getElementById("catalogGrid");

        if (!grid || grid.dataset.initialized === "true") {
            return;
        }

        grid.dataset.initialized = "true";

        const cards = Array.from(
            grid.querySelectorAll(".catalog-book-card")
        );

        const search = document.getElementById("catalogSearch");
        const clearSearch = document.getElementById("catalogClearSearch");
        const category = document.getElementById("catalogCategory");
        const sort = document.getElementById("catalogSort");
        const resultTotal = document.getElementById("catalogResultTotal");
        const noResults = document.getElementById("catalogNoResults");
        const activeFilters = document.getElementById("catalogActiveFilters");
        const filterDescription = document.getElementById("catalogFilterDescription");
        const resetFilters = document.getElementById("catalogResetFilters");
        const emptyReset = document.getElementById("catalogEmptyReset");
        const viewButtons = document.querySelectorAll(".catalog-view-button");

        if (
            !search ||
            !category ||
            !sort ||
            !resultTotal
        ) {
            return;
        }

        function normalizar(valor) {
            return String(valor || "")
                .toLocaleLowerCase("pt")
                .normalize("NFD")
                .replace(/[\u0300-\u036f]/g, "")
                .trim();
        }

        /*
         * Construção automática da lista de categorias.
         * O texto original é mantido na apresentação,
         * enquanto o valor normalizado é usado no filtro.
         */
        const categorias = new Map();

        cards.forEach(function (card) {
            const categoriaElement = card.querySelector(".catalog-book-category");

            const nome = categoriaElement
                ? categoriaElement.textContent.trim()
                : "Sem categoria";

            const chave = normalizar(nome);

            if (chave && !categorias.has(chave)) {
                categorias.set(chave, nome);
            }
        });

        Array.from(categorias.entries())
            .sort(function (a, b) {
                return a[1].localeCompare(b[1], "pt");
            })
            .forEach(function ([chave, nome]) {
                const option = document.createElement("option");

                option.value = chave;
                option.textContent = nome;

                category.appendChild(option);
            });

        function atualizarContagem(total) {
            resultTotal.textContent =
                total + (total === 1 ? " livro" : " livros");
        }

        function atualizarFiltrosAtivos(termo, categoriaEscolhida) {
            const existemFiltros = Boolean(termo || categoriaEscolhida);

            if (!activeFilters || !filterDescription) {
                return;
            }

            activeFilters.hidden = !existemFiltros;

            if (!existemFiltros) {
                filterDescription.textContent = "";
                return;
            }

            const descricoes = [];

            if (termo) {
                descricoes.push(
                    'Pesquisa: "' + search.value.trim() + '"'
                );
            }

            if (categoriaEscolhida) {
                const opcao = category.options[category.selectedIndex];

                descricoes.push(
                    "Categoria: " + opcao.textContent
                );
            }

            filterDescription.textContent = descricoes.join(" · ");
        }

        function obterAno(card) {
            const ano = Number.parseInt(card.dataset.year, 10);
            return Number.isNaN(ano) ? 0 : ano;
        }

        function ordenarCards(lista, criterio) {
            return lista.sort(function (a, b) {
                const tituloA = normalizar(a.dataset.title);
                const tituloB = normalizar(b.dataset.title);

                const autorA = normalizar(a.dataset.author);
                const autorB = normalizar(b.dataset.author);

                const anoA = obterAno(a);
                const anoB = obterAno(b);

                switch (criterio) {
                    case "title-desc":
                        return tituloB.localeCompare(tituloA, "pt");

                    case "author":
                        return autorA.localeCompare(autorB, "pt");

                    case "year-desc":
                        return (
                            anoB - anoA ||
                            tituloA.localeCompare(tituloB, "pt")
                        );

                    case "year-asc":
                        return (
                            anoA - anoB ||
                            tituloA.localeCompare(tituloB, "pt")
                        );

                    default:
                        return tituloA.localeCompare(tituloB, "pt");
                }
            });
        }

        function atualizar() {
            const termo = normalizar(search.value);
            const categoriaEscolhida = category.value;
            const criterio = sort.value;

            const filtrados = cards.filter(function (card) {
                const textoPesquisa = normalizar([
                    card.dataset.title,
                    card.dataset.author,
                    card.dataset.category,
                    card.dataset.isbn
                ].join(" "));

                const correspondePesquisa =
                    !termo || textoPesquisa.includes(termo);

                const correspondeCategoria =
                    !categoriaEscolhida ||
                    normalizar(card.dataset.category) === categoriaEscolhida;

                return correspondePesquisa && correspondeCategoria;
            });

            ordenarCards(filtrados, criterio);

            const conjuntoVisivel = new Set(filtrados);

            cards.forEach(function (card) {
                card.hidden = !conjuntoVisivel.has(card);
            });

            /*
             * Reorganiza os elementos no DOM segundo
             * o critério de ordenação seleccionado.
             */
            filtrados.forEach(function (card) {
                grid.appendChild(card);
            });

            atualizarContagem(filtrados.length);

            if (noResults) {
                noResults.hidden = filtrados.length !== 0;
            }

            atualizarFiltrosAtivos(termo, categoriaEscolhida);

            if (clearSearch) {
                clearSearch.hidden = !search.value;
            }
        }

        function limparFiltros() {
            search.value = "";
            category.value = "";
            sort.value = "title";

            atualizar();
            search.focus();
        }

        /*
         * Pesquisa instantânea.
         */
        search.addEventListener("input", atualizar);

        /*
         * Filtragem por categoria.
         */
        category.addEventListener("change", atualizar);

        /*
         * Ordenação dos resultados.
         */
        sort.addEventListener("change", atualizar);

        /*
         * Limpar apenas o campo de pesquisa.
         */
        if (clearSearch) {
            clearSearch.addEventListener("click", function () {
                search.value = "";
                atualizar();
                search.focus();
            });
        }

        /*
         * Remover todos os filtros.
         */
        if (resetFilters) {
            resetFilters.addEventListener("click", limparFiltros);
        }

        if (emptyReset) {
            emptyReset.addEventListener("click", limparFiltros);
        }

        /*
         * Alternar entre grelha e lista.
         */
        viewButtons.forEach(function (button) {
            button.addEventListener("click", function () {
                const visualizarLista = button.dataset.view === "list";

                grid.classList.toggle(
                    "catalog-list-view",
                    visualizarLista
                );

                viewButtons.forEach(function (item) {
                    const ativo = item === button;

                    item.classList.toggle("active", ativo);
                    item.setAttribute("aria-pressed", String(ativo));
                });
            });
        });

        /*
         * Estado inicial do catálogo.
         */
        atualizar();
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciarCatalogo,
            { once: true }
        );
    } else {
        iniciarCatalogo();
    }
})();
