#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查百度返回页面的内容
"""

with open('baidu_page.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 打印页面标题
print("页面标题:")
if '<title>' in content and '</title>' in content:
    title_start = content.find('<title>') + 7
    title_end = content.find('</title>')
    print(content[title_start:title_end])

print("\n页面前1000个字符:")
print(content[:1000])

print("\n页面后1000个字符:")
print(content[-1000:])

# 查找所有的标签名
print("\n页面中包含的标签名:")
import re
matches = re.findall(r'<\s*([a-zA-Z][a-zA-Z0-9]*)', content)
unique_tags = list(set(matches))
unique_tags.sort()
print(unique_tags)
