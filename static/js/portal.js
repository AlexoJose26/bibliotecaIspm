
"use strict";

/* ==========================================================
   BIBLIOTECA ISPM â€” JAVASCRIPT PRINCIPAL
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
       1. MODAL GLOBAL DE CONFIRMAÃ‡ÃƒO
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
                    <h2 id="portalConfirmTitle">Confirmar operaÃ§Ã£o</h2>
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
        titulo = "Confirmar operaÃ§Ã£o",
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
       2. CONFIRMAÃ‡ÃƒO DE FORMULÃRIOS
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
                titulo: formulario.dataset.confirmTitle || "Confirmar operaÃ§Ã£o",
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
            console.error("Erro ao confirmar a operaÃ§Ã£o:", erro);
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
       5. LARGURA DO ECRÃƒ E RODAPÃ‰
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
       6. PRÃ‰-VISUALIZAÃ‡ÃƒO DA FOTOGRAFIA DO PERFIL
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
                alert("Formato invÃ¡lido. Seleccione uma imagem JPG, PNG ou WEBP.");
                fotoInput.value = "";
                return;
            }

            if (ficheiro.size > tamanhoMaximo) {
                alert("A fotografia nÃ£o pode ultrapassar 5 MB.");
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
       7. FORMULÃRIO DE EDIÃ‡ÃƒO DO PERFIL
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
                "A guardar as alteraÃ§Ãµes"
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
       10. SUBMISSÃƒO DE RESERVA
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
       11. NOTIFICAÃ‡Ã•ES
       ActualizaÃ§Ã£o ao abrir e enquanto o painel estiver aberto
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
                    "NotificaÃ§Ãµes"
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
                `${total} notificaÃ§Ãµes nÃ£o lidas`
            );

            notificationsToggle.setAttribute(
                "aria-label",
                `NotificaÃ§Ãµes: ${total} nÃ£o lidas`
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


        /* Marcar uma notificaÃ§Ã£o como lida */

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
                console.error("Erro ao marcar notificaÃ§Ã£o como lida:", erro);

                definirEstadoBotao(botao, false);
                delete formulario.dataset.processing;
            }
        });


        /* Marcar todas as notificaÃ§Ãµes como lidas */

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
                console.error("Erro ao actualizar notificaÃ§Ãµes:", erro);

                definirEstadoBotao(
                    botao,
                    false,
                    "Marcar todas como lidas"
                );

                delete formulario.dataset.processing;
            }
        });


        /* Abrir uma notificaÃ§Ã£o e marcÃ¡-la como lida */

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
                console.error("Erro ao actualizar notificaÃ§Ã£o:", erro);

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
                        `Falha ao actualizar notificaÃ§Ãµes: ${resposta.status}.`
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
                    "Erro na actualizaÃ§Ã£o das notificaÃ§Ãµes:",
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
   BIBLIOTECA DIGITAL ISPM
========================================================== */

