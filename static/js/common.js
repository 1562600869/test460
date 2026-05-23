let currentUser = null;

async function apiRequest(url, options = {}) {
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json'
        },
        credentials: 'same-origin'
    };
    const mergedOptions = { ...defaultOptions, ...options };
    if (mergedOptions.body && typeof mergedOptions.body !== 'string') {
        mergedOptions.body = JSON.stringify(mergedOptions.body);
    }
    try {
        const response = await fetch(url, mergedOptions);
        const data = await response.json();
        return { ok: response.ok, status: response.status, data };
    } catch (e) {
        return { ok: false, status: 0, data: { error: '网络错误' } };
    }
}

function showError(element, message) {
    const el = document.getElementById(element);
    if (el) {
        el.textContent = message;
        el.classList.add('show');
        setTimeout(() => el.classList.remove('show'), 5000);
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function truncateText(text, maxLen) {
    if (!text) return '';
    text = text.replace(/\s+/g, ' ').trim();
    if (text.length <= maxLen) return text;
    return text.substring(0, maxLen) + '...';
}

async function loadCurrentUser() {
    const result = await apiRequest('/api/me');
    if (result.ok && result.data.user) {
        currentUser = result.data.user;
        renderUserArea();
    }
}

function renderUserArea() {
    const area = document.getElementById('userArea');
    if (!area) return;
    if (currentUser) {
        area.innerHTML = `
            <div class="user-info">
                <a href="/user/${currentUser.user_id}" class="user-link">${escapeHtml(currentUser.username)}</a>
                <button class="btn btn-secondary" onclick="logout()">退出</button>
            </div>
        `;
    } else {
        area.innerHTML = `
            <a href="/login" class="nav-link">登录</a>
            <a href="/register" class="nav-link">注册</a>
        `;
    }
}

async function logout() {
    await apiRequest('/api/logout', { method: 'POST' });
    currentUser = null;
    renderUserArea();
    if (window.location.pathname === '/ask' || window.location.pathname.startsWith('/question/')) {
        window.location.href = '/';
    } else {
        window.location.reload();
    }
}
