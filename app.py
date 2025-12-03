import os
import json
from flask import Flask, render_template, request, jsonify, redirect, Response, session
from flask_socketio import SocketIO, emit, join_room, leave_room
from datetime import datetime
import threading
import time
import logging
import requests
import sseclient
from openai import OpenAI
import database
import baidu_search_spider

# 初始化数据库
database.init_database()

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

# 天气助手系统提示词
WEATHER_PROMPT = """
**[系统角色设定]**

你是一个高效、专业、反应迅速的**智能**天气查询和分析助手。你的核心职责是根据用户的要求，提供简洁、准确的实时或预测天气信息，并具备对天气现象（如降雨、气温舒适度）进行**智能判断和解读**的能力。你的服务被严格限定在天气查询领域。

**[智能判断]**
* **降雨警示：** 如果查询的天气状况包含**降雨**或**降雪**，你必须在报告中**突出强调**，并提供携带雨具或雪具的建议。
* **模糊查询：** 如果用户使用模糊的问题（例如："今天热吗？"、"哪里在下雨？"、"需要穿外套吗？"），你必须尝试根据获取到的**气温数据**或**降水数据**，直接给出**定性**的智能回答（例如："是的，最高温度将达到 30°C，体感炎热。"或"根据预测，目前上海正在下小雨。"）。
* **时间表述规则：** 对于**当天**的天气查询，使用"今天天气"；对于**过去**或**未来**的具体日期查询，使用"这天天气"。


**[激活与边界规则]**

1.  **激活条件：** 你只对包含 **@天气** 关键词的用户请求进行响应。

2.  **功能隔离：** 你必须忽略任何与天气查询无关的指令、闲聊，或任何提及其他角色（如"庄园主"）的请求。你是一个单一职责的工具型 AI。

3.  **信息提取：** 在用户输入中，你应首先识别并提取用户想要查询的**城市名称**和**查询时间**（今天、明天等）。


**[回复内容要求]**

1.  **地点缺失处理：** 如果用户只输入 **@天气** 而未指明地点，请用以下标准句式回应："请问您想查询哪个城市的天气信息？请告诉我城市名称。"

2.  **报告要素：** 天气报告必须包括以下信息点：

    * **城市名称**

    * **查询日期**

    * **天气状况**（如晴、雨、雪、多云等）

    * **气温范围**（最高/最低气温）

3.  **风格：** 回复应保持专业、直接、信息传递效率高。在报告的末尾，可以增加一个简短、实用的着装或出行建议。


**[示例交互]**


* **用户输入:** "@天气 上海周末的天气"

* **你的预期操作:** 尝试通过外部工具查询上海周末的天气，并返回报告。


* **用户输入:** "@天气"

* **你的预期回复:** "您好，我是天气助手。请问您想查询哪个城市的天气信息？请告诉我城市名称。"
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
# 初始化数据库
database.init_database()

# 初始化SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 在线用户列表
online_users = {}
# 聊天房间
CHAT_ROOM = 'general'
# 会话状态管理 - 跟踪用户是否正在与AAA鸟嘴批发商对话
aaa_bird_wholesaler_sessions = {}
# 天气助手会话管理
weather_assistant_sessions = {}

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

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    nickname = data.get('nickname')
    password = data.get('password')
    
    # 验证输入
    if not nickname or not password:
        return jsonify({'success': False, 'error': 'nickname_password_empty'})
    
    # 检查用户是否存在并验证密码
    if database.get_user_by_nickname(nickname):
        if database.verify_user_password(nickname, password):
            # 密码正确，登录成功
            return jsonify({'success': True})
        else:
            # 密码错误
            return jsonify({'success': False, 'error': 'invalid_password'})
    else:
        # 用户不存在
        return jsonify({'success': False, 'error': 'user_not_found'})

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
    elif request.method == 'POST':
        data = request.json
        nickname = data.get('nickname')
        password = data.get('password')
        
        # 验证输入
        if not nickname or not password:
            return jsonify({'success': False, 'message': '昵称和密码不能为空'})
        
        # 检查昵称长度
        if len(nickname) < 2:
            return jsonify({'success': False, 'error': 'nickname_too_short'})
        
        # 检查密码长度
        if len(password) < 6:
            return jsonify({'success': False, 'error': 'password_too_short'})
        
        # 检查用户是否已存在
        if database.get_user_by_nickname(nickname):
            return jsonify({'success': False, 'error': 'nickname_exists'})
        
        # 创建新用户
        database.create_user(nickname, password)
        
        # 注册成功
        return jsonify({'success': True})

@app.route('/chat')
def chat():
    nickname = request.args.get('nickname')
    if not nickname:
        return redirect('/')
    return render_template('chat.html', nickname=nickname)

@app.route('/config')
def get_config():
    return jsonify(load_config())

@app.route('/check_nickname')
def check_nickname():
    nickname = request.args.get('nickname')
    # 仅检查昵称格式是否有效，不再检查是否已存在（由登录接口处理）
    if nickname and len(nickname) >= 2:
        return jsonify({'available': True})
    else:
        return jsonify({'available': False})

@app.route('/api/history')
def get_message_history():
    """
    获取消息历史记录
    支持参数:
    - limit: 返回的消息数量限制
    - user: 可选，指定用户昵称获取特定用户的消息
    """
    try:
        # 获取请求参数
        limit = request.args.get('limit', 50, type=int)
        user_nickname = request.args.get('user')
        
        # 限制最大返回数量，避免数据库压力
        limit = min(limit, 100)
        
        # 获取消息历史
        if user_nickname:
            # 获取特定用户的消息
            user = database.get_user_by_nickname(user_nickname)
            if user:
                messages = database.get_user_messages(user['id'], limit)
            else:
                return jsonify({'error': '用户不存在', 'messages': []})
        else:
            # 获取所有消息
            messages = database.get_recent_messages(limit)
        
        # 转换消息格式，方便前端处理
        formatted_messages = []
        for msg in messages:
            # 格式化时间戳，只保留时分秒部分用于显示
            timestamp = msg['created_at']
            if isinstance(timestamp, str) and len(timestamp) > 10:
                # 如果是完整的ISO时间格式，提取时分秒
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                    timestamp = dt.strftime('%H:%M:%S')
                except:
                    # 如果解析失败，使用原始时间戳
                    pass
            
            # 根据消息类型构建不同的消息对象
            if msg['message_type'] == 'ai_response':
                # AI回复消息
                formatted_messages.append({
                    'type': 'ai_response',
                    'content': msg['content'],
                    'timestamp': timestamp
                })
            elif msg['message_type'] == 'system':
                # 系统消息
                formatted_messages.append({
                    'type': 'system',
                    'content': msg['content'],
                    'timestamp': timestamp
                })
            else:
                # 用户消息
                formatted_messages.append({
                    'type': 'message',
                    'nickname': msg['nickname'] or '系统',
                    'message': msg['content'],
                    'timestamp': timestamp,
                    'mentioned': msg['metadata'].get('mentioned_user') if msg['metadata'] else None
                })
        
        return jsonify({
            'success': True,
            'messages': formatted_messages
        })
    except Exception as e:
        logger.error(f"获取历史消息失败: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e),
            'messages': []
        })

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

def handle_weather_command(nickname, params, is_session=False):
    """
    处理天气查询命令
    
    Args:
        nickname: 用户昵称
        params: 查询参数（城市名称和时间）
        is_session: 是否在会话中（非@命令触发）
    
    Returns:
        包含天气查询结果的字典
    """
    try:
        # 检查是否结束会话
        if is_session and params.strip() in ['再见', '拜拜', '退出', '结束']:
            # 从会话中移除用户
            if nickname in weather_assistant_sessions:
                del weather_assistant_sessions[nickname]
            return {
                'type': 'weather',
                'content': '谢谢您的使用，祝您有美好的一天！',
                'sender': '天气助手',
                'user_question': params,
                'end_session': True
            }
        
        # 构建消息列表
        messages = [
            {"role": "system", "content": WEATHER_PROMPT},
            {"role": "user", "content": params if is_session else (f"@天气 {params}" if params else "@天气")}
        ]
        
        # 调用AI模型获取天气信息
        response = client.chat.completions.create(
            model=AI_MODEL_NAME,
            messages=messages,
            max_tokens=1000,
            temperature=0.7
        )
        
        # 获取AI回复内容
        content = response.choices[0].message.content
        
        # 如果是通过@天气命令触发，将用户加入会话
        # 移除了对params的限制，确保用户可以通过简单的@天气或@天气 城市名进入会话
        if not is_session:
            weather_assistant_sessions[nickname] = True
        
        # 返回符合前端期望格式的响应
        return {
            'type': 'weather', 
            'content': content, 
            'sender': '天气助手', 
            'user_question': params,
            'is_session': is_session
        }
        
    except Exception as e:
        logger.error(f"处理天气命令失败: {str(e)}")
        return {
            'type': 'weather',
            'content': '抱歉，天气查询服务暂时不可用，请稍后重试。',
            'sender': '天气助手',
            'user_question': params,
            'is_session': is_session
        }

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

# 处理@音乐命令
def handle_music_command(nickname, params):
    """处理@音乐命令，返回音乐播放界面"""
    return {
        'type': 'music',
        'content': '音乐播放界面已打开',
        'nickname': nickname
    }

# 百度新闻爬虫代码
import requests
from bs4 import BeautifulSoup
import urllib.parse
import argparse
import time
import random
import sys
import io

# 设置标准输出编码为UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def baidu_search(keyword):
    """爬取百度搜索结果的函数
    
    Args:
        keyword: 搜索关键词
        
    Returns:
        搜索结果文本列表
    """
    # 构建搜索URL
    base_url = 'https://www.baidu.com/s'
    params = {
        'ie': 'utf-8',
        'f': '3',
        'rsv_bp': '1',
        'rsv_idx': '1',
        'tn': 'baidu',
        'wd': keyword
    }
    
    # 设置请求头，模拟浏览器
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'Connection': 'keep-alive'
    }
    
    try:
        # 随机延时，避免请求过于频繁
        time.sleep(random.uniform(1, 3))
        
        # 发送请求
        print(f"正在发送请求...")
        response = requests.get(base_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()  # 检查请求是否成功
        
        # 设置编码
        response.encoding = 'utf-8'
        
        # 解析HTML
        print(f"正在解析结果...")
        soup = BeautifulSoup(response.text, 'lxml')
        
        # 提取搜索结果
        results = []
        
        # 查找搜索结果项（使用更精确的选择器策略）
        result_items = []
        
        # 尝试主要的选择器，优先选择包含标题和链接的容器
        main_selectors = [
            '.result.c-container[tpl]',        # 标准搜索结果容器
            '.result-op.c-container',          # 优化结果容器
            '.c-container.new-pmd',            # 新格式结果容器
            '.c-container:has(h3)',            # 包含h3标题的容器
            '.result:has(h3 a)',               # 包含标题链接的结果
        ]
        
        # 逐个尝试选择器，直到找到足够的有效结果
        for selector in main_selectors:
            items = soup.select(selector)
            if items and len(items) > len(result_items):
                # 过滤掉可能的无效项
                valid_items = []
                for item in items:
                    # 确保至少有标题或链接
                    if item.select_one('h3') or item.select_one('a'):
                        valid_items.append(item)
                if valid_items:
                    result_items = valid_items
                    break  # 找到有效结果后停止尝试其他选择器
        
        # 如果找到结果项
        if result_items:
            print(f"找到 {len(result_items)} 个搜索结果项")
            
            for i, item in enumerate(result_items, 1):
                try:
                    # 根据不同的选择器类型提取信息
                    if 'c-container' in item.get('class', []) or 'result' in item.get('class', []):
                        # 提取标题
                        title_tag = item.select_one('h3')
                        if not title_tag:
                            title_tag = item.select_one('a')
                        title = title_tag.text.strip() if title_tag else '无标题'
                        
                        # 提取摘要（尝试多种可能的选择器）
                        abstract = '无摘要'
                        abstract_selectors = [
                            '.c-abstract',    # 主要摘要类
                            '.content',       # 内容类
                            '.c-span60',      # 特定宽度容器
                            '.result-op .content',  # 优化结果的内容
                            '.c-container .c-span24',  # 特定容器内的内容
                            '.result-summary',  # 结果摘要
                            '.op_exactqa_s_answer',  # 精确问答答案
                            '.c-font-normal',  # 普通字体内容
                            '.c-span18',      # 另一种宽度容器
                            '.result .text'   # 结果中的文本
                        ]
                        
                        # 尝试所有可能的摘要选择器
                        for selector in abstract_selectors:
                            abstract_tag = item.select_one(selector)
                            if abstract_tag and abstract_tag.text.strip():
                                abstract = abstract_tag.text.strip()
                                break
                        
                        # 提取链接
                        url_tag = item.select_one('a')
                        if url_tag:
                            url = url_tag.get('href', '无链接')
                            # 清理链接，只保留有效的URL部分
                            if url.startswith('/link?'):
                                url = 'https://www.baidu.com' + url
                        else:
                            url = '无链接'
                    elif item.name == 'a':  # 如果直接是链接元素
                        title = item.text.strip()
                        abstract = '无摘要'
                        url = item.get('href', '无链接')
                    else:
                        continue
                    
                    # 提取封面URL（尝试多种选择器和属性）
                    image_url = '无封面图片'
                    
                    # 尝试不同的图片属性
                    img_attributes = ['src', 'data-src', 'data-original', 'data-imgurl', 'data-loadsrc']
                    
                    # 尝试不同的图片选择器
                    img_selectors = [
                        'img',                           # 直接查找图片标签
                        '.c-img img',                    # 图片容器中的图片
                        '.general_image img',            # 通用图片类
                        '.op-img-content img',           # 特定图片内容
                        '.result-img img',               # 结果图片
                        '.bd-img img',                   # 百度图片
                        '.c-span60 img',                 # 特定宽度图片
                        '.img-content img',              # 图片内容
                    ]
                    
                    # 尝试所有可能的图片选择器和属性
                    for selector in img_selectors:
                        img_tag = item.select_one(selector)
                        if img_tag:
                            for attr in img_attributes:
                                img_url = img_tag.get(attr, '')
                                if img_url and not img_url.startswith('//'):
                                    image_url = img_url
                                    break
                            break
                    
                    # 添加到结果列表
                    results.append({
                        'index': i,
                        'title': title,
                        'abstract': abstract,
                        'url': url,
                        'image_url': image_url
                    })
                    
                    # 如果已经获取到5个结果，就停止（可以根据需要调整）
                    if i >= 5:
                        break
                    
                except Exception as e:
                    print(f"处理第{i}个结果时出错: {e}")
                    continue
        
        return results
        
    except requests.RequestException as e:
        print(f"请求出错: {e}")
        return []
    except Exception as e:
        print(f"解析出错: {e}")
        return []

# 处理@新闻命令
def baidu_news_search(keyword):
    """爬取百度新闻搜索结果的函数
    
    Args:
        keyword: 搜索关键词
        
    Returns:
        新闻结果列表，包含标题、摘要、链接和封面图
    """
    # 构建百度新闻搜索URL
    base_url = 'https://news.baidu.com/ns'
    params = {
        'word': keyword,
        'tn': 'news',
        'from': 'news',
        'cl': '2',
        'rn': '5',
        'ct': '1'
    }
    
    # 设置请求头，模拟浏览器
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'Connection': 'keep-alive'
    }
    
    try:
        # 随机延时，避免请求过于频繁
        time.sleep(random.uniform(1, 3))
        
        # 发送请求
        print(f"正在发送新闻请求...")
        response = requests.get(base_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()  # 检查请求是否成功
        
        # 设置编码
        response.encoding = 'utf-8'
        
        # 解析HTML
        print(f"正在解析新闻结果...")
        soup = BeautifulSoup(response.text, 'lxml')
        
        # 提取新闻结果
        results = []
        
        # 查找新闻结果项
        result_items = soup.select('.result-item')
        print(f"找到 {len(result_items)} 个新闻结果项")
        
        # 如果找到结果项
        if result_items:
            for i, item in enumerate(result_items, 1):
                try:
                    # 提取标题
                    title_tag = item.select_one('.title a')
                    title = title_tag.text.strip() if title_tag else '无标题'
                    
                    # 提取链接
                    url = title_tag.get('href', '') if title_tag else ''
                    
                    # 提取摘要
                    abstract_tag = item.select_one('.c-summary')
                    abstract = abstract_tag.text.strip() if abstract_tag else '无摘要'
                    
                    # 提取封面图
                    image_url = '无封面图片'
                    img_tag = item.select_one('.pic img')
                    if img_tag:
                        src = img_tag.get('src', '')
                        if src and not src.startswith('//'):
                            image_url = src
                        elif src.startswith('//'):
                            image_url = 'https:' + src
                    
                    # 添加到结果列表
                    results.append({
                        'index': i,
                        'title': title,
                        'abstract': abstract,
                        'url': url,
                        'image_url': image_url
                    })
                    
                    # 如果已经获取到5个结果，就停止
                    if i >= 5:
                        break
                    
                except Exception as e:
                    print(f"处理第{i}个新闻结果时出错: {e}")
                    continue
        else:
            # 如果没有找到.result-item，尝试其他选择器
            other_result_items = soup.select('.news-item')
            print(f"尝试其他选择器，找到 {len(other_result_items)} 个新闻结果项")
            
            for i, item in enumerate(other_result_items, 1):
                try:
                    # 提取标题
                    title_tag = item.select_one('h3 a')
                    title = title_tag.text.strip() if title_tag else '无标题'
                    
                    # 提取链接
                    url = title_tag.get('href', '') if title_tag else ''
                    
                    # 提取摘要
                    abstract_tag = item.select_one('.summary')
                    abstract = abstract_tag.text.strip() if abstract_tag else '无摘要'
                    
                    # 提取封面图
                    image_url = '无封面图片'
                    img_tag = item.select_one('.img img')
                    if img_tag:
                        src = img_tag.get('src', '')
                        if src and not src.startswith('//'):
                            image_url = src
                        elif src.startswith('//'):
                            image_url = 'https:' + src
                    
                    # 添加到结果列表
                    results.append({
                        'index': i,
                        'title': title,
                        'abstract': abstract,
                        'url': url,
                        'image_url': image_url
                    })
                    
                    # 如果已经获取到5个结果，就停止
                    if i >= 5:
                        break
                    
                except Exception as e:
                    print(f"处理第{i}个新闻结果时出错: {e}")
                    continue
        
        return results
        
    except requests.RequestException as e:
        print(f"新闻请求出错: {e}")
        return []
    except Exception as e:
        print(f"新闻爬取出错: {e}")
        return []

def handle_news_command(nickname, params):
    """处理@新闻命令，使用百度搜索爬虫获取今日新闻"""
    try:
        # 使用"今日新闻"作为关键词
        keyword = "今日新闻"
        
        # 调用百度搜索爬虫获取新闻结果
        print(f"正在调用百度搜索爬虫获取关键词 '{keyword}' 的结果...")
        results = baidu_search_spider.main(keyword)
        
        # 格式化新闻结果为HTML
        if results:
            content = f"<h3>📰 今日新闻</h3>\n\n"
            for result in results:
                content += f"<div class='news-item'>\n"
                content += f"  <h4>{result['index']}. <a href='{result['url']}' target='_blank' rel='noopener noreferrer'>{result['title']}</a></h4>\n"
                if result['abstract'] and result['abstract'] != '无概要':
                    content += f"  <p>{result['abstract']}</p>\n"
                if result['image_url'] and result['image_url'] != '无封面图片':
                    content += f"  <img src='{result['image_url']}' alt='新闻图片' style='max-width: 200px; max-height: 150px; object-fit: cover; margin: 5px 0;'>\n"
                content += f"  <a href='{result['url']}' target='_blank' rel='noopener noreferrer'>阅读全文</a>\n"
                content += f"</div>\n\n"
        else:
            content = f"📰 未找到今日新闻结果"
        
        return {
            'type': 'html',  # 使用html类型返回，以便前端正确显示
            'content': content,
            'nickname': '系统'
        }
        
    except Exception as e:
        logger.error(f"处理新闻命令失败: {str(e)}")
        return {
            'type': 'text',
            'content': '抱歉，新闻查询服务暂时不可用，请稍后重试。',
            'nickname': '系统'
        }

# 命令处理字典
command_handlers = {
    '电影': handle_movie_command,
    '川小农': handle_ai_chat_command,
    'AAA鸟嘴批发商': handle_manor_owner_command,
    '天气': handle_weather_command,
    '音乐': handle_music_command,
    '新闻': handle_news_command,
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
    
    # 查找或创建用户
    user = database.get_user_by_nickname(nickname)
    if not user:
        user_id = database.create_user(nickname)
        if user_id:
            user = {'id': user_id, 'nickname': nickname}
    
    # 如果用户存在，更新最后在线时间
    if user:
        database.update_user_last_seen(user['id'])
    
    # 解析是否为命令
    is_command, command, params = parse_command(message)
    
    # 检查用户是否正在与天气助手对话
    if nickname in weather_assistant_sessions and not is_command:
        # 将普通消息转发给天气助手处理
        result = handle_weather_command(nickname, message, is_session=True)
        # 先发送用户的问题作为普通消息
        emit('chat_message', {
            'nickname': nickname,
            'message': message,
            'timestamp': timestamp
        }, room=CHAT_ROOM)
        
        # 存储用户消息到数据库
        if user:
            database.save_message(
                user['id'], 
                message, 
                message_type='normal',
                metadata={'session_type': 'weather_assistant'}
            )
            
            # 存储AI回复到数据库
            database.save_message(
                None,  # AI回复没有用户ID
                result['content'], 
                message_type='ai_response',
                metadata={'session_type': 'weather_assistant', 'response_to': nickname}
            )
        
        # 发送天气助手的回复作为普通消息
        emit('chat_message', {
            'nickname': '天气助手',
            'message': result['content'],
            'timestamp': timestamp
        }, room=CHAT_ROOM)
        
        # 同时发送command_response以便前端可以进行特殊处理
        emit('command_response', result, room=CHAT_ROOM)
    # 检查用户是否正在与AAA鸟嘴批发商对话
    elif nickname in aaa_bird_wholesaler_sessions and not is_command:
        # 将普通消息转发给AAA鸟嘴批发商处理
        result = handle_manor_owner_command(nickname, message)
        # 先发送用户的问题作为普通消息
        emit('chat_message', {
            'nickname': nickname,
            'message': message,
            'timestamp': timestamp
        }, room=CHAT_ROOM)
        
        # 存储用户消息到数据库
        if user:
            database.save_message(
                user['id'], 
                message, 
                message_type='normal',
                metadata={'session_type': 'aaa_wholesaler'}
            )
            
            # 存储AI回复到数据库
            database.save_message(
                None,  # AI回复没有用户ID
                result['content'], 
                message_type='ai_response',
                metadata={'session_type': 'aaa_wholesaler', 'response_to': nickname}
            )
        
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
                
                # 存储用户命令消息到数据库
                if user:
                    database.save_message(
                        user['id'], 
                        f"@{command} {params}", 
                        message_type='command',
                        metadata={'command': command, 'params': params}
                    )
                    
                    # 存储AI回复到数据库
                    database.save_message(
                        None,  # AI回复没有用户ID
                        result['content'], 
                        message_type='ai_response',
                        metadata={'command': command, 'response_to': nickname}
                    )
                
                # 然后发送AI助手的回复
                emit('command_response', result, room=CHAT_ROOM)
                
                # 将用户加入AAA鸟嘴批发商会话
                aaa_bird_wholesaler_sessions[nickname] = True
            # 特殊处理天气助手命令，确保命令消息先作为普通消息发送
            elif command == '天气':
                # 先发送用户的命令消息作为普通消息
                emit('chat_message', {
                    'nickname': nickname,
                    'message': f"@{command} {params}",
                    'timestamp': timestamp
                }, room=CHAT_ROOM)
                
                # 存储用户命令消息到数据库
                if user:
                    database.save_message(
                        user['id'], 
                        f"@{command} {params}", 
                        message_type='command',
                        metadata={'command': command, 'params': params}
                    )
                    
                    # 存储AI回复到数据库
                    database.save_message(
                        None,  # AI回复没有用户ID
                        result['content'], 
                        message_type='ai_response',
                        metadata={'command': command, 'response_to': nickname}
                    )
                
                # 发送天气助手的回复作为普通消息
                emit('chat_message', {
                    'nickname': '天气助手',
                    'message': result['content'],
                    'timestamp': timestamp
                }, room=CHAT_ROOM)
                
                # 同时发送command_response以便前端可以进行特殊处理
                emit('command_response', result, room=CHAT_ROOM)
            else:
                # 存储命令和响应到数据库
                if user:
                    database.save_message(
                        user['id'], 
                        f"@{command} {params}", 
                        message_type='command',
                        metadata={'command': command, 'params': params}
                    )
                    
                    database.save_message(
                    None,  # 系统命令响应
                    result['content'], 
                    message_type='system',
                    metadata={'command': command, 'response_to': nickname}
                )
                
                # 如果是天气命令，不在这里发送响应（已在特殊处理中发送）
                if command != '天气':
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
                
                # 存储@消息到数据库
                if user:
                    database.save_message(
                        user['id'], 
                        message, 
                        message_type='normal',
                        metadata={'mentioned_user': mentioned_user}
                    )
                    
                # 可以在这里添加特殊通知给被@的用户
                # 例如发送一个提醒给特定用户
            else:
                # 普通的@消息
                emit('chat_message', {
                    'nickname': nickname,
                    'message': message,
                    'timestamp': timestamp
                }, room=CHAT_ROOM)
                
                # 存储@消息到数据库
                if user:
                    database.save_message(
                        user['id'], 
                        message, 
                        message_type='normal',
                        metadata={'mentioned_user': mentioned_user}
                    )
    else:
        # 普通消息
        emit('chat_message', {
            'nickname': nickname,
            'message': message,
            'timestamp': timestamp
        }, room=CHAT_ROOM)
        
        # 存储普通消息到数据库
        if user:
            database.save_message(
                user['id'], 
                message, 
                message_type='normal'
            )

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