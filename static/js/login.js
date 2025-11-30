document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.getElementById('login-form');
    const nicknameInput = document.getElementById('nickname');
    const nicknameTip = document.getElementById('nickname-tip');
    const serverSelect = document.getElementById('server');
    const loginBtn = document.getElementById('login-btn');

    // 加载服务器列表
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

    // 实时检查昵称
    nicknameInput.addEventListener('input', function() {
        const nickname = this.value.trim();
        if (nickname.length < 2) {
            nicknameTip.textContent = '昵称至少需要2个字符';
            return;
        }

        fetch(`/check_nickname?nickname=${encodeURIComponent(nickname)}`)
            .then(response => response.json())
            .then(data => {
                if (data.available) {
                    nicknameTip.textContent = '昵称可用';
                    nicknameTip.style.color = '#38a169';
                } else {
                    nicknameTip.textContent = '昵称已被使用';
                    nicknameTip.style.color = '#e53e3e';
                }
            });
    });

    // 登录表单提交
    loginForm.addEventListener('submit', function(e) {
        e.preventDefault();
        
        const nickname = nicknameInput.value.trim();
        const server = serverSelect.value;
        
        if (nickname.length < 2) {
            nicknameTip.textContent = '昵称至少需要2个字符';
            return;
        }

        // 再次检查昵称是否可用
        fetch(`/check_nickname?nickname=${encodeURIComponent(nickname)}`)
            .then(response => response.json())
            .then(data => {
                if (data.available) {
                    // 登录成功，跳转到聊天页面
                    window.location.href = `/chat?nickname=${encodeURIComponent(nickname)}`;
                } else {
                    nicknameTip.textContent = '昵称已被使用，请更换';
                    nicknameTip.style.color = '#e53e3e';
                }
            });
    });
});