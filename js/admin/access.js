(() => {

    /* ========================================
       Диалоговые окна
    ======================================== */

    document.querySelectorAll("[data-open-dialog]")
        .forEach(button => {

            button.addEventListener("click", () => {

                const dialog = document.getElementById(
                    button.dataset.openDialog
                );

                if (!dialog) return;

                const error = dialog.querySelector(".access-form-error");

                if (error) {
                    error.hidden = true;
                }

                dialog.showModal();

            });

        });

    document.querySelectorAll("[data-close-dialog]")
        .forEach(button => {

            button.addEventListener("click", () => {
                button.closest("dialog")?.close();
            });

        });


    /* ========================================
       Поиск учебных журналов
    ======================================== */

    const journalSearch = document.getElementById("assign-journal-search");
    const journalSelect = document.getElementById("assign-journal");
    const journalCount = document.getElementById("assign-journal-count");

    if (journalSearch && journalSelect && journalCount) {

        journalSearch.addEventListener("input", () => {

            const words = journalSearch.value
                .trim()
                .toLowerCase()
                .split(/\s+/);

            let count = 0;

            for (const option of journalSelect.options) {

                if (!option.value) continue;

                const text = option.textContent.toLowerCase();

                const visible = words.every(
                    word => text.includes(word)
                );

                option.hidden = !visible;
                option.disabled = !visible;

                if (visible) count++;

            }

            if (journalSelect.selectedOptions[0]?.disabled) {
                journalSelect.value = "";
            }

            journalCount.textContent = `Доступно журналов: ${count}`;

        });

    }


    /* ========================================
       Разрешения ассистента на темы
    ======================================== */

    const permissionsForm = document.getElementById(
        "topic-permissions-form"
    );

    let validatePermissions = () => true;

    if (permissionsForm) {

        const checkboxes = Array.from(
            permissionsForm.querySelectorAll(".topic-permission-checkbox")
        );

        const count = document.getElementById("selected-topics-count");
        const progress = document.getElementById("selected-topics-progress");

        const unsaved = document.getElementById("topic-permissions-unsaved");
        const error = document.getElementById("topic-permissions-error");
        const saveButton = document.getElementById("save-topic-permissions");

        const maxTopics = Number(
            permissionsForm.dataset.maxTopics
        );


        // Обновление состояния разрешений

        function updatePermissions() {

            const selected = checkboxes.filter(
                checkbox => checkbox.checked
            ).length;

            const changed = checkboxes.some(
                checkbox => checkbox.checked !==
                    (checkbox.dataset.original === "true")
            );

            const exceeded = selected > maxTopics;

            count.textContent = selected;
            progress.value = selected;

            unsaved.hidden = !saveButton || !changed;

            error.hidden = !exceeded;

            error.textContent = exceeded
                ? `Можно выбрать не более ${maxTopics} тем.`
                : "";

            if (saveButton) {
                saveButton.disabled = !changed || exceeded;
            }

            return !exceeded;

        }

        validatePermissions = updatePermissions;


        // Массовое изменение разрешений

        function setPermissions(getValue) {

            checkboxes.forEach(checkbox => {

                if (!checkbox.disabled) {
                    checkbox.checked = getValue(checkbox);
                }

            });

            updatePermissions();

        }


        // Выбрать все темы

        document.getElementById("select-all-topics")
            ?.addEventListener("click", () => {
                setPermissions(() => true);
            });


        // Снять все разрешения

        document.getElementById("clear-all-topics")
            ?.addEventListener("click", () => {
                setPermissions(() => false);
            });


        // Восстановить сохранённые разрешения

        document.getElementById("restore-topic-permissions")
            ?.addEventListener("click", () => {

                setPermissions(
                    checkbox => checkbox.dataset.original === "true"
                );

            });


        // Изменение отдельного разрешения

        permissionsForm.addEventListener("change", event => {

            if (event.target.matches(".topic-permission-checkbox")) {
                updatePermissions();
            }

        });

        updatePermissions();

    }


    /* ========================================
       Отправка форм
    ======================================== */

    let submitting = false;

    document.querySelectorAll(
        ".access-assignment-form, " +
        ".access-action-form, " +
        "#topic-permissions-form"
    ).forEach(form => {

        form.addEventListener("submit", event => {

            if (submitting) {
                event.preventDefault();

                return;
            }

            if (
                form === permissionsForm &&
                !validatePermissions()
            ) {
                event.preventDefault();

                return;
            }

            if (
                form.dataset.confirm &&
                !window.confirm(form.dataset.confirm)
            ) {
                event.preventDefault();

                return;
            }

            submitting = true;

            form.querySelectorAll('button[type="submit"]:enabled')
                .forEach(button => {

                    button.disabled = true;
                    button.dataset.submitting = "true";

                });

        });

    });


    /* ========================================
       Восстановление страницы
    ======================================== */

    window.addEventListener("pageshow", event => {

        if (!event.persisted) return;

        submitting = false;

        document.querySelectorAll('[data-submitting="true"]')
            .forEach(button => {

                button.disabled = false;
                delete button.dataset.submitting;

            });

        validatePermissions();

    });


    /* ========================================
       Открытие форм при серверных ошибках
    ======================================== */

    document.querySelectorAll('.access-dialog[data-open="true"]')
        .forEach(dialog => {

            if (!dialog.open) {
                dialog.showModal();
            }

        });

})();