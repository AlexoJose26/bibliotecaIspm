
"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const seleccionar = (selector, contexto = document) =>
        contexto.querySelector(selector);

    const seleccionarTodos = (selector, contexto = document) =>
        Array.from(contexto.querySelectorAll(selector));

    const elementoValido = (elemento) =>
        elemento instanceof HTMLElement;

    function definirTexto(elemento, texto) {
        if (elemento) {
            elemento.textContent = texto;
        }
    }

    function definirEstadoBotao(botao, estado, texto = "") {
        if (!botao) return;

        botao.disabled = estado;
        botao.setAttribute("aria-busy", estado ? "true" : "false");

        if (texto) {
            if (botao instanceof HTMLInputElement) {
                botao.value = texto;
            } else {
                botao.textContent = texto;
            }
        }
    }


    let modalConfirmacao = null;
    let resolverConfirmacao = null;
    let elementoComFocoAnterior = null;

    function criarModalConfirmacao() {

        if (modalConfirmacao) {
            return modalConfirmacao;
        }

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
                tabindex="-1"
            >
                <div class="portal-confirm-icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" fill="none">
                        <path
                            d="M12 8V12"
                            stroke="currentColor"
                            stroke-width="1.8"
                            stroke-linecap="round"
                        />
                        <path
                            d="M12 16H12.01"
                            stroke="currentColor"
                            stroke-width="2.4"
                            stroke-linecap="round"
                        />
                        <path
                            d="M10.3 3.8L2.8 17.1C2.1 18.4 3 20 4.5 20H19.5C21 20 21.9 18.4 21.2 17.1L13.7 3.8C12.9 2.4 11.1 2.4 10.3 3.8Z"
                            stroke="currentColor"
                            stroke-width="1.6"
                            stroke-linejoin="round"
                        />
                    </svg>
                </div>

                <div class="portal-confirm-content">
                    <h2 id="portalConfirmTitle">
                        Confirmar operação
                    </h2>

                    <p id="portalConfirmMessage">
                        Tem a certeza de que pretende continuar?
                    </p>
                </div>

                <div class="portal-confirm-actions">
                    <button
                        type="button"
                        class="portal-confirm-cancel"
                        data-confirm-cancel
                    >
                        Cancelar
                    </button>

                    <button
                        type="button"
                        class="portal-confirm-accept"
                        data-confirm-accept
                    >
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
                transition: background .2s ease, border-color .2s ease;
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

            .portal-confirm-modal.is-danger .portal-confirm-accept:hover {
                background: #922727;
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

                .portal-confirm-actions button {
                    transition: none;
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

        modalConfirmacao.classList.remove("is-visible");
        modalConfirmacao.classList.remove("is-danger");

        modalConfirmacao.setAttribute("aria-hidden", "true");

        document.body.classList.remove("portal-confirm-open");

        const resolver = resolverConfirmacao;

        resolverConfirmacao = null;

        if (resolver) {
            resolver(resultado);
        }

        if (
            elementoComFocoAnterior &&
            document.contains(elementoComFocoAnterior)
        ) {
            elementoComFocoAnterior.focus();
        }

        elementoComFocoAnterior = null;
    }


    function confirmarOperacao({
        titulo = "Confirmar operação",
        mensagem = "Tem a certeza de que pretende continuar?",
        textoConfirmar = "Confirmar",
        textoCancelar = "Cancelar",
        perigo = false
    } = {}) {

        const modal = criarModalConfirmacao();

        if (resolverConfirmacao) {
            return Promise.resolve(false);
        }

        const tituloElemento = seleccionar(
            "#portalConfirmTitle",
            modal
        );

        const mensagemElemento = seleccionar(
            "#portalConfirmMessage",
            modal
        );

        const botaoConfirmar = seleccionar(
            "[data-confirm-accept]",
            modal
        );

        const botaoCancelar = seleccionar(
            "[data-confirm-cancel]",
            modal
        );

        definirTexto(tituloElemento, titulo);
        definirTexto(mensagemElemento, mensagem);
        definirTexto(botaoConfirmar, textoConfirmar);
        definirTexto(botaoCancelar, textoCancelar);

        modal.classList.toggle("is-danger", perigo);

        elementoComFocoAnterior = document.activeElement;

        modal.classList.add("is-visible");
        modal.setAttribute("aria-hidden", "false");

        document.body.classList.add("portal-confirm-open");

        window.requestAnimationFrame(() => {
            botaoConfirmar.focus();
        });

        return new Promise((resolver) => {

            resolverConfirmacao = resolver;

            botaoConfirmar.onclick = () => {
                fecharModalConfirmacao(true);
            };

            botaoCancelar.onclick = () => {
                fecharModalConfirmacao(false);
            };

            const overlay = seleccionar(
                ".portal-confirm-overlay",
                modal
            );

            overlay.onclick = () => {
                fecharModalConfirmacao(false);
            };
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

            const botaoConfirmar = seleccionar(
                "[data-confirm-accept]",
                modalConfirmacao
            );

            const botaoCancelar = seleccionar(
                "[data-confirm-cancel]",
                modalConfirmacao
            );

            if (
                event.shiftKey &&
                document.activeElement === botaoCancelar
            ) {
                event.preventDefault();
                botaoConfirmar.focus();

            } else if (
                !event.shiftKey &&
                document.activeElement === botaoConfirmar
            ) {
                event.preventDefault();
                botaoCancelar.focus();
            }
        }
    });



    document.addEventListener("submit", async (event) => {

        const formulario = event.target;

        if (!elementoValido(formulario)) return;

        if (
            !formulario.matches(
                "form[data-confirm], form.reserva-form-cancelar"
            )
        ) {
            return;
        }

        if (formulario.dataset.confirmed === "true") {
            delete formulario.dataset.confirmed;
            return;
        }

        event.preventDefault();

        if (formulario.dataset.confirmProcessing === "true") {
            return;
        }

        formulario.dataset.confirmProcessing = "true";

        const submitter = event.submitter;

        const titulo =
            formulario.dataset.confirmTitle ||
            "Confirmar operação";

        const mensagem =
            formulario.dataset.confirm ||
            "Tem a certeza de que pretende continuar?";

        const textoConfirmar =
            formulario.dataset.confirmButton ||
            "Confirmar";

        const textoCancelar =
            formulario.dataset.confirmCancel ||
            "Cancelar";

        const perigo =
            formulario.dataset.confirmVariant === "danger" ||
            formulario.classList.contains("reserva-form-cancelar");

        try {

            const confirmado = await confirmarOperacao({
                titulo,
                mensagem,
                textoConfirmar,
                textoCancelar,
                perigo
            });

            if (!confirmado) {
                return;
            }

            formulario.dataset.confirmed = "true";

            if (submitter) {
                formulario.requestSubmit(submitter);
            } else {
                formulario.requestSubmit();
            }

        } catch (erro) {

            console.error(
                "Erro ao confirmar a operação:",
                erro
            );

        } finally {

            delete formulario.dataset.confirmProcessing;
        }

    }, true);


    const menuToggle = seleccionar("#menuToggle");
    const sidebar = seleccionar("#siteSidebar");
    const sidebarClose = seleccionar("#sidebarClose");
    const sidebarOverlay = seleccionar("#sidebarOverlay");

    function menuEstaAberto() {
        return document.body.classList.contains("menu-open");
    }

    function abrirMenu() {
        if (!menuToggle || !sidebar || !sidebarOverlay) return;

        document.body.classList.add("menu-open");

        menuToggle.setAttribute("aria-expanded", "true");
        menuToggle.setAttribute("aria-label", "Fechar menu");

        sidebar.setAttribute("aria-hidden", "false");
        sidebarOverlay.setAttribute("aria-hidden", "false");

        if (sidebarClose) {
            window.requestAnimationFrame(() => sidebarClose.focus());
        }
    }

    function fecharMenu(devolverFoco = true) {
        if (!menuToggle || !sidebar) return;

        document.body.classList.remove("menu-open");

        menuToggle.setAttribute("aria-expanded", "false");
        menuToggle.setAttribute("aria-label", "Abrir menu");

        sidebar.setAttribute("aria-hidden", "true");

        if (sidebarOverlay) {
            sidebarOverlay.setAttribute("aria-hidden", "true");
        }

        if (devolverFoco) {
            menuToggle.focus();
        }
    }

    if (menuToggle && sidebar && sidebarOverlay) {

        menuToggle.setAttribute("aria-expanded", "false");
        menuToggle.setAttribute("aria-controls", "siteSidebar");
        sidebar.setAttribute("aria-hidden", "true");
        sidebarOverlay.setAttribute("aria-hidden", "true");

        menuToggle.addEventListener("click", () => {
            menuEstaAberto() ? fecharMenu() : abrirMenu();
        });

        sidebarClose?.addEventListener("click", () => {
            fecharMenu();
        });

        sidebarOverlay.addEventListener("click", () => {
            fecharMenu();
        });

        seleccionarTodos("a", sidebar).forEach((link) => {
            link.addEventListener("click", () => {
                fecharMenu(false);
            });
        });

        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape" && menuEstaAberto()) {
                fecharMenu();
            }
        });
    }



    const elementosData = seleccionarTodos(
        ".header-date, #headerDate"
    );

    const elementosHora = seleccionarTodos(
        ".header-time, #headerTime"
    );

    function obterPartesDataHora() {

        const agora = new Date();

        const partesData = new Intl.DateTimeFormat("pt-PT", {
            timeZone: "Africa/Luanda",
            weekday: "short",
            day: "2-digit",
            month: "short"
        }).formatToParts(agora);

        const partesHora = new Intl.DateTimeFormat("pt-PT", {
            timeZone: "Africa/Luanda",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false
        }).formatToParts(agora);

        const obterValor = (partes, tipo) =>
            partes.find((parte) => parte.type === tipo)?.value || "";

        const diaSemana = obterValor(partesData, "weekday")
            .replace(/\.$/, "");

        const dia = obterValor(partesData, "day");

        const mes = obterValor(partesData, "month")
            .replace(/\.$/, "");

        const hora = obterValor(partesHora, "hour");
        const minuto = obterValor(partesHora, "minute");

        return {
            data: `${diaSemana}, ${dia} ${mes}`,
            hora: `${hora}:${minuto}`
        };
    }

    function actualizarDataHora() {

        try {

            const valores = obterPartesDataHora();

            elementosData.forEach((elemento) => {
                definirTexto(elemento, valores.data);
            });

            elementosHora.forEach((elemento) => {
                definirTexto(elemento, valores.hora);
            });

        } catch (erro) {
            console.error("Erro ao actualizar o relógio:", erro);
        }
    }

    actualizarDataHora();

    if (elementosData.length || elementosHora.length) {
        window.setInterval(actualizarDataHora, 30000);
    }


    function verificarLargura() {

        if (
            window.innerWidth > 1050 &&
            menuEstaAberto()
        ) {
            fecharMenu(false);
        }
    }

    window.addEventListener("resize", verificarLargura);


    const yearElement = seleccionar("[data-current-year]");

    if (yearElement) {
        yearElement.textContent = String(new Date().getFullYear());
    }


    const fotoInput = seleccionar(
        '.perfil-editor input[name="foto_upload"], ' +
        '.perfil-editor-input-ficheiro'
    );

    const avatar = seleccionar(".perfil-editor-avatar");

    const avatarImagem = avatar
        ? seleccionar("img", avatar)
        : null;

    const avatarInicial = seleccionar(
        ".perfil-editor-avatar-inicial"
    );

    const removerFoto = seleccionar(
        '.perfil-editor input[name="remover_foto"], ' +
        '.perfil-editor-remover-foto input[name="remover_foto"]'
    );

    const fotografiaOriginal = avatarImagem?.src || "";

    let fotografiaTemporaria = null;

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

        if (avatarImagem) {
            avatarImagem.style.display = "none";
        }

        if (avatarInicial) {
            avatarInicial.style.display = "flex";
        }
    }

    function libertarFotografiaTemporaria() {

        if (fotografiaTemporaria) {
            URL.revokeObjectURL(fotografiaTemporaria);
            fotografiaTemporaria = null;
        }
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

                window.alert(
                    "Formato inválido. Seleccione uma imagem JPG, PNG ou WEBP."
                );

                fotoInput.value = "";
                return;
            }

            if (ficheiro.size > tamanhoMaximo) {

                window.alert(
                    "A fotografia não pode ultrapassar 5 MB."
                );

                fotoInput.value = "";
                return;
            }

            try {

                libertarFotografiaTemporaria();

                fotografiaTemporaria = URL.createObjectURL(ficheiro);

                mostrarImagem(fotografiaTemporaria);

                if (removerFoto) {
                    removerFoto.checked = false;
                }

            } catch (erro) {

                console.error(
                    "Erro na pré-visualização da fotografia:",
                    erro
                );

                window.alert(
                    "Não foi possível apresentar a pré-visualização da fotografia."
                );

                fotoInput.value = "";
            }
        });
    }


    if (removerFoto) {

        removerFoto.addEventListener("change", () => {

            if (removerFoto.checked) {

                mostrarInicial();

                if (fotoInput) {
                    fotoInput.value = "";
                }

                libertarFotografiaTemporaria();

            } else if (fotografiaOriginal) {

                mostrarImagem(fotografiaOriginal);

            } else {

                mostrarInicial();
            }
        });
    }


    const perfilForm = seleccionar(".perfil-editor-form");

    if (perfilForm) {

        const botaoGuardar = seleccionar(
            'button[type="submit"], input[type="submit"]',
            perfilForm
        );

        perfilForm.addEventListener("submit", () => {

            if (!perfilForm.checkValidity()) return;

            if (botaoGuardar) {

                definirEstadoBotao(
                    botaoGuardar,
                    true,
                    "A guardar..."
                );

                botaoGuardar.classList.add("is-loading");

                botaoGuardar.setAttribute(
                    "aria-label",
                    "A guardar as alterações"
                );
            }
        });
    }


    const formularioFiltros = seleccionar("#reservaFiltrosForm");
    const campoPesquisa = seleccionar("#reservaPesquisa");
    const filtroEstado = seleccionar("#reservaFiltroEstado");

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


    const campoObservacoes = seleccionar("#observacoes");
    const contadorCaracteres = seleccionar("#reservaCaracteres");

    if (campoObservacoes && contadorCaracteres) {

        function actualizarContador() {

            const total = campoObservacoes.value.length;

            definirTexto(contadorCaracteres, `${total}/255`);

            contadorCaracteres.classList.toggle(
                "reserva-contador-limite",
                total >= 255
            );
        }

        campoObservacoes.addEventListener(
            "input",
            actualizarContador
        );

        actualizarContador();
    }


    const reservaForm = seleccionar("#reservaForm");
    const botaoReserva = seleccionar("#reservaSubmitBtn");

    if (reservaForm) {

        reservaForm.addEventListener("submit", () => {

            if (!reservaForm.checkValidity()) return;

            if (botaoReserva) {

                definirEstadoBotao(
                    botaoReserva,
                    true,
                    "A processar..."
                );
            }
        });
    }


    const headerUserToggle = seleccionar("#headerUserToggle");
    const headerUserDropdown = seleccionar("#headerUserDropdown");

    if (headerUserToggle && headerUserDropdown) {

        function abrirDropdownUtilizador() {

            headerUserDropdown.classList.add("is-open");

            headerUserDropdown.setAttribute(
                "aria-hidden",
                "false"
            );

            headerUserToggle.setAttribute(
                "aria-expanded",
                "true"
            );
        }

        function fecharDropdownUtilizador(devolverFoco = false) {

            headerUserDropdown.classList.remove("is-open");

            headerUserDropdown.setAttribute(
                "aria-hidden",
                "true"
            );

            headerUserToggle.setAttribute(
                "aria-expanded",
                "false"
            );

            if (devolverFoco) {
                headerUserToggle.focus();
            }
        }

        headerUserToggle.addEventListener("click", (event) => {

            event.stopPropagation();

            const aberto =
                headerUserDropdown.classList.contains("is-open");

            if (aberto) {
                fecharDropdownUtilizador();
            } else {
                abrirDropdownUtilizador();
            }
        });

        document.addEventListener("click", (event) => {

            if (
                !headerUserDropdown.contains(event.target) &&
                !headerUserToggle.contains(event.target)
            ) {
                fecharDropdownUtilizador();
            }
        });

        document.addEventListener("keydown", (event) => {

            if (
                event.key === "Escape" &&
                headerUserDropdown.classList.contains("is-open")
            ) {
                fecharDropdownUtilizador(true);
            }
        });

        headerUserDropdown.querySelectorAll("a").forEach((link) => {

            link.addEventListener("click", () => {
                fecharDropdownUtilizador(false);
            });
        });

        headerUserDropdown.setAttribute("aria-hidden", "true");
    }



    const notificationsToggle = seleccionar("#notificationsToggle");
    const notificationsPopover = seleccionar("#notificationsPopover");
    const notificationsClose = seleccionar("#notificationsClose");

    if (notificationsToggle && notificationsPopover) {

        let actualizacaoEmCurso = false;
        let intervaloNotificacoes = null;

        const INTERVALO_ACTUALIZACAO = 20000;

        notificationsToggle.setAttribute(
            "aria-expanded",
            notificationsPopover.classList.contains("is-open")
                ? "true"
                : "false"
        );

        notificationsPopover.setAttribute(
            "aria-hidden",
            notificationsPopover.classList.contains("is-open")
                ? "false"
                : "true"
        );


        function actualizarContador(quantidade) {

            const total = Math.max(
                0,
                Number.parseInt(quantidade, 10) || 0
            );

            let badge = seleccionar("#notificationsBadge");

            if (total === 0) {

                badge?.remove();

                notificationsToggle.setAttribute(
                    "aria-label",
                    "Notificações"
                );

                return;
            }

            if (!badge) {

                badge = document.createElement("span");

                badge.id = "notificationsBadge";
                badge.className = "notification-badge";

                notificationsToggle.appendChild(badge);
            }

            badge.textContent = total > 99
                ? "99+"
                : String(total);

            badge.setAttribute(
                "aria-label",
                `${total} notificações não lidas`
            );

            notificationsToggle.setAttribute(
                "aria-label",
                `Notificações: ${total} não lidas`
            );
        }


        function abrirNotificacoes() {

            notificationsPopover.classList.add("is-open");

            notificationsPopover.setAttribute(
                "aria-hidden",
                "false"
            );

            notificationsToggle.setAttribute(
                "aria-expanded",
                "true"
            );

            actualizarNotificacoes();
        }

        function fecharNotificacoes(devolverFoco = false) {

            notificationsPopover.classList.remove("is-open");

            notificationsPopover.setAttribute(
                "aria-hidden",
                "true"
            );

            notificationsToggle.setAttribute(
                "aria-expanded",
                "false"
            );

            if (devolverFoco) {
                notificationsToggle.focus();
            }
        }

        function alternarNotificacoes() {

            if (notificationsPopover.classList.contains("is-open")) {
                fecharNotificacoes();
            } else {
                abrirNotificacoes();
            }
        }

        notificationsToggle.addEventListener("click", (event) => {

            event.stopPropagation();
            alternarNotificacoes();
        });

        notificationsClose?.addEventListener("click", () => {
            fecharNotificacoes(true);
        });

        document.addEventListener("click", (event) => {

            if (
                notificationsPopover.classList.contains("is-open") &&
                !notificationsPopover.contains(event.target) &&
                !notificationsToggle.contains(event.target)
            ) {
                fecharNotificacoes();
            }
        });

        document.addEventListener("keydown", (event) => {

            if (
                event.key === "Escape" &&
                notificationsPopover.classList.contains("is-open")
            ) {
                fecharNotificacoes(true);
            }
        });


        function obterCSRFToken(formulario = null) {

            const tokenFormulario = formulario
                ? seleccionar(
                    'input[name="csrfmiddlewaretoken"]',
                    formulario
                )?.value
                : null;

            if (tokenFormulario) {
                return tokenFormulario;
            }

            const cookie = document.cookie
                .split("; ")
                .find((item) => item.startsWith("csrftoken="));

            if (cookie) {

                return decodeURIComponent(
                    cookie.substring("csrftoken=".length)
                );
            }

            return seleccionar(
                'meta[name="csrf-token"]'
            )?.content || "";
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

            seleccionar(
                ".notification-unread-indicator",
                cartao
            )?.remove();

            seleccionar(
                ".notification-mark-form",
                cartao
            )?.remove();

            seleccionarTodos(
                "[data-mark-read-url]",
                cartao
            ).forEach((elemento) => {
                elemento.removeAttribute("data-mark-read-url");
            });
        }


        document.addEventListener("submit", async (event) => {

            if (!elementoValido(event.target)) return;

            const formulario = event.target.closest(
                ".notification-mark-form"
            );

            if (!formulario) return;

            event.preventDefault();

            if (formulario.dataset.processing === "true") return;

            formulario.dataset.processing = "true";

            const botao = seleccionar("button", formulario);

            const cartao = formulario.closest(
                ".notification-card"
            );

            definirEstadoBotao(botao, true);

            try {

                const resultado = await enviarFormularioAjax(formulario);

                if (resultado.success) {

                    marcarCartaoComoLido(cartao);

                    actualizarContador(
                        resultado.nao_lidas ?? 0
                    );

                } else {

                    definirEstadoBotao(botao, false);
                    delete formulario.dataset.processing;
                }

            } catch (erro) {

                console.error(
                    "Erro ao marcar a notificação como lida:",
                    erro
                );

                definirEstadoBotao(botao, false);
                delete formulario.dataset.processing;
            }
        });


        document.addEventListener("submit", async (event) => {

            if (!elementoValido(event.target)) return;

            const formulario = event.target.closest(
                "#notificationsMarkAllForm"
            );

            if (!formulario) return;

            event.preventDefault();

            if (formulario.dataset.processing === "true") return;

            formulario.dataset.processing = "true";

            const botao = seleccionar("button", formulario);

            definirEstadoBotao(botao, true, "A actualizar...");

            try {

                const resultado = await enviarFormularioAjax(formulario);

                if (resultado.success) {

                    seleccionarTodos(
                        "#notificationsList .notification-card"
                    ).forEach(marcarCartaoComoLido);

                    formulario.remove();

                    actualizarContador(
                        resultado.nao_lidas ?? 0
                    );

                } else {

                    definirEstadoBotao(
                        botao,
                        false,
                        "Marcar todas como lidas"
                    );

                    delete formulario.dataset.processing;
                }

            } catch (erro) {

                console.error(
                    "Erro ao marcar todas as notificações como lidas:",
                    erro
                );

                definirEstadoBotao(
                    botao,
                    false,
                    "Marcar todas como lidas"
                );

                delete formulario.dataset.processing;
            }
        });


        document.addEventListener("click", async (event) => {

            if (!elementoValido(event.target)) return;

            const link = event.target.closest(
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
                ? seleccionar(".notification-mark-form", cartao)
                : null;

            link.setAttribute("aria-disabled", "true");

            try {

                const resultado = await enviarPedidoIndividual(
                    url,
                    formulario
                );

                if (resultado.success) {

                    marcarCartaoComoLido(cartao);

                    actualizarContador(
                        resultado.nao_lidas ?? 0
                    );
                }

            } catch (erro) {

                console.error(
                    "Não foi possível actualizar a notificação:",
                    erro
                );

            } finally {

                window.location.assign(destino);
            }
        });



        async function actualizarNotificacoes() {

            const refreshUrl =
                notificationsPopover.dataset.refreshUrl;

            if (!refreshUrl) return;

            if (actualizacaoEmCurso || document.hidden) return;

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
                        `Falha ao actualizar notificações: ${resposta.status}.`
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

                const novaToolbar = documento.querySelector(
                    ".notifications-toolbar"
                );

                const novaLista = documento.querySelector(
                    "#notificationsList"
                );

                const toolbarActual = notificationsPopover.querySelector(
                    ".notifications-toolbar"
                );

                const listaActual = notificationsPopover.querySelector(
                    "#notificationsList"
                );

                if (novaToolbar && toolbarActual) {
                    toolbarActual.innerHTML = novaToolbar.innerHTML;
                }

                if (novaLista && listaActual) {
                    listaActual.innerHTML = novaLista.innerHTML;
                }

                actualizarContador(
                    resultado.nao_lidas ?? 0
                );

            } catch (erro) {

                console.error(
                    "Erro na actualização automática das notificações:",
                    erro
                );

            } finally {

                actualizacaoEmCurso = false;
            }
        }



        intervaloNotificacoes = window.setInterval(() => {

            if (!document.hidden) {
                actualizarNotificacoes();
            }

        }, INTERVALO_ACTUALIZACAO);



        document.addEventListener("visibilitychange", () => {

            if (!document.hidden) {
                actualizarNotificacoes();
            }
        });



        const badgeInicial = seleccionar("#notificationsBadge");

        if (badgeInicial) {

            const valorInicial = Number.parseInt(
                badgeInicial.textContent.replace("+", "").trim(),
                10
            );

            actualizarContador(
                Number.isNaN(valorInicial) ? 0 : valorInicial
            );
        }


        window.addEventListener("pagehide", () => {

            if (intervaloNotificacoes !== null) {
                window.clearInterval(intervaloNotificacoes);
            }
        });
    }

});


