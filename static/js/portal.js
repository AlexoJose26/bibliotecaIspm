
"use strict";

/* ==========================================================
   BIBLIOTECA ISPM Ã¢â‚¬â€ JAVASCRIPT PRINCIPAL
   Funcionalidades gerais do portal
========================================================== */

document.addEventListener("DOMContentLoaded", () => {

    const $ = (selector, context = document) =>
        context.querySelector(selector);

    const $$ = (selector, context = document) =>
        Array.from(context.querySelectorAll(selector));

    const definirTexto = (elemento, texto) => {
        if (elemento) elemento.textContent = texto;
    };

    const definirEstadoBotao = (botao, estado, texto = null) => {
        if (!botao) return;

        botao.disabled = estado;
        botao.setAttribute("aria-busy", String(estado));

        if (texto !== null) {
            if (botao instanceof HTMLInputElement) {
                botao.value = texto;
            } else {
                botao.textContent = texto;
            }
        }
    };


    /* ======================================================
       1. MODAL GLOBAL DE CONFIRMAÃƒâ€¡ÃƒÆ’O
    ====================================================== */

    let modalConfirmacao = null;
    let resolverConfirmacao = null;
    let elementoComFocoAnterior = null;

    function criarModalConfirmacao() {
        if (modalConfirmacao) return modalConfirmacao;

        const modal = document.createElement("div");

        modal.id = "portalConfirmModal";
        modal.className = "portal-confirm-modal";
        modal.setAttribute("aria-hidden", "true");

        modal.innerHTML = `
            <div class="portal-confirm-overlay"></div>

            <section
                class="portal-confirm-dialog"
                role="alertdialog"
                aria-modal="true"
                aria-labelledby="portalConfirmTitle"
                aria-describedby="portalConfirmMessage"
                tabindex="-1">

                <div class="portal-confirm-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none">
                        <path
                            d="M12 8V12"
                            stroke="currentColor"
                            stroke-width="1.8"
                            stroke-linecap="round"/>
                        <path
                            d="M12 16H12.01"
                            stroke="currentColor"
                            stroke-width="2.4"
                            stroke-linecap="round"/>
                        <path
                            d="M10.3 3.8L2.8 17.1C2.1 18.4 3 20 4.5 20H19.5C21 20 21.9 18.4 21.2 17.1L13.7 3.8C12.9 2.4 11.1 2.4 10.3 3.8Z"
                            stroke="currentColor"
                            stroke-width="1.6"
                            stroke-linejoin="round"/>
                    </svg>
                </div>

                <div class="portal-confirm-content">
                    <h2 id="portalConfirmTitle">Confirmar operaÃƒÂ§ÃƒÂ£o</h2>
                    <p id="portalConfirmMessage">
                        Tem a certeza de que pretende continuar?
                    </p>
                </div>

                <div class="portal-confirm-actions">
                    <button type="button"
                            class="portal-confirm-cancel"
                            data-confirm-cancel>
                        Cancelar
                    </button>

                    <button type="button"
                            class="portal-confirm-accept"
                            data-confirm-accept>
                        Confirmar
                    </button>
                </div>
            </section>
        `;

        const estilos = document.createElement("style");

        estilos.id = "portalConfirmStyles";
        estilos.textContent = `
            .portal-confirm-modal {
                position: fixed;
                inset: 0;
                z-index: 100000;
                display: none;
                align-items: center;
                justify-content: center;
                padding: 20px;
            }

            .portal-confirm-modal.is-visible {
                display: flex;
            }

            .portal-confirm-overlay {
                position: absolute;
                inset: 0;
                background: rgba(24, 18, 25, .55);
                backdrop-filter: blur(3px);
                -webkit-backdrop-filter: blur(3px);
            }

            .portal-confirm-dialog {
                position: relative;
                z-index: 1;
                width: 100%;
                max-width: 430px;
                padding: 30px;
                background: var(--surface, #fff);
                color: var(--text-primary, #292329);
                border: 1px solid var(--border, #e8e1e7);
                border-radius: 14px;
                box-shadow: 0 18px 60px rgba(0, 0, 0, .2);
                animation: portalConfirmEntrada .18s ease-out;
                outline: none;
            }

            .portal-confirm-icon {
                display: flex;
                align-items: center;
                justify-content: center;
                width: 48px;
                height: 48px;
                margin-bottom: 18px;
                border-radius: 50%;
                background: rgba(115, 48, 91, .1);
                color: #73305b;
            }

            .portal-confirm-icon svg {
                width: 25px;
                height: 25px;
            }

            .portal-confirm-content h2 {
                margin: 0 0 10px;
                font-size: 19px;
                font-weight: 700;
                line-height: 1.4;
            }

            .portal-confirm-content p {
                margin: 0;
                color: var(--text-secondary, #716871);
                font-size: 14px;
                line-height: 1.65;
                overflow-wrap: anywhere;
            }

            .portal-confirm-actions {
                display: flex;
                justify-content: flex-end;
                flex-wrap: wrap;
                gap: 10px;
                margin-top: 26px;
            }

            .portal-confirm-actions button {
                min-height: 40px;
                padding: 9px 17px;
                border: 1px solid transparent;
                border-radius: 7px;
                font: inherit;
                font-size: 13px;
                font-weight: 600;
                cursor: pointer;
            }

            .portal-confirm-cancel {
                background: transparent;
                color: var(--text-primary, #292329);
                border-color: var(--border, #e8e1e7) !important;
            }

            .portal-confirm-cancel:hover {
                background: var(--surface-hover, #f5f1f4);
            }

            .portal-confirm-accept {
                background: #73305b;
                color: #fff;
            }

            .portal-confirm-accept:hover {
                background: #5d2448;
            }

            .portal-confirm-modal.is-danger .portal-confirm-icon {
                background: rgba(180, 50, 50, .1);
                color: #b43232;
            }

            .portal-confirm-modal.is-danger .portal-confirm-accept {
                background: #b43232;
            }

            .portal-confirm-actions button:focus-visible {
                outline: 3px solid rgba(115, 48, 91, .25);
                outline-offset: 2px;
            }

            body.portal-confirm-open {
                overflow: hidden;
            }

            @keyframes portalConfirmEntrada {
                from {
                    opacity: 0;
                    transform: translateY(8px) scale(.98);
                }
                to {
                    opacity: 1;
                    transform: translateY(0) scale(1);
                }
            }

            @media (max-width: 480px) {
                .portal-confirm-dialog {
                    padding: 23px;
                }

                .portal-confirm-actions {
                    flex-direction: column-reverse;
                }

                .portal-confirm-actions button {
                    width: 100%;
                }
            }

            @media (prefers-reduced-motion: reduce) {
                .portal-confirm-dialog {
                    animation: none;
                }
            }
        `;

        document.head.appendChild(estilos);
        document.body.appendChild(modal);

        modalConfirmacao = modal;

        return modal;
    }


    function fecharModalConfirmacao(resultado = false) {
        if (!modalConfirmacao) return;

        modalConfirmacao.classList.remove("is-visible", "is-danger");
        modalConfirmacao.setAttribute("aria-hidden", "true");

        document.body.classList.remove("portal-confirm-open");

        const resolver = resolverConfirmacao;
        resolverConfirmacao = null;

        if (resolver) resolver(resultado);

        if (
            elementoComFocoAnterior &&
            document.contains(elementoComFocoAnterior)
        ) {
            elementoComFocoAnterior.focus();
        }

        elementoComFocoAnterior = null;
    }


    function confirmarOperacao({
        titulo = "Confirmar operaÃƒÂ§ÃƒÂ£o",
        mensagem = "Tem a certeza de que pretende continuar?",
        textoConfirmar = "Confirmar",
        textoCancelar = "Cancelar",
        perigo = false
    } = {}) {

        if (resolverConfirmacao) {
            return Promise.resolve(false);
        }

        const modal = criarModalConfirmacao();

        const tituloElemento = $("#portalConfirmTitle", modal);
        const mensagemElemento = $("#portalConfirmMessage", modal);
        const botaoConfirmar = $("[data-confirm-accept]", modal);
        const botaoCancelar = $("[data-confirm-cancel]", modal);
        const overlay = $(".portal-confirm-overlay", modal);

        definirTexto(tituloElemento, titulo);
        definirTexto(mensagemElemento, mensagem);
        definirTexto(botaoConfirmar, textoConfirmar);
        definirTexto(botaoCancelar, textoCancelar);

        modal.classList.toggle("is-danger", perigo);

        elementoComFocoAnterior = document.activeElement;

        modal.classList.add("is-visible");
        modal.setAttribute("aria-hidden", "false");

        document.body.classList.add("portal-confirm-open");

        botaoConfirmar.onclick = () => fecharModalConfirmacao(true);
        botaoCancelar.onclick = () => fecharModalConfirmacao(false);
        overlay.onclick = () => fecharModalConfirmacao(false);

        return new Promise((resolver) => {
            resolverConfirmacao = resolver;

            requestAnimationFrame(() => botaoConfirmar.focus());
        });
    }


    document.addEventListener("keydown", (event) => {
        if (
            !modalConfirmacao ||
            !modalConfirmacao.classList.contains("is-visible")
        ) {
            return;
        }

        if (event.key === "Escape") {
            event.preventDefault();
            fecharModalConfirmacao(false);
            return;
        }

        if (event.key === "Tab") {
            const confirmar = $("[data-confirm-accept]", modalConfirmacao);
            const cancelar = $("[data-confirm-cancel]", modalConfirmacao);

            if (event.shiftKey && document.activeElement === confirmar) {
                event.preventDefault();
                cancelar.focus();
            } else if (!event.shiftKey && document.activeElement === cancelar) {
                event.preventDefault();
                confirmar.focus();
            }
        }
    });


    /* ======================================================
       2. CONFIRMAÃƒâ€¡ÃƒÆ’O DE FORMULÃƒÂRIOS
    ====================================================== */

    document.addEventListener("submit", async (event) => {
        const formulario = event.target;

        if (!(formulario instanceof HTMLFormElement)) return;

        if (!formulario.matches(
            "form[data-confirm], form.reserva-form-cancelar"
        )) {
            return;
        }

        if (formulario.dataset.confirmed === "true") {
            delete formulario.dataset.confirmed;
            return;
        }

        event.preventDefault();

        if (formulario.dataset.confirmProcessing === "true") return;

        formulario.dataset.confirmProcessing = "true";

        const submitter = event.submitter;

        try {
            const confirmado = await confirmarOperacao({
                titulo: formulario.dataset.confirmTitle || "Confirmar operaÃƒÂ§ÃƒÂ£o",
                mensagem: formulario.dataset.confirm ||
                    "Tem a certeza de que pretende continuar?",
                textoConfirmar: formulario.dataset.confirmButton || "Confirmar",
                textoCancelar: formulario.dataset.confirmCancel || "Cancelar",
                perigo:
                    formulario.dataset.confirmVariant === "danger" ||
                    formulario.classList.contains("reserva-form-cancelar")
            });

            if (!confirmado) return;

            formulario.dataset.confirmed = "true";

            if (submitter) {
                formulario.requestSubmit(submitter);
            } else {
                formulario.requestSubmit();
            }

        } catch (erro) {
            console.error("Erro ao confirmar a operaÃƒÂ§ÃƒÂ£o:", erro);
        } finally {
            delete formulario.dataset.confirmProcessing;
        }

    }, true);


    /* ======================================================
       3. MENU LATERAL RESPONSIVO
    ====================================================== */

        const menuToggle = $("#menuToggle");
    const sidebar = $("#siteSidebar");
    const sidebarOverlay = $("#sidebarOverlay");
    const sidebarClose = $("#sidebarClose");
    const menuIconPath = menuToggle?.querySelector(".menu-icon path");

    const menuEstaAberto = () =>
        document.body.classList.contains("menu-open");

    function abrirMenu() {
        if (!menuToggle || !sidebar || !sidebarOverlay) return;

        document.body.classList.add("menu-open");

        menuToggle.setAttribute("aria-expanded", "true");
        menuToggle.setAttribute("aria-label", "Fechar menu");

        if (menuIconPath) {
            menuIconPath.setAttribute("d", "M5 5l14 14M19 5L5 19");
        }

        sidebar.setAttribute("aria-hidden", "false");
        sidebarOverlay.setAttribute("aria-hidden", "false");
    }

    function fecharMenu(devolverFoco = true) {
        if (!menuToggle || !sidebar || !sidebarOverlay) return;

        document.body.classList.remove("menu-open");

        menuToggle.setAttribute("aria-expanded", "false");
        menuToggle.setAttribute("aria-label", "Abrir menu");

        if (menuIconPath) {
            menuIconPath.setAttribute("d", "M4 7h16M4 12h16M4 17h16");
        }

        sidebar.setAttribute("aria-hidden", "true");
        sidebarOverlay.setAttribute("aria-hidden", "true");

        if (devolverFoco) menuToggle.focus();
    }

    if (menuToggle && sidebar && sidebarOverlay) {
        menuToggle.setAttribute("aria-expanded", "false");
        sidebar.setAttribute("aria-hidden", "true");
        sidebarOverlay.setAttribute("aria-hidden", "true");

        menuToggle.addEventListener("click", () => {
            menuEstaAberto() ? fecharMenu() : abrirMenu();
        });

        sidebarOverlay.addEventListener("click", () => fecharMenu());
        sidebarClose?.addEventListener("click", () => fecharMenu());

        $$("a", sidebar).forEach((link) => {
            link.addEventListener("click", () => fecharMenu(false));
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && menuEstaAberto()) {
                fecharMenu();
            }
        });
    }


        /* ======================================================
       4. DATA E HORA DE ANGOLA
    ====================================================== */

    const elementosData = $$(".header-date, #headerDate");
    const elementosHora = $$(".header-time, #headerTime");

    const formatadorData = new Intl.DateTimeFormat("pt-PT", {
        timeZone: "Africa/Luanda",
        weekday: "long",
        day: "2-digit",
        month: "long",
        year: "numeric"
    });

    const formatadorHora = new Intl.DateTimeFormat("pt-PT", {
        timeZone: "Africa/Luanda",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    });

    function actualizarElemento(elemento, texto) {
        if (!elemento) return;

        const icone = elemento.querySelector("i");

        if (icone) {
            elemento.replaceChildren(
                icone,
                document.createTextNode(" " + texto)
            );
        } else {
            elemento.textContent = texto;
        }
    }

    function actualizarDataHora() {
        const agora = new Date();

        const data = formatadorData.format(agora);
        const dataFormatada =
            data.charAt(0).toLocaleUpperCase("pt-PT") + data.slice(1);

        const hora = formatadorHora.format(agora);

        elementosData.forEach((elemento) => {
            actualizarElemento(elemento, dataFormatada);
        });

        elementosHora.forEach((elemento) => {
            actualizarElemento(elemento, hora);
        });
    }

    actualizarDataHora();

    let intervaloRelogio = null;

    if (elementosData.length || elementosHora.length) {
        intervaloRelogio = window.setInterval(actualizarDataHora, 1000);
    }
/* ======================================================
       5. LARGURA DO ECRÃƒÆ’ E RODAPÃƒâ€°
    ====================================================== */

    function verificarLargura() {
        if (window.innerWidth > 1050 && menuEstaAberto()) {
            fecharMenu(false);
        }
    }

    window.addEventListener("resize", verificarLargura, { passive: true });

    const yearElement = $("[data-current-year]");

    if (yearElement) {
        yearElement.textContent = String(new Date().getFullYear());
    }


    /* ======================================================
       6. PRÃƒâ€°-VISUALIZAÃƒâ€¡ÃƒÆ’O DA FOTOGRAFIA DO PERFIL
    ====================================================== */

    const fotoInput = $(
        '.perfil-editor input[name="foto_upload"], .perfil-editor-input-ficheiro'
    );

    const avatar = $(".perfil-editor-avatar");
    const avatarImagem = avatar ? $("img", avatar) : null;
    const avatarInicial = $(".perfil-editor-avatar-inicial");

    const removerFoto = $(
        '.perfil-editor input[name="remover_foto"], ' +
        '.perfil-editor-remover-foto input[name="remover_foto"]'
    );

    const fotografiaOriginal = avatarImagem?.src || "";

    let fotografiaTemporaria = null;

    function libertarFotografiaTemporaria() {
        if (!fotografiaTemporaria) return;

        URL.revokeObjectURL(fotografiaTemporaria);
        fotografiaTemporaria = null;
    }

    function mostrarImagem(url) {
        if (avatarImagem) {
            avatarImagem.src = url;
            avatarImagem.style.display = "block";
        }

        if (avatarInicial) {
            avatarInicial.style.display = "none";
        }
    }

    function mostrarInicial() {
        if (avatarImagem) avatarImagem.style.display = "none";
        if (avatarInicial) avatarInicial.style.display = "flex";
    }

    if (fotoInput) {
        fotoInput.addEventListener("change", () => {
            const ficheiro = fotoInput.files?.[0];

            if (!ficheiro) return;

            const formatosPermitidos = [
                "image/jpeg",
                "image/png",
                "image/webp"
            ];

            const tamanhoMaximo = 5 * 1024 * 1024;

            if (!formatosPermitidos.includes(ficheiro.type)) {
                alert("Formato invÃƒÂ¡lido. Seleccione uma imagem JPG, PNG ou WEBP.");
                fotoInput.value = "";
                return;
            }

            if (ficheiro.size > tamanhoMaximo) {
                alert("A fotografia nÃƒÂ£o pode ultrapassar 5 MB.");
                fotoInput.value = "";
                return;
            }

            libertarFotografiaTemporaria();

            fotografiaTemporaria = URL.createObjectURL(ficheiro);

            mostrarImagem(fotografiaTemporaria);

            if (removerFoto) removerFoto.checked = false;
        });
    }

    if (removerFoto) {
        removerFoto.addEventListener("change", () => {
            if (removerFoto.checked) {
                mostrarInicial();

                if (fotoInput) fotoInput.value = "";

                libertarFotografiaTemporaria();

            } else if (fotografiaOriginal) {
                mostrarImagem(fotografiaOriginal);

            } else {
                mostrarInicial();
            }
        });
    }

    window.addEventListener("pagehide", libertarFotografiaTemporaria);


    /* ======================================================
       7. FORMULÃƒÂRIO DE EDIÃƒâ€¡ÃƒÆ’O DO PERFIL
    ====================================================== */

    const perfilForm = $(".perfil-editor-form");

    if (perfilForm) {
        const botaoGuardar = $(
            'button[type="submit"], input[type="submit"]',
            perfilForm
        );

        perfilForm.addEventListener("submit", () => {
            if (!perfilForm.checkValidity()) return;

            definirEstadoBotao(botaoGuardar, true, "A guardar...");
            botaoGuardar?.classList.add("is-loading");

            botaoGuardar?.setAttribute(
                "aria-label",
                "A guardar as alteraÃƒÂ§ÃƒÂµes"
            );
        });
    }


    /* ======================================================
       8. FILTROS DE RESERVAS
    ====================================================== */

    const formularioFiltros = $("#reservaFiltrosForm");
    const campoPesquisa = $("#reservaPesquisa");
    const filtroEstado = $("#reservaFiltroEstado");

    if (formularioFiltros) {
        filtroEstado?.addEventListener("change", () => {
            formularioFiltros.requestSubmit();
        });

        campoPesquisa?.addEventListener("keydown", (event) => {
            if (event.key === "Enter") {
                event.preventDefault();
                formularioFiltros.requestSubmit();
            }
        });
    }


    /* ======================================================
       9. CONTADOR DE CARACTERES DA RESERVA
    ====================================================== */

    const campoObservacoes = $("#observacoes");
    const contadorCaracteres = $("#reservaCaracteres");

    if (campoObservacoes && contadorCaracteres) {
        function actualizarContador() {
            const total = campoObservacoes.value.length;

            definirTexto(contadorCaracteres, `${total}/255`);

            contadorCaracteres.classList.toggle(
                "reserva-contador-limite",
                total >= 255
            );
        }

        campoObservacoes.addEventListener("input", actualizarContador);
        actualizarContador();
    }


    /* ======================================================
       10. SUBMISSÃƒÆ’O DE RESERVA
    ====================================================== */

    const reservaForm = $("#reservaForm");
    const botaoReserva = $("#reservaSubmitBtn");

    if (reservaForm) {
        reservaForm.addEventListener("submit", () => {
            if (!reservaForm.checkValidity()) return;

            definirEstadoBotao(
                botaoReserva,
                true,
                "A processar..."
            );
        });
    }


    /* ======================================================
       11. NOTIFICAÃƒâ€¡Ãƒâ€¢ES
       ActualizaÃƒÂ§ÃƒÂ£o ao abrir e enquanto o painel estiver aberto
    ====================================================== */

    const notificationsToggle = $("#notificationsToggle");
    const notificationsPopover = $("#notificationsPopover");
    const notificationsClose = $("#notificationsClose");

    if (notificationsToggle && notificationsPopover) {

        let actualizacaoEmCurso = false;
        let intervaloNotificacoes = null;

        const INTERVALO_ACTUALIZACAO = 60000;

        const notificacoesEstaoAbertas = () =>
            notificationsPopover.classList.contains("is-open");


        function actualizarContador(quantidade) {
            const total = Math.max(
                0,
                Number.parseInt(quantidade, 10) || 0
            );

            let badge = $("#notificationsBadge");

            if (total === 0) {
                badge?.remove();

                notificationsToggle.setAttribute(
                    "aria-label",
                    "NotificaÃƒÂ§ÃƒÂµes"
                );

                return;
            }

            if (!badge) {
                badge = document.createElement("span");
                badge.id = "notificationsBadge";
                badge.className = "notification-badge";
                notificationsToggle.appendChild(badge);
            }

            badge.textContent = total > 99 ? "99+" : String(total);

            badge.setAttribute(
                "aria-label",
                `${total} notificaÃƒÂ§ÃƒÂµes nÃƒÂ£o lidas`
            );

            notificationsToggle.setAttribute(
                "aria-label",
                `NotificaÃƒÂ§ÃƒÂµes: ${total} nÃƒÂ£o lidas`
            );
        }


        function iniciarActualizacaoPeriodica() {
            pararActualizacaoPeriodica();

            if (!notificacoesEstaoAbertas()) return;

            intervaloNotificacoes = window.setInterval(() => {
                if (!document.hidden && notificacoesEstaoAbertas()) {
                    actualizarNotificacoes();
                }
            }, INTERVALO_ACTUALIZACAO);
        }


        function pararActualizacaoPeriodica() {
            if (intervaloNotificacoes !== null) {
                window.clearInterval(intervaloNotificacoes);
                intervaloNotificacoes = null;
            }
        }


        function abrirNotificacoes() {
            notificationsPopover.classList.add("is-open");

            notificationsPopover.setAttribute("aria-hidden", "false");
            notificationsToggle.setAttribute("aria-expanded", "true");

            actualizarNotificacoes();
            iniciarActualizacaoPeriodica();
        }


        function fecharNotificacoes(devolverFoco = false) {
            notificationsPopover.classList.remove("is-open");

            notificationsPopover.setAttribute("aria-hidden", "true");
            notificationsToggle.setAttribute("aria-expanded", "false");

            pararActualizacaoPeriodica();

            if (devolverFoco) notificationsToggle.focus();
        }


        function alternarNotificacoes() {
            if (notificacoesEstaoAbertas()) {
                fecharNotificacoes();
            } else {
                abrirNotificacoes();
            }
        }


        notificationsToggle.setAttribute(
            "aria-expanded",
            notificacoesEstaoAbertas() ? "true" : "false"
        );

        notificationsPopover.setAttribute(
            "aria-hidden",
            notificacoesEstaoAbertas() ? "false" : "true"
        );

        notificationsToggle.addEventListener("click", (event) => {
            event.stopPropagation();
            alternarNotificacoes();
        });

        notificationsClose?.addEventListener("click", () => {
            fecharNotificacoes(true);
        });

        document.addEventListener("click", (event) => {
            if (
                notificacoesEstaoAbertas() &&
                !notificationsPopover.contains(event.target) &&
                !notificationsToggle.contains(event.target)
            ) {
                fecharNotificacoes();
            }
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && notificacoesEstaoAbertas()) {
                fecharNotificacoes(true);
            }
        });


        function obterCSRFToken(formulario = null) {
            const tokenFormulario = formulario
                ? $('input[name="csrfmiddlewaretoken"]', formulario)?.value
                : null;

            if (tokenFormulario) return tokenFormulario;

            const cookie = document.cookie
                .split("; ")
                .find((item) => item.startsWith("csrftoken="));

            if (cookie) {
                return decodeURIComponent(
                    cookie.substring("csrftoken=".length)
                );
            }

            return $('meta[name="csrf-token"]')?.content || "";
        }


        async function enviarFormularioAjax(formulario) {
            const resposta = await fetch(formulario.action, {
                method: "POST",
                body: new FormData(formulario),
                credentials: "same-origin",
                headers: {
                    "X-Requested-With": "XMLHttpRequest",
                    "X-CSRFToken": obterCSRFToken(formulario),
                    "Accept": "application/json"
                }
            });

            if (!resposta.ok) {
                throw new Error(
                    `O servidor respondeu com o estado ${resposta.status}.`
                );
            }

            return resposta.json();
        }


        async function enviarPedidoIndividual(url, formulario = null) {
            const resposta = await fetch(url, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "X-Requested-With": "XMLHttpRequest",
                    "X-CSRFToken": obterCSRFToken(formulario),
                    "Accept": "application/json"
                }
            });

            if (!resposta.ok) {
                throw new Error(
                    `O servidor respondeu com o estado ${resposta.status}.`
                );
            }

            return resposta.json();
        }


        function marcarCartaoComoLido(cartao) {
            if (!cartao) return;

            cartao.classList.remove("is-unread");

            $(".notification-unread-indicator", cartao)?.remove();
            $(".notification-mark-form", cartao)?.remove();

            $$("[data-mark-read-url]", cartao).forEach((elemento) => {
                elemento.removeAttribute("data-mark-read-url");
            });
        }


        /* Marcar uma notificaÃƒÂ§ÃƒÂ£o como lida */

        document.addEventListener("submit", async (event) => {
            const alvo = event.target;

            if (!(alvo instanceof HTMLFormElement)) return;

            const formulario = alvo.closest(".notification-mark-form");

            if (!formulario) return;

            event.preventDefault();

            if (formulario.dataset.processing === "true") return;

            formulario.dataset.processing = "true";

            const botao = $("button", formulario);
            const cartao = formulario.closest(".notification-card");

            definirEstadoBotao(botao, true);

            try {
                const resultado = await enviarFormularioAjax(formulario);

                if (resultado.success) {
                    marcarCartaoComoLido(cartao);
                    actualizarContador(resultado.nao_lidas ?? 0);
                } else {
                    definirEstadoBotao(botao, false);
                    delete formulario.dataset.processing;
                }

            } catch (erro) {
                console.error("Erro ao marcar notificaÃƒÂ§ÃƒÂ£o como lida:", erro);

                definirEstadoBotao(botao, false);
                delete formulario.dataset.processing;
            }
        });


        /* Marcar todas as notificaÃƒÂ§ÃƒÂµes como lidas */

        document.addEventListener("submit", async (event) => {
            const alvo = event.target;

            if (!(alvo instanceof HTMLFormElement)) return;

            const formulario = alvo.closest("#notificationsMarkAllForm");

            if (!formulario) return;

            event.preventDefault();

            if (formulario.dataset.processing === "true") return;

            formulario.dataset.processing = "true";

            const botao = $("button", formulario);

            definirEstadoBotao(botao, true, "A actualizar...");

            try {
                const resultado = await enviarFormularioAjax(formulario);

                if (resultado.success) {
                    $$("#notificationsList .notification-card")
                        .forEach(marcarCartaoComoLido);

                    formulario.remove();

                    actualizarContador(resultado.nao_lidas ?? 0);

                } else {
                    definirEstadoBotao(
                        botao,
                        false,
                        "Marcar todas como lidas"
                    );

                    delete formulario.dataset.processing;
                }

            } catch (erro) {
                console.error("Erro ao actualizar notificaÃƒÂ§ÃƒÂµes:", erro);

                definirEstadoBotao(
                    botao,
                    false,
                    "Marcar todas como lidas"
                );

                delete formulario.dataset.processing;
            }
        });


        /* Abrir uma notificaÃƒÂ§ÃƒÂ£o e marcÃƒÂ¡-la como lida */

        document.addEventListener("click", async (event) => {
            const alvo = event.target;

            if (!(alvo instanceof Element)) return;

            const link = alvo.closest(
                ".notification-card-link[data-mark-read-url]"
            );

            if (!link) return;

            if (
                event.button !== 0 ||
                event.ctrlKey ||
                event.metaKey ||
                event.shiftKey ||
                event.altKey ||
                link.target === "_blank"
            ) {
                return;
            }

            event.preventDefault();

            const destino = link.href;
            const url = link.dataset.markReadUrl;

            const cartao = link.closest(".notification-card");

            const formulario = cartao
                ? $(".notification-mark-form", cartao)
                : null;

            link.setAttribute("aria-disabled", "true");

            try {
                const resultado = await enviarPedidoIndividual(url, formulario);

                if (resultado.success) {
                    marcarCartaoComoLido(cartao);
                    actualizarContador(resultado.nao_lidas ?? 0);
                }

            } catch (erro) {
                console.error("Erro ao actualizar notificaÃƒÂ§ÃƒÂ£o:", erro);

            } finally {
                window.location.assign(destino);
            }
        });


        /* Actualizar o painel */

        async function actualizarNotificacoes() {
            const refreshUrl = notificationsPopover.dataset.refreshUrl;

            if (!refreshUrl || actualizacaoEmCurso || document.hidden) {
                return;
            }

            actualizacaoEmCurso = true;

            try {
                const resposta = await fetch(refreshUrl, {
                    method: "GET",
                    credentials: "same-origin",
                    headers: {
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "application/json"
                    },
                    cache: "no-store"
                });

                if (!resposta.ok) {
                    throw new Error(
                        `Falha ao actualizar notificaÃƒÂ§ÃƒÂµes: ${resposta.status}.`
                    );
                }

                const resultado = await resposta.json();

                if (
                    !resultado.success ||
                    typeof resultado.html !== "string"
                ) {
                    return;
                }

                const documento = new DOMParser().parseFromString(
                    resultado.html,
                    "text/html"
                );

                const novaToolbar = $(".notifications-toolbar", documento);
                const novaLista = $("#notificationsList", documento);

                const toolbarActual = $(
                    ".notifications-toolbar",
                    notificationsPopover
                );

                const listaActual = $(
                    "#notificationsList",
                    notificationsPopover
                );

                if (novaToolbar && toolbarActual) {
                    toolbarActual.innerHTML = novaToolbar.innerHTML;
                }

                if (novaLista && listaActual) {
                    listaActual.innerHTML = novaLista.innerHTML;
                }

                actualizarContador(resultado.nao_lidas ?? 0);

            } catch (erro) {
                console.error(
                    "Erro na actualizaÃƒÂ§ÃƒÂ£o das notificaÃƒÂ§ÃƒÂµes:",
                    erro
                );

            } finally {
                actualizacaoEmCurso = false;
            }
        }


        document.addEventListener("visibilitychange", () => {
            if (document.hidden) {
                pararActualizacaoPeriodica();
            } else if (notificacoesEstaoAbertas()) {
                actualizarNotificacoes();
                iniciarActualizacaoPeriodica();
            }
        });


        const badgeInicial = $("#notificationsBadge");

        if (badgeInicial) {
            const valorInicial = Number.parseInt(
                badgeInicial.textContent.replace("+", "").trim(),
                10
            );

            actualizarContador(
                Number.isNaN(valorInicial) ? 0 : valorInicial
            );
        }

        window.addEventListener("pagehide", pararActualizacaoPeriodica);
    }

});





