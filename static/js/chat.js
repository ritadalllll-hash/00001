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
    // 历史消息加载状态
    let historyLoaded = false;
    // 音乐播放相关状态
    let musicPlayer = null;
    let audioElement = null;
    let currentSongIndex = 0;
    let isPlaying = false;
    // 音乐列表
    const musicList = [
        {
            title: '唯一',
            artist: 'G.E.M. 邓紫棋',
            url: 'https://www.gequhai.com/play/1029',
            cover: 'https://picsum.photos/id/177/300/300' // 邓紫棋封面图片 - 唯一
        },
        {
            title: '光年之外',
            artist: 'G.E.M. 邓紫棋',
            url: 'https://www.gequhai.com/play/538',
            cover: 'https://picsum.photos/id/178/300/300' // 邓紫棋封面图片 - 光年之外
        },
        {
            title: '再见',
            artist: 'G.E.M. 邓紫棋',
            url: 'https://www.gequhai.com/play/539',
            cover: 'https://picsum.photos/id/179/300/300' // 邓紫棋封面图片 - 再见
        }
    ];
    
    // 初始化emoji选择器
    initEmojiPicker();
    
    // 初始化快捷按键
    initQuickActions();
    
    // 初始化音乐播放器
    initMusicPlayer();
    
    // 加载历史消息
    loadMessageHistory();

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
                // AI聊天回复使用庄园主消息样式
                addManorOwnerMessage(data.sender, data.content);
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
            case 'weather':
                // 处理会话结束标志
                if (data.end_session) {
                    // 恢复默认背景
                    restoreDefaultBackground();
                    addSystemMessage(prefix + data.content);
                } else {
                    // 添加带背景切换按钮的天气消息
                    addWeatherMessageWithBackgroundButton(prefix + data.content, data.content);
                }
                break;
            case 'music':
                // 处理音乐命令
                toggleMusicPlayer();
                break;
            case 'help':
                // 帮助信息使用特殊格式显示
                addHelpMessage(data.content);
                break;
            case 'list':
                addSystemMessage(prefix + data.content);
                break;
            case 'html':
                // 使用addHtmlContent函数显示HTML内容
                addHtmlContent(prefix + data.content);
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
        const messageInput = messageInputEl;
        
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
    
    // 初始化快捷按键功能
    function initQuickActions() {
        const quickBtns = document.querySelectorAll('.quick-btn');
        const messageInput = document.getElementById('message-input');
        
        if (!messageInput) return;
        
        // 为每个快捷按键添加点击事件
        quickBtns.forEach(btn => {
            btn.addEventListener('click', function(e) {
                e.stopPropagation();
                const target = this.getAttribute('data-target');
                const input = messageInput;
                
                // 处理特殊的@音乐快捷按键
                if (target === '@音乐') {
                    // 直接打开音乐播放器
                    toggleMusicPlayer();
                } else {
                    // 其他快捷按键正常处理
                    input.value = target;
                    input.focus();
                }
            });
        });
    }
    
    // 初始化音乐播放器功能
    function initMusicPlayer() {
        musicPlayer = document.getElementById('music-player');
        audioElement = document.createElement('audio');
        
        if (!musicPlayer) return;
        
        // 获取音乐播放器DOM元素
        const closeBtn = document.getElementById('close-music');
        const prevBtn = document.getElementById('prev-song');
        const playPauseBtn = document.getElementById('play-pause');
        const nextBtn = document.getElementById('next-song');
        const currentSongEl = document.getElementById('current-song');
        const currentArtistEl = document.getElementById('current-artist');
        
        // 加载第一首歌曲
        loadSong(0);
        
        // 播放/暂停控制
        playPauseBtn.addEventListener('click', function() {
            togglePlayPause();
        });
        
        // 上一曲控制
        prevBtn.addEventListener('click', function() {
            playPreviousSong();
        });
        
        // 下一曲控制
        nextBtn.addEventListener('click', function() {
            playNextSong();
        });
        
        // 关闭音乐播放器
        closeBtn.addEventListener('click', function() {
            hideMusicPlayer();
        });
        
        // 监听音频播放结束事件
        audioElement.addEventListener('ended', function() {
            playNextSong();
        });
    }
    
    // 加载歌曲
    function loadSong(index) {
        if (index < 0 || index >= musicList.length) return;
        
        currentSongIndex = index;
        const song = musicList[index];
        const albumCoverImg = document.querySelector('.album-cover img');
        
        // 更新音频元素
        audioElement.src = song.url;
        
        // 更新UI显示
        const currentSongEl = document.getElementById('current-song');
        const currentArtistEl = document.getElementById('current-artist');
        
        if (currentSongEl) currentSongEl.textContent = song.title;
        if (currentArtistEl) currentArtistEl.textContent = song.artist;
        if (albumCoverImg && song.cover) {
            // 移除旋转类以更新图片
            albumCoverImg.classList.remove('rotating');
            // 更新封面图片
            albumCoverImg.src = song.cover;
            // 如果当前正在播放，重新添加旋转类
            if (isPlaying) {
                // 使用setTimeout确保图片加载完成后再添加旋转效果
                setTimeout(() => {
                    albumCoverImg.classList.add('rotating');
                }, 100);
            }
        }
        
        // 如果当前正在播放，则继续播放
        if (isPlaying) {
            audioElement.play();
        }
    }
    
    // 切换播放/暂停
    function togglePlayPause() {
        const playPauseBtn = document.getElementById('play-pause');
        const albumCoverImg = document.querySelector('.album-cover img');
        
        if (!playPauseBtn) return;
        
        if (isPlaying) {
            // 暂停播放
            audioElement.pause();
            playPauseBtn.textContent = '▶️';
            playPauseBtn.classList.remove('play');
            // 移除旋转效果
            if (albumCoverImg) albumCoverImg.classList.remove('rotating');
        } else {
            // 开始播放
            audioElement.play();
            playPauseBtn.textContent = '⏸️';
            playPauseBtn.classList.add('play');
            // 添加旋转效果
            if (albumCoverImg) albumCoverImg.classList.add('rotating');
        }
        
        isPlaying = !isPlaying;
    }
    
    // 播放上一曲
    function playPreviousSong() {
        const newIndex = (currentSongIndex - 1 + musicList.length) % musicList.length;
        loadSong(newIndex);
    }
    
    // 播放下一曲
    function playNextSong() {
        const newIndex = (currentSongIndex + 1) % musicList.length;
        loadSong(newIndex);
    }
    
    // 显示音乐播放器
    function showMusicPlayer() {
        if (musicPlayer) {
            musicPlayer.classList.add('show');
        }
    }
    
    // 隐藏音乐播放器
    function hideMusicPlayer() {
        if (musicPlayer) {
            musicPlayer.classList.remove('show');
        }
    }
    
    // 切换音乐播放器显示/隐藏
    function toggleMusicPlayer() {
        if (musicPlayer) {
            musicPlayer.classList.toggle('show');
        }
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
        
        // 为新添加的@AAA鸟嘴批发商标签绑定点击事件
        setTimeout(() => {
            const mentionAI = contentDiv.querySelector('.mention-ai');
            if (mentionAI) {
                mentionAI.addEventListener('click', function() {
                    // 进入庄园主对话模式
                    manorOwnerMode = true;
                    updateInputPlaceholder('与庄园主对话中...');
                    // 聚焦到输入框
                    messageInputEl.focus();
                });
            }
        }, 0);
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
    }

    // 添加系统消息
    function addSystemMessage(content) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'system-message';
        systemDiv.textContent = content;
        
        chatMessagesEl.appendChild(systemDiv);
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
    }
    
    // 添加带背景切换按钮的天气消息
    function addWeatherMessageWithBackgroundButton(content, weatherContent) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'system-message';
        
        // 创建消息内容元素
        const contentSpan = document.createElement('span');
        contentSpan.textContent = content;
        systemDiv.appendChild(contentSpan);
        
        // 创建背景切换按钮
        const backgroundButton = document.createElement('button');
        backgroundButton.textContent = '切换天气背景';
        backgroundButton.classList.add('weather-background-btn');
        backgroundButton.style.marginLeft = '10px';
        backgroundButton.style.padding = '5px 10px';
        backgroundButton.style.border = '1px solid #ddd';
        backgroundButton.style.borderRadius = '4px';
        backgroundButton.style.backgroundColor = '#f5f5f5';
        backgroundButton.style.cursor = 'pointer';
        backgroundButton.addEventListener('click', function() {
            changeBackgroundBasedOnWeather(weatherContent);
        });
        
        // 添加按钮到消息容器
        systemDiv.appendChild(backgroundButton);
        chatMessagesEl.appendChild(systemDiv);
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
    }

    // 根据天气内容判断天气类型
    function determineWeatherType(weatherContent) {
        // 调试信息
        console.log('正在分析的天气内容:', weatherContent);
        
        // 将内容转换为小写便于匹配
        const contentLower = weatherContent.toLowerCase();
        const weatherTypes = {
            sunny: ['晴', '晴朗', '阳光', 'sunny', 'clear'],
            cloudy: ['多云', '阴天', 'cloudy', 'overcast'],
            rainy: ['雨', '下雨', '降雨', 'rain', 'drizzle'],
            snowy: ['雪', '下雪', 'snow', 'snowy'],
            windy: ['风', '大风', 'windy', 'breezy'],
            foggy: ['雾', '雾霾', 'fog', 'foggy']
        };
        
        // 遍历天气类型，检查是否包含关键词
        for (const [type, keywords] of Object.entries(weatherTypes)) {
            console.log(`检查天气类型: ${type}`);
            for (const keyword of keywords) {
                console.log(`  检查关键词: ${keyword}, 是否包含: ${contentLower.includes(keyword)}`);
                // 对中文关键词不使用toLowerCase，因为中文没有大小写之分
                if (keyword.match(/[\u4e00-\u9fa5]/)) {
                    // 中文关键词，使用原始内容检查
                    if (weatherContent.includes(keyword)) {
                        console.log(`  匹配到中文关键词: ${keyword}, 返回天气类型: ${type}`);
                        return type;
                    }
                } else {
                    // 英文关键词，使用小写内容检查
                    if (contentLower.includes(keyword)) {
                        console.log(`  匹配到英文关键词: ${keyword}, 返回天气类型: ${type}`);
                        return type;
                    }
                }
            }
        }
        
        // 默认返回晴天
        console.log('未匹配到任何天气关键词，默认返回晴天');
        return 'sunny';
    }

    // 根据天气类型改变聊天背景
    function changeBackgroundBasedOnWeather(weatherContent) {
        const weatherType = determineWeatherType(weatherContent);
        const chatBody = document.querySelector('.chat-body');
        const backgrounds = {
            sunny: 'url("/static/images/sunny.svg")',
            cloudy: 'url("/static/images/cloudy.svg")',
            rainy: 'url("/static/images/rainy.svg")',
            snowy: 'url("/static/images/snowy.svg")',
            windy: 'url("/static/images/windy.svg")',
            foggy: 'url("/static/images/foggy.svg")'
        };
        
        // 调试信息
        console.log('天气内容:', weatherContent);
        console.log('天气类型:', weatherType);
        console.log('背景图片:', backgrounds[weatherType]);
        console.log('chatBody元素:', chatBody);
        
        // 设置背景图片
        if (chatBody && backgrounds[weatherType]) {
            chatBody.style.backgroundImage = backgrounds[weatherType];
            chatBody.style.backgroundSize = 'cover';
            chatBody.style.backgroundPosition = 'center';
            chatBody.style.backgroundRepeat = 'no-repeat';
            // 确保背景图片在最底层
            chatBody.style.zIndex = '-1';
        }
    }

    // 恢复默认背景
    function restoreDefaultBackground() {
        const chatBody = document.querySelector('.chat-body');
        // 移除背景图片，恢复默认背景色
        chatBody.style.backgroundImage = 'none';
        chatBody.style.backgroundSize = '';
        chatBody.style.backgroundPosition = '';
        chatBody.style.backgroundRepeat = '';
        // 确保使用默认背景色
        chatBody.style.backgroundColor = '#f7fafc';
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
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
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
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
    }

    // 添加HTML内容
    function addHtmlContent(content) {
        const systemDiv = document.createElement('div');
        systemDiv.className = 'system-message';
        systemDiv.innerHTML = content;
        
        chatMessagesEl.appendChild(systemDiv);
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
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
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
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
        
        // 如果历史消息已经加载完成，才进行平滑滚动
        if (historyLoaded) {
            chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
        } else {
            // 加载历史消息时不滚动，最后统一处理
            chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
        }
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
        // 处理@提及，为@AAA鸟嘴批发商添加特殊类名以便绑定点击事件
        let formatted = content.replace(/@AAA鸟嘴批发商/g, '<span class="mention-ai" style="color: #667eea; font-weight: 500; cursor: pointer;">@AAA鸟嘴批发商</span>');
        
        // 处理其他@提及
        formatted = formatted.replace(/@(\S+)/g, '<span style="color: #667eea; font-weight: 500;">@$1</span>');
        
        // 这里可以添加更多的emoji支持
        return formatted;
    }
    
    // 加载历史消息
    function loadMessageHistory() {
        // 显示加载提示
        const loadingDiv = document.createElement('div');
        loadingDiv.id = 'history-loading';
        loadingDiv.className = 'system-message';
        loadingDiv.style.color = '#666';
        loadingDiv.textContent = '加载历史消息中...';
        chatMessagesEl.appendChild(loadingDiv);
        
        // 调用API获取历史消息
        fetch('/api/history?limit=50')
            .then(response => response.json())
            .then(data => {
                // 移除加载提示
                loadingDiv.remove();
                
                if (data.success && data.messages && data.messages.length > 0) {
                    // 添加历史消息标记
                    const historyDivider = document.createElement('div');
                    historyDivider.className = 'message-divider';
                    historyDivider.style.textAlign = 'center';
                    historyDivider.style.margin = '10px 0';
                    historyDivider.style.color = '#999';
                    historyDivider.style.fontSize = '12px';
                    historyDivider.style.borderTop = '1px dashed #ddd';
                    historyDivider.style.paddingTop = '10px';
                    historyDivider.textContent = '以下是历史消息';
                    chatMessagesEl.appendChild(historyDivider);
                    
                    // 遍历历史消息
                    data.messages.forEach(msg => {
                        // 根据消息类型添加不同的消息
                        switch(msg.type) {
                            case 'message':
                                // 用户消息
                                addMessage({
                                    nickname: msg.nickname,
                                    message: msg.message,
                                    timestamp: msg.timestamp,
                                    mentioned: msg.mentioned
                                }, msg.nickname === nickname);
                                break;
                            case 'ai_response':
                                // AI回复消息
                                addSystemMessage(`[AI] ${msg.content}`);
                                break;
                            case 'system':
                                // 系统消息
                                addSystemMessage(msg.content);
                                break;
                        }
                    });
                    
                    // 添加历史消息结束标记
                    const endDivider = document.createElement('div');
                    endDivider.className = 'message-divider';
                    endDivider.style.textAlign = 'center';
                    endDivider.style.margin = '10px 0';
                    endDivider.style.color = '#999';
                    endDivider.style.fontSize = '12px';
                    endDivider.style.borderBottom = '1px dashed #ddd';
                    endDivider.style.paddingBottom = '10px';
                    endDivider.textContent = '历史消息结束';
                    chatMessagesEl.appendChild(endDivider);
                } else {
                    // 没有历史消息，不显示
                }
                
                // 标记历史消息加载完成
                historyLoaded = true;
                
                // 滚动到底部
                setTimeout(() => {
                    chatMessagesEl.scrollTo({ top: chatMessagesEl.scrollHeight, behavior: 'smooth' });
                }, 100);
            })
            .catch(error => {
                console.error('加载历史消息失败:', error);
                loadingDiv.textContent = '加载历史消息失败';
                // 3秒后自动移除失败提示
                setTimeout(() => {
                    loadingDiv.remove();
                }, 3000);
                
                // 即使加载失败，也要标记为已完成，避免影响新消息显示
                historyLoaded = true;
            });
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