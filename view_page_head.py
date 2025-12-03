#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看页面头部内容
"""

import requests


def view_page_head(keyword):
    """
    查看百度搜索页面的前几百个字符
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
    
    # 设置请求头
    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0'
    }
    
    try:
        # 发送请求
        response = requests.get(base_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        
        print("=== 原始响应内容 (前500字节) ===")
        print(response.content[:500])
        
        print("\n=== 尝试不同编码解码 ===")
        encodings = ['utf-8', 'gbk', 'gb2312', 'iso-8859-1']
        
        for encoding in encodings:
            try:
                decoded = response.content.decode(encoding)
                print(f"\n{encoding} 解码 (前500字符):")
                print(decoded[:500])
            except Exception as e:
                print(f"\n{encoding} 解码失败: {e}")
        
    except Exception as e:
        print(f"出错: {e}")


if __name__ == "__main__":
    keyword = "成都"
    view_page_head(keyword)