/* ==========================================================
   FICHA DE EMPRÃƒâ€°STIMO Ã¢â‚¬â€ EXPORTAÃƒâ€¡ÃƒÆ’O PDF
   Uma ÃƒÂºnica implementaÃƒÂ§ÃƒÂ£o para evitar duplicaÃƒÂ§ÃƒÂ£o
========================================================== */

(() => {
    "use strict";

    function iniciarExportacaoPDF() {
        const botao = document.getElementById("download-pdf-button");

        if (!botao || botao.dataset.pdfListener === "true") return;

        botao.dataset.pdfListener = "true";

        botao.addEventListener("click", baixarFichaPDF);
    }


    async function aguardarImagens(elemento) {
        const imagens = Array.from(elemento.querySelectorAll("img"));

        await Promise.all(
            imagens.map(async (img) => {
                if (img.complete && img.naturalWidth > 0) return;

                if (typeof img.decode === "function") {
                    try {
                        await img.decode();
                        return;
                    } catch (_) {
                        // Continua para aguardar o evento de carregamento.
                    }
                }

                await new Promise((resolve) => {
                    img.addEventListener("load", resolve, { once: true });
                    img.addEventListener("error", resolve, { once: true });
                });
            })
        );
    }


    async function baixarFichaPDF() {
        const botao = document.getElementById("download-pdf-button");
        const ficha = document.getElementById("emprestimo-pdf");

        if (!botao || !ficha) {
            alert("NÃƒÂ£o foi possÃƒÂ­vel localizar a ficha do emprÃƒÂ©stimo.");
            return;
        }

        if (typeof window.html2canvas !== "function") {
            alert(
                "A biblioteca de captura da pÃƒÂ¡gina nÃƒÂ£o foi carregada. Verifique a ligaÃƒÂ§ÃƒÂ£o ÃƒÂ  Internet."
            );
            return;
        }

        const jsPDF = window.jspdf?.jsPDF || window.jsPDF;

        if (typeof jsPDF !== "function") {
            alert(
                "A biblioteca de geraÃƒÂ§ÃƒÂ£o de PDF nÃƒÂ£o foi carregada. Actualize a pÃƒÂ¡gina e tente novamente."
            );
            return;
        }

        const textoOriginal = botao.innerHTML;
        const numero = botao.dataset.emprestimoId || "emprestimo";

        try {
            botao.disabled = true;
            botao.setAttribute("aria-busy", "true");
            botao.innerHTML = "<span>A preparar PDF...</span>";

            document.body.classList.add("circ-pdf-exporting");

            await aguardarImagens(ficha);

            await new Promise((resolve) => requestAnimationFrame(resolve));

            const canvas = await window.html2canvas(ficha, {
                scale: 2,
                useCORS: true,
                allowTaint: false,
                backgroundColor: "#ffffff",
                logging: false,
                scrollX: 0,
                scrollY: 0,
                windowWidth: Math.max(ficha.scrollWidth, 794)
            });

            if (!canvas.width || !canvas.height) {
                throw new Error(
                    "NÃƒÂ£o foi possÃƒÂ­vel capturar o conteÃƒÂºdo da ficha."
                );
            }

            const imagem = canvas.toDataURL("image/jpeg", 0.96);

            const pdf = new jsPDF({
                orientation: "portrait",
                unit: "mm",
                format: "a4",
                compress: true
            });

            const larguraPagina = pdf.internal.pageSize.getWidth();
            const alturaPagina = pdf.internal.pageSize.getHeight();

            const margem = 5;

            const larguraDisponivel = larguraPagina - (margem * 2);
            const alturaDisponivel = alturaPagina - (margem * 2);

            const proporcao = Math.min(
                larguraDisponivel / canvas.width,
                alturaDisponivel / canvas.height
            );

            const larguraFinal = canvas.width * proporcao;
            const alturaFinal = canvas.height * proporcao;

            const posicaoX = (larguraPagina - larguraFinal) / 2;
            const posicaoY = (alturaPagina - alturaFinal) / 2;

            pdf.addImage(
                imagem,
                "JPEG",
                posicaoX,
                posicaoY,
                larguraFinal,
                alturaFinal,
                undefined,
                "FAST"
            );

            pdf.save(`Ficha_Emprestimo_${numero}.pdf`);

        } catch (erro) {
            console.error("Erro ao gerar a ficha PDF:", erro);

            alert(
                "NÃƒÂ£o foi possÃƒÂ­vel gerar o PDF. Verifique se as fotografias e os recursos da pÃƒÂ¡gina estÃƒÂ£o acessÃƒÂ­veis e tente novamente."
            );

        } finally {
            document.body.classList.remove("circ-pdf-exporting");

            botao.disabled = false;
            botao.removeAttribute("aria-busy");
            botao.innerHTML = textoOriginal;
        }
    }


    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciarExportacaoPDF,
            { once: true }
        );
    } else {
        iniciarExportacaoPDF();
    }

})();


