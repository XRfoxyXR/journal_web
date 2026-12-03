(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const dialog = document.getElementById("topic-dialog");
    const form = document.getElementById("topic-form");

    const title = document.getElementById("topic-dialog-title");
    const description = document.getElementById("topic-dialog-description");

    const name = document.getElementById("topic-name");
    const topicDescription = document.getElementById("topic-description");

    const notice = document.getElementById("topic-create-notice");
    const error = document.getElementById("topic-form-error");

    const submit = document.getElementById("topic-submit");


    // Массовое добавление

    const bulkDialog = document.getElementById("bulk-topics-dialog");
    const bulkText = document.getElementById("bulk-topics-text");
    const bulkError = document.getElementById("bulk-topics-error");

    const subjectId = dialog.dataset.subjectId;


    /* ========================================
       Создание и редактирование темы
    ======================================== */

    function openTopicDialog(topic = null) {
        const editing = topic !== null;

        form.action = editing
            ? `/admin/topics/${subjectId}/${topic.id}/update`
            : `/admin/topics/${subjectId}/create`;

        title.textContent = editing
            ? "Редактирование темы"
            : "Добавление темы";

        description.textContent = editing
            ? "Измените данные темы дисциплины"
            : "Укажите данные новой темы";

        submit.textContent = editing
            ? "Сохранить изменения"
            : "Добавить тему";

        name.value = editing ? topic.name : "";

        topicDescription.value = editing
            ? topic.description || ""
            : "";

        notice.hidden = editing;
        error.hidden = true;

        dialog.showModal();

        name.focus();
    }


    /* ========================================
       Открытие диалоговых окон
    ======================================== */

    document.getElementById("create-topic-button")
        .addEventListener("click", () => openTopicDialog());

    document.querySelectorAll(".edit-topic-button")
        .forEach(button => {

            button.addEventListener("click", () => {
                openTopicDialog(button.dataset);
            });

        });


    // Массовое добавление

    document.getElementById("bulk-topics-button")
        .addEventListener("click", () => {

            bulkText.value = "";
            bulkError.hidden = true;

            bulkDialog.showModal();

            bulkText.focus();
        });


    /* ========================================
       Закрытие диалоговых окон
    ======================================== */

    document.querySelectorAll("[data-close-dialog]")
        .forEach(button => {

            button.addEventListener("click", () => {
                button.closest("dialog").close();
            });

        });


    /* ========================================
       Отправка форм
    ======================================== */

    const forms = document.querySelectorAll(
        "#topic-form, " +
        "#bulk-topics-form, " +
        ".move-topic-form, " +
        ".delete-topic-form"
    );

    let submitting = false;

    forms.forEach(form => {

        form.addEventListener("submit", event => {

            if (submitting) {
                event.preventDefault();

                return;
            }

            // Подтверждение удаления

            if (
                form.dataset.confirm &&
                !window.confirm(form.dataset.confirm)
            ) {
                event.preventDefault();

                return;
            }

            submitting = true;

            form.querySelectorAll('button[type="submit"]')
                .forEach(button => {
                    button.disabled = true;
                });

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
       Открытие форм при серверных ошибках
    ======================================== */

    if (dialog.dataset.open === "true") {
        dialog.showModal();
    }

    if (bulkDialog.dataset.open === "true") {
        bulkDialog.showModal();
    }

})();