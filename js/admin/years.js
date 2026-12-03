(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const createButton = document.getElementById("create-year-button");

    const editButtons = document.querySelectorAll(".edit-year-button");


    // Создание и редактирование учебного года

    const yearDialog = document.getElementById("year-dialog");

    const dialogTitle = document.getElementById("year-dialog-title");
    const dialogDescription = document.getElementById("year-dialog-description");

    const dialogClose = document.getElementById("year-dialog-close");
    const dialogCancel = document.getElementById("year-dialog-cancel");

    const yearForm = document.getElementById("year-form");

    const yearStartDate = document.getElementById("year-start-date");
    const yearEndDate = document.getElementById("year-end-date");

    const yearNotice = document.getElementById("year-form-notice");

    const yearSubmit = document.getElementById("year-submit");

    const yearError = document.getElementById("year-form-error");
    const yearDateError = document.getElementById("year-date-error");


    // Предварительная информация об учебном годе

    const yearPreview = document.getElementById("year-preview");

    const previewName = document.getElementById("year-preview-name");
    const previewDuration = document.getElementById("year-preview-duration");
    const previewStatus = document.getElementById("year-preview-status");


    // Подтверждение операций

    const actionForms = document.querySelectorAll(".year-action-form");

    const confirmDialog = document.getElementById("confirm-dialog");

    const confirmTitle = document.getElementById("confirm-dialog-title");
    const confirmMessage = document.getElementById("confirm-dialog-message");

    const confirmClose = document.getElementById("confirm-dialog-close");
    const confirmCancel = document.getElementById("confirm-dialog-cancel");
    const confirmAction = document.getElementById("confirm-dialog-action");


    /* ========================================
       Настройки
    ======================================== */

    const DAY_MS = 86400000;

    const today = yearDialog.dataset.today;


    /* ========================================
       Состояние страницы
    ======================================== */

    let editing = Boolean(yearDialog.dataset.editId);

    let submitting = false;

    let pendingForm = null;
    let confirmedForm = null;

    const disabledStates = new Map();


    /* ========================================
       Преобразование даты
    ======================================== */

    function parseDate(value) {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
            return null;
        }

        const timestamp = Date.parse(
            `${value}T00:00:00Z`
        );

        if (!Number.isFinite(timestamp)) {
            return null;
        }

        const date = new Date(timestamp);

        if (date.toISOString().slice(0, 10) !== value) {
            return null;
        }

        return date;
    }


    /* ========================================
       Проверка дат учебного года
    ======================================== */

    function validateDates() {
        const startDate = parseDate(
            yearStartDate.value
        );

        const endDate = parseDate(
            yearEndDate.value
        );

        if (!startDate || !endDate) {
            return false;
        }

        return startDate.getTime() < endDate.getTime();
    }


    /* ========================================
       Определение статуса учебного года
    ======================================== */

    function getYearStatus(startDate, endDate) {
        if (today < startDate) {

            return {
                name: "Предстоящий",
                className: "preview-upcoming"
            };
        }

        if (today > endDate) {

            return {
                name: "Прошедший",
                className: "preview-past"
            };
        }

        return {
            name: "Текущий",
            className: "preview-current"
        };
    }


    /* ========================================
       Очистка предварительной информации
    ======================================== */

    function clearPreview() {
        yearPreview.hidden = true;

        previewName.textContent = "—";
        previewDuration.textContent = "—";
        previewStatus.textContent = "—";

        previewStatus.classList.remove(
            "preview-current",
            "preview-upcoming",
            "preview-past"
        );
    }


    /* ========================================
       Расчёт предварительной информации
    ======================================== */

    function updatePreview() {
        const startValue = yearStartDate.value;
        const endValue = yearEndDate.value;

        const startDate = parseDate(startValue);
        const endDate = parseDate(endValue);


        // Проверка заполнения полей

        if (!startDate || !endDate) {

            yearDateError.hidden = true;

            clearPreview();

            return;
        }


        // Проверка порядка дат

        if (startDate.getTime() >= endDate.getTime()) {

            yearDateError.hidden = false;

            clearPreview();

            return;
        }

        yearDateError.hidden = true;


        // Формирование наименования учебного года

        const startYear = startDate.getUTCFullYear();
        const endYear = endDate.getUTCFullYear();

        previewName.textContent =
            `${startYear}/${endYear}`;


        // Расчёт продолжительности учебного года

        const duration = Math.round(
            (
                endDate.getTime() -
                startDate.getTime()
            ) / DAY_MS
        ) + 1;

        previewDuration.textContent =
            `${duration} дн.`;


        // Определение статуса учебного года

        const status = getYearStatus(
            startValue,
            endValue
        );

        previewStatus.textContent =
            status.name;

        previewStatus.classList.remove(
            "preview-current",
            "preview-upcoming",
            "preview-past"
        );

        previewStatus.classList.add(
            status.className
        );


        // Отображение предварительной информации

        yearPreview.hidden = false;
    }


    /* ========================================
       Проверка заполнения формы
    ======================================== */

    function updateFormState() {
        updatePreview();

        yearSubmit.disabled =
            submitting ||
            !validateDates();
    }


    /* ========================================
       Очистка сообщения об ошибке
    ======================================== */

    function clearFormError() {
        yearError.textContent = "";

        yearError.hidden = true;
    }


    /* ========================================
       Открытие окна создания
    ======================================== */

    function openCreateDialog() {
        if (
            yearDialog.open ||
            submitting
        ) {
            return;
        }

        editing = false;

        yearForm.action =
            "/admin/years/create";

        dialogTitle.textContent =
            "Создание учебного года";

        dialogDescription.textContent =
            "Укажите даты нового учебного периода";

        yearSubmit.textContent =
            "Создать";

        yearNotice.textContent =
            "Наименование и статус учебного года " +
            "определяются автоматически. " +
            "Учебные периоды не могут пересекаться.";


        // Очистка полей

        yearStartDate.value = "";
        yearEndDate.value = "";

        clearFormError();

        updateFormState();

        yearDialog.showModal();

        yearStartDate.focus();
    }


    /* ========================================
       Открытие окна редактирования
    ======================================== */

    function openEditDialog(button) {
        if (
            yearDialog.open ||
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

        yearForm.action =
            `/admin/years/${id}/update`;

        dialogTitle.textContent =
            "Редактирование учебного года";

        dialogDescription.textContent =
            "Измените границы учебного периода";

        yearSubmit.textContent =
            "Сохранить изменения";

        yearNotice.textContent =
            "Новый учебный период не должен пересекаться " +
            "с другими учебными годами. Существующие занятия " +
            "и ведомости аттестации должны оставаться " +
            "в пределах учебного периода.";


        // Заполнение полей

        yearStartDate.value =
            button.dataset.startDate || "";

        yearEndDate.value =
            button.dataset.endDate || "";

        clearFormError();

        updateFormState();

        yearDialog.showModal();

        yearStartDate.focus();
    }


    /* ========================================
       Закрытие окна учебного года
    ======================================== */

    function closeYearDialog() {
        if (submitting) {
            return;
        }

        yearDialog.close();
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

        if (value && activeForm === yearForm) {

            yearSubmit.textContent = editing
                ? "Сохранение..."
                : "Создание...";

        } else {

            yearSubmit.textContent = editing
                ? "Сохранить изменения"
                : "Создать";
        }

        yearForm.setAttribute(
            "aria-busy",
            String(value && activeForm === yearForm)
        );

        updateFormState();
    }


    /* ========================================
       Отправка формы учебного года
    ======================================== */

    function submitYear(event) {
        if (
            submitting ||
            yearSubmit.disabled ||
            !validateDates()
        ) {
            event.preventDefault();

            updateFormState();

            return;
        }

        clearFormError();

        setSubmitting(true, yearForm);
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
        closeYearDialog
    );

    dialogCancel.addEventListener(
        "click",
        closeYearDialog
    );


    // Изменение даты начала

    yearStartDate.addEventListener(
        "input",
        updateFormState
    );


    // Изменение даты окончания

    yearEndDate.addEventListener(
        "input",
        updateFormState
    );


    // Отправка формы

    yearForm.addEventListener(
        "submit",
        submitYear
    );


    // Запрет закрытия через Escape
    // во время выполнения операции

    yearDialog.addEventListener("cancel", event => {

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

    if (yearDialog.dataset.open === "true") {
        yearDialog.showModal();
    }

})();