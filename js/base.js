/* ========================================
   Настройки интерфейса
======================================== */

const THEME_STORAGE_KEY = "journal_theme";
const SIDEBAR_STORAGE_KEY = "journal_sidebar";

const MOBILE_BREAKPOINT = 768;

const root = document.documentElement;


/* ========================================
   Работа с локальным хранилищем
======================================== */

function getStoredValue(key) {
    try {
        return localStorage.getItem(key);
    } catch {
        return null;
    }
}


function setStoredValue(key, value) {
    try {
        localStorage.setItem(key, value);
    } catch {
        // Интерфейс продолжит работать без сохранения настроек
    }
}


/* ========================================
   Инициализация оформления
======================================== */

// Выполняется до отображения страницы,
// чтобы избежать мерцания при загрузке.

const savedTheme = getStoredValue(THEME_STORAGE_KEY);

const systemPrefersLight = window.matchMedia(
    "(prefers-color-scheme: light)"
).matches;


if (savedTheme === "light" || savedTheme === "dark") {
    root.dataset.theme = savedTheme;
} else {
    root.dataset.theme = systemPrefersLight
        ? "light"
        : "dark";
}


if (getStoredValue(SIDEBAR_STORAGE_KEY) === "collapsed") {
    root.classList.add("sidebar-collapsed");
}


/* ========================================
   Переключение темы
======================================== */

function updateThemeLabel() {
    const themeLabel = document.getElementById("theme-label");
    const themeButton = document.getElementById("theme-toggle");

    const isDark = root.dataset.theme === "dark";

    const label = isDark
        ? "Светлая тема"
        : "Тёмная тема";

    if (themeLabel) {
        themeLabel.textContent = label;
    }

    if (themeButton) {
        themeButton.title = label;
        themeButton.setAttribute("aria-label", label);
    }
}


function toggleTheme() {
    const newTheme = root.dataset.theme === "dark"
        ? "light"
        : "dark";

    root.dataset.theme = newTheme;

    setStoredValue(THEME_STORAGE_KEY, newTheme);

    updateThemeLabel();
}


/* ========================================
   Управление боковым меню
======================================== */

function isMobileScreen() {
    return window.innerWidth <= MOBILE_BREAKPOINT;
}


function updateSidebarState() {
    const sidebarToggle = document.getElementById(
        "sidebar-toggle"
    );

    const sidebar = document.getElementById("sidebar");

    if (!sidebarToggle || !sidebar) {
        return;
    }

    const isExpanded = isMobileScreen()
        ? root.classList.contains("mobile-menu-open")
        : !root.classList.contains("sidebar-collapsed");

    sidebarToggle.setAttribute(
        "aria-expanded",
        String(isExpanded)
    );

    sidebar.inert = isMobileScreen() && !isExpanded;
}


function closeMobileMenu() {
    root.classList.remove("mobile-menu-open");

    updateSidebarState();
}


function toggleSidebar() {
    if (isMobileScreen()) {
        root.classList.toggle("mobile-menu-open");

    } else {
        const isCollapsed = root.classList.toggle(
            "sidebar-collapsed"
        );

        setStoredValue(
            SIDEBAR_STORAGE_KEY,
            isCollapsed ? "collapsed" : "expanded"
        );
    }

    updateSidebarState();
}


/* ========================================
   Системные уведомления
======================================== */

function showNotification(message, type = "info") {
    const container = document.getElementById(
        "notification-container"
    );

    if (!container) {
        return;
    }

    const allowedTypes = [
        "success",
        "error",
        "warning",
        "info"
    ];

    if (!allowedTypes.includes(type)) {
        type = "info";
    }

    const notification = document.createElement("div");

    notification.classList.add(
        "notification",
        `notification-${type}`
    );

    notification.textContent = String(message);

    container.appendChild(notification);

    setTimeout(() => {
        notification.remove();
    }, 5000);
}


/* ========================================
   Получение CSRF-токена
======================================== */

