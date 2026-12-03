(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const createButton = document.getElementById("create-specialization-button");

    const editButtons = document.querySelectorAll(".edit-specialization-button");


    // Создание и редактирование специальности

    const specializationDialog = document.getElementById("specialization-dialog");

    const dialogTitle = document.getElementById("specialization-dialog-title");
    const dialogDescription = document.getElementById("specialization-dialog-description");

    const dialogClose = document.getElementById("specialization-dialog-close");
    const dialogCancel = document.getElementById("specialization-dialog-cancel");

    const specializationForm = document.getElementById("specialization-form");

    const specializationName = document.getElementById("specialization-name");
    const specializationCode = document.getElementById("specialization-code");

    const specializationSubmit = document.getElementById("specialization-submit");
    const specializationError = document.getElementById("specialization-form-error");


    // Удаление специальности

    const deleteForms = document.querySelectorAll(".delete-specialization-form");

    const deleteDialog = document.getElementById("delete-specialization-dialog");

    const deleteMessage = document.getElementById("delete-specialization-message");

    const deleteDialogClose = document.getElementById("delete-dialog-close");
    const deleteDialogCancel = document.getElementById("delete-dialog-cancel");
    const deleteDialogConfirm = document.getElementById("delete-dialog-confirm");


    /* ========================================
       Состояние страницы
    ======================================== */

    let editing = Boolean(specializationDialog.dataset.editId);

    let submitting = false;

    let pendingDeleteForm = null;

    let confirmedDeleteForm = null;


    /* ========================================
       Проверка заполнения формы
    ======================================== */

    function updateFormState() {
        specializationSubmit.disabled =
            submitting ||
            !specializationName.value.trim() ||
            !specializationCode.value.trim();
    }


    /* ========================================
       Очистка сообщения об ошибке
    ======================================== */

    function clearFormError() {
        specializationError.textContent = "";

        specializationError.hidden = true;
    }


    /* ========================================
       Открытие окна создания
    ======================================== */

    function openCreateDialog() {
        if (specializationDialog.open || submitting) {
            return;
        }

        editing = false;

        specializationForm.action =
            "/admin/specializations/create";

        dialogTitle.textContent =
            "Создание специальности";

        dialogDescription.textContent =
            "Укажите данные новой специальности";

        specializationSubmit.textContent =
            "Создать";

        specializationName.value = "";
        specializationCode.value = "";

        clearFormError();

        updateFormState();

        specializationDialog.showModal();

        specializationName.focus();
    }


    /* ========================================
       Открытие окна редактирования
    ======================================== */

    function openEditDialog(button) {
        if (specializationDialog.open || submitting) {
            return;
        }

        const id = button.dataset.id;

        if (!/^[1-9]\d*$/.test(id)) {
            return;
        }

        editing = true;

        specializationForm.action =
            `/admin/specializations/${id}/update`;

        dialogTitle.textContent =
            "Редактирование специальности";

        dialogDescription.textContent =
            "Измените данные специальности";

        specializationSubmit.textContent =
            "Сохранить изменения";

        specializationName.value =
            button.dataset.name || "";

        specializationCode.value =
            button.dataset.code || "";

        clearFormError();

        updateFormState();

        specializationDialog.showModal();

        specializationName.focus();
    }


    /* ========================================
       Закрытие окна специальности
    ======================================== */

    function closeSpecializationDialog() {
        if (submitting) {
            return;
        }

        specializationDialog.close();
    }


    /* ========================================
       Состояние выполнения операции
    ======================================== */

    function setSubmitting(value) {
        submitting = value;

        createButton.disabled = value;

        dialogClose.disabled = value;
        dialogCancel.disabled = value;

        deleteDialogClose.disabled = value;
        deleteDialogCancel.disabled = value;
        deleteDialogConfirm.disabled = value;

        for (const button of editButtons) {
            button.disabled = value;
        }

        for (const form of deleteForms) {
            const button = form.querySelector(
                'button[type="submit"]'
            );

            if (button) {
                button.disabled = value;
            }
        }

        specializationSubmit.textContent = value
            ? (
                editing
                    ? "Сохранение..."
                    : "Создание..."
            )
            : (
                editing
                    ? "Сохранить изменения"
                    : "Создать"
            );

        specializationForm.setAttribute(
            "aria-busy",
            String(value)
        );

        updateFormState();
    }


    /* ========================================
       Отправка формы специальности
    ======================================== */

    function submitSpecialization(event) {
        if (
            submitting ||
            specializationSubmit.disabled
        ) {
            event.preventDefault();

            return;
        }

        specializationName.value =
            specializationName.value.trim();

        specializationCode.value =
            specializationCode.value.trim();

        clearFormError();

        setSubmitting(true);
    }


    /* ========================================
       Открытие окна удаления
    ======================================== */

    function openDeleteDialog(form) {
        if (deleteDialog.open || submitting) {
            return;
        }

        pendingDeleteForm = form;

        const name = form.dataset.name || "";

        deleteMessage.textContent =
            `Удалить специальность «${name}»?`;

        deleteDialog.showModal();

        deleteDialogCancel.focus();
    }


    /* ========================================
       Отмена удаления
    ======================================== */

    function cancelDelete() {
        if (submitting) {
            return;
        }

        pendingDeleteForm = null;

        deleteDialog.close();
    }


    /* ========================================
       Подтверждение удаления
    ======================================== */

    function confirmDelete() {
        const form = pendingDeleteForm;

        if (!form || submitting) {
            return;
        }

        pendingDeleteForm = null;

        deleteDialog.close();

        confirmedDeleteForm = form;

        try {
            form.requestSubmit();

        } finally {
            confirmedDeleteForm = null;
        }
    }


    /* ========================================
       Отправка формы удаления
    ======================================== */

    function submitDelete(event) {
        const form = event.currentTarget;

        if (submitting) {
            event.preventDefault();

            return;
        }

        if (confirmedDeleteForm !== form) {
            event.preventDefault();

            openDeleteDialog(form);

            return;
        }

        setSubmitting(true);
    }


    /* ========================================
       События создания и редактирования
    ======================================== */

    createButton.addEventListener(
        "click",
        openCreateDialog
    );

    for (const button of editButtons) {

        button.addEventListener("click", () => {
            openEditDialog(button);
        });
    }

    dialogClose.addEventListener(
        "click",
        closeSpecializationDialog
    );

    dialogCancel.addEventListener(
        "click",
        closeSpecializationDialog
    );

    specializationName.addEventListener(
        "input",
        updateFormState
    );

    specializationCode.addEventListener(
        "input",
        updateFormState
    );

    specializationForm.addEventListener(
        "submit",
        submitSpecialization
    );


    // Запрет закрытия через Escape
    // во время выполнения операции

    specializationDialog.addEventListener("cancel", event => {
        if (submitting) {
            event.preventDefault();
        }
    });


    /* ========================================
       События удаления
    ======================================== */

    for (const form of deleteForms) {

        form.addEventListener(
            "submit",
            submitDelete
        );
    }

    deleteDialogClose.addEventListener(
        "click",
        cancelDelete
    );

    deleteDialogCancel.addEventListener(
        "click",
        cancelDelete
    );

    deleteDialogConfirm.addEventListener(
        "click",
        confirmDelete
    );

    deleteDialog.addEventListener("cancel", event => {
        event.preventDefault();

        cancelDelete();
    });


    /* ========================================
       Восстановление состояния страницы
    ======================================== */

    window.addEventListener("pageshow", event => {
        setSubmitting(false);

        pendingDeleteForm = null;
        confirmedDeleteForm = null;

        if (event.persisted) {
            window.location.reload();
        }
    });


    /* ========================================
       Первоначальное состояние
    ======================================== */

    updateFormState();


    // Открытие формы при серверной ошибке

    if (specializationDialog.dataset.open === "true") {
        specializationDialog.showModal();
    }

})();