/* ======================================================
   BIBLIOTECA DIGITAL ISPM
====================================================== */

(() => {
  "use strict";

  function initDigitalLibrary() {
    const page = document.querySelector(".digital-page");

    if (!page || page.dataset.initialized === "true") {
      return;
    }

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
      !form ||
      !input ||
      !searchButton ||
      !results ||
      !statusBox ||
      !modal ||
      !modalBody ||
      !readerTitle ||
      !readerFrame ||
      !readerLoading ||
      !readerMessage ||
      !readerMessageTitle ||
      !readerMessageText ||
      !externalPreview ||
      !closeButton ||
      !fullscreenButton
    ) {
      console.error(
        "Biblioteca Digital: não foi possível encontrar todos os elementos necessários no template."
      );
      return;
    }

    page.dataset.initialized = "true";

    const endpoint =
      page.dataset.searchUrl ||
      window.digitalSearchUrl ||
      "/livros-digitais/pesquisar/";

    const heroIntervalTime = 6500;
    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    );

    let activeController = null;
    let searchSequence = 0;
    let previousFocus = null;
    let readerTimer = null;
    let heroInterval = null;
    let currentSlide = 0;

    /* ==================================================
       ELEMENTOS HTML
    ================================================== */

    function createElement(tag, className = "", text = null) {
      const element = document.createElement(tag);

      if (className) {
        element.className = className;
      }

      if (text !== null && text !== undefined) {
        element.textContent = text;
      }

      return element;
    }

    /* ==================================================
       CARROSSEL
    ================================================== */

    function showHeroSlide(index) {
      if (!heroSlides.length) {
        return;
      }

      currentSlide =
        (index + heroSlides.length) % heroSlides.length;

      heroSlides.forEach((slide, slideIndex) => {
        const active = slideIndex === currentSlide;

        slide.hidden = !active;
        slide.classList.toggle("active", active);
      });

      heroIndicators.forEach((button, buttonIndex) => {
        const active = buttonIndex === currentSlide;

        button.classList.toggle("active", active);

        if (active) {
          button.setAttribute("aria-current", "true");
        } else {
          button.removeAttribute("aria-current");
        }
      });
    }

    function stopHeroRotation() {
      if (heroInterval !== null) {
        window.clearInterval(heroInterval);
        heroInterval = null;
      }
    }

    function startHeroRotation() {
      stopHeroRotation();

      if (
        reducedMotion.matches ||
        heroSlides.length < 2 ||
        document.hidden
      ) {
        return;
      }

      heroInterval = window.setInterval(() => {
        showHeroSlide(currentSlide + 1);
      }, heroIntervalTime);
    }

    function changeHeroSlide(index) {
      showHeroSlide(index);
      startHeroRotation();
    }

    heroIndicators.forEach(button => {
      button.addEventListener("click", () => {
        const index = Number(button.dataset.slide);

        if (!Number.isInteger(index)) {
          return;
        }

        changeHeroSlide(index);
      });
    });

    heroPrevious?.addEventListener("click", () => {
      changeHeroSlide(currentSlide - 1);
    });

    heroNext?.addEventListener("click", () => {
      changeHeroSlide(currentSlide + 1);
    });

    if (hero) {
      hero.addEventListener("mouseenter", stopHeroRotation);
      hero.addEventListener("mouseleave", startHeroRotation);
      hero.addEventListener("focusin", stopHeroRotation);

      hero.addEventListener("focusout", event => {
        if (!hero.contains(event.relatedTarget)) {
          startHeroRotation();
        }
      });
    }

    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        stopHeroRotation();
      } else {
        startHeroRotation();
      }
    });

    if (typeof reducedMotion.addEventListener === "function") {
      reducedMotion.addEventListener("change", startHeroRotation);
    } else if (typeof reducedMotion.addListener === "function") {
      reducedMotion.addListener(startHeroRotation);
    }

    if (heroSlides.length) {
      showHeroSlide(0);
      startHeroRotation();
    }

    /* ==================================================
       ESTADO DA PESQUISA
    ================================================== */

    function setStatus(
      message,
      type = "normal",
      icon = "bi-info-circle"
    ) {
      statusBox.replaceChildren();

      const iconElement = createElement("i");
      iconElement.className = `bi ${icon}`;
      iconElement.setAttribute("aria-hidden", "true");

      const textElement = createElement("span", "", message);

      statusBox.append(iconElement, textElement);
      statusBox.className = "digital-status";

      if (type === "error") {
        statusBox.classList.add("error");
      }

      if (type === "success") {
        statusBox.classList.add("success");
      }
    }

    function setLoading(loading) {
      searchButton.disabled = loading;
      searchButton.setAttribute("aria-busy", String(loading));

      searchButton.replaceChildren();

      if (loading) {
        const spinner = createElement("span", "digital-spinner");
        spinner.setAttribute("aria-hidden", "true");

        const text = createElement("span", "", "A pesquisar...");

        searchButton.append(spinner, text);
        return;
      }

      const icon = createElement("i");
      icon.className = "bi bi-search";
      icon.setAttribute("aria-hidden", "true");

      const text = createElement("span", "", "Pesquisar");

      searchButton.append(icon, text);
    }

    /* ==================================================
       VALIDAÇÃO DE LIGAÇÕES
    ================================================== */

    function safeHttpUrl(value) {
      if (!value || typeof value !== "string") {
        return "";
      }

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

    /* ==================================================
       LEITOR DIGITAL
    ================================================== */

    function resetReader() {
      window.clearTimeout(readerTimer);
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

    function showReaderMessage(title, message, url) {
      readerLoading.hidden = true;
      readerFrame.hidden = true;

      readerMessageTitle.textContent = title;
      readerMessageText.textContent = message;

      const safeUrl = safeHttpUrl(url);

      if (safeUrl) {
        externalPreview.href = safeUrl;
        externalPreview.hidden = false;
      } else {
        externalPreview.href = "#";
        externalPreview.hidden = true;
      }

      readerMessage.hidden = false;
    }

    function openReader(book) {
      previousFocus = document.activeElement;

      resetReader();

      readerTitle.textContent = book.title || "Leitor digital";

      modal.classList.add("active");
      modal.setAttribute("aria-hidden", "false");

      document.body.style.overflow = "hidden";

      closeButton.focus();

      if (book.embeddable && book.id) {
        readerLoading.hidden = false;
        readerFrame.hidden = false;

        readerFrame.onload = () => {
          window.clearTimeout(readerTimer);
          readerTimer = null;
          readerLoading.hidden = true;
        };

        readerFrame.onerror = () => {
          showReaderMessage(
            "Não foi possível abrir o leitor",
            "A plataforma de origem não conseguiu carregar a publicação no leitor incorporado. Podes tentar consultar a pré-visualização através da ligação oficial.",
            book.previewLink || book.infoLink
          );
        };

        const embedUrl = new URL(
          "https://books.google.com/books"
        );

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
        showReaderMessage(
          "Pré-visualização disponível",
          "Esta publicação não permite a incorporação directa do leitor no portal. Podes consultar a pré-visualização disponibilizada pela plataforma de origem através do acesso oficial.",
          book.previewLink
        );

        return;
      }

      showReaderMessage(
        "Leitura não disponibilizada",
        "Esta publicação não apresenta uma pré-visualização de leitura. Podes consultar as informações bibliográficas através da ligação disponível, quando existir.",
        book.infoLink
      );
    }

    function closeReader() {
      if (!modal.classList.contains("active")) {
        return;
      }

      modal.classList.remove("active");
      modal.setAttribute("aria-hidden", "true");

      resetReader();

      document.body.style.overflow = "";

      if (
        previousFocus &&
        typeof previousFocus.focus === "function"
      ) {
        previousFocus.focus();
      }

      previousFocus = null;
    }

    closeButton.addEventListener("click", closeReader);

    modal.addEventListener("click", event => {
      if (event.target === modal) {
        closeReader();
      }
    });

    document.addEventListener("keydown", event => {
      if (
        event.key === "Escape" &&
        modal.classList.contains("active")
      ) {
        closeReader();
      }
    });

    /* ==================================================
       ECRÃ INTEIRO
    ================================================== */

    fullscreenButton.addEventListener("click", async () => {
      try {
        if (!document.fullscreenElement) {
          await modalBody.requestFullscreen();
        } else {
          await document.exitFullscreen();
        }
      } catch (error) {
        console.warn(
          "Não foi possível activar o modo de ecrã inteiro.",
          error
        );
      }
    });

    document.addEventListener("fullscreenchange", () => {
      const active = Boolean(document.fullscreenElement);

      fullscreenButton.replaceChildren();

      const icon = createElement("i");
      icon.className = active
        ? "bi bi-fullscreen-exit"
        : "bi bi-arrows-fullscreen";
      icon.setAttribute("aria-hidden", "true");

      const text = createElement(
        "span",
        "digital-action-text",
        active ? "Reduzir" : "Ampliar"
      );

      fullscreenButton.append(icon, text);
      fullscreenButton.setAttribute(
        "aria-label",
        active ? "Sair do ecrã inteiro" : "Activar ecrã inteiro"
      );
    });

    /* ==================================================
       ACESSO À PUBLICAÇÃO
    ================================================== */

    function getBookAccess(book) {
      const access = book.accessInfo || {};
      const info = book.volumeInfo || {};

      return {
        embeddable: access.embeddable === true,

        previewLink: safeHttpUrl(
          info.previewLink ||
          access.webReaderLink ||
          ""
        ),

        infoLink: safeHttpUrl(info.infoLink || "")
      };
    }

    /* ==================================================
       CARTÕES DOS LIVROS
    ================================================== */

    function createBookCard(book) {
      const info = book.volumeInfo || {};
      const access = getBookAccess(book);

      const titleText = info.title || "Título não disponível";

      const authors = Array.isArray(info.authors) &&
        info.authors.length
        ? info.authors.join(", ")
        : "Autor não identificado";

      const card = createElement("article", "digital-book");

      const cover = createElement("div", "digital-cover");

      const imageUrl = info.imageLinks
        ? safeHttpUrl(
            info.imageLinks.thumbnail ||
            info.imageLinks.smallThumbnail ||
            ""
          )
        : "";

      if (imageUrl) {
        const image = document.createElement("img");

        image.src = imageUrl;
        image.alt = `Capa de ${titleText}`;
        image.loading = "lazy";
        image.decoding = "async";

        image.onerror = () => {
          image.remove();

          if (!cover.querySelector(".bi-book")) {
            const fallback = createElement("i");
            fallback.className = "bi bi-book";
            fallback.setAttribute("aria-hidden", "true");
            cover.appendChild(fallback);
          }
        };

        cover.appendChild(image);
      } else {
        const fallback = createElement("i");
        fallback.className = "bi bi-book";
        fallback.setAttribute("aria-hidden", "true");
        cover.appendChild(fallback);
      }

      const label = createElement("span", "digital-access-label");
      const labelIcon = createElement("i");
      const labelText = document.createElement("span");

      labelIcon.setAttribute("aria-hidden", "true");

      if (access.embeddable) {
        labelIcon.className = "bi bi-book-half";
        labelText.textContent = "Leitura incorporada disponível";
      } else if (access.previewLink) {
        labelIcon.className = "bi bi-eye";
        labelText.textContent = "Pré-visualização externa";
      } else {
        labelIcon.className = "bi bi-info-circle";
        labelText.textContent = "Informação bibliográfica";
      }

      label.append(labelIcon, labelText);

      const title = createElement("h3", "", titleText);
      const author = createElement("p", "digital-author", authors);

      const description = createElement(
        "p",
        "digital-description",
        info.description ||
          "Não existe descrição disponível para esta publicação."
      );

      const actions = createElement("div", "digital-book-actions");

      const readButton = createElement(
        "button",
        "",
        access.embeddable
          ? "Ler no portal"
          : access.previewLink
            ? "Consultar"
            : "Ver informação"
      );

      readButton.type = "button";

      const readIcon = createElement("i");
      readIcon.className = access.embeddable
        ? "bi bi-book-half"
        : "bi bi-eye";
      readIcon.setAttribute("aria-hidden", "true");

      readButton.prepend(readIcon);

      readButton.addEventListener("click", () => {
        openReader({
          id: book.id,
          title: titleText,
          embeddable: access.embeddable,
          previewLink: access.previewLink,
          infoLink: access.infoLink
        });
      });

      actions.appendChild(readButton);

      if (access.infoLink) {
        const details = createElement("a", "secondary", "Detalhes");

        details.href = access.infoLink;
        details.target = "_blank";
        details.rel = "noopener noreferrer";

        const detailsIcon = createElement("i");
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

    /* ==================================================
       PESQUISA NO DJANGO
    ================================================== */

    async function searchBooks(query) {
      searchSequence += 1;

      const currentSequence = searchSequence;

      if (activeController) {
        activeController.abort();
      }

      const controller = new AbortController();
      activeController = controller;

      results.replaceChildren();

      if (resultsHeading) {
        resultsHeading.hidden = true;
      }

      if (resultsCount) {
        resultsCount.textContent = "";
      }

      setLoading(true);

      setStatus(
        "A pesquisar publicações. Aguarda um momento...",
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
            "O servidor devolveu uma resposta que não é JSON."
          );
        }

        if (!response.ok || !data.success) {
          throw new Error(
            data.error ||
            "Não foi possível concluir a pesquisa."
          );
        }

        const books = Array.isArray(data.items)
          ? data.items
          : [];

        if (currentSequence !== searchSequence) {
          return;
        }

        if (!books.length) {
          setStatus(
            "Não foram encontradas publicações para esta pesquisa. Experimenta outras palavras-chave.",
            "normal",
            "bi-search"
          );

          return;
        }

        const fragment = document.createDocumentFragment();

        books.forEach(book => {
          fragment.appendChild(createBookCard(book));
        });

        results.appendChild(fragment);

        if (resultsHeading) {
          resultsHeading.hidden = false;
        }

        if (resultsCount) {
          const total = Number(data.totalItems || books.length);

          resultsCount.textContent =
            total.toLocaleString("pt-PT") +
            " publicação(ões) encontrada(s)";
        }

        setStatus(
          `${books.length} resultados apresentados. Selecciona uma publicação para consultar a leitura ou a pré-visualização disponível.`,
          "success",
          "bi-check-circle"
        );

      } catch (error) {
        if (error.name === "AbortError") {
          return;
        }

        if (currentSequence !== searchSequence) {
          return;
        }

        console.error(
          "Erro na pesquisa de livros digitais:",
          error
        );

        setStatus(
          error.message ||
          "Ocorreu um erro ao pesquisar publicações.",
          "error",
          "bi-exclamation-circle"
        );

      } finally {
        if (currentSequence === searchSequence) {
          setLoading(false);
          activeController = null;
        }
      }
    }

    /* ==================================================
       FORMULÁRIO DE PESQUISA
    ================================================== */

    form.addEventListener("submit", event => {
      event.preventDefault();

      const query = input.value.trim();

      if (query.length < 2) {
        setStatus(
          "Introduz pelo menos dois caracteres para pesquisar.",
          "error",
          "bi-exclamation-circle"
        );

        input.focus();
        return;
      }

      if (query.length > 150) {
        setStatus(
          "A pesquisa não pode ultrapassar 150 caracteres.",
          "error",
          "bi-exclamation-circle"
        );

        input.focus();
        return;
      }

      searchBooks(query);
    });

    /* ==================================================
       SUGESTÕES DE PESQUISA POR CURSO
    ================================================== */

    page.querySelectorAll(
      ".digital-course-chip[data-query], .digital-suggestions button[data-query]"
    ).forEach(button => {
      button.addEventListener("click", () => {
        const query = button.dataset.query?.trim();

        if (!query) {
          return;
        }

        input.value = query;
        searchBooks(query);
      });
    });

  }

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      initDigitalLibrary,
      { once: true }
    );
  } else {
    initDigitalLibrary();
  }

})();