(() => {
    "use strict";

    function iniciarBibliotecaDigital() {
        const page = document.querySelector(".digital-page");

        if (!page || page.dataset.initialized === "true") return;

        const form = page.querySelector("#digitalSearchForm");
        const input = page.querySelector("#digitalSearchInput");
        const searchButton = page.querySelector("#digitalSearchButton");
        const results = page.querySelector("#digitalResults");
        const statusBox = page.querySelector("#digitalStatus");
        const resultsHeading = page.querySelector("#digitalResultsHeading");
        const resultsCount = page.querySelector("#digitalResultsCount");

        const modal = document.getElementById("digitalReaderModal");
        const modalBody = document.getElementById("digitalModalBody");
        const readerTitle = document.getElementById("digitalReaderTitle");
        const readerFrame = document.getElementById("digitalReaderFrame");
        const readerLoading = document.getElementById("digitalReaderLoading");
        const readerMessage = document.getElementById("digitalReaderMessage");
        const readerMessageTitle = document.getElementById("digitalReaderMessageTitle");
        const readerMessageText = document.getElementById("digitalReaderMessageText");
        const externalPreview = document.getElementById("digitalExternalPreview");
        const closeButton = document.getElementById("digitalCloseReader");
        const fullscreenButton = document.getElementById("digitalFullscreen");

        const hero = page.querySelector("#digitalHero");
        const heroSlides = Array.from(
            page.querySelectorAll(".digital-hero-slide")
        );
        const heroIndicators = Array.from(
            page.querySelectorAll(".digital-hero-indicators button")
        );

        const heroPrevious = page.querySelector("#digitalHeroPrevious");
        const heroNext = page.querySelector("#digitalHeroNext");

        if (
            !form || !input || !searchButton || !results || !statusBox ||
            !modal || !modalBody || !readerTitle || !readerFrame ||
            !readerLoading || !readerMessage || !readerMessageTitle ||
            !readerMessageText || !externalPreview || !closeButton ||
            !fullscreenButton
        ) {
            console.error(
                "Biblioteca Digital: faltam elementos necessÃ¡rios no template."
            );
            return;
        }

        page.dataset.initialized = "true";

        const endpoint =
            page.dataset.searchUrl ||
            window.digitalSearchUrl ||
            "/livros-digitais/pesquisar/";

        const reducedMotion = window.matchMedia(
            "(prefers-reduced-motion: reduce)"
        );

        let activeController = null;
        let searchSequence = 0;
        let previousFocus = null;
        let readerTimer = null;
        let heroInterval = null;
        let currentSlide = 0;

        const criarElemento = (tag, classe = "", texto = null) => {
            const elemento = document.createElement(tag);

            if (classe) elemento.className = classe;

            if (texto !== null) elemento.textContent = texto;

            return elemento;
        };


        /* Carrossel */

        function mostrarSlide(index) {
            if (!heroSlides.length) return;

            currentSlide = (index + heroSlides.length) % heroSlides.length;

            heroSlides.forEach((slide, i) => {
                const activo = i === currentSlide;

                slide.hidden = !activo;
                slide.classList.toggle("active", activo);
            });

            heroIndicators.forEach((button, i) => {
                const activo = i === currentSlide;

                button.classList.toggle("active", activo);

                if (activo) {
                    button.setAttribute("aria-current", "true");
                } else {
                    button.removeAttribute("aria-current");
                }
            });
        }

        function pararCarrossel() {
            if (heroInterval !== null) {
                clearInterval(heroInterval);
                heroInterval = null;
            }
        }

        function iniciarCarrossel() {
            pararCarrossel();

            if (
                reducedMotion.matches ||
                heroSlides.length < 2 ||
                document.hidden
            ) {
                return;
            }

            heroInterval = window.setInterval(() => {
                mostrarSlide(currentSlide + 1);
            }, 6500);
        }

        function mudarSlide(index) {
            mostrarSlide(index);
            iniciarCarrossel();
        }

        heroIndicators.forEach((button) => {
            button.addEventListener("click", () => {
                const index = Number(button.dataset.slide);

                if (Number.isInteger(index)) mudarSlide(index);
            });
        });

        heroPrevious?.addEventListener("click", () => {
            mudarSlide(currentSlide - 1);
        });

        heroNext?.addEventListener("click", () => {
            mudarSlide(currentSlide + 1);
        });

        if (hero) {
            hero.addEventListener("mouseenter", pararCarrossel);
            hero.addEventListener("mouseleave", iniciarCarrossel);
            hero.addEventListener("focusin", pararCarrossel);

            hero.addEventListener("focusout", (event) => {
                if (!hero.contains(event.relatedTarget)) {
                    iniciarCarrossel();
                }
            });
        }

        document.addEventListener("visibilitychange", () => {
            if (document.hidden) {
                pararCarrossel();
            } else {
                iniciarCarrossel();
            }
        });

        if (typeof reducedMotion.addEventListener === "function") {
            reducedMotion.addEventListener("change", iniciarCarrossel);
        }

        if (heroSlides.length) {
            mostrarSlide(0);
            iniciarCarrossel();
        }


        /* Estado da pesquisa */

        function definirEstadoPesquisa(mensagem, tipo = "normal", icone = "bi-info-circle") {
            statusBox.replaceChildren();

            const icon = criarElemento("i");
            icon.className = `bi ${icone}`;
            icon.setAttribute("aria-hidden", "true");

            const texto = criarElemento("span", "", mensagem);

            statusBox.append(icon, texto);
            statusBox.className = "digital-status";

            if (tipo === "error") statusBox.classList.add("error");
            if (tipo === "success") statusBox.classList.add("success");
        }

        function definirPesquisaEmCurso(loading) {
            searchButton.disabled = loading;
            searchButton.setAttribute("aria-busy", String(loading));
            searchButton.replaceChildren();

            if (loading) {
                const spinner = criarElemento("span", "digital-spinner");
                spinner.setAttribute("aria-hidden", "true");

                searchButton.append(
                    spinner,
                    criarElemento("span", "", "A pesquisar...")
                );

                return;
            }

            const icon = criarElemento("i");
            icon.className = "bi bi-search";
            icon.setAttribute("aria-hidden", "true");

            searchButton.append(
                icon,
                criarElemento("span", "", "Pesquisar")
            );
        }


        /* Validar URLs */

        function urlHttpSegura(value) {
            if (!value || typeof value !== "string") return "";

            try {
                const url = new URL(value);

                if (!["https:", "http:"].includes(url.protocol)) {
                    return "";
                }

                return url.href;

            } catch {
                return "";
            }
        }


        /* Leitor */

        function reporLeitor() {
            clearTimeout(readerTimer);
            readerTimer = null;

            readerFrame.onload = null;
            readerFrame.onerror = null;
            readerFrame.src = "about:blank";
            readerFrame.hidden = true;

            readerLoading.hidden = true;
            readerMessage.hidden = true;

            readerMessageTitle.textContent = "";
            readerMessageText.textContent = "";

            externalPreview.href = "#";
            externalPreview.hidden = true;
        }

        function mostrarMensagemLeitor(titulo, mensagem, url) {
            readerLoading.hidden = true;
            readerFrame.hidden = true;

            readerMessageTitle.textContent = titulo;
            readerMessageText.textContent = mensagem;

            const safeUrl = urlHttpSegura(url);

            externalPreview.href = safeUrl || "#";
            externalPreview.hidden = !safeUrl;

            readerMessage.hidden = false;
        }

        function abrirLeitor(book) {
            previousFocus = document.activeElement;

            reporLeitor();

            readerTitle.textContent = book.title || "Leitor digital";

            modal.classList.add("active");
            modal.setAttribute("aria-hidden", "false");

            document.body.style.overflow = "hidden";

            closeButton.focus();

            if (book.embeddable && book.id) {
                readerLoading.hidden = false;
                readerFrame.hidden = false;

                readerFrame.onload = () => {
                    clearTimeout(readerTimer);
                    readerTimer = null;
                    readerLoading.hidden = true;
                };

                readerFrame.onerror = () => {
                    mostrarMensagemLeitor(
                        "NÃ£o foi possÃ­vel abrir o leitor",
                        "A plataforma de origem nÃ£o conseguiu carregar a publicaÃ§Ã£o no leitor incorporado. Podes tentar consultar a prÃ©-visualizaÃ§Ã£o atravÃ©s da ligaÃ§Ã£o oficial.",
                        book.previewLink || book.infoLink
                    );
                };

                const embedUrl = new URL("https://books.google.com/books");

                embedUrl.searchParams.set("id", book.id);
                embedUrl.searchParams.set("printsec", "frontcover");
                embedUrl.searchParams.set("output", "embed");

                readerFrame.src = embedUrl.toString();

                readerTimer = window.setTimeout(() => {
                    if (!readerFrame.hidden) {
                        readerLoading.hidden = true;
                    }
                }, 12000);

                return;
            }

            if (book.previewLink) {
                mostrarMensagemLeitor(
                    "PrÃ©-visualizaÃ§Ã£o disponÃ­vel",
                    "Esta publicaÃ§Ã£o nÃ£o permite a incorporaÃ§Ã£o directa do leitor no portal. Podes consultar a prÃ©-visualizaÃ§Ã£o disponibilizada pela plataforma de origem atravÃ©s do acesso oficial.",
                    book.previewLink
                );

                return;
            }

            mostrarMensagemLeitor(
                "Leitura nÃ£o disponibilizada",
                "Esta publicaÃ§Ã£o nÃ£o apresenta uma prÃ©-visualizaÃ§Ã£o de leitura. Podes consultar as informaÃ§Ãµes bibliogrÃ¡ficas atravÃ©s da ligaÃ§Ã£o disponÃ­vel, quando existir.",
                book.infoLink
            );
        }

        function fecharLeitor() {
            if (!modal.classList.contains("active")) return;

            modal.classList.remove("active");
            modal.setAttribute("aria-hidden", "true");

            reporLeitor();

            document.body.style.overflow = "";

            if (previousFocus && typeof previousFocus.focus === "function") {
                previousFocus.focus();
            }

            previousFocus = null;
        }

        closeButton.addEventListener("click", fecharLeitor);

        modal.addEventListener("click", (event) => {
            if (event.target === modal) fecharLeitor();
        });

        document.addEventListener("keydown", (event) => {
            if (
                event.key === "Escape" &&
                modal.classList.contains("active")
            ) {
                fecharLeitor();
            }
        });


        /* EcrÃ£ inteiro */

        fullscreenButton.addEventListener("click", async () => {
            try {
                if (!document.fullscreenElement) {
                    await modalBody.requestFullscreen();
                } else {
                    await document.exitFullscreen();
                }
            } catch (error) {
                console.warn("NÃ£o foi possÃ­vel activar o ecrÃ£ inteiro.", error);
            }
        });

        document.addEventListener("fullscreenchange", () => {
            const activo = Boolean(document.fullscreenElement);

            fullscreenButton.replaceChildren();

            const icon = criarElemento("i");
            icon.className = activo
                ? "bi bi-fullscreen-exit"
                : "bi bi-arrows-fullscreen";

            icon.setAttribute("aria-hidden", "true");

            fullscreenButton.append(
                icon,
                criarElemento(
                    "span",
                    "digital-action-text",
                    activo ? "Reduzir" : "Ampliar"
                )
            );

            fullscreenButton.setAttribute(
                "aria-label",
                activo ? "Sair do ecrÃ£ inteiro" : "Activar ecrÃ£ inteiro"
            );
        });


        /* Acesso Ã  publicaÃ§Ã£o */

        function obterAcessoLivro(book) {
            const access = book.accessInfo || {};
            const info = book.volumeInfo || {};

            return {
                embeddable: access.embeddable === true,

                previewLink: urlHttpSegura(
                    info.previewLink || access.webReaderLink || ""
                ),

                infoLink: urlHttpSegura(info.infoLink || "")
            };
        }


        /* CartÃµes dos livros */

        function criarCartaoLivro(book) {
            const info = book.volumeInfo || {};
            const access = obterAcessoLivro(book);

            const titulo = info.title || "TÃ­tulo nÃ£o disponÃ­vel";

            const autores = Array.isArray(info.authors) && info.authors.length
                ? info.authors.join(", ")
                : "Autor nÃ£o identificado";

            const card = criarElemento("article", "digital-book");
            const cover = criarElemento("div", "digital-cover");

            const imageUrl = info.imageLinks
                ? urlHttpSegura(
                    info.imageLinks.thumbnail ||
                    info.imageLinks.smallThumbnail ||
                    ""
                )
                : "";

            if (imageUrl) {
                const image = document.createElement("img");

                image.src = imageUrl;
                image.alt = `Capa de ${titulo}`;
                image.loading = "lazy";
                image.decoding = "async";

                image.onerror = () => {
                    image.remove();

                    if (!cover.querySelector(".bi-book")) {
                        const fallback = criarElemento("i");
                        fallback.className = "bi bi-book";
                        fallback.setAttribute("aria-hidden", "true");
                        cover.appendChild(fallback);
                    }
                };

                cover.appendChild(image);

            } else {
                const fallback = criarElemento("i");
                fallback.className = "bi bi-book";
                fallback.setAttribute("aria-hidden", "true");
                cover.appendChild(fallback);
            }

            const label = criarElemento("span", "digital-access-label");

            const labelIcon = criarElemento("i");
            const labelText = document.createElement("span");

            labelIcon.setAttribute("aria-hidden", "true");

            if (access.embeddable) {
                labelIcon.className = "bi bi-book-half";
                labelText.textContent = "Leitura incorporada disponÃ­vel";

            } else if (access.previewLink) {
                labelIcon.className = "bi bi-eye";
                labelText.textContent = "PrÃ©-visualizaÃ§Ã£o externa";

            } else {
                labelIcon.className = "bi bi-info-circle";
                labelText.textContent = "InformaÃ§Ã£o bibliogrÃ¡fica";
            }

            label.append(labelIcon, labelText);

            const title = criarElemento("h3", "", titulo);
            const author = criarElemento("p", "digital-author", autores);

            const description = criarElemento(
                "p",
                "digital-description",
                info.description ||
                    "NÃ£o existe descriÃ§Ã£o disponÃ­vel para esta publicaÃ§Ã£o."
            );

            const actions = criarElemento("div", "digital-book-actions");

            const readButton = criarElemento(
                "button",
                "",
                access.embeddable
                    ? "Ler no portal"
                    : access.previewLink
                        ? "Consultar"
                        : "Ver informaÃ§Ã£o"
            );

            readButton.type = "button";

            const readIcon = criarElemento("i");

            readIcon.className = access.embeddable
                ? "bi bi-book-half"
                : "bi bi-eye";

            readIcon.setAttribute("aria-hidden", "true");

            readButton.prepend(readIcon);

            readButton.addEventListener("click", () => {
                abrirLeitor({
                    id: book.id,
                    title: titulo,
                    embeddable: access.embeddable,
                    previewLink: access.previewLink,
                    infoLink: access.infoLink
                });
            });

            actions.appendChild(readButton);

            if (access.infoLink) {
                const details = criarElemento("a", "secondary", "Detalhes");

                details.href = access.infoLink;
                details.target = "_blank";
                details.rel = "noopener noreferrer";

                const detailsIcon = criarElemento("i");
                detailsIcon.className = "bi bi-box-arrow-up-right";
                detailsIcon.setAttribute("aria-hidden", "true");

                details.prepend(detailsIcon);
                actions.appendChild(details);
            }

            card.append(
                cover,
                label,
                title,
                author,
                description,
                actions
            );

            return card;
        }


        /* Pesquisa */

        async function pesquisarLivros(query) {
            searchSequence += 1;

            const sequenceActual = searchSequence;

            if (activeController) {
                activeController.abort();
            }

            const controller = new AbortController();
            activeController = controller;

            results.replaceChildren();

            if (resultsHeading) resultsHeading.hidden = true;
            if (resultsCount) resultsCount.textContent = "";

            definirPesquisaEmCurso(true);

            definirEstadoPesquisa(
                "A pesquisar publicaÃ§Ãµes. Aguarda um momento...",
                "normal",
                "bi-search"
            );

            try {
                const url = new URL(endpoint, window.location.origin);

                url.searchParams.set("q", query);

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
                        "O servidor devolveu uma resposta que nÃ£o Ã© JSON."
                    );
                }

                if (!response.ok || !data.success) {
                    throw new Error(
                        data.error || "NÃ£o foi possÃ­vel concluir a pesquisa."
                    );
                }

                if (sequenceActual !== searchSequence) return;

                const books = Array.isArray(data.items) ? data.items : [];

                if (!books.length) {
                    definirEstadoPesquisa(
                        "NÃ£o foram encontradas publicaÃ§Ãµes para esta pesquisa. Experimenta outras palavras-chave.",
                        "normal",
                        "bi-search"
                    );

                    return;
                }

                const fragment = document.createDocumentFragment();

                books.forEach((book) => {
                    fragment.appendChild(criarCartaoLivro(book));
                });

                results.appendChild(fragment);

                if (resultsHeading) resultsHeading.hidden = false;

                if (resultsCount) {
                    const total = Number(data.totalItems || books.length);

                    resultsCount.textContent =
                        total.toLocaleString("pt-PT") +
                        " publicaÃ§Ã£o(Ãµes) encontrada(s)";
                }

                definirEstadoPesquisa(
                    `${books.length} resultados apresentados. Selecciona uma publicaÃ§Ã£o para consultar a leitura ou a prÃ©-visualizaÃ§Ã£o disponÃ­vel.`,
                    "success",
                    "bi-check-circle"
                );

            } catch (error) {
                if (error.name === "AbortError") return;
                if (sequenceActual !== searchSequence) return;

                console.error("Erro na pesquisa de livros digitais:", error);

                definirEstadoPesquisa(
                    error.message || "Ocorreu um erro ao pesquisar publicaÃ§Ãµes.",
                    "error",
                    "bi-exclamation-circle"
                );

            } finally {
                if (sequenceActual === searchSequence) {
                    definirPesquisaEmCurso(false);
                    activeController = null;
                }
            }
        }


        /* FormulÃ¡rio de pesquisa */

        form.addEventListener("submit", (event) => {
            event.preventDefault();

            const query = input.value.trim();

            if (query.length < 2) {
                definirEstadoPesquisa(
                    "Introduz pelo menos dois caracteres para pesquisar.",
                    "error",
                    "bi-exclamation-circle"
                );

                input.focus();
                return;
            }

            if (query.length > 150) {
                definirEstadoPesquisa(
                    "A pesquisa nÃ£o pode ultrapassar 150 caracteres.",
                    "error",
                    "bi-exclamation-circle"
                );

                input.focus();
                return;
            }

            pesquisarLivros(query);
        });


        /* SugestÃµes por curso */

        page.querySelectorAll(
            ".digital-course-chip[data-query], .digital-suggestions button[data-query]"
        ).forEach((button) => {
            button.addEventListener("click", () => {
                const query = button.dataset.query?.trim();

                if (!query) return;

                input.value = query;
                pesquisarLivros(query);
            });
        });

    }


    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            iniciarBibliotecaDigital,
            { once: true }
        );
    } else {
        iniciarBibliotecaDigital();
    }

})();