/* ==========================================================
   DETALHES DE MULTAS Ã¢â‚¬â€ COPIAR IBAN E REFERÃƒÅ NCIA
========================================================== */

(() => {
    "use strict";

    async function copiarTexto(texto) {
        if (!texto) {
            throw new Error("NÃƒÂ£o existe conteÃƒÂºdo para copiar.");
        }

        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(texto);
            return;
        }

        const campo = document.createElement("textarea");

        campo.value = texto;
        campo.setAttribute("readonly", "");

        campo.style.position = "fixed";
        campo.style.opacity = "0";
        campo.style.pointerEvents = "none";

        document.body.appendChild(campo);

        campo.select();
        campo.setSelectionRange(0, campo.value.length);

        const sucesso = document.execCommand("copy");

        campo.remove();

        if (!sucesso) {
            throw new Error("NÃƒÂ£o foi possÃƒÂ­vel copiar o conteÃƒÂºdo.");
        }
    }


    function apresentarFeedback(botao, sucesso) {
        const textoOriginal =
            botao.dataset.originalText || botao.textContent.trim();

        if (!botao.dataset.originalText) {
            botao.dataset.originalText = textoOriginal;
        }

        const icone = botao.querySelector("i");
        const textoElemento = botao.querySelector("[data-copy-label]");

        botao.classList.toggle("is-copied", sucesso);

        if (icone) {
            icone.className = sucesso
                ? "bi bi-check2"
                : "bi bi-exclamation-circle";
        }

        const texto = sucesso ? "Copiado!" : "Falha ao copiar";

        botao.setAttribute("aria-label", texto);
        botao.setAttribute("title", texto);

        if (textoElemento) {
            textoElemento.textContent = texto;
        }

        window.setTimeout(() => {
            botao.classList.remove("is-copied");

            if (icone) icone.className = "bi bi-copy";

            botao.setAttribute("aria-label", textoOriginal);
            botao.setAttribute("title", textoOriginal);

            if (textoElemento) {
                textoElemento.textContent = "Copiar";
            }
        }, 2000);
    }


    document.addEventListener("click", async (event) => {
        const alvo = event.target;

        if (!(alvo instanceof Element)) return;

        const botao = alvo.closest("[data-copy-value]");

        if (!botao || botao.disabled) return;

        event.preventDefault();

        try {
            botao.disabled = true;

            await copiarTexto(botao.dataset.copyValue);

            apresentarFeedback(botao, true);

        } catch (erro) {
            console.error("Erro ao copiar:", erro);

            apresentarFeedback(botao, false);

        } finally {
            botao.disabled = false;
        }
    });

})();


