const Auth = {
    initLogin() {
        const form = document.getElementById('loginForm');
        if (form) {
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                const username = document.getElementById('username').value.trim();
                const password = document.getElementById('password').value;
                const result = await apiRequest('/api/login', {
                    method: 'POST',
                    body: { username, password }
                });
                if (result.ok && result.data.success) {
                    window.location.href = '/';
                } else {
                    showError('errorMsg', result.data.error || '登录失败');
                }
            });
        }
    },

    initRegister() {
        const form = document.getElementById('registerForm');
        if (form) {
            form.addEventListener('submit', async (e) => {
                e.preventDefault();
                const username = document.getElementById('username').value.trim();
                const password = document.getElementById('password').value;
                const confirmPassword = document.getElementById('confirmPassword').value;

                if (password !== confirmPassword) {
                    showError('errorMsg', '两次输入的密码不一致');
                    return;
                }

                const result = await apiRequest('/api/register', {
                    method: 'POST',
                    body: { username, password }
                });
                if (result.ok && result.data.success) {
                    window.location.href = '/';
                } else {
                    showError('errorMsg', result.data.error || '注册失败');
                }
            });
        }
    }
};
