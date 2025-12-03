import sqlite3
import time
import database

# 导入并初始化数据库
database.init_database()

def test_database():
    print("开始测试数据库功能...")
    
    try:
        # 测试数据库表是否存在
        conn = sqlite3.connect('chat_database.db')
        cursor = conn.cursor()
        
        # 检查users表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if cursor.fetchone():
            print("✅ users表存在")
        else:
            print("❌ users表不存在")
            return False
        
        # 检查messages表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='messages'")
        if cursor.fetchone():
            print("✅ messages表存在")
        else:
            print("❌ messages表不存在")
            return False
        
        # 测试用户创建和查询
        test_nickname = "TestUser"
        print(f"\n测试用户创建: {test_nickname}")
        
        # 先删除可能存在的测试用户
        conn = sqlite3.connect('chat_database.db')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE nickname = ?", (test_nickname,))
        conn.commit()
        conn.close()
        
        # 使用database.py中的函数创建测试用户
        user_id = database.create_user(test_nickname)
        if user_id:
            print(f"✅ 用户创建成功，ID: {user_id}")
            
            # 查询测试用户
            user = database.get_user_by_nickname(test_nickname)
            if user:
                print(f"✅ 用户查询成功: {user}")
                
                # 更新用户最后在线时间
                success = database.update_user_last_seen(user_id)
                if success:
                    print(f"✅ 更新用户最后在线时间成功")
                else:
                    print("❌ 更新用户最后在线时间失败")
                    return False
            else:
                print("❌ 用户查询失败")
                return False
        else:
            print("❌ 用户创建失败")
            return False
        
        # 测试消息存储
        test_message = "这是一条测试消息"
        print(f"\n测试消息存储: {test_message}")
        
        # 使用database.py中的函数存储测试消息
        database.save_message(user_id, test_message, 'normal', {'test': True})
        
        # 获取最近消息
        recent_messages = database.get_recent_messages(5)
        if recent_messages:
            print(f"✅ 消息存储和查询成功，获取到 {len(recent_messages)} 条消息")
            for i, msg in enumerate(recent_messages, 1):
                print(f"  {i}. {msg['nickname']}: {msg['content']}")
        else:
            print("❌ 消息存储或查询失败")
            return False
        
        # 测试获取特定用户消息
        user_messages = database.get_user_messages(user_id)
        if user_messages:
            print(f"✅ 获取用户消息成功，共 {len(user_messages)} 条")
        else:
            print("❌ 获取用户消息失败")
            return False
        
        # 清理测试数据
        conn = sqlite3.connect('chat_database.db')
        cursor = conn.cursor()
        cursor.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()
        
        print("\n✅ 数据库功能测试完成，所有测试通过！")
        return True
        
    except Exception as e:
        print(f"❌ 数据库测试失败: {str(e)}")
        return False
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    test_database()
