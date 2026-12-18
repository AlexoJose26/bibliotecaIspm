
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {

        /*
         * =========================================
         * LOADING PARTILHADO — LOGIN E REGISTO
         * =========================================
         */

        function configurarLoading(formId, buttonId, textoOriginal) {
            const form = document.getElementById(formId);
            const overlay = document.getElementById("authLoading");

            if (!form || !overlay) return null;

            const button = document.getElementById(buttonId);

            if (!button) return null;

            const buttonLabel = button.querySelector(".button-label");

            if (!buttonLabel) return null;

            let submitting = false;

            function mostrarLoading() {
                overlay.classList.add("is-active");
                overlay.setAttribute("aria-hidden", "false");

                button.disabled = true;
                buttonLabel.textContent = "A processar...";

                form.setAttribute("aria-busy", "true");
            }

            function esconderLoading() {
                submitting = false;

                overlay.classList.remove("is-active");
                overlay.setAttribute("aria-hidden", "true");

                button.disabled = false;
                buttonLabel.textContent = textoOriginal;

                form.removeAttribute("aria-busy");
            }

            form.addEventListener("submit", function (event) {

                if (!form.checkValidity()) {
                    return;
                }

                if (submitting) {
                    event.preventDefault();
                    return;
                }

                submitting = true;

                mostrarLoading();

                /*
                 * Não impedir a submissão nativa.
                 * O Django recebe normalmente os dados.
                 */
            });

            window.addEventListener("pageshow", function () {
                esconderLoading();
            });

            return {
                form: form,
                button: button,
                overlay: overlay
            };
        }


        /*
         * =========================================
         * REGISTO — CAMPOS CONDICIONAIS
         * =========================================
         */

        const register = configurarLoading(
            "registerForm",
            "registerSubmit",
            "Criar a minha conta"
        );

        if (register) {

            const form = register.form;

            const perfilSelect = form.querySelector("#id_perfil");
            const numeroEstudante = form.querySelector("#id_numero_estudante");
            const numeroFuncionario = form.querySelector("#id_numero_funcionario");
            const curso = form.querySelector("#id_curso");

            const campoEstudante = form.querySelector(
                '[data-field-name="numero_estudante"]'
            );

            const campoFuncionario = form.querySelector(
                '[data-field-name="numero_funcionario"]'
            );

            const campoCurso = form.querySelector(
                '[data-field-name="curso"]'
            );


            function actualizarIndicador(campo, obrigatorio) {
                if (!campo) return;

                const label = campo.querySelector("label");
                if (!label) return;

                let indicador = label.querySelector(".required-indicator");

                if (obrigatorio) {

                    if (!indicador) {
                        indicador = document.createElement("span");

                        indicador.className = "required-indicator";
                        indicador.setAttribute("aria-hidden", "true");
                        indicador.textContent = "*";

                        label.appendChild(
                            document.createTextNode(" ")
                        );

                        label.appendChild(indicador);
                    }

                } else if (indicador) {
                    indicador.remove();
                }
            }


            function actualizarCampos() {
                if (!perfilSelect) return;

                const perfil = perfilSelect.value;

                const estudante = perfil === "4";
                const docente = perfil === "3";

                // Exibição dos campos.
                if (campoEstudante) {
                    campoEstudante.hidden = !estudante;
                }

                if (campoFuncionario) {
                    campoFuncionario.hidden = !docente;
                }

                if (campoCurso) {
                    campoCurso.hidden = !estudante;
                }

                // Obrigatoriedade e disponibilidade.
                if (numeroEstudante) {
                    numeroEstudante.required = estudante;
                    numeroEstudante.disabled = !estudante;
                }

                if (numeroFuncionario) {
                    numeroFuncionario.required = docente;
                    numeroFuncionario.disabled = !docente;
                }

                if (curso) {
                    curso.required = estudante;
                    curso.disabled = !estudante;
                }

                // Indicadores visuais.
                actualizarIndicador(campoEstudante, estudante);
                actualizarIndicador(campoFuncionario, docente);
                actualizarIndicador(campoCurso, estudante);

                // Limpar campos não aplicáveis.
                if (!estudante && numeroEstudante) {
                    numeroEstudante.value = "";
                }

                if (!docente && numeroFuncionario) {
                    numeroFuncionario.value = "";
                }

                if (!estudante && curso) {
                    curso.value = "";
                }
            }


            if (perfilSelect) {
                perfilSelect.addEventListener(
                    "change",
                    actualizarCampos
                );
            }

            actualizarCampos();
        }


        /*
         * =========================================
         * LOGIN
         * =========================================
         */

        configurarLoading(
            "loginForm",
            "loginSubmit",
            "Iniciar sessão"
        );

    });

})();