/* ==========================================================
   FICHA DE EMPRÉSTIMO — EXPORTAÇÃO PDF NUMA ÚNICA PÁGINA
========================================================== */

document.addEventListener("DOMContentLoaded", function () {
    const botaoPDF = document.getElementById("download-pdf-button");
    const ficha = document.getElementById("emprestimo-pdf");

    if (!botaoPDF || !ficha) {
        return;
    }

    botaoPDF.addEventListener("click", async function () {
        if (typeof html2pdf === "undefined") {
            alert(
                "Não foi possível carregar o gerador de PDF. " +
                "Verifique a ligação à Internet e tente novamente."
            );
            return;
        }

        const textoOriginal = botaoPDF.innerHTML;
        const numeroEmprestimo = botaoPDF.dataset.emprestimoId || "registo";

        try {
            botaoPDF.disabled = true;
            botaoPDF.classList.add("loading");
            botaoPDF.innerHTML = "<span>A preparar PDF...</span>";

            // Aplicar temporariamente o modo compacto de exportação.
            ficha.classList.add("circ-receipt-pdf-export");

            // Esperar que as imagens terminem de carregar.
            const imagens = Array.from(ficha.querySelectorAll("img"));

            await Promise.all(
                imagens.map(function (imagem) {
                    if (imagem.complete) {
                        return Promise.resolve();
                    }

                    return new Promise(function (resolve) {
                        imagem.onload = resolve;
                        imagem.onerror = resolve;
                    });
                })
            );

            // Capturar o documento completo numa única imagem.
            const trabalhador = html2pdf()
                .set({
                    image: {
                        type: "jpeg",
                        quality: 0.96
                    },
                    html2canvas: {
                        scale: 2,
                        useCORS: true,
                        allowTaint: false,
                        backgroundColor: "#ffffff",
                        logging: false,
                        scrollY: 0
                    }
                })
                .from(ficha)
                .toCanvas();

            const canvas = await trabalhador.get("canvas");

            if (!canvas || !canvas.width || !canvas.height) {
                throw new Error("Não foi possível capturar o conteúdo da ficha.");
            }

            const jsPDF = window.jspdf && window.jspdf.jsPDF;

            if (!jsPDF) {
                throw new Error("A biblioteca PDF não está disponível.");
            }

            // Criar um PDF A4 e inserir a ficha inteira numa única página.
            const pdf = new jsPDF({
                orientation: "portrait",
                unit: "mm",
                format: "a4",
                compress: true
            });

            const larguraPagina = pdf.internal.pageSize.getWidth();
            const alturaPagina = pdf.internal.pageSize.getHeight();

            const margem = 7;
            const larguraUtil = larguraPagina - (margem * 2);
            const alturaUtil = alturaPagina - (margem * 2);

            const proporcao = Math.min(
                larguraUtil / canvas.width,
                alturaUtil / canvas.height
            );

            const larguraImagem = canvas.width * proporcao;
            const alturaImagem = canvas.height * proporcao;

            const posicaoX = (larguraPagina - larguraImagem) / 2;
            const posicaoY = (alturaPagina - alturaImagem) / 2;

            const imagemPDF = canvas.toDataURL("image/jpeg", 0.96);

            pdf.addImage(
                imagemPDF,
                "JPEG",
                posicaoX,
                posicaoY,
                larguraImagem,
                alturaImagem,
                undefined,
                "FAST"
            );

            pdf.save("Ficha_Emprestimo_" + numeroEmprestimo + ".pdf");

        } catch (erro) {
            console.error("Erro ao gerar ficha PDF:", erro);

            alert(
                "Ocorreu um erro ao gerar o PDF. " +
                "Verifique se a fotografia está acessível e tente novamente."
            );

        } finally {
            ficha.classList.remove("circ-receipt-pdf-export");

            botaoPDF.disabled = false;
            botaoPDF.classList.remove("loading");
            botaoPDF.innerHTML = textoOriginal;
        }
    });
});


