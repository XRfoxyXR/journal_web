(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const page = document.getElementById("admin-user-page");


    // Подтверждение действий

    const confirmDialog = document.getElementById("confirm-dialog");

    const confirmTitle = document.getElementById("confirm-title");
    const confirmMessage = document.getElementById("confirm-message");

    const confirmCancel = document.getElementById("confirm-cancel");
    const confirmAction = document.getElementById("confirm-action");


    // Код доступа

    const accessCode = document.getElementById("user-access-code");
    const copyCodeButton = document.getElementById("copy-code-button");


    // Новый код собственного аккаунта

    const ownCode = document.getElementById("new-own-code");
    const copyOwnCodeButton = document.getElementById("copy-own-code");


    // Авторизационные сеансы

    const sessionDates = page.querySelectorAll(".session-date");


    // Формы

    const forms = page.querySelectorAll('form[method="post"]');


    /* ========================================
       Состояние страницы
    ======================================== */

    let pendingForm = null;

    let confirmedForm = null;

    let submitting = false;


    /* ========================================
       Подтверждение действий
    ======================================== */

    function confirmOperation(form) {
        if (confirmDialog.open || submitting) {
            return;
        }

        pendingForm = form;

        confirmTitle.textContent =
            form.dataset.confirmTitle ||
            "Подтверждение действия";

        confirmMessage.textContent =
            form.dataset.confirmMessage ||
            "Выполнить выбранное действие?";

        confirmAction.textContent =
            form.dataset.confirmAction ||
            "Подтвердить";

        confirmDialog.showModal();

        confirmCancel.focus();
    }


    function cancelConfirmation() {
        pendingForm = null;

        confirmDialog.close();
    }


    function acceptConfirmation() {
        const form = pendingForm;

        pendingForm = null;

        confirmDialog.close();

        if (!form || submitting) {
            return;
        }

        confirmedForm = form;

        try {
            form.requestSubmit();

        } finally {
            confirmedForm = null;
        }
    }


    /* ========================================
       Состояние выполнения операции
    ======================================== */

    function setSubmitting(value) {
        submitting = value;

        page.setAttribute(
            "aria-busy",
            String(value)
        );

        for (const form of forms) {
            const buttons = form.querySelectorAll(
                'button[type="submit"]'
            );

            for (const button of buttons) {

                if (value) {
                    button.dataset.previousDisabled =
                        String(button.disabled);

                    button.disabled = true;

                } else if (
                    button.dataset.previousDisabled !== undefined
                ) {
                    button.disabled =
                        button.dataset.previousDisabled === "true";

                    delete button.dataset.previousDisabled;
                }
            }
        }
    }


    /* ========================================
       Отправка формы
    ======================================== */

    function submitForm(event) {
        const form = event.currentTarget;

        if (submitting) {
            event.preventDefault();

            return;
        }

        // Подтверждение опасных действий

        if (
            form.hasAttribute("data-confirm-title") &&
            confirmedForm !== form
        ) {
            event.preventDefault();

            confirmOperation(form);

            return;
        }

        // Отправка обычной HTML-формы

        setSubmitting(true);
    }


    /* ========================================
       Копирование кода доступа
    ======================================== */

    async function copyCode(input) {
        if (!input || !input.value) {
            return;
        }

        try {
            await navigator.clipboard.writeText(
                input.value
            );

            showNotification(
                "Код доступа скопирован",
                "success"
            );

        } catch {
            input.type = "text";

            input.focus();

            input.select();

            showNotification(
                "Скопируйте выделенный код вручную",
                "info"
            );
        }
    }


    /* ========================================
       Очистка конфиденциальных данных
    ======================================== */

    function clearAccessCode(input) {
        if (!input) {
            return;
        }

        input.value = "";

        input.removeAttribute("value");

        input.type = "password";
    }


    function clearSensitiveData() {
        clearAccessCode(accessCode);

        clearAccessCode(ownCode);

        if (copyCodeButton) {
            copyCodeButton.disabled = true;
        }

        if (copyOwnCodeButton) {
            copyOwnCodeButton.disabled = true;
        }
    }


    /* ========================================
       Форматирование даты и времени
    ======================================== */

    function formatDate(value) {
        if (!value) {
            return "—";
        }

        let dateValue = String(value).trim();

        // API хранит даты сеансов в UTC.
        // При отсутствии смещения указываем UTC явно.

        if (
            !/(Z|[+-]\d{2}:\d{2})$/i.test(dateValue)
        ) {
            dateValue =
                dateValue.replace(" ", "T") + "Z";
        }

        const date = new Date(dateValue);

        if (Number.isNaN(date.getTime())) {
            return "—";
        }

        return new Intl.DateTimeFormat(
            "ru-RU",
            {
                dateStyle: "short",
                timeStyle: "short"
            }
        ).format(date);
    }


    function formatSessionDates() {
        for (const element of sessionDates) {
            element.textContent = formatDate(
                element.getAttribute("datetime")
            );
        }
    }


    /* ========================================
       События подтверждения действий
    ======================================== */

    confirmCancel.addEventListener(
        "click",
        cancelConfirmation
    );

    confirmAction.addEventListener(
        "click",
        acceptConfirmation
    );

    confirmDialog.addEventListener("cancel", event => {
        event.preventDefault();

        cancelConfirmation();
    });


    /* ========================================
       События отправки форм
    ======================================== */

    for (const form of forms) {
        form.addEventListener(
            "submit",
            submitForm
        );
    }


    /* ========================================
       События управления кодом
    ======================================== */

    if (copyCodeButton && accessCode) {

        copyCodeButton.addEventListener("click", () => {
            copyCode(accessCode);
        });
    }


    /* ========================================
       Новый код собственного аккаунта
    ======================================== */

    if (copyOwnCodeButton && ownCode) {

        copyOwnCodeButton.addEventListener("click", () => {
            copyCode(ownCode);
        });
    }


    /* ========================================
       Очистка конфиденциальных данных
    ======================================== */

    window.addEventListener(
        "pagehide",
        clearSensitiveData
    );


    /* ========================================
       Восстановление состояния страницы
    ======================================== */

    window.addEventListener("pageshow", event => {

        setSubmitting(false);

        // При восстановлении страницы из кеша
        // повторно проверяем авторизацию

        if (event.persisted) {

            if (ownCode) {
                window.location.replace("/login");

            } else {
                window.location.reload();
            }
        }
    });


    /* ========================================
       Первоначальное состояние
    ======================================== */

    formatSessionDates();

})();