/* ==========================================================
   MODAL DE CONFIRMAÃƒâ€¡ÃƒÆ’O DE PAGAMENTO
========================================================== */

document.addEventListener("DOMContentLoaded", () => {

    const modal = document.getElementById("modalConfirmacaoPagamento");
    const abrir = document.getElementById("abrirModalConfirmacao");
    const cancelar = document.getElementById("cancelarConfirmacaoPagamento");
    const confirmar = document.getElementById("executarConfirmacaoPagamento");
    const formulario = document.getElementById("pagamentoConfirmarForm");

    if (!modal || !abrir || !cancelar || !confirmar || !formulario) {
        return;
    }

    let focoAnterior = null;

    function abrirModal() {
        focoAnterior = document.activeElement;

        modal.classList.add("is-visible");
        modal.setAttribute("aria-hidden", "false");

        document.body.classList.add("pagamento-modal-open");

        cancelar.focus();
    }

    function fecharModal() {
        modal.classList.remove("is-visible");
        modal.setAttribute("aria-hidden", "true");

        document.body.classList.remove("pagamento-modal-open");

        if (focoAnterior && typeof focoAnterior.focus === "function") {
            focoAnterior.focus();
        } else {
            abrir.focus();
        }
    }

    abrir.addEventListener("click", abrirModal);
    cancelar.addEventListener("click", fecharModal);

    modal.addEventListener("click", (event) => {
        if (event.target === modal) fecharModal();
    });

    document.addEventListener("keydown", (event) => {
        if (
            event.key === "Escape" &&
            modal.classList.contains("is-visible")
        ) {
            fecharModal();
        }
    });

    confirmar.addEventListener("click", () => {
        if (confirmar.disabled) return;

        if (!formulario.reportValidity()) return;

        confirmar.disabled = true;
        confirmar.setAttribute("aria-busy", "true");

        confirmar.innerHTML =
            '<i class="bi bi-hourglass-split" aria-hidden="true"></i> A processar...';

        formulario.requestSubmit();
    });

});