/* ==========================================================
   FICHA DE EMPRÉSTIMO — GERAÇÃO DE PDF
   Biblioteca ISPM
   ========================================================== */

(() => {
    "use strict";

    function iniciarDownloadFicha() {
        const botao = document.getElementById("download-pdf-button");

        if (!botao || botao.dataset.pdfListener === "true") {
            return;
        }

        botao.dataset.pdfListener = "true";

        botao.addEventListener("click", baixarFichaPDF);
    }

    async function aguardarImagens(elemento) {
        const imagens = Array.from(elemento.querySelectorAll("img"));

        await Promise.all(
            imagens.map(async (img) => {
                if (img.complete && img.naturalWidth > 0) {
                    return;
                }

                if (typeof img.decode === "function") {
                    try {
                        await img.decode();
                        return;
                    } catch (_) {
                        // Continua para verificar o carregamento.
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
            alert("Não foi possível localizar a ficha do empréstimo.");
            return;
        }

        if (typeof window.html2canvas !== "function") {
            alert("A biblioteca de captura da página não foi carregada. Verifique a ligação à Internet.");
            return;
        }

        const jsPDF = window.jspdf?.jsPDF || window.jsPDF;

        if (typeof jsPDF !== "function") {
            alert("A biblioteca de geração de PDF não foi carregada. Atualize a página e tente novamente.");
            return;
        }

        const textoOriginal = botao.innerHTML;
        const numero = botao.dataset.emprestimoId || "emprestimo";

        try {
            botao.disabled = true;
            botao.innerHTML = "<span>A preparar PDF...</span>";

            document.body.classList.add("circ-pdf-exporting");

            await aguardarImagens(ficha);

            // Dá tempo ao navegador para aplicar os estilos de exportação.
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
                throw new Error("Não foi possível capturar o conteúdo da ficha.");
            }

            const imagem = canvas.toDataURL("image/jpeg", 0.96);

            // Cria uma página A4 vertical.
            const pdf = new jsPDF({
                orientation: "portrait",
                unit: "mm",
                format: "a4",
                compress: true
            });

            const larguraPagina = pdf.internal.pageSize.getWidth();
            const alturaPagina = pdf.internal.pageSize.getHeight();

            // Ajusta a ficha inteira à página sem deformar o conteúdo.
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
                "Não foi possível gerar o PDF. Verifique se as fotografias e os recursos da página estão acessíveis e tente novamente."
            );

        } finally {
            document.body.classList.remove("circ-pdf-exporting");

            botao.disabled = false;
            botao.innerHTML = textoOriginal;
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciarDownloadFicha);
    } else {
        iniciarDownloadFicha();
    }
})();



/**
 * BIBLIOTECA ISPM
 * Funcionalidades da página de detalhes da multa.
 *
 * Funcionalidades:
 * - Copiar IBAN.
 * - Copiar referência da transferência.
 * - Feedback visual após copiar.
 */

(() => {
    "use strict";

    async function copiarTexto(texto) {
        if (!texto) {
            throw new Error("Não existe conteúdo para copiar.");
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
            throw new Error("Não foi possível copiar o conteúdo.");
        }
    }

    /**
     * Apresenta feedback temporário no botão.
     */
    function apresentarFeedback(botao, sucesso) {
        const textoOriginal = botao.dataset.originalText || botao.textContent.trim();

        if (!botao.dataset.originalText) {
            botao.dataset.originalText = textoOriginal;
        }

        const icone = botao.querySelector("i");

        botao.classList.toggle("is-copied", sucesso);

        if (icone) {
            icone.className = sucesso
                ? "bi bi-check2"
                : "bi bi-exclamation-circle";
        }

        const texto = sucesso ? "Copiado!" : "Falha ao copiar";

        botao.setAttribute("aria-label", texto);

        const textoElemento = botao.querySelector("[data-copy-label]");

        if (textoElemento) {
            textoElemento.textContent = texto;
        } else {
            botao.setAttribute("title", texto);
        }

        window.setTimeout(() => {
            botao.classList.remove("is-copied");

            if (icone) {
                icone.className = "bi bi-copy";
            }

            botao.setAttribute("aria-label", textoOriginal);
            botao.setAttribute("title", textoOriginal);

            if (textoElemento) {
                textoElemento.textContent = "Copiar";
            }
        }, 2000);
    }

    /**
     * Evento delegado para os botões de cópia.
     */
    document.addEventListener("click", async (evento) => {
        const botao = evento.target.closest("[data-copy-value]");

        if (!botao) {
            return;
        }

        evento.preventDefault();

        if (botao.disabled) {
            return;
        }

        const texto = botao.dataset.copyValue;

        try {
            botao.disabled = true;

            await copiarTexto(texto);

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
   MODAL DE CONFIRMAÇÃO DE PAGAMENTO
   Biblioteca ISPM
   ========================================================== */

document.addEventListener("DOMContentLoaded", function () {

    const modal = document.getElementById("modalConfirmacaoPagamento");
    const abrir = document.getElementById("abrirModalConfirmacao");
    const cancelar = document.getElementById("cancelarConfirmacaoPagamento");
    const confirmar = document.getElementById("executarConfirmacaoPagamento");
    const formulario = document.getElementById("pagamentoConfirmarForm");

    // Executar apenas nas páginas que possuem o modal.
    if (!modal || !abrir || !cancelar || !confirmar || !formulario) {
        return;
    }

    const caixaModal = modal.querySelector(".pagamento-modal");

    function abrirModal() {
        modal.classList.add("is-visible");
        modal.setAttribute("aria-hidden", "false");

        document.body.classList.add("pagamento-modal-open");

        cancelar.focus();
    }

    function fecharModal() {
        modal.classList.remove("is-visible");
        modal.setAttribute("aria-hidden", "true");

        document.body.classList.remove("pagamento-modal-open");

        abrir.focus();
    }

    // Abrir modal.
    abrir.addEventListener("click", abrirModal);

    // Fechar pelo botão Voltar.
    cancelar.addEventListener("click", fecharModal);

    // Fechar ao clicar fora da caixa do modal.
    modal.addEventListener("click", function (event) {
        if (event.target === modal) {
            fecharModal();
        }
    });

    // Fechar com a tecla Escape.
    document.addEventListener("keydown", function (event) {

        if (
            event.key === "Escape" &&
            modal.classList.contains("is-visible")
        ) {
            fecharModal();
        }

    });

    // Confirmar pagamento.
    confirmar.addEventListener("click", function () {

        if (confirmar.disabled) {
            return;
        }

        confirmar.disabled = true;

        confirmar.innerHTML =
            '<i class="bi bi-hourglass-split"></i> A processar...';

        formulario.requestSubmit();

    });

});
