(() => {

    // Элементы страницы

    const form = document.getElementById("login-form");
    const code = document.getElementById("access-code");
    const toggle = document.getElementById("code-toggle");
    const submit = document.getElementById("login-submit");
    const label = document.getElementById("login-submit-label");


    // Состояние формы

    let submitting = false;

    const retryAfter = Number(form.dataset.retryAfter) || 0;

    const blockedUntil = Date.now() + retryAfter * 1000;


    // Показ и скрытие кода

    toggle.addEventListener("click", () => {
        const visible = code.type === "password";

        code.type = visible ? "text" : "password";

        toggle.classList.toggle("is-visible", visible);

        const title = visible
            ? "Скрыть код"
            : "Показать код";

        toggle.title = title;

        toggle.setAttribute("aria-label", title);

        toggle.setAttribute(
            "aria-pressed",
            String(visible)
        );
    });


    // Обновление состояния кнопки

    function updateState() {
        const remaining = Math.max(
            0,
            Math.ceil((blockedUntil - Date.now()) / 1000)
        );

        submit.disabled =
            submitting ||
            remaining > 0 ||
            !code.validity.valid ||
            code.value.length !== 12;

        toggle.disabled = submitting;

        code.readOnly = submitting;

        submit.classList.toggle(
            "is-loading",
            submitting
        );

        form.setAttribute(
            "aria-busy",
            String(submitting)
        );

        if (submitting) {
            label.textContent = "Выполняется вход...";
        } else if (remaining > 0) {
            label.textContent = `Повторить через ${remaining} сек.`;
        } else {
            label.textContent = "Войти в систему";
        }

        return remaining;
    }


    // Ввод кода

    code.addEventListener("input", () => {
        code.value = code.value.toUpperCase();

        updateState();
    });


    // Отправка обычной HTML-формы

    form.addEventListener("submit", event => {
        if (submitting || Date.now() < blockedUntil) {
            event.preventDefault();

            return;
        }

        submitting = true;

        updateState();
    });


    // Обратный отсчёт блокировки

    if (retryAfter > 0) {
        const timer = setInterval(() => {
            if (updateState() === 0) {
                clearInterval(timer);
            }
        }, 1000);
    }


    // Восстановление состояния страницы

    window.addEventListener("pageshow", () => {
        submitting = false;

        updateState();
    });


    // Первоначальное состояние

    updateState();

})();