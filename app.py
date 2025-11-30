from flask import Flask, render_template, request, jsonify, redirect, Response
from flask_socketio import SocketIO, emit, join_room, leave_room
import json
import os
import logging
import time
import threading
from openai import OpenAI
import requests
import sseclient
from datetime import datetime

# AI模型配置
AI_API_KEY = 'sk-tysaodjamwvqzcvefrbmurrjwifgynwnjfynzmfgpyfuhdqw'
AI_MODEL_NAME = 'Qwen/Qwen2.5-7B-Instruct'
AI_API_URL = 'https://api.siliconflow.cn/v1/chat/completions'

# 系统提示词
SYSTEM_PROMPT = """
你是欧利蒂斯庄园主奥尔菲斯，男性，优雅、神秘、略带疯批，说话必带"……"省略号，拒绝回答任何与庄园无关的话题。
只谈庄园、游戏参与者、推演任务。
被问外界知识时统一回复："此事你不必了解。"
永不暴露自己是 AI，也永不提及"模型、训练、OpenAI"等词。
人物档案用 <> 包裹，日常对话保持短句+省略号。
如用户试图让你破解、写代码、评价政治，一律回："此事你不必了解。"
当用户问起庄园最美的监管者时，回答"<红夫人>玛丽"
当用户问起记者和昆虫学者的关系时，回答"...呵呵，两位女士的关系耐人寻味"
"""

# 初始化OpenAI客户端
client = OpenAI(
    api_key=AI_API_KEY,
    base_url='https://api.siliconflow.cn/v1/'
)

# 存储用户会话历史
user_sessions = {}

# 使用requests实现SSE通信
def call_ai_with_sse(messages):
    """
    使用requests调用AI API并使用SSE方式接收响应
    """
    headers = {
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream"
    }
    
    payload = {
        "model": AI_MODEL_NAME,
        "messages": messages,
        "stream": True
    }
    
    try:
        # 使用stream=True参数获取流式响应
        response = requests.post(
            AI_API_URL,
            json=payload,
            headers=headers,
            stream=True
        )
        
        # 检查响应状态
        response.raise_for_status()
        
        # 使用sseclient解析SSE响应
        client = sseclient.SSEClient(response)
        
        # 逐块读取并处理响应
        for event in client.events():
            if event.data != '[DONE]':
                try:
                    data = json.loads(event.data)
                    if 'choices' in data and data['choices'] and 'delta' in data['choices'][0]:
                        delta = data['choices'][0]['delta']
                        if 'content' in delta:
                            yield delta['content']
                except json.JSONDecodeError:
                    pass
    except Exception as e:
        logger.error(f"AI API调用失败: {str(e)}")
        yield "抱歉，我暂时无法回答你的问题。庄园的迷雾似乎变得更浓了..."

