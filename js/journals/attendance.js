/* ========================================
   Основные элементы страницы
======================================== */

const attendancePage = document.getElementById("attendance-page");

const journalId = attendancePage.dataset.journalId;

const csrfToken = attendancePage.dataset.csrfToken;

const maxCommentLength = Number(
    attendancePage.dataset.maxCommentLength
);

const API_URL = `/journals/${journalId}/attendance`;


/* ========================================
   Элементы управления
======================================== */

const refreshButton = document.getElementById("attendance-refresh");

const createButton = document.getElementById("attendance-create-button");

const studentSearch = document.getElementById("attendance-student-search");

const showInactive = document.getElementById("attendance-show-inactive");

const scrollStart = document.getElementById("attendance-scroll-start");

const scrollEnd = document.getElementById("attendance-scroll-end");


/* ========================================
   Элементы таблицы
======================================== */

const table = document.getElementById("attendance-table");

const tableWrapper = document.getElementById("attendance-table-wrapper");

const tableHead = document.getElementById("attendance-table-head");

const tableBody = document.getElementById("attendance-table-body");

const emptyStudents = document.getElementById("attendance-empty-students");

const emptySearch = document.getElementById("attendance-empty-search");

const noLessons = document.getElementById("attendance-no-lessons");

const visibleStudentsCount = document.getElementById(
    "attendance-visible-students-count"
);

const studentsCount = document.getElementById(
    "attendance-students-count"
);

const tableLessonsCount = document.getElementById(
    "attendance-table-lessons-count"
);


/* ========================================
   Состояние сохранения
======================================== */

const pageError = document.getElementById("attendance-error");

const saveIndicator = document.getElementById("attendance-save-indicator");

const saveMessage = document.getElementById("attendance-save-message");

const readonlyNotice = document.getElementById(
    "attendance-readonly-notice"
);

const readonlyMessage = document.getElementById(
    "attendance-readonly-message"
);

const createNotice = document.getElementById(
    "attendance-create-notice"
);

const createMessage = document.getElementById(
    "attendance-create-message"
);


/* ========================================
   Меню редактирования ячейки
======================================== */

const cellMenu = document.getElementById("attendance-cell-menu");

const menuStudentName = document.getElementById(
    "attendance-menu-student-name"
);

const menuLessonDate = document.getElementById(
    "attendance-menu-lesson-date"
);

const menuStatuses = document.getElementById(
    "attendance-menu-statuses"
);

const editCommentButton = document.getElementById(
    "attendance-edit-comment"
);


/* ========================================
   Меню управления занятием
======================================== */

const lessonMenu = document.getElementById(
    "attendance-lesson-menu"
);

const lessonMenuDate = document.getElementById(
    "attendance-lesson-menu-date"
);

const deleteLessonButton = document.getElementById(
    "attendance-delete-lesson-button"
);


/* ========================================
   Диалог добавления занятия
======================================== */

const createDialog = document.getElementById(
    "attendance-create-dialog"
);

const createForm = document.getElementById(
    "attendance-create-form"
);

const lessonDateInput = document.getElementById(
    "attendance-lesson-date"
);

const lessonTimeInput = document.getElementById(
    "attendance-lesson-time"
);

const createError = document.getElementById(
    "attendance-create-error"
);

const createSubmit = document.getElementById(
    "attendance-create-submit"
);


/* ========================================
   Диалог редактирования комментария
======================================== */

const commentDialog = document.getElementById(
    "attendance-comment-dialog"
);

const commentForm = document.getElementById(
    "attendance-comment-form"
);

const commentDescription = document.getElementById(
    "attendance-comment-description"
);

const commentText = document.getElementById(
    "attendance-comment-text"
);

const commentLength = document.getElementById(
    "attendance-comment-length"
);

const commentError = document.getElementById(
    "attendance-comment-error"
);

const commentSubmit = document.getElementById(
    "attendance-comment-submit"
);

const commentDelete = document.getElementById(
    "attendance-comment-delete"
);


/* ========================================
   Диалог удаления занятия
======================================== */

const deleteDialog = document.getElementById(
    "attendance-delete-dialog"
);

const deleteDate = document.getElementById(
    "attendance-delete-date"
);

const deleteError = document.getElementById(
    "attendance-delete-error"
);

const deleteSubmit = document.getElementById(
    "attendance-delete-submit"
);


