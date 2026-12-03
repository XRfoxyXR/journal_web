(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const createButton = document.getElementById("create-group-button");

    const editButtons = document.querySelectorAll(".edit-group-button");


    // Создание и редактирование учебной группы

    const groupDialog = document.getElementById("group-dialog");

    const dialogTitle = document.getElementById("group-dialog-title");
    const dialogDescription = document.getElementById("group-dialog-description");

    const dialogClose = document.getElementById("group-dialog-close");
    const dialogCancel = document.getElementById("group-dialog-cancel");

    const groupForm = document.getElementById("group-form");

    const groupName = document.getElementById("group-name");
    const groupSpecialization = document.getElementById("group-specialization");

    const groupNotice = document.getElementById("group-form-notice");

    const groupSubmit = document.getElementById("group-submit");
    const groupError = document.getElementById("group-form-error");


    // Подтверждение операций

    const actionForms = document.querySelectorAll(".group-action-form");

    const confirmDialog = document.getElementById("confirm-dialog");

    const confirmTitle = document.getElementById("confirm-dialog-title");
    const confirmMessage = document.getElementById("confirm-dialog-message");

    const confirmClose = document.getElementById("confirm-dialog-close");
    const confirmCancel = document.getElementById("confirm-dialog-cancel");
    const confirmAction = document.getElementById("confirm-dialog-action");


    /* ========================================
       Состояние страницы
    ======================================== */

    let editing = Boolean(groupDialog.dataset.editId);

    let submitting = false;

    let pendingForm = null;
    let confirmedForm = null;

    const disabledStates = new Map();


    /* ========================================
       Проверка заполнения формы
    ======================================== */

    function updateFormState() {
        groupSubmit.disabled =
            submitting ||
            !groupName.value.trim() ||
            !groupSpecialization.value;
    }


    /* ========================================
       Очистка сообщения об ошибке
    ======================================== */

    function clearFormError() {
        groupError.textContent = "";

        groupError.hidden = true;
    }


    /* ========================================
       Открытие окна создания
    ======================================== */

    function openCreateDialog() {
        if (
            groupDialog.open ||
            submitting ||
            createButton.disabled
        ) {
            return;
        }

        editing = false;

        groupForm.action = "/admin/groups/create";

        dialogTitle.textContent =
            "Создание учебной группы";

        dialogDescription.textContent =
            "Укажите данные новой учебной группы";

        groupSubmit.textContent =
            "Создать";

        groupNotice.textContent =
            "Новая учебная группа автоматически " +
            "получает статус активной. " +
            "Добавить студентов можно после её создания.";

        groupName.value = "";
        groupSpecialization.value = "";

        clearFormError();

        updateFormState();

        groupDialog.showModal();

        groupName.focus();
    }


    /* ========================================
       Открытие окна редактирования
    ======================================== */

    function openEditDialog(button) {
        if (
            groupDialog.open ||
            submitting ||
            button.disabled
        ) {
            return;
        }

        const id = button.dataset.id;

        if (!/^[1-9]\d*$/.test(id)) {
            return;
        }

        editing = true;

        groupForm.action =
            `/admin/groups/${id}/update`;

        dialogTitle.textContent =
            "Редактирование учебной группы";

        dialogDescription.textContent =
            "Измените данные учебной группы";

        groupSubmit.textContent =
            "Сохранить изменения";

        groupNotice.textContent =
            "Изменение наименования или специальности " +
            "не изменяет идентификатор учебной группы.";

        groupName.value =
            button.dataset.name || "";

        groupSpecialization.value =
            button.dataset.specializationId || "";

        clearFormError();

        updateFormState();

        groupDialog.showModal();

        groupName.focus();
    }


    /* ========================================
       Закрытие окна учебной группы
    ======================================== */

    function closeGroupDialog() {
        if (submitting) {
            return;
        }

        groupDialog.close();
    }


    /* ========================================
       Управление состоянием кнопок
    ======================================== */

    function setButtonDisabled(button, value) {
        if (value) {

            if (!disabledStates.has(button)) {
                disabledStates.set(
                    button,
                    button.disabled
                );
            }

            button.disabled = true;

        } else {

            if (disabledStates.has(button)) {

                button.disabled =
                    disabledStates.get(button);

                disabledStates.delete(button);
            }
        }
    }


    /* ========================================
       Состояние выполнения операции
    ======================================== */

    function setSubmitting(value, activeForm = null) {
        submitting = value;

        setButtonDisabled(createButton, value);

        setButtonDisabled(dialogClose, value);
        setButtonDisabled(dialogCancel, value);

        setButtonDisabled(confirmClose, value);
        setButtonDisabled(confirmCancel, value);
        setButtonDisabled(confirmAction, value);


        // Блокировка редактирования

        for (const button of editButtons) {
            setButtonDisabled(button, value);
        }


        // Блокировка остальных операций

        for (const form of actionForms) {

            const button = form.querySelector(
                'button[type="submit"]'
            );

            if (button) {
                setButtonDisabled(button, value);
            }

            form.setAttribute(
                "aria-busy",
                String(value && form === activeForm)
            );
        }


        // Состояние основной формы

        if (value && activeForm === groupForm) {

            groupSubmit.textContent = editing
                ? "Сохранение..."
                : "Создание...";

        } else {

            groupSubmit.textContent = editing
                ? "Сохранить изменения"
                : "Создать";
        }

        groupForm.setAttribute(
            "aria-busy",
            String(value && activeForm === groupForm)
        );

        updateFormState();
    }


    /* ========================================
       Отправка формы учебной группы
    ======================================== */

    function submitGroup(event) {
        if (
            submitting ||
            groupSubmit.disabled ||
            !groupName.value.trim() ||
            !groupSpecialization.value
        ) {
            event.preventDefault();

            return;
        }

        groupName.value =
            groupName.value.trim();

        clearFormError();

        setSubmitting(true, groupForm);
    }


    /* ========================================
       Открытие окна подтверждения
    ======================================== */

    function openConfirmDialog(form) {
        if (
            confirmDialog.open ||
            submitting
        ) {
            return;
        }

        pendingForm = form;

        confirmTitle.textContent =
            form.dataset.confirmTitle ||
            "Подтверждение действия";

        confirmMessage.textContent =
            form.dataset.confirmMessage ||
            "Подтвердите выполнение операции.";

        confirmAction.textContent =
            form.dataset.confirmAction ||
            "Подтвердить";


        // Оформление кнопки подтверждения

        const danger =
            form.dataset.confirmDanger === "true";

        confirmAction.classList.toggle(
            "button-danger",
            danger
        );

        confirmAction.classList.toggle(
            "button-primary",
            !danger
        );

        confirmDialog.showModal();

        confirmCancel.focus();
    }


    /* ========================================
       Отмена операции
    ======================================== */

    function cancelOperation() {
        if (submitting) {
            return;
        }

        pendingForm = null;

        confirmDialog.close();
    }


    /* ========================================
       Подтверждение операции
    ======================================== */

    function confirmOperation() {
        const form = pendingForm;

        if (!form || submitting) {
            return;
        }

        pendingForm = null;

        confirmDialog.close();

        confirmedForm = form;

        try {

            form.requestSubmit();

        } finally {

            confirmedForm = null;
        }
    }


    /* ========================================
       Отправка формы операции
    ======================================== */

    function submitOperation(event) {
        const form = event.currentTarget;

        if (submitting) {
            event.preventDefault();

            return;
        }

        if (confirmedForm !== form) {

            event.preventDefault();

            openConfirmDialog(form);

            return;
        }

        setSubmitting(true, form);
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
        closeGroupDialog
    );

    dialogCancel.addEventListener(
        "click",
        closeGroupDialog
    );

    groupName.addEventListener(
        "input",
        updateFormState
    );

    groupSpecialization.addEventListener(
        "change",
        updateFormState
    );

    groupForm.addEventListener(
        "submit",
        submitGroup
    );


    // Запрет закрытия через Escape
    // во время выполнения операции

    groupDialog.addEventListener("cancel", event => {

        if (submitting) {
            event.preventDefault();
        }
    });


    /* ========================================
       События подтверждения операций
    ======================================== */

    for (const form of actionForms) {

        form.addEventListener(
            "submit",
            submitOperation
        );
    }

    confirmClose.addEventListener(
        "click",
        cancelOperation
    );

    confirmCancel.addEventListener(
        "click",
        cancelOperation
    );

    confirmAction.addEventListener(
        "click",
        confirmOperation
    );

    confirmDialog.addEventListener("cancel", event => {

        event.preventDefault();

        cancelOperation();
    });


    /* ========================================
       Восстановление состояния страницы
    ======================================== */

    window.addEventListener("pageshow", event => {

        setSubmitting(false);

        pendingForm = null;
        confirmedForm = null;

        if (event.persisted) {
            window.location.reload();
        }
    });


    /* ========================================
       Первоначальное состояние
    ======================================== */

    updateFormState();


    // Открытие формы при серверной ошибке

    if (groupDialog.dataset.open === "true") {
        groupDialog.showModal();
    }

})();