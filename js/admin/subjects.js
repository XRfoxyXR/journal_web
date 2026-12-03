(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const dialog = document.getElementById("subject-dialog");
    const form = document.getElementById("subject-form");

    const title = document.getElementById("subject-dialog-title");
    const description = document.getElementById("subject-dialog-description");

    const name = document.getElementById("subject-name");
    const code = document.getElementById("subject-code");

    const year = document.getElementById("subject-year");
    const yearHidden = document.getElementById("subject-year-hidden");
    const yearWarning = document.getElementById("subject-year-warning");

    const submit = document.getElementById("subject-submit");
    const error = document.getElementById("subject-form-error");


    /* ========================================
       Блокировка учебного года
    ======================================== */

    function setYearLocked(locked) {
        year.disabled = locked;

        yearHidden.disabled = !locked;
        yearHidden.value = locked ? year.value : "";

        yearWarning.hidden = !locked;
    }


    /* ========================================
       Открытие диалогового окна
    ======================================== */

    function openDialog(subject = null) {
        const editing = subject !== null;

        form.action = editing
            ? `/admin/subjects/${subject.id}/update`
            : "/admin/subjects/create";

        title.textContent = editing
            ? "Редактирование дисциплины"
            : "Создание дисциплины";

        description.textContent = editing
            ? "Измените данные дисциплины"
            : "Укажите данные новой дисциплины";

        submit.textContent = editing
            ? "Сохранить изменения"
            : "Создать";

        name.value = editing ? subject.name : "";
        code.value = editing ? subject.code : "";

        year.value = editing
            ? subject.yearsId
            : dialog.dataset.defaultYearsId;

        setYearLocked(
            editing && subject.yearLocked === "true"
        );

        error.hidden = true;

        dialog.showModal();

        name.focus();
    }


    /* ========================================
       Создание и редактирование
    ======================================== */

    document.getElementById("create-subject-button")
        .addEventListener("click", () => openDialog());

    document.querySelectorAll(".edit-subject-button")
        .forEach(button => {

            button.addEventListener("click", () => {
                openDialog(button.dataset);
            });

        });


    /* ========================================
       Закрытие диалогового окна
    ======================================== */

    dialog.querySelectorAll("[data-close-dialog]")
        .forEach(button => {

            button.addEventListener("click", () => {
                dialog.close();
            });

        });


    /* ========================================
       Отправка формы дисциплины
    ======================================== */

    form.addEventListener("submit", event => {

        if (submit.disabled) {
            event.preventDefault();

            return;
        }

        name.value = name.value.trim();
        code.value = code.value.trim();

        if (!form.reportValidity()) {
            event.preventDefault();

            return;
        }

        submit.disabled = true;
    });


    /* ========================================
       Подтверждение удаления
    ======================================== */

    document.querySelectorAll(".delete-subject-form")
        .forEach(form => {

            form.addEventListener("submit", event => {

                const button = form.querySelector(
                    'button[type="submit"]'
                );

                if (
                    button.disabled ||
                    !window.confirm(form.dataset.confirm)
                ) {
                    event.preventDefault();

                    return;
                }

                button.disabled = true;
            });

        });


    /* ========================================
       Восстановление страницы
    ======================================== */

    window.addEventListener("pageshow", event => {

        if (event.persisted) {
            window.location.reload();
        }

    });


    /* ========================================
       Открытие формы при серверной ошибке
    ======================================== */

    if (dialog.dataset.open === "true") {
        dialog.showModal();
    }

})();