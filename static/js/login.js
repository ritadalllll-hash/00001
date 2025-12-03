document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.getElementById('login-form');
    const nicknameInput = document.getElementById('nickname');
    const passwordInput = document.getElementById('password');
    const nicknameTip = document.getElementById('nickname-tip');
    const passwordTip = document.getElementById('password-tip');
    const serverSelect = document.getElementById('server');
    const loginBtn = document.getElementById('login-btn');
    const refreshServerBtn = document.getElementById('refresh-server-btn');

    // 加载服务器列表的函数
    function loadServerList() {
        // 显示加载中状态
        serverSelect.innerHTML = '<option value="">加载中...</option>';
        
        fetch('/config')
            .then(response => response.json())
            .then(config => {
                serverSelect.innerHTML = '';
                config.servers.forEach(server => {
                    const option = document.createElement('option');
                    option.value = server.address;
                    option.textContent = server.name;
                    serverSelect.appendChild(option);
                });
            })
            .catch(error => {
                console.error('加载服务器配置失败:', error);
                serverSelect.innerHTML = '<option value="http://localhost:5000">本地服务器</option>';
            });
    }
    
    // 初始加载服务器列表
    loadServerList();
    
    // 刷新按钮点击事件
    refreshServerBtn.addEventListener('click', function() {
        loadServerList();
    });

    // 实时检查昵称
    nicknameInput.addEventListener('input', function() {
        const nickname = this.value.trim();
        if (nickname.length < 2) {
            nicknameTip.textContent = '昵称至少需要2个字符';
            return;
        }
        nicknameTip.textContent = '';
    });
    
    // 密码输入验证
    passwordInput.addEventListener('input', function() {
        const password = this.value;
        if (password.length < 6) {
            passwordTip.textContent = '密码至少需要6个字符';
            passwordTip.style.color = '#e53e3e';
        } else {
            passwordTip.textContent = '';
        }
    });

    // 登录表单提交
    loginForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const nickname = nicknameInput.value.trim();
        const password = passwordInput.value;
        const server = serverSelect.value;
        
        // 前端验证
        if (nickname.length < 2) {
            nicknameTip.textContent = '昵称至少需要2个字符';
            return;
        }
        
        if (password.length < 6) {
            passwordTip.textContent = '密码至少需要6个字符';
            passwordTip.style.color = '#e53e3e';
            return;
        }

        // 发送登录请求到后端验证
        fetch('/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                nickname: nickname,
                password: password
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // 登录成功，跳转到聊天页面
                window.location.href = `/chat?nickname=${encodeURIComponent(nickname)}`;
            } else {
                // 登录失败，显示错误信息
                if (data.error === 'user_not_found') {
                    nicknameTip.textContent = '用户不存在，请先注册';
                    nicknameTip.style.color = '#e53e3e';
                } else if (data.error === 'invalid_password') {
                    passwordTip.textContent = '密码错误，请重试';
                    passwordTip.style.color = '#e53e3e';
                } else if (data.error === 'nickname_password_empty') {
                    nicknameTip.textContent = '昵称和密码不能为空';
                    nicknameTip.style.color = '#e53e3e';
                } else {
                    nicknameTip.textContent = data.message || '登录失败，请重试';
                    nicknameTip.style.color = '#e53e3e';
                }
            }
        })
        .catch(error => {
            console.error('登录失败:', error);
            nicknameTip.textContent = '登录失败，请重试';
            nicknameTip.style.color = '#e53e3e';
        });
    });
});