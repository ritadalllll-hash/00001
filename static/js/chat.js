document.addEventListener('DOMContentLoaded', function() {
    // 从URL获取昵称
    const urlParams = new URLSearchParams(window.location.search);
    const nickname = urlParams.get('nickname');
    
    if (!nickname) {
        window.location.href = '/';
        return;
    }

    // DOM元素
    const currentNicknameEl = document.getElementById('current-nickname');
    const chatMessagesEl = document.getElementById('chat-messages');
    const messageInputEl = document.getElementById('message-input');
    const sendBtnEl = document.getElementById('send-btn');
    const onlineUsersEl = document.getElementById('online-users');
    const logoutBtnEl = document.getElementById('logout-btn');

    // 设置当前用户昵称
    currentNicknameEl.textContent = nickname;

    // 连接WebSocket
    const socket = io();
    
    // 电影播放模式状态
    let movieMode = false;
    // 临时存储电影URL
    let pendingMovieUrl = '';
    // 庄园主对话模式状态
    let manorOwnerMode = false;
    
    // 初始化emoji选择器
    initEmojiPicker();

    // 加入聊天室
    socket.on('connect', function() {
        socket.emit('join', { nickname: nickname });
    });

    // 欢迎消息
    socket.on('welcome', function(data) {
        addSystemMessage(data.message);
    });

    // 处理加入错误
    socket.on('join_error', function(data) {
        alert(data.message);
        window.location.href = '/';
    });

    // 新用户加入
    socket.on('user_joined', function(data) {
        addSystemMessage(`${data.nickname} 加入了聊天室`);
    });

    // 用户离开
    socket.on('user_left', function(data) {
        addSystemMessage(`${data.nickname} 离开了聊天室`);
    });

    // 更新在线用户列表
    socket.on('update_users', function(users) {
        updateUserList(users);
    });

    // 接收聊天消息
    socket.on('chat_message', function(data) {
        addMessage(data, data.nickname === nickname);
    });

    // 接收命令响应
    socket.on('command_response', function(data) {
        // 添加发送者信息
        let prefix = data.sender ? `[${data.sender}] ` : '';
        
        switch(data.type) {
            case 'movie':
                // 检查是否为有效URL，如果是则插入iframe，否则显示普通消息
                if (data.content.startsWith('http')) {
                    addMovieMessage(prefix, data.content);
                } else {
                    addSystemMessage(prefix + data.content);
                }
                break;
            case 'ai_chat':
                addSystemMessage(prefix + data.content);
                break;
            case 'manor_owner':
                // 处理会话结束标志
                if (data.ended) {
                    manorOwnerMode = false;
                    // 更新输入框提示
                    updateInputPlaceholder();
                    // 可以添加会话结束的视觉提示
                } else {
                    // 进入或保持庄园主对话模式
                    manorOwnerMode = true;
                    // 更新输入框提示为庄园主对话模式
                    updateInputPlaceholder('与庄园主对话中...');
                }
                // 庄园主消息使用特殊气泡样式
                addManorOwnerMessage(data.sender, data.content);
                break;
            case 'help':
                // 帮助信息使用特殊格式显示
                addHelpMessage(data.content);
                break;
            case 'list':
                addSystemMessage(prefix + data.content);
                break;
            default:
                addSystemMessage(prefix + data.content || '命令执行成功');
        }
    });

    // 初始化emoji选择器功能
    function initEmojiPicker() {
        const emojiBtn = document.getElementById('emoji-btn');
        const emojiPicker = document.getElementById('emoji-picker');
        const emojiItems = document.querySelectorAll('.emoji-item');
        const messageInput = document.getElementById('message-input');
        
        if (!emojiBtn || !emojiPicker || !messageInput) return;
        
        // 切换emoji选择器显示/隐藏
        emojiBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            emojiPicker.classList.toggle('show');
        });
        
        // 点击emoji插入到输入框
        emojiItems.forEach(item => {
            item.addEventListener('click', function(e) {
                e.stopPropagation();
                const emoji = this.textContent;
                const input = messageInput;
                const start = input.selectionStart;
                const end = input.selectionEnd;
                const text = input.value;
                
                // 在光标位置插入emoji
                input.value = text.substring(0, start) + emoji + text.substring(end);
                
                // 设置光标位置到emoji后面
                setTimeout(() => {
                    input.focus();
                    input.selectionStart = input.selectionEnd = start + emoji.length;
                }, 0);
                
                // 关闭emoji选择器
                emojiPicker.classList.remove('show');
            });
        });
    }
    
    // 发送消息
    function sendMessage() {
        const message = messageInputEl.value.trim();
        if (message) {
            // 如果是电影模式
            if (movieMode) {
                // 这里是电影URL，直接构建完整的@电影命令
                const fullMovieCommand = `@电影 ${message}`;
                socket.emit('send_message', {
                    nickname: nickname,
                    message: fullMovieCommand
                });
                // 退出电影模式
                movieMode = false;
                // 清空提示
                updateInputPlaceholder();
            } else {
                // 检查是否是@电影命令但没有参数
                if (message === '@电影') {
                    // 进入电影模式
                    movieMode = true;
                    // 显示提示
                    updateInputPlaceholder('请粘贴视频地址');
                    // 添加系统提示消息
                    addSystemMessage('🎬 请在下方输入框粘贴您想要播放的视频地址...');
                } else {
                    // 检查是否是@AAA鸟嘴批发商命令，设置对话模式
                    if (message.startsWith('@AAA鸟嘴批发商')) {
                        manorOwnerMode = true;
                        updateInputPlaceholder('与庄园主对话中...');
                    }
                    // 普通消息发送
                    socket.emit('send_message', {
                        nickname: nickname,
                        message: message
                    });
                }
            }
            messageInputEl.value = '';
        }
    }
    
    // 更新输入框占位符
    function updateInputPlaceholder(customText = '') {
        if (customText) {
            messageInputEl.placeholder = customText;
            // 根据不同模式添加不同的视觉提示
            if (customText.includes('视频地址')) {
                messageInputEl.style.borderColor = '#4CAF50';
                messageInputEl.style.backgroundColor = '#f1f8e9';
            } else if (customText.includes('庄园主')) {
                messageInputEl.style.borderColor = '#8a2be2';
                messageInputEl.style.backgroundColor = '#f0e6ff';
            }
        } else {
            messageInputEl.placeholder = '输入消息...';
            // 恢复默认样式
            messageInputEl.style.borderColor = '';
            messageInputEl.style.backgroundColor = '';
        }
    }

    // 添加普通消息
    function addMessage(data, isOwn) {
        const { nickname, message, timestamp, mentioned } = data;
        const sender = nickname;
        const content = message;
        
        const messageDiv = document.createElement('div');
        messageDiv.className = isOwn ? 'message message-own' : 'message';
        
        // 检查是否是@当前用户的消息
        if (mentioned === nickname && !isOwn) {
            messageDiv.style.backgroundColor = '#fff7e6';
        }
        
        // 头像
        const avatarDiv = document.createElement('div');
        avatarDiv.className = 'message-avatar';
        avatarDiv.textContent = sender.charAt(0).toUpperCase();
        
        // 消息内容容器
        const contentWrapper = document.createElement('div');
        contentWrapper.className = 'message-content-wrapper';
        
        // 只有非自己发送的消息才显示昵称和时间
        if (!isOwn) {
            const messageHeader = document.createElement('div');
            messageHeader.className = 'message-header';
            
            const nicknameSpan = document.createElement('span');
            nicknameSpan.className = 'message-nickname';
            nicknameSpan.textContent = sender;
            
            const timeSpan = document.createElement('span');
            timeSpan.className = 'message-time';
            timeSpan.textContent = timestamp;
            
            messageHeader.appendChild(nicknameSpan);
            messageHeader.appendChild(timeSpan);
            contentWrapper.appendChild(messageHeader);
        }
        
        // 消息内容
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        
        // 处理@提及和emoji
        const formattedContent = formatMessageContent(content);
        contentDiv.innerHTML = formattedContent;
        
        contentWrapper.appendChild(contentDiv);
        
        messageDiv.appendChild(avatarDiv);
        messageDiv.appendChild(contentWrapper);
        
        chatMessagesEl.appendChild(messageDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 添加系统消息
    function addSystemMessage(content) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'system-message';
        systemDiv.textContent = content;
        
        chatMessagesEl.appendChild(systemDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 添加电影消息（包含iframe）
    function addMovieMessage(prefix, iframeSrc) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'system-message movie-message';
        
        // 创建前缀文本节点
        const prefixNode = document.createTextNode(prefix);
        systemDiv.appendChild(prefixNode);
        
        // 创建iframe元素
        const iframe = document.createElement('iframe');
        iframe.src = iframeSrc;
        iframe.width = '400';
        iframe.height = '400';
        iframe.allowFullscreen = true;
        iframe.style.border = '1px solid #ddd';
        iframe.style.borderRadius = '4px';
        
        systemDiv.appendChild(iframe);
        
        chatMessagesEl.appendChild(systemDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 添加命令响应
    function addCommandResponse(content) {
        const commandDiv = document.createElement('div');
        commandDiv.className = 'command-response';
        commandDiv.style.color = '#333';
        commandDiv.style.background = '#f5f5f5';
        commandDiv.style.padding = '10px';
        commandDiv.style.borderRadius = '5px';
        commandDiv.style.margin = '10px 0';
        commandDiv.style.whiteSpace = 'pre-wrap';
        commandDiv.textContent = content;
        
        chatMessagesEl.appendChild(commandDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 添加HTML内容
    function addHtmlContent(content) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'system-message';
        systemDiv.innerHTML = content;
        
        chatMessagesEl.appendChild(systemDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 添加帮助消息（格式化显示）
    function addHelpMessage(content) {
        const helpDiv = document.createElement('div');
        helpDiv.className = 'system-message';
        helpDiv.style.background = '#f6ffed';
        helpDiv.style.color = '#389e0d';
        helpDiv.style.textAlign = 'left';
        helpDiv.style.whiteSpace = 'pre-wrap';
        helpDiv.textContent = content;
        
        chatMessagesEl.appendChild(helpDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 添加庄园主消息（特殊气泡样式）
    function addManorOwnerMessage(sender, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message manor-owner-message';
        
        // 使用气泡.svg作为背景，去掉红色边框和背景
        messageDiv.style.backgroundImage = "url('/static/images/气泡.svg')";
        messageDiv.style.backgroundSize = 'cover';
        messageDiv.style.backgroundRepeat = 'no-repeat';
        messageDiv.style.borderRadius = '10px';
        messageDiv.style.padding = '15px';
        messageDiv.style.margin = '10px 0';
        messageDiv.style.boxShadow = '0 2px 5px rgba(0, 0, 0, 0.2)';
        messageDiv.style.position = 'relative';
        
        // 头像 - 使用文字头像，黑色文字"兑"和白色背景
        const avatarDiv = document.createElement('div');
        avatarDiv.className = 'message-avatar';
        avatarDiv.style.width = '40px';
        avatarDiv.style.height = '40px';
        avatarDiv.style.borderRadius = '50%';
        avatarDiv.style.backgroundColor = '#ffffff';
        avatarDiv.style.color = '#000000';
        avatarDiv.style.display = 'flex';
        avatarDiv.style.alignItems = 'center';
        avatarDiv.style.justifyContent = 'center';
        avatarDiv.style.fontSize = '20px';
        avatarDiv.style.fontWeight = 'bold';
        avatarDiv.style.border = '2px solid #fff';
        avatarDiv.textContent = '兑';
        
        // 消息内容容器
        const contentWrapper = document.createElement('div');
        contentWrapper.className = 'message-content-wrapper';
        
        // 昵称
        const nicknameSpan = document.createElement('span');
        nicknameSpan.className = 'message-nickname';
        nicknameSpan.style.color = '#8a2be2';
        nicknameSpan.style.fontWeight = 'bold';
        nicknameSpan.style.fontSize = '14px';
        nicknameSpan.textContent = sender;
        
        // 内容 - 深色字体以增强对比度
        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.style.color = '#333333';
        contentDiv.style.fontSize = '15px';
        contentDiv.style.whiteSpace = 'pre-wrap';
        contentDiv.style.lineHeight = '1.5';
        contentDiv.style.fontWeight = '500';
        
        // 格式化内容，保留特殊格式
        contentDiv.textContent = content;
        
        contentWrapper.appendChild(nicknameSpan);
        contentWrapper.appendChild(contentDiv);
        
        messageDiv.appendChild(avatarDiv);
        messageDiv.appendChild(contentWrapper);
        
        chatMessagesEl.appendChild(messageDiv);
        chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
    }

    // 更新用户列表
    function updateUserList(users) {
        const onlineUsersEl = document.getElementById('online-users');
        onlineUsersEl.innerHTML = '';
        
        // 添加用户数量显示
        const userCountEl = document.getElementById('users-count');
        if (userCountEl) {
            userCountEl.textContent = users.length;
        }
        
        // 添加用户统计行
        const statsLi = document.createElement('li');
        statsLi.className = 'user-stats';
        statsLi.style.backgroundColor = '#34495e';
        statsLi.style.padding = '8px 20px';
        statsLi.style.color = '#95a5a6';
        statsLi.style.fontSize = '14px';
        statsLi.style.fontWeight = 'bold';
        statsLi.style.borderBottom = '1px solid #4a5568';
        statsLi.textContent = `在线用户 (${users.length})`;
        onlineUsersEl.appendChild(statsLi);
        
        users.forEach(user => {
            const li = document.createElement('li');
            li.className = user === nickname ? 'current-user' : 'user-item';
            
            // 用户头像容器
            const avatarContainer = document.createElement('div');
            
            // 用户头像
            const avatarDiv = document.createElement('div');
            avatarDiv.className = 'user-avatar';
            avatarDiv.textContent = user.charAt(0).toUpperCase();
            
            // 在线状态
            const statusDot = document.createElement('div');
            statusDot.className = 'user-status';
            
            avatarContainer.appendChild(avatarDiv);
            avatarContainer.appendChild(statusDot);
            
            // 用户信息
            const userInfo = document.createElement('div');
            userInfo.className = 'user-info';
            
            // 用户名
            const userNameSpan = document.createElement('div');
            userNameSpan.className = 'user-name';
            userNameSpan.textContent = user;
            
            // 状态文本
            const statusText = document.createElement('div');
            statusText.className = 'user-status-text';
            
            if (user === nickname) {
                statusText.textContent = '当前用户';
            } else {
                statusText.textContent = '在线';
            }
            
            userInfo.appendChild(userNameSpan);
            userInfo.appendChild(statusText);
            
            li.appendChild(avatarContainer);
            li.appendChild(userInfo);
            
            onlineUsersEl.appendChild(li);
        });
    }

    // 格式化消息内容（处理@提及和emoji）
    function formatMessageContent(content) {
        // 处理@提及
        let formatted = content.replace(/@(\S+)/g, '<span style="color: #667eea; font-weight: 500;">@$1</span>');
        
        // 这里可以添加更多的emoji支持
        return formatted;
    }

    // 退出登录
    function logout() {
        // 确认是否退出
        if (confirm('确定要退出聊天室吗？')) {
            // 发送离开消息给服务器
            socket.emit('user_left', { nickname: nickname });
            
            // 断开WebSocket连接
            socket.disconnect();
            
            // 清除可能存在的本地存储信息
            localStorage.removeItem('chat_nickname');
            localStorage.removeItem('chat_server');
            
            // 重定向到登录页面
            window.location.href = '/';
        }
    }
    
    // 绑定退出按钮点击事件
    document.addEventListener('DOMContentLoaded', function() {
        const logoutBtn = document.getElementById('logout-btn');
        if (logoutBtn) {
            logoutBtn.addEventListener('click', logout);
        }
    });

    // 事件监听
    sendBtnEl.addEventListener('click', sendMessage);
    
    messageInputEl.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            sendMessage();
        }
    });
    
    // 点击文档其他地方关闭emoji选择器
    document.addEventListener('click', function(e) {
        const emojiBtn = document.getElementById('emoji-btn');
        const emojiPicker = document.getElementById('emoji-picker');
        if (emojiBtn && emojiPicker && !emojiBtn.contains(e.target) && !emojiPicker.contains(e.target)) {
            emojiPicker.classList.remove('show');
        }
    });

    logoutBtnEl.addEventListener('click', logout);

    // 窗口关闭时发送离开消息
    window.addEventListener('beforeunload', function() {
        socket.emit('leave', { nickname: nickname });
    });
});