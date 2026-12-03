(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const createUserButton = document.getElementById("create-user-button");

    const createDialog = document.getElementById("create-user-dialog");
    const createDialogClose = document.getElementById("create-dialog-close");
    const createDialogCancel = document.getElementById("create-dialog-cancel");

    const createForm = document.getElementById("create-user-form");
    const createName = document.getElementById("create-user-name");
    const createRoles = document.getElementById("create-user-roles");
    const createSubmit = document.getElementById("create-user-submit");


    /* ========================================
       Состояние страницы
    ======================================== */

    let userCreating = false;


    /* ========================================
       Получение выбранных ролей
    ======================================== */

    function getSelectedRoles() {
        return Array.from(
            createRoles.querySelectorAll(
                'input[name="roles"]:checked'
            )
        ).map(input => input.value);
    }


    /* ========================================
       Проверка совместимости ролей
    ======================================== */

    function updateRoleSelection() {
        const inputs = createRoles.querySelectorAll(
            'input[name="roles"]'
        );

        const selected = getSelectedRoles();

        const groupSelected = selected.includes("group");

        const personalRoleSelected = selected.some(
            role => role !== "group"
        );

        for (const input of inputs) {

            if (input.checked) {
                input.disabled = false;

            } else if (input.value === "group") {
                input.disabled = personalRoleSelected;

            } else {
                input.disabled = groupSelected;
            }
        }

        createSubmit.disabled =
            userCreating ||
            !createName.value.trim() ||
            selected.length === 0 ||
            (groupSelected && personalRoleSelected);
    }


    /* ========================================
       Открытие окна создания
    ======================================== */

    function openCreateDialog() {
        if (createDialog.open || userCreating) {
            return;
        }

        createDialog.showModal();

        updateRoleSelection();
    }


    /* ========================================
       Закрытие окна создания
    ======================================== */

    function closeCreateDialog() {
        if (userCreating) {
            return;
        }

        createDialog.close();
    }


    /* ========================================
       Состояние создания пользователя
    ======================================== */

    function setCreateLoading(loading) {
        userCreating = loading;

        createDialogClose.disabled = loading;
        createDialogCancel.disabled = loading;

        createSubmit.textContent = loading
            ? "Создание..."
            : "Создать";

        createForm.setAttribute(
            "aria-busy",
            String(loading)
        );

        updateRoleSelection();
    }


    /* ========================================
       Отправка формы
    ======================================== */

    function submitCreateUser(event) {

        if (userCreating || createSubmit.disabled) {
            event.preventDefault();

            return;
        }

        setCreateLoading(true);
    }


    /* ========================================
       События создания пользователя
    ======================================== */

    createUserButton.addEventListener(
        "click",
        openCreateDialog
    );

    createDialogClose.addEventListener(
        "click",
        closeCreateDialog
    );

    createDialogCancel.addEventListener(
        "click",
        closeCreateDialog
    );

    createName.addEventListener(
        "input",
        updateRoleSelection
    );

    createRoles.addEventListener(
        "change",
        updateRoleSelection
    );

    createForm.addEventListener(
        "submit",
        submitCreateUser
    );


    // Запрет закрытия через Escape
    // во время создания пользователя

    createDialog.addEventListener("cancel", event => {
        if (userCreating) {
            event.preventDefault();
        }
    });


    /* ========================================
       Восстановление состояния страницы
    ======================================== */

    window.addEventListener("pageshow", () => {
        setCreateLoading(false);
    });


    /* ========================================
       Первоначальное состояние
    ======================================== */

    updateRoleSelection();


    // Открытие формы при ошибке создания

    if (createDialog.dataset.open === "true") {
        openCreateDialog();
    }

})();