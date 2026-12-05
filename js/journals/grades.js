/* ========================================
   Основная логика журнала успеваемости
======================================== */

(() => {

    "use strict";


    /* ========================================
       Основные элементы страницы
    ======================================== */

    const gradesPage = document.getElementById("grades-page");

    if (!gradesPage) {
        return;
    }

    const journalId = gradesPage.dataset.journalId;

    const csrfToken = gradesPage.dataset.csrfToken;

    const maxRecords = Number(
        gradesPage.dataset.maxRecords
    );

    const maxCommentLength = Number(
        gradesPage.dataset.maxCommentLength
    );

    const API_URL = `/journals/${journalId}/grades`;


    /* ========================================
       Вспомогательная функция получения элементов
    ======================================== */

    function getElement(id) {

        return document.getElementById(id);

    }


    /* ========================================
       Элементы управления
    ======================================== */

    const refreshButton = getElement("grades-refresh");

    const transferAllButton = getElement("grades-transfer-all-button");

    const studentSearch = getElement("grades-student-search");

    const showInactive = getElement("grades-show-inactive");


    /* ========================================
       Элементы таблицы
    ======================================== */

    const table = getElement("grades-table");

    const tableWrapper = getElement("grades-table-wrapper");

    const tableHead = getElement("grades-table-head");

    const tableBody = getElement("grades-table-body");

    const emptyStudents = getElement("grades-empty-students");

    const emptySearch = getElement("grades-empty-search");

    const noTopics = getElement("grades-no-topics");


    /* ========================================
       Состояние сохранения
    ======================================== */

    const pageError = getElement("grades-error");

    const saveIndicator = getElement("grades-save-indicator");

    const saveMessage = getElement("grades-save-message");

    const readonlyNotice = getElement("grades-readonly-notice");

    const readonlyMessage = getElement("grades-readonly-message");

    const assistantNotice = getElement("grades-assistant-notice");


    /* ========================================
       Меню редактирования оценки
    ======================================== */

    const cellMenu = getElement("grades-cell-menu");

    const menuGradeOptions = getElement("grades-menu-grade-options");

    const menuCommentSection = getElement("grades-menu-comment-section");

    const menuActions = getElement("grades-menu-actions");

    const menuAuthorRow = getElement("grades-menu-author-row");

    const menuCreatedRow = getElement("grades-menu-created-row");

    const editCommentButton = getElement("grades-edit-comment");

    const transferCellButton = getElement("grades-transfer-cell-button");

    const resetCellButton = getElement("grades-reset-cell-button");

    const deleteCellButton = getElement("grades-delete-cell-button");


    /* ========================================
       Диалог редактирования комментария
    ======================================== */

    const commentDialog = getElement("grades-comment-dialog");

    const commentForm = getElement("grades-comment-form");

    const commentText = getElement("grades-comment-text");

    const commentLength = getElement("grades-comment-length");

    const commentError = getElement("grades-comment-error");

    const commentSubmit = getElement("grades-comment-submit");

    const commentDelete = getElement("grades-comment-delete");


    /* ========================================
       Диалог подтверждения переноса
    ======================================== */

    const transferDialog = getElement("grades-transfer-dialog");

    const transferDescription = getElement(
        "grades-transfer-description"
    );

    const transferTableBody = getElement(
        "grades-transfer-table-body"
    );

    const transferLimitNotice = getElement(
        "grades-transfer-limit-notice"
    );

    const transferConfirm = getElement("grades-transfer-confirm");

    const transferError = getElement("grades-transfer-error");

    const transferSubmit = getElement("grades-transfer-submit");


    /* ========================================
       Диалог сброса переноса
    ======================================== */

    const resetDialog = getElement("grades-reset-dialog");

    const resetConfirm = getElement("grades-reset-confirm");

    const resetError = getElement("grades-reset-error");

    const resetSubmit = getElement("grades-reset-submit");


    /* ========================================
       Диалог удаления оценки
    ======================================== */

    const deleteDialog = getElement("grades-delete-dialog");

    const deleteError = getElement("grades-delete-error");

    const deleteSubmit = getElement("grades-delete-submit");


    /* ========================================
       Состояние журнала
    ======================================== */

    let canEdit = gradesPage.dataset.canEdit === "true";

    let canDelete = gradesPage.dataset.canDelete === "true";

    let canTransfer = gradesPage.dataset.canTransfer === "true";

    let isBusy = false;

    let needsRefresh = false;

    let selectedCell = null;

    let commentRecord = null;

    let resetRecord = null;

    let deleteRecord = null;

    let transferRecords = [];

    let activeMenu = null;

    let activeMenuAnchor = null;


    /* ========================================
       Вспомогательные функции
    ======================================== */

    // создание HTML-элемента

    function createElement(tag, className = "", text = null) {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== null && text !== undefined) {
            element.textContent = text;
        }

        return element;

    }


    // создание SVG-иконки

    function createIcon(paths, className = "nav-icon") {

        const namespace = "http://www.w3.org/2000/svg";

        const svg = document.createElementNS(
            namespace,
            "svg"
        );

        svg.setAttribute("class", className);

        svg.setAttribute("viewBox", "0 0 24 24");

        svg.setAttribute("aria-hidden", "true");

        for (const value of paths) {

            const path = document.createElementNS(
                namespace,
                "path"
            );

            path.setAttribute("d", value);

            svg.appendChild(path);

        }

        return svg;

    }


    // обновление текста элемента

    function setText(id, value) {

        const element = getElement(id);

        if (element) {
            element.textContent = value ?? "";
        }

    }


    // изменение видимости элемента

    function setHidden(element, value) {

        if (element) {
            element.hidden = value;
        }

    }


    // отображение ошибки

    function showError(element, message) {

        if (!element) {
            return;
        }

        element.textContent = message;

        element.hidden = false;

    }


    // скрытие ошибки

    function hideError(element) {

        if (!element) {
            return;
        }

        element.textContent = "";

        element.hidden = true;

    }


    // отображение уведомления

    function notify(message, type = "success") {

        if (typeof showNotification === "function") {

            showNotification(
                message,
                type
            );

        }

    }


    // нормализация строки поиска

    function normalizeSearch(value) {

        return String(value || "")
            .trim()
            .toLocaleLowerCase("ru-RU")
            .replaceAll("ё", "е");

    }


    // получение числового значения оценки

    function parseGrade(value) {

        if (
            value === ""
            || value === null
            || value === undefined
        ) {

            return null;

        }

        const grade = Number(value);

        if (![2, 3, 4, 5].includes(grade)) {

            return null;

        }

        return grade;

    }


    // форматирование даты выставления оценки

    function formatDate(value) {

        if (!value) {
            return "—";
        }

        let source = String(value).replace(" ", "T");

        // даты без часового пояса считаются UTC

        if (
            /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/
                .test(source)
        ) {

            source += "Z";

        }

        const date = new Date(source);

        if (Number.isNaN(date.getTime())) {

            return value;

        }

        return date.toLocaleString("ru-RU", {

            day: "2-digit",

            month: "2-digit",

            year: "numeric",

            hour: "2-digit",

            minute: "2-digit"

        });

    }


    /* ========================================
       Работа с Web API
    ======================================== */

    async function gradesRequest(
        method,
        path = "",
        data = undefined
    ) {

        const headers = {
            "Accept": "application/json"
        };

        if (method !== "GET") {

            headers["X-CSRF-Token"] = csrfToken;

        }

        const options = {
            method: method,

            headers: headers,

            credentials: "same-origin",

            cache: "no-store"
        };

        if (data !== undefined) {

            headers["Content-Type"] = "application/json";

            options.body = JSON.stringify(data);

        }

        let response;

        try {

            response = await fetch(
                `${API_URL}${path}`,
                options
            );

        } catch (error) {

            const requestError = new Error(
                "Не удалось связаться с сервером"
            );

            requestError.status = 0;

            throw requestError;

        }


        // проверка авторизации

        if (response.status === 401) {

            window.location.assign("/login");

            const error = new Error(
                "Срок действия сеанса истёк"
            );

            error.status = 401;

            throw error;

        }


        // получение ответа

        let result;

        try {

            result = await response.json();

        } catch (error) {

            const requestError = new Error(
                "Сервер вернул некорректный ответ"
            );

            requestError.status = response.ok
                ? 502
                : response.status;

            throw requestError;

        }


        // обработка ошибок API

        if (!response.ok) {

            let message = "Не удалось выполнить запрос";

            if (typeof result.detail === "string") {

                message = result.detail;

            } else if (
                result.detail
                && typeof result.detail.message === "string"
            ) {

                message = result.detail.message;

            } else if (response.status === 422) {

                message = "Проверьте введённые данные";

            }

            const error = new Error(message);

            error.status = response.status;

            throw error;

        }

        return result;

    }


    /* ========================================
       Получение данных темы
    ======================================== */

    function getTopic(topicId) {

        if (!tableHead) {
            return null;
        }

        const columns = tableHead.querySelectorAll(
            ".grades-topic-column"
        );

        for (const column of columns) {

            if (column.dataset.topicId !== topicId) {

                continue;

            }

            return {
                id: topicId,

                name: column.dataset.topicName,

                position: column.dataset.topicPosition,

                element: column
            };

        }

        return null;

    }


    /* ========================================
       Получение данных ячейки
    ======================================== */

    function getCellRecord(cell) {

        if (!cell) {
            return null;
        }

        const row = cell.closest(
            ".grades-student-row"
        );

        const topic = getTopic(
            cell.dataset.topicId
        );

        if (!row || !topic) {

            return null;

        }

        return {
            element: cell,

            id: cell.dataset.gradeId || null,

            studentId: cell.dataset.studentId,

            studentName: row.dataset.studentName,

            isActive: row.dataset.isActive === "true",

            topicId: cell.dataset.topicId,

            topicName: topic.name,

            topicPosition: topic.position,

            grade: parseGrade(
                cell.dataset.grade
            ),

            transferredGrade: parseGrade(
                cell.dataset.transferredGrade
            ),

            status: cell.dataset.status,

            statusName: cell.dataset.statusName,

            transferStatusName: cell.dataset.transferStatusName,

            hasGrade: cell.dataset.hasGrade === "true",

            canEdit: cell.dataset.canEdit === "true",

            canComment: cell.dataset.canComment === "true",

            canDelete: cell.dataset.canDelete === "true",

            canTransfer: cell.dataset.canTransfer === "true",

            canResetTransfer: (
                cell.dataset.canResetTransfer === "true"
            ),

            comment: cell.dataset.comment || "",

            authorName: cell.dataset.authorName || "",

            createdAt: cell.dataset.createdAt || ""
        };

    }


    // поиск ячейки по идентификаторам

    function findCell(studentId, topicId) {

        if (!tableBody) {
            return null;
        }

        const rows = tableBody.querySelectorAll(
            ".grades-student-row"
        );

        for (const row of rows) {

            if (row.dataset.studentId !== studentId) {

                continue;

            }

            const cells = row.querySelectorAll(
                ".grades-cell"
            );

            for (const cell of cells) {

                if (cell.dataset.topicId === topicId) {

                    return cell;

                }

            }

        }

        return null;

    }


    /* ========================================
       Состояние сохранения
    ======================================== */

    function setSaveState(state, message) {

        if (saveIndicator) {

            saveIndicator.dataset.state = state;

        }

        if (saveMessage) {

            saveMessage.textContent = message;

        }

    }


    // блокировка операций

    function setBusy(value) {

        isBusy = value;

        if (tableWrapper) {

            tableWrapper.setAttribute(
                "aria-busy",
                String(value)
            );

        }

        updateControls();

    }


    // обновление доступности элементов управления

    function updateControls() {

        const editingDisabled = (
            isBusy
            || needsRefresh
        );

        refreshButton.disabled = isBusy;

        if (transferAllButton) {

            transferAllButton.hidden = !canTransfer;

            const hasPending = Boolean(
                tableBody?.querySelector(
                    '.grades-cell[data-can-transfer="true"]'
                )
            );

            transferAllButton.disabled = (
                editingDisabled
                || !canTransfer
                || !hasPending
            );

        }


        // блокировка элементов таблицы

        if (table) {

            const buttons = table.querySelectorAll(
                "button[data-action]"
            );

            for (const button of buttons) {

                button.disabled = isBusy;

            }

        }


        // управление комментариями

        commentSubmit.disabled = (
            editingDisabled
            || !canEdit
            || !commentRecord?.canComment
        );

        commentDelete.disabled = (
            editingDisabled
            || !canEdit
            || !commentRecord?.canComment
            || !commentRecord?.comment
        );

        commentText.disabled = (
            editingDisabled
            || !canEdit
        );


        // подтверждение переноса

        transferConfirm.disabled = (
            editingDisabled
            || !canTransfer
            || transferRecords.length === 0
            || transferRecords.length > maxRecords
        );

        transferSubmit.disabled = (
            transferConfirm.disabled
            || !transferConfirm.checked
        );


        // сброс переноса

        resetConfirm.disabled = (
            editingDisabled
            || !canTransfer
            || !resetRecord?.canResetTransfer
        );

        resetSubmit.disabled = (
            resetConfirm.disabled
            || !resetConfirm.checked
        );


        // удаление оценки

        deleteSubmit.disabled = (
            editingDisabled
            || !canDelete
            || !deleteRecord?.canDelete
        );


        // блокировка закрытия диалогов во время запроса

        const closeButtons = gradesPage.querySelectorAll(
            "[data-close-dialog]"
        );

        for (const button of closeButtons) {

            button.disabled = isBusy;

        }

    }


    // необходимость повторной загрузки данных

    function requireRefresh(message) {

        needsRefresh = true;

        closeMenus();

        showError(
            pageError,
            message
        );

        setSaveState(
            "error",
            "Необходимо обновить журнал"
        );

        updateControls();

    }


    /* ========================================
       Поиск и фильтрация студентов
    ======================================== */

    function filterStudents() {

        if (!tableBody) {

            return;

        }

        const query = normalizeSearch(
            studentSearch.value
        );

        const includeInactive = showInactive.checked;

        const rows = tableBody.querySelectorAll(
            ".grades-student-row"
        );

        let visibleCount = 0;

        for (const row of rows) {

            const name = normalizeSearch(
                row.dataset.studentName
            );

            const isActive = (
                row.dataset.isActive === "true"
            );

            const matchesSearch = name.includes(query);

            const matchesActivity = (
                includeInactive
                || isActive
            );

            // определение видимости студента

            const visible = (
                matchesSearch
                && matchesActivity
            );

            row.hidden = !visible;

            if (visible) {

                visibleCount++;

            }

        }


        // обновление количества студентов

        setText(
            "grades-visible-students-count",
            visibleCount
        );

        setText(
            "grades-students-count",
            rows.length
        );

        emptyStudents.hidden = rows.length !== 0;

        emptySearch.hidden = (
            rows.length === 0
            || visibleCount !== 0
        );

    }


    /* ========================================
       Формирование заголовков таблицы
    ======================================== */

    function renderTableHead(data) {

        const row = document.createElement("tr");


        // номер студента

        const numberColumn = createElement(
            "th",
            "grades-number-column",
            "№"
        );

        numberColumn.scope = "col";

        row.appendChild(numberColumn);


        // ФИО студента

        const studentColumn = createElement(
            "th",
            "grades-student-column",
            "ФИО студента"
        );

        studentColumn.scope = "col";

        row.appendChild(studentColumn);


        // темы дисциплины

        for (const topic of data.topics) {

            const column = createElement(
                "th",
                "grades-topic-column"
            );

            column.scope = "col";

            column.dataset.topicId = topic.id;

            column.dataset.topicName = topic.name;

            column.dataset.topicPosition = topic.position;

            column.dataset.canEdit = String(
                topic.can_edit
            );

            column.title = (
                `${topic.position}. ${topic.name}`
            );


            // ограничение доступа к теме

            if (
                data.can_edit
                && !topic.can_edit
            ) {

                column.classList.add(
                    "grades-topic-restricted"
                );

            }


            // заголовок темы

            const header = createElement(
                "div",
                "grades-topic-header"
            );

            const name = createElement(
                "span",
                "grades-topic-name",
                topic.name
            );

            header.appendChild(name);


            // ограничение доступа к теме

            if (
                data.can_edit
                && !topic.can_edit
            ) {

                const lock = createElement(
                    "span",
                    "grades-topic-lock"
                );

                lock.title = (
                    "Редактирование темы недоступно"
                );

                lock.appendChild(
                    createIcon([
                        "M5 11h14v10H5z",
                        "M8 11V7a4 4 0 0 1 8 0v4"
                    ])
                );

                header.appendChild(lock);

            }

            column.appendChild(header);

            row.appendChild(column);

        }


        // количество задолженностей

        const debtColumn = createElement(
            "th",
            "grades-statistics-column grades-debt-column",
            "Долги"
        );

        debtColumn.scope = "col";

        debtColumn.title = (
            "Количество несданных работ "
            + "и неудовлетворительных оценок"
        );

        row.appendChild(debtColumn);

        tableHead.replaceChildren(row);

    }


    /* ========================================
       Формирование ячейки оценки
    ======================================== */

    function createGradeCell(
        student,
        topic,
        record
    ) {

        const cell = createElement(
            "td",
            "grades-cell"
        );

        if (!record.can_edit) {

            cell.classList.add(
                "grades-cell-readonly"
            );

        }


        // основные данные

        cell.dataset.studentId = student.id;

        cell.dataset.topicId = topic.id;

        cell.dataset.gradeId = record.id || "";

        cell.dataset.grade = record.grade ?? "";

        cell.dataset.transferredGrade = (
            record.transferred_grade ?? ""
        );


        // состояния оценки

        cell.dataset.status = record.status;

        cell.dataset.statusName = record.status_name;

        cell.dataset.transferStatusName = (
            record.transfer_status_name
        );

        cell.dataset.hasGrade = String(
            record.has_grade
        );


        // полномочия пользователя

        cell.dataset.canEdit = String(
            record.can_edit
        );

        cell.dataset.canComment = String(
            record.can_comment
        );

        cell.dataset.canDelete = String(
            record.can_delete
        );

        cell.dataset.canTransfer = String(
            record.can_transfer
        );

        cell.dataset.canResetTransfer = String(
            record.can_reset_transfer
        );


        // дополнительные данные

        cell.dataset.comment = record.comment || "";

        cell.dataset.authorName = record.author_name || "";

        cell.dataset.createdAt = record.created_at || "";


        // описание оценки

        const title = record.comment

            ? `${record.status_name}: ${record.comment}`

            : record.status_name;


        // доступность открытия меню

        const canOpenMenu = (
            record.can_edit
            || record.can_comment
            || record.can_delete
            || record.can_transfer
            || record.can_reset_transfer
            || record.has_grade
        );


        // интерактивная ячейка

        if (canOpenMenu) {

            const button = createElement(
                "button",
                "grades-cell-button"
            );

            button.type = "button";

            button.dataset.action = "open-cell";

            button.title = title;

            button.setAttribute(
                "aria-haspopup",
                "dialog"
            );

            button.setAttribute(
                "aria-label",

                `${student.full_name}, `
                + `тема ${topic.position}: `
                + (
                    record.has_grade
                        ? record.grade
                        : "Оценка отсутствует"
                )
            );

            if (record.comment) {

                button.classList.add(
                    "grades-cell-commented"
                );

            }

            const value = createElement(
                "span",
                "grades-cell-value",
                record.grade ?? ""
            );

            button.appendChild(value);

            cell.appendChild(button);

        } else {

            // ячейка в режиме просмотра

            const value = createElement(
                "span",
                "grades-cell-value",
                record.grade ?? ""
            );

            value.title = title;

            value.setAttribute(
                "aria-label",
                record.status_name
            );

            cell.appendChild(value);

        }

        return cell;

    }


    /* ========================================
       Формирование строк студентов
    ======================================== */

    function renderTableBody(data) {

        const fragment = document.createDocumentFragment();

        for (const student of data.students) {

            const row = createElement(
                "tr",
                "grades-student-row"
            );

            row.dataset.studentId = student.id;

            row.dataset.studentName = student.full_name;

            row.dataset.isActive = String(
                student.is_active
            );


            // неактивный студент

            if (!student.is_active) {

                row.classList.add(
                    "grades-student-inactive"
                );

                row.hidden = !showInactive.checked;

            }


            // номер студента

            const number = createElement(
                "td",
                "grades-number-column",
                student.number
            );

            row.appendChild(number);


            // ФИО студента

            const studentColumn = createElement(
                "th",
                "grades-student-column"
            );

            studentColumn.scope = "row";

            studentColumn.title = student.full_name;

            const studentInfo = createElement(
                "div",
                "grades-student-info"
            );

            const studentName = createElement(
                "span",
                "grades-student-name",
                student.full_name
            );

            studentInfo.appendChild(studentName);


            // состояние студента

            if (!student.is_active) {

                const studentStatus = createElement(
                    "span",
                    "grades-student-status",
                    "Неактивен"
                );

                studentInfo.appendChild(studentStatus);

            }

            studentColumn.appendChild(studentInfo);

            row.appendChild(studentColumn);


            // оценки по темам дисциплины

            for (const topic of data.topics) {

                const record = student.grades[topic.id];

                const cell = createGradeCell(
                    student,
                    topic,
                    record
                );

                row.appendChild(cell);

            }


            // количество задолженностей

            const debtCount = (
                student.statistics.debt_count
            );

            const debtColumn = createElement(
                "td",
                "grades-statistics-column grades-debt-column",
                debtCount
            );

            debtColumn.dataset.statistic = (
                "debt-count"
            );

            debtColumn.dataset.hasDebt = String(
                debtCount > 0
            );

            row.appendChild(debtColumn);

            fragment.appendChild(row);

        }

        tableBody.replaceChildren(fragment);

    }


    /* ========================================
       Обновление основной информации
    ======================================== */

    function renderSummary(data) {

        setText(
            "grades-group-name",
            data.journal.group_name
        );

        setText(
            "grades-year-name",
            data.journal.year_name
        );

        setText(
            "grades-course-number",
            data.journal.course_number
        );

        setText(
            "grades-semester",
            data.journal.semester
        );

        setText(
            "grades-table-topics-count",
            data.topics_count
        );

        setText(
            "grades-allowed-topics-count",
            data.permissions.allowed_topic_ids.length
        );

        setText(
            "grades-all-topics-count",
            data.topics_count
        );

    }


    /* ========================================
       Обновление полномочий пользователя
    ======================================== */

    function renderPermissions(data) {

        canEdit = data.can_edit;

        canDelete = data.can_delete;

        canTransfer = data.can_transfer;

        gradesPage.dataset.canEdit = String(canEdit);

        gradesPage.dataset.canDelete = String(canDelete);

        gradesPage.dataset.canTransfer = String(canTransfer);


        // режим просмотра

        const readonly = (
            !canEdit
            && !canDelete
            && !canTransfer
        );

        readonlyNotice.hidden = !readonly;

        if (readonly) {

            if (!data.journal.group_is_active) {

                readonlyMessage.textContent = (
                    "Учебная группа деактивирована. "
                    + "Изменение оценок недоступно."
                );

            } else if (!data.journal.is_active) {

                readonlyMessage.textContent = (
                    "Учебный журнал деактивирован."
                );

            } else {

                readonlyMessage.textContent = (
                    "У вас нет полномочий для изменения "
                    + "оценок данного журнала."
                );

            }

        }


        // ограниченные полномочия ассистента

        assistantNotice.hidden = (
            !canEdit
            || canTransfer
        );

        updateControls();

    }


    /* ========================================
       Обновление всей таблицы
    ======================================== */

    function renderGrades(data) {

        const previousScrollLeft = tableWrapper.scrollLeft;

        const previousScrollTop = tableWrapper.scrollTop;


        // закрытие открытых меню

        closeMenus();


        // обновление данных

        renderTableHead(data);

        renderTableBody(data);

        renderSummary(data);

        renderPermissions(data);


        // обновление состояния таблицы

        noTopics.hidden = data.topics.length !== 0;

        filterStudents();


        // восстановление положения прокрутки

        tableWrapper.scrollLeft = previousScrollLeft;

        tableWrapper.scrollTop = previousScrollTop;

    }


    /* ========================================
       Получение актуальных данных журнала
    ======================================== */

    async function reloadGrades() {

        const data = await gradesRequest(
            "GET",
            "/data"
        );

        renderGrades(data);

        needsRefresh = false;

        hideError(pageError);

        updateControls();

        return data;

    }


    /* ========================================
       Ручное обновление журнала
    ======================================== */

    async function refreshGrades() {

        if (isBusy) {
            return;
        }


        // первоначальная загрузка завершилась ошибкой

        if (!table) {

            window.location.reload();

            return;

        }

        closeMenus();

        setBusy(true);

        setSaveState(
            "saving",
            "Обновление журнала..."
        );

        try {

            await reloadGrades();

            setSaveState(
                "saved",
                "Журнал обновлён"
            );

        } catch (error) {

            requireRefresh(
                "Не удалось обновить журнал: "
                + error.message
            );

            notify(
                error.message,
                "error"
            );

        } finally {

            setBusy(false);

        }

    }


    /* ========================================
       Закрытие диалогов изменения данных
    ======================================== */

    function closeMutationDialogs() {

        const dialogs = [
            commentDialog,
            transferDialog,
            resetDialog,
            deleteDialog
        ];

        for (const dialog of dialogs) {

            if (dialog.open) {

                dialog.close();

            }

        }

        commentRecord = null;

        resetRecord = null;

        deleteRecord = null;

        transferRecords = [];

    }


    /* ========================================
       Выполнение операций изменения
    ======================================== */

    async function executeMutation(
        request,
        successMessage,
        errorElement = null
    ) {

        if (
            isBusy
            || needsRefresh
        ) {

            return false;

        }

        hideError(errorElement);

        hideError(pageError);

        closeMenus();

        setBusy(true);

        setSaveState(
            "saving",
            "Сохранение изменений..."
        );

        let mutationConfirmed = false;

        try {

            // выполнение операции

            await request();

            mutationConfirmed = true;


            // получение подтверждённых данных

            await reloadGrades();

            setSaveState(
                "saved",
                "Все изменения сохранены"
            );

            notify(successMessage);

            return true;

        } catch (error) {

            // изменение сохранено,
            // но обновить таблицу не удалось

            if (mutationConfirmed) {

                requireRefresh(
                    "Изменение сохранено, но не удалось "
                    + "обновить таблицу. "
                    + "Обновите журнал перед продолжением работы."
                );

                notify(
                    "Изменение сохранено. "
                    + "Необходимо обновить журнал.",
                    "error"
                );

                return true;

            }


            // неопределённый результат запроса

            if (
                error.status === 0
                || error.status >= 500
                || error.status === undefined
            ) {

                const message = (
                    "Не удалось подтвердить сохранение. "
                    + "Изменение могло быть выполнено на сервере. "
                    + "Обновите журнал перед повторной попыткой."
                );

                requireRefresh(message);

                showError(
                    errorElement,
                    message
                );

                notify(
                    message,
                    "error"
                );

                return false;

            }


            // изменение оценки, полномочий
            // или состояния журнала

            if (
                error.status === 403
                || error.status === 404
                || error.status === 409
            ) {

                closeMutationDialogs();

                try {

                    await reloadGrades();

                    showError(
                        pageError,
                        error.message
                    );

                } catch (refreshError) {

                    requireRefresh(
                        "Не удалось получить актуальное "
                        + "состояние журнала. "
                        + "Обновите страницу."
                    );

                }

                if (!needsRefresh) {

                    setSaveState(
                        "error",
                        error.message
                    );

                }

                notify(
                    error.message,
                    "error"
                );

                return false;

            }


            // операция отклонена сервером

            showError(
                errorElement || pageError,
                error.message
            );

            setSaveState(
                "error",
                error.message
            );

            notify(
                error.message,
                "error"
            );

            return false;

        } finally {

            setBusy(false);

        }

    }


    /* ========================================
       Позиционирование контекстных меню
    ======================================== */

    function positionMenu(menu, anchor) {

        const margin = 12;

        const gap = 6;

        const anchorRect = anchor.getBoundingClientRect();

        const menuRect = menu.getBoundingClientRect();

        let left = anchorRect.left;

        let top = anchorRect.bottom + gap;


        // проверка правой границы

        if (
            left + menuRect.width
            > window.innerWidth - margin
        ) {

            left = (
                window.innerWidth
                - menuRect.width
                - margin
            );

        }


        // проверка нижней границы

        if (
            top + menuRect.height
            > window.innerHeight - margin
        ) {

            top = (
                anchorRect.top
                - menuRect.height
                - gap
            );

        }


        // ограничение положения меню

        left = Math.max(
            margin,
            left
        );

        top = Math.max(
            margin,

            Math.min(
                top,

                window.innerHeight
                - menuRect.height
                - margin
            )
        );

        menu.style.left = `${left}px`;

        menu.style.top = `${top}px`;

    }


    /* ========================================
       Открытие и закрытие меню
    ======================================== */

    function closeMenus(restoreFocus = false) {

        const previousAnchor = activeMenuAnchor;

        cellMenu.hidden = true;

        if (selectedCell) {

            selectedCell.element.classList.remove(
                "grades-cell-selected"
            );

        }

        selectedCell = null;

        activeMenu = null;

        activeMenuAnchor = null;

        if (previousAnchor) {

            previousAnchor.setAttribute(
                "aria-expanded",
                "false"
            );

            if (
                restoreFocus
                && previousAnchor.isConnected
            ) {

                previousAnchor.focus({
                    preventScroll: true
                });

            }

        }

    }


    function openMenu(menu, anchor) {

        menu.hidden = false;

        activeMenu = menu;

        activeMenuAnchor = anchor;

        anchor.setAttribute(
            "aria-expanded",
            "true"
        );

        positionMenu(
            menu,
            anchor
        );

        const buttons = Array.from(
            menu.querySelectorAll("button")
        );

        const availableButtons = buttons.filter(
            button => (
                !button.disabled
                && !button.closest("[hidden]")
            )
        );

        const firstButton = (

            availableButtons.find(
                button => button.classList.contains(
                    "grades-grade-selected"
                )
            )

            || availableButtons[0]

        );

        if (firstButton) {

            firstButton.focus({
                preventScroll: true
            });

        } else {

            menu.tabIndex = -1;

            menu.focus({
                preventScroll: true
            });

        }

    }


    /* ========================================
       Открытие меню оценки
    ======================================== */

    function openCellMenu(button) {

        if (isBusy) {
            return;
        }


        // повторное нажатие закрывает меню

        if (activeMenuAnchor === button) {

            closeMenus(true);

            return;

        }

        const cell = button.closest(
            ".grades-cell"
        );

        const record = getCellRecord(cell);

        if (!record) {

            return;

        }

        closeMenus();

        selectedCell = record;

        cell.classList.add(
            "grades-cell-selected"
        );


        // основная информация

        setText(
            "grades-menu-student-name",
            record.studentName
        );

        setText(
            "grades-menu-topic-name",

            `${record.topicPosition}. `
            + record.topicName
        );

        setText(
            "grades-menu-current-grade",
            record.grade ?? "—"
        );

        setText(
            "grades-menu-transferred-grade",
            record.transferredGrade ?? "—"
        );

        setText(
            "grades-menu-transfer-status",
            record.transferStatusName
        );


        // информация об авторе

        setHidden(
            menuAuthorRow,
            !record.authorName
        );

        setText(
            "grades-menu-author-name",
            record.authorName
        );


        // дата выставления оценки

        setHidden(
            menuCreatedRow,
            !record.createdAt
        );

        setText(
            "grades-menu-created-at",
            formatDate(record.createdAt)
        );


        // комментарий к оценке

        menuCommentSection.hidden = (
            !record.comment
        );

        setText(
            "grades-menu-comment-text",
            record.comment
        );


        // доступность выставления оценки

        const allowEdit = (
            canEdit
            && record.canEdit
            && !needsRefresh
        );

        menuGradeOptions.hidden = !allowEdit;

        const options = menuGradeOptions.querySelectorAll(
            ".grades-grade-option"
        );

        for (const option of options) {

            const selected = (
                Number(option.dataset.grade)
                === record.grade
            );

            option.classList.toggle(
                "grades-grade-selected",
                selected
            );

            option.setAttribute(
                "aria-pressed",
                String(selected)
            );

            option.disabled = !allowEdit;

        }


        // доступность дополнительных действий

        editCommentButton.hidden = (
            !canEdit
            || !record.canComment
            || needsRefresh
        );

        transferCellButton.hidden = (
            !canTransfer
            || !record.canTransfer
            || needsRefresh
        );

        resetCellButton.hidden = (
            !canTransfer
            || !record.canResetTransfer
            || needsRefresh
        );

        deleteCellButton.hidden = (
            !canDelete
            || !record.canDelete
            || needsRefresh
        );

        menuActions.hidden = (
            editCommentButton.hidden
            && transferCellButton.hidden
            && resetCellButton.hidden
            && deleteCellButton.hidden
        );


        // название действия с комментарием

        const commentButtonLabel = (
            editCommentButton.querySelector("span")
        );

        if (commentButtonLabel) {

            commentButtonLabel.textContent = record.comment

                ? "Изменить комментарий"

                : "Добавить комментарий";

        }

        openMenu(
            cellMenu,
            button
        );

    }


    /* ========================================
       Выставление и изменение оценки
    ======================================== */

    async function changeGrade(value) {

        if (
            !selectedCell
            || !selectedCell.canEdit
            || !canEdit
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        const grade = parseGrade(value);

        if (grade === null) {

            return;

        }

        const record = selectedCell;


        // оценка не изменилась

        if (record.grade === grade) {

            closeMenus(true);

            return;

        }

        record.element.classList.add(
            "grades-cell-saving"
        );


        // сохранение оценки

        const success = await executeMutation(

            () => gradesRequest(
                "PATCH",

                "/cell",

                {
                    student_id: record.studentId,

                    topic_id: record.topicId,

                    grade: grade,

                    expected_grade: record.grade
                }
            ),

            "Оценка сохранена"

        );

        record.element.classList.remove(
            "grades-cell-saving"
        );


        // выделение ячейки при ошибке

        const currentCell = findCell(
            record.studentId,
            record.topicId
        );

        if (
            !success
            && currentCell
        ) {

            currentCell.classList.add(
                "grades-cell-error"
            );

            window.setTimeout(() => {

                currentCell.classList.remove(
                    "grades-cell-error"
                );

            }, 2000);

        }


        // восстановление фокуса

        const button = currentCell?.querySelector(
            ".grades-cell-button"
        );

        if (
            button
            && !button.disabled
            && !button.closest("[hidden]")
        ) {

            button.focus({
                preventScroll: true
            });

        }

    }


    /* ========================================
       Редактирование комментариев
    ======================================== */

    // обновление счётчика символов

    function updateCommentLength() {

        commentLength.textContent = Array.from(
            commentText.value
        ).length;

    }


    // открытие диалога комментария

    function openCommentDialog() {

        if (
            !selectedCell
            || !selectedCell.canComment
            || !canEdit
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        commentRecord = {
            ...selectedCell
        };

        closeMenus();

        hideError(commentError);

        setText(
            "grades-comment-description",

            `${commentRecord.studentName} — `
            + `${commentRecord.topicPosition}. `
            + commentRecord.topicName
        );

        commentText.value = commentRecord.comment;

        updateCommentLength();

        updateControls();

        commentDialog.showModal();

        commentText.focus();

    }


    // сохранение комментария

    async function saveComment(remove = false) {

        if (
            !commentRecord
            || !commentRecord.canComment
            || !canEdit
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        const record = commentRecord;

        const comment = remove

            ? null

            : commentText.value.trim() || null;


        // проверка длины комментария

        if (
            comment !== null
            && Array.from(comment).length > maxCommentLength
        ) {

            showError(
                commentError,
                "Превышена допустимая длина комментария"
            );

            return;

        }


        // комментарий не изменился

        if (
            (comment || "")
            === record.comment
        ) {

            commentDialog.close();

            return;

        }


        // сохранение комментария

        const success = await executeMutation(

            () => gradesRequest(
                "PATCH",

                "/cell",

                {
                    student_id: record.studentId,

                    topic_id: record.topicId,

                    grade: record.grade,

                    expected_grade: record.grade,

                    comment: comment
                }
            ),

            comment === null

                ? "Комментарий удалён"

                : "Комментарий сохранён",

            commentError

        );

        if (success) {

            commentDialog.close();

            commentRecord = null;

        }

    }


    /* ========================================
       Получение оценок для переноса
    ======================================== */

    function getPendingRecords() {

        const records = [];

        if (
            !tableBody
            || !canTransfer
        ) {

            return records;

        }

        const cells = tableBody.querySelectorAll(
            '.grades-cell[data-can-transfer="true"]'
        );

        for (const cell of cells) {

            const record = getCellRecord(cell);

            if (
                !record
                || !record.hasGrade
                || !record.canTransfer
                || record.grade === null
            ) {

                continue;

            }

            records.push(record);

        }

        return records;

    }


    /* ========================================
       Формирование списка переносимых оценок
    ======================================== */

    function renderTransferRecords() {

        const fragment = document.createDocumentFragment();

        const previewRecords = transferRecords.slice(
            0,
            maxRecords
        );

        for (const record of previewRecords) {

            const row = document.createElement("tr");


            // ФИО студента

            const studentName = record.isActive

                ? record.studentName

                : `${record.studentName} (неактивен)`;

            const studentColumn = createElement(
                "td",
                "",
                studentName
            );


            // тема дисциплины

            const topicColumn = createElement(
                "td",
                "",

                `${record.topicPosition}. `
                + record.topicName
            );


            // текущая оценка

            const gradeColumn = createElement(
                "td",
                "",
                record.grade
            );

            if (record.transferredGrade !== null) {

                gradeColumn.title = (
                    "Ранее перенесённая оценка: "
                    + record.transferredGrade
                );

            }

            row.append(
                studentColumn,
                topicColumn,
                gradeColumn
            );

            fragment.appendChild(row);

        }

        transferTableBody.replaceChildren(
            fragment
        );

        setText(
            "grades-transfer-count",
            transferRecords.length
        );

        transferLimitNotice.hidden = (
            transferRecords.length <= maxRecords
        );

    }


    /* ========================================
       Открытие диалога переноса
    ======================================== */

    function openTransferDialog(
        records,
        description
    ) {

        if (
            !canTransfer
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        if (!records.length) {

            notify(
                "Нет оценок, ожидающих переноса",
                "error"
            );

            return;

        }

        transferRecords = records.map(
            record => ({
                ...record
            })
        );

        closeMenus();

        hideError(transferError);

        transferConfirm.checked = false;

        transferDescription.textContent = description;

        renderTransferRecords();

        updateControls();

        transferDialog.showModal();

    }


    /* ========================================
       Подтверждение переноса одной оценки
    ======================================== */

    function openCellTransferDialog() {

        if (
            !selectedCell
            || !selectedCell.canTransfer
        ) {

            return;

        }

        const record = selectedCell;

        openTransferDialog(

            [record],

            `${record.studentName} — `
            + `${record.topicPosition}. `
            + record.topicName

        );

    }


    /* ========================================
       Подтверждение переноса всего журнала
    ======================================== */

    function openAllTransferDialog() {

        const records = getPendingRecords();

        openTransferDialog(

            records,

            "Подтверждение переноса всех ожидающих "
            + "переноса оценок текущего журнала, "
            + "включая оценки скрытых студентов."

        );

    }


    /* ========================================
       Выполнение подтверждения переноса
    ======================================== */

    async function confirmTransfer() {

        if (
            !canTransfer
            || isBusy
            || needsRefresh
            || !transferConfirm.checked
            || transferRecords.length === 0
            || transferRecords.length > maxRecords
        ) {

            return;

        }


        // подготовка записей

        const records = transferRecords.map(
            record => ({
                student_id: record.studentId,

                topic_id: record.topicId,

                grade: record.grade
            })
        );


        // подтверждение переноса

        const success = await executeMutation(

            () => gradesRequest(
                "POST",

                "/transfer",

                {
                    records: records
                }
            ),

            "Перенос оценок подтверждён",

            transferError

        );

        if (success) {

            transferDialog.close();

            transferRecords = [];

        }

    }


    /* ========================================
       Сброс отметки переноса
    ======================================== */

    // открытие диалога сброса

    function openResetDialog() {

        if (
            !selectedCell
            || !selectedCell.canResetTransfer
            || !canTransfer
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        resetRecord = {
            ...selectedCell
        };

        closeMenus();

        hideError(resetError);

        resetConfirm.checked = false;

        setText(
            "grades-reset-student-name",
            resetRecord.studentName
        );

        setText(
            "grades-reset-topic-name",

            `${resetRecord.topicPosition}. `
            + resetRecord.topicName
        );

        setText(
            "grades-reset-current-grade",
            resetRecord.grade ?? "—"
        );

        setText(
            "grades-reset-transferred-grade",
            resetRecord.transferredGrade ?? "—"
        );

        updateControls();

        resetDialog.showModal();

    }


    // сброс переноса

    async function resetTransfer() {

        if (
            !resetRecord
            || !resetRecord.canResetTransfer
            || !canTransfer
            || isBusy
            || needsRefresh
            || !resetConfirm.checked
        ) {

            return;

        }

        const record = resetRecord;

        const success = await executeMutation(

            () => gradesRequest(
                "POST",

                "/transfer/reset",

                {
                    records: [
                        {
                            student_id: record.studentId,

                            topic_id: record.topicId,

                            expected_transferred_grade: (
                                record.transferredGrade
                            )
                        }
                    ]
                }
            ),

            "Отметка переноса сброшена",

            resetError

        );

        if (success) {

            resetDialog.close();

            resetRecord = null;

        }

    }


    /* ========================================
       Удаление оценки
    ======================================== */

    // открытие диалога подтверждения

    function openDeleteDialog() {

        if (
            !selectedCell
            || !selectedCell.canDelete
            || !canDelete
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        deleteRecord = {
            ...selectedCell
        };

        closeMenus();

        hideError(deleteError);

        setText(
            "grades-delete-student-name",
            deleteRecord.studentName
        );

        setText(
            "grades-delete-topic-name",

            `${deleteRecord.topicPosition}. `
            + deleteRecord.topicName
        );

        setText(
            "grades-delete-current-grade",
            deleteRecord.grade ?? "—"
        );

        updateControls();

        deleteDialog.showModal();

    }


    // удаление оценки

    async function deleteGrade() {

        if (
            !deleteRecord
            || !deleteRecord.canDelete
            || !canDelete
            || isBusy
            || needsRefresh
        ) {

            return;

        }

        const record = deleteRecord;

        const params = new URLSearchParams({
            student_id: record.studentId,

            topic_id: record.topicId
        });

        const success = await executeMutation(

            () => gradesRequest(
                "DELETE",

                `/cell?${params.toString()}`
            ),

            "Оценка удалена",

            deleteError

        );

        if (success) {

            deleteDialog.close();

            deleteRecord = null;

        }

    }


    /* ========================================
       Обработчики событий таблицы
    ======================================== */

    table?.addEventListener("click", event => {

        const button = event.target.closest(
            "button[data-action]"
        );

        if (
            !button
            || button.disabled
            || isBusy
        ) {

            return;

        }

        const action = button.dataset.action;

        switch (action) {

            case "open-cell":

                openCellMenu(button);

                break;

        }

    });


    /* ========================================
       Обработчики меню оценки
    ======================================== */

    menuGradeOptions.addEventListener("click", event => {

        const button = event.target.closest(
            ".grades-grade-option"
        );

        if (
            !button
            || button.disabled
        ) {

            return;

        }

        changeGrade(
            button.dataset.grade
        );

    });

    editCommentButton.addEventListener(
        "click",
        openCommentDialog
    );

    transferCellButton.addEventListener(
        "click",
        openCellTransferDialog
    );

    resetCellButton.addEventListener(
        "click",
        openResetDialog
    );

    deleteCellButton.addEventListener(
        "click",
        openDeleteDialog
    );


    /* ========================================
       Закрытие контекстных меню
    ======================================== */

    // нажатие вне меню

    document.addEventListener("click", event => {

        if (!activeMenu) {

            return;

        }

        if (
            activeMenu.contains(event.target)
            || activeMenuAnchor?.contains(event.target)
        ) {

            return;

        }

        closeMenus();

    });


    // закрытие клавишей Escape

    document.addEventListener("keydown", event => {

        if (
            event.key === "Escape"
            && activeMenu
        ) {

            event.preventDefault();

            closeMenus(true);

        }

    });


    // закрытие при прокрутке таблицы

    tableWrapper?.addEventListener(
        "scroll",

        () => closeMenus()
    );


    // закрытие при изменении размера окна

    window.addEventListener(
        "resize",

        () => closeMenus()
    );


    // закрытие при прокрутке страницы

    document.addEventListener("scroll", event => {

        if (
            activeMenu
            && !activeMenu.contains(event.target)
        ) {

            closeMenus();

        }

    }, true);


    /* ========================================
       Обработчики диалоговых окон
    ======================================== */

    const closeDialogButtons = gradesPage.querySelectorAll(
        "[data-close-dialog]"
    );

    for (const button of closeDialogButtons) {

        button.addEventListener("click", () => {

            if (isBusy) {

                return;

            }

            const dialog = getElement(
                button.dataset.closeDialog
            );

            dialog?.close();

        });

    }


    // запрет закрытия во время сохранения

    for (const dialog of [

        commentDialog,

        transferDialog,

        resetDialog,

        deleteDialog

    ]) {

        dialog.addEventListener("cancel", event => {

            if (isBusy) {

                event.preventDefault();

            }

        });

    }


    /* ========================================
       Очистка данных диалогов
    ======================================== */

    commentDialog.addEventListener("close", () => {

        commentRecord = null;

        hideError(commentError);

        updateControls();

    });

    transferDialog.addEventListener("close", () => {

        transferRecords = [];

        transferConfirm.checked = false;

        transferTableBody.replaceChildren();

        hideError(transferError);

        updateControls();

    });

    resetDialog.addEventListener("close", () => {

        resetRecord = null;

        resetConfirm.checked = false;

        hideError(resetError);

        updateControls();

    });

    deleteDialog.addEventListener("close", () => {

        deleteRecord = null;

        hideError(deleteError);

        updateControls();

    });


    /* ========================================
       Обработчики комментариев
    ======================================== */

    commentText.addEventListener(
        "input",
        updateCommentLength
    );

    commentForm.addEventListener("submit", event => {

        event.preventDefault();

        saveComment();

    });

    commentDelete.addEventListener("click", () => {

        saveComment(true);

    });


    /* ========================================
       Обработчики подтверждения переноса
    ======================================== */

    transferAllButton?.addEventListener(
        "click",
        openAllTransferDialog
    );

    transferConfirm.addEventListener(
        "change",
        updateControls
    );

    transferSubmit.addEventListener(
        "click",
        confirmTransfer
    );


    /* ========================================
       Обработчики сброса переноса
    ======================================== */

    resetConfirm.addEventListener(
        "change",
        updateControls
    );

    resetSubmit.addEventListener(
        "click",
        resetTransfer
    );


    /* ========================================
       Обработчики удаления оценки
    ======================================== */

    deleteSubmit.addEventListener(
        "click",
        deleteGrade
    );


    /* ========================================
       Обработчики инструментов таблицы
    ======================================== */

    studentSearch?.addEventListener("input", () => {

        closeMenus();

        filterStudents();

    });

    showInactive?.addEventListener("change", () => {

        closeMenus();

        filterStudents();

    });


    /* ========================================
       Обновление журнала
    ======================================== */

    refreshButton.addEventListener(
        "click",
        refreshGrades
    );


    /* ========================================
       Восстановление страницы из кэша браузера
    ======================================== */

    window.addEventListener("pageshow", event => {

        if (event.persisted) {

            window.location.reload();

        }

    });


    /* ========================================
       Инициализация страницы
    ======================================== */

    if (table) {

        // неактивные студенты по умолчанию скрыты

        showInactive.checked = false;


        // первоначальная фильтрация

        filterStudents();

        updateControls();

        setSaveState(
            "idle",
            "Журнал загружен"
        );

    }

})();