/* ========================================
   Состояние журнала
======================================== */

let canEdit = attendancePage.dataset.canEdit === "true";

let canCreate = attendancePage.dataset.canCreate === "true";

let isBusy = false;

let needsRefresh = false;

let selectedCell = null;

let selectedLesson = null;

let commentRecord = null;

let deletingLesson = null;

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

    const element = document.getElementById(id);

    if (element) {
        element.textContent = value;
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

        showNotification(message, type);

    }

}


/* ========================================
   Работа с датой и временем
======================================== */

// добавление ведущего нуля

function padNumber(value) {

    return String(value).padStart(2, "0");

}


// текущая локальная дата браузера

function getLocalDate() {

    const now = new Date();

    return [
        now.getFullYear(),
        padNumber(now.getMonth() + 1),
        padNumber(now.getDate())
    ].join("-");

}


// текущие локальные часы и минуты

function getLocalTime() {

    const now = new Date();

    return [
        padNumber(now.getHours()),
        padNumber(now.getMinutes())
    ].join(":");

}


// форматирование даты занятия

function formatLessonDate(value) {

    const [date, time] = value.split("T");

    const [year, month, day] = date.split("-");

    return `${day}.${month}.${year} ${time || ""}`.trim();

}


/* ========================================
   Работа с Web API
======================================== */

async function attendanceRequest(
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
        || !canEdit
    );

    if (refreshButton) {

        refreshButton.disabled = isBusy;

    }

    if (createButton) {

        createButton.hidden = !canEdit;

        createButton.disabled = (
            editingDisabled
            || !canCreate
        );

    }

    if (table) {

        const buttons = table.querySelectorAll(
            '[data-action="edit-cell"], '
            + '[data-action="lesson-menu"]'
        );

        for (const button of buttons) {

            button.disabled = editingDisabled;

        }

    }

    createSubmit.disabled = (
        editingDisabled
        || !canCreate
    );

    commentSubmit.disabled = editingDisabled;

    commentDelete.disabled = editingDisabled;

    deleteSubmit.disabled = editingDisabled;


    // блокировка закрытия диалогов во время запроса

    const closeButtons = attendancePage.querySelectorAll(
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

    showError(pageError, message);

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

    const query = studentSearch.value
        .trim()
        .toLocaleLowerCase("ru-RU")
        .replaceAll("ё", "е");

    const includeInactive = showInactive.checked;

    const rows = tableBody.querySelectorAll(
        ".attendance-student-row"
    );

    let visibleCount = 0;

    for (const row of rows) {

        const name = row.dataset.studentName
            .toLocaleLowerCase("ru-RU")
            .replaceAll("ё", "е");

        const isActive = (
            row.dataset.isActive === "true"
        );

        const matchesSearch = name.includes(query);

        const matchesActivity = (
            includeInactive
            || isActive
        );

        const visible = (
            matchesSearch
            && matchesActivity
        );

        row.hidden = !visible;

        if (visible) {

            visibleCount++;

        }

    }

    visibleStudentsCount.textContent = visibleCount;

    studentsCount.textContent = rows.length;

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
        "attendance-number-column",
        "№"
    );

    numberColumn.scope = "col";

    row.appendChild(numberColumn);


    // ФИО студента

    const studentColumn = createElement(
        "th",
        "attendance-student-column",
        "ФИО студента"
    );

    studentColumn.scope = "col";

    row.appendChild(studentColumn);


    // учебные занятия

    for (const lesson of data.lessons) {

        const column = createElement(
            "th",
            "attendance-lesson-column"
        );

        column.scope = "col";

        column.dataset.date = lesson.date;

        column.title = lesson.full_date_label;


        const header = createElement(
            "div",
            "attendance-lesson-header"
        );

        const date = createElement(
            "span",
            "attendance-lesson-date",
            lesson.date_label
        );

        const time = createElement(
            "span",
            "attendance-lesson-time",
            lesson.time_label
        );

        header.append(date, time);


        // управление занятием

        if (data.can_edit) {

            const button = createElement(
                "button",
                "attendance-lesson-menu-button"
            );

            button.type = "button";

            button.dataset.action = "lesson-menu";

            button.dataset.date = lesson.date;

            button.title = "Управление занятием";

            button.setAttribute(
                "aria-label",
                `Управление занятием ${lesson.full_date_label}`
            );

            button.setAttribute(
                "aria-haspopup",
                "dialog"
            );

            button.appendChild(
                createIcon([
                    "M12 5h.01",
                    "M12 12h.01",
                    "M12 19h.01"
                ])
            );

            header.appendChild(button);

        }

        column.appendChild(header);

        row.appendChild(column);

    }


    // количество неуважительных пропусков

    const totalColumn = createElement(
        "th",
        "attendance-statistics-column attendance-total-column",
        "Пропуски (Н)"
    );

    totalColumn.scope = "col";

    totalColumn.title = (
        "Количество пропусков по неуважительной причине"
    );

    row.appendChild(totalColumn);

    tableHead.replaceChildren(row);

}


