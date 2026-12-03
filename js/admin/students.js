(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const createButton = document.getElementById("create-student-button");

    const editButtons = document.querySelectorAll(".edit-student-button");


    // Добавление и редактирование студента

    const studentDialog = document.getElementById("student-dialog");

    const dialogTitle = document.getElementById("student-dialog-title");
    const dialogDescription = document.getElementById("student-dialog-description");

    const dialogClose = document.getElementById("student-dialog-close");
    const dialogCancel = document.getElementById("student-dialog-cancel");

    const studentForm = document.getElementById("student-form");

    const studentSurname = document.getElementById("student-surname");
    const studentFirstname = document.getElementById("student-firstname");
    const studentMiddlename = document.getElementById("student-middlename");

    const studentGroup = document.getElementById("student-group");
    const studentGroupHint = document.getElementById("student-group-hint");

    const studentNotice = document.getElementById("student-form-notice");

    const studentSubmit = document.getElementById("student-submit");
    const studentError = document.getElementById("student-form-error");

    // Массовое добавление студентов

    const bulkButton = document.getElementById("bulk-students-button");

    const bulkDialog = document.getElementById("bulk-students-dialog");

    const bulkClose = document.getElementById("bulk-students-dialog-close");
    const bulkCancel = document.getElementById("bulk-students-dialog-cancel");

    const bulkForm = document.getElementById("bulk-students-form");

    const bulkGroup = document.getElementById("bulk-students-group");
    const bulkText = document.getElementById("bulk-students-text");

    const bulkPreviewButton = document.getElementById("bulk-students-preview-button");
    const bulkSubmit = document.getElementById("bulk-students-submit");

    const bulkPreview = document.getElementById("bulk-students-preview");
    const bulkErrors = document.getElementById("bulk-students-errors");
    const bulkError = document.getElementById("bulk-students-error");

    const bulkChanged = document.getElementById("bulk-students-changed");


    // Подтверждение операций

    const actionForms = document.querySelectorAll(".student-action-form");

    const confirmDialog = document.getElementById("confirm-dialog");

    const confirmTitle = document.getElementById("confirm-dialog-title");
    const confirmMessage = document.getElementById("confirm-dialog-message");

    const confirmClose = document.getElementById("confirm-dialog-close");
    const confirmCancel = document.getElementById("confirm-dialog-cancel");
    const confirmAction = document.getElementById("confirm-dialog-action");


    /* ========================================
       Состояние страницы
    ======================================== */

    let editing = Boolean(studentDialog.dataset.editId);

    let originalGroupId =
        studentDialog.dataset.originalGroupId || "";

    const selectedGroupId =
        studentDialog.dataset.selectedGroupId || "";

    let submitting = false;

    let pendingForm = null;
    let confirmedForm = null;

    const disabledStates = new Map();

    let bulkPreviewValid = !bulkSubmit.disabled;

    let bulkAction = "";


    /* ========================================
       Проверка доступности учебной группы
    ======================================== */

    function isGroupAvailable(option) {
        if (!option || !option.value) {
            return false;
        }

        return (
            option.dataset.active === "true" ||
            (
                editing &&
                option.value === originalGroupId
            )
        );
    }


    /* ========================================
       Обновление списка доступных групп
    ======================================== */

    function updateAvailableGroups(preferredGroupId = "") {

        for (const option of studentGroup.options) {

            if (!option.value) {
                continue;
            }

            const available = isGroupAvailable(option);

            option.disabled = !available;
            option.hidden = !available;
        }


        // Выбор учебной группы

        studentGroup.value = preferredGroupId;

        const selectedOption =
            studentGroup.selectedOptions[0];

        if (!isGroupAvailable(selectedOption)) {
            studentGroup.value = "";
        }
    }


    /* ========================================
       Проверка заполнения формы
    ======================================== */

    function updateFormState() {
        const selectedOption =
            studentGroup.selectedOptions[0];

        studentSubmit.disabled =
            submitting ||
            !studentSurname.value.trim() ||
            !studentFirstname.value.trim() ||
            !isGroupAvailable(selectedOption);
    }


    /* ========================================
       Очистка сообщения об ошибке
    ======================================== */

    function clearFormError() {
        studentError.textContent = "";

        studentError.hidden = true;
    }


    /* ========================================
       Открытие окна добавления
    ======================================== */

    function openCreateDialog() {
        if (
            studentDialog.open ||
            submitting ||
            createButton.disabled
        ) {
            return;
        }

        editing = false;

        originalGroupId = "";

        studentForm.action =
            "/admin/students/create";

        dialogTitle.textContent =
            "Добавление студента";

        dialogDescription.textContent =
            "Укажите данные нового студента";

        studentSubmit.textContent =
            "Добавить";

        studentGroupHint.textContent =
            "Для добавления доступны только " +
            "активные учебные группы.";

        studentNotice.textContent =
            "Новый студент автоматически получает " +
            "статус активного и добавляется " +
            "в выбранную учебную группу.";


        // Очистка полей ФИО

        studentSurname.value = "";
        studentFirstname.value = "";
        studentMiddlename.value = "";


        // Выбор группы из установленного фильтра

        updateAvailableGroups(selectedGroupId);

        clearFormError();

        updateFormState();

        studentDialog.showModal();

        studentSurname.focus();
    }


    /* ========================================
       Открытие окна редактирования
    ======================================== */

    function openEditDialog(button) {
        if (
            studentDialog.open ||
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

        originalGroupId =
            button.dataset.groupId || "";

        studentForm.action =
            `/admin/students/${id}/update`;

        dialogTitle.textContent =
            "Редактирование студента";

        dialogDescription.textContent =
            "Измените информацию о студенте";

        studentSubmit.textContent =
            "Сохранить изменения";

        studentGroupHint.textContent =
            "Перевод возможен только " +
            "в активную учебную группу.";

        studentNotice.textContent =
            "Перевод студента в другую группу невозможен, " +
            "если у него имеются оценки, записи посещаемости " +
            "или результаты промежуточной аттестации.";


        // Заполнение полей ФИО

        studentSurname.value =
            button.dataset.surname || "";

        studentFirstname.value =
            button.dataset.firstname || "";

        studentMiddlename.value =
            button.dataset.middlename || "";


        // Выбор текущей учебной группы

        updateAvailableGroups(originalGroupId);

        clearFormError();

        updateFormState();

        studentDialog.showModal();

        studentSurname.focus();
    }


    /* ========================================
       Закрытие окна студента
    ======================================== */

    function closeStudentDialog() {
        if (submitting) {
            return;
        }

        studentDialog.close();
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

        // Блокировка массового добавления

        setButtonDisabled(bulkButton, value);

        setButtonDisabled(bulkClose, value);
        setButtonDisabled(bulkCancel, value);

        setButtonDisabled(bulkPreviewButton, value);
        setButtonDisabled(bulkSubmit, value);

        bulkForm.setAttribute(
            "aria-busy",
            String(value && activeForm === bulkForm)
        );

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

        if (value && activeForm === studentForm) {

            studentSubmit.textContent = editing
                ? "Сохранение..."
                : "Добавление...";

        } else {

            studentSubmit.textContent = editing
                ? "Сохранить изменения"
                : "Добавить";
        }

        studentForm.setAttribute(
            "aria-busy",
            String(value && activeForm === studentForm)
        );

        updateFormState();
        updateBulkFormState();
    }


    /* ========================================
       Отправка формы студента
    ======================================== */

    function submitStudent(event) {
        const selectedOption =
            studentGroup.selectedOptions[0];

        if (
            submitting ||
            studentSubmit.disabled ||
            !studentSurname.value.trim() ||
            !studentFirstname.value.trim() ||
            !isGroupAvailable(selectedOption)
        ) {
            event.preventDefault();

            return;
        }


        // Удаление лишних пробелов

        studentSurname.value =
            studentSurname.value.trim();

        studentFirstname.value =
            studentFirstname.value.trim();

        studentMiddlename.value =
            studentMiddlename.value.trim();

        clearFormError();

        setSubmitting(true, studentForm);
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
       Массовое добавление студентов
    ======================================== */

    function updateBulkFormState() {
        const available =
            !submitting &&
            Boolean(bulkGroup.value) &&
            Boolean(bulkText.value.trim());

        bulkPreviewButton.disabled = !available;

        bulkSubmit.disabled =
            !available ||
            !bulkPreviewValid;
    }


    function openBulkDialog() {
        if (
            submitting ||
            bulkButton.disabled ||
            bulkDialog.open
        ) {
            return;
        }

        updateBulkFormState();

        bulkDialog.showModal();

        bulkText.focus();
    }


    function closeBulkDialog() {
        if (submitting) {
            return;
        }

        bulkDialog.close();
    }


    /* ========================================
       Изменение проверенного списка
    ======================================== */

    function invalidateBulkPreview() {

        if (bulkPreviewValid || bulkPreview) {
            bulkChanged.hidden = false;
        }

        bulkPreviewValid = false;

        if (bulkPreview) {
            bulkPreview.hidden = true;
        }

        if (bulkErrors) {
            bulkErrors.hidden = true;
        }

        bulkError.hidden = true;

        updateBulkFormState();
    }


    /* ========================================
       Отправка формы массового добавления
    ======================================== */

    function submitBulkStudents(event) {
        const action =
            event.submitter?.value || "preview";

        if (
            submitting ||
            !bulkGroup.value ||
            !bulkText.value.trim() ||
            !["preview", "create"].includes(action) ||
            (action === "create" && !bulkPreviewValid)
        ) {
            event.preventDefault();

            return;
        }

        bulkAction = action;

        setSubmitting(true, bulkForm);
    }


    /* ========================================
       События добавления и редактирования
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
        closeStudentDialog
    );

    dialogCancel.addEventListener(
        "click",
        closeStudentDialog
    );

    studentSurname.addEventListener(
        "input",
        updateFormState
    );

    studentFirstname.addEventListener(
        "input",
        updateFormState
    );

    studentMiddlename.addEventListener(
        "input",
        updateFormState
    );

    studentGroup.addEventListener(
        "change",
        updateFormState
    );

    studentForm.addEventListener(
        "submit",
        submitStudent
    );


    // Запрет закрытия через Escape
    // во время выполнения операции

    studentDialog.addEventListener("cancel", event => {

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
       События массового добавления
    ======================================== */

    bulkButton.addEventListener(
        "click",
        openBulkDialog
    );

    bulkClose.addEventListener(
        "click",
        closeBulkDialog
    );

    bulkCancel.addEventListener(
        "click",
        closeBulkDialog
    );

    bulkGroup.addEventListener(
        "change",
        invalidateBulkPreview
    );

    bulkText.addEventListener(
        "input",
        invalidateBulkPreview
    );

    bulkForm.addEventListener(
        "submit",
        submitBulkStudents
    );


    // Передача выбранного действия в HTML-форме

    bulkForm.addEventListener("formdata", event => {

        if (bulkAction) {
            event.formData.set(
                "action",
                bulkAction
            );
        }
    });


    // Запрет закрытия во время выполнения операции

    bulkDialog.addEventListener("cancel", event => {

        if (submitting) {
            event.preventDefault();
        }
    });


    /* ========================================
       Восстановление состояния страницы
    ======================================== */

    window.addEventListener("pageshow", event => {

        bulkAction = "";

        setSubmitting(false);

        pendingForm = null;
        confirmedForm = null;

        if (event.persisted) {
            window.location.replace("/admin/students");
        }
    });


    /* ========================================
       Первоначальное состояние
    ======================================== */

    updateAvailableGroups(studentGroup.value);

    updateFormState();

    updateBulkFormState();


    // Открытие формы при серверной ошибке

    if (studentDialog.dataset.open === "true") {
        studentDialog.showModal();
    }


    // Открытие массового добавления
    // после проверки списка или серверной ошибки

    if (bulkDialog.dataset.open === "true") {
        bulkDialog.showModal();
    }

})();