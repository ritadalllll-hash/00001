import sqlite3
import json
from datetime import datetime
import hashlib

# 数据库文件路径
DB_PATH = 'chat_database.db'

def hash_password(password):
    """
    对密码进行哈希处理
    """
    return hashlib.sha256(password.encode()).hexdigest()

def init_database():
    """
    初始化数据库，创建必要的表
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 检查并更新表结构
    try:
        # 检查表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if cursor.fetchone():
            # 检查表是否缺少必要字段
            cursor.execute("PRAGMA table_info(users)")
            columns = [column[1] for column in cursor.fetchall()]
            if 'last_seen' not in columns:
                # 添加last_seen字段
                cursor.execute("ALTER TABLE users ADD COLUMN last_seen INTEGER")
            if 'password' not in columns:
                # 添加password字段
                cursor.execute("ALTER TABLE users ADD COLUMN password TEXT")
    except Exception as e:
        print(f"更新表结构时出错: {e}")
    
    # 创建用户表（如果不存在）
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nickname TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        last_seen INTEGER,
        created_at INTEGER NOT NULL
    )
    ''')
    
    # 创建消息表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        content TEXT NOT NULL,
        message_type TEXT DEFAULT 'normal',  -- normal, system, ai_response, command
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        metadata TEXT,  -- 用于存储额外信息，如AI对话ID、命令类型等，以JSON格式存储
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    ''')
    
    conn.commit()
    conn.close()

def get_user_by_nickname(nickname):
    """
    根据昵称获取用户信息
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 以字典形式返回结果
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM users WHERE nickname = ?", (nickname,))
    user = cursor.fetchone()
    
    conn.close()
    return dict(user) if user else None

def verify_user_password(nickname, password):
    """
    验证用户密码
    """
    user = get_user_by_nickname(nickname)
    if user:
        hashed_password = hash_password(password)
        return user['password'] == hashed_password
    return False

def create_user(nickname, password):
    """
    创建新用户
    """
    import time
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        current_time = int(time.time())
        # 对密码进行哈希处理
        hashed_password = hash_password(password)
        cursor.execute(
            "INSERT INTO users (nickname, password, last_seen, created_at) VALUES (?, ?, ?, ?)",
            (nickname, hashed_password, current_time, current_time)
        )
        conn.commit()
        user_id = cursor.lastrowid
        return user_id
    except sqlite3.IntegrityError:
        # 用户已存在
        return None
    finally:
        conn.close()

def update_user_last_seen(user_id):
    """
    更新用户最后在线时间
    """
    import time
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "UPDATE users SET last_seen = ? WHERE id = ?",
            (int(time.time()), user_id)
        )
        conn.commit()
        return cursor.rowcount > 0
    except Exception as e:
        print(f"更新用户最后在线时间失败: {e}")
        return False
    finally:
        conn.close()

def save_message(user_id, content, message_type='normal', metadata=None):
    """
    保存消息到数据库
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 将metadata转换为JSON字符串
    metadata_json = json.dumps(metadata) if metadata else None
    
    cursor.execute(
        "INSERT INTO messages (user_id, content, message_type, created_at, metadata) VALUES (?, ?, ?, ?, ?)",
        (user_id, content, message_type, datetime.now().isoformat(), metadata_json)
    )
    
    conn.commit()
    conn.close()

def get_recent_messages(limit=50):
    """
    获取最近的消息记录
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 查询消息并关联用户信息
    cursor.execute('''
    SELECT m.id, m.content, m.message_type, m.created_at, m.metadata,
           u.id as user_id, u.nickname
    FROM messages m
    LEFT JOIN users u ON m.user_id = u.id
    ORDER BY m.created_at DESC
    LIMIT ?
    ''', (limit,))
    
    messages = []
    for row in cursor.fetchall():
        message = dict(row)
        # 解析metadata JSON
        if message['metadata']:
            try:
                message['metadata'] = json.loads(message['metadata'])
            except json.JSONDecodeError:
                message['metadata'] = None
        messages.append(message)
    
    conn.close()
    
    # 按时间正序返回
    return messages[::-1]

def get_user_messages(user_id, limit=50):
    """
    获取特定用户的消息记录
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT m.id, m.content, m.message_type, m.created_at, m.metadata,
           u.id as user_id, u.nickname
    FROM messages m
    JOIN users u ON m.user_id = u.id
    WHERE m.user_id = ?
    ORDER BY m.created_at DESC
    LIMIT ?
    ''', (user_id, limit))
    
    messages = []
    for row in cursor.fetchall():
        message = dict(row)
        # 解析metadata JSON
        if message['metadata']:
            try:
                message['metadata'] = json.loads(message['metadata'])
            except json.JSONDecodeError:
                message['metadata'] = None
        messages.append(message)
    
    conn.close()
    
    # 按时间正序返回
    return messages[::-1]