(function () {
        "use strict";

        const form = document.getElementById("registerForm");
        const overlay = document.getElementById("registerLoading");
        const button = document.getElementById("registerSubmit");

        if (!form || !overlay || !button) return;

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

        /*
         * Actualiza o indicador visual de campo obrigatório.
         */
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
                    label.appendChild(document.createTextNode(" "));
                    label.appendChild(indicador);
                }
            } else if (indicador) {
                indicador.remove();
            }
        }

        /*
         * Controla automaticamente os campos de acordo com o perfil.
         *
         * Perfil 3 = Docente
         * Perfil 4 = Estudante
         */
        function actualizarCampos() {
            if (!perfilSelect) return;

            const perfil = perfilSelect.value;

            const estudante = perfil === "4";
            const docente = perfil === "3";

            // Número de estudante: apenas para estudantes.
            if (campoEstudante) {
                campoEstudante.hidden = !estudante;
            }

            // Número de funcionário: apenas para docentes.
            if (campoFuncionario) {
                campoFuncionario.hidden = !docente;
            }

            // Curso: apenas para estudantes.
            if (campoCurso) {
                campoCurso.hidden = !estudante;
            }

            // Actualizar obrigatoriedade.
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

            // Actualizar indicadores visuais.
            actualizarIndicador(campoEstudante, estudante);
            actualizarIndicador(campoFuncionario, docente);
            actualizarIndicador(campoCurso, estudante);

            // Limpar os valores dos campos que não se aplicam.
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

        /*
         * Detectar mudança de perfil imediatamente.
         */
        if (perfilSelect) {
            perfilSelect.addEventListener("change", actualizarCampos);
        }

        /*
         * Aplicar a configuração logo ao abrir a página.
         * Também funciona quando o formulário regressa com erros.
         */
        actualizarCampos();

        /*
         * Ecrã de processamento.
         */
        let submitting = false;

        form.addEventListener("submit", function (event) {

            actualizarCampos();

            if (!form.checkValidity()) {
                return;
            }

            if (submitting) {
                event.preventDefault();
                return;
            }

            submitting = true;

            overlay.classList.add("is-active");
            overlay.setAttribute("aria-hidden", "false");

            button.disabled = true;

            button.querySelector(".button-label").textContent =
                "A processar...";

            form.setAttribute("aria-busy", "true");
        });

        /*
         * Restaurar o formulário quando a página voltar.
         */
        window.addEventListener("pageshow", function () {

            submitting = false;

            overlay.classList.remove("is-active");
            overlay.setAttribute("aria-hidden", "true");

            button.disabled = false;

            button.querySelector(".button-label").textContent =
                "Criar a minha conta";

            form.removeAttribute("aria-busy");

            actualizarCampos();
        });

    })();


/* =========================================
   AUTENTICAÇÃO — INÍCIO DE SESSÃO
========================================= */

(function () {
  "use strict";

  const form = document.getElementById("loginForm");
  const overlay = document.getElementById("authLoading");
  const button = document.getElementById("loginSubmit");

  if (!form || !overlay || !button) {
    return;
  }

  const buttonLabel = button.querySelector(".button-label");

  if (!buttonLabel) {
    return;
  }

  let submitting = false;

  function showLoading() {
    overlay.classList.add("is-active");
    overlay.setAttribute("aria-hidden", "false");

    button.disabled = true;
    buttonLabel.textContent = "A processar...";

    form.setAttribute("aria-busy", "true");
  }

  function hideLoading() {
    submitting = false;

    overlay.classList.remove("is-active");
    overlay.setAttribute("aria-hidden", "true");

    button.disabled = false;
    buttonLabel.textContent = "Iniciar sessão";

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
    showLoading();
  });

  window.addEventListener("pageshow", function () {
    hideLoading();
  });
})();
