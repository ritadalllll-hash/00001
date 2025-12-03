#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看百度页面内容
"""

with open('baidu_page.html', 'r', encoding='utf-8') as f:
    content = f.read()

print("页面标题:")
title_start = content.find('<title>')
title_end = content.find('</title>')
if title_start != -1 and title_end != -1:
    print(content[title_start+7:title_end])

print("\n页面前500字符:")
print(content[:500])

print("\n检查是否包含安全验证相关内容:")
if '百度安全验证' in content:
    print("页面包含百度安全验证")
else:
    print("页面不包含百度安全验证")