/* ==========================================================
   NAVBAR ISPM — COMPORTAMENTO DE ROLAGEM
   ========================================================== */
(function () {
    "use strict";

    function iniciarNavbarCompacta() {
        const header = document.querySelector(".site-header");

        if (!header || header.dataset.scrollBehaviorBound === "true") {
            return;
        }

        header.dataset.scrollBehaviorBound = "true";

        const paginaEditarPerfil = Boolean(
            document.querySelector(".perfil-editor-page")
        );

        const hero = document.querySelector(
            ".opac-home .opac-hero, " +
            ".catalog-opac .catalog-page-hero--listing, .catalog-detail-page .catalog-page-hero--detail, " +
            ".digital-page .digital-hero, " +
            ".perfil-digital-hero, " +
            ".aquisicao-detail-hero-modern, " +
            ".circ-detail-hero, " +
            ".perfil-page .perfil-profile-header, " +
            ".usuario-detalhe-page .usuario-detalhe-heading, " +
            ".catalog-exemplar-page .catalog-exemplar-header, " +
            ".dashboard-page .dashboard-welcome"
        );

        let agendado = false;
        let ultimaPosicao = window.scrollY || 0;

        function actualizarEstado() {
            const deslocamento =
                window.scrollY ||
                document.documentElement.scrollTop ||
                0;

            if (paginaEditarPerfil) {
                const diferenca = deslocamento - ultimaPosicao;

                // A navbar começa sempre visível no topo.
                if (deslocamento <= 45) {
                    header.classList.remove(
                        "is-compact",
                        "is-hero-ended"
                    );
                } else if (Math.abs(diferenca) > 4) {

                    // Ao descer: esconder.
                    if (diferenca > 0) {
                        header.classList.add("is-compact");
                    }

                    // Ao subir: mostrar.
                    else {
                        header.classList.remove("is-compact");
                    }

                    // Nesta página, a hero vazia não controla a navbar.
                    header.classList.remove("is-hero-ended");
                }

                ultimaPosicao = deslocamento;

            } else {
                header.classList.toggle(
                    "is-compact",
                    deslocamento > 45
                );

                if (hero) {
                    header.classList.toggle(
                        "is-hero-ended",
                        hero.getBoundingClientRect().bottom <=
                        header.offsetHeight
                    );
                } else {
                    header.classList.remove("is-hero-ended");
                }
            }

            agendado = false;
        }

        function agendarActualizacao() {
            if (agendado) return;

            agendado = true;
            window.requestAnimationFrame(actualizarEstado);
        }

        window.addEventListener("scroll", agendarActualizacao, {
            passive: true
        });

        window.addEventListener("resize", agendarActualizacao, {
            passive: true
        });

        actualizarEstado();
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciarNavbarCompacta,
            { once: true }
        );
    } else {
        iniciarNavbarCompacta();
    }
})();


    /* ======================================================
       6.1. PRÃ‰-VISUALIZAÃ‡ÃƒO DA FOTOGRAFIA
            NOS FORMULÃRIOS ADMINISTRATIVOS
    ====================================================== */

    const fotoAdminInput = document.querySelector("#id_foto_upload");
    const fotoAdminPreview = document.querySelector("#fotoAdminPreview");
    const fotoAdminInicial = document.querySelector("#fotoAdminInicial");

    let fotoAdminTemporaria = null;

    function libertarFotoAdminTemporaria() {
        if (!fotoAdminTemporaria) return;

        URL.revokeObjectURL(fotoAdminTemporaria);
        fotoAdminTemporaria = null;
    }

    if (fotoAdminInput && fotoAdminPreview) {

        fotoAdminInput.addEventListener("change", () => {

            const ficheiro = fotoAdminInput.files?.[0];

            if (!ficheiro) return;

            const formatosPermitidos = [
                "image/jpeg",
                "image/png",
                "image/webp"
            ];

            const tamanhoMaximo = 5 * 1024 * 1024;

            if (!formatosPermitidos.includes(ficheiro.type)) {
                alert(
                    "Formato invÃ¡lido. Seleccione uma imagem JPG, PNG ou WEBP."
                );

                fotoAdminInput.value = "";
                return;
            }

            if (ficheiro.size > tamanhoMaximo) {
                alert(
                    "A fotografia nÃ£o pode ultrapassar 5 MB."
                );

                fotoAdminInput.value = "";
                return;
            }

            libertarFotoAdminTemporaria();

            fotoAdminTemporaria = URL.createObjectURL(ficheiro);

            fotoAdminPreview.src = fotoAdminTemporaria;
            fotoAdminPreview.style.display = "block";

            if (fotoAdminInicial) {
                fotoAdminInicial.style.display = "none";
            }

        });

    }

    window.addEventListener(
        "pagehide",
        libertarFotoAdminTemporaria
    );