async function getCsrfToken() {
    const response = await fetch("/auth/csrf", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        redirect: "error",

        headers: {
            "Accept": "application/json"
        }
    });

    if (!response.ok) {
        throw new Error(
            "Не удалось получить CSRF-токен"
        );
    }

    const data = await response.json();

    if (
        typeof data.csrf_token !== "string" ||
        !/^[A-Za-z0-9_-]{43}$/.test(data.csrf_token)
    ) {
        throw new Error(
            "Получен некорректный CSRF-токен"
        );
    }

    return data.csrf_token;
}


/* ========================================
   Запросы к Web API
======================================== */

async function apiRequest(url, options = {}) {
    const requestUrl = new URL(
        url,
        window.location.origin
    );

    // Запрещаем отправку запросов на сторонние сайты

    if (requestUrl.origin !== window.location.origin) {
        throw new Error(
            "Запрос к стороннему ресурсу запрещён"
        );
    }

    const method = (
        options.method || "GET"
    ).toUpperCase();

    const headers = new Headers(options.headers || {});

    headers.set("Accept", "application/json");

    // CSRF необходим для изменяющих запросов

    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
        const csrfToken = await getCsrfToken();

        headers.set(
            "X-CSRF-Token",
            csrfToken
        );
    }

    // JSON-запросы

    if (
        typeof options.body === "string" &&
        !headers.has("Content-Type")
    ) {
        headers.set(
            "Content-Type",
            "application/json"
        );
    }

    let response;

    try {
        response = await fetch(requestUrl, {
            ...options,

            method: method,
            headers: headers,

            credentials: "same-origin",
            cache: "no-store",
            redirect: "error"
        });

    } catch {
        throw new Error(
            "Не удалось связаться с сервером"
        );
    }

    let data = null;

    if (response.status !== 204) {
        try {
            data = await response.json();
        } catch {
            if (response.ok) {
                throw new Error(
                    "Получен некорректный ответ сервера"
                );
            }
        }
    }

    if (!response.ok) {
        const message = typeof data?.detail === "string"
            ? data.detail
            : `Ошибка запроса (${response.status})`;

        const error = new Error(message);

        error.status = response.status;

        error.retryAfter = response.headers.get(
            "Retry-After"
        );

        throw error;
    }

    return data;
}


/* ========================================
   Выход из аккаунта
======================================== */

async function logout() {
    const logoutButton = document.getElementById(
        "logout-button"
    );

    if (!logoutButton || logoutButton.disabled) {
        return;
    }

    logoutButton.disabled = true;

    try {
        await apiRequest("/auth/logout", {
            method: "POST"
        });

        window.location.replace("/login");

    } catch (error) {
        showNotification(
            error.message || "Не удалось завершить сеанс",
            "error"
        );

        logoutButton.disabled = false;
    }
}


/* ========================================
   Инициализация событий
======================================== */

document.addEventListener("DOMContentLoaded", () => {
    const themeButton = document.getElementById(
        "theme-toggle"
    );

    const sidebarToggle = document.getElementById(
        "sidebar-toggle"
    );

    const sidebarOverlay = document.getElementById(
        "sidebar-overlay"
    );

    const logoutButton = document.getElementById(
        "logout-button"
    );


    if (themeButton) {
        themeButton.addEventListener(
            "click",
            toggleTheme
        );
    }

    if (sidebarToggle) {
        sidebarToggle.addEventListener(
            "click",
            toggleSidebar
        );
    }

    if (sidebarOverlay) {
        sidebarOverlay.addEventListener(
            "click",
            closeMobileMenu
        );
    }

    if (logoutButton) {
        logoutButton.addEventListener(
            "click",
            logout
        );
    }


    // Закрытие мобильного меню по Escape

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            if (root.classList.contains("mobile-menu-open")) {
                closeMobileMenu();

                sidebarToggle?.focus();
            }
        }
    });


    // Обработка изменения размеров окна

    window.addEventListener("resize", () => {
        if (!isMobileScreen()) {
            closeMobileMenu();
        }

        updateSidebarState();
    });


    // Первоначальное состояние элементов

    updateThemeLabel();
    updateSidebarState();
});