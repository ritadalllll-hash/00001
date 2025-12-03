document.addEventListener('DOMContentLoaded', function() {
    const registerForm = document.getElementById('register-form');
    const nicknameInput = document.getElementById('nickname');
    const passwordInput = document.getElementById('password');
    const confirmPasswordInput = document.getElementById('confirm-password');
    const nicknameTip = document.getElementById('nickname-tip');
    const passwordTip = document.getElementById('password-tip');
    const confirmPasswordTip = document.getElementById('confirm-password-tip');

    // 昵称验证
    nicknameInput.addEventListener('input', function() {
        const nickname = this.value.trim();
        if (nickname.length < 2) {
            nicknameTip.textContent = '昵称长度至少为2个字符';
            nicknameTip.style.color = 'red';
        } else if (nickname.length > 20) {
            nicknameTip.textContent = '昵称长度不能超过20个字符';
            nicknameTip.style.color = 'red';
        } else {
            nicknameTip.textContent = '昵称可用';
            nicknameTip.style.color = 'green';
        }
    });

    // 密码验证
    passwordInput.addEventListener('input', function() {
        const password = this.value;
        if (password.length < 6) {
            passwordTip.textContent = '密码长度至少为6个字符';
            passwordTip.style.color = 'red';
        } else {
            passwordTip.textContent = '密码强度适中';
            passwordTip.style.color = 'green';
        }
        checkConfirmPassword();
    });

    // 确认密码验证
    confirmPasswordInput.addEventListener('input', checkConfirmPassword);

    function checkConfirmPassword() {
        const password = passwordInput.value;
        const confirmPassword = confirmPasswordInput.value;
        if (password !== confirmPassword) {
            confirmPasswordTip.textContent = '两次输入的密码不一致';
            confirmPasswordTip.style.color = 'red';
        } else if (confirmPassword.length > 0) {
            confirmPasswordTip.textContent = '密码一致';
            confirmPasswordTip.style.color = 'green';
        }
    }

    // 表单提交
    registerForm.addEventListener('submit', function(event) {
        event.preventDefault();
        
        const nickname = nicknameInput.value.trim();
        const password = passwordInput.value;
        const confirmPassword = confirmPasswordInput.value;
        
        // 验证所有字段
        let isValid = true;
        
        if (nickname.length < 2 || nickname.length > 20) {
            nicknameTip.textContent = '请输入2-20个字符的昵称';
            nicknameTip.style.color = 'red';
            isValid = false;
        }
        
        if (password.length < 6) {
            passwordTip.textContent = '密码长度至少为6个字符';
            passwordTip.style.color = 'red';
            isValid = false;
        }
        
        if (password !== confirmPassword) {
            confirmPasswordTip.textContent = '两次输入的密码不一致';
            confirmPasswordTip.style.color = 'red';
            isValid = false;
        }
        
        if (isValid) {
            // 提交注册请求
            fetch('/register', {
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
                    // 注册成功，显示提示并跳转到登录页
                    alert('注册成功！正在跳转到登录页面...');
                    window.location.href = '/';
                } else {
                    // 注册失败，显示错误信息
                    if (data.error === 'nickname_exists') {
                        nicknameTip.textContent = '该昵称已被使用';
                        nicknameTip.style.color = 'red';
                    } else {
                        alert('注册失败：' + data.message);
                    }
                }
            })
            .catch(error => {
                console.error('注册请求失败:', error);
                alert('注册失败，请稍后重试');
            });
        }
    });
});