/* ==========================================================
   EDITAR PERFIL — PRÉ-VISUALIZAÇÃO DA FOTOGRAFIA
   ========================================================== */
(function () {
    "use strict";

    function iniciarPrevisualizacaoPerfil() {
        const input = document.getElementById("fotoUpload");
        const preview = document.getElementById("fotoPreview");
        const inicial = document.getElementById("fotoInicial");
        const remover = document.getElementById("removerFoto");

        if (!input || !preview || input.dataset.previewBound === "true") {
            return;
        }

        input.dataset.previewBound = "true";

        let imagemTemporaria = null;

        input.addEventListener("change", function () {
            const ficheiro = this.files && this.files[0];

            if (!ficheiro) {
                return;
            }

            const formatosPermitidos = [
                "image/jpeg",
                "image/png",
                "image/webp"
            ];

            if (!formatosPermitidos.includes(ficheiro.type)) {
                this.value = "";
                alert("Seleccione uma imagem JPG, PNG ou WEBP.");
                return;
            }

            if (ficheiro.size > 5 * 1024 * 1024) {
                this.value = "";
                alert("A fotografia não pode ultrapassar 5 MB.");
                return;
            }

            if (imagemTemporaria) {
                URL.revokeObjectURL(imagemTemporaria);
            }

            imagemTemporaria = URL.createObjectURL(ficheiro);

            preview.src = imagemTemporaria;
            preview.hidden = false;

            if (inicial) {
                inicial.hidden = true;
            }

            if (remover) {
                remover.checked = false;
            }
        });

        if (remover) {
            remover.addEventListener("change", function () {
                if (this.checked) {
                    input.value = "";

                    if (imagemTemporaria) {
                        URL.revokeObjectURL(imagemTemporaria);
                        imagemTemporaria = null;
                    }

                    preview.src = "";
                    preview.hidden = true;

                    if (inicial) {
                        inicial.hidden = false;
                    }
                }
            });
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciarPrevisualizacaoPerfil
        );
    } else {
        iniciarPrevisualizacaoPerfil();
    }
})();

/* ==========================================================
   FICHA DE EMPRÉSTIMO — COMPORTAMENTO DA PÁGINA
   ISPM-FICHA-EMPRESTIMO-NAV-20261224
   ========================================================== */

(function () {
    "use strict";

    function iniciarFichaEmprestimo() {
        const pagina = document.querySelector(".ficha-emprestimo-page");

        if (!pagina) {
            return;
        }

        document.body.classList.add("ficha-emprestimo-page");

        const header = document.querySelector(".site-header");

        if (!header || header.dataset.fichaEmprestimoScroll === "true") {
            return;
        }

        header.dataset.fichaEmprestimoScroll = "true";

        let previousScroll = window.scrollY;

        window.addEventListener("scroll", function () {
            const currentScroll = window.scrollY;

            if (currentScroll > 130 && currentScroll > previousScroll) {
                header.classList.add("ficha-nav-hidden");
            } else {
                header.classList.remove("ficha-nav-hidden");
            }

            previousScroll = currentScroll;
        }, { passive: true });
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciarFichaEmprestimo,
            { once: true }
        );
    } else {
        iniciarFichaEmprestimo();
    }
})();
