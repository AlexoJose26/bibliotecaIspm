(() => {
    "use strict";

    const selectors = [
        "#id_autores",
        "#id_cursos_basicos",
        "#id_cursos_complementares"
    ];

    function setup(select) {
        if (!select || select.dataset.multiSelectReady === "true") return;

        select.dataset.multiSelectReady = "true";

        const wrapper = document.createElement("div");
        wrapper.className = "catalog-multi-select";

        const trigger = document.createElement("button");
        trigger.type = "button";
        trigger.className = "catalog-multi-select-trigger";
        trigger.setAttribute("aria-expanded", "false");

        const triggerText = document.createElement("span");
        triggerText.className = "catalog-multi-select-trigger-text";

        const arrow = document.createElement("span");
        arrow.className = "catalog-multi-select-arrow";
        arrow.setAttribute("aria-hidden", "true");
        arrow.textContent = "\u25BE";

        trigger.append(triggerText, arrow);

        const panel = document.createElement("div");
        panel.className = "catalog-multi-select-panel";
        panel.hidden = true;

        const search = document.createElement("input");
        search.type = "search";
        search.className = "catalog-multi-select-search";
        search.placeholder = "Pesquisar opções...";
        search.setAttribute("aria-label", "Pesquisar opções");

        const list = document.createElement("div");
        list.className = "catalog-multi-select-options";

        panel.append(search, list);

        select.parentNode.insertBefore(wrapper, select);
        wrapper.append(trigger, panel, select);
        select.classList.add("catalog-multi-select-source");

        function updateLabel() {
            const selected = Array.from(select.options)
                .filter(option => option.selected)
                .map(option => option.textContent.trim());

            triggerText.classList.toggle("is-placeholder", selected.length === 0);

            if (selected.length === 0) {
                triggerText.textContent = "Seleccione uma ou mais opções";
            } else if (selected.length === 1) {
                triggerText.textContent = selected[0];
            } else {
                triggerText.textContent = selected.length + " opções seleccionadas";
            }

            trigger.title = selected.join(", ");
        }

        function renderOptions() {
            list.replaceChildren();

            const query = search.value.trim().toLocaleLowerCase("pt");

            Array.from(select.options).forEach(option => {
                if (!option.value) return;

                const labelText = option.textContent.trim();

                if (!labelText.toLocaleLowerCase("pt").includes(query)) return;

                const label = document.createElement("label");
                label.className = "catalog-multi-select-option";

                const checkbox = document.createElement("input");
                checkbox.type = "checkbox";
                checkbox.value = option.value;
                checkbox.checked = option.selected;

                const text = document.createElement("span");
                text.textContent = labelText;

                checkbox.addEventListener("change", () => {
                    option.selected = checkbox.checked;
                    select.dispatchEvent(new Event("change", { bubbles: true }));
                    updateLabel();
                });

                label.append(checkbox, text);
                list.append(label);
            });

            if (!list.children.length) {
                const empty = document.createElement("p");
                empty.className = "catalog-multi-select-empty";
                empty.textContent = "Nenhuma opção encontrada.";
                list.append(empty);
            }
        }

        function close() {
            panel.hidden = true;
            trigger.setAttribute("aria-expanded", "false");
            wrapper.classList.remove("is-open");
        }

        trigger.addEventListener("click", () => {
            const opening = panel.hidden;

            document.querySelectorAll(".catalog-multi-select.is-open").forEach(item => {
                item.classList.remove("is-open");

                const itemPanel = item.querySelector(".catalog-multi-select-panel");
                const itemTrigger = item.querySelector(".catalog-multi-select-trigger");

                if (itemPanel) itemPanel.hidden = true;
                if (itemTrigger) itemTrigger.setAttribute("aria-expanded", "false");
            });

            if (opening) {
                renderOptions();
                panel.hidden = false;
                wrapper.classList.add("is-open");
                trigger.setAttribute("aria-expanded", "true");
                search.focus();
            }
        });

        search.addEventListener("input", renderOptions);

        select.addEventListener("change", () => {
            updateLabel();
            if (!panel.hidden) renderOptions();
        });

        document.addEventListener("click", event => {
            if (!wrapper.contains(event.target)) close();
        });

        document.addEventListener("keydown", event => {
            if (event.key === "Escape" && !panel.hidden) {
                close();
                trigger.focus();
            }
        });

        updateLabel();
        renderOptions();
    }

    function initialise() {
        selectors.forEach(selector => setup(document.querySelector(selector)));
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initialise);
    } else {
        initialise();
    }
})();