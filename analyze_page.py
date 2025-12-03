#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析百度搜索页面结构
"""

import requests
from bs4 import BeautifulSoup


def analyze_baidu_page(keyword):
    """
    分析百度搜索页面的结构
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
        'accept-encoding': 'gzip, deflate, br, zstd',
        'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0'
    }
    
    try:
        # 发送请求
        response = requests.get(base_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        response.encoding = 'utf-8'
        
        print("页面内容长度:", len(response.text))
        
        # 解析HTML
        soup = BeautifulSoup(response.text, 'lxml')
        
        # 查找所有标签
        all_tags = soup.find_all()
        print(f"总共找到 {len(all_tags)} 个标签")
        
        # 查找特定标签
        print("\n=== 查找特定标签 ===")
        
        # 查找标题标签
        for tag_name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'title']:
            tags = soup.find_all(tag_name)
            print(f"{tag_name}标签数量: {len(tags)}")
            if tags:
                # 显示前3个标签的内容
                for i, tag in enumerate(tags[:3]):
                    text = tag.text.strip()[:100]
                    print(f"  {i+1}. {text}...")
        
        # 查找链接
        links = soup.find_all('a')
        print(f"\na标签数量: {len(links)}")
        if links:
            for i, link in enumerate(links[:5]):
                text = link.text.strip()[:50]
                href = link.get('href', '')
                print(f"  {i+1}. 文本: {text}... 链接: {href[:100]}...")
        
        # 查找div标签
        divs = soup.find_all('div')
        print(f"\ndiv标签数量: {len(divs)}")
        
        # 查找包含特定类的div
        print("\n=== 查找包含特定类的div ===")
        for div in divs[:20]:
            classes = div.get('class', [])
            if classes:
                text = div.text.strip()[:50]
                print(f"  类名: {classes} 内容: {text}...")
        
        # 查找包含搜索结果的容器
        print("\n=== 查找可能的搜索结果容器 ===")
        
        # 尝试查找包含"百度为您找到相关结果约"的元素
        result_count = soup.find(text=lambda text: text and '百度为您找到相关结果约' in text)
        if result_count:
            print(f"找到结果计数: {result_count.strip()}")
            parent = result_count.find_parent(['div', 'span'])
            if parent:
                print(f"计数元素的父容器: {parent.name} {parent.get('class', [])}")
        
    except Exception as e:
        print(f"分析出错: {e}")


if __name__ == "__main__":
    keyword = "成都"
    analyze_baidu_page(keyword)