/* ========================================
   Формирование ячейки посещаемости
======================================== */

function createAttendanceCell(
    student,
    lesson,
    record,
    editable
) {

    const cell = createElement(
        "td",
        "attendance-cell"
    );

    cell.dataset.studentId = student.id;

    cell.dataset.date = lesson.date;

    cell.dataset.hasRecord = String(
        Boolean(record)
    );

    cell.dataset.statusId = record
        ? record.status_id
        : "";

    cell.dataset.statusCode = record
        ? record.status_code
        : "";


    // отсутствие записи

    if (!record) {

        cell.classList.add(
            "attendance-cell-missing"
        );

        const value = createElement(
            "span",
            "attendance-cell-value",
            "—"
        );

        value.title = "Запись отсутствует";

        value.setAttribute(
            "aria-label",
            "Запись отсутствует"
        );

        cell.appendChild(value);

        return cell;

    }


    // присутствие студента

    if (record.is_present) {

        cell.classList.add(
            "attendance-cell-present"
        );

    }


    // описание статуса

    const title = record.comment
        ? `${record.status_name}: ${record.comment}`
        : record.status_name;


    // редактируемая ячейка

    if (editable) {

        const button = createElement(
            "button",
            "attendance-cell-button"
        );

        button.type = "button";

        button.dataset.action = "edit-cell";

        button.dataset.comment = record.comment || "";

        button.title = title;

        button.setAttribute(
            "aria-haspopup",
            "dialog"
        );

        button.setAttribute(
            "aria-label",
            `${student.full_name}, `
            + `${lesson.full_date_label}: `
            + record.status_name
        );

        if (record.comment) {

            button.classList.add(
                "attendance-cell-commented"
            );

        }

        const value = createElement(
            "span",
            "attendance-cell-value",
            record.display_code
        );

        button.appendChild(value);

        cell.appendChild(button);

    } else {

        // ячейка в режиме просмотра

        const value = createElement(
            "span",
            "attendance-cell-value",
            record.display_code
        );

        value.title = title;

        value.setAttribute(
            "aria-label",
            record.status_name
        );

        if (record.comment) {

            value.classList.add(
                "attendance-cell-commented"
            );

        }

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
            "attendance-student-row"
        );

        row.dataset.studentId = student.id;

        row.dataset.studentName = student.full_name;

        row.dataset.isActive = String(
            student.is_active
        );

        if (!student.is_active) {

            row.classList.add(
                "attendance-student-inactive"
            );

        }


        // номер студента

        const number = createElement(
            "td",
            "attendance-number-column",
            student.number
        );

        row.appendChild(number);


        // ФИО студента

        const studentColumn = createElement(
            "th",
            "attendance-student-column"
        );

        studentColumn.scope = "row";

        studentColumn.title = student.full_name;

        const studentInfo = createElement(
            "div",
            "attendance-student-info"
        );

        const studentName = createElement(
            "span",
            "attendance-student-name",
            student.full_name
        );

        studentInfo.appendChild(studentName);


        // неактивный студент

        if (!student.is_active) {

            const studentStatus = createElement(
                "span",
                "attendance-student-status",
                "Неактивен"
            );

            studentInfo.appendChild(studentStatus);

        }

        studentColumn.appendChild(studentInfo);

        row.appendChild(studentColumn);


        // посещаемость учебных занятий

        for (const lesson of data.lessons) {

            const record = (
                student.attendance[lesson.date]
                || null
            );

            const cell = createAttendanceCell(
                student,
                lesson,
                record,
                data.can_edit
            );

            row.appendChild(cell);

        }


        // количество неуважительных пропусков

        const totalColumn = createElement(
            "td",
            "attendance-statistics-column attendance-total-column",
            student.statistics.statuses["Н"] ?? 0
        );

        totalColumn.dataset.statistic = (
            "absence-count"
        );

        row.appendChild(totalColumn);

        fragment.appendChild(row);

    }

    tableBody.replaceChildren(fragment);

}