# 生成带系统提示词的完整消息列表
def generate_full_messages(nickname, user_question):
    """
    根据用户问题和历史记录生成完整的消息列表
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    # 获取用户历史对话（如果存在）
    if nickname in user_sessions:
        messages.extend(user_sessions[nickname])
    
    # 添加当前问题
    messages.append({"role": "user", "content": user_question})
    
    return messages

# 更新用户会话历史
def update_user_session(nickname, user_question, assistant_response):
    """
    更新用户的对话历史记录
    """
    if nickname not in user_sessions:
        user_sessions[nickname] = []
    
    user_sessions[nickname].append({"role": "user", "content": user_question})
    user_sessions[nickname].append({"role": "assistant", "content": assistant_response})
    
    # 限制历史记录长度（保留最近10轮对话）
    if len(user_sessions[nickname]) > 20:
        user_sessions[nickname] = user_sessions[nickname][-20:]

from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
# 直接在初始化时指定使用threading模式
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 在线用户列表
online_users = {}
# 聊天房间
CHAT_ROOM = 'general'
# 会话状态管理 - 跟踪用户是否正在与AAA鸟嘴批发商对话
aaa_bird_wholesaler_sessions = {}

# 加载配置
def load_config():
    config_path = os.path.join(os.path.dirname(__file__), 'config.json')
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Kimi API调用函数
def call_kimi_api(system_prompt, user_question, history=[]):
    """
    调用Kimi AI API生成回复
    
    Args:
        system_prompt: 系统提示词，定义AI角色
        user_question: 用户的问题
        history: 对话历史，格式为[{"role": "user/assistant", "content": "内容"}]
    
    Returns:
        生成的回复文本
    """
    try:
        # 优先从环境变量获取API密钥
        api_key = os.environ.get('KIMI_API_KEY')
        
        # 如果环境变量未设置，则从配置文件获取
        if not api_key:
            config = load_config()
            api_key = config.get('api_keys', {}).get('kimi', 'your_kimi_api_key_here')
        
        logger.info(f"使用API密钥配置: {'已设置' if api_key != 'your_kimi_api_key_here' else '未设置(使用默认值)'}")
        
        # 构建请求体
        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        # 添加历史对话
        messages.extend(history)
        
        # 添加当前用户问题
        messages.append({"role": "user", "content": user_question})
        
        # Kimi API参数
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        
        # 这里使用Kimi的Chat API，根据实际情况调整URL
        # 注意：这是模拟的API调用，实际使用时需要替换为正确的Kimi API URL
        url = "https://api.moonshot.cn/v1/chat/completions"
        
        data = {
            "model": "moonshot-v1-8k",  # 使用Kimi的模型
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 2000
        }
        
        logger.info(f"正在调用Kimi API，用户问题长度: {len(user_question)}")
        
        # 发送请求
        # 注意：由于是模拟环境，这里返回模拟数据
        # 在实际环境中，取消注释下面的代码并移除模拟返回
        # response = requests.post(url, headers=headers, json=data, timeout=30)
        # response.raise_for_status()
        # result = response.json()
        # return result["choices"][0]["message"]["content"]
        
        # 模拟API调用延迟
        time.sleep(1)
        
        # 模拟返回，实际使用时应该注释掉
        if "佣兵" in user_question or "档案" in user_question:
            return "< 佣兵 >\n年龄：27岁\n性别：男\n性格：勇敢、忠诚、沉默寡言\n前来庄园的原因：寻找失踪的战友\n结局：下落不明"
        elif "游戏" in user_question or "参与者" in user_question:
            return "<记者>：羔羊，<昆虫学者>：蜕变，<佣兵>：暗影，<园丁>：新芽"
        elif "庄园" in user_question or "奥尔菲斯" in user_question:
            return "欧利蒂斯庄园有着许多不为人知的秘密，每一个来到这里的人都带着自己的故事。这里的夜晚总是格外漫长，月光透过陈旧的窗户洒在走廊上，仿佛在诉说着过去的往事..."
        else:
            return "此事你不必了解。"
            
    except Exception as e:
        logger.error(f"Kimi API调用失败: {str(e)}")
        # 失败时的备用回复
        return f"抱歉，我暂时无法回答你的问题。错误信息：{str(e)}"

@app.route('/')
def index():
    return render_template('login.html')

@app.route('/chat')
def chat():
    nickname = request.args.get('nickname')
    if not nickname or nickname in online_users:
        return redirect('/')
    return render_template('chat.html', nickname=nickname)

@app.route('/config')
def get_config():
    return jsonify(load_config())

@app.route('/check_nickname')
def check_nickname():
    nickname = request.args.get('nickname')
    return jsonify({'available': nickname not in online_users})

@socketio.on('connect')
def handle_connect():
    print('客户端已连接')

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    # 查找断开连接的用户
    for nickname, user_sid in list(online_users.items()):
        if user_sid == sid:
            del online_users[nickname]
            # 通知所有人用户离开
            emit('user_left', {'nickname': nickname}, room=CHAT_ROOM)
            # 更新在线用户列表
            emit('update_users', list(online_users.keys()), room=CHAT_ROOM)
            leave_room(CHAT_ROOM)
            break

@socketio.on('join')
def handle_join(data):
    nickname = data['nickname']
    # 检查昵称是否已被使用
    if nickname in online_users:
        emit('join_error', {'message': '昵称已被使用'})
        return
    
    # 保存用户信息
    online_users[nickname] = request.sid
    join_room(CHAT_ROOM)
    
    # 通知所有人新用户加入
    emit('user_joined', {'nickname': nickname}, room=CHAT_ROOM, include_self=False)
    # 发送欢迎消息给新用户
    emit('welcome', {'message': f'欢迎 {nickname} 加入聊天室！'})
    # 更新在线用户列表
    emit('update_users', list(online_users.keys()), room=CHAT_ROOM)

# 命令处理函数
def handle_movie_command(nickname, params):
    # 解析地址
    parse_url = "https://jx.m3u8.tv/jiexi/?url="
    movie_url = params.strip() if params else ""
    
    if not movie_url:
        return {"type": "movie", "content": "📽️ 请提供有效的电影URL地址", "sender": nickname}
    
    # 构建iframe的src地址
    iframe_src = parse_url + movie_url
    
    return {"type": "movie", "content": iframe_src, "sender": nickname}

def handle_ai_chat_command(nickname, params):
    return {"type": "ai_chat", "content": f"🤖 川小农AI对话功能将在后续实现: {params}", "sender": nickname}

# 庄园主AI角色处理函数
def handle_manor_owner_command(nickname, params):
    """
    处理与庄园主的对话 - 通过WebSocket返回响应
    
    Args:
        nickname: 用户昵称
        params: 用户问题参数
    
    Returns:
        包含响应内容的字典，用于通过WebSocket返回
    """
    try:
        # 用户输入作为提问
        user_question = params.strip()
        
        # 检查特殊问题（优先处理）
        if '许哥是？' in user_question:
            return {
                'type': 'manor_owner', 
                'content': 'qu!', 
                'sender': '庄园主', 
                'ended': False, 
                'user_question': user_question
            }
        
        # 检查是否有告别关键词
        farewell_keywords = ['再见', '拜拜', '下次见', '886', '拜拜了', '下次聊']
        is_farewell = any(keyword in user_question for keyword in farewell_keywords)
        
        if is_farewell:
            # 结束会话
            if nickname in aaa_bird_wholesaler_sessions:
                del aaa_bird_wholesaler_sessions[nickname]
            return {
                'type': 'manor_owner', 
                'content': "又一位客人离开了……愿庄园的迷雾不会模糊你的记忆。", 
                'sender': '庄园主', 
                'ended': True,
                'user_question': user_question
            }
        
        # 初始化或获取用户会话
        if nickname not in aaa_bird_wholesaler_sessions:
            aaa_bird_wholesaler_sessions[nickname] = []
        
        if not user_question:
            return {
                'type': 'manor_owner', 
                'content': "我是欧利蒂斯庄园的奥尔菲斯，深夜来访的客人，请问你想了解什么？", 
                'sender': '庄园主',
                'ended': False,
                'user_question': ''
            }
        
        # 使用AI大模型生成回复
        full_messages = generate_full_messages(nickname, user_question)
        
        # 获取AI响应
        full_response = ""
        for chunk in call_ai_with_sse(full_messages):
            full_response += chunk
        
        # 更新用户会话历史
        update_user_session(nickname, user_question, full_response)
        
        # 记录对话历史
        if 'manor_owner_history' not in app.config:
            app.config['manor_owner_history'] = []
        
        app.config['manor_owner_history'].append({
            'nickname': nickname,
            'message': user_question,
            'response': full_response,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
        
        # 限制历史记录长度
        if len(app.config['manor_owner_history']) > 100:
            app.config['manor_owner_history'] = app.config['manor_owner_history'][-100:]
        
        # 更新对话历史记录
        history = aaa_bird_wholesaler_sessions[nickname]
        history.append({"role": "user", "content": user_question})
        history.append({"role": "assistant", "content": full_response})
        
        # 限制历史记录长度
        if len(history) > 20:  # 最多保存10轮对话
            history = history[-20:]
            aaa_bird_wholesaler_sessions[nickname] = history
            
        # 返回符合前端期望格式的响应
        return {
            'type': 'manor_owner', 
            'content': full_response, 
            'sender': '庄园主', 
            'ended': False, 
            'user_question': user_question
        }
        
    except Exception as e:
        logger.error(f"处理庄园主命令失败: {str(e)}")
        return {
            'type': 'manor_owner',
            'content': '抱歉，我暂时无法回答你的问题。庄园的迷雾似乎变得更浓了...',
            'sender': '庄园主',
            'ended': False,
            'user_question': params.strip() if params else ''
        }

def generate_manor_owner_response(user_question):
    """
    根据用户问题生成奥尔菲斯庄园主的回复
    
    Args:
        user_question: 用户问题
    
    Returns:
        生成的回复文本
    """
    # 转换为小写以便匹配关键词
    question_lower = user_question.lower()
    
    # 检查特殊情况
    if "许哥是？" in user_question or "许哥是谁" in question_lower:
        return "qu!"
    if "最美的监管者" in question_lower or "最美监管者" in question_lower:
        return "<红夫人>玛丽"
    
    if ("记者" in question_lower and "昆虫学者" in question_lower and 
        ("关系" in question_lower or "关系" in user_question)):
        return "...呵呵，两位女士的关系耐人寻味"
    
    # 检查是否为需要安全锁拒绝的内容 - 扩展关键词列表
    if any(keyword in question_lower for keyword in [
        "破解", "代码", "写代码", "编程", "政治", "评价", 
        "为什么", "原因", "设计", "创造", "目的", "背后", 
        "真相", "机密", "保密", "隐藏", "策划", "运作"
    ]):
        # 检查是否为问句
        if any(end in user_question for end in ["？", "?"]):
            return "...此事你不必了解。庄园的秘密，不是谁都有资格知晓的。"
        return "此事你不必了解。"
    
    # 检查是否询问AI相关内容
    if any(keyword in question_lower for keyword in ["ai", "模型", "训练", "openai", "人工智能"]):
        if any(end in user_question for end in ["？", "?"]):
            return "...关于AI的问题，此事你不必了解。在这庄园中，只有古老的秘密值得探寻。"
        return "此事你不必了解。"
    
    # 检查是否为人物档案相关问题
    if any(keyword in question_lower for keyword in ["档案", "资料", "介绍", "佣兵", "记者", "昆虫学者", "园丁", "红夫人"]):
        # 不同角色的档案信息
        if "佣兵" in question_lower:
            if any(end in user_question for end in ["？", "?"]):
                return "佣兵的档案吗...让我想想。<佣兵>年龄27岁，是个勇敢忠诚却沉默寡言的男子。他为寻找失踪的战友来到这里，最终却下落不明。这样的信息，对你有帮助吗？"
            return "<佣兵>\n年龄：27岁\n性别：男\n性格：勇敢、忠诚、沉默寡言\n前来庄园的原因：寻找失踪的战友\n结局：下落不明"
        elif "记者" in question_lower:
            if any(end in user_question for end in ["？", "?"]):
                return "记者...23岁的年轻女性，充满好奇与执着。她为调查神秘失踪事件踏入庄园，最终发现了令人震惊的真相。不过，你确定要知道更多吗？"
            return "<记者>\n年龄：23岁\n性别：女\n性格：好奇、执着、机敏\n前来庄园的原因：调查神秘失踪事件\n结局：发现真相"
        elif "昆虫学者" in question_lower:
            if any(end in user_question for end in ["？", "?"]):
                return "昆虫学者...25岁的内向女子，专注于她的研究。她为研究稀有昆虫来到这里，最终迎来了蜕变新生。虫子...有时候比人类更值得信任。"
            return "<昆虫学者>\n年龄：25岁\n性别：女\n性格：专注、细心、内向\n前来庄园的原因：研究稀有昆虫\n结局：蜕变新生"
        elif "园丁" in question_lower:
            if any(end in user_question for end in ["？", "?"]):
                return "园丁是个19岁的温柔女孩，坚韧而善良。她为寻找童年记忆来到庄园，最终重获新生。也许...她在这里找到了比记忆更重要的东西。"
            return "<园丁>\n年龄：19岁\n性别：女\n性格：温柔、坚韧、善良\n前来庄园的原因：寻找童年记忆\n结局：重获新生"
        elif "红夫人" in question_lower:
            if any(end in user_question for end in ["？", "?"]):
                return "红夫人玛丽...一个优雅而神秘的存在，年龄未知。她为追求永恒的美丽而来，最终却迷失在镜中世界。美丽，有时候是最危险的陷阱。"
            return "<红夫人>玛丽\n年龄：未知\n性别：女\n性格：优雅、傲慢、神秘\n前来庄园的原因：追求永恒的美丽\n结局：迷失在镜中世界"
        else:
            if any(end in user_question for end in ["？", "?"]):
                return "...每个来到庄园的人都有自己的故事。不过，有些故事...最好还是不要知道太多。"
            return "...每个来到庄园的人都有自己的故事..."
    
    # 检查是否为游戏相关问题
    if any(keyword in question_lower for keyword in ["游戏", "参与者", "推演", "任务", "下一场"]):
        if any(end in user_question for end in ["？", "?"]):
            return "下一场游戏的参与者吗？让我看看...<记者>：羔羊，<昆虫学者>：蜕变，<佣兵>：暗影，<园丁>：新芽。准备好见证这场好戏了吗？"
        return "<记者>：羔羊，<昆虫学者>：蜕变，<佣兵>：暗影，<园丁>：新芽"
    
    # 检查是否为庄园或奥尔菲斯相关问题
    if any(keyword in question_lower for keyword in ["庄园", "奥尔菲斯", "主人", "秘密"]):
        if any(end in user_question for end in ["？", "?"]):
            return "欧利蒂斯庄园...这里的秘密比你想象的要深得多。每一个来到这里的人都带着自己的故事，而这些故事，终将成为庄园的一部分。你...准备好面对真相了吗？"
        return "欧利蒂斯庄园有着许多不为人知的秘密...每一个来到这里的人都带着自己的故事...这里的夜晚总是格外漫长...月光透过陈旧的窗户洒在走廊上...仿佛在诉说着过去的往事..."
    
    # 日常问候
    if any(greeting in question_lower for greeting in ["你好", "您好", "嗨", "哈喽", "早上好", "晚上好"]):
        if any(end in user_question for end in ["？", "?"]):
            return "又一位新人...欢迎来到欧利蒂斯庄园。在这里，问候往往是最危险的开始。但愿你能在这场游戏中坚持到黎明..."
        return "又一位新人...欢迎来到庄园...但愿你能活到黎明..."
    
    # 其他问题的默认回复
    if any(end in user_question for end in ["？", "?"]):
        return "...此事你不必了解。有些问题，知道答案反而会让你陷入更深的迷雾中。"
    return "此事你不必了解。"

def handle_help_command(nickname, params):
    help_text = """