/* ==========================================================
   FICHA DE EMPRÃ‰STIMO â€” EXPORTAÃ‡ÃƒO PDF
   Uma Ãºnica implementaÃ§Ã£o para evitar duplicaÃ§Ã£o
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
            alert("NÃ£o foi possÃ­vel localizar a ficha do emprÃ©stimo.");
            return;
        }

        if (typeof window.html2canvas !== "function") {
            alert(
                "A biblioteca de captura da pÃ¡gina nÃ£o foi carregada. Verifique a ligaÃ§Ã£o Ã  Internet."
            );
            return;
        }

        const jsPDF = window.jspdf?.jsPDF || window.jsPDF;

        if (typeof jsPDF !== "function") {
            alert(
                "A biblioteca de geraÃ§Ã£o de PDF nÃ£o foi carregada. Actualize a pÃ¡gina e tente novamente."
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
                    "NÃ£o foi possÃ­vel capturar o conteÃºdo da ficha."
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
                "NÃ£o foi possÃ­vel gerar o PDF. Verifique se as fotografias e os recursos da pÃ¡gina estÃ£o acessÃ­veis e tente novamente."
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
   DETALHES DE MULTAS â€” COPIAR IBAN E REFERÃŠNCIA
========================================================== */

(() => {
    "use strict";

    async function copiarTexto(texto) {
        if (!texto) {
            throw new Error("NÃ£o existe conteÃºdo para copiar.");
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
            throw new Error("NÃ£o foi possÃ­vel copiar o conteÃºdo.");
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
   MODAL DE CONFIRMAÃ‡ÃƒO DE PAGAMENTO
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



/* =========================================================
   BIBLIOTECA DIGITAL ISPM
   Pesquisa, resultados e leitor Google Books
   ========================================================= */

(() => {
  "use strict";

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
      console.error("Biblioteca Digital: faltam elementos necessÃ¡rios.");
      page.dataset.initialized = "false";
      return;
    }

    let controller = null;
    let requestId = 0;
    let previousBodyOverflow = "";
    let readerTimer = null;
    let lastFocusedElement = null;

    /* ELEMENTOS HTML */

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

    /* VALIDAÃ‡ÃƒO DE URL */

    function safeUrl(value) {
      if (!value || typeof value !== "string") {
        return "";
      }

      try {
        const url = new URL(value.trim());

        if (url.protocol !== "https:") {
          return "";
        }

        return url.href;
      } catch {
        return "";
      }
    }

    /* INFORMAÃ‡ÃƒO DE LEITURA */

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
        externalUrl: readerUrl || pdfUrl,
        label: isPdf
          ? "PDF disponÃ­vel"
          : "PrÃ©-visualizaÃ§Ã£o online",
        icon: isPdf
          ? "bi bi-file-earmark-pdf"
          : "bi bi-book-half"
      };
    }

    /* CAPAS DOS LIVROS */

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

    /* ESTADO DA PESQUISA */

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
        buttonText.textContent = value ? "A pesquisar..." : "Pesquisar";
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

    /* CARTÃ•ES DOS LIVROS */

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
          info.title || "TÃ­tulo nÃ£o disponÃ­vel"
        )
      );

      const authors = Array.isArray(info.authors)
        ? info.authors.join(", ")
        : "Autor nÃ£o identificado";

      content.appendChild(
        createElement("p", "digital-book-authors", authors)
      );

      const metadata = [];

      if (info.publishedDate) {
        metadata.push("Publicado em " + info.publishedDate);
      }

      if (info.publisher) {
        metadata.push(info.publisher);
      }

      if (metadata.length) {
        content.appendChild(
          createElement(
            "p",
            "digital-book-meta",
            metadata.join(" Â· ")
          )
        );
      }

      if (info.description) {
        const description = String(info.description)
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

      const readButton = createElement("button", "digital-read-button");
      readButton.type = "button";
      readButton.appendChild(createIcon("bi bi-book-open"));
      readButton.appendChild(document.createTextNode(" Ler livro"));

      readButton.addEventListener("click", () => {
        openReader(info.title || "Leitura digital", reading);
      });

      content.appendChild(readButton);
      card.appendChild(content);

      return card;
    }

    /* LEITOR INCORPORADO */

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

      readerFallbackLink.href = reading.externalUrl || "#";
      externalPreview.href = reading.externalUrl || "#";
      externalPreview.hidden = !reading.externalUrl;

      readerFrame.onload = null;
      readerFrame.onerror = null;
      readerFrame.removeAttribute("src");

      previousBodyOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";

      readerModal.classList.add("is-open");
      readerModal.setAttribute("aria-hidden", "false");

      readerFrame.onload = () => {
        clearTimeout(readerTimer);
        readerLoading.hidden = true;
      };

      readerFrame.onerror = () => {
        clearTimeout(readerTimer);

        showReaderMessage(
          "NÃ£o foi possÃ­vel carregar o livro",
          "O visualizador do Google Books nÃ£o conseguiu carregar esta publicaÃ§Ã£o. Podes tentar novamente mais tarde."
        );
      };

      readerFrame.src = reading.embeddedUrl;

      readerTimer = setTimeout(() => {
        if (!readerLoading.hidden) {
          showReaderMessage(
            "O livro estÃ¡ a demorar a carregar",
            "O Google Books nÃ£o respondeu dentro do tempo esperado. Verifica a ligaÃ§Ã£o ou utiliza a opÃ§Ã£o de consulta alternativa."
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

    /* PESQUISA */

    async function searchBooks(query) {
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
          "A pesquisa nÃ£o pode ultrapassar 150 caracteres.",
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
        "A procurar publicaÃ§Ãµes disponÃ­veis no Google Books...",
        "loading"
      );

      try {
        const url = new URL(searchUrl, window.location.origin);
        url.searchParams.set("q", cleaned);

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
          throw new Error("O servidor devolveu uma resposta invÃ¡lida.");
        }

        if (currentRequest !== requestId) {
          return;
        }

        if (!response.ok || !data.success) {
          throw new Error(
            data.error || "NÃ£o foi possÃ­vel efectuar a pesquisa."
          );
        }

        const books = Array.isArray(data.items) ? data.items : [];

        const readableBooks = books.filter(book => {
          return getReadingInformation(book) !== null;
        });

        if (!readableBooks.length) {
          showStatus(
            "Nenhuma publicaÃ§Ã£o disponÃ­vel",
            "NÃ£o foram encontrados livros com possibilidade de leitura online. Experimenta outro tÃ­tulo, autor ou assunto."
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
            "Nenhum livro disponÃ­vel",
            "NÃ£o foi possÃ­vel apresentar publicaÃ§Ãµes nesta pesquisa."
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
          "NÃ£o foi possÃ­vel pesquisar",
          error.message || "Verifica a ligaÃ§Ã£o e tenta novamente.",
          "error"
        );

      } finally {
        if (currentRequest === requestId) {
          setSearching(false);
        }
      }
    }

    /* FORMULÃRIO DE PESQUISA */

    form.addEventListener("submit", event => {
      event.preventDefault();
      searchBooks(input.value);
    });

    /* PESQUISA POR CURSO */

    page.querySelectorAll(".digital-course-chip[data-query]").forEach(button => {
      button.addEventListener("click", () => {
        input.value = button.dataset.query || "";
        searchBooks(input.value);

        page.querySelector("#digitalSearchSection")?.scrollIntoView({
          behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
            ? "auto"
            : "smooth",
          block: "start"
        });
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initDigitalLibrary);
  } else {
    initDigitalLibrary();
  }
})();




/* ==========================================================
   NAVBAR ISPM â€” COMPORTAMENTO DE ROLAGEM
   ========================================================== */
(function () {
    "use strict";

    function iniciarNavbarCompacta() {
        const header = document.querySelector(".site-header");

        if (!header || header.dataset.scrollBehaviorBound === "true") {
            return;
        }

        header.dataset.scrollBehaviorBound = "true";

        let agendado = false;

        function actualizarEstado() {
            const deslocamento = window.scrollY || document.documentElement.scrollTop || 0;

            header.classList.toggle("is-compact", deslocamento > 45);

            agendado = false;
        }

        window.addEventListener("scroll", function () {
            if (agendado) return;

            agendado = true;

            window.requestAnimationFrame(actualizarEstado);
        }, { passive: true });

        actualizarEstado();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciarNavbarCompacta, { once: true });
    } else {
        iniciarNavbarCompacta();
    }
})();


    /* ======================================================
       6.1. PRÉ-VISUALIZAÇÃO DA FOTOGRAFIA
            NOS FORMULÁRIOS ADMINISTRATIVOS
    ====================================================== */

    const fotoAdminInput = $("#id_foto_upload");
    const fotoAdminPreview = $("#fotoAdminPreview");
    const fotoAdminInicial = $("#fotoAdminInicial");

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
                    "Formato inválido. Seleccione uma imagem JPG, PNG ou WEBP."
                );

                fotoAdminInput.value = "";
                return;
            }

            if (ficheiro.size > tamanhoMaximo) {
                alert(
                    "A fotografia não pode ultrapassar 5 MB."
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