/* ========================================
   Формирование меню статусов
======================================== */

function renderStatuses(statuses) {

    const fragment = document.createDocumentFragment();

    for (const status of statuses) {

        const button = createElement(
            "button",
            "attendance-status-option"
        );

        button.type = "button";

        button.dataset.statusId = status.id;

        button.dataset.statusCode = status.code;

        const code = createElement(
            "span",
            "attendance-status-option-code",
            status.code
        );

        code.dataset.statusCode = status.code;

        const name = createElement(
            "span",
            "attendance-status-option-name",
            status.name
        );

        const check = createIcon(
            ["m5 12 4 4L19 6"],
            "nav-icon attendance-status-check"
        );

        button.append(
            code,
            name,
            check
        );

        fragment.appendChild(button);

    }

    menuStatuses.replaceChildren(fragment);

}


/* ========================================
   Формирование условных обозначений
======================================== */

function renderLegend(data) {

    const container = document.getElementById(
        "attendance-legend-items"
    );

    if (!container) {
        return;
    }

    const fragment = document.createDocumentFragment();


    // статусы посещаемости

    for (const status of data.statuses) {

        const item = createElement(
            "div",
            "attendance-legend-item"
        );

        const code = createElement(
            "span",
            "attendance-legend-code",
            status.id === data.present_status_id
                ? "\u00a0"
                : status.code
        );

        code.dataset.statusCode = status.code;

        const name = createElement(
            "span",
            "",
            status.name
        );

        item.append(code, name);

        fragment.appendChild(item);

    }


    // отсутствие записи

    const missingItem = createElement(
        "div",
        "attendance-legend-item"
    );

    missingItem.append(

        createElement(
            "span",
            "attendance-legend-code attendance-cell-missing",
            "—"
        ),

        createElement(
            "span",
            "",
            "Запись отсутствует"
        )

    );

    fragment.appendChild(missingItem);


    // наличие комментария

    const commentItem = createElement(
        "div",
        "attendance-legend-item"
    );

    commentItem.append(

        createElement(
            "span",
            "attendance-legend-code attendance-cell-commented",
            "\u00a0"
        ),

        createElement(
            "span",
            "",
            "Есть комментарий"
        )

    );

    fragment.appendChild(commentItem);

    container.replaceChildren(fragment);

}


/* ========================================
   Обновление информации о журнале
======================================== */

function renderSummary(data) {

    setText(
        "attendance-group-name",
        data.journal.group_name
    );

    setText(
        "attendance-year-name",
        data.journal.year_name
    );

    setText(
        "attendance-course-number",
        data.journal.course_number
    );

    setText(
        "attendance-semester",
        data.journal.semester
    );

    setText(
        "attendance-active-students-count",
        data.active_students_count
    );

    setText(
        "attendance-lessons-count",
        data.lessons_count
    );

    setText(
        "attendance-table-lessons-count",
        data.lessons_count
    );

}


/* ========================================
   Обновление полномочий пользователя
======================================== */

function renderPermissions(data) {

    canEdit = data.can_edit;

    canCreate = data.can_create;

    attendancePage.dataset.canEdit = String(canEdit);

    attendancePage.dataset.canCreate = String(canCreate);

    attendancePage.dataset.presentStatusId = (
        data.present_status_id || ""
    );


    // режим просмотра

    readonlyNotice.hidden = canEdit;

    if (!canEdit) {

        if (!data.journal.group_is_active) {

            readonlyMessage.textContent = (
                "Учебная группа деактивирована. "
                + "Изменение посещаемости недоступно."
            );

        } else if (!data.journal.is_active) {

            readonlyMessage.textContent = (
                "Учебный журнал деактивирован."
            );

        } else {

            readonlyMessage.textContent = (
                "У вас нет полномочий для изменения "
                + "посещаемости данного журнала."
            );

        }

    }


    // возможность добавления занятий

    createNotice.hidden = (
        !canEdit
        || canCreate
    );

    if (canEdit && !canCreate) {

        if (data.present_status_id === null) {

            createMessage.textContent = (
                "В системе не настроен статус присутствия."
            );

        } else if (data.active_students_count === 0) {

            createMessage.textContent = (
                "В учебной группе нет активных студентов."
            );

        } else {

            createMessage.textContent = (
                "Превышено допустимое количество "
                + "студентов для одного занятия."
            );

        }

    }

    updateControls();

}