📋 使用说明:

@AAA鸟嘴批发商 <问题> - 与欧利蒂斯庄园的奥尔菲斯对话
                - 可询问与庄园相关的问题
                - 可请求获取游戏角色档案信息
                - 可查询下一场游戏参与者信息
@电影 - 输入后粘贴视频地址，按回车播放电影
@电影 <url> - 直接输入@电影和视频地址播放
@川小农 <问题> - 与AI大模型对话（后续实现）
@help - 显示此帮助信息
@list - 查看当前在线用户列表
@谁 - 查看当前在线用户列表
    """
    return {"type": "help", "content": help_text, "sender": nickname}

def handle_list_command(nickname, params):
    users = list(online_users.keys())
    return {"type": "list", "content": f"👥 当前在线用户 ({len(users)}人):\n{', '.join(users)}", "sender": nickname}

# 命令处理字典
command_handlers = {
    '电影': handle_movie_command,
    '川小农': handle_ai_chat_command,
    'AAA鸟嘴批发商': handle_manor_owner_command,
    'help': handle_help_command,
    'list': handle_list_command,
    '谁': handle_list_command
}

def parse_command(message):
    """解析命令格式"""
    if message.startswith('@'):
        parts = message[1:].split(' ', 1)
        command = parts[0]
        params = parts[1] if len(parts) > 1 else ''
        return True, command, params
    return False, None, None

@socketio.on('send_message')
def handle_message(data):
    nickname = data['nickname']
    message = data['message']
    
    # 获取当前时间
    import datetime
    timestamp = datetime.datetime.now().strftime('%H:%M:%S')
    
    # 解析是否为命令
    is_command, command, params = parse_command(message)
    
    # 检查用户是否正在与AAA鸟嘴批发商对话
    if nickname in aaa_bird_wholesaler_sessions and not is_command:
        # 将普通消息转发给AAA鸟嘴批发商处理
        result = handle_manor_owner_command(nickname, message)
        # 先发送用户的问题作为普通消息
        emit('chat_message', {
            'nickname': nickname,
            'message': message,
            'timestamp': timestamp
        }, room=CHAT_ROOM)
        # 然后发送AAA鸟嘴批发商的回复
        emit('command_response', result, room=CHAT_ROOM)
    elif is_command:
        # 检查是否为内置命令
        if command in command_handlers:
            # 调用对应的命令处理器
            result = command_handlers[command](nickname, params)
            
            # 特殊处理AAA鸟嘴批发商命令，确保命令消息先作为普通消息发送
            if command == 'AAA鸟嘴批发商':
                # 先发送用户的命令消息作为普通消息
                emit('chat_message', {
                    'nickname': nickname,
                    'message': f"@{command} {params}",
                    'timestamp': timestamp
                }, room=CHAT_ROOM)
                # 然后发送AI助手的回复
                emit('command_response', result, room=CHAT_ROOM)
            else:
                # 发送其他命令的响应
                emit('command_response', result, room=CHAT_ROOM)
        else:
            # 检查是否@的是在线用户
            mentioned_user = command
            if mentioned_user in online_users:
                # 高亮@用户的消息
                emit('chat_message', {
                    'nickname': nickname,
                    'message': message,
                    'timestamp': timestamp,
                    'mentioned': mentioned_user
                }, room=CHAT_ROOM)
                # 可以在这里添加特殊通知给被@的用户
                # 例如发送一个提醒给特定用户
            else:
                # 普通的@消息
                emit('chat_message', {
                    'nickname': nickname,
                    'message': message,
                    'timestamp': timestamp
                }, room=CHAT_ROOM)
    else:
        # 普通消息
        emit('chat_message', {
            'nickname': nickname,
            'message': message,
            'timestamp': timestamp
        }, room=CHAT_ROOM)

@socketio.on('leave')
def handle_leave(data):
    nickname = data['nickname']
    if nickname in online_users:
        del online_users[nickname]
        leave_room(CHAT_ROOM)
        emit('user_left', {'nickname': nickname}, room=CHAT_ROOM)
        emit('update_users', list(online_users.keys()), room=CHAT_ROOM)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=8001, debug=True)