/* ========================================
   Обновление всей таблицы
======================================== */

function renderAttendance(data) {

    const previousScrollLeft = tableWrapper.scrollLeft;

    const previousScrollTop = tableWrapper.scrollTop;


    // закрытие открытых меню

    closeMenus();


    // обновление данных

    renderTableHead(data);

    renderTableBody(data);

    renderStatuses(data.statuses);

    renderLegend(data);

    renderSummary(data);

    renderPermissions(data);


    // обновление состояния таблицы

    noLessons.hidden = data.lessons.length !== 0;

    filterStudents();


    // восстановление положения прокрутки

    tableWrapper.scrollLeft = previousScrollLeft;

    tableWrapper.scrollTop = previousScrollTop;

}


/* ========================================
   Получение актуальной посещаемости
======================================== */

async function reloadAttendance() {

    const data = await attendanceRequest(
        "GET",
        "/data"
    );

    renderAttendance(data);

    needsRefresh = false;

    hideError(pageError);

    updateControls();

    return data;

}


/* ========================================
   Ручное обновление журнала
======================================== */

async function refreshAttendance() {

    if (isBusy) {
        return;
    }


    // если первоначальная загрузка завершилась ошибкой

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

        await reloadAttendance();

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
        || !canEdit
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

        await reloadAttendance();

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

            notify(message, "error");

            return false;

        }


        // изменение полномочий
        // или состояния журнала

        if (
            error.status === 403
            || error.status === 404
            || error.status === 409
        ) {

            try {

                await reloadAttendance();

            } catch (refreshError) {

                requireRefresh(
                    "Не удалось получить актуальное "
                    + "состояние журнала. Обновите страницу."
                );

            }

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

    if (left + menuRect.width > window.innerWidth - margin) {

        left = (
            window.innerWidth
            - menuRect.width
            - margin
        );

    }


    // проверка нижней границы

    if (top + menuRect.height > window.innerHeight - margin) {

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
            window.innerHeight - menuRect.height - margin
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

    lessonMenu.hidden = true;

    if (selectedCell) {

        selectedCell.element.classList.remove(
            "attendance-cell-selected"
        );

    }

    selectedCell = null;

    selectedLesson = null;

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

    const firstButton = menu.querySelector(
        ".attendance-status-selected, button"
    );

    if (firstButton) {

        firstButton.focus({
            preventScroll: true
        });

    }

}


/* ========================================
   Открытие меню редактирования ячейки
======================================== */

function openCellMenu(button) {

    if (
        !canEdit
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    const cell = button.closest(
        ".attendance-cell"
    );

    const row = cell?.closest(
        ".attendance-student-row"
    );

    if (
        !cell
        || !row
        || cell.dataset.hasRecord !== "true"
    ) {

        return;

    }


    // повторное нажатие закрывает меню

    if (activeMenuAnchor === button) {

        closeMenus(true);

        return;

    }

    closeMenus();


    // получение данных выбранной ячейки

    selectedCell = {
        element: cell,

        button: button,

        studentId: cell.dataset.studentId,

        studentName: row.dataset.studentName,

        date: cell.dataset.date,

        statusId: cell.dataset.statusId,

        comment: button.dataset.comment || ""
    };

    cell.classList.add(
        "attendance-cell-selected"
    );

    menuStudentName.textContent = (
        selectedCell.studentName
    );

    menuLessonDate.textContent = formatLessonDate(
        selectedCell.date
    );


    // выделение текущего статуса

    const options = menuStatuses.querySelectorAll(
        ".attendance-status-option"
    );

    for (const option of options) {

        const selected = (
            option.dataset.statusId
            === selectedCell.statusId
        );

        option.classList.toggle(
            "attendance-status-selected",
            selected
        );

        option.setAttribute(
            "aria-pressed",
            String(selected)
        );

    }

    openMenu(
        cellMenu,
        button
    );

}


/* ========================================
   Изменение статуса посещаемости
======================================== */

async function changeCellStatus(statusId) {

    if (
        !selectedCell
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    const record = selectedCell;


    // статус не изменился

    if (record.statusId === statusId) {

        closeMenus(true);

        return;

    }

    record.element.classList.add(
        "attendance-cell-saving"
    );


    // сохранение нового статуса

    const success = await executeMutation(

        () => attendanceRequest(
            "PATCH",

            "/cell",

            {
                date: record.date,

                student_id: record.studentId,

                attendance_status_id: statusId
            }
        ),

        "Посещаемость обновлена"

    );

    record.element.classList.remove(
        "attendance-cell-saving"
    );


    // выделение ячейки при ошибке

    if (
        !success
        && record.element.isConnected
    ) {

        record.element.classList.add(
            "attendance-cell-error"
        );

        window.setTimeout(() => {

            record.element.classList.remove(
                "attendance-cell-error"
            );

        }, 2000);

    }


    // восстановление фокуса после обновления

    const rows = tableBody.querySelectorAll(
        ".attendance-student-row"
    );

    for (const row of rows) {

        if (
            row.dataset.studentId
            !== record.studentId
        ) {

            continue;

        }

        const cells = row.querySelectorAll(
            ".attendance-cell"
        );

        for (const cell of cells) {

            if (cell.dataset.date === record.date) {

                const button = cell.querySelector(
                    ".attendance-cell-button"
                );

                if (button && !button.disabled) {

                    button.focus({
                        preventScroll: true
                    });

                }

                return;

            }

        }

    }

}


/* ========================================
   Открытие диалога добавления занятия
======================================== */

function openCreateDialog() {

    if (
        !canCreate
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    closeMenus();

    hideError(createError);

    lessonDateInput.value = getLocalDate();

    lessonTimeInput.value = getLocalTime();

    createDialog.showModal();

    lessonDateInput.focus();

}


/* ========================================
   Добавление учебного занятия
======================================== */

async function createLesson(event) {

    event.preventDefault();

    if (
        !canCreate
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    if (!createForm.reportValidity()) {

        return;

    }

    const date = (
        lessonDateInput.value
        + "T"
        + lessonTimeInput.value
        + ":00"
    );


    // создание занятия

    const success = await executeMutation(

        () => attendanceRequest(
            "POST",

            "/lessons",

            {
                date: date
            }
        ),

        "Учебное занятие добавлено",

        createError

    );

    if (!success) {

        return;

    }

    createDialog.close();


    // переход к добавленному занятию

    const columns = tableHead.querySelectorAll(
        ".attendance-lesson-column"
    );

    for (const column of columns) {

        if (column.dataset.date === date) {

            const wrapperRect = (
                tableWrapper.getBoundingClientRect()
            );

            const columnRect = (
                column.getBoundingClientRect()
            );

            const numberColumn = tableHead.querySelector(
                ".attendance-number-column"
            );

            const studentColumn = tableHead.querySelector(
                ".attendance-student-column"
            );

            const fixedWidth = (
                numberColumn.getBoundingClientRect().width
                + studentColumn.getBoundingClientRect().width
            );

            tableWrapper.scrollLeft += (
                columnRect.left
                - wrapperRect.left
                - fixedWidth
            );

            break;

        }

    }

}


/* ========================================
   Редактирование комментариев
======================================== */

// обновление счётчика символов

function updateCommentLength() {

    commentLength.textContent = (
        commentText.value.length
    );

}


// открытие диалога комментария

function openCommentDialog() {

    if (
        !selectedCell
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    commentRecord = {
        studentId: selectedCell.studentId,

        studentName: selectedCell.studentName,

        date: selectedCell.date,

        statusId: selectedCell.statusId,

        comment: selectedCell.comment
    };

    closeMenus();

    hideError(commentError);

    commentDescription.textContent = (
        `${commentRecord.studentName} — `
        + formatLessonDate(commentRecord.date)
    );

    commentText.value = commentRecord.comment;

    updateCommentLength();

    commentDialog.showModal();

    commentText.focus();

}


// сохранение комментария

async function saveComment(remove = false) {

    if (
        !commentRecord
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    const comment = remove
        ? null
        : commentText.value.trim() || null;

    if (
        comment !== null
        && comment.length > maxCommentLength
    ) {

        showError(
            commentError,
            "Превышена допустимая длина комментария"
        );

        return;

    }


    // отправка изменений

    const success = await executeMutation(

        () => attendanceRequest(
            "PATCH",

            "/cell",

            {
                date: commentRecord.date,

                student_id: commentRecord.studentId,

                attendance_status_id: commentRecord.statusId,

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
   Меню управления занятием
======================================== */

function openLessonMenu(button) {

    if (
        !canEdit
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    if (activeMenuAnchor === button) {

        closeMenus(true);

        return;

    }

    closeMenus();

    selectedLesson = {
        date: button.dataset.date,

        button: button
    };

    lessonMenuDate.textContent = formatLessonDate(
        selectedLesson.date
    );

    openMenu(
        lessonMenu,
        button
    );

}


/* ========================================
   Удаление учебного занятия
======================================== */

// открытие диалога подтверждения

function openDeleteDialog() {

    if (
        !selectedLesson
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    deletingLesson = selectedLesson.date;

    closeMenus();

    hideError(deleteError);

    deleteDate.textContent = formatLessonDate(
        deletingLesson
    );

    deleteDialog.showModal();

}


// удаление занятия

async function deleteLesson() {

    if (
        !deletingLesson
        || isBusy
        || needsRefresh
    ) {

        return;

    }

    const params = new URLSearchParams({
        date: deletingLesson
    });

    const success = await executeMutation(

        () => attendanceRequest(
            "DELETE",

            `/lessons?${params.toString()}`
        ),

        "Учебное занятие удалено",

        deleteError

    );

    if (success) {

        deleteDialog.close();

        deletingLesson = null;

    }

}


/* ========================================
   Обработчики событий таблицы
======================================== */

if (table) {

    table.addEventListener("click", event => {

        const button = event.target.closest(
            "button[data-action]"
        );

        if (
            !button
            || button.disabled
        ) {

            return;

        }

        const action = button.dataset.action;

        if (action === "edit-cell") {

            openCellMenu(button);

        } else if (action === "lesson-menu") {

            openLessonMenu(button);

        }

    });

}


/* ========================================
   Обработчики меню статусов
======================================== */

menuStatuses.addEventListener("click", event => {

    const button = event.target.closest(
        ".attendance-status-option"
    );

    if (!button) {

        return;

    }

    changeCellStatus(
        button.dataset.statusId
    );

});

editCommentButton.addEventListener(
    "click",
    openCommentDialog
);

deleteLessonButton.addEventListener(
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

const closeDialogButtons = attendancePage.querySelectorAll(
    "[data-close-dialog]"
);

for (const button of closeDialogButtons) {

    button.addEventListener("click", () => {

        if (isBusy) {

            return;

        }

        const dialog = document.getElementById(
            button.dataset.closeDialog
        );

        dialog?.close();

    });

}


// запрет закрытия во время сохранения

for (const dialog of [
    createDialog,
    commentDialog,
    deleteDialog
]) {

    dialog.addEventListener("cancel", event => {

        if (isBusy) {

            event.preventDefault();

        }

    });

}


// очистка выбранного комментария

commentDialog.addEventListener("close", () => {

    commentRecord = null;

    hideError(commentError);

});


// очистка выбранного занятия

deleteDialog.addEventListener("close", () => {

    deletingLesson = null;

    hideError(deleteError);

});


/* ========================================
   Обработчики добавления занятия
======================================== */

createButton?.addEventListener(
    "click",
    openCreateDialog
);

createForm.addEventListener(
    "submit",
    createLesson
);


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
   Обработчики удаления занятия
======================================== */

deleteSubmit.addEventListener(
    "click",
    deleteLesson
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
   Управление прокруткой таблицы
======================================== */

// переход к первому занятию

scrollStart?.addEventListener("click", () => {

    tableWrapper.scrollTo({
        left: 0,

        behavior: "auto"
    });

});


// переход к последнему занятию

scrollEnd?.addEventListener("click", () => {

    tableWrapper.scrollTo({
        left: tableWrapper.scrollWidth,

        behavior: "auto"
    });

});


/* ========================================
   Обновление журнала
======================================== */

refreshButton.addEventListener(
    "click",
    refreshAttendance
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

    filterStudents();

    updateControls();

    setSaveState(
        "idle",
        "Журнал загружен"
